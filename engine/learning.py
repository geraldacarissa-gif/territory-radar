#!/usr/bin/env python3
"""The learning loop: daily AE / SDR interactions shift account priority and task suggestions.

Reads an interaction log (CSV, one row per touch) and returns, for each account:
  - an engagement score (0–100) that feeds Buy Likelihood
  - a timing adjustment (±25) that can move an account between phases
  - a snooze when the customer said "not now, come back on <date>"
  - learned interest for each stakeholder (who is actually warm)
  - follow-up tasks (overdue replies, meeting recaps, switch stakeholder, revisit dates)
and, across the whole territory, learned signal weights: signal types that tend to come
before positive replies get more weight next time, types that come before silence get less.

The log lives in private/interactions.csv by default (git-ignored), because real
interactions are customer information and must never be published.

Columns: date, account, role, channel, outcome, note, revisit_on, ref
  account     account slug or name (e.g. csl-limited or CSL Limited)
  role        CEO | CFO | CIO / CTO | Chief Digital Officer | Chief Risk Officer (blank = account level)
  channel     email | linkedin | phone | meeting | event | referral
  outcome     one of OUTCOMES below
  revisit_on  YYYY-MM-DD, only for not_now
  ref         optional dedupe key (the email connector fills it with a hash of the message id)
"""
import csv, math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

# outcome: (engagement points, timing points, half-life in days, positive?)
OUTCOMES = {
    "outreach_sent":       (0.0,   0, 30, None),   # you reached out; used for follow-up timing
    "no_response":         (-0.5, -2, 21, False),  # logged by hand, or inferred 7 days after outreach_sent
    "neutral_reply":       (1.0,   1, 30, None),
    "positive_reply":      (2.0,   6, 30, True),
    "referral":            (2.0,   5, 45, True),   # they pointed you to someone else
    "meeting_booked":      (3.0,  10, 45, True),
    "meeting_held":        (3.0,  12, 60, True),
    "opportunity_created": (4.0,  15, 90, True),
    "objection_incumbent": (-1.0, -5, 90, False),  # "we already use X"
    "objection_budget":    (-1.0, -6, 90, False),
    "not_interested":      (-2.0, -8, 120, False),
    "not_now":             (0.0,   0, 1, False),   # snoozes the account until revisit_on
    "do_not_contact":      (-3.0,  0, 3650, False),  # never contact this person again
}
POSITIVE = {k for k, v in OUTCOMES.items() if v[3] is True}
NEGATIVE = {k for k, v in OUTCOMES.items() if v[3] is False and k not in ("not_now", "do_not_contact")}
FOLLOW_UP_AFTER = 7       # days without reply before a follow-up is due
SWITCH_AFTER = 3          # unanswered touches before suggesting a different stakeholder
CREDIT_WINDOW = 60        # signal → outcome attribution window (days)
CHANNELS = ["email", "linkedin", "phone", "event", "referral"]
FIELDS = ["date", "account", "role", "channel", "outcome", "note", "revisit_on", "ref"]


def match_account(name, accounts):
    """Find the account for a company name as typed in a territory list ('AIG Australia' → AIG Australia Limited)."""
    import re
    n = name.strip().lower()
    sl = re.sub(r"[^a-z0-9]+", "-", n).strip("-")
    for a in accounts:
        if n in (a["name"].lower(), a["slug"]) or sl == a["slug"]:
            return a
    for a in accounts:
        if sl and (a["slug"].startswith(sl) or a["name"].lower().startswith(n)):
            return a
    return None


def _decay(age, hl):
    return 0.5 ** (max(age, 0) / hl)


def rel_date(v, today=None):
    """Parse YYYY-MM-DD, or T-12 / T+30 (days relative to `today`, used by the sample data so it never goes stale)."""
    v = (v or "").strip()
    if v[:2] in ("T-", "T+") and today:
        return today + timedelta(days=int(v[1:]))
    return date.fromisoformat(v)


