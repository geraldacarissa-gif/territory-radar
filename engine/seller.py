#!/usr/bin/env python3
"""What you sell: load a seller catalog and fit its products to organisations and executives.

A seller file (seller/<id>.json) holds the public product catalog of whoever is selling:
products with their primary use case, the functions they serve, benefits, the signal types
that make them timely, proof points (certifications, data residency), what each C-suite role
cares about, and any known relationship with accounts in the territory.

Switch seller:  seller/config.json {"active": "anthropic"}, or SELLER=anthropic, or
                python engine/radar.py --seller anthropic
Build a new one: python engine/build_seller.py "Company name"  (or `build seller <company>` in Claude/Codex)

Layer 1, organisational fit (0–100 per product):
  40 × share of the account's modelled hours that sit in functions the product serves
+ 20 if the product suits the account's industry
+ 20 × how strongly recent signals favour it (signal types in its signal_affinity, decayed)
+ 20 × the account's AI maturity (fit.ai_maturity / 25)
− 10 for workspace products when a competing AI vendor is already in the account
Layer 2, stakeholder fit: for each executive, the first of the role's lead products that fits the
organisation (score ≥ 40), what that role cares about, the proof points to bring, and the freshest trigger for them.
"""
import json, os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERSONA_ROLES = ["CISO"]  # roles added as personas when the account has no named person for them


def load(seller_id=None):
    sid = seller_id or os.environ.get("SELLER") or json.loads((ROOT / "seller" / "config.json").read_text()).get("active", "openai")
    p = ROOT / "seller" / f"{sid}.json"
    if not p.exists():
        raise SystemExit(f"No seller file {p}. Available: {', '.join(x.stem for x in (ROOT / 'seller').glob('*.json') if x.stem != 'config')}")
    return json.loads(p.read_text())


def _decay(age, hl):
    return 0.5 ** (max(age, 0) / hl)


def relationship(acc, seller):
    """existing_customer | parent_customer | competitor_incumbent | none, with a note and source."""
    known = seller.get("accounts", {}).get(acc["slug"])
    if known:
        return known
    # the research step records which seller it checked customer status for ("openai" for the original five accounts)
    if acc.get("existing_openai_customer") and acc.get("researched_for", "openai") == seller["id"]:
        return {"relationship": "existing_customer", "note": "Public evidence of an existing customer relationship", "source": None}
    inc = (acc.get("incumbent_ai") or "").lower()
    if any(n.lower() in inc for n in seller.get("self_names", [])):
        return {"relationship": "existing_customer", "note": acc.get("incumbent_ai"), "source": (acc.get("sources", {}).get("incumbent") or {}).get("url")}
    src = (acc.get("sources", {}).get("incumbent") or {}).get("url")
    if any(c.lower() in inc for c in seller.get("competitors", [])):
        return {"relationship": "competitor_incumbent", "note": acc.get("incumbent_ai"), "source": src}
    return {"relationship": "none", "note": None, "source": None}


def product_fit(acc, departments, seller, day, rel):
    total = sum(d["hours_saved"] for d in departments) or 1
    vert = (acc.get("vertical") or "").lower()
    out = []
    for p in seller["products"]:
        kws = [k.lower() for k in p.get("functions", [])]
        matched = [d for d in departments if any(k in f"{d['name']} {d.get('use_case', '')}".lower() for k in kws)]
        dept = 40 * min(1.0, sum(d["hours_saved"] for d in matched) / total)
        verts = [v.lower() for v in p.get("verticals", ["all"])]
        industry = 20 if "all" in verts or any(v in vert for v in verts) else 0
        if industry == 0:
            continue  # an industry package for another industry is not a fit at all
        sigs = [s for s in acc["signals"] if s["type"] in p.get("signal_affinity", []) and 0 <= (day - date.fromisoformat(s["date"])).days <= 365]
        sig = 20 * min(1.0, sum(_decay((day - date.fromisoformat(s["date"])).days, 120) for s in sigs) / 2)
        maturity = 20 * acc.get("fit", {}).get("ai_maturity", 12) / 25
        penalty = 10 if rel["relationship"] == "competitor_incumbent" and p.get("category") == "workspace" else 0
        if p.get("category") == "industry" and "all" not in verts:
            industry += 5  # purpose-built for this industry
        score = round(max(0, min(100, dept + industry + sig + maturity - penalty)), 1)
        why = []
        if matched:
            why.append("serves " + ", ".join(d["name"] for d in sorted(matched, key=lambda d: -d["hours_saved"])[:3]))
        if sigs:
            top = max(sigs, key=lambda s: s["date"])
            why.append(f"timely: {top['type'].replace('_', ' ')} ({top['date']})")
        if penalty:
            why.append("the account already uses another AI vendor: position as complementary")
        out.append({"id": p["id"], "name": p["name"], "category": p.get("category"), "score": score,
                    "primary_use_case": p["primary_use_case"], "benefits": p.get("benefits", []), "why": why,
                    "hours_in_scope": round(sum(d["hours_saved"] for d in matched)), "source": p.get("source")})
    return sorted(out, key=lambda x: -x["score"])


