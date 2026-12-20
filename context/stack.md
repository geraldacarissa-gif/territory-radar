# Stack

| Tool | Used for |
|---|---|
| Claude Code or Codex | Runs the skills against this folder |
| Web search (built into either agent, or the OpenAI Responses API) | Signal scanning and profile research |
| `engine/radar.py` (Python, standard library only) | Scores, phases, time-saved model, builds the dashboard |
| GitHub Pages (`docs/`) | Public dashboard link |
| GitHub Actions (`.github/workflows/radar.yml`) | Daily scheduled refresh |
| Slack (optional) | Post the daily "what changed" digest to the team |
