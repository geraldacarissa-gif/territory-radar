#!/usr/bin/env python3
"""Territory Radar scoring engine (standard library only).

Reads data/accounts.json, scores every account and writes:
  docs/data.json     – all computed scores
  docs/index.html    – the public dashboard (GitHub Pages)
  context/index.md   – the lightweight account index (Layer 1)

With an interaction log (private/interactions.csv, see engine/learning.py) the
scores also learn from the team's daily touches. Because that log is customer
information, a run that uses it writes to private/ only and never touches docs/.

Usage: python engine/radar.py [--as-of YYYY-MM-DD] [--interactions PATH | --no-interactions]
"""
import argparse, csv, json, math, sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import learning  # noqa: E402
import seller as sellers  # noqa: E402

# effect on (momentum, pain, disruption), half-life in days — mirrors context/signals.md
SIGNALS = {
    "earnings_up":       ((3, 0, 0), 120),
    "growth_guidance":   ((2, 0, 0), 120),
    "ma_announced":      ((3, 2, 1), 180),
    "ma_integration":    ((1, 2, 3), 120),
    "new_exec":          ((2, 1, 3), 90),
    "efficiency_target": ((1, 3, 0), 240),
    "ai_strategy":       ((3, 1, 0), 240),
    "ai_vendor_chosen":  ((1, 0, 1), 365),
    "regulator_action":  ((0, 3, 2), 180),
    "hiring":            ((2, 1, 0), 90),
    "layoffs":           ((-2, 1, 2), 120),
    "incident":          ((0, 3, 3), 60),
}
# which signal types each C-suite role cares about (for trigger routing)
ROLE_SIGNALS = {
    "CEO": {"new_exec", "ma_announced", "earnings_up", "regulator_action", "ai_strategy"},
    "CFO": {"earnings_up", "efficiency_target", "ma_announced", "ma_integration", "layoffs"},
    "CIO / CTO": {"ai_strategy", "ai_vendor_chosen", "hiring", "incident", "ma_integration"},
    "Chief Digital Officer": {"incident", "ai_strategy", "new_exec", "hiring"},
    "Chief Risk Officer": {"regulator_action", "incident", "ai_vendor_chosen"},
    "CISO": {"incident", "regulator_action", "ai_vendor_chosen", "ma_integration"},
}
LEVEL = {"high": 3, "medium": 2, "low": 1, "unknown": 0, "n/a": 0}
HOURS_PER_FTE = 1700


def decay(age_days, half_life):
    return 0.5 ** (max(age_days, 0) / half_life)


def saturate(raw, k=6.0):
    """Map an unbounded positive sum to 0–100 with diminishing returns."""
    return round(100 * (1 - math.exp(-max(raw, 0) / k)), 1)


def budget_bonus(day, calendar):
    """+15 inside the planning window, +7 if it opens within 60 days."""
    windows = {"anz": (2, 5), "us": (9, 11)}
    start, end = windows.get(calendar, (2, 5))
    if start <= day.month <= end:
        return 15, "budget planning window open"
    nxt = date(day.year if day.month < start else day.year + 1, start, 1)
    if (nxt - day).days <= 60:
        return 7, f"budget window opens {nxt.isoformat()}"
    return 0, f"next budget window {nxt.isoformat()}"


def dials(acc, day, weights=None):
    m = p = d = 0.0
    for s in acc["signals"]:
        (em, ep, ed), hl = SIGNALS[s["type"]]
        w = (weights or {}).get(s["type"], {}).get("weight", 1.0)  # learned from interaction outcomes
        em, ep = em * w, ep * w
        age = (day - date.fromisoformat(s["date"])).days
        if age < 0:
            continue
        m += em * decay(age, hl)
        if s["type"] == "new_exec" and 45 <= age <= 150:
            m += 2  # the new leader's "first 100 days" plan: budget gets re-cut
        p += ep * decay(age, hl)
        d += ed * decay(age, hl / 2)  # "too busy" fades twice as fast as the opportunity
    return saturate(m), saturate(p), saturate(d)


