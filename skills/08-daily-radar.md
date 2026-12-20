# Skill 08 · Daily radar (proactive mode)

Runs on a schedule: the GitHub Action in `.github/workflows/radar.yml`, or a scheduled Claude/Codex task.

1. Skill 02 for all accounts (last 7 days only).
2. Skill 07.
3. For each new draft-queue item on an account not in Hold, run skill 05.
4. Post a digest (Slack, or `output/digest-<date>.md`): what changed, the drafts waiting for approval, and upcoming entry points.
5. Never send anything. A person approves every outbound message.
