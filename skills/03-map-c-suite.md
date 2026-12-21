# Skill 03 · Map the C-suite

**Output:** the `stakeholders` array in `data/accounts.json` (the engine generates `accounts/<slug>/stakeholders.md`). Each entry: role, title, name, `name_status` (confirmed / verify / assumption), source URL, interest estimate, activity by channel.

For each role:
1. **Who:** name and title. `confirmed` only if it's on the company's own leadership page or announcement; `verify` if only in trade press;
   `assumption` (name left blank) if not found. Never take names from data brokers.
2. **Stated priorities:** quotes or paraphrases from earnings calls, interviews, conference talks and company releases (with links).
3. **Public professional activity by channel**, rated high / medium / low / unknown:
   LinkedIn posts, company news, talks and podcasts, a newsletter or blog published under their professional identity,
   GitHub (technical leaders, usually via the company org). Never personal accounts.
4. **Assumed interest, model estimate (0–1, how well the offer fits the role's stated priorities; not a rating of the person):** start from the role prior (CIO/CTO 0.7, CFO 0.55, CEO 0.6, CRO 0.5),
   then adjust ±0.1 per relevant signal (`ROLE_SIGNALS` in `engine/radar.py`) and for any public statement about AI.
5. **Communication style (inferred, label it as such):** from how they speak in public. Do they lead with numbers,
   customers, risk or people? Short or narrative? This shapes how drafts are written.
