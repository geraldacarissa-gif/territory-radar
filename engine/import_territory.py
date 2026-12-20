#!/usr/bin/env python3
"""Import a territory: research every company in a CSV and add it to the radar.

Input:  territory/territory.csv  (one company per row; only `company` is required)
        columns: company, website, vertical, country   (website/vertical/country optional)
Output: new or refreshed entries in data/accounts.json, then the dashboard is rebuilt.

For each company that isn't already in data/accounts.json, the OpenAI Responses API
(with web search) builds the company profile, signals and C-suite map, following
context/*.md. Anything it cannot source is left empty and labelled an assumption.

Usage:
  export OPENAI_API_KEY=...   OPENAI_MODEL=gpt-5.5
  python engine/import_territory.py                      # new companies only
  python engine/import_territory.py --refresh            # re-research every company in the CSV
  python engine/import_territory.py --dry-run            # list what would run + print one prompt
  python engine/import_territory.py --csv my_list.csv
"""
import argparse, csv, json, os, re, subprocess, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
from radar import SIGNALS  # noqa: E402

FIELDS = """{
 "name": "legal or common name",
 "vertical": "Financial services & insurance | Life sciences | Retail | Retail & consumer goods | other",
 "abn": "ABN as 'NN NNN NNN NNN' or null", "abn_source": "URL or null",
 "employees_anz": integer or null, "employees_source": "what the number covers + where it came from",
 "revenue_aud": number in AUD or null, "revenue_note": "latest reported revenue in its own currency, with period", "revenue_source": "URL or null",
 "hq_australia": "address or city", "hq_region": "regional HQ / structure", "hq_global": "global HQ",
 "fiscal_calendar": "anz" (July-June year) or "us" (calendar year),
 "fit": {"vertical": 0-25, "size": 0-25, "ai_maturity": 0-25, "regulatory_complexity": 0-25},
 "existing_openai_customer": true/false (only true with a public source),
 "incumbent_ai": "named AI vendors/platforms already chosen, or null",
 "play": "one or two sentences: how the seller should approach this account",
 "signals": [{"date": "YYYY-MM-DD (event date; future dates allowed for announced start dates)", "type": one of TYPES,
              "headline": "<= 25 words, your own words", "source": "URL"}],
 "stakeholders": [{"role": "CEO | CFO | CIO / CTO | Chief Digital Officer | Chief Risk Officer | CISO", "title": "exact title",
                   "name": "full name or null", "name_status": "confirmed | verify | assumption", "source": "URL or null",
                   "interest": 0-1, "activity": {"linkedin": "high|medium|low|unknown", "company_news": "...",
                   "talks_podcasts": "...", "newsletter_blog": "...", "github": "high|medium|low|unknown|n/a"}}],
 "departments": [{"name": "...", "headcount": integer, "use_case": "...", "task_share": 0-1, "automatable": 0-1}]
}"""


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def prompt(row):
    ctx = "\n\n".join((ROOT / "context" / f).read_text() for f in ("verticals.md", "signals.md", "rules.md"))
    hint = ", ".join(f"{k}: {row[k]}" for k in ("website", "vertical", "country") if row.get(k))
    import seller as sellers
    sell = sellers.load()
    return f"""Today is {date.today().isoformat()}. Build a territory profile for: {row['company']} ({hint or 'no extra details'}).
The seller is {sell['seller_company']} ({sell.get('tagline', '')}); set existing_openai_customer to true only if there is a public
source that this company is already a {sell['seller_company']} customer, and name competing AI vendors in incumbent_ai.
Focus on the Australian / ANZ entity and note the global parent where relevant.

Follow these house rules:
{ctx}

Research with web search. Requirements:
- ABN from the ABR (abr.business.gov.au) or the company's own filings.
- Revenue and employees from the latest annual report / ASX release where the company is listed. If private, say so and leave null.
- 3-8 company-level signals from the last 12 months, each with a real source URL. Allowed types: {', '.join(SIGNALS)}.
- C-suite (CEO, CFO, CIO/CTO, CISO, plus Chief Digital Officer or CRO if relevant). name_status "confirmed" only when the name is on the
  company's own website or announcement; "verify" if only in trade press; "assumption" with name null if not found.
  Never use data-broker profiles. Activity levels describe public professional channels only; never personal accounts.
- interest, activity, fit and departments are estimates; departments are illustrative splits.
- Do not invent anything. Null is better than a guess.

Return ONLY one JSON object with exactly these fields:
{FIELDS}"""


