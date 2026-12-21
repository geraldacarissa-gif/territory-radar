# Territory Radar

**When to start the conversation, not just who to call.**

*Independent portfolio project. Not affiliated with or endorsed by OpenAI or any company shown here.*

A working territory-management tool for Account Executives, SDRs and SDR managers: monitor a territory, spot
the accounts most likely to buy and when, keep every open opportunity moving, and share what's working with the
team. It is built as a portfolio project to show three things together: **using AI well** (layered context,
automated research with sources, a learning loop), **sales craft** (timing, Challenger-style triggers,
per-executive value, account plans) and **territory and team leadership** (pipeline ownership, task routing
between SDR and AE, a weekly enablement brief and coaching notes).

It is a working beta, using
OpenAI as an example: the demo territory shows how an account team could sell
OpenAI into ANZ Large Enterprise (financial services, life sciences, retail).
The product, verticals and accounts can be swapped for any seller (a Claude example is included). It profiles each
account and its C-suite, routes fresh company signals to the right executive,
drafts outreach for each executive, and predicts each account's **entry
point**: the first date it is likely to be ready for an executive conversation.
It also **learns from the team's daily interactions** (replies, meetings,
silence, "not now") and re-ranks accounts and the day's suggested tasks.

**Live dashboard:** `https://geraldacarissa-gif.github.io/territory-radar/`

![Dashboard](docs/screenshot.png)

**How it thinks:** the reasoning behind the tool (signal-based timing, the Challenger Sale, MEDDPICC, the
learning loop and the trade-offs) is written up in **[docs/METHODOLOGY.md](docs/METHODOLOGY.md)**. The timing logic is tested
against real AI vendor decisions in **[docs/BACKTEST.md](docs/BACKTEST.md)** (with an honest reading of the result), and the
automated research was checked by hand in **[docs/DATA-CHECK.md](docs/DATA-CHECK.md)**.

**Facts vs model outputs:** sourced facts link to their source. Everything the model works out (phases, timing,
buy likelihood, entry points, task priority, fit scores, assumed interest in each executive, hours saved,
MEDDPICC hypotheses) is labelled **assumed** on the dashboard: an estimate to test, not a fact.

## The idea

Traders buy before the price moves, when the indicators say a move is coming.
Territory Radar applies the same logic to enterprise sales. Budgets move after
public signals: a strong result, a merger, a new CEO, a regulator stepping in, a
stated AI strategy. They stall when a company is absorbing a disruption.

Every account gets three dials from those signals:

