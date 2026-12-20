#!/usr/bin/env python3
"""Territory Radar scoring engine (standard library only).

Reads data/accounts.json, scores every account and writes:
  docs/data.json     – all computed scores
  docs/index.html    – the public dashboard (GitHub Pages)
  context/index.md   – the lightweight account index (Layer 1)

Usage: python engine/radar.py [--as-of YYYY-MM-DD]
"""
import argparse, json, math
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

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


def dials(acc, day):
    m = p = d = 0.0
    for s in acc["signals"]:
        (em, ep, ed), hl = SIGNALS[s["type"]]
        age = (day - date.fromisoformat(s["date"])).days
        if age < 0:
            continue
        m += em * decay(age, hl)
        if s["type"] == "new_exec" and 45 <= age <= 150:
            m += 2  # the new leader's "first 100 days" plan: budget gets re-cut
        p += ep * decay(age, hl)
        d += ed * decay(age, hl / 2)  # "too busy" fades twice as fast as the opportunity
    return saturate(m), saturate(p), saturate(d)


def phase_for(acc, day):
    mom, pain, dis = dials(acc, day)
    bonus, bnote = budget_bonus(day, acc.get("fiscal_calendar", "anz"))
    remediation = 10 if any(x["type"] == "regulator_action" and 30 <= (day - date.fromisoformat(x["date"])).days <= 180
                            for x in acc["signals"]) else 0  # remediation budgets are funded outside the normal cycle
    if remediation:
        bnote += "; regulator remediation window open"
    timing = max(0, min(100, round(0.55 * mom + 0.5 * pain - 0.6 * dis + bonus + remediation, 1)))
    if dis >= 65 or (dis > mom and dis > 40):
        ph = "Hold"
    elif timing >= 55 and dis < 40:
        ph = "Engage now"
    elif mom >= 45 or pain >= 45:
        ph = "Accumulate"
    else:
        ph = "Nurture"
    return dict(momentum=mom, pain=pain, disruption=dis, timing=timing, phase=ph, budget=bnote)


def entry_point(acc, day, horizon=240):
    """First future day the account reaches 'Engage now' if signals stay as they are."""
    for i in range(0, horizon + 1, 3):
        f = day + timedelta(days=i)
        if phase_for(acc, f)["phase"] == "Engage now":
            return f.isoformat()
    return None


def score(acc, day):
    fit = sum(acc["fit"].values())
    now = phase_for(acc, day)
    sents = [i["sentiment"] for i in acc.get("interactions", [])]
    engagement = round(50 + 50 * (sum(sents) / len(sents)), 1) if sents else 30.0
    buy = 0.35 * fit + 0.35 * now["momentum"] + 0.20 * now["pain"] + 0.10 * engagement
    if acc.get("incumbent_ai"):
        buy -= 10
    depts = []
    for dpt in acc["departments"]:
        hrs = dpt["headcount"] * dpt["task_share"] * dpt["automatable"] * HOURS_PER_FTE
        depts.append({**dpt, "hours_saved": round(hrs), "fte_equiv": round(hrs / HOURS_PER_FTE, 1)})
    fresh = [s for s in acc["signals"] if 0 <= (day - date.fromisoformat(s["date"])).days <= 45]
    people = []
    for st in acc["stakeholders"]:
        act = st.get("activity", {})
        best = max(act, key=lambda k: LEVEL.get(act[k], 0)) if act else None
        if best and LEVEL.get(act[best], 0) == 0:
            best = None
        trig = [s for s in fresh if s["type"] in ROLE_SIGNALS.get(st["role"], set())]
        people.append({**st, "activity_score": round(sum(LEVEL.get(v, 0) for v in act.values()) / (3 * max(len(act), 1)) * 100),
                       "best_channel": best, "triggers": trig})
    queue = [{"role": pp["role"], "signal": t["headline"], "date": t["date"]}
             for pp in people for t in pp["triggers"]] if now["phase"] != "Hold" else []
    action = {
        "Engage now": "Outreach to the economic sponsor this week; book a value workshop.",
        "Accumulate": "Warm up the technical champion and line up a referral. Re-check weekly.",
        "Hold": "Pause outbound. Monitor only; the company is absorbing a disruption.",
        "Nurture": "Low-touch content; scan monthly.",
    }[now["phase"]]
    ep = entry_point(acc, day)
    if now["phase"] != "Engage now" and ep:
        action = f"Window predicted to open {ep}: prepare the business case and warm introductions before then. " + action.replace("Low-touch content; scan monthly.", "Scan weekly until then.")
    if acc.get("existing_openai_customer"):
        action = "Existing OpenAI customer: route through the Account Director as an expansion play. " + action
    return {
        **{k: acc.get(k) for k in ("slug", "name", "demo", "vertical", "abn", "abn_source", "employees_anz",
                                    "employees_source", "revenue_aud", "revenue_note", "hq_australia", "hq_region",
                                    "hq_global", "incumbent_ai", "departments_note", "play", "existing_openai_customer", "revenue_source", "assumed")},
        "fit": fit, "buy_likelihood": round(max(0, min(100, buy)), 1), "engagement": engagement, **now,
        "entry_point": ep, "action": action,
        "signals": sorted(({**s_, "upcoming": s_["date"] > day.isoformat()} for s_ in acc["signals"]), key=lambda s: s["date"], reverse=True),
        "departments": depts, "hours_saved_total": sum(d["hours_saved"] for d in depts),
        "stakeholders": people, "draft_queue": queue, "interactions": acc.get("interactions", []),
    }


