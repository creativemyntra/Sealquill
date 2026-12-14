# LinkedIn Content Workflow

A Claude Code plugin that runs LinkedIn content as a workflow instead of a
pile of prompts: one agent per stage, skills that hold the method, a setup
wizard, a small memory across sessions, and hooks that enforce your content
rules and your typed approval before anything is scheduled.

Built for any professional who posts on LinkedIn: you choose your topics,
audience, approval stops, publishing mode and look in `/setup`.

- Author: Amar Singh ([github.com/creativemyntra](https://github.com/creativemyntra))
- Version: 0.2.0 ([CHANGELOG](CHANGELOG.md))
- Licence: MIT ([LICENSE](LICENSE)); credits in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)

## What it does

| Stage | Agent | Result |
| --- | --- | --- |
| Look back | `reach-analyst` | Logs last week's results and proposes learnings for you to agree |
| Watch | `release-watcher` | Keeps a list of upcoming releases and events worth a post |
| Scan | `trend-scout` | Picks the week's anchor topic from primary sources |
| Plan | `content-strategist` | Builds the week's slots and stops for `approve plan <monday>` |
| Write | `post-writer`, `longform-writer` | Drafts posts, polls, articles and ebook chapters in your voice |
| Learn style | `design-analyst` | Turns your design references into a proposed style profile, citing each source, then a brand guide you approve with `approve brand <ID>` |
| Design | `visual-designer` | Draws picture-led versions of each visual in your brand, checks them, shows the best, and adds a motion loop or a slide video (narrated if you turn voiceover on) |
| Review | `compliance-reviewer` | Checks rules and facts, builds the review pack, stops for `approve <ITEM-ID>` |
| Publish | `publisher` | Schedules approved posts in Publora, or hands them to you to post by hand |

What the hooks guarantee:

- Nothing is scheduled, published, commented or reshared unless you typed
  `approve <ITEM-ID>` on that exact text. Any edit afterwards voids the
  approval.
- Every draft an agent writes is checked for dates, quantities, digits,
  currency, banned phrases, "AI replaces the team" claims and your blocked
  names. You choose which rule groups apply; your blocked names always do.
- Agents can't write the approval ledger, your settings file or the plugin's
  own files.
- No picture is made with an image tool, and no paid voice reads a video,
  unless you approved that request; scheduled runs never make either.
- Your look changes only when you approve it: a brand guide, your own design
  skill, or a design rule learned from your feedback.
- Each session starts with a short memory of recent topics, what performed,
  agreed learnings and what waits on you.

## Requirements

- Claude Code with plugin support (validated on 2.1.346).
- Python 3.9 or later on your PATH as `python3`. The workflow uses the standard
  library only; rendered visuals also need `python3 -m pip install cairosvg pillow`.
- ffmpeg for motion loops and slide videos (optional; stills work without it).
  `/setup motion --check` says how to install it on your system.
- For voiceover (optional, off by default): the free voice is downloaded once
  into your state folder by `/setup narration --install` (about 350 MB).
- Optional connectors: Publora (scheduling) and Apify (pulling your posts and
  engagement). The weekly results review reads your own post analytics through
  Claude in Chrome if you set it up, or takes numbers you paste. Everything else works without them; see
  [docs/CONFIGURATION.md](docs/CONFIGURATION.md#connectors).
- The `linkedin-skills` plugin (interviewer, post writer, humanizer) from the
  same marketplace. `/setup health` says if it's missing. The visual skills ship
  inside this plugin and use your brand from `/setup brand`.

## Quick start

```text
/plugin marketplace add creativemyntra/linkedin-automation
/plugin install linkedin-content-workflow@creativemyntra-linkedin
/setup
```

One step on Claude Code 2.1.275 or later:

```text
/plugin install linkedin-content-workflow --marketplace creativemyntra/linkedin-automation
```

`/setup` walks you through your profile, connectors, voice, story bank,
blocked names, pillars, workflow plan, your design references and brand,
image tool, motion, voiceover and optional routines, then runs a health
check. Full steps, including local installs: [docs/INSTALL.md](docs/INSTALL.md).

## Daily use

| You type | What happens |
| --- | --- |
| `/weekly-cycle` | Runs the stages that are due and stops at each gate |
| `/lw-status` | Shows what waits on you |
| `/memory [search words]` | Shows or searches the workflow memory |
| `/setup [section]` | Re-runs setup, or one section of it |
| `approve plan <monday>` | Approves the week's plan |
| `approve <ITEM-ID>` | Approves one item's exact final text |
| `approve brand <ID>` | Puts the brand guide into use and writes your design skill |
| `approve design-skill <ID>` | Uses a design skill you already had, once staged |
| `approve images <REQ-ID>` | Allows one request's pictures from your image tool |
| `approve voice <REQ-ID>` | Allows one video read by a paid voice |
| `approve design-rule <ID>` | Confirms a design rule learned from your feedback or results |
| `rollback design <VERSION>` | Puts back an earlier set of learned design rules |
| `revoke <ITEM-ID>` | Withdraws an approval (`revoke brand`, `revoke images`, `revoke voice`, `revoke design-skill`, `revoke design-rule` work the same way) |
| `rule <name> on\|off`, `gate plan\|learnings on\|off`, `hashtags <min> <max>` | Changes your settings |

How each stage works: [docs/USAGE.md](docs/USAGE.md). Visuals, motion and voiceover: [docs/VISUALS.md](docs/VISUALS.md).

## Your data

Everything personal lives in one local folder, `./linkedin-state` (or
`LINKEDIN_STATE_DIR`): your profile, voice profile, story bank, blocked
names, plans, drafts, approvals and memory. It's gitignored. The plugin
itself contains no names, voice or settings of any one person.

## Documentation

- [INSTALL.md](docs/INSTALL.md): install, update, uninstall
- [USAGE.md](docs/USAGE.md): stages, gates and the rule check
- [VISUALS.md](docs/VISUALS.md): design references, brand guide, visuals, motion, voiceover and design learning
- [CONFIGURATION.md](docs/CONFIGURATION.md): every setting and file
- [ROUTINES.md](docs/ROUTINES.md): optional scheduled runs
- [DESIGN.md](docs/DESIGN.md): architecture and design choices
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md)

## Tests

```bash
python3 -m unittest discover -s linkedin-content-workflow/tests
```

Tests use sample text in a temporary folder, never real posts.

## Limits

- Hooks run only in Claude Code with this plugin installed. Scheduled
  routines and the claude.ai chat don't load plugins, so there the rules rely
  on the prompts in [ROUTINES.md](docs/ROUTINES.md).
- The rule check is lexical. It can't judge tone or whether a claim is true;
  the compliance reviewer and you still do that.