def phase_for(acc, day, weights=None, rows=()):
    mom, pain, dis = dials(acc, day, weights)
    view = learning.account_view(acc, rows, day) if rows else None
    bonus, bnote = budget_bonus(day, acc.get("fiscal_calendar", "anz"))
    remediation = 10 if any(x["type"] == "regulator_action" and 30 <= (day - date.fromisoformat(x["date"])).days <= 180
                            for x in acc["signals"]) else 0  # remediation budgets are funded outside the normal cycle
    if remediation:
        bnote += "; regulator remediation window open"
    adj = view["timing_adj"] if view else 0.0
    timing = max(0, min(100, round(0.55 * mom + 0.5 * pain - 0.6 * dis + bonus + remediation + adj, 1)))
    if adj:
        bnote += f"; interactions {'+' if adj > 0 else ''}{adj} timing"
    if view and view["snooze_until"]:
        ph = "Hold"
        bnote += f"; customer asked to revisit on {view['snooze_until'].isoformat()}"
    elif dis >= 65 or (dis > mom and dis > 40):
        ph = "Hold"
    elif timing >= 55 and (dis < 40 or (adj >= 10 and dis < 65)):  # they're making time for you: "too busy" is disproved
        ph = "Engage now"
    elif mom >= 45 or pain >= 45:
        ph = "Accumulate"
    else:
        ph = "Nurture"
    return dict(momentum=mom, pain=pain, disruption=dis, timing=timing, phase=ph, budget=bnote, timing_adj=adj)


def entry_point(acc, day, weights=None, rows=(), horizon=240):
    """First future day the account reaches 'Engage now' if signals stay as they are."""
    for i in range(0, horizon + 1, 3):
        f = day + timedelta(days=i)
        if phase_for(acc, f, weights, rows)["phase"] == "Engage now":
            return f.isoformat()
    return None


