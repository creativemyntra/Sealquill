# Where the plugin works

The plugin runs in Claude Code, in Cowork, and in chat on claude.ai (web,
the desktop app's Chat tab and the mobile app). Each place loads a different
part of it, so the workflow does less in some places. This page says what
runs where and what the workflow does about it.

Sources (read 14 Dec 2026; check them again if something here looks out of
date):

- Plugin support by product: https://claude.com/docs/plugins/platform-support
- Skills in chat and the code sandbox: https://claude.com/docs/skills/how-to
- Plugins in Claude and Cowork: https://support.claude.com/en/articles/13837440
- Cowork from web and mobile: https://support.claude.com/en/articles/15520349

## What each place loads

| Part of the plugin | Claude Code | Cowork in the desktop app | Cowork started from web or mobile | Chat (web, desktop, mobile) |
| --- | --- | --- | --- | --- |
| Skills | Yes | Yes | Yes | Yes |
| Commands (`/setup`, `/weekly-cycle` and the rest) | Yes | Yes | Yes | Yes, as skills |
| Agents (trend scout, writers, designer, publisher...) | Yes | Yes | Yes | No |
| Hooks (approval gate, content checks, scheduling guard) | Yes | Yes | Not confirmed (see below) | No |
| Runs on your own computer | Yes | Yes | No, in the cloud | No, in a sandbox |

## What the workflow does in each place

**Claude Code and Cowork in the desktop app.** Everything works as the other
docs describe: agents run each stage, hooks record your typed approvals and
block any scheduling call whose text you didn't approve, motion video and
the free voice work, and the weekly review can read your results in Chrome.

**Cowork started from web or mobile.** The session runs in the cloud, so
anything that needs your computer is off:

- Motion video and voiceover are off by default the first time the state
  folder is set up there. You can switch motion back on with
  `/setup motion --on` if ffmpeg is available in that session.
- Installing the free voice (`/setup narration --install`) is refused.
- Chrome results are refused; the weekly review asks you to paste your
  numbers instead.
- Scheduling works only if the hooks run there. Anthropic's pages above don't
  say whether plugin hooks run in cloud Cowork. An open, unofficial report
  (anthropics/claude-code issue 111902) says command hooks do run there; this
  plugin's hooks are command hooks. The plugin doesn't rely on that: it checks
  for itself (next section).

**Chat on claude.ai (web, desktop Chat tab, mobile).** Only skills and
commands load. No agents, no hooks.

- `/weekly-cycle` runs each stage itself, one after another, with the same
  stops: you approve the plan, then each post.
- Nothing is ever scheduled or sent to Publora from chat. When you approve a
  post, you get the exact text and the visual to post yourself.
- Your typed `approve <ID>` is not recorded in the state folder in chat
  (that is done by a hook). The item stays at "reviewed" there.
- The state folder lives in the chat's sandbox. Download your files before
  the chat ends. Your settings may not be there in the next chat; keep the
  `linkedin-state` folder as a zip and upload it to carry them over.
- Visuals need CairoSVG and Pillow. If the chat's sandbox can't install them,
  you get the visual's spec instead and can render it later in Claude Code or
  Cowork.

## How the plugin knows where it is running

`/setup doctor` shows a "Running in" row. The plugin reads it from the
session (`CLAUDE_CODE_ENTRYPOINT`, `CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE`,
`CLAUDECODE`); with none of these set it assumes chat. You can force it with
the environment variable `LINKEDIN_SURFACE` (`claude-code`, `cowork`,
`cowork-cloud`, `chat` or `scheduled`).

## The scheduling guard

Hooks are what stop a post going out without your approval. Where hooks don't
run, nothing can stop a scheduling call by force, so the plugin refuses to
make one:

- Every hook run writes a small file, `linkedin-state/.guard-alive`.
- Before any Publora call, the publisher runs
  `state_cli.py guard-check`. It passes only if that file is less than 12
  hours old and the session is not chat or a scheduled run.
- `state_cli.py set-status <ID> scheduled` is refused on the same test.
- If the check fails, you get the approved text and visual to post by hand.

This is a rule the workflow follows, not a lock: in chat, the instructions
tell Claude not to call Publora, but no hook is there to block it. If you
connect Publora in a claude.ai chat, keep that in mind. In Claude Code and
desktop Cowork the hooks still block it as before.

## Scripts live in a skill folder

In chat, only the folders of skills that are loaded are copied into the
sandbox. So the shared scripts and settings now live in the
`workflow-core` skill (`skills/workflow-core/scripts` and
`skills/workflow-core/config`), and every skill that runs a script loads
`workflow-core` first and finds the scripts with the short locator in its
SKILL.md. The drawing engine stays in `skills/visual-engine/scripts`.

## Not tested by the author yet

The plugin's tests run in Claude Code. The Claude app surfaces have not been
tried end to end. `docs/APP-TEST.md` is the list to try them.
