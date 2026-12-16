---
description: "Start here. Takes you from an empty folder to a first post ready for your review, one step at a time: software, profile, voice, blocked names, topics, posting days, the first week plan, the first draft and its card. Run it again any time to pick up where you stopped."
---

Before running a script, load the workflow-core skill and set `LWC` and `PY`
as it says. If it reports no Python, run `/setup` first: its first step
offers to install Python.

Run `$PY -I "$LWC/first_run.py" next`. Tell the owner in one short line where
they are ("3 of 13 steps done") and what the next step gets them, then do that
step the way its line says (a `/setup` section or `/weekly-cycle`). After each
step, run `next` again and carry on.

Stop and wait for the owner where the step is theirs: a question in a setup
section, an install (only after their yes), the plan approval
(`approve plan <monday>`) and the final approval of a post. Never type an
approval for them, never post or schedule, and never install anything without
their yes.

If they stop partway, nothing is lost: `/start` reads where things stand and
resumes. When `next` says the first run is finished, show them the review
pack and tell them how to approve or change the post.
