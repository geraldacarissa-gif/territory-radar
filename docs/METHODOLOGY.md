# Methodology and design rationale

How Territory Radar thinks, and why it's built this way. The README covers how to use it; this page covers
the reasoning: the sales methods underneath it, how each one shows up in the tool, and the trade-offs.

## 1. The problem it solves

An enterprise territory has more accounts than one AE and a couple of SDRs can work properly. Most teams fall
into one of two habits: spread effort evenly (everyone gets a sequence, nobody gets a real point of view) or
chase whoever replied last. Both ignore the question that matters most in enterprise sales: **is this account
ready to buy now, and if not, when?**

Territory Radar is built around that question. It answers three things for every account, every morning:

| Question | Answered by | Method |
|---|---|---|
| **When** should we engage? | Timing dials, phases, predicted entry point | Signal-based timing (section 2) |
| **What** do we say, and to whom? | Executive map, Teach / Tailor / Take control per role, trigger emails | Challenger Sale (section 3) |
| **Is it real**, and what's missing? | MEDDPICC card, pipeline, qualification tasks | MEDDPICC (section 4) |

Then it closes the loop: what the team learns from each touch changes tomorrow's ranking (section 5), and the
SDR manager gets the patterns in a form they can coach from (section 6).

## 2. Timing: buy before the move, not after

The core idea comes from trading. A trader doesn't buy because a stock is good; they buy when the indicators say
a move is coming, and they stay out when the market is too volatile to read. Budgets behave the same way. They
move after public events (a strong result, a merger, a new CEO, a regulator stepping in, a stated AI strategy)
and they freeze while a company absorbs a disruption (an outage, an integration, layoffs).

So every account gets three dials, built only from public signals with sources:

- **Momentum**: is money about to be available? (earnings, M&A, AI strategy, hiring)
- **Pain**: is there a problem the product solves, with pressure to solve it now? (cost targets, regulator action, incidents)
- **Disruption**: is the company too busy to evaluate anything? (a new leader's first weeks, integrations, layoffs)

Signals decay over time, and "too busy" fades twice as fast as the opportunity, because companies recover
attention faster than they lose budget. Known windows are modelled explicitly: a new executive's first 100
days, regulator remediation funding, and the budget-planning months. The engine then replays the next 240 days
and reports the first date each account reaches **Engage now**: the entry point.

The four phases turn that into behaviour:

| Phase | Meaning | What the team does |
|---|---|---|
| Engage now | The window is open | Executive outreach this week, with the trigger and a specific ask |
| Accumulate | A reason to buy is building, but it's not time to pitch | Build position below the executive: champion, introductions, business case |
| Nurture | Nothing is moving | Light touch; let the radar watch |
| Hold | Too busy | Pause outbound; no drafts are generated |

**Why this matters:** it stops the team burning a good account by pitching into a bad week, and it gives
the SDR something better to do with an Accumulate account than another generic follow-up.

## 3. The Challenger Sale: earn the meeting with an insight

The Challenger model (Dixon and Adamson) says the best enterprise sellers don't win by relationships alone;
they **teach** the customer something new about their business, **tailor** it to what each stakeholder is
measured on, and **take control** of the next step. Territory Radar builds each of those into the workflow:

| Challenger step | Where it lives in the tool |
|---|---|
| **The trigger** (why talk now) | Fresh public signals are routed to the executive who owns that problem: a regulator action goes to the Chief Risk Officer, an efficiency target to the CFO, an AI strategy announcement to the CIO. That routed signal is the reason for the email. |
| **Teach** (commercial insight) | Each executive card carries a reframe for that role, e.g. for the CFO: "the real cost of the status quo isn't the licence, it's the hours you keep paying for". Deeper, account-specific insights live in `accounts/<slug>/triggers.md`. |
| **Tailor** (to the person) | Stakeholder fit: which product to lead with for that role at that company, what the role is measured on, and the proof point that matters to them (a CISO gets certifications and data residency, a CFO gets payback). The time-saved model puts the size of the prize in their function's own hours. |
| **Take control** (constructive tension) | Each role has a specific next step to propose (a payback model on one team, a scoped pilot, a controls review), and the account's next step changes with the phase. |

The weekly SDR brief is written in the same order: why now, Teach, Tailor, Take control.

**A deliberate choice:** the Challenger content is generated from public information only. A Challenger
insight that relied on private data about a person would be creepy and against the rules of this tool
(`context/rules.md`). People are profiled only from public, professional sources, and "relevance" estimates how
well the offer fits a role's stated priorities. The dashboard calls it **assumed interest (model estimate)**:
it is never a rating of the person or a measure of what they actually think.

## 4. MEDDPICC: separate what we think from what we know

MEDDPICC (Metrics, Economic buyer, Decision criteria, Decision process, Paper process, Identify pain,
Champion, Competition) is the qualification standard for complex deals. The tool's design principle is that
**public research can only ever produce a hypothesis; only the customer can confirm a letter.** That is the
same line the dashboard draws between public research and internal inputs.

| Letter | Public hypothesis (outside-in, before the first meeting) | Confirmed by (inside-out, from the team's notes) |
|---|---|---|
| **M**etrics | Modelled hours saved in the functions the product serves | The KPI the buyer agrees to be measured on |
| **E**conomic buyer | Likely the CFO or CEO, named from public sources | Who actually signs, from discovery |
| **D**ecision criteria | What each executive role typically cares about | The customer's stated criteria |
| **D**ecision process | A typical path: champion pilot, security and risk review, business case | The real steps and dates |
| **P**aper process | A security and risk review, heavier in regulated industries | Procurement, legal and security steps as described by the customer |
| **I**dentify pain | Pain signals: regulator action, cost targets, incidents | The pain the customer describes in their own words |
| **C**hampion | The executive who owns the technology agenda | Someone who is actively selling internally |
| **C**ompetition | AI vendors the account already uses, from public reporting | Who else is in the evaluation, including "do nothing" |

Each account shows the eight letters with their status (hypothesis, confirmed or gap). Once an opportunity is
open in the CRM, every unconfirmed letter becomes a qualification task for the AE, starting with the economic
buyer and the pain. The pipeline shows how many letters are confirmed, so a manager can see at a glance which
deals are real and which are hope.

**Why both methods:** Challenger is how you create and win the conversation; MEDDPICC is how you know the deal is
real. Public research powers the first, and gives the second a head start. Neither replaces talking to the customer.

## 5. The learning loop: the territory teaches the model

Public signals say when an account *should* be ready. The team's interactions say whether it *is*. Each logged
touch (by hand, from the CRM, or as an outcome-only import from email) changes the next morning's view:

- Replies, meetings and referrals raise engagement and timing. A customer making time for you overrides "too busy".
- Silence lowers it slightly and queues a follow-up on a channel not yet tried; three unanswered touches suggest switching to the warmest other executive.
- "Not now, come back in March" holds the account until then and queues a re-engagement task.
- Signal weights learn: signal types that came before positive replies count for more across the territory, and types that came before silence count for less (0.6× to 1.5×, moving slowly so one reply can't swing it).

On the dashboard every number shows both views, for example timing `38 → 52`: public research alone, then with
internal inputs. That keeps the model honest. If internal inputs constantly overrule the public model, the
signals are wrong; if they never move it, nobody is logging.

## 6. Built for a team, not just a seller

| Role | What the tool does for them |
|---|---|
| **AE** | Prioritised territory, pipeline with next steps, MEDDPICC gaps as tasks, meeting prep, account plans |
| **SDR** | A ranked daily task list with their name on it: trigger emails when a signal lands, follow-ups, stakeholder switches |
| **SDR manager / enablement** | A weekly brief to share (why now, Teach, Tailor, Take control, all sourced), coaching notes from outcomes, reply rates by executive and channel, the objection log |

Tasks are routed by ownership: SDRs own first touches and follow-ups; the AE owns meetings, pilots,
qualification and open opportunities. That handover rule is the same one most enterprise teams run.

## 7. Using AI responsibly

- **Sources over fluency.** Every public fact carries its source link, the source's publication date and the date
  it was checked. A fact without a source is labelled an assumption. Names from old sources are shown as
  "last public name, not confirmed".
- **Drafts only.** The tool writes drafts and suggests tasks. A person approves every message; nothing is sent.
- **Customer data stays private.** Real CRM data, interactions and email outcomes live only in a git-ignored
  `private/` folder and build a private copy of the dashboard. The published page uses clearly labelled sample
  data that uses roles, never names.
- **Layered context.** The AI agent loads a small core every session and only goes deeper when a task needs it
  (see the README's architecture section). That keeps answers grounded and cheap to run.
- **Swappable seller.** OpenAI is only the example. The catalog, stakeholder fit and proof points rebuild for any
  product, which is how the logic can be reused in any enterprise sales role.

- **Facts vs model outputs.** Everything the model works out (phases, timing, buy likelihood, entry points, task
  priority, fit scores, assumed interest, hours saved, MEDDPICC hypotheses) carries an **assumed** label, so a
  reader can always tell a sourced fact from an estimate.

## 8. Does the timing logic work? A first backtest

`engine/backtest.py` takes every public AI vendor decision in the data (13 of them), rebuilds each account from
only the news published before that date, and checks what the radar would have said in the 90 days before.
The full table is in [BACKTEST.md](BACKTEST.md). The honest result: where the research had enough earlier news,
the radar flagged every account (Engage now or Accumulate) ahead of its decision, with a median lead of about
three months. But it also flags almost every well-covered account on an ordinary week, so the phase doesn't
yet separate "about to buy" from "busy and newsworthy". That points to the next calibration step: make
Accumulate harder to reach and rank within it, then re-test on the team's own wins and losses. Showing that
limit is deliberate: a model you can't falsify isn't worth trusting.

## 9. Trade-offs and limits

- The timing weights are hand-set from sales experience, not trained on win/loss data. The learning loop is the
  path to calibrating them, and it needs a few months of real logged outcomes.
- Public signals favour large, well-covered companies. Private or quiet companies will look like Nurture even
  when they're ready, so the tool should never be the only input.
- Department splits and time-saved figures are modelled estimates and are labelled that way. They exist to start
  a business-case conversation, not to end one.
- The automated research can be wrong (for example, a CEO change it hasn't caught up with). Every fact is linked
  so a person can check it in one click, and corrections go into `context/rules.md` so the next run remembers.
