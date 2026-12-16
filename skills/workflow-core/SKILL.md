---
name: workflow-core
description: Shared scripts and settings for the LinkedIn content workflow (state, checks, approvals, memory, setup). Load this skill first whenever another workflow skill or command runs a script, then set LWC as shown here. Also says what works where (Claude Code, Cowork, Cowork in the cloud, chat on web or mobile).
---

# Workflow core

This skill holds the scripts and settings that every other part of the
workflow calls. They live here, inside a skill folder, because in chat on
claude.ai (web, desktop Chat tab, mobile) only the folders of loaded skills are
copied into the sandbox. A script outside a skill folder would not be there.

## Find the scripts (run once per session, before any script)

```bash
LWC="${CLAUDE_PLUGIN_ROOT:+$CLAUDE_PLUGIN_ROOT/skills/workflow-core/scripts}"
[ -f "$LWC/wf_state.py" ] || LWC="$(dirname "$(find / -maxdepth 8 -path '*/workflow-core/scripts/wf_state.py' -not -path '/proc/*' 2>/dev/null | head -n 1)")"
[ -f "$LWC/wf_state.py" ] && echo "LWC=$LWC" || echo "workflow-core scripts not found: load the workflow-core skill, then run this again"
PY=; for c in "$SEALQUILL_PYTHON" python3 python "py -3"; do [ -n "$c" ] && $c -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1 && { PY="$c"; break; }; done
[ -z "$PY" ] && [ -n "$LOCALAPPDATA" ] && for d in "$(cygpath -u "$LOCALAPPDATA" 2>/dev/null)"/Programs/Python/Python3*; do [ -f "$d/python.exe" ] && PATH="$d:$PATH" && PY=python; done
[ -n "$PY" ] && echo "PY=$PY" || echo "No Python 3.9+ found: run /setup, which offers to install it"
```

Every workflow skill writes script paths as `"$LWC/<script>.py"` and runs
them with `$PY -I` (left unquoted, because on Windows it can be `py -3`).
`$PY` is a Python that really runs: on Windows the name `python3` is often
only a shortcut to the Microsoft Store, so never type `python3` yourself.
Shell variables do not always survive between commands, so put the `LWC` and
`PY` lines at the top of any command block that uses them if they are not set.

The visual engine is found the same way:

```bash
LVE="${CLAUDE_PLUGIN_ROOT:+$CLAUDE_PLUGIN_ROOT/skills/visual-engine/scripts}"
[ -f "$LVE/render.py" ] || LVE="$(dirname "$(find / -maxdepth 8 -path '*/visual-engine/scripts/render.py' -not -path '/proc/*' 2>/dev/null | head -n 1)")"
```

In chat, load the visual-engine skill too before rendering, so its folder is
copied in.

## What works where

Check with `$PY -I "$LWC/setup_wizard.py" doctor` (row "Running in").
The surface comes from the environment; `LINKEDIN_SURFACE` overrides it.

- **Claude Code (CLI, IDE, desktop Code tab):** everything runs. Hooks guard
  scheduling, agents run each stage.
- **Cowork in the desktop app:** skills, commands, agents and hooks load.
  Everything runs, including Chrome results and local voice.
- **Cowork started from web or mobile (cloud):** skills, commands, agents and
  hooks load, but the session runs in the cloud, not on the owner's computer.
  Motion video and voice are off by default, Chrome results are not available
  (paste results instead), and local installs are refused.
- **Chat (web, desktop Chat tab, mobile):** only skills and commands load.
  Agents, hooks and connectors set up by the plugin do not run. The workflow
  runs each stage inline, makes drafts and visuals, and hands the approved
  post to the owner. It never schedules or publishes.
- **Scheduled runs:** stop at drafts.

## The guard check (before anything is scheduled or published)

The scheduling guards are hooks. Where hooks do not run, nothing can block a
scheduling call mechanically, so the workflow does not make one there.

Before any Publora call, run:

```bash
$PY -I "$LWC/state_cli.py" guard-check
```

- Exit 0: the hooks are running in this session (they wrote a heartbeat in the
  last few hours). Carry on with the locked approval as usual.
- Exit 4: the guards are not running here (chat, a scheduled run, or hooks
  that never fired). Do not call Publora or any other publishing tool. Give the
  owner the approved text and the visual file so they post it themselves.

Never fake the heartbeat file or run the hook scripts by hand to pass this
check.

## The scraper rule (every skill that may use Apify)

LinkedIn's User Agreement forbids scraping and automated access, so the
scraper is off unless the owner turned it on in `/setup connectors` after the
warning. When it is on:

- Use only Apify actors that read public LinkedIn posts with no login. Before
  running a LinkedIn actor for the first time in a session, read its input
  schema with the actor-details tool. If it has a cookie, session or login
  field, don't run it; pick another or carry on without the scraper.
- Never ask the owner for a LinkedIn cookie or session, and never pass one.
- Say before a run that it may use the owner's Apify credits.
- If the scraper errors or is refused, finish without it and say so. Never
  retry it another way.

`guard_scraper.py` enforces the first two points where hooks run: it refuses
any Apify call that carries a LinkedIn session and any LinkedIn actor run
while the scraper is off. In chat, where hooks don't run, follow the rule
yourself. Details for the owner: `docs/LINKEDIN-TERMS.md`.

## Where the files go in chat

In chat the state folder (`linkedin-state/`) is made inside the chat's
sandbox. Give the owner every finished file (post text, visual, PDF) as a
download before the chat ends. Settings made in one chat may not be there in
the next; the owner can keep the `linkedin-state` folder as a zip and upload it
at the start of the next chat.

## Scripts here

`state_cli.py` (items, approvals, summary, guard-check), `setup_wizard.py`
(setup and doctor), `lint_content.py` (content checks), `memory_cli.py`,
`grill_cli.py`, `skill_learning.py`, `reach_cli.py`, `reach_plan.py`, `tools_env.py`,
`publish_preflight.py`, `post_calendar.py`, `brand_kit.py`,
`design_profile.py`, `design_import.py`, `design_learning.py`, `images.py`,
`voice.py`, `tts_kokoro.py`, `usage_cli.py`, and the hook scripts
(`guard_*.py`, `lint_hook.py`, `record_approval.py`).
Settings are in `config/`.
