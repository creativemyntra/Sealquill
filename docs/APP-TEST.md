# Testing in the Claude apps

A short list to try the plugin in the Claude desktop app, on the web and on
mobile. Use sample text, not a real post. Nothing here schedules or posts.

## 1. Install in the Claude app

Plugins are added in the Claude app under Customize > Plugins. There are two
ways:

- **Add marketplace:** enter `creativemyntra/linkedin-content-workflow`, then
  install `linkedin-content-workflow`. The repository is private for now;
  the Anthropic pages don't say whether a private repository works here. If
  it is refused, use the zip.
- **Upload a zip:** make a zip of the `linkedin-content-workflow` folder and
  upload it. Limits from Anthropic's page: 200 MB and 5,000 files. If the
  upload is refused, try a zip whose top level is the folder's contents
  (`.claude-plugin/`, `skills/`, `commands/`...) instead of the folder.

```bash
cd linkedin-content-workflow
zip -r ../linkedin-content-workflow.zip . -x '.git/*' '.github/*' '*/__pycache__/*' '*/.pytest_cache/*'
```

Record which way worked.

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

## 5. Tell the author

For each step: what you expected, what happened, and the app and device
(for example "desktop app on Mac, Cowork"). A screenshot of `/setup doctor`
helps most.
