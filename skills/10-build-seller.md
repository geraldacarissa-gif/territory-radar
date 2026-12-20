# Skill 10 · Build or switch the seller

**Purpose:** sell any product with the same radar. The seller file holds the public catalog; the engine
fits it to each organisation (layer 1) and each executive (layer 2).

## `build seller <company> [focus]`
1. Research the seller's public product catalog: every product or service an enterprise can buy, its primary
   use case, the functions it serves, 2–3 benefits in buyer language, and the company events that make it timely.
2. Research proof points from its trust or security portal: ISO 27001, ISO 42001, SOC 2, IRAP, data residency
   (is Australia available?), each with scope and a source URL.
3. For each role (CEO, CFO, CIO / CTO, Chief Digital Officer, Chief Risk Officer, CISO) write what they care
   about, the metric they're judged on, the proof points to bring, and the lead products in order.
   Example: a CISO cares about ISO 27001 / ISO 42001 / SOC 2, data residency, SSO/SCIM, audit logs and shadow AI.
4. Note known relationships with territory accounts (`accounts`: existing_customer, parent_customer) with sources.
5. Save `seller/<id>.json` in the shape of `seller/openai.json`. Leave out anything without a source.
6. Terminal alternative: `python engine/build_seller.py "<company>" --focus "..."`.

## `switch seller <id>`
Set `seller/config.json` to `{"active": "<id>"}` (or the `SELLER` repository variable on GitHub), run
`python engine/radar.py`, and report the top product per account and what changed.

Note: `accounts/<slug>/triggers.md` and the hand-written plays in `data/accounts.json` were written for the
OpenAI example. For another seller the dashboard uses the generated fit and play instead.
