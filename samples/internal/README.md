# Sample internal inputs (fictional)

Everything in this folder is **made-up sample data** so the published dashboard can
show how internal inputs (CRM records, email outcomes, call and meeting notes) change
priority, tasks and coaching. None of it is a real interaction with any company.

- Rows use roles, never names, and every note starts with `[SAMPLE]`.
- Dates are relative (`T-12` = 12 days before the run date) so the demo never goes stale.
- Owners are placeholders (`SDR A`, `AE 1`).

Real internal data goes in `private/` (git-ignored): `private/interactions.csv`
and `private/crm.csv`, same columns. When those files exist, the radar uses them
instead and writes the dashboard to `private/index.html` only, never to `docs/`.
