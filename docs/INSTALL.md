# Install

For a full walk-through of every feature in each place the plugin runs, see
[the how-to guide](GUIDE.md).

## Before you start

- Claude Code with plugin support. The plugin is validated on 2.1.347; the
  one-step install line needs 2.1.275 or later.
- Python 3.9 or later. You don't have to install it yourself: if it's
  missing, `/setup` asks once and, on your yes, installs it. On Windows it
  installs Python 3.13 for your user only, with no admin rights (winget, or
  the signed python.org installer). On a Mac it offers Homebrew; on Linux it
  shows the `apt` line for you to run. Until Python is there, the hooks never
  show an error: posting, paid pictures and LinkedIn scraping stay blocked and
  the session start shows one notice. The plugin never runs the Windows
  `python3` shortcut that opens the Microsoft Store; it finds `python`,
  `py -3` or a fresh install by itself. To use a particular Python, set
  `SEALQUILL_PYTHON` to its path.
  Time zone names such as `Asia/Kolkata` need the `tzdata` package on
  Windows (`/setup install` adds it on your yes), or use an offset like `+05:30`. Rendered visuals need Pillow and a drawing library. `/setup install` checks
  everything in one pass and asks once; on your yes it installs Pillow, CairoSVG and resvg into a private
  Python in the state folder (nothing system-wide). resvg needs no Cairo library, so nothing else is needed.
- Optional, for motion loops and slide videos: ffmpeg. On your yes, `/setup install --yes` adds it
  for your user (winget on Windows, Homebrew on a Mac); on Debian or Ubuntu run
  `sudo apt install ffmpeg` yourself. Without it you get still images, and
  `/setup motion --check` says what is missing.
- Optional, for voiceover: the free voice installs into your state folder
  with `/setup narration --install` (about 350 MB, once). Nothing is installed
  until you run it.
- Access to the repository. It is private for now: installing by its GitHub
  name works only for GitHub accounts that can read it, until it is made
  public.
- A working folder for your LinkedIn work. The plugin keeps your data in
  `./linkedin-state` inside it (or wherever `LINKEDIN_STATE_DIR` points).

## Windows

- Claude Code runs hooks in Git Bash when it is installed, otherwise in
  PowerShell. Sealquill's hooks work in both (Windows PowerShell 5.1 and
  PowerShell 7), and its guards cover the PowerShell tool as well as Bash.
- First run on a new laptop: install the plugin, open your LinkedIn folder in
  Claude Code, run `/setup` and say yes to the Python install. Setup carries
  on in the same session; no restart is needed.
- If something else on the computer still opens the Microsoft Store when it
  types `python`, you can turn off the `python.exe` and `python3.exe` entries
  under Settings > Apps > Advanced app settings > App execution aliases.
  Sealquill doesn't need this and never changes it.

## Install from the marketplace

In Claude Code:

```text
/plugin marketplace add creativemyntra/sealquill
/plugin install sealquill@sealquill
```

Or in one step:

```text
/plugin install sealquill --marketplace creativemyntra/sealquill
```

From a terminal, the same with the CLI:

```bash
claude plugin marketplace add creativemyntra/sealquill
claude plugin install sealquill@sealquill
```

Or from the author's marketplace, which lists the same plugin:

```text
/plugin marketplace add creativemyntra/linkedin-automation
/plugin install sealquill@creativemyntra
```

Use one route, not both. The writing skills (drafting, humanizer,
planning, interview, comments and replies) ship inside the plugin.

Restart Claude Code, or start a new session, so the hooks load.

## Install in the Claude app (desktop, web, mobile)

You don't need the Claude Code CLI or an IDE. In the Claude desktop app or on
claude.ai, open Customize > Plugins and either add the marketplace
`creativemyntra/sealquill`, or choose Upload plugin and pick the zip made by
`python3 .github/scripts/build_zip.py` (it writes
`dist/sealquill-<version>.zip` with one top-level `sealquill/` folder and
checks it; from the first GitHub release on, the same zip is attached to each
release). The
plugin then works in Cowork and in chat, with limits: chat runs no hooks or
agents, so it makes drafts and never schedules. See
[Where the plugin works](SURFACES.md) for what runs where, and
[Testing in the Claude apps](APP-TEST.md) for the install steps and a test
list.

## Install from a local copy

```bash
git clone https://github.com/creativemyntra/sealquill.git
claude plugin marketplace add ./sealquill
claude plugin install sealquill@sealquill
```

For a quick try without installing: `claude --plugin-dir ./sealquill`.

## First step after install: run /setup

In your working folder, start Claude Code and type:

```text
/setup
```

The wizard creates `./linkedin-state`, asks one section at a time and ends
with a health check. You can stop at any point and type `/setup` again to
carry on, or `/setup voice` (or any other section) to redo one part.

Add the state folder to your project's `.gitignore` if it isn't already:

```bash
echo "linkedin-state/" >> .gitignore
```

The health check fails if the folder could be committed.

## Check the install

```bash
claude plugin list                     # sealquill shows as enabled
python3 -I "<plugin folder>/skills/workflow-core/scripts/setup_wizard.py" doctor
```

Inside Claude Code, `/setup health` runs the same check. On a fresh folder it
fails until you've set your name and your blocked-names list; the rest are
warnings for sections you haven't done yet.

To check a copy of the plugin before you share it:

```bash
claude plugin validate ./sealquill
python3 -m pytest -q tests
```

## Update

```text
/plugin marketplace update sealquill
/plugin update sealquill@sealquill
```

Your state folder isn't touched by updates. New settings get defaults
automatically; read the [CHANGELOG](../CHANGELOG.md) for anything to re-run in
`/setup`.

## Uninstall

```text
/plugin uninstall sealquill@sealquill
```

This removes the plugin only. Your `linkedin-state` folder stays until you
delete it yourself.

## Troubleshooting

- `/setup` isn't listed: start a new session after installing.
- Hooks don't seem to run: check `/plugin` shows the plugin as enabled, and
  that `python3 --version` works in the same terminal.
- Publishing is blocked with "denylist is missing": run `/setup names`.
- Marketplace add fails with a permission error or asks for a password: the
  repository is private. Sign in to GitHub with an account that can read it
  (for example `gh auth login`), or use a local copy as above.
- Visuals fail with "can't draw pictures yet", "CairoSVG is missing" or "no
  library called cairo": run `/setup install` and say yes. It adds resvg,
  which needs no Cairo library.
- Dates fail with "no time zone data" (Python on Windows): run
  `/setup install` and say yes, or set the time zone as an offset like
  `+05:30`.

## Moving from LinkedIn Content Workflow

Up to version 0.5.1 the plugin was called `linkedin-content-workflow` and
installed as `linkedin-content-workflow@creativemyntra-linkedin`. It is now
`sealquill@sealquill`. Your `linkedin-state/` folder (profile, approvals,
brand, memory) is not touched by the rename, so nothing needs setting up again.

```text
/plugin uninstall linkedin-content-workflow@creativemyntra-linkedin
/plugin marketplace remove creativemyntra-linkedin
/plugin marketplace add creativemyntra/sealquill
/plugin install sealquill@sealquill
```

Start a new session so the hooks load. Skills you ran directly change prefix
too: `/linkedin-content-workflow:post-drafting` is now `/sealquill:post-drafting`.

