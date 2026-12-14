---
description: "Grill me: hard questions, one at a time, on a week plan or a post before you approve it. Optional; answers become notes for the next draft."
argument-hint: "[plan <monday> | <ITEM-ID>]"
---

Load the `grill-me` skill. With `plan <monday>`, grill the week plan for that
Monday. With an item ID, grill that item. With no argument, pick what waits on
the owner now: the plan if it waits for `approve plan`, otherwise the first item
at `reviewed`, and say which one you picked. Ask one question per message,
save each answer with `grill_cli.py save`, stop when the owner says so, then
summarise what the answers suggest changing. Approve nothing.