def score(acc, day, weights=None, rows=(), sell=None):
    sell = sell or sellers.load()
    fit = sum(acc["fit"].values())
    now = phase_for(acc, day, weights, rows)
    view = learning.account_view(acc, rows, day)
    sents = [i["sentiment"] for i in acc.get("interactions", [])]
    engagement = view["engagement"] if view["engagement"] is not None else (
        round(50 + 50 * (sum(sents) / len(sents)), 1) if sents else 30.0)
    buy = 0.35 * fit + 0.35 * now["momentum"] + 0.20 * now["pain"] + 0.10 * engagement
    rel = sellers.relationship(acc, sell)
    if rel["relationship"] == "competitor_incumbent":
        buy -= 10
    depts = []
    for dpt in acc["departments"]:
        hrs = dpt["headcount"] * dpt["task_share"] * dpt["automatable"] * HOURS_PER_FTE
        depts.append({**dpt, "hours_saved": round(hrs), "fte_equiv": round(hrs / HOURS_PER_FTE, 1)})
    fits = sellers.product_fit(acc, depts, sell, day, rel)
    stakeholders = list(acc["stakeholders"])
    for role in sellers.PERSONA_ROLES:
        if role in sell.get("roles", {}) and not any(st["role"] == role for st in stakeholders):
            stakeholders.append({"role": role, "title": "Chief Information Security Officer", "name": None, "name_status": "to research",
                                 "source": None, "interest": 0.5, "activity": {}, "persona_only": True})
    fresh = [s for s in acc["signals"] if 0 <= (day - date.fromisoformat(s["date"])).days <= 45]
    people = []
    for st in stakeholders:
        act = st.get("activity", {})
        best = max(act, key=lambda k: LEVEL.get(act[k], 0)) if act else None
        if best and LEVEL.get(act[best], 0) == 0:
            best = None
        trig = [s for s in fresh if s["type"] in ROLE_SIGNALS.get(st["role"], set())]
        pv = view["people"].get(st["role"])
        learned = round(max(0.05, min(0.95, st["interest"] + 0.05 * pv["points"])), 2) if pv else None
        people.append({**st, "fit": sellers.stakeholder_fit(st, fits, sell), "learned_interest": learned, "do_not_contact": bool(pv and pv["dnc"]),
                       "touches": pv["touches"] if pv else 0, "activity_score": round(sum(LEVEL.get(v, 0) for v in act.values()) / (3 * max(len(act), 1)) * 100),
                       "best_channel": best, "triggers": trig})
    queue = [{"role": pp["role"], "signal": t["headline"], "date": t["date"]}
             for pp in people for t in pp["triggers"] if not pp["do_not_contact"]] if now["phase"] != "Hold" else []
    action = {
        "Engage now": "Outreach to the economic sponsor this week; book a value workshop.",
        "Accumulate": "Warm up the technical champion and line up a referral. Re-check weekly.",
        "Hold": "Pause outbound. Monitor only; the company is absorbing a disruption.",
        "Nurture": "Low-touch content; scan monthly.",
    }[now["phase"]]
    ep = entry_point(acc, day, weights, rows)
    if now["phase"] != "Engage now" and ep:
        action = f"Window predicted to open {ep}: prepare the business case and warm introductions before then. " + action.replace("Low-touch content; scan monthly.", "Scan weekly until then.")
    if view["snooze_until"]:
        action = f"The customer asked you to come back on {view['snooze_until'].isoformat()}. Pause outreach until then. "
    existing = rel["relationship"] == "existing_customer"
    if existing:
        action = f"Existing {sell['seller_company']} customer: route through the account team as an expansion play. " + action
    elif rel["relationship"] == "parent_customer":
        action = f"Global parent already works with {sell['seller_company']}: go through the group relationship. " + action
    play = (sell.get("accounts", {}).get(acc["slug"], {}).get("play")
            or (acc.get("play") if sell["id"] == "openai" else None)  # hand-written plays in accounts.json are for the OpenAI example
            or sellers.default_play(acc, fits, rel, sell))
    return {
        **{k: acc.get(k) for k in ("slug", "name", "demo", "vertical", "abn", "abn_source", "employees_anz",
                                    "employees_source", "revenue_aud", "revenue_note", "hq_australia", "hq_region",
                                    "hq_global", "incumbent_ai", "departments_note", "revenue_source", "assumed", "sources", "play_source")},
        "play": play, "existing_customer": existing, "relationship": rel, "product_fit": fits[:4],
        "fit": fit, "buy_likelihood": round(max(0, min(100, buy)), 1), "engagement": engagement, **now,
        "entry_point": ep, "action": action,
        "signals": sorted(({**s_, "upcoming": s_["date"] > day.isoformat()} for s_ in acc["signals"]), key=lambda s: s["date"], reverse=True),
        "departments": depts, "hours_saved_total": sum(d["hours_saved"] for d in depts),
        "stakeholders": people, "draft_queue": queue,
        "interactions": acc.get("interactions", []) + [
            {"date": r["date"].isoformat(), "type": r["outcome"].replace("_", " ") + (" (inferred)" if r.get("inferred") else ""),
             "with": r["role"] or "account", "channel": r.get("channel"), "summary": r.get("note") or ""} for r in reversed(view["log"])],
        "_view": view,
    }


