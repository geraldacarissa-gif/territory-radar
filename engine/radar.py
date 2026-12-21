#!/usr/bin/env python3
"""Territory Radar scoring engine (standard library only).

Reads data/accounts.json, scores every account and writes:
  docs/data.json     – all computed scores
  docs/index.html    – the public dashboard (GitHub Pages)
  context/index.md   – the lightweight account index (Layer 1)

One dashboard, two clearly labelled layers:
  public research  – company facts, signals, named executives, product fit (every fact sourced)
  internal inputs  – CRM records, email outcomes, call and meeting notes (engine/learning.py)
Internal inputs come from private/ (real, git-ignored) or samples/internal/ (fictional demo).
A run that used real private data writes to private/ only and never touches docs/.

Usage: python engine/radar.py [--as-of YYYY-MM-DD] [--internal auto|private|sample|none]
"""
import argparse, csv, json, math, re, sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import learning  # noqa: E402
import seller as sellers  # noqa: E402
import meddpicc  # noqa: E402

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
    seen = acc.get("checked") or acc.get("imported")  # when this account's facts were last checked or researched
    people = []
    for st in stakeholders:
        # researched activity can read "high; frequent results commentary": keep the level, drop the prose
        act = {k: str(v).split(";")[0].strip().lower() for k, v in st.get("activity", {}).items()}
        st = {**st, "activity": act, "checked": st.get("checked") or seen}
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
    # the same account scored on public research alone, so the dashboard can show what internal inputs changed
    pub = phase_for(acc, day) if rows else now
    pub_buy = 0.35 * fit + 0.35 * pub["momentum"] + 0.20 * pub["pain"] + 0.10 * 30.0 - (10 if rel["relationship"] == "competitor_incumbent" else 0)
    public_view = {"phase": pub["phase"], "timing": pub["timing"], "buy_likelihood": round(max(0, min(100, pub_buy)), 1),
                   "entry_point": entry_point(acc, day) if rows else ep, "momentum": pub["momentum"], "pain": pub["pain"], "disruption": pub["disruption"]}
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
    sources = acc.get("sources") or {  # accounts added by the research job: derive from the per-field source links
        k: {"url": re.search(r"https?://\S+", str(u)).group(0).rstrip(").,"), "published": None, "checked": seen}
        for k, u in (("abn", acc.get("abn_source")), ("employees", acc.get("employees_source")), ("revenue", acc.get("revenue_source")))
        if u and re.search(r"https?://\S+", str(u))}
    return {
        **{k: acc.get(k) for k in ("slug", "name", "demo", "vertical", "abn", "abn_source", "employees_anz",
                                    "employees_source", "revenue_aud", "revenue_note", "hq_australia", "hq_region",
                                    "hq_global", "incumbent_ai", "departments_note", "revenue_source", "assumed", "play_source")}, "sources": sources,
        "play": play, "existing_customer": existing, "relationship": rel, "product_fit": fits[:4],
        "fit": fit, "buy_likelihood": round(max(0, min(100, buy)), 1), "engagement": engagement, **now,
        "entry_point": ep, "action": action, "public_view": public_view,
        "signals": sorted(({**s_, "checked": s_.get("checked") or seen, "upcoming": s_["date"] > day.isoformat()} for s_ in acc["signals"]), key=lambda s: s["date"], reverse=True),
        "departments": depts, "hours_saved_total": sum(d["hours_saved"] for d in depts),
        "stakeholders": people, "draft_queue": queue,
        "interactions": acc.get("interactions", []) + [
            {"date": r["date"].isoformat(), "type": r["outcome"].replace("_", " ") + (" (inferred)" if r.get("inferred") else ""),
             "with": r["role"] or "account", "channel": r.get("channel"), "summary": r.get("note") or ""} for r in reversed(view["log"])],
        "_view": view,
    }


AE_STAGES = {"Discovery", "Qualification", "Proposal", "Negotiation", "Closed Won"}
AE_TASK_WORDS = ("recap", "pilot", "meeting brief", "Hand over", "opportunity", "Qualify")


def load_crm(path, accounts, day):
    """CRM export (one row per account): stage, amount, owners, next step. Internal data: private/crm.csv or the sample."""
    path = Path(path)
    if not path.exists():
        return {}
    out = {}
    with path.open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r = {k: (v or "").strip() for k, v in r.items() if k}
            if not r.get("account") or r["account"].startswith("#"):
                continue
            a = learning.match_account(r["account"], accounts)
            if not a:
                print("crm:", r["account"], "is not on the radar")
                continue
            for k in ("next_step_due", "last_updated"):
                if r.get(k):
                    r[k] = learning.rel_date(r[k], day).isoformat()
            r["amount_aud"] = float(r.get("amount_aud") or 0)
            out[a["slug"]] = r
    return out


