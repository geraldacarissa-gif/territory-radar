"""MEDDPICC qualification for each account (standard library only).

Each of the eight letters gets a status:
  confirmed   an internal input (CRM field, meeting note) says so
  hypothesis  public research suggests an answer the team still has to confirm with the customer
  gap         nothing yet: this becomes a qualification task once an opportunity is open

Public research can only ever produce a hypothesis. Only the customer, through the team's
own notes, can confirm a letter. That is the line between outside-in prospecting and
qualification, and the dashboard keeps it visible.

CRM columns read (all optional): m_metrics, m_economic_buyer, m_decision_criteria,
m_decision_process, m_paper_process, m_pain, m_champion, m_competition.
"""

LETTERS = [
    ("metrics", "M", "Metrics", "The measurable outcome the buyer will judge the purchase on"),
    ("economic_buyer", "E", "Economic buyer", "The person who can release the budget"),
    ("decision_criteria", "D", "Decision criteria", "What the options will be compared on"),
    ("decision_process", "D", "Decision process", "The steps and people between interest and a yes"),
    ("paper_process", "P", "Paper process", "Procurement, legal, security review and contract path"),
    ("pain", "I", "Identify pain", "The business problem, and the cost of leaving it alone"),
    ("champion", "C", "Champion", "An insider with influence who sells for you when you're not in the room"),
    ("competition", "C", "Competition", "Who else is in the deal, including 'do nothing' and in-house builds"),
]
PAIN_TYPES = {"efficiency_target", "regulator_action", "incident", "layoffs"}
BUYER_ROLES = ("CFO", "CEO")


def _who(p):
    return f"{p['role']}" + (f" ({p['name']})" if p.get("name") else "")


def champ_role(people):
    return next((p["role"] for p in people if p["role"] in ("CIO / CTO", "Chief Digital Officer")), None)


def public_hypotheses(r):
    """Outside-in answers from public research only. Every one is a hypothesis to test."""
    people = [p for p in r["stakeholders"] if not p.get("do_not_contact")]
    h = {}
    if r.get("hours_saved_total"):
        h["metrics"] = f"~{r['hours_saved_total']:,} hours a year across modelled functions (estimate); test against the buyer's own KPI"
    buyer = next((p for b in BUYER_ROLES for p in people if p["role"] == b and p.get("name")), None)
    if buyer:
        h["economic_buyer"] = f"Likely the {_who(buyer)}, based on deal size and role"
    crit = [c for p in people if p.get("fit") for c in p["fit"]["cares_about"][:1]]
    if crit:
        h["decision_criteria"] = "; ".join(list(dict.fromkeys(crit))[:3])
    if buyer and champ_role(people):
        h["decision_process"] = (f"Typical path (estimate): {champ_role(people)} pilot, then security and risk review, "
                                 f"then a business case to the {buyer['role']}; confirm who signs and by when")
    risk = next((p for p in people if p["role"] in ("CISO", "Chief Risk Officer")), None)
    if risk:
        h["paper_process"] = f"Expect a security and risk review led by the {risk['role']}; regulated industry" if r.get("vertical", "").startswith("Financial") \
            else f"Expect a security review led by the {risk['role']}"
    pains = [s for s in r["signals"] if s["type"] in PAIN_TYPES and not s.get("upcoming")]
    if pains:
        h["pain"] = f"{pains[0]['headline']} ({pains[0]['date']})"
    champ = next((p for p in people if p["role"] in ("CIO / CTO", "Chief Digital Officer") and p.get("name")), None)
    if champ:
        h["champion"] = f"Candidate: {_who(champ)}, who owns the technology agenda"
    if r.get("incumbent_ai"):
        h["competition"] = r["incumbent_ai"][:220]
    return h


def qualify(r, crm=None):
    pub, crm = public_hypotheses(r), crm or {}
    items = []
    for key, letter, label, means in LETTERS:
        internal = (crm.get("m_" + key) or "").strip() or None
        status = "confirmed" if internal else "hypothesis" if pub.get(key) else "gap"
        items.append({"key": key, "letter": letter, "label": label, "means": means,
                      "public": pub.get(key), "internal": internal, "status": status})
    score = round(100 * sum({"confirmed": 1, "hypothesis": 0.3, "gap": 0}[i["status"]] for i in items) / len(items))
    return {"items": items, "score": score, "confirmed": sum(i["status"] == "confirmed" for i in items)}


def gap_tasks(r, crm, q):
    """Once an opportunity is open, every unconfirmed letter is a qualification task for the AE."""
    if not crm or crm.get("stage") not in ("Discovery", "Qualification", "Proposal", "Negotiation"):
        return []
    order = ["economic_buyer", "pain", "metrics", "champion", "decision_process", "decision_criteria", "paper_process", "competition"]
    open_ = sorted((i for i in q["items"] if i["status"] != "confirmed"), key=lambda i: order.index(i["key"]))
    return [{"account": r["name"], "slug": r["slug"], "role": None, "source": "internal", "urgency": 62 - 3 * n,
             "task": f"Qualify: confirm the {i['label'].lower()}",
             "why": f"MEDDPICC gap on an open {crm['stage']} opportunity." + (f" Public hypothesis: {i['public']}" if i["public"] else "")}
            for n, i in enumerate(open_[:2])]
