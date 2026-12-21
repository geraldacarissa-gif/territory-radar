# Operating rules

## Data and people
- Company data: public sources only (ABR, ASIC, annual reports, investor
  releases, regulator releases, reputable trade press). Store URL + date.
- People: C-suite only. Store public business role, tenure, stated
  priorities and the professional channels where they publish. Score
  *public professional activity* by channel (LinkedIn posts, company blog,
  conference talks/podcasts, a professional newsletter, GitHub for technical
  leaders). Do **not** track personal social accounts (Reddit, personal X,
  personal Substack), family, location or private contact details.
- Names come from official company sources (`confirmed`) or reputable trade press (`verify`).
  Anything not found is left blank and marked `assumption`. Never use data-broker profiles.
- Every model output is labelled "assumed": phases, timing, buy likelihood, entry points, priorities, fit scores, "assumed interest" per executive (how well the offer fits a role's stated priorities, never a rating of the person), hours saved and MEDDPICC hypotheses. Publishing channels and department splits are estimates and labelled as such.
- Every fact carries its source URL, the source's publication date (or "undated page") and the date it was last checked.
- A name only from a source older than ~2 years is shown as "last public name", status `unconfirmed`, never as current.
- "Talking style" of a stakeholder is inferred only from things they said
  publicly in a business setting, and is labelled as an inference.

## Outreach
- Drafts only; a human approves and sends.
- Every draft cites the signal that triggered it and the date.
- No draft goes to an account in **Hold** phase.
- Never contact a stakeholder logged as `do_not_contact`.

## Interactions
- Logged in `private/interactions.csv` only (git-ignored). Store the outcome, not the content: no subjects, bodies or email addresses.
- A radar run that reads the real log or `private/crm.csv` writes its dashboard to `private/`; the published page in `docs/` uses only the fictional sample in `samples/internal/`.
- Sample internal data uses roles, never names, starts every note with `[SAMPLE]`, and is never applied to a named person's relevance.
- On the dashboard, every item is tagged **public** (sourced research) or **internal** (CRM, email, notes).

## Learned exceptions
- Automated research gets leadership changes wrong most often. Whenever a `new_exec` signal lands, re-check the CEO and CFO by hand. An announced successor is shown alongside the current executive, with dates (Cochlear, Dec 2026). A name found only on third-party directories is `verify`, never `confirmed` (Sonic, Macquarie CIO/CTO). See docs/DATA-CHECK.md.
- AIG Australia: the ANZ entity is small (~341 staff) but the global parent is
  a heavy AI investor with an existing AI vendor. Treat it as a regional /
  complementary-use-case play, not a greenfield platform deal.
- Commonwealth Bank is already OpenAI's strategic banking partner: expansion via the Account Director, never cold outbound.
- Mars, Incorporated is private: no published revenue; platform decisions are global (Google Gemini Enterprise).
- Woolworths runs Google Gemini for Olive: target internal workflows, not the customer assistant.
- CSL's new CEO starts 1 Feb 2027; the signal is stored with its future date so the engine times the window.
- AIG Australia publishes no ANZ technology head or CISO: the group EVP & CIO (Roshan Navagamuwa) is used for the CIO/CTO card; AIG's ANZ CFO and CRO were last named in 2019–2020 trade press, so they're shown as unconfirmed last-known names.
- CSL lists no Chief Risk Officer: the EVP Legal & Group General Counsel fills the risk card. CSL's 2026 annual report confirms a CISO role but not the name.
- CBA's CISO equivalent is the Chief Information Risk Officer (Martijn Verbree, per Allens, Mar 2026).
- Mars ANZ publishes no CFO: the Mars Wrigley Australia CFO and GM were last named in 2019–2020 press (unconfirmed); the CISO is global (Andrew Stanley).
