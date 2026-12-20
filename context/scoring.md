# Scoring: the four numbers on the dashboard

All scores are 0–100 and computed by `engine/radar.py` from `data/accounts.json`.

**1. Fit (static).** Vertical match, size, AI maturity, regulatory complexity.

**2. Buy Likelihood.** How likely the account is to buy within ~12 months:
`0.35 × Fit + 0.35 × Momentum + 0.20 × Pain + 0.10 × Engagement`, where
Engagement comes from logged (or mock) interactions. Incumbent AI vendors
reduce it unless the play is a complementary use case.

**3. Timing Index.** Whether *now* is the moment:
`0.55 × Momentum + 0.50 × Pain − 0.60 × Disruption + budget bonus (+15 open, +7 within 60 days) + remediation bonus (+10)`, capped 0–100.

**Entry point.** The engine replays the next 240 days with today's signals decaying, and reports the first date the account reaches *Engage now*. That date is the suggested start of outreach.

**4. Time saved (hours/year) by department and use case:**
`headcount × share of time on the task × automatable share × 1,700 hours`.
Every input is an assumption shown on the dashboard so a buyer can challenge it.

## Timing phases (the trading analogy)
| Phase | Rule of thumb | What the team does |
|---|---|---|
| **Engage now** | Timing ≥ 55 and Disruption < 40 | Outreach to the economic sponsor this week |
| **Accumulate** | Momentum or Pain building, but Disruption is high or budget is not yet open | Research, warm intros, technical champion first; set a re-check date |
| **Hold** | Disruption ≥ 65, or Disruption > Momentum and > 40 | Pause outbound; monitor only |
| **Nurture** | Weak signals on every dial | Low-touch content; scan monthly |