def owner_for(task, crm):
    """SDRs own first touches and follow-ups; the AE owns meetings, pilots and open opportunities."""
    ae = any(w.lower() in task["task"].lower() for w in AE_TASK_WORDS) or (crm or {}).get("stage") in AE_STAGES and task.get("source") == "internal"
    if crm:
        return (crm.get("owner_ae") or "AE") if ae else (crm.get("owner_sdr") or "SDR")
    return "AE" if ae else "SDR"


def build_tasks(results, day, crm=None, sample=False):
    """Rank next-best tasks across the territory: 0.5 × task urgency + 0.3 × timing + 0.2 × buy likelihood.
    Each task says where it came from: public research or internal inputs (interactions, CRM)."""
    crm = crm or {}
    tasks = []
    for r in results:
        view = r.pop("_view")
        own = [{**t, "source": "internal"} for t in learning.tasks_for(r, view, day)]
        c = crm.get(r["slug"])
        if c and c.get("next_step") and c.get("next_step_due"):
            due = (date.fromisoformat(c["next_step_due"]) - day).days
            if due <= 7:
                own.append({"account": r["name"], "slug": r["slug"], "role": None, "source": "internal", "urgency": 90 if due < 0 else 72,
                            "task": c["next_step"], "why": f"CRM next step ({c.get('stage')}) {'overdue by ' + str(-due) + ' days' if due < 0 else 'due ' + c['next_step_due']}."})
        own += meddpicc.gap_tasks(r, c, r["meddpicc"]) if r.get("meddpicc") else []
        if not view["snooze_until"]:
            busy_roles = {t["role"] for t in own}
            if r["phase"] in ("Engage now", "Accumulate"):
                for q in r["draft_queue"]:
                    if q["role"] not in busy_roles:
                        own.append({"account": r["name"], "slug": r["slug"], "role": q["role"], "urgency": 75 if r["phase"] == "Engage now" else 55, "source": "public",
                                    "task": f"Draft a trigger email to the {q['role']}", "why": f"Fresh signal {q['date']}: {q['signal']}"})
                        busy_roles.add(q["role"])
            if r["entry_point"] and r["phase"] != "Engage now" and (date.fromisoformat(r["entry_point"]) - day).days <= 30:
                own.append({"account": r["name"], "slug": r["slug"], "role": None, "urgency": 60, "source": "public",
                            "task": "Line up a warm introduction and the business case",
                            "why": f"Window predicted to open {r['entry_point']}."})
        if sample:  # fictional sample interactions never get attached to a real, named person
            for t in own:
                if t["source"] == "internal":
                    for p in r["stakeholders"]:
                        if p.get("name"):
                            t["task"] = t["task"].replace(f" ({p['name']})", "")
                            t["why"] = t["why"].replace(f" ({p['name']})", "")
        for t in own:
            t["priority"] = round(0.5 * t["urgency"] + 0.3 * r["timing"] + 0.2 * r["buy_likelihood"], 1)
            t["owner"] = owner_for(t, c)
        r["tasks"] = sorted(own, key=lambda t: -t["priority"])
        tasks += own
    return sorted(tasks, key=lambda t: -t["priority"])


