# Skill 02 · Scan signals

**Input:** an account or `all`. **Output:** new `signals` entries in `data/accounts.json`.

1. Search the last 90 days (first run: 12 months) for each type in `context/signals.md`:
   earnings and guidance, M&A, leadership changes, efficiency/cost targets, AI strategy statements,
   AI vendor selections, regulator action, hiring patterns, layoffs, incidents.
2. Search the **company and its global parent**. Group-level budgets often decide local spend.
3. For each new finding add `{date, type, headline, source}`. Use the event date, not the article date.
   Skip duplicates (same event, different outlet).
4. Do not search for individuals here. This scan is company-level only.
5. Run `python engine/radar.py`, then report what changed: phase moves, new entry points, new draft-queue items.