def build_tasks(results, day):
    """Rank next-best tasks across the territory: 0.5 × task urgency + 0.3 × timing + 0.2 × buy likelihood."""
    tasks = []
    for r in results:
        view = r.pop("_view")
        own = learning.tasks_for(r, view, day)
        if not view["snooze_until"]:
            busy_roles = {t["role"] for t in own}
            if r["phase"] in ("Engage now", "Accumulate"):
                for q in r["draft_queue"]:
                    if q["role"] not in busy_roles:
                        own.append({"account": r["name"], "slug": r["slug"], "role": q["role"], "urgency": 75 if r["phase"] == "Engage now" else 55,
                                    "task": f"Draft a trigger email to the {q['role']}", "why": f"Fresh signal {q['date']}: {q['signal']}"})
                        busy_roles.add(q["role"])
            if r["entry_point"] and r["phase"] != "Engage now" and (date.fromisoformat(r["entry_point"]) - day).days <= 30:
                own.append({"account": r["name"], "slug": r["slug"], "role": None, "urgency": 60,
                            "task": "Line up a warm introduction and the business case",
                            "why": f"Window predicted to open {r['entry_point']}."})
        for t in own:
            t["priority"] = round(0.5 * t["urgency"] + 0.3 * r["timing"] + 0.2 * r["buy_likelihood"], 1)
        r["tasks"] = sorted(own, key=lambda t: -t["priority"])
        tasks += own
    return sorted(tasks, key=lambda t: -t["priority"])


def territory_list(accounts):
    """Every organisation named in territory/*.csv, with whether it has been researched yet."""
    seen, out = set(), []
    for f in sorted((ROOT / "territory").glob("*.csv")):
        if f.name.upper() == "TEMPLATE.CSV":
            continue
        with f.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                name = (row.get("company") or "").strip()
                if not name or name.lower() in seen:
                    continue
                seen.add(name.lower())
                a = learning.match_account(name, accounts)
                out.append({"company": name, "website": (row.get("website") or "").strip(), "vertical": (row.get("vertical") or "").strip(),
                            "country": (row.get("country") or "").strip(), "list": f.name,
                            "status": "Profiled" if a else "Queued for research", "slug": a["slug"] if a else None})
    return sorted(out, key=lambda o: o["status"] != "Profiled")