def enablement(results, rows, weights, day):
    """What an SDR manager shares with the team: what's working, objections, coaching notes and a weekly brief."""
    replies = [r for r in rows if r["outcome"] not in ("outreach_sent", "no_response")]
    def stats(key):
        out = {}
        for o in (r for r in rows if r["outcome"] == "outreach_sent"):
            k = o.get(key) or "account"
            hit = [x for x in replies if x["account"] == o["account"] and (not o["role"] or x["role"] == o["role"])
                   and o["date"] <= x["date"] <= o["date"] + timedelta(days=14)]
            s = out.setdefault(k, {"sent": 0, "replied": 0, "positive": 0})
            s["sent"] += 1
            s["replied"] += bool(hit)
            s["positive"] += any(x["outcome"] in learning.POSITIVE for x in hit)
        return {k: {**v, "reply_rate": round(100 * v["replied"] / v["sent"])} for k, v in out.items()}
    by_role, by_channel = stats("role"), stats("channel")
    objections = [{"date": r["date"].isoformat(), "account": next((x["name"] for x in results if x["slug"] == r["account"]), r["account"]),
                   "role": r["role"], "type": r["outcome"].replace("_", " "), "note": r.get("note", "")}
                  for r in rows if r["outcome"] in ("objection_incumbent", "objection_budget", "not_interested", "not_now")]
    coach = []
    for role, v in sorted(by_role.items(), key=lambda kv: -kv[1]["sent"]):
        if v["sent"] >= 3 and v["replied"] == 0:
            coach.append(f"No replies from {role} outreach in {v['sent']} touches. Lead with a trigger that role owns, or come in through a warmer executive.")
    best = max(by_role.items(), key=lambda kv: (kv[1]["reply_rate"], kv[1]["sent"]), default=None)
    if best and best[1]["replied"] and best[1]["sent"] >= 2:
        coach.append(f"{best[0]} outreach gets the best reply rate ({best[1]['reply_rate']}% of {best[1]['sent']}). Open new accounts there.")
    if any(o["type"] == "objection incumbent" for o in objections):
        coach.append("Incumbent objections are coming up. Use the complementary talk track: a use case that sits beside existing tools, not a replacement.")
    if any(o["type"] == "not now" for o in objections):
        coach.append("Respect 'not now' dates: the radar holds those accounts and queues a re-engagement task two weeks before.")
    up = [k.replace("_", " ") for k, v in sorted(weights.items(), key=lambda kv: -kv[1]["weight"]) if v["weight"] > 1]
    if up:
        coach.append("Signals that came before replies: " + ", ".join(up[:3]) + ". Prioritise accounts showing them.")
    brief = []
    for r in [x for x in results if x["phase"] in ("Engage now", "Accumulate")][:5]:
        fresh = [s for s in r["signals"] if not s.get("upcoming")]
        target = next((p for p in r["stakeholders"] if p["triggers"] and not p["do_not_contact"]), None) or \
            max((p for p in r["stakeholders"] if not p["do_not_contact"]), key=lambda p: p.get("learned_interest") or p["interest"], default=None)
        # why now = the fresh signal that routed to this executive, else the latest public signal
        sig = (target["triggers"][0] if target and target["triggers"] else None) or (fresh[0] if fresh else None)
        fit = (target or {}).get("fit") or {}
        brief.append({"account": r["name"], "slug": r["slug"], "phase": r["phase"], "entry_point": r["entry_point"],
                      "why_now": sig and {"headline": sig["headline"], "date": sig["date"], "source": sig["source"]},
                      "target_role": target and target["role"], "target_name": target and target.get("name"),
                      "lead_product": fit.get("lead_product") or (r["product_fit"][0]["name"] if r["product_fit"] else None),
                      "cares_about": fit.get("cares_about", [])[:2], "proof": fit.get("proof_points", [])[:1], "play": r.get("play"),
                      "teach": fit.get("teach"), "take_control": fit.get("take_control"),
                      "meddpicc": r.get("meddpicc", {}).get("score")})
    return {"by_role": by_role, "by_channel": by_channel, "objections": objections, "coaching": coach, "brief": brief}


