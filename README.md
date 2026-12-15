# Sealquill

A Claude Code plugin that runs your LinkedIn posting as a weekly workflow:
research, plan, write, design, check, and schedule only after you approve.
One agent per stage, skills that hold the method, a setup wizard, a small
memory across sessions, and hooks that enforce your rules and your typed
approval. A prompt can't skip the approval, because the hooks check it.

Sealquill was called LinkedIn Content Workflow up to version 0.5.1. The name
says what it does: a quill that writes, and a seal that nothing goes out
without. Moving from the old name: [docs/INSTALL.md](docs/INSTALL.md#moving-from-linkedin-content-workflow).

Built for any professional who posts on LinkedIn. You choose your topics,
audience, approval stops, publishing mode and look in `/setup`.

- Author: Amar Singh ([github.com/creativemyntra](https://github.com/creativemyntra))
- Version: 0.6.0 ([CHANGELOG](CHANGELOG.md))
- Licence: MIT ([LICENSE](LICENSE)). Credits and third-party notices: [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)

![Sample visuals drawn by the plugin from neutral example posts, in four of its looks](docs/assets/gallery.png)

*Sample visuals from the example specs that ship with the plugin, in the
`clean`, `calm`, `bold` and `agent` looks. Your own visuals use your brand.*

## What you get each week

| Stage | Agent | Result |
| --- | --- | --- |
| Look back | `reach-analyst` | Reads your own post results (in Chrome, pasted, or from a scraper), logs them and proposes learnings for you to agree |
| Watch | `release-watcher` | Keeps a list of upcoming releases and events worth a post |
| Scan | `trend-scout` | Picks the week's main topic from primary sources, using free web search; a scraper is optional |
| Plan | `content-strategist` | Builds the week's slots, then stops for `approve plan <monday>` |
| Write | `post-writer`, `longform-writer` | Drafts posts, first comments, polls, articles and ebook chapters in your voice; optional stop for `approve drafts <monday>` |
| Learn your style | `design-analyst` | Turns your design references into a style profile and a one-page brand guide you approve with `approve brand <ID>` |
| Design | `visual-designer` | Draws picture-led visuals in your brand, checks several versions, shows the best, and adds a motion loop or a slide video (with voiceover if you turn it on) |
| Review | `compliance-reviewer` | Checks rules, names and sources, builds the review pack, then stops for `approve <ITEM-ID>` |
| Publish | `publisher` | Schedules approved posts in Publora, or hands you the final text and files to post yourself |

## Writing skills inside the plugin

The agents use these skills, and you can ask for any of them directly ("draft
a comment on this post", "review my profile").

| Skill | What it does |
| --- | --- |
| `post-drafting` | Drafts a post from a topic, notes, a transcript or an interview, with a structure chosen for the post's goal |
| `humanizer` | Rewrites machine-sounding lines in your voice, audits drafts before review, builds your voice profile and learns from your edits |
| `content-planning` | Picks each week's slots, pillars, goals and angles from your story bank |
| `story-interview` | Interviews you for real moments and positions, one question at a time |
| `hook-study` | Explains why a post's opening works and gives you a blank pattern to use with your own stories |
| `repurpose` | Turns your talk, article or newsletter into a native LinkedIn post |
| `comment-drafting`, `reply-drafting` | Comments on others' posts and replies on yours, in your voice, for you to post |
| `comment-watch` | Shows which conversations still need an answer |
| `engager-review` | Checks whether the people engaging with your posts are the audience you named |
| `profile-review` | Reviews your LinkedIn profile against your focus and drafts improvements |
| `team-advocacy` | Plans a program where colleagues post in their own voices |
| `grill-me` | Asks you hard questions, one at a time, on a plan or a post before you approve it (`/grill`) |
| `skill-learning` | Turns your repeated feedback on how a stage works into a proposed skill change you confirm |

Formats: text post with an image, carousel (PDF and slide video), poll,
article and ebook. Posts with one image and carousels with a slide video can
go to Publora; polls, articles, ebooks and PDF carousels are handed to you.

## What the hooks guarantee

- Nothing is scheduled, published, commented on or reshared unless you
  typed `approve <ITEM-ID>` for that exact text, first comment and the words
  on its visual (and the video file, when there is one). Any edit afterwards voids the approval. This
  stop can't be turned off.
- Scheduled runs never schedule or publish anything.
- Every draft is checked as soon as it's saved, again at review and again
  before publishing: your blocked names and AI-signature phrasing always;
  dates, quantities, em dashes and "AI replaces people" claims when you switch
  those rules on. Every claim needs a source or is cut.
- Agents can't write the approval ledger, your settings, your references or
  the plugin's own files.
- No picture is made by an image tool and no paid voice reads a video unless
  you approved that request.
- Your look changes only when you approve it: a brand guide, your own design
  skill, or a design rule learned from your feedback.
- The way a skill works changes only when you type `approve skill-change <ID>`.
  The plugin's own skill files never change, and a change can add care but
  can't remove a check, a review or an approval.
- Each session's token use is recorded from Claude Code's own transcript, so
  `/memory usage` shows what the work actually used.

## Install

The repository is private for now, so these lines work only for GitHub
accounts with access to it until it is made public.

```text
/plugin marketplace add creativemyntra/sealquill
/plugin install sealquill@sealquill
```

Start a new session so the hooks load, then type `/setup`. Requirements,
local installs, updates and troubleshooting: [docs/INSTALL.md](docs/INSTALL.md).

In the Claude desktop app, on the web or on mobile, add it under
Customize > Plugins instead (no CLI or IDE needed). It works in Cowork and in
chat; chat makes drafts only and never schedules. What runs where:
[docs/SURFACES.md](docs/SURFACES.md).

### Requirements

- Claude Code with plugin support (checked on 2.1.346).
- Python 3.9 or later as `python3`. The workflow uses the standard library;
  visuals need `python3 -m pip install cairosvg pillow` (and the Cairo
  library on your system).
- Optional: ffmpeg for motion loops and slide videos; the free Kokoro voice
  for voiceover (`/setup narration --install`, about 350 MB, off by default).
- Optional connectors: Publora (scheduling), Apify (your posts and
  engagement), Canva or Figma (pictures), Claude in Chrome (your own post
  analytics). Everything works without them.

## Set up once

`/setup` asks one section at a time and ends with a health check. Type
`/setup <section>` to redo one part.

| Section | What you choose |
| --- | --- |
| `profile` | Your name, LinkedIn profile and time zone |
| `connectors` | Publora and the scraper, each on or off |
| `voice`, `story` | Your writing voice from past posts plus a short interview, and the material your posts draw on |
| `names` | Names that must never appear (employer, clients, products) |
| `pillars`, `phrases` | Your focus, content pillars and extra banned phrases |
| `workflow`, `choices` | Posts per week, days and times; approval stops, auto or manual publishing, trending and upcoming slots, free or deep research |
| `chrome` | Whether the weekly review reads your analytics in Chrome or takes pasted numbers |
| `refs`, `brand` | Your design references (yours or someone else's) and your brand kit |
| `images`, `motion`, `narration` | Picture tool, motion loops, voiceover |
| `routines` | Which optional scheduled runs you want |
| `health` | The health check |

## Daily use

| You type | What happens |
| --- | --- |
| `/weekly-cycle` | Runs the stages that are due and stops at each stop |
| `/lw-status` | Shows what waits on you |
| `/memory [search words \| usage]` | Shows or searches the workflow memory (ranked), or token use |
| `/grill [plan <monday> \| <ITEM-ID>]` | Hard questions before you approve; optional |
| `/setup [section]` | Re-runs setup, or one section of it |
| `approve plan <monday>` | Approves the week's plan |
| `approve drafts <monday>` | Approves the drafts, when the draft stop is on |
| `approve <ITEM-ID>` | Approves one item's exact final text, first comment, visual words and video, and writes its ready-to-post pack |
| `posted <ITEM-ID>`, `scheduled <ITEM-ID>` | Records that you posted it, or scheduled it in LinkedIn's own scheduler, so the calendar keeps up |
| `approve brand <ID>` | Puts a brand guide into use and writes your design skill |
| `approve design-skill <ID>` | Uses a design skill you already had, once staged |
| `approve images <REQ-ID>` | Allows one request's pictures from your image tool |
| `approve voice <REQ-ID>` | Allows one video read by a paid voice |
| `approve design-rule <ID>` | Confirms a design rule learned from your feedback or results |
| `rollback design <VERSION>` | Puts back an earlier set of learned design rules |
| `approve skill-change <ID>` | Confirms a change to how a skill works, learned from your feedback |
| `revoke <ITEM-ID>` | Withdraws an approval (`revoke brand`, `images`, `voice`, `design-skill`, `design-rule`, `skill-change` work the same way) |
| `gate plan\|draft\|learnings on\|off` | Turns an optional stop on or off |
| `rule <name> on\|off`, `hashtags <min> <max>` | Changes your content rules |
| "show another" | Shows the next version of a visual that passed its checks |

How each stage works: [docs/USAGE.md](docs/USAGE.md). Visuals, motion and
voiceover: [docs/VISUALS.md](docs/VISUALS.md).

## Where your posts, pictures and videos are kept

Everything personal stays in one folder on your computer, `./linkedin-state`
(or wherever `LINKEDIN_STATE_DIR` points). It is never meant to be
committed: the repository's `.gitignore` excludes it, and the health check
fails if it could be committed from your working folder.

```text
linkedin-state/
  profile.json, voice-profile.md, story-bank.md, denylist.txt
  brand.json, brand/                      your brand kit, references and guide
  weeks/<monday>/research.md, plan.md     the week's research and plan
  weeks/<monday>/items/<ITEM-ID>.md       each post's text, first comment and sources
  calendar.md (calendar.ics if on)        every post by day and time, with its route and status
  packs/<date>-<ITEM-ID>/                 ready to post: post.txt, first comment, visual, alt text, card
  weeks/<monday>/visuals/                 PNG, PDF and MP4 files with their check reports
  weeks/<monday>/review/                  review records
  weeks/<monday>/grill/                   your answers from /grill (internal notes)
  approvals.jsonl, post-log.md, learnings.md, memory/
  skill-overrides/, skill-learning/       skill changes you confirmed, and the feedback behind them
  usage/                                  token use per session
```

GitHub holds only the plugin. To back up your own posts, keep the state
folder in a separate private repository or a synced folder.

## Documentation

- [GUIDE.md](docs/GUIDE.md): the full how-to guide for every place it runs (PC, desktop app, web, mobile)
- [INSTALL.md](docs/INSTALL.md): requirements, install, update, uninstall, troubleshooting
- [SURFACES.md](docs/SURFACES.md): what works in Claude Code, Cowork and chat on web, desktop and mobile
- [APP-TEST.md](docs/APP-TEST.md): installing and testing in the Claude apps
- [USAGE.md](docs/USAGE.md): the weekly loop, stops, rule check and publishing
- [VISUALS.md](docs/VISUALS.md): references, brand guide, visuals, motion, voiceover and design learning
- [CONFIGURATION.md](docs/CONFIGURATION.md): every setting, file and environment variable
- [ROUTINES.md](docs/ROUTINES.md): optional scheduled runs
- [DESIGN.md](docs/DESIGN.md): architecture and design choices
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)

## Tests

```bash
python3 -m pip install pytest cairosvg pillow
python3 -m pytest -q tests
```

The tests use sample text in a temporary folder, never real posts. One test
walks a full week from setup to an approved post and stops before any real
scheduler call. Picture tests skip when CairoSVG is missing.

## Status and limits

- Checked: a clean install from the marketplace, the plugin validator, the
  full test suite, and the health check on a fresh state folder.
- Not yet run live: a full agent cycle on a real week, a real Publora
  schedule, and the Chrome analytics review. These need the owner's accounts.
- Hooks run in Claude Code and in Cowork on your computer. Chat on
  claude.ai loads the skills but no hooks or agents, so it makes drafts and
  never schedules; Cowork started from web or mobile is not confirmed to run
  hooks, so scheduling there waits on the guard check
  ([SURFACES.md](docs/SURFACES.md)). Scheduled routines rely on the prompts
  in [ROUTINES.md](docs/ROUTINES.md).
- Not yet tried by the author in the Claude desktop, web or mobile app; use
  [APP-TEST.md](docs/APP-TEST.md).
- The rule check is lexical. It can't judge tone or whether a claim is true;
  the compliance reviewer and you still do that.
- LinkedIn limits automated access to its site. The Chrome review reads only
  your own analytics, only when you start it, and only a few pages.
- This plugin isn't made by, endorsed by or connected with LinkedIn.