# Challenger defaults per role: the commercial insight to teach and the next step to take control with.
# They are seller-neutral reframes, not facts; a seller catalog can override them per role ("teach", "take_control").
CHALLENGER = {
    "CEO": ("Most AI programmes stall at pilots because they're run as IT projects. The ones that move the P&L pick two or three workflows the CEO owns and measure them in the first 100 days.",
            "Propose a 30-minute session to agree the two workflows and the 100-day measure, with the CFO in the room."),
    "CFO": ("The real cost of the status quo isn't the licence you'd buy, it's the hours you keep paying for work a model could draft. Measure it in hours and payback, not seats.",
            "Offer to build the payback model on one finance or operations team, using their own volumes, before any commercial discussion."),
    "CIO / CTO": ("Shadow AI is already in the building. The choice isn't whether staff use AI but whether it runs on governed, identity-managed tools you can see.",
                  "Propose a scoped technical pilot with SSO, logging and an agreed success measure, owned by the platform team."),
    "Chief Digital Officer": ("Customer-facing AI wins are won or lost on the internal workflows behind them; fixing those first makes the front end credible.",
                              "Suggest a joint workshop mapping one customer journey to the internal steps an agent could take on."),
    "Chief Risk Officer": ("Banning AI moves the risk somewhere you can't see it. A governed rollout gives you the evidence trail a regulator will ask for.",
                           "Offer the controls pack (certifications, data residency, audit logging) and a review session before any pilot is scoped."),
    "CISO": ("Unmanaged AI use is a data-loss path today; an enterprise tool with no training on your data and admin controls closes it.",
             "Offer a security review with the certifications and admin controls, ahead of the business case reaching their desk."),
}


def stakeholder_fit(person, fits, seller):
    role = seller.get("roles", {}).get(person["role"])
    if not role:
        return None
    by_id = {f["id"]: f for f in fits}
    # the role's own priority order wins, as long as the product is a reasonable fit for this organisation
    lead = [by_id[i] for i in role.get("lead_products", []) if i in by_id]
    best = next((f for f in lead if f["score"] >= 40), None) or (max(lead, key=lambda f: f["score"]) if lead else (fits[0] if fits else None))
    return {"lead_product": best["name"] if best else None, "lead_product_id": best["id"] if best else None,
            "benefit": (best["benefits"][0] if best and best["benefits"] else None),
            "cares_about": role.get("cares_about", []), "metric": role.get("metric"), "proof_points": role.get("proof_points", []),
            "teach": role.get("teach") or CHALLENGER.get(person["role"], (None, None))[0],
            "take_control": role.get("take_control") or CHALLENGER.get(person["role"], (None, None))[1]}


def default_play(acc, fits, rel, seller):
    if not fits:
        return None
    top = fits[0]
    if rel["relationship"] == "competitor_incumbent":
        top = next((f for f in fits if f.get("category") != "workspace"), top)
    lead = {"existing_customer": f"Expansion: coordinate with the {seller['seller_company']} account team before any outreach. ",
            "parent_customer": f"The global parent already works with {seller['seller_company']}: expand into local use cases through the group relationship. ",
            "competitor_incumbent": "The account already uses another AI vendor: lead with a complementary use case, not a displacement. "}.get(rel["relationship"], "")
    return f"{lead}Lead with {top['name']}" + (f" ({top['why'][0]})" if top["why"] else "") + "."


def summary(seller):
    return {k: seller.get(k) for k in ("id", "name", "seller_company", "tagline", "note", "as_of", "proof")} | {
        "products": [{k: p.get(k) for k in ("id", "name", "category", "primary_use_case", "benefits", "source")} for p in seller["products"]]}