def team_view(results, tasks, rows, day):
    """The SDR manager's view: workload and activity per owner, and open windows nobody owns yet."""
    owners = {}
    def o(name, kind):
        return owners.setdefault(name, {"owner": name, "kind": kind, "accounts": [], "tasks": 0, "urgent": 0, "overdue": 0,
                                       "touches_14d": 0, "replies_14d": 0, "pipeline_aud": 0.0, "meddpicc_confirmed": []})
    by_slug = {r["slug"]: r for r in results}
    for r in results:
        c = r.get("crm")
        if not c:
            continue
        sdr, ae = o(c.get("owner_sdr") or "SDR", "SDR"), o(c.get("owner_ae") or "AE", "AE")
        for x in (sdr, ae):
            x["accounts"].append(r["name"])
        ae["pipeline_aud"] += c.get("amount_aud") or 0
        if c.get("amount_aud"):
            ae["meddpicc_confirmed"].append(r["meddpicc"]["confirmed"])
        if c.get("next_step_due") and c["next_step_due"] < day.isoformat():
            (ae if c.get("stage") in AE_STAGES else sdr)["overdue"] += 1
    for t in tasks:
        if t.get("owner") in owners:
            owners[t["owner"]]["tasks"] += 1
            owners[t["owner"]]["urgent"] += t["priority"] >= 60
    for x in rows:
        c = (by_slug.get(x["account"]) or {}).get("crm")
        if not c or (day - x["date"]).days > 14 or x.get("inferred"):
            continue
        sdr = owners.get(c.get("owner_sdr"))
        if sdr and x["outcome"] == "outreach_sent":
            sdr["touches_14d"] += 1
        elif sdr and x["outcome"] in learning.POSITIVE | {"neutral_reply"}:
            sdr["replies_14d"] += 1
    team = sorted(owners.values(), key=lambda x: (x["kind"] != "SDR", x["owner"]))
    for x in team:
        m = x.pop("meddpicc_confirmed")
        x["meddpicc_avg"] = round(sum(m) / len(m), 1) if m else None
        x["accounts"] = len(x["accounts"])
    unowned = [{"account": r["name"], "slug": r["slug"], "phase": r["phase"], "timing": r["timing"], "entry_point": r["entry_point"]}
               for r in results if not r.get("crm") and r["phase"] in ("Engage now", "Accumulate")]
    phases = {p: sum(r["phase"] == p for r in results) for p in ("Engage now", "Accumulate", "Nurture", "Hold")}
    stages = {}
    for r in results:
        if r.get("crm"):
            st = stages.setdefault(r["crm"]["stage"], {"stage": r["crm"]["stage"], "accounts": 0, "amount_aud": 0.0})
            st["accounts"] += 1
            st["amount_aud"] += r["crm"].get("amount_aud") or 0
    return {"owners": team, "unowned_windows": unowned, "phases": phases, "stages": list(stages.values())}


