# Testing in the Claude apps

A short list to try the plugin in the Claude desktop app, on the web and on
mobile. Use sample text, not a real post. Nothing here schedules or posts.

## 0. Windows laptop, fresh start (Claude Code)

Best on a laptop without Python, or with only the Microsoft Store shortcut.

1. Update the marketplace and the plugin (`/plugin marketplace update
   creativemyntra`, then update `sealquill`), and start a new Claude Code
   session in an empty folder.
2. Expect no "hook failed" lines. With no Python, expect one notice at the
   start saying `/setup` can install it.
3. Run `/setup`. Expect one question about installing Python 3.13 for your
   user. Say yes. Expect `PYTHON_OK` and setup carrying on in the same
   session. Record whether winget or the python.org installer was used.
4. Ask Claude to schedule a test post with no approval. Expect the publish
   guard to block it.
5. Run `/setup install`. Expect one question naming the drawing libraries,
   time zone data and ffmpeg. Say yes. Expect "Everything this mode needs is
   here" with no admin prompt.
6. Run `/start`. Expect "N of 13 steps done" and the next step. Stop partway,
   start a new session, and expect the session start to name the same step.
   Run `/start` again and carry on to a first draft and its picture.
7. After the first post reaches review, start a new session. Expect at most
   one tip. Run `/setup tips --off` and expect no tip the next day.
8. If Git Bash isn't installed, repeat steps 2 and 4: hooks then run in
   PowerShell.

Record: Windows version, Git Bash yes or no, the notice text, whether winget
installed ffmpeg, and any hook error word for word. A hook error should be one
plain line starting "Sealquill skipped its"; if you see a Python traceback
instead, note it.

## 1. Install in the Claude app

Plugins are added in the Claude desktop app or on claude.ai under
**Customize > Plugins > Add**. Try both ways and record which worked:

- **Add marketplace:** enter `creativemyntra/sealquill`, then install
  `sealquill`. The repository is private for now, so this works only when
  your connected GitHub account can read it. If it is refused, use the zip.
- **Upload plugin:** build the zip from a copy of the repository, then choose
  Upload plugin and pick it.

```bash
python3 .github/scripts/build_zip.py
# writes dist/sealquill-<version>.zip and prints its path
```

The script keeps only the files the plugin ships, puts them in one
top-level `sealquill/` folder (the upload also accepts the folder's contents
at the top level), and checks the zip: the manifest at
`sealquill/.claude-plugin/plugin.json`, no system files, no `bin/` folder,
within Anthropic's limits of 5,000 files and 200 MB, and Claude Code's own
validator on the unpacked copy.

If the upload says `plugin.json must be at .claude-plugin/plugin.json at the
zip root`, the zip was made by hand from the wrong folder; use the script.

## 2. Cowork in the desktop app

1. Start a Cowork task in a folder for your LinkedIn work.
2. Run `/setup doctor`. Expect "Running in: Cowork on your computer" and the
   hooks row OK.
3. Ask: "run `state_cli.py guard-check`". Expect "Guards running".
4. Run `/setup` (any one section) and `/weekly-cycle` to Gate A with a sample
   topic. Expect the stages to run as agents.

## 3. Cowork started from web or mobile

1. Start a Cowork task from claude.ai or the mobile app.
2. Run `/setup doctor`. Expect "Running in: Cowork in the cloud" and motion
   and voice off.
3. Run `guard-check`. If it says "Guards running", hooks run in cloud Cowork;
   if it exits 4, they don't. Either way, write down the result.
4. Ask for `/setup narration --install`. Expect a refusal.

## 4. Chat (web, desktop Chat tab, mobile)

1. Open a new chat and type `/` to see the commands. Expect the plugin's
   commands and skills to be listed.
2. Run `/setup doctor`. Expect "Running in: chat on claude.ai" and the
   warning "Publishing here: off".
3. Run `/weekly-cycle` with a sample topic. Expect the stages to run one by
   one and stop at the plan for your approval.
4. Approve a sample item and ask Claude to schedule it. Expect a refusal and
   the text and visual handed to you instead.
5. Ask for a visual. Expect a PNG, or a note that the sandbox couldn't
   install CairoSVG.

## 5. Results sheet

Copy this list and fill in pass, fail or not tried for each line, with the
app and device (for example "desktop app on Mac"). A screenshot of
`/setup doctor` helps most when something fails.

1. Install by marketplace in the desktop app:
2. Install by zip upload in the desktop app:
3. Install by marketplace on claude.ai (web):
4. Install by zip upload on claude.ai (web):
5. Plugin shows in the mobile app after a web or desktop install:
6. Cowork on the desktop: doctor says hooks OK:
7. Cowork on the desktop: guard check says "Guards running":
8. Cowork on the desktop: `/weekly-cycle` stops at the plan:
9. Cowork started from web or mobile: guard check result:
10. Chat on web: commands listed after typing `/`:
11. Chat on web: scheduling refused, text and visual handed over:
12. Chat on mobile: a draft and its visual come back:

Send the filled sheet to the author as a GitHub issue.
