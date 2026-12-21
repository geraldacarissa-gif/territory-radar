#!/usr/bin/env python3
"""Build a seller catalog from public sources, so the radar can sell any product.

Researches the seller's public product catalog (products and services, primary use case,
functions served, benefits), its proof points (certifications, data residency) and what
each C-suite role would care about, and writes seller/<id>.json in the same shape as
seller/openai.json. Review it before switching: it is a draft built from public pages.

Usage:
  export OPENAI_API_KEY=...   OPENAI_MODEL=gpt-5.5
  python engine/build_seller.py "Salesforce" --id salesforce --focus "Agentforce and Data Cloud"
  python engine/build_seller.py "Anthropic" --dry-run           # print the prompt only
Then set seller/config.json to {"active": "<id>"} (or the SELLER repository variable) and run engine/radar.py.
In Claude Code or Codex: `build seller <company>` (skills/10-build-seller.md), no API key needed.
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
from radar import SIGNALS, ROLE_SIGNALS  # noqa: E402

DEPARTMENT_WORDS = sorted({w for a in json.loads((ROOT / "data" / "accounts.json").read_text())["accounts"]
                           for d in a["departments"] for w in re.findall(r"[a-z&]+", d["name"].lower()) if len(w) > 3})


def prompt(company, focus):
    example = json.loads((ROOT / "seller" / "openai.json").read_text())
    example["products"] = example["products"][:1]
    return f"""Today is {date.today().isoformat()}. Build a seller catalog for {company}{' (focus: ' + focus + ')' if focus else ''},
to be used by an enterprise sales team prospecting ANZ Large Enterprise accounts.

Research with web search, using the company's own product pages, pricing pages, trust/security portal and reputable press.
- products: every product or service an enterprise buyer could purchase (3-10). For each: primary_use_case, functions it serves
  (lower-case keywords; use words from this list where they apply: {', '.join(DEPARTMENT_WORDS)}), verticals ("all" or industry keywords),
  benefits (2-3, buyer language), signal_affinity (which of these company events make it timely: {', '.join(SIGNALS)}), category
  (workspace | platform | coding | agents | security | industry | data | other), and a source URL for each product.
- proof: certifications and attestations (ISO 27001, ISO 42001, SOC 2, IRAP, etc.), data residency (is Australia available?), each with scope and source URL.
- roles: for each of {', '.join(ROLE_SIGNALS)}: cares_about (3-4), metric, proof_points (from the proof list), lead_products (product ids, best first), optionally teach (one Challenger commercial insight) and take_control (the next step to propose).
- competitors: names whose presence in an account means a competing vendor; self_names: names of the seller's own products.
- Do not invent anything. If you cannot find a source for something, leave it out.

Return ONLY one JSON object shaped exactly like this example (values are the example's):
{json.dumps(example, indent=1)}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("company")
    ap.add_argument("--id")
    ap.add_argument("--focus", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sid = a.id or re.sub(r"[^a-z0-9]+", "-", a.company.lower()).strip("-")
    if a.dry_run:
        print(prompt(a.company, a.focus))
        return
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("Set OPENAI_API_KEY (or use --dry-run, or run `build seller` in Claude Code / Codex).")
    from openai import OpenAI
    client, model = OpenAI(), os.environ.get("OPENAI_MODEL", "gpt-5.5")
    text = client.responses.create(model=model, tools=[{"type": os.environ.get("OPENAI_SEARCH_TOOL", "web_search")}],
                                   input=prompt(a.company, a.focus)).output_text
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    data.update({"id": sid, "as_of": date.today().isoformat(), "seller_company": data.get("seller_company") or a.company})
    data.setdefault("name", f"{a.company} (example seller)")
    data.setdefault("accounts", {})
    data["products"] = [p for p in data.get("products", []) if p.get("id") and p.get("name")]
    out = ROOT / "seller" / f"{sid}.json"
    out.write_text(json.dumps(data, indent=2))
    print(f"Wrote {out} with {len(data['products'])} products and {len(data.get('proof', []))} proof points. Review it, then switch with seller/config.json.")


if __name__ == "__main__":
    main()