def clean(raw, row):
    acc = {
        "slug": slug(row["company"]), "name": raw.get("name") or row["company"], "demo": False,
        "vertical": raw.get("vertical") or row.get("vertical") or "unknown",
        "fiscal_calendar": raw.get("fiscal_calendar") if raw.get("fiscal_calendar") in ("anz", "us") else "anz",
        "fit": {k: max(0, min(25, int((raw.get("fit") or {}).get(k, 0) or 0)))
                for k in ("vertical", "size", "ai_maturity", "regulatory_complexity")},
        "existing_openai_customer": bool(raw.get("existing_openai_customer")),
        "interactions": [], "imported": date.today().isoformat(), "researched_for": __import__("seller").load()["id"],
    }
    for k in ("abn", "abn_source", "employees_anz", "employees_source", "revenue_aud", "revenue_note", "revenue_source",
              "hq_australia", "hq_region", "hq_global", "incumbent_ai", "play"):
        acc[k] = raw.get(k)
    acc["signals"] = [{k: s[k] for k in ("date", "type", "headline", "source")} for s in raw.get("signals", [])
                      if s.get("type") in SIGNALS and re.match(r"\d{4}-\d{2}-\d{2}$", str(s.get("date", "")))
                      and str(s.get("source", "")).startswith("http")]
    acc["stakeholders"] = []
    for p in raw.get("stakeholders", []):
        st = p.get("name_status") if p.get("name_status") in ("confirmed", "verify", "assumption") else "assumption"
        if not p.get("name") or not p.get("source"):
            st = "assumption" if not p.get("name") else "verify"
        acc["stakeholders"].append({"role": p.get("role", "CEO"), "title": p.get("title"), "name": p.get("name"),
                                    "name_status": st, "source": p.get("source"),
                                    "interest": max(0.0, min(1.0, float(p.get("interest") or 0.5))),
                                    "activity": p.get("activity") or {}})
    acc["departments"] = [d for d in raw.get("departments", []) if d.get("headcount")] or [
        {"name": "Whole organisation", "headcount": int(acc["employees_anz"] or 1000), "use_case": "General knowledge work",
         "task_share": 0.2, "automatable": 0.25}]
    acc["departments_note"] = "Departmental headcounts are illustrative splits, not reported figures."
    assumed = ["departments"]
    if not acc["employees_anz"]:
        assumed.append("employees")
    if not acc["revenue_aud"] and not acc["revenue_note"]:
        assumed.append("revenue")
    acc["assumed"] = assumed
    return acc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(ROOT / "territory" / "territory.csv"))
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        rows = [{k.strip().lower(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    rows = [r for r in rows if r.get("company")]
    path = ROOT / "data" / "accounts.json"
    data = json.loads(path.read_text())
    have = {x["slug"]: i for i, x in enumerate(data["accounts"])}
    todo = [r for r in rows if a.refresh or slug(r["company"]) not in have]
    print(f"{len(rows)} companies in territory; {len(todo)} to research; {len(rows) - len(todo)} already profiled.")
    if a.dry_run:
        for r in todo:
            print(" -", r["company"])
        if todo:
            print("\n--- prompt for", todo[0]["company"], "---\n" + prompt(todo[0]))
        return
    if not todo:
        return
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("Set OPENAI_API_KEY to research new companies (or use --dry-run).")
    from openai import OpenAI
    client, model = OpenAI(), os.environ.get("OPENAI_MODEL", "gpt-5.5")
    tool = os.environ.get("OPENAI_SEARCH_TOOL", "web_search")
    for r in todo:
        print(f"→ researching {r['company']} ...", flush=True)
        try:
            text = client.responses.create(model=model, tools=[{"type": tool}], input=prompt(r)).output_text
            raw = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        except Exception as e:
            print(f"  skipped: {e}")
            continue
        acc = clean(raw, r)
        if acc["slug"] in have:
            old = data["accounts"][have[acc["slug"]]]
            acc["interactions"] = old.get("interactions", [])
            data["accounts"][have[acc["slug"]]] = acc
        else:
            data["accounts"].append(acc)
            have[acc["slug"]] = len(data["accounts"]) - 1
        print(f"  {len(acc['signals'])} signals, {len(acc['stakeholders'])} executives, assumptions: {', '.join(acc['assumed'])}")
        path.write_text(json.dumps(data, indent=2))  # save after each company
    data["as_of"] = date.today().isoformat()
    path.write_text(json.dumps(data, indent=2))
    subprocess.run([sys.executable, str(ROOT / "engine" / "radar.py")], check=True)


if __name__ == "__main__":
    main()