def brief_markdown(out):
    L = [f"# Weekly SDR brief · {out['as_of']}", "", f"Selling {out['seller'].get('name', '')}. Public facts carry their source; internal notes are marked.", ""]
    if out["internal"]["mode"] == "sample":
        L += ["> Internal inputs in this brief are SAMPLE data (fictional), included to show the workflow.", ""]
    for b in out["enablement"]["brief"]:
        w = b["why_now"]
        win = (" · window open now" if b["entry_point"] == out["as_of"] else f" · window {b['entry_point']}") if b["entry_point"] else ""
        L += [f"## {b['account']} · {b['phase']}{win}",
              f"- Why now (public): {w['headline']} ({w['date']}, {w['source']})" if w else "- Why now: no fresh public signal",
              f"- Who: {b['target_role']}" + (f" ({b['target_name']})" if b["target_name"] else "") + f" · lead with {b['lead_product']}",
              f"- Teach (Challenger insight): {b['teach'] or '—'}",
              f"- Tailor: they care about {'; '.join(b['cares_about']) or '—'}. Bring: {'; '.join(b['proof']) or '—'}",
              f"- Take control: {b['take_control'] or '—'}",
              f"- Play: {b['play'] or '—'}", ""]
    L += ["## Coaching notes (internal)", ""] + [f"- {c}" for c in out["enablement"]["coaching"] or ["Log interactions to get coaching notes."]]
    return "\n".join(L) + "\n"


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
         f"**Phase (assumed, model output from public research only):** {r['public_view']['phase']} · Timing {r['public_view']['timing']} · Buy likelihood {r['public_view']['buy_likelihood']} · Entry point {r['public_view']['entry_point'] or 'none within 240 days'}", "",
         "## Signals (event date · source · checked)", ""] + [f"- {s['date']} · {s['type'].replace('_', ' ')}{' (upcoming)' if s.get('upcoming') else ''}: {s['headline']} ([source]({s['source']})) · checked {s.get('checked', '—')}" for s in r["signals"]]
    (d / "company.md").write_text("\n".join(L) + "\n")
    S = [f"# {r['name']} · C-suite", "", "_Generated. confirmed = named on the company's own site; verify = named in trade press; unconfirmed = only an old public mention, shown as last known; not published = the company doesn't name anyone. 'Assumed interest' is a model estimate of how well the offer fits the role's stated priorities, not a rating of the person or a measure of their actual interest._", "",
         "| Name | Title | Status | Assumed interest (model estimate) | Source | Published | Checked |", "|---|---|---|---|---|---|---|"]
    S += [f"| {p.get('name') or ('last known: ' + p['last_known'] if p.get('last_known') else '—')} | {p.get('title') or p['role']} | {p.get('name_status') or ''} | {int(p['interest']*100)}% | {('[link](' + p['source'] + ')') if p.get('source') else '—'} | {p.get('source_published') or 'undated page'} | {p.get('checked') or '—'} |" for p in r["stakeholders"]]
    (d / "stakeholders.md").write_text("\n".join(S) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    ap.add_argument("--internal", choices=["auto", "private", "sample", "none"], default="auto",
                    help="internal inputs: private/ (real, git-ignored), samples/internal/ (fictional demo) or none; auto = private if present, else sample")
    ap.add_argument("--interactions", help="interaction log CSV (overrides the --internal choice)")
    ap.add_argument("--crm", help="CRM export CSV (overrides the --internal choice)")
    ap.add_argument("--no-interactions", action="store_true", help="same as --internal none")
    ap.add_argument("--seller", help="seller id in seller/ (default: seller/config.json)")
    a = ap.parse_args()
    data = json.loads((ROOT / "data" / "accounts.json").read_text())
    day = date.fromisoformat(a.as_of or data.get("as_of") or date.today().isoformat())
    priv = ROOT / "private"
    mode = "none" if a.no_interactions else a.internal
    if mode == "auto":
        mode = "private" if (priv / "interactions.csv").exists() or (priv / "crm.csv").exists() else "sample"
    base = {"private": priv, "sample": ROOT / "samples" / "internal"}.get(mode)
    ipath = a.interactions or (base and base / "interactions.csv")
    cpath = a.crm or (base and base / "crm.csv")
    if (a.interactions or a.crm) and mode == "sample":
        mode = "private"  # a hand-picked file is treated as real data
    rows, warnings = learning.load(ipath, data["accounts"], day) if ipath and mode != "none" else ([], [])
    for w in warnings:
        print("interaction log:", w)
    crm = load_crm(cpath, data["accounts"], day) if cpath and mode != "none" else {}
    rows = learning.infer_silence(rows, day)
    weights = learning.learn_signal_weights(rows, data["accounts"], day)
    sell = sellers.load(a.seller)
    results = sorted((score(x, day, weights, rows, sell) for x in data["accounts"]), key=lambda r: (-r["timing"], -r["buy_likelihood"]))
    for r in results:
        r["crm"] = crm.get(r["slug"])
        r["meddpicc"] = meddpicc.qualify(r, r["crm"])
    if mode == "sample":
        for r in results:
            for p in r["stakeholders"]:
                p["learned_interest"], p["touches"] = None, 0
    tasks = build_tasks(results, day, crm, sample=mode == "sample")
    out = {"as_of": day.isoformat(), "seller": sellers.summary(sell), "accounts": results, "tasks": tasks, "learned_weights": weights,
           "territory": territory_list(data["accounts"]),
           "internal": {"mode": mode, "interactions": len(rows), "crm_records": len(crm)},
           "enablement": enablement(results, rows, weights, day),
           "team": team_view(results, tasks, rows, day)}
    out["interactions"] = {"mode": mode, "rows": len(rows)}  # kept for older readers
    # Real internal data never reaches GitHub Pages: a run that used private/ writes to private/ only.
    real = mode == "private"
    dest = priv if real else ROOT / "docs"
    dest.mkdir(exist_ok=True)
    out["brief_md"] = brief_markdown(out)
    (dest / "sdr-brief.md").write_text(out["brief_md"])
    (dest / "data.json").write_text(json.dumps(out, indent=2))
    tpl = (ROOT / "engine" / "template.html").read_text()
    (dest / "index.html").write_text(tpl.replace("/*__DATA__*/null", json.dumps(out)))
    print(f"Internal inputs: {mode} ({len(rows)} interactions, {len(crm)} CRM records). Dashboard: {dest / 'index.html'}")
    # The account index and profiles are public research only, whatever the mode.
    lines = ["# Account index (generated by engine/radar.py — do not edit by hand)", "",
             f"As of {day.isoformat()} · public research only", "", "| Account | Phase | Timing | Buy | Entry point | Profile |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['name']} | {p['phase']} | {p['timing']} | {p['buy_likelihood']} | {p['entry_point'] or '—'} | accounts/{r['slug']}/ |"
              for r, p in sorted(((r, r["public_view"]) for r in results), key=lambda rp: -rp[1]["timing"])]
    if real:
        (dest / "index.md").write_text("\n".join(lines) + "\n")
    else:
        (ROOT / "context" / "index.md").write_text("\n".join(lines) + "\n")
        for r in results:
            write_profile(r)
    for r in results:
        print(f"{r['name'][:38]:38}  {r['phase']:11} timing {r['timing']:5} (public {r['public_view']['timing']:5})  buy {r['buy_likelihood']:5}  entry {r['entry_point']}")


if __name__ == "__main__":
    main()
