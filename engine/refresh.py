#!/usr/bin/env python3
"""Scan the web for new company-level signals and append them to data/accounts.json.

Uses the OpenAI Responses API with web search. Company-level only: it never
searches for individuals. New signals are de-duplicated by (date, type).

Usage:
  export OPENAI_API_KEY=...  OPENAI_MODEL=gpt-5.5
  python engine/refresh.py --days 7            # all real (non-demo) accounts
  python engine/refresh.py --account aig-australia --dry-run
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
from radar import SIGNALS  # noqa: E402


def prompt(acc, days):
    types = ", ".join(SIGNALS)
    return f"""Today is {date.today().isoformat()}. Search the web for company-level news from the last {days} days
about {acc['name']} (ANZ entity) and its global parent ({acc.get('hq_global', '')}).
Only report events that match one of these types: {types}.
Do not research or report on individual people's personal lives or social accounts; leadership appointments are fine.
Ignore anything already in this list: {json.dumps([s['headline'] for s in acc['signals']])}
Return ONLY a JSON array (possibly empty) of objects: {{"date": "YYYY-MM-DD" (event date), "type": one of the types,
"headline": "<= 20 words, your own words", "source": "URL"}}."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    path = ROOT / "data" / "accounts.json"
    data = json.loads(path.read_text())
    targets = [x for x in data["accounts"] if not x.get("demo") and (not a.account or x["slug"] == a.account)]
    if a.dry_run:
        for acc in targets:
            print(prompt(acc, a.days)); print("-" * 60)
        return
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("Set OPENAI_API_KEY (or run with --dry-run).")
    from openai import OpenAI
    client, model = OpenAI(), os.environ.get("OPENAI_MODEL", "gpt-5.5")
    tool = os.environ.get("OPENAI_SEARCH_TOOL", "web_search")
    added = 0
    for acc in targets:
        resp = client.responses.create(model=model, tools=[{"type": tool}], input=prompt(acc, a.days))
        m = re.search(r"\[.*\]", resp.output_text, re.S)
        try:
            new = json.loads(m.group(0)) if m else []
        except json.JSONDecodeError:
            new = []
        seen = {(s["date"], s["type"]) for s in acc["signals"]}
        for s in new:
            if s.get("type") in SIGNALS and (s.get("date"), s["type"]) not in seen and str(s.get("source", "")).startswith("http"):
                acc["signals"].append({k: s[k] for k in ("date", "type", "headline", "source")})
                added += 1
                print(f"+ {acc['name']}: {s['date']} {s['type']} — {s['headline']}")
    data["as_of"] = date.today().isoformat()
    path.write_text(json.dumps(data, indent=2))
    print(f"{added} new signal(s). Now run: python engine/radar.py")


if __name__ == "__main__":
    main()
