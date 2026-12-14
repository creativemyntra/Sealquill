---
description: "Show where the LinkedIn week stands: items by status, what waits at each gate, upcoming watch items, waiting skill and design changes, and token use."
---

Run `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/state_cli.py" summary` and
`list` for the current and next week, and report in a few lines what waits on
the owner (plan approval, item approvals) and what the agents will do next.
Also run `skill_learning.py status` and `design_learning.py status` and name
any change waiting for the owner's `approve skill-change <ID>` or
`approve design-rule <ID>`, and add the one line from
`usage_cli.py report --week <monday> --brief`.