def load(path, accounts, today=None):
    """Read the log; map account names to slugs; drop unknown outcomes/accounts with a warning."""
    path = Path(path)
    if not path.exists():
        return [], []
    rows, warnings = [], []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for n, r in enumerate(csv.DictReader(f), start=2):
            r = {k: (v or "").strip() for k, v in r.items() if k}
            if not r.get("date") or r.get("date", "").startswith("#"):
                continue
            hit = match_account(r.get("account", ""), accounts) if r.get("account") else None
            acc = hit["slug"] if hit else None
            out = r.get("outcome", "").lower().replace(" ", "_")
            if not acc:
                warnings.append(f"line {n}: account '{r.get('account')}' is not on the radar")
                continue
            if out not in OUTCOMES:
                warnings.append(f"line {n}: unknown outcome '{r.get('outcome')}'")
                continue
            try:
                d = rel_date(r["date"], today)
                if r.get("revisit_on"):
                    r["revisit_on"] = rel_date(r["revisit_on"], today).isoformat()
            except ValueError:
                warnings.append(f"line {n}: bad date '{r['date']}'")
                continue
            rows.append({**r, "account": acc, "outcome": out, "date": d})
    rows.sort(key=lambda x: x["date"])
    return rows, warnings


def infer_silence(rows, day):
    """An outreach with no reply from that account/role within FOLLOW_UP_AFTER days counts as no_response."""
    out = list(rows)
    replies = [r for r in rows if r["outcome"] not in ("outreach_sent", "no_response")]
    for r in rows:
        if r["outcome"] != "outreach_sent" or (day - r["date"]).days < FOLLOW_UP_AFTER:
            continue
        answered = any(x["account"] == r["account"] and (not r["role"] or not x["role"] or x["role"] == r["role"])
                       and r["date"] <= x["date"] <= r["date"] + timedelta(days=FOLLOW_UP_AFTER * 2) for x in replies)
        if not answered:
            out.append({**r, "outcome": "no_response", "date": r["date"] + timedelta(days=FOLLOW_UP_AFTER), "inferred": True})
    return sorted(out, key=lambda x: x["date"])


def learn_signal_weights(rows, accounts, day):
    """Credit the signal types that came before each positive outcome, debit those before silence/objections.
    weight = 1 + 0.1 × net, clamped to 0.6–1.5. Deliberately slow: one reply shouldn't swing the model."""
    sig = {a["slug"]: a["signals"] for a in accounts}
    net, n = defaultdict(float), defaultdict(int)
    for r in rows:
        if r["date"] > day:
            continue
        sign = 1.0 if r["outcome"] in POSITIVE else -0.5 if r["outcome"] in NEGATIVE else 0
        if not sign:
            continue
        for s in sig.get(r["account"], []):
            age = (r["date"] - date.fromisoformat(s["date"])).days
            if 0 <= age <= CREDIT_WINDOW:
                net[s["type"]] += sign
                n[s["type"]] += 1
    return {t: {"weight": round(max(0.6, min(1.5, 1 + 0.1 * v)), 2), "evidence": n[t]} for t, v in net.items() if n[t]}


