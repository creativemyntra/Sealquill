# Sealquill

[![Verify plugin](https://github.com/creativemyntra/sealquill/actions/workflows/verify-references.yml/badge.svg)](https://github.com/creativemyntra/sealquill/actions/workflows/verify-references.yml)
![Version 0.14.1](https://img.shields.io/badge/version-0.14.1-22D3EE)
![Licence MIT](https://img.shields.io/badge/licence-MIT-22D3EE)
![Claude plugin](https://img.shields.io/badge/Claude-plugin-0B1020)

**Your LinkedIn week, researched, written and designed for you. Nothing goes out until you seal it.**

Sealquill is a Claude plugin that turns LinkedIn posting into a governed
weekly workflow. It researches what matters in your field, plans the week,
drafts posts in your voice, designs picture-led visuals in your brand, checks
everything against your rules, and schedules a post only after you type your
approval for that exact text. The approval is enforced by hooks, not by a
prompt, so no instruction can skip it.

**Version:** 0.8.0 ([CHANGELOG](CHANGELOG.md)) ·
**Licence:** MIT ([LICENSE](LICENSE)) ·
**Author:** Amar Singh ([github.com/creativemyntra](https://github.com/creativemyntra)) ·
**Support:** [GitHub Issues](https://github.com/creativemyntra/sealquill/issues)

![Sample visuals drawn by the plugin from neutral example posts, in four of its looks](docs/assets/gallery.png)

*Sample visuals from the example specs that ship with the plugin, in the
`clean`, `calm`, `bold` and `agent` looks. Your own visuals use your brand.*

---

## Contents

- [Why Sealquill](#why-sealquill)
- [Use cases](#use-cases)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Install](#install)
- [Set up once](#set-up-once)
- [Daily use](#daily-use)
- [What the hooks guarantee](#what-the-hooks-guarantee)
- [Data and privacy: what Sealquill sends](#data-and-privacy-what-sealquill-sends)
- [Where it runs](#where-it-runs)
- [Where your files are kept](#where-your-files-are-kept)
- [FAQ](#faq)
- [Documentation](#documentation)
- [Status and limits](#status-and-limits)
- [Licence and credits](#licence-and-credits)

## Why Sealquill

Posting well on LinkedIn every week takes research, writing, design and
review. Most AI tools speed up one of those and leave the judgment to luck.
Sealquill runs all of them as one workflow, with stops where you decide.

- **A full pipeline, not a prompt.** Ten agents, one per stage: look back,
  watch, scan, plan, write, learn your style, design, review and publish.
- **Your approval is a hard gate.** Hooks block scheduling, publishing,
  comments and reshares unless you typed `approve <ITEM-ID>` for that exact
  final text, first comment, visual and video. Any edit voids it.
- **Your voice, your brand.** Setup learns your writing voice from your past
  posts and a short interview, and builds a brand kit and a one-page brand
  guide from your own references.
- **Picture-led visuals, with motion.** Single-image posts, carousels as PDF
  and slide video, short motion loops, and optional voiceover with a free
  local voice.
- **Your rules, checked three times.** Blocked names, AI-sounding phrasing
  and unsourced claims are caught when a draft is saved, at review and before
  publishing. Stricter rules (no dates, no quantities, no em dashes) are one
  switch away.
- **It learns, but only with your yes.** Results and feedback become proposed
  learnings, design rules and skill changes. Nothing changes until you confirm.
- **Free by default.** Research uses Claude's own web search. Scheduling
  (Publora), deeper LinkedIn data (Apify), picture tools and paid voices are
  optional and stay off until you choose them.

## Use cases

These are illustrations of how the plugin can be set up, not customer stories.

1. **A data scientist building authority.** Sets three posts a week on
   applied machine learning. The weekly plan arrives with sourced angles;
   they approve it, review the drafts with their visuals, approve two and
   ask for another opening line on the third.
2. **A consultant who wants to stay visible without a ghostwriter.** Turns
   the draft stop off and keeps the plan stop on, so the plan is the only
   decision until the final review pack.
3. **A founder sharing a product journey.** Puts company and customer names
   on the blocked list, so a draft that mentions one fails the check before
   review, and uses the upcoming-releases watch to plan launch posts.
4. **A job seeker or career changer.** Uses `profile-review` and
   `story-interview` to turn experience into a profile rewrite and a bank of
   real stories, then posts by hand from ready-to-post packs.
5. **A team lead running employee advocacy.** Uses `team-advocacy` to plan a
   program where colleagues post in their own voices, each with their own
   approval gate.
6. **A professional on the move.** Drafts and reviews in chat in the Claude
   mobile app, where Sealquill never schedules, and finishes scheduling later
   in Claude Code or Cowork on a computer.

## Quick start

```text
/plugin marketplace add creativemyntra/sealquill
/plugin install sealquill@sealquill
```

Start a new session so the hooks load, then:

```text
/start            # new here? goes step by step to your first draft, and resumes
/setup            # one section at a time, ends with a health check
/weekly-cycle     # runs the stages that are due and stops at each stop
/lw-status        # shows what waits on you
```

The repository is private for now, so the install lines work only for GitHub
accounts with access until it is made public.

## How it works

```mermaid
flowchart LR
  A[Look back<br/>reach-analyst] --> B[Scan and watch<br/>trend-scout, release-watcher]
  B --> C[Plan<br/>content-strategist]
  C -->|approve plan| D[Write<br/>post-writer, longform-writer]
  D -->|approve drafts, optional| E[Design<br/>design-analyst, visual-designer]
  E --> F[Review pack<br/>compliance-reviewer]
  F -->|approve ITEM-ID, always on| G{Publish}
  G -->|auto| H[Publora schedule]
  G -->|manual| I[Ready-to-post pack]
  H --> J[Calendar and post log]
  I --> J
  J --> A
```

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
| Publish | `publisher` | Checks each approved post first (LinkedIn connected, room in the queue, inside your plan's horizon), schedules the ones that pass in Publora, and sends the rest to a dated ready-to-post pack with the reason and LinkedIn scheduler steps for a computer and the phone app |

Every approved post lands in `calendar.md` by day and time, with its route
(Publora, LinkedIn's own scheduler, or by hand) and its status.

### Skills you can call directly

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

## Install

Pick one route. Full details, updates and troubleshooting:
[docs/INSTALL.md](docs/INSTALL.md).

### Claude Code (terminal or IDE)

From the plugin's own marketplace:

```text
/plugin marketplace add creativemyntra/sealquill
/plugin install sealquill@sealquill
```

Or from the author's marketplace:

```text
/plugin marketplace add creativemyntra/linkedin-automation
/plugin install sealquill@creativemyntra
```

### Claude desktop, web and mobile apps

No terminal or IDE needed. In the app, open **Customize > Plugins > Add**,
then either add the marketplace `creativemyntra/sealquill`, or choose
**Upload plugin** and pick the zip built by:

```bash
python3 .github/scripts/build_zip.py   # writes dist/sealquill-<version>.zip
```

The zip holds one top-level `sealquill/` folder with
`.claude-plugin/plugin.json` inside, as the upload expects. From the first GitHub
release on, each release also has this zip attached, with its SHA-256, so you
can download it there instead of building it. Step-by-step app
checks: [docs/APP-TEST.md](docs/APP-TEST.md).

### Requirements

- Claude Code with plugin support (checked on 2.1.347), or a Claude app with
  plugins.
- Python 3.9 or later, standard library only. If it's missing, `/setup`
  installs it on your yes (on Windows for your user only, no admin). Works
  on Windows in Git Bash and PowerShell; the Store `python3` shortcut is never
  used. Details: [docs/INSTALL.md](docs/INSTALL.md#windows).
- Visuals and videos: `/setup install` checks everything in one pass and asks
  one question. On your yes it installs the drawing libraries (Pillow, CairoSVG
  and resvg, which needs no Cairo) into a private Python in your state folder,
  and ffmpeg for motion loops (winget on Windows, Homebrew on macOS), all for
  your user only. On Linux it prints the `sudo` line for ffmpeg.
- Optional: the free Kokoro voice
  for voiceover (`/setup narration --install`, about 350 MB, off by default).
- Optional connectors: Publora (scheduling), Apify (your posts and
  engagement), Canva or Figma (pictures), Claude in Chrome (your own post
  analytics). Everything works without them.

## Set up once

`/setup` asks one section at a time and ends with a health check. Type
`/setup <section>` to redo one part.

| Section | What you choose |
| --- | --- |
| `mode`, `install` | Lite (the default) or Full, then a one-pass software check |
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

Lite, the default, is two text posts a week with one still card each, final
approval only and a ready-to-post pack, and runs in any Claude app. Full adds
carousels, polls and articles, plan and draft stops, motion and slide videos,
Publora, proposals and routines, and is best in Claude Code or Cowork
([Lite or Full](docs/GUIDE.md#lite-or-full-section-0)).

New setups start with reach defaults: three posts a week on Tue, Wed and Thu
in the afternoon, one story, one framework and one opinion post, a poll at
most once a month, links in the first comment, and two or three hashtags. An
optional four-week test compares a morning and an afternoon time and only
proposes a change. Your own settings always win
([guide](docs/GUIDE.md#reach-defaults)).

Choices that carry a risk (a scraper, reading LinkedIn pages in Chrome, a
paid image or voice API) come with a one-line warning in setup and stay off
until you pick them. [LinkedIn's terms and the risks](docs/LINKEDIN-TERMS.md)
explains each one and how to keep the risk at none.

## Daily use

| You type | What happens |
| --- | --- |
| `/start` | Guides a new user from an empty folder to a first post ready for review; resumes where you stopped |
| `/weekly-cycle` | Runs the stages that are due and stops at each stop |
| `/lw-status` | Shows what waits on you |
| `/memory [search words \| usage]` | Shows or searches the workflow memory (ranked), or token use |
| `/grill [plan <monday> \| <ITEM-ID>]` | Hard questions before you approve; optional |
| `/setup [section]` | Re-runs setup, or one section of it |
| `/setup tips --off` | Stops the occasional tips about features you haven't used (`--on` brings them back) |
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

## What the hooks guarantee

- Nothing is scheduled, published, commented on or reshared unless you
  typed `approve <ITEM-ID>` for that exact text, first comment and the words
  on its visual (and the video file, when there is one). Any edit afterwards
  voids the approval. This stop can't be turned off.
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
- No Apify call carries a LinkedIn login cookie, and no LinkedIn scraper runs
  unless you turned the scraper on in setup.
- Each session's token use is recorded from Claude Code's own transcript, so
  `/memory usage` shows what the work actually used.

Hooks run in Claude Code and in Cowork. Chat in the Claude apps doesn't run
hooks or agents, so there Sealquill drafts and never schedules
([docs/SURFACES.md](docs/SURFACES.md)).

## Data and privacy: what Sealquill sends

Sealquill has no server of its own and collects nothing. Its scripts reach
the network only for the optional features below, and only after you turn
them on.

| What | Sent where | When |
| --- | --- | --- |
| Research queries | Claude's own web search | Every research run (no extra service) |
| Post text, media and schedule time | Publora, through its connector | Only if you connect Publora and approve the post |
| Requests for your public posts and engagement | Apify, through its connector | Only if you turn the scraper on in setup |
| Nothing (your analytics are read on screen) | Your own Chrome, on linkedin.com | Only if you choose Chrome review and start it |
| Picture prompts | The image API you name in setup (Canva and Figma optional) | Only for a request you approved with `approve images` |
| Narration text | The speech API you name in setup | Only for a video you approved with `approve voice` |
| A model download request | github.com and pypi.org (Kokoro voice files) | Only when you run `/setup narration --install` |

- Keys for picture and voice APIs are read from an environment variable you
  name. Sealquill never stores, logs or prints a key.
- Your profile, voice, stories, blocked names, drafts, visuals, approvals and
  memory stay in your local state folder.
- Connectors are separate services with their own terms and pricing.
  LinkedIn limits automated access to its site; setup warns you before you
  turn on the scraper or Chrome review.

## Where it runs

| Place | Drafts and visuals | Hooks and approval gate | Scheduling |
| --- | --- | --- | --- |
| Claude Code (terminal, IDE) | Yes | Yes | Yes, after `approve <ITEM-ID>` |
| Cowork in the desktop app | Yes | Yes | Yes, after `approve <ITEM-ID>` |
| Chat on web, desktop or mobile | Yes (skills only) | No | Never |
| Scheduled routines | Drafts only | Prompt rules only | Never |

Details, including Cowork started from web or mobile:
[docs/SURFACES.md](docs/SURFACES.md).

## Where your files are kept

Everything personal stays in one folder on your computer, `./linkedin-state`
(or wherever `LINKEDIN_STATE_DIR` points). It is never meant to be
committed: the health check fails if it could be committed from your working
folder.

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

## FAQ

**Can Sealquill post without me?**
No. Publishing needs your typed `approve <ITEM-ID>` for the exact final
content, and scheduled runs never publish.

**Do I need Publora or Apify?**
No. Without Publora you get dated ready-to-post packs to post by hand or in
LinkedIn's own scheduler. Without Apify, research uses free web search, and
results can be pasted in or read in Chrome.

**Does it cost anything to run?**
The plugin is free. Optional services (Publora, Apify, picture and speech
APIs) have their own pricing, and Sealquill never spends on them without a
request you approved.

**Will it sound like me or like a bot?**
Drafts start from your own voice profile and stories, and the `humanizer`
check flags AI-sounding phrasing before review.

**Can I use it in the Claude mobile app?**
Yes, for drafting and reviewing in chat. Scheduling waits for Claude Code or
Cowork, where the hooks run.

**I used LinkedIn Content Workflow before. What changes?**
Only the name and the install line. Your state folder carries over:
[docs/INSTALL.md](docs/INSTALL.md#moving-from-linkedin-content-workflow).

**Is it made by LinkedIn?**
No. Sealquill isn't made by, endorsed by or connected with LinkedIn.

## Documentation

- [GUIDE.md](docs/GUIDE.md): the full how-to guide for every place it runs (PC, desktop app, web, mobile)
- [INSTALL.md](docs/INSTALL.md): requirements, install routes, update, uninstall, troubleshooting
- [SURFACES.md](docs/SURFACES.md): what works in Claude Code, Cowork and chat on web, desktop and mobile
- [APP-TEST.md](docs/APP-TEST.md): installing and testing in the Claude apps
- [USAGE.md](docs/USAGE.md): the weekly loop, stops, rule check and publishing
- [VISUALS.md](docs/VISUALS.md): references, brand guide, visuals, motion, voiceover and design learning
- [LINKEDIN-TERMS.md](docs/LINKEDIN-TERMS.md): LinkedIn's terms, the risk of each optional feature, and how to keep it at none
- [CONFIGURATION.md](docs/CONFIGURATION.md): every setting, file and environment variable
- [ROUTINES.md](docs/ROUTINES.md): optional scheduled runs
- [DESIGN.md](docs/DESIGN.md): architecture and design choices
- [SUBMISSION.md](docs/SUBMISSION.md): how Sealquill ships (GitHub marketplace) and why the Claude plugin directory is on hold
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)

### Tests

```bash
python3 -m pip install pytest cairosvg pillow
python3 -m pytest -q tests
python3 .github/scripts/check_repo.py    # file rules, script calls, versions
```

The tests use sample text in a temporary folder, never real posts. One test
walks a full week from setup to an approved post and stops before any real
scheduler call. Picture tests skip when CairoSVG is missing.

## Status and limits

- Checked: install from both marketplaces in Claude Code, the zip format, the
  plugin validator, the repository's file rules, the full test suite, and the
  health check on a fresh state folder.
- Not yet run live: a full agent cycle on a real week, a real Publora
  schedule, the Chrome analytics review, and installs in the Claude desktop,
  web and mobile apps ([APP-TEST.md](docs/APP-TEST.md)).
- Ships through GitHub only. The Claude plugin directory is on hold because it
  accepts hooks and scripts only from Verified organizations
  ([SUBMISSION.md](docs/SUBMISSION.md)).
- The rule check is lexical. It can't judge tone or whether a claim is true;
  the compliance reviewer and you still do that.

## Licence and credits

MIT, see [LICENSE](LICENSE). Sealquill's writing skills were rewritten from
the MIT-licensed linkedin-skills project; its notice, the font licences (SIL
Open Font License) and other credits are in
[ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md). LinkedIn is a trademark of its
owner; Sealquill isn't affiliated with it.
