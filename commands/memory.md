---
description: "Show or search the workflow memory: topics already used, what performed, learnings, open approvals, saved notes, grill answers and confirmed skill changes."
argument-hint: "[search words | note <text> | show <ITEM-ID> | usage]"
---

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

Load the `workflow-memory` skill. With no argument, run
`python3 -I "$LWC/memory_cli.py" inject` and give the
owner the short version. With `search ...`, `note ...` or `show ...`, run that
subcommand with the rest of "$ARGUMENTS" and report the result in a few lines;
search results come ranked, best match first. With `usage`, run
`usage_cli.py report` (add `--week <monday>` if they name a week) and give the
totals per model and per agent in a few lines.
