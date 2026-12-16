---
description: "Set up the LinkedIn content workflow step by step: Lite or Full mode and a software check, owner profile, connectors, voice, story bank, blocked names, pillars, workflow plan, your workflow choices, a Chrome check, your design references, your brand for visuals, your image tool, motion, voiceover, routines and a health check. Resumable; pass a section name to redo one part."
argument-hint: "[mode|install|profile|connectors|voice|story|names|pillars|workflow|reach|choices|chrome|refs|brand|images|motion|narration|routines|tips|health]"
---

Load the `setup-wizard` skill and follow it. If Python is missing, its first
step offers to install it (on Windows through winget or the python.org
installer, per user, no admin) and does so only after the owner's yes.

If an argument was given ("$ARGUMENTS"), run only that section, then the
health check. Otherwise run `status` first and continue from the first
section that isn't done. `reach` is the reach part of the workflow
section (weekly mix, polls a month, links in the body, the posting-time test).
`mode` picks Lite (the default for new users) or Full; `install` checks the
software in one pass and, only after the owner's yes, installs CairoSVG and
Pillow into a private Python in the state folder.

Never post, schedule, commit or push anything during setup.