def account_view(acc, rows, day):
    """Everything the interaction log says about one account as of `day`."""
    mine = [r for r in rows if r["account"] == acc["slug"] and r["date"] <= day]
    if not mine:
        return {"engagement": None, "timing_adj": 0.0, "snooze_until": None, "people": {}, "tasks": [], "log": []}
    eng = tim = 0.0
    for r in mine:
        pts, tpts, hl, _ = OUTCOMES[r["outcome"]]
        w = _decay((day - r["date"]).days, hl)
        eng += pts * w
        tim += tpts * w
    engagement = round(50 + 50 * math.tanh(eng / 4), 1)
    snoozes = [date.fromisoformat(r["revisit_on"]) if r.get("revisit_on") else r["date"] + timedelta(days=90)
               for r in mine if r["outcome"] == "not_now"]
    snooze = max(snoozes) if snoozes and max(snoozes) > day else None
    # a later positive touch from the customer cancels an earlier snooze
    if snooze and any(r["outcome"] in POSITIVE and r["date"] > max(x["date"] for x in mine if x["outcome"] == "not_now") for r in mine):
        snooze = None

    people = defaultdict(lambda: {"points": 0.0, "touches": 0, "unanswered": 0, "channels": [], "last": None, "last_out": None, "dnc": False})
    for r in mine:
        p = people[r["role"] or "account"]
        pts, _, hl, _ = OUTCOMES[r["outcome"]]
        p["points"] += pts * _decay((day - r["date"]).days, hl)
        p["touches"] += 1
        p["last"] = r
        if r.get("channel") and r["channel"] not in p["channels"]:
            p["channels"].append(r["channel"])
        if r["outcome"] == "outreach_sent":
            p["last_out"] = r
        if r["outcome"] == "no_response":
            p["unanswered"] += 1
        elif r["outcome"] not in ("outreach_sent",):
            p["unanswered"] = 0
        if r["outcome"] == "do_not_contact":
            p["dnc"] = True
    return {"engagement": engagement, "timing_adj": round(max(-25, min(25, tim)), 1), "snooze_until": snooze,
            "people": dict(people), "log": mine}


def tasks_for(acc_result, view, day):
    """Next-best tasks for one account, each with an urgency 0–100 (ranked later with timing and buy likelihood)."""
    T = []
    name, slug = acc_result["name"], acc_result["slug"]
    by_role = {p["role"]: p for p in acc_result["stakeholders"]}

    def add(urgency, task, why, role=None):
        T.append({"account": name, "slug": slug, "role": role, "task": task, "why": why, "urgency": urgency})

    if view["snooze_until"]:
        left = (view["snooze_until"] - day).days
        if left <= 14:
            add(70, f"Prepare to re-engage on {view['snooze_until'].isoformat()}", "They asked you to come back then. Bring a fresh trigger, not a reminder.")
        return T  # snoozed: nothing else
    for role, p in view["people"].items():
        if p["dnc"]:
            continue
        last = p["last"]
        age = (day - last["date"]).days
        o = last["outcome"]
        if o == "meeting_held" and age <= 3:
            add(95, "Send the recap and a proposed pilot scope", f"Meeting held {last['date'].isoformat()}. Recaps lose value fast.", role)
        elif o == "meeting_booked" and age <= 21:
            add(80, "Prep the meeting brief: triggers, ROI for their function, one Challenger insight", "Meeting is booked.", role)
        elif o in ("positive_reply", "referral") and age <= 10:
            add(85, "Reply and propose a time" if o == "positive_reply" else "Contact the person they referred you to, citing the referrer",
                f"{o.replace('_', ' ').capitalize()} on {last['date'].isoformat()}.", role)
        elif o == "opportunity_created":
            add(60, "Hand over to the Account Executive with the account brief", "Opportunity created.", role)
        elif o in ("outreach_sent", "no_response"):
            if p["unanswered"] >= SWITCH_AFTER:
                others = sorted((s for s in acc_result["stakeholders"] if s["role"] != role and not view["people"].get(s["role"], {}).get("dnc")),
                                key=lambda s: -s["interest"])
                if others:
                    add(55, f"Stop chasing the {role}; switch to the {others[0]['role']} ({others[0].get('name') or 'name to find'})",
                        f"{p['unanswered']} touches with no reply. The {others[0]['role']} has the highest learned interest.", others[0]["role"])
            else:
                ref = p["last_out"] or last
                since = (day - ref["date"]).days
                if since >= FOLLOW_UP_AFTER:
                    best = (by_role.get(role) or {}).get("best_channel")
                    untried = [c for c in ([best] if best in CHANNELS else []) + CHANNELS if c and c not in p["channels"]]
                    via = untried[0].replace("_", " ") if untried else "a different angle"
                    add(65, f"Follow up via {via}", f"No reply {since} days after your {ref.get('channel') or 'last'} touch on {ref['date'].isoformat()}.", role)
    return T


def write_template(path):
    with Path(path).open("w", newline="") as f:
        csv.writer(f).writerow(FIELDS)
