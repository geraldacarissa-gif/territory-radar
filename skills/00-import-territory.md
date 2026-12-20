# Skill 00 · Import a territory

**Input:** a CSV in `territory/` with a `company` column (optional: `website`, `vertical`, `country`).
**Output:** a profiled, scored account for every row.

**Automatic (GitHub):** commit the CSV to `territory/`. The GitHub Action runs `engine/import_territory.py`,
then rebuilds the dashboard. Needs the `OPENAI_API_KEY` repository secret.

**Local (terminal):** `python engine/import_territory.py --csv territory/<file>.csv` (add `--dry-run` to preview).

**Inside Claude Code or Codex (no API key needed):** for each row, run skills 01 → 02 → 03 with your own web search,
write the results into `data/accounts.json`, then run `python engine/radar.py`.

Rules: companies already in `data/accounts.json` are skipped unless `--refresh`. Anything that can't be sourced is
left empty and listed in the account's `assumed` field, so the dashboard labels it as an assumption.
