# Territory Radar

**When to start the conversation, not just who to call.**

A working beta of a territory-planning tool for selling OpenAI into ANZ Large
Enterprise (financial services, life sciences, retail). It profiles each
account and its C-suite, routes fresh company signals to the right executive,
drafts outreach for each executive, and predicts each account's **entry
point**: the first date it is likely to be ready for an executive conversation.

**Live dashboard:** `https://geraldacarissa-gif.github.io/territory-radar/`

![Dashboard](docs/screenshot.png)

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

## Architecture: four context layers

Modelled on a layered "AI operations system" pattern. The agent loads a small
core every session and only goes deeper when a task needs it.

```mermaid
flowchart LR
  A[Layer 1: Core context<br/>context/*.md] --> B[Layer 1b: Company profile<br/>accounts/slug/company.md<br/>stakeholders/*.md]
  B --> C[Layer 2: Persona triggers<br/>Challenger ROI, drafts]
  C --> D[Engine<br/>engine/radar.py]
  E[Layer 3: Connectors<br/>web search, Slack, CRM] --> B
  F[Layer 4: Skills<br/>skills/01–08] --> B & C
  D --> G[Dashboard<br/>docs/index.html]
```

| Folder | What's in it |
|---|---|
| `CLAUDE.md` / `AGENTS.md` | Operating instructions for Claude Code or Codex |
| `context/` | Brief, target verticals (from OpenAI's Sydney job descriptions), signal taxonomy, scoring, offering, a tone-of-voice template, rules, stack, account index |
| `accounts/<slug>/` | Company profile (ABN, employees, AU/regional/global HQ), C-suite personas, Challenger triggers and ROI per role, drafts, log |
| `skills/` | 00 import territory · 01 profile · 02 scan signals · 03 map C-suite · 04 persona triggers · 05 draft outreach · 06 mock interaction · 07 score and time · 08 daily radar |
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
**verify** from trade press, **assumption** if not found), plus a hand-written `triggers.md` with Challenger ROI per executive.
Departmental headcounts, interest probabilities and activity levels are estimates and are labelled that way.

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
Scores are heuristics with stated weights, not a trained model. Departmental headcounts are illustrative.
Engagement starts at a neutral baseline until real interactions are logged (mock role-plays stay in the git-ignored `private/` folder).
