# Skill 09 · Log interactions (the learning loop)

**Purpose:** capture what happened today so tomorrow's scores and task suggestions reflect it.

**Where it goes:** `private/interactions.csv` (git-ignored; real interactions are customer information).
Columns: `date, account, role, channel, outcome, note, revisit_on, ref` (see `interactions/TEMPLATE.csv`).

**Outcomes:** `outreach_sent`, `no_response`, `neutral_reply`, `positive_reply`, `referral`, `meeting_booked`,
`meeting_held`, `opportunity_created`, `objection_incumbent`, `objection_budget`, `not_interested`,
`not_now` (fill `revisit_on`), `do_not_contact`.

## By hand: `log <company> <role> <outcome> [note]`
1. Match the company to an account in `data/accounts.json`.
2. Append one row with today's date. Keep `note` short and factual; never paste what the customer said in confidence.
3. Run `python engine/radar.py` and report what moved (phase, timing, top tasks for that account).

## From email: `sync email`
- **Claude / Codex with a Gmail or Outlook connector:** search the last 14 days of sent and received mail for
  addresses at territory domains (the `website` column in `territory/*.csv`, plus `private/contacts.csv`).
  For each message, write one row: sent by you → `outreach_sent`; a reply → classify it with the outcomes above.
  Store **only** the row fields. No subjects, bodies or email addresses go in the log.
- **Terminal:** `python engine/connectors/email_imap.py --days 14 --dry-run`, then without `--dry-run`.
  Needs `EMAIL_USER` and `EMAIL_APP_PASSWORD` in your shell (never in a file in this repository).

## What the engine does with it (engine/learning.py)
- Engagement (0–100) and a timing adjustment (±25) from recent outcomes, fading over time.
- `not_now` puts the account in Hold until `revisit_on`.
- 7 days of silence after `outreach_sent` counts as `no_response` and queues a follow-up on an untried channel;
  3 in a row suggests switching to the warmest other executive.
- Stakeholder interest is updated from their own touches.
- Signal-type weights (0.6×–1.5×) learn from which signals came before positive outcomes.
- A run that uses the real log (or `private/crm.csv`) writes to `private/index.html` only; `docs/` (the published page) is never touched. The published page uses the fictional sample in `samples/internal/`.
