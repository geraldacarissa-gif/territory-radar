# Signal taxonomy (what the radar looks for)

Each signal is stored in `data/accounts.json` with: date, type, headline,
source URL, and an **effect** on three dials.

| Dial | Meaning |
|---|---|
| **Momentum** (growth & budget) | Is money about to be available? |
| **Pain** (urgency) | Is there a problem AI clearly solves, with pressure to solve it now? |
| **Disruption** (bandwidth) | Is the company too busy to evaluate a new vendor right now? |

| Signal type | Momentum | Pain | Disruption | Half-life (days) |
|---|---|---|---|---|
| Earnings up / record profit | +3 | 0 | 0 | 120 |
| Revenue or premium growth guidance | +2 | 0 | 0 | 120 |
| M&A announced (acquirer) | +3 | +2 | +1 | 180 |
| M&A closing / integration underway | +1 | +2 | +3 | 120 |
| New CEO / CTO / CIO / CFO | +2 | +1 | +3 (fades fast) | 90 |
| Efficiency or cost target announced | +1 | +3 | 0 | 240 |
| AI strategy stated by leadership | +3 | +1 | 0 | 240 |
| AI vendor already chosen (incumbent) | +1 | 0 | +1 | 365 |
| Regulator action / enforcement | 0 | +3 | +2 | 180 |
| Hiring for AI / data / engineering | +2 | +1 | 0 | 90 |
| Layoffs / hiring freeze | -2 | +1 | +2 | 120 |
| Major incident / outage / breach | 0 | +3 | +3 | 60 |
| Budget planning window open | +2 | 0 | -1 | 45 |

**Recency:** a signal's effect decays by half every half-life. A record
result from 11 months ago is mostly noise; a new CEO announced last week is
loud, and the "too busy" part of it fades first.

**Special windows** (applied by the engine):
- **New leader's first 100 days:** from day 45 to day 150 after a new CEO/CTO/CIO/CFO
  starts, momentum gets +2. They re-cut priorities and budgets in that period.
- **Regulator remediation:** from day 30 to day 180 after regulator action, timing
  gets +10. Remediation work is funded outside the normal budget cycle.
- **"Too busy" fades twice as fast** as the opportunity a signal creates.

**Budget windows** (added automatically by the engine):
- ANZ financial year July–June → planning roughly **February–May**.
- US-parented groups on calendar years → planning roughly **September–November**.
