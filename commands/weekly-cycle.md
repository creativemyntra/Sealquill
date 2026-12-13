---
description: "Run the weekly LinkedIn cycle up to the next gate: reach review, release watch, trend scout, plan (Gate A), then after approval drafts, visuals and review pack (Gate B). Publishing only when they ask."
argument-hint: "[monday YYYY-MM-DD]"
---

Run the LinkedIn content workflow for the week of $ARGUMENTS (default: the coming
Monday). Use the `workflow-state` skill. Work out where the week stands with
`python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/state_cli.py" summary` and `list --week <monday>`,
then run only the stages that are due, in order, each as its own subagent:

1. `reach-analyst` (if `reach_cli.py start` lists posts out since the last
   review; it reads in Chrome only in this live session, never on a schedule)
2. `release-watcher`
3. `trend-scout`
4. `content-strategist` -> stop at Gate A: show the plan; the owner types
   `approve plan <monday>`.
5. After Gate A: `post-writer` and `longform-writer` (only for items of
   their types), then `visual-designer`, then `compliance-reviewer` -> stop
   at Gate B: show the review pack; the owner types `approve <ITEM-ID>` per item.
6. `publisher` only when the owner asks to schedule, in their own words.

After each stage run `state_cli.py check <stage> --week <monday>`; if it
fails, report what's missing instead of moving on. Never say something is
approved unless the approval hook recorded it.
