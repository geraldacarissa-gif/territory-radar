# private (git-ignored)
Nothing in this folder is committed. Put here:
- `interactions.csv`: the team's interaction log (template: `interactions/TEMPLATE.csv`). Written by hand, by `skills/09-log-interactions.md`, or by `engine/connectors/email_imap.py`.
- `crm.csv`: your CRM export, one row per account (columns as in `samples/internal/crm.csv`: account, stage, amount_aud, owner_sdr, owner_ae, next_step, next_step_due, last_updated, note).
- `contacts.csv`: optional `email,account,role` map so imported emails are attributed to the right executive.
- `index.html`, `data.json`, `index.md`, `sdr-brief.md`: the dashboard built with your real internal data, produced when `python engine/radar.py` finds `interactions.csv` or `crm.csv` here.
- Mock role-plays, real stakeholder names found only in third-party data, notes from real conversations.
