---
description: "Run the weekly LinkedIn cycle up to the next gate: reach review, release watch, trend scout, plan (Gate A), then after approval drafts, visuals and review pack (Gate B). Publishing only when they ask."
argument-hint: "[monday YYYY-MM-DD]"
---

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

Run the LinkedIn content workflow for the week of $ARGUMENTS (default: the coming
Monday). Use the `workflow-state` skill. Work out where the week stands with
`python3 -I "$LWC/state_cli.py" summary` and `list --week <monday>`,
then run only the stages that are due, in order, each as its own subagent.

If subagents aren't available here (chat on claude.ai web, desktop or mobile
loads no agents), run the same stages yourself, one at a time, in the same
order and with the same stops: load the skill each agent uses (see its file
under `agents/` in the plugin, or the stage skills: trend-research,
content-planning, post-drafting, the visual skills and content-rules) and do
that stage's work before moving on. Stop at Gate A and Gate B exactly as
below. In chat, step 6 never schedules: `state_cli.py guard-check` exits 4, so
the owner gets the approved text and files to post by hand.

Stages:

1. `reach-analyst` (if `reach_cli.py start` lists posts out since the last
   review; it reads in Chrome only in this live session, never on a schedule)
2. `release-watcher`
3. `trend-scout`
4. `content-strategist` -> stop at Gate A: show the plan; the owner types
   `approve plan <monday>`.
5. After Gate A: `post-writer` and `longform-writer` (only for items of
   their types), then `visual-designer`, then `compliance-reviewer` -> stop
   at Gate B: show the review pack; the owner types `approve <ITEM-ID>` per item.
6. `publisher` only when the owner asks to schedule, in their own words, and
   only after `state_cli.py guard-check` exits 0.

After each stage run `state_cli.py check <stage> --week <monday>`; if it
fails, report what's missing instead of moving on. Never say something is
approved unless the approval hook recorded it.