def write_profile(r):
    d = ROOT / "accounts" / r["slug"]
    d.mkdir(parents=True, exist_ok=True)
    a = set(r.get("assumed") or [])
    tag = lambda k: " *(assumption)*" if k in a else ""
    rev = (f"A${r['revenue_aud']/1e6:,.0f}m · " if r.get("revenue_aud") else "") + (r.get("revenue_note") or "")
    L = [f"# {r['name']} · company profile", "", "_Generated by engine/radar.py from data/accounts.json. Edit the JSON, not this file._", "",
         "| Field | Value |", "|---|---|",
         f"| ABN | {r['abn']} ([source]({r.get('abn_source')})) |",
         f"| Employees | {r['employees_anz'] if r.get('employees_anz') else '—'}{tag('employees')} · {r.get('employees_source') or ''} |",
         f"| Revenue | {rev}{tag('revenue')}" + (f" ([source]({r['revenue_source']}))" if r.get("revenue_source") else "") + " |",
         f"| Head office (AU) | {r['hq_australia']} |", f"| Regional | {r['hq_region']} |", f"| Global | {r['hq_global']} |",
         f"| Incumbent AI | {r.get('incumbent_ai') or 'None found'} |",
         f"| Existing OpenAI customer | {'Yes' if r.get('existing_openai_customer') else 'No public evidence'} |",
         "", f"**Play:** {r.get('play') or '—'}", "",
         f"**Phase:** {r['phase']} · Timing {r['timing']} · Buy likelihood {r['buy_likelihood']} · Entry point {r['entry_point'] or 'none within 240 days'}", "",
         "## Signals", ""] + [f"- {s['date']} · {s['type'].replace('_', ' ')}{' (upcoming)' if s.get('upcoming') else ''}: {s['headline']} ([source]({s['source']}))" for s in r["signals"]]
    (d / "company.md").write_text("\n".join(L) + "\n")
    S = [f"# {r['name']} · C-suite", "", "_Generated. confirmed = official company source; verify = trade press, may be out of date; assumption = not found. Interest and activity are estimates._", "",
         "| Name | Title | Status | Interest | Best channel | Source |", "|---|---|---|---|---|---|"]
    S += [f"| {p.get('name') or '—'} | {p.get('title') or p['role']} | {p.get('name_status') or ''} | {int(p['interest']*100)}% | {(p.get('best_channel') or '—').replace('_',' ')} | {('[link](' + p['source'] + ')') if p.get('source') else '—'} |" for p in r["stakeholders"]]
    (d / "stakeholders.md").write_text("\n".join(S) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    a = ap.parse_args()
    data = json.loads((ROOT / "data" / "accounts.json").read_text())
    day = date.fromisoformat(a.as_of or data.get("as_of") or date.today().isoformat())
    results = sorted((score(x, day) for x in data["accounts"]), key=lambda r: (-r["timing"], -r["buy_likelihood"]))
    out = {"as_of": day.isoformat(), "accounts": results}
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "data.json").write_text(json.dumps(out, indent=2))
    tpl = (ROOT / "engine" / "template.html").read_text()
    (ROOT / "docs" / "index.html").write_text(tpl.replace("/*__DATA__*/null", json.dumps(out)))
    lines = ["# Account index (generated by engine/radar.py — do not edit by hand)", "",
             f"As of {day.isoformat()}", "", "| Account | Phase | Timing | Buy | Entry point | Profile |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['name']} | {r['phase']} | {r['timing']} | {r['buy_likelihood']} | {r['entry_point'] or '—'} | accounts/{r['slug']}/ |" for r in results]
    (ROOT / "context" / "index.md").write_text("\n".join(lines) + "\n")
    for r in results:
        write_profile(r)
    for r in results:
        print(f"{r['name'][:38]:38}  {r['phase']:11} timing {r['timing']:5}  buy {r['buy_likelihood']:5}  "
              f"M{r['momentum']:5} P{r['pain']:5} D{r['disruption']:5}  entry {r['entry_point']}")


if __name__ == "__main__":
    main()
