---
description: "Show or search the workflow memory: topics already used, what performed, learnings, open approvals and saved notes."
argument-hint: "[search words | note <text> | show <ITEM-ID>]"
---

Load the `workflow-memory` skill. With no argument, run
`python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/memory_cli.py" inject` and give the
owner the short version. With `search ...`, `note ...` or `show ...`, run that
subcommand with the rest of "$ARGUMENTS" and report the result in a few lines.