def write_profile(r):
    d = ROOT / "accounts" / r["slug"]
    d.mkdir(parents=True, exist_ok=True)
    a = set(r.get("assumed") or [])
    tag = lambda k: " *(assumption)*" if k in a else ""
    rev = (f"A${r['revenue_aud']/1e6:,.0f}m · " if r.get("revenue_aud") else "") + (r.get("revenue_note") or "")
    L = [f"# {r['name']} · company profile", "", "_Generated by engine/radar.py from data/accounts.json. Edit the JSON, not this file._", "",
         "| Field | Value |", "|---|---|",
         f"| ABN | {r['abn']} ([source]({r.get('abn_source')})) |",
         f"| Facts checked | {(r.get('sources') or {}).get('abn', {}).get('checked', '—')} |",
         f"| Employees | {r['employees_anz'] if r.get('employees_anz') else '—'}{tag('employees')} · {r.get('employees_source') or ''} |",
         f"| Revenue | {rev}{tag('revenue')}" + (f" ([source]({r['revenue_source']}))" if r.get("revenue_source") else "") + " |",
         f"| Head office (AU) | {r['hq_australia']} |", f"| Regional | {r['hq_region']} |", f"| Global | {r['hq_global']} |",
         f"| Incumbent AI | {r.get('incumbent_ai') or 'None found'} |",
         f"| Relationship with seller | {r['relationship']['relationship'].replace('_', ' ')}{(' · ' + r['relationship']['note']) if r['relationship'].get('note') else ''} |",
         "", f"**Play:** {r.get('play') or '—'}", "",
         "**Best-fit products:** " + "; ".join(f"{f['name']} ({f['score']})" for f in r["product_fit"][:3]), "",
         f"**Phase:** {r['phase']} · Timing {r['timing']} · Buy likelihood {r['buy_likelihood']} · Entry point {r['entry_point'] or 'none within 240 days'}", "",
         "## Signals (event date · source · checked)", ""] + [f"- {s['date']} · {s['type'].replace('_', ' ')}{' (upcoming)' if s.get('upcoming') else ''}: {s['headline']} ([source]({s['source']})) · checked {s.get('checked', '—')}" for s in r["signals"]]
    (d / "company.md").write_text("\n".join(L) + "\n")
    S = [f"# {r['name']} · C-suite", "", "_Generated. confirmed = named on the company's own site; verify = named in trade press; unconfirmed = only an old public mention, shown as last known; not published = the company doesn't name anyone. Relevance is an estimate of how well the offer fits the role's stated priorities, not a rating of the person._", "",
         "| Name | Title | Status | Relevance (estimate) | Source | Published | Checked |", "|---|---|---|---|---|---|---|"]
    S += [f"| {p.get('name') or ('last known: ' + p['last_known'] if p.get('last_known') else '—')} | {p.get('title') or p['role']} | {p.get('name_status') or ''} | {int(p['interest']*100)}% | {('[link](' + p['source'] + ')') if p.get('source') else '—'} | {p.get('source_published') or 'undated page'} | {p.get('checked') or '—'} |" for p in r["stakeholders"]]
    (d / "stakeholders.md").write_text("\n".join(S) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    ap.add_argument("--interactions", default=str(ROOT / "private" / "interactions.csv"),
                    help="interaction log CSV (default private/interactions.csv, git-ignored)")
    ap.add_argument("--no-interactions", action="store_true", help="ignore the log and build the public dashboard")
    ap.add_argument("--seller", help="seller id in seller/ (default: seller/config.json)")
    a = ap.parse_args()
    data = json.loads((ROOT / "data" / "accounts.json").read_text())
    day = date.fromisoformat(a.as_of or data.get("as_of") or date.today().isoformat())
    rows, warnings = ([], []) if a.no_interactions else learning.load(a.interactions, data["accounts"])
    for w in warnings:
        print("interaction log:", w)
    rows = learning.infer_silence(rows, day)
    weights = learning.learn_signal_weights(rows, data["accounts"], day)
    sell = sellers.load(a.seller)
    results = sorted((score(x, day, weights, rows, sell) for x in data["accounts"]), key=lambda r: (-r["timing"], -r["buy_likelihood"]))
    tasks = build_tasks(results, day)
    public = not rows
    out = {"as_of": day.isoformat(), "seller": sellers.summary(sell), "accounts": results, "tasks": tasks, "learned_weights": weights,
           "territory": territory_list(data["accounts"]),
           "interactions": {"mode": "public" if public else "private", "rows": len(rows)}}
    # A run that used the private log writes to private/ only, so customer interactions never reach GitHub Pages.
    dest = ROOT / ("docs" if public else "private")
    dest.mkdir(exist_ok=True)
    (dest / "data.json").write_text(json.dumps(out, indent=2))
    tpl = (ROOT / "engine" / "template.html").read_text()
    (dest / "index.html").write_text(tpl.replace("/*__DATA__*/null", json.dumps(out)))
    if not public:
        print(f"Used {len(rows)} logged interactions. Private dashboard: {dest / 'index.html'} (docs/ left untouched).")
    lines = ["# Account index (generated by engine/radar.py — do not edit by hand)", "",
             f"As of {day.isoformat()}", "", "| Account | Phase | Timing | Buy | Entry point | Profile |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['name']} | {r['phase']} | {r['timing']} | {r['buy_likelihood']} | {r['entry_point'] or '—'} | accounts/{r['slug']}/ |" for r in results]
    if public:
        (ROOT / "context" / "index.md").write_text("\n".join(lines) + "\n")
        for r in results:
            write_profile(r)
    else:
        (dest / "index.md").write_text("\n".join(lines) + "\n")
    for r in results:
        print(f"{r['name'][:38]:38}  {r['phase']:11} timing {r['timing']:5}  buy {r['buy_likelihood']:5}  "
              f"M{r['momentum']:5} P{r['pain']:5} D{r['disruption']:5}  entry {r['entry_point']}")


if __name__ == "__main__":
    main()
