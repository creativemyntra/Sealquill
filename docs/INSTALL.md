# Install

## Before you start

- Claude Code with plugin support. The plugin is validated on 2.1.346; the
  one-step install line needs 2.1.275 or later.
- Python 3.9 or later, available as `python3`. The workflow itself needs no
  packages. Rendered visuals need two: `python3 -m pip install cairosvg pillow`
  (CairoSVG also needs the system Cairo library; on a Mac, `brew install cairo`).
- Optional, for motion loops and slide videos: ffmpeg (on a Mac,
  `brew install ffmpeg`; on Debian or Ubuntu, `sudo apt install ffmpeg`;
  on Windows, `winget install ffmpeg`). Without it you get still images, and
  `/setup motion --check` says what is missing.
- Optional, for voiceover: the free voice installs into your state folder
  with `/setup narration --install` (about 350 MB, once). Nothing is installed
  until you run it.
- The `linkedin-skills` plugin from the same marketplace:
  `/plugin install linkedin-skills@creativemyntra-linkedin`.
- A working folder for your LinkedIn work. The plugin keeps your data in
  `./linkedin-state` inside it (or wherever `LINKEDIN_STATE_DIR` points).

## Install from the marketplace

In Claude Code:

```text
/plugin marketplace add creativemyntra/linkedin-automation
/plugin install linkedin-content-workflow@creativemyntra-linkedin
```

Or in one step:

```text
/plugin install linkedin-content-workflow --marketplace creativemyntra/linkedin-automation
```

From a terminal, the same with the CLI:

```bash
claude plugin marketplace add creativemyntra/linkedin-automation
claude plugin install linkedin-content-workflow@creativemyntra-linkedin
```

Restart Claude Code, or start a new session, so the hooks load.

Optional, same marketplace: `linkedin-skills` adds the interviewer, post
writer and humanizer skills that some stages can use.

```text
/plugin install linkedin-skills@creativemyntra-linkedin
```

## Install from a local copy

```bash
git clone https://github.com/creativemyntra/linkedin-automation.git
claude plugin marketplace add ./linkedin-automation
claude plugin install linkedin-content-workflow@creativemyntra-linkedin
```

For a quick try without installing: `claude --plugin-dir ./linkedin-automation/linkedin-content-workflow`.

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
python3 -I "<plugin folder>/scripts/setup_wizard.py" doctor
```

Inside Claude Code, `/setup health` runs the same check.

## Update

```text
/plugin marketplace update creativemyntra-linkedin
/plugin update linkedin-content-workflow@creativemyntra-linkedin
```

Your state folder isn't touched by updates. New settings get defaults
automatically; read the [CHANGELOG](../CHANGELOG.md) for anything to re-run in
`/setup`.

## Uninstall

```text
/plugin uninstall linkedin-content-workflow@creativemyntra-linkedin
```

This removes the plugin only. Your `linkedin-state` folder stays until you
delete it yourself.

## Troubleshooting

- `/setup` isn't listed: start a new session after installing.
- Hooks don't seem to run: check `/plugin` shows the plugin as enabled, and
  that `python3 --version` works in the same terminal.
- Publishing is blocked with "denylist is missing": run `/setup names`.
- Marketplace add fails with a permission error: the repository may not be
  public yet. Use a local copy as above.