| Dial | Question |
|---|---|
| **Momentum** | Is money about to be available? (earnings, M&A, AI strategy, hiring) |
| **Pain** | Is there a problem AI solves, with pressure to solve it now? (cost targets, regulator action, incidents) |
| **Disruption** | Is the company too busy to evaluate anything? (new leader's first weeks, integration, layoffs, outages) |

Signals decay with time. "Too busy" fades twice as fast as the opportunity. A
new leader's first 100 days, regulator remediation and budget-planning months
open time-bound windows. The engine replays the next 240 days and reports the
first date each account reaches **Engage now**.

See **[What the phases mean](#what-the-phases-mean)** below.

## One dashboard: public research and internal inputs, clearly labelled

Everything sits on one page, and every card, task and number says where it came from:

| | <span>Public research</span> (blue tag) | <span>Internal input</span> (purple tag) |
|---|---|---|
| **What** | Company facts, news and earnings signals, named executives, the seller's public catalog | CRM records (stage, amount, owners, next step), email outcomes, call and meeting notes |
| **Proof** | Every fact links its source, with the source's publication date and the date it was checked | Comes from your own systems; nothing here is guessed |
| **Drives** | Timing dials, phases, entry points, trigger emails, product and stakeholder fit | Priority adjustments (replies raise it, silence and objections lower it), task owners, pipeline view, SDR coaching |
| **On the dashboard** | Shown as the first timing number, e.g. `53 → 68` | Shown as the change, e.g. `+15`, and in the Pipeline, Internal inputs and Enablement cards |

**Sample internal data on the published page.** The companies, signals and executives are real and sourced.
The internal inputs on the published page are **fictional sample data** (`samples/internal/`), so a reviewer can
see the full workflow: a CRM pipeline, logged replies and objections, SDR/AE owners and coaching. Sample rows use
roles, never names, every note starts with `[SAMPLE]`, dates are relative so the demo never goes stale, and sample
interactions are never applied to a named person's assumed interest.

**Your real internal data stays private.** Put your CRM export in `private/crm.csv` and your interaction log in
`private/interactions.csv` (or let the email connector fill it with outcomes only). `private/` is git-ignored. When
those files exist, `python engine/radar.py` builds the same dashboard with your data and writes it to
`private/index.html` only, never to `docs/`, so the published page can never contain your pipeline.

| Run | Internal inputs used | Dashboard written to |
|---|---|---|
| Daily GitHub job (`--internal sample`) | Fictional sample | `docs/index.html` (published) |
| `python engine/radar.py` on your computer with files in `private/` | Your real CRM, email outcomes and notes | `private/index.html` (never committed) |
| `python engine/radar.py --internal none` | None | `docs/index.html` |

## Built for the whole team: AE, SDR and SDR manager

| Who | What they use |
|---|---|
| **Account Executive** | Territory overview and phases, pipeline with next steps, meeting prep and pilot tasks routed to them, account plans with best-fit products and executive talking points |
| **SDR** | A ranked daily task list with their name on it: trigger emails when a fresh signal lands, follow-ups on an untried channel, "switch stakeholder" after three unanswered touches |
| **SDR manager / enablement** | Manager's view: workload, urgent and overdue items, activity and pipeline per SDR and AE, and open buying windows nobody owns yet. Team enablement card: a weekly brief per account (why now, who, what to lead with, proof to bring, all sourced), coaching notes learned from outcomes, reply rates by executive and channel, the objection log, and a one-click Markdown copy of the brief (also saved as `docs/sdr-brief.md`) |

![Team enablement card](docs/screenshot-enablement.png)

## Architecture: four context layers

Modelled on a layered "AI operations system" pattern. The agent loads a small
core every session and only goes deeper when a task needs it.

```mermaid
flowchart LR
  subgraph IN1["Input 1: public research (blue tag)"]
    W[Layer 3 connector: web search<br/>announcements, results, filings] --> B[Layer 1b: company profiles + C-suite<br/>data/accounts.json<br/>source and date on every fact]
  end
  subgraph IN2["Input 2: internal input (purple tag)"]
    EM[Email outcomes<br/>connector, no content stored]
    N[Interaction notes<br/>interactions.csv]
    CRM[CRM pipeline + MEDDPICC<br/>crm.csv]
  end
  subgraph AG[How the agent thinks]
    A[Layer 1: core context<br/>+ seller catalog]
    F[Layer 4: skills 00-10]
    C[Layer 2: persona triggers<br/>Challenger, MEDDPICC]
  end
  B --> C
  A --> C
  F --> C
  B --> D[Engine<br/>engine/radar.py<br/>scores, timing, tasks]
  C --> D
  EM --> L[Learning loop<br/>engine/learning.py]
  N --> L
  L --> D
  CRM --> D
  D --> G[["ONE dashboard<br/>public and internal items tagged,<br/>model outputs labelled assumed"]]
  style IN1 fill:#e3efff,stroke:#3b82f6
  style IN2 fill:#efe7ff,stroke:#8b5cf6
  style AG fill:#f5f5f5,stroke:#999
  style G fill:#fff7d6,stroke:#d4a106,stroke-width:2px
```

Internal input comes from one of two places, so the same dashboard is built either way: the published page
(`docs/index.html`) uses the labelled fictional set in `samples/internal/`, and a run with your real data in
git-ignored `private/` writes `private/index.html`, which is never committed.

| Folder | What's in it |
|---|---|
| `CLAUDE.md` / `AGENTS.md` | Operating instructions for Claude Code or Codex |
| `context/` | Brief, target verticals (from OpenAI's Sydney job descriptions), signal taxonomy, scoring, offering, a tone-of-voice template, rules, stack, account index |
| `accounts/<slug>/` | Company profile (ABN, employees, AU/regional/global HQ), C-suite personas, Challenger triggers and ROI per role, drafts, log |
| `skills/` | 00 import territory · 01 profile · 02 scan signals · 03 map C-suite · 04 persona triggers · 05 draft outreach · 06 mock interaction · 07 score and time · 08 daily radar · 09 log interactions · 10 build or switch seller |
| `engine/learning.py` | The learning loop: turns logged interactions into engagement, timing shifts, learned stakeholder interest, learned signal weights and follow-up tasks |
| `engine/connectors/email_imap.py` | Email connector: imports sent and received sales emails as interaction outcomes (no content stored) |
| `seller/` | What's being sold: one catalog file per seller (`openai.json`, `anthropic.json`), picked by `seller/config.json` |
| `engine/seller.py` | Fits the seller's products to each organisation (layer 1) and each executive (layer 2) |
| `engine/build_seller.py` | Researches any seller's public catalog into a new `seller/<id>.json` |
| `interactions/TEMPLATE.csv` | Column layout for the interaction log (the real log lives in git-ignored `private/`) |
| `engine/radar.py` | Scores, phases, entry points, time-saved model; builds the dashboard (Python standard library only) |
| `engine/import_territory.py` | Researches every new company in a territory CSV and adds it to the radar |
| `engine/refresh.py` | Daily web scan for new company signals via the OpenAI Responses API |
| `territory/` | Your territory lists (CSV). Uploading one triggers research |
| `.github/workflows/radar.yml` | Runs when a territory CSV is uploaded and every weekday morning: research, re-score, republish |

## The territory (five real accounts, public sources)

| Account | Vertical | Phase (20 Dec 2026) | Predicted entry point | Why |
|---|---|---|---|---|
| AIG Australia | Insurance | Accumulate | 22 Jan 2027 | Group AI push and strong results, ASIC complaints case, new CEO (2 Dec) |
| Commonwealth Bank | Banking | Accumulate · **existing OpenAI customer** | 3 Feb 2027 | Expansion play: new CIO/CTO split, new CFO from 1 Mar 2027 |
| Woolworths Group | Retail | Accumulate | 3 Feb 2027 | Record FY26, new transformation chief owns customer AI; Google runs Olive |
| CSL | Life sciences | Nurture → window opens | 29 Mar 2027 | Restructure, new CEO from 1 Feb 2027 (future-dated signal) |
| Mars Australia | Consumer goods | Accumulate | none in 240 days | Private; Google chosen globally; Kellanova integration |

Each account has a generated `company.md` (ABN, employees, revenue, AU/regional/global HQ, signals) and
`stakeholders.md` (named executives with a source link and a status: **confirmed** from the company's own pages,
**verify** from recent trade press, **unconfirmed** when only an old mention exists (shown as "last public name"), **not published** when the company names no one), plus a hand-written `triggers.md` with Challenger ROI per executive.
Company totals are reported figures with sources. Department splits are marked reported or estimate one by one; assumed interest per executive and publishing channels are model estimates and labelled that way. Every fact shows its source, the source's publication date and the date it was checked.

## What the phases mean

Every account sits in one of four phases, recalculated each time the radar runs.

| Phase | Plain-English meaning | What you do | Rule in the engine |
|---|---|---|---|
| **Engage now** | The window is open: budget signals are strong, there's a clear problem, and the company has bandwidth to evaluate something new. | Contact the economic sponsor this week with the trigger and a specific ask. | Timing ≥ 55 **and** Disruption < 40 |
| **Accumulate** | A reason to buy is building, but it's too early to pitch the executive. Growth, budget or pain signals are rising, yet the company is busy (a new leader's first weeks, a regulator case) or the budget window isn't open. | Invest effort now, below the executive: find the technical champion, get warm introductions, build the business case, so you're ready when the window opens. | Momentum **or** Pain ≥ 45, not yet Engage now |
| **Nurture** | No strong reason to buy yet. Signals are weak on every dial, so heavy outreach would be early. | Light touch: relevant content, stay visible, let the radar watch. If an entry point is shown (e.g. a new CEO starting), prepare before that date. | Momentum **and** Pain both < 45 |
| **Hold** | Too busy right now. A disruption (outage, integration, layoffs) outweighs everything else. | Pause outbound; monitor only. No drafts are generated. | Disruption ≥ 65, or Disruption > Momentum and > 40 |

**Accumulate vs Nurture in one line:** Accumulate means *"the move is coming, build your position now"*;
Nurture means *"nothing is moving yet, keep it light"*. A trader accumulates a position before the price moves,
and simply keeps watching a stock that's going nowhere.

**Entry point** is the date the engine predicts an account will reach *Engage now* if today's signals play out
(old news fades, "too busy" fades faster, a new leader's first-100-days and budget-planning windows open).
Example: CSL is *Nurture* today, but its new CEO starts on 1 Feb 2027, so its entry point is 29 Mar 2027.

## Upload your own territory

1. Copy `territory/TEMPLATE.csv` (or make a CSV in Excel / Google Sheets and save as CSV). Only `company` is required;
   `website`, `vertical` and `country` help the research find the right entity.

   ```csv
   company,website,vertical,country
   Suncorp Group,suncorpgroup.com.au,Financial services & insurance,AU
   Medibank,medibank.com.au,Financial services & insurance,AU
   ```
2. On GitHub, open the `territory` folder → **Add file → Upload files** → drop your CSV → **Commit changes**.
3. The **Territory radar** action starts automatically (see the **Actions** tab). For each company that isn't already
   on the radar it researches the ABN, revenue, employees, head offices, recent signals and named C-suite (with
   sources), labels anything it can't find as an assumption, scores the account and republishes the dashboard.
   A handful of companies takes a few minutes.
4. Refresh your dashboard link.

You need the `OPENAI_API_KEY` secret set up once (step 6 below). Without it, the action still rebuilds the dashboard
but can't research new companies.

**Other ways to run it**
- Terminal: `python engine/import_territory.py --csv territory/my_territory.csv` (`--dry-run` to preview, `--refresh` to re-research).
- Claude Code or Codex: open the folder and say `import territory`; the agent uses its own web search, no API key needed.

## Sell any product: swap the seller

OpenAI is the example seller. Everything product-specific lives in one file per seller in `seller/`:

- **Product catalog:** every product or service, its primary use case, the functions it serves, its benefits, and
  the company events that make it timely (each with a public source).
- **Proof points:** certifications and data residency, e.g. ISO/IEC 27001, ISO/IEC 42001, SOC 2, Australian residency.
- **What each executive cares about:** CEO, CFO, CIO/CTO, Chief Digital Officer, Chief Risk Officer and CISO,
  with the metric they're judged on, the proof to bring and the products to lead with.
- **Known relationships** with accounts (existing customer, parent company is a customer), with sources.

Two sellers are included: `openai` (ChatGPT Enterprise, ChatGPT Business, Codex, API Platform, Frontier) and
`anthropic` (Claude Enterprise, Claude Team, Claude Code, Claude Platform, Claude Security, and the financial
services and life sciences packages). Both were compiled from public pages on 20 Dec 2026; verify before quoting.

**Switch:** set `seller/config.json` to `{"active": "anthropic"}` (on GitHub: **Settings → Secrets and variables →
Actions → Variables → New variable** `SELLER` = `anthropic`), or run `python engine/radar.py --seller anthropic`.

**Add your own:** `python engine/build_seller.py "Salesforce" --focus "Agentforce"` (needs the OpenAI key), or in
Claude Code / Codex say `build seller Salesforce`. Review the draft file, then switch to it.

What the engine does with it:

| Layer | What you see | How it's worked out |
|---|---|---|
| **1. Organisational fit** | Each account's best-fit products, with a score and the reasons | 40 × share of the account's modelled hours in functions the product serves + 20 industry match + 20 × how strongly recent signals favour it + 20 × AI maturity − 10 for workspace products where the account already uses another AI vendor |
| **2. Stakeholder fit** | On every executive card: the product to lead with, the benefit, what they care about, and the proof to bring | The role's own priority list, taking the first product that fits the organisation (score ≥ 40) |

Example: with `anthropic` active, every account gets a **CISO** persona whose lead product is Claude Security and
whose proof points are ISO/IEC 27001, ISO/IEC 42001, SOC 2 Type II and audit logs. With `openai` active, the same
CISO is shown ChatGPT Enterprise with ISO/IEC 27001/27017/27018/27701, ISO/IEC 42001, SOC 2 and Australian data
residency. CISOs are named where public (CBA, Woolworths, Mars); AIG and CSL don't publish one, so those cards say so.

The relationship also changes per seller: AIG's global parent works with Anthropic, so it's a *competing vendor*
account for OpenAI and an *expansion through the group* account for Anthropic.

## Daily refresh

> **Status: paused.** The scheduled job is switched off (Actions → Territory radar shows *Disabled*) and the OpenAI
> key it used has been revoked, after one month's research and scans went past the planned budget. The dashboard on this page is
> the last good build and is still dated and sourced. Nothing calls a paid API until the owner turns it back on.
> See **Spend safety** below before you do.

When it is on, the **Territory radar** GitHub Action runs **every day at 07:17 Sydney time**:

1. Researches any company in `territory/*.csv` that isn't profiled yet.
2. Scans the web for new company signals from the last two days (earnings, M&A, new executives, regulator
   action, AI announcements).
3. Re-scores every account for today's date with the active seller, rebuilds the dashboard and commits it, so the
   public page is fresh each morning.

Steps 1 and 2 need the `OPENAI_API_KEY` secret; without it, step 3 still runs daily (timing still moves as signals
age and windows open). Run it any time from **Actions → Territory radar → Run workflow**. Locally, run
`python engine/refresh.py --days 2 && python engine/radar.py` each morning, or schedule it with cron / Task Scheduler.

### Spend safety: set a hard cap before you switch it on

Research and news scans call the OpenAI API, so they cost money. A loose limit is easy to overshoot, because the
provider checks usage with a delay. To make the tool stop when the money stops:

1. **Prepaid credit only, auto-recharge off.** platform.openai.com → **Settings → Billing**: buy a small credit
   (e.g. US$10) and turn **auto recharge off**. When the credit runs out, calls fail instead of billing you.
2. **Project budget.** Put the key in its own project and set a monthly budget for it under **Settings → Limits**.
3. **Keep a margin.** Usage is counted with a lag, so set the cap a little below what you are willing to spend.
4. **Switch it back on deliberately.** Create a new key and save it as the `OPENAI_API_KEY` secret, then **Actions → Territory radar →
   ⋯ → Enable workflow**. Run it once by hand (**Run workflow**) and check the spend before leaving the schedule on.

Without a key the engine still works: `python engine/radar.py` re-scores every account from the data already in
the repository, and Claude Code or Codex can research a company with their own web search (`add account <company>`).

## See the organisations in your territory

The dashboard has an **Organisations in the territory** table listing every company in every CSV in `territory/`,
with a search box. **Profiled** companies are scored and open their account page when clicked. **Queued** companies
are waiting for the research job (they need the `OPENAI_API_KEY` secret, or run `import territory` in Claude Code
or Codex). `territory/anz-enterprise-watchlist.csv` is a starter list of 15 more ANZ enterprises; delete it or
replace it with your own.

## The learning loop: daily interactions change the priority

Public signals say when a company *could* be ready. What the AE or SDR hears every day says whether it *is*.
Each touch goes in the interaction log as one row: date, account, role, channel, outcome.

| What happened | Outcome | What the radar does next morning |
|---|---|---|
| You reached out | `outreach_sent` | Starts a 7-day clock |
| No reply after 7 days | `no_response` (inferred) | Small timing drop; follow-up task on a channel you haven't tried. After 3 unanswered touches: "switch to the warmest other executive" |
| They replied positively / referred you | `positive_reply`, `referral` | Engagement and timing up; "reply and propose a time" or "contact the person they referred you to" |
| Meeting booked or held | `meeting_booked`, `meeting_held` | Big timing boost, and the account can reach **Engage now** even while "busy" (they're making time for you); prep brief or recap task |
| "Not now, come back in March" | `not_now` + `revisit_on` | Account goes to **Hold** until that date, then a re-engagement task appears 14 days before |
| "We already use X" / "no budget" / "not interested" | `objection_*`, `not_interested` | Timing and engagement drop |
| "Don't contact me" | `do_not_contact` | That person is removed from every queue |

The engine also learns across the territory:
- **Assumed interest** in each executive moves from the model's starting estimate towards what each executive's own responses show.
- **Signal weights** shift: signal types that came before positive replies count for more on every account,
  types that came before silence count for less (between 0.6× and 1.5×, moving slowly so one reply can't swing it).
- **Today's suggested tasks** ranks everything across accounts: `0.5 × task urgency + 0.3 × timing + 0.2 × buy likelihood`.

**Privacy by design.** Interactions are customer information, so the real log lives in `private/interactions.csv`, which is
git-ignored. When `python engine/radar.py` finds it (or `private/crm.csv`), it writes the dashboard to `private/index.html`
and leaves `docs/` untouched. The published page runs the same loop on fictional sample data from `samples/internal/`.

**Logging a touch:** add a row to `private/interactions.csv` (copy `interactions/TEMPLATE.csv`), or in Claude Code /
Codex say `log csl-limited CFO positive_reply`, or let the email connector do it.

## Connect your email

Two ways, both store only the outcome (date, account, role, outcome), never subjects, bodies or addresses:

1. **Claude or Codex with a Gmail or Outlook connector (recommended).** Connect your mailbox in the app, open this
   folder and say `sync email`. The agent follows `skills/09-log-interactions.md`.
2. **Terminal, any IMAP mailbox** (Gmail with an app password, Outlook.com, iCloud):
   ```bash
   export EMAIL_USER=you@example.com EMAIL_APP_PASSWORD=...   # in your shell only, never in a file here
   python engine/connectors/email_imap.py --days 14 --dry-run  # preview
   python engine/connectors/email_imap.py --days 14            # append to private/interactions.csv
   python engine/radar.py                                      # re-score; opens private/index.html
   ```
   It matches emails to accounts by the `website` domain in your territory CSV. Add `private/contacts.csv`
   (`email,account,role`) to attribute emails to a specific executive. Microsoft 365 work mailboxes usually block
   IMAP passwords, so use option 1 there.

Replies are classified by simple phrase rules (calendar invite → meeting booked, "next quarter" → not now with a
revisit date, "we already use" → incumbent objection, auto-replies ignored). You can correct any row by hand.

**Roadmap connectors:** CRM (Salesforce or HubSpot) to read activities instead of email, LinkedIn activity via
Sales Navigator exports, and Slack to post the morning task list to the team.

## Make it functional: checklist

| Step | Where | What it unlocks |
|---|---|---|
| Turn on GitHub Pages (main, `/docs`) | Repository **Settings → Pages** | The public dashboard link |
| Workflow permissions: Read and write | **Settings → Actions → General** | The daily job can save its results |
| Set a hard spend cap (prepaid credit, auto-recharge off) | platform.openai.com **Settings → Billing / Limits** | The job stops when the credit stops (see **Spend safety**) |
| Add `OPENAI_API_KEY` secret | **Settings → Secrets and variables → Actions** | Research for queued companies and the daily news scan |
| Enable the workflow (currently disabled) | **Actions → Territory radar → ⋯ → Enable workflow** | The daily refresh runs again |
| Optional: add a `SELLER` variable (e.g. `anthropic`) | **Settings → Secrets and variables → Actions → Variables** | Sell a different product without editing files |
| Run **Actions → Territory radar → Run workflow** | **Actions** tab | First research run; queued organisations become profiled |
| Add `private/crm.csv` and `private/interactions.csv`, run `python engine/radar.py` | Your computer (Python 3.10+) | The dashboard with your real pipeline and interactions, in `private/index.html` |
| Connect your email (above) | Claude / Codex connector, or terminal | Interactions logged automatically |

For a real team (not a portfolio), make a **private** copy of this repository so the interaction log can be
committed and the daily job can learn from it in the cloud.

## Publish it on GitHub (no coding needed)

1. **Create the repository.** Sign in at github.com → **+** (top right) → **New repository** → name it
   `territory-radar` → **Public** → leave "Add a README" unticked → **Create repository**.
2. **Upload the files.** On the new repository page click **uploading an existing file**. Unzip `territory-radar.zip`
   on your computer, open the `territory-radar` folder, select **everything inside it** and drag it onto the page.
   Then click **Commit changes**.
   - The `.github` folder is hidden on Mac and Windows. On Mac press **Cmd + Shift + .** in Finder to show it;
     on Windows tick **View → Hidden items**. If it doesn't upload, create it by hand: **Add file → Create new file**,
     type `.github/workflows/radar.yml` as the name, and paste in that file's contents.
3. **Turn on the public page.** **Settings → Pages** → Source: **Deploy from a branch** → Branch: **main**, folder:
   **/docs** → **Save**. After a minute or two your link is `https://<your-username>.github.io/territory-radar/`.
4. **Let the robot save its work.** **Settings → Actions → General → Workflow permissions** → choose
   **Read and write permissions** → **Save**.
5. **Put your link in the README.** Edit `README.md` (pencil icon) and replace `<your-github-username>` near the top.
6. **Optional: switch on research.** Create an API key at platform.openai.com, then in the repository
   **Settings → Secrets and variables → Actions → New repository secret**: name `OPENAI_API_KEY`, paste the key.
   Optionally add a variable `OPENAI_MODEL` (default `gpt-5.5`). Never paste the key anywhere else.
   Set a hard spend cap first (see **Spend safety**).
7. **Test it.** **Actions → Territory radar → Run workflow**. A green tick means it worked.

## Run it locally

```bash
python engine/radar.py                      # score and rebuild docs/index.html
python engine/radar.py --as-of 2027-02-15   # replay a future date
python engine/import_territory.py --dry-run # see what a territory import would research
python engine/refresh.py --dry-run          # see the daily signal-scan prompt
```

In Claude Code or Codex, open the folder and ask: `import territory`, `scan all`,
`triggers csl-limited CFO`, `draft woolworths-group CFO`, `score`.

## Guardrails
- Every fact has a source and a date; assumptions are labelled as assumptions.
- People are profiled from **public, professional** information only (official announcements, earnings calls,
  talks, professional posts). No personal social accounts, contact details or private life. Monitoring is
  company-level.
- Drafts only. A person approves every message.

## Limits of the beta
Scores are heuristics with stated weights, not a trained model. Company totals (employees, revenue) are reported figures with sources; where a company publishes a function's size it's used and marked *reported* (e.g. CBA's 16,000+ customer-facing staff, Woolworths' ~10,000 support-office staff), and every other department split is marked *estimate*. Time-share and automatable percentages are always estimates.
Engagement starts at a neutral baseline until real interactions are logged (mock role-plays stay in the git-ignored `private/` folder).
The learning loop uses transparent rules and slow-moving weights, not a trained model; with a few weeks of real
outcomes the weights become meaningful. Email classification uses phrase rules and can be wrong, so check new rows.
Seller catalogs are compiled from public pages and dated; product names and certifications change, so verify before
quoting. Product fit uses keyword matching between product functions and the modelled departments. The hand-written
`triggers.md` files and account plays were written for the OpenAI example; other sellers get generated plays.
