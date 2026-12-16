# Sealquill: how to use guide

## Overview

Sealquill is a Claude plugin by Amar Singh (version 0.14.0). It runs LinkedIn posting as a weekly workflow: research trends, plan the week, write posts in your own voice, draw branded visuals and short videos, check every post against your rules, and publish only after you approve the exact final text.

It is built for any professional who posts on LinkedIn. Your topics, voice, brand and rules come from a setup wizard, not from the plugin, so nothing personal ships with it.

What you get:

- **Research:** trend scan from free web search (public LinkedIn posts included), plus an optional paid scraper (Apify) you switch on at setup.
- **Planning:** a weekly plan with slots (an anchor post on the main trend, pillar posts, and an upcoming-release post when one is due).
- **Writing:** drafts in your voice, a humanizer that removes AI phrasing, and skills for comments, replies, repurposing and profile review.
- **Design:** visuals drawn in your brand, a one-page brand guide, motion loops, slide videos for carousels and optional voiceover.
- **Checks:** every claim needs a source, your blocked names are never allowed, AI phrasing is flagged, and optional stricter rules (no dates, no quantities).
- **Approvals:** you type an approval line for the plan, optionally for drafts, and always for each final post. Nothing is scheduled without it.
- **Publishing:** to Publora when it is connected and the scheduling guards are running, or handed to you to post yourself.
- **Learning:** a weekly results review proposes learnings, design rules and skill changes; each takes effect only when you confirm it.
- **Memory:** a short digest each session, ranked memory search, notes, and token use per session.

This guide covers every feature and how it behaves on each place it can run: a PC with Claude Code (CLI or IDE), the Claude desktop app (chat and Cowork), Claude on the web, and the Claude mobile app.

## Where it runs

The plugin works in six places. They differ in what Claude can load (skills, commands, agents, hooks) and in whether the session runs on your own computer. Hooks matter most: they are the locks that stop scheduling without your typed approval.

| Place | Runs on | Loads | Approval lock | Publishing | Tested |
| --- | --- | --- | --- | --- | --- |
| PC: Claude Code (terminal, VS Code or JetBrains, desktop Code tab) | Your computer | Skills, commands, agents, hooks | Hard lock (hooks) | Publora or by hand | Yes, full test suite and a clean install |
| Desktop app: Cowork | Your computer | Skills, commands, agents, hooks | Hard lock (hooks) | Publora or by hand | Not yet (APP-TEST.md not run) |
| Desktop app: Chat | Anthropic's cloud sandbox | Skills and commands only | Rule only, no lock | By hand only | Not yet |
| Web: Chat (claude.ai) | Anthropic's cloud sandbox | Skills and commands only | Rule only, no lock | By hand only | Not yet |
| Web or mobile: Cowork in the cloud | Anthropic's cloud | Skills, commands, agents; hooks unconfirmed | Lock only if hooks run, else refused | Publora only if the lock is live | Not yet |
| Mobile app: Chat | Anthropic's cloud sandbox | Skills and commands only | Rule only, no lock | By hand only | Not yet |

How the plugin knows where it is: at the start it detects the place (claude-code, cowork, cowork-cloud, chat or scheduled). You can force a value with the environment variable `LINKEDIN_SURFACE` if detection is wrong.

What changes off your own computer (chat and cloud Cowork):

- Motion loops, slide videos and voiceover are switched off once by default, because ffmpeg and the voice model may not be there. You can switch them back on if the tools exist.
- The free voice model install and Claude in Chrome are refused.
- The results review uses numbers you paste instead of reading LinkedIn through Chrome.
- In chat, approvals are not saved to the state folder, and the scheduling lock does not exist, so chat makes drafts and hands posts to you.

Recommendation: do your first setup and your weekly cycle on a PC with Claude Code or in desktop Cowork. Use chat on web or mobile for quick drafts, rewrites, comments and replies.

## Install on a PC (Claude Code)

This covers Claude Code in a terminal, in VS Code or JetBrains, and in the Code tab of the Claude desktop app. All of them read the same plugin settings on your computer.

### What you need

| Item | Why | How to get it |
| --- | --- | --- |
| Claude Code | Runs the plugin | Validated on 2.1.346; the one-step install needs 2.1.275 or later |
| Python 3.9 or later | Runs the workflow scripts and hooks | Usually already installed; check with `python3 --version` |
| Drawing libraries | Draw the visuals | `/setup install`, then say yes: Pillow, CairoSVG and resvg go into a private Python in the state folder |
| ffmpeg (optional) | Motion loops and slide videos | Windows and macOS: the same yes installs it (winget, Homebrew); Ubuntu: `sudo apt install ffmpeg` |
| Access to the repo | The repo is private for now | Be added as a collaborator, or use a local copy |

### Install steps

1. Open the project folder you want to work in and start Claude Code there.
2. Add the marketplace: `/plugin marketplace add creativemyntra/sealquill`
3. Install the plugin: `/plugin install sealquill@sealquill`
4. Or do both in one step (2.1.275 or later): `/plugin install sealquill --marketplace creativemyntra/sealquill`
5. Start a new session so the commands, agents and hooks load.
6. Add `linkedin-state/` to the project's `.gitignore`. That folder holds your profile, voice, brand and approvals and must never be committed.
7. Check it: run `claude plugin list` in a terminal, then `/setup health` inside Claude Code.

From a terminal instead of inside Claude Code: `claude plugin marketplace add creativemyntra/sealquill` then `claude plugin install sealquill@sealquill`.

### Other ways to install

- **Local clone:** `git clone` the repo, then `/plugin marketplace add ./sealquill` and install as above.
- **One session only, for testing:** `claude --plugin-dir ./sealquill`

### Update and remove

- Update: `/plugin marketplace update sealquill`, then `/plugin update sealquill@sealquill`, then start a new session.
- Remove: `/plugin uninstall sealquill@sealquill`. Your `linkedin-state/` folder stays; delete it yourself if you want to.

### Private repo access

While the repo is private, Claude Code needs your GitHub login to fetch it. Run `gh auth login` once, or install from a local clone. Other people can install only after the repo is made public or they are added to it.

## Install in the desktop app, on the web and on mobile

You do not need the Claude Code CLI or an IDE. Plugins are added in the Claude app itself. Status: this path has not been tried end to end yet; the steps below follow Anthropic's plugin pages (read 14 Dec 2026) and the test list in `docs/APP-TEST.md`.

### Where to add it

| App | Where | Notes |
| --- | --- | --- |
| Claude desktop app (Mac or Windows) | Customize > Plugins | Covers both the Chat tab and Cowork on that computer |
| claude.ai on the web | Customize > Plugins | Covers web chat and Cowork started from the web |
| Claude mobile app | Install from the desktop app or the web | Plugins added to your account show in mobile chat; installing directly on the phone is not confirmed |

### Option A: add the marketplace

1. Open Customize > Plugins.
2. Choose Add marketplace and enter `creativemyntra/sealquill`.
3. Install `sealquill` from the list.
4. Open a new chat or Cowork task and type `/` to check that the commands are listed.

The repo is private for now. Anthropic's pages do not say whether a private repo works here. If it is refused, use option B.

### Option B: upload a zip

1. On a computer with the repo, make the zip:

```bash
cd sealquill
zip -r ../sealquill.zip . -x '.git/*' '.github/*' '*/__pycache__/*' '*/.pytest_cache/*'
```

2. Open Customize > Plugins and choose Upload, then pick the zip. Limits: 200 MB and 5,000 files (the plugin is far below both).
3. If the upload is refused, zip the folder's contents instead of the folder itself, so `.claude-plugin/`, `skills/`, `commands/` sit at the top of the zip.
4. Open a new chat or Cowork task and type `/` to check.

### After install

1. Run `/setup doctor`. The "Running in" row should say where you are (Cowork on your computer, Cowork in the cloud, or chat on claude.ai).
2. In chat, expect the warning "Publishing here: off". That is correct.
3. Run `/setup` to create your settings (next section).

### Keeping your settings in chat

Chat works in a sandbox, and the `linkedin-state` folder may not be there in the next chat. At the end of a chat session, download the folder as a zip. In the next chat, upload the zip and ask Claude to unpack it before you start. Cowork on your own computer keeps the folder in your work folder, so this step is not needed there.

## First run: the setup wizard

New here? Type `/start`. It takes you from an empty folder to your first post ready for review, one step at a time: the software check, your profile, voice, blocked names, topics and posting days, then the first week plan, the first draft and its picture. It reads where things stand from your state folder, so you can stop at any point and type `/start` again to carry on. Until your first post reaches review, each new session reminds you of the next step. It stops for your answers, for any install (only after your yes), for the plan approval and for your final approval, and it never posts or schedules.

Type `/setup` in the folder (Claude Code or Cowork) or the chat where you will work. The wizard creates `linkedin-state/`, asks one section at a time and ends with a health check. It never posts, schedules, commits or pushes. You can stop at any point; typing `/setup` again carries on from the first section not done. To redo one part, type `/setup <section>`, for example `/setup voice`.

### The sections in order

| # | Section | What it asks and saves |
| --- | --- | --- |
| 0 | `mode`, `install` | Lite (the default) or Full, then a one-pass software check. On your yes, `install` puts the drawing libraries into a private Python in your state folder and adds ffmpeg where it can |
| 1 | `profile` | Your name, LinkedIn profile link and time zone |
| 2 | `connectors` | Finds a scheduler (Publora) and a scraper (Apify) if connected. Flags: `--scheduler publora\|none --scraper apify\|none` |
| 3 | `voice` | Builds your voice profile from your past posts: pasted, found by free web search, or pulled by the scraper. Adds a short interview if you have fewer than 5 posts |
| 4 | `story` | Starts your story bank: real moments and opinions to draw on |
| 5 | `names` | Your blocked-names list (employer, clients, anything you never name). Saved to `denylist.txt` |
| 6 | `pillars` | Your main focus plus 2 to 5 content pillars |
| 7 | `workflow` | Posts per week, days, times, and channel (Publora or manual) |
| 8 | `choices` | Your workflow choices (see below) |
| 9 | `chrome` | Checks Chrome and the Claude in Chrome extension; picks how results are read: chrome, paste or scraper |
| 10 | `refs` | Your design references: theme, look, layouts, logo, fonts, as images or links. Marks each as your own or third-party |
| 11 | `brand` | Builds your brand kit and one-page brand guide from the refs; you approve it with `approve brand <ID>` |
| 12 | `images` | Picture tool: none (default), Canva, Figma, or an image API through an environment variable |
| 13 | `motion` | Motion loops and slide videos on or off; checks ffmpeg |
| 14 | `narration` | Voiceover on or off; optional free voice install |
| 15 | `routines` | Which scheduled runs you want (records the choice only) |
| 16 | `health` | Runs the doctor and tells you what to fix |

### Lite or Full (section 0)

Pick one when you start. Lite is the default for new users; switch any time with `/setup mode lite` or `/setup mode full`. Your voice, brand, blocked names and rules stay as they are when you switch.

| | Lite | Full |
| --- | --- | --- |
| Best for | Any Claude app, phone included | Claude Code or Cowork on your own computer |
| Posts a week | 2 | 3 to 5 |
| Formats | Text post with one still card | Text, carousel, poll and article |
| Approval stops | Final only (always on) | Plan, draft and final |
| Visuals | One still card from your brand kit | Stills, motion loops, slide videos, picture tools |
| Publishing | Ready-to-post pack | Publora when connected, else the pack |
| Results review | You paste the numbers | Paste, Chrome or the scraper (each with its warning) |
| Learning | Feedback notes | Notes plus design and skill-change proposals |
| Routines | None | Optional weekly plan, draft batch and results review |
| Software | Python 3 and the drawing libraries | The same plus ffmpeg, and the voice model if you turn voiceover on |

Setup never changes an approval stop for you. When a mode needs a different stop, it prints the line, for example `gate plan off`, and you type it. Final approval is on in both modes.

### The software check

`/setup install` checks everything in one pass and ends with one question:

```text
Software check for Full on Windows (windows):
PASS     Python 3.9 or newer  (3.13.1)
MISSING  Pillow and a drawing library (pictures)
         run: /setup install --yes (asks first; installs into the state folder only)
MISSING  Cairo library (used by CairoSVG)
         run: /setup install --yes (adds resvg, which needs no Cairo)
MISSING  ffmpeg (motion loops and slide videos)  (stills only until it's there)
         run: /setup install --yes (asks first)
OPTIONAL Free Kokoro voice  (narration is off)
Should I install the drawing libraries (...) and ffmpeg for motion loops and slide videos (with winget)? ...
```

- One yes installs all of it, for your user only and with no admin rights. The drawing libraries go into a private Python inside `linkedin-state/tools/venv` (about 50 MB, free), so nothing goes into your system Python. resvg draws without the Cairo library; CairoSVG is used where Cairo is already there.
- ffmpeg comes from winget on Windows and Homebrew on macOS. On Linux it needs `sudo`, so Claude shows the line and you run it.
- If Python itself is missing, `/setup` offers to install it first (see [INSTALL](INSTALL.md#windows)). Nothing is ever installed from a hook or a scheduled run.

### Your workflow choices (section 8)

One command sets them all, or the wizard asks each:

```text
/setup choices --stops plan,final --publish manual --research free --trending on --upcoming on --start on-demand
```

- `--stops`: which approval stops you want. `final` is always on and cannot be removed. Add `plan` and or `draft` if you want them.
- `--publish auto|manual`: auto lets the scheduler post the exact approved text at the approved time; manual hands you the text and visual. Auto works only in Claude Code or desktop Cowork, where the hooks run. In chat every post is handed over by hand, whatever this says.
- `--research free|deep`: free uses web search only (public LinkedIn posts included). Deep also uses the Apify scraper, which costs money on your Apify account.
- `--trending on|off`: a weekly main trending post slot.
- `--upcoming on|off`: a watch list of upcoming releases and events.
- `--start on-demand|scheduled`: you start each cycle with `/weekly-cycle`, or routines start it.

### The image tool (section 12)

- `none`: the plugin draws everything in code (default, free).
- `canva` or `figma`: uses your connected Canva or Figma for one hero picture.
- `api`: an image API. You give only the name of an environment variable that holds the key (for example `LINKEDIN_IMAGE_API_KEY`). The key itself is never stored.
- Every picture request needs your typed `approve images <REQ-ID>` before anything is spent.

### Routines (section 15)

Three optional scheduled runs: `reach-review` (weekly results), `weekly-plan` (research and plan), and `draft-batch` (drafts for an approved plan). The wizard only records your choice. You create each routine yourself in the Claude app, using the prompts in `docs/ROUTINES.md`. Routines never schedule or publish; they stop at drafts.

### When setup is done

The health check lists each item as OK, WARN or FAIL, and for each FAIL the section that fixes it. It also fails if `linkedin-state/` could be committed to git. Next step: `/weekly-cycle`.

## The weekly cycle

The workflow runs once a week. Type `/weekly-cycle` (or `/weekly-cycle 2027-01-04` for a given Monday). It works out where the week stands, runs only the stages that are due, in order, and stops whenever it needs you. `/lw-status` shows where things stand at any time.

### The stages

| Stage | Agent | What it does | Leaves | Stops for you? |
| --- | --- | --- | --- | --- |
| Look back | `reach-analyst` | Reads results for posts out since the last review | `post-log.md`, proposed learnings | Learnings stop (on by default) |
| Watch | `release-watcher` | Checks official roadmaps, changelogs and event pages | `watch/upcoming.md` | No |
| Scan | `trend-scout` | Finds the week's main trend from primary sources and public LinkedIn posts | `weeks/<monday>/research.md` | No |
| Plan | `content-strategist` | Builds the week: angle, hook, outline, close and visual idea per slot | `plan.md` and one item per slot | Plan stop (optional) |
| Write | `post-writer`, `longform-writer` | Drafts each item in your voice, with first comment and sources | Item text | Draft stop (off unless you turn it on) |
| Design | `visual-designer` | Draws the visual, checks versions, shows the best; makes video if motion is on | Visual files | No |
| Review | `compliance-reviewer` | Runs every rule, cuts unsourced claims, builds the review pack | Review pack | Final approval (always on) |
| Publish | `publisher` | Schedules in Publora or hands the post to you | Scheduled or hand-off | Only when you ask in your own words |

Each agent writes its files in the state folder and moves items to the next status. The next agent picks up only items at the status it expects. A failed hand-off check stops the cycle and says what is missing.

### A typical week

1. Start: type `/weekly-cycle`. If posts went out since the last review, the look-back runs first and asks how to read results (Chrome, paste or scraper).
2. Watch and scan run on their own.
3. The plan appears in full. Read it, then type `approve plan 2027-01-04` (your Monday) on its own line. Edit first if you want changes; editing after approval voids it.
4. Drafts and visuals are made. If you turned the draft stop on, read the drafts and type `approve drafts 2027-01-04`.
5. The review pack appears: for each item, the exact final text, first comment, visual (and video), claims with sources, anything cut, and the check result.
6. Type `approve <ITEM-ID>` for each item you accept. Ask for changes on any you do not.
7. Publish: say in your own words that you want it scheduled (Publora connected and guards running), or take the hand-off and post it yourself.

### Slots

By default a week has three slots: an `anchor` post on the main trend, a `pillar` post, and either an `upcoming` post (when a watched release is due) or another pillar post. Polls and long-form pieces (articles, ebooks) come in now and then. Change the count, days and times with `/setup workflow`.

### Formats

| Format | Made by | Posted how |
| --- | --- | --- |
| Text post with one image | post-writer and visual-designer | Publora or by hand |
| Carousel | post-writer and carousel-builder | Publora only as its slide video; else a PDF you post by hand |
| Poll | poll-builder | By hand (Publora does not take polls) |
| Article | longform-writer | By hand |
| Ebook | longform-writer and ebook-designer | By hand (PDF) |

### Reach defaults

New setups start with defaults aimed at reach. Your own settings always win.

| Default | What it means | Change it |
| --- | --- | --- |
| Three posts a week | Two to five is the suggested range | `/setup workflow` |
| Tue, Wed and Thu, afternoon (14:00) | The days and time new setups get when you give none | `/setup workflow` |
| One story, one framework, one opinion post | The planner gives each post a kind and checks the mix | `/setup reach --mix story,framework,opinion` |
| A poll at most once a month | Polls are posted by hand | `/setup reach --polls-per-month N` |
| No links in the post body | A link in the post gets a warning; put it in the first comment | `/setup reach --links-in-body on` |
| Two or three hashtags | Fewer or more gets a warning | Type `hashtags <min> <max>` |
| Reply to early comments | The posting checklist reminds you to be around for the first hour or so | None needed |

Before you see the plan, `reach_plan.py check <monday>` warns on too many posts, a missing kind, a week without the full mix, too many polls in a month and two posts on one day. The plan either fixes each warning or says why it stays.

**Posting-time test (optional).** Setup offers it once. It alternates whole weeks between a morning and an afternoon time, four weeks by default, so every posting day is tried at both times. The weekly review compares the two once there are at least two logged posts at each time, and only proposes a change: you switch with `/setup workflow`. A few weeks of posts is a small sample, so read the result as a hint. Start or stop it yourself with `reach_plan.py time-test start` or `time-test stop`; scheduled runs can't.

### When chat has no agents

In chat (web, desktop Chat tab, mobile) no agents load. `/weekly-cycle` then runs each stage itself, one after another, with the same stops. It is slower and uses more of the chat, so one week per chat works best.

## Approvals and control lines

You control the workflow by typing short lines in the chat. Type each one on its own line, exactly as shown (case does not matter, a full stop at the end is fine). Only lines you type yourself count: an agent cannot approve anything. A line inside a longer pasted email or document, or in quoted text, is not recorded either, so send it in a short message of its own (a few words of your own beside it, like "looks good", are fine).

How they are recorded: in Claude Code and desktop Cowork a hook reads your message, checks the item and writes the approval to `approvals.jsonl`. Agents cannot write that file. In chat there is no hook, so approvals are not recorded in the state folder; the item stays at "reviewed" and is handed to you by hand.

### Approval lines

| Line | What it approves | Notes |
| --- | --- | --- |
| `approve plan <MONDAY>` | The week plan for that Monday (YYYY-MM-DD) | Editing the plan afterwards voids it |
| `approve drafts <MONDAY>` | The week's drafts | Only when the draft stop is on |
| `approve <ITEM-ID>` | The exact final text, first comment, visual and video of one item | Locked on. Recorded only if the review passed on the current text and the rule check passes now. Stores a hash: any later edit voids it |
| `approve brand <GUIDE-ID>` | Your brand kit and one-page guide | Writes `brand.json` and your design skill |
| `approve images <REQ-ID>` | One picture request with your image tool | Up to the request's count of pictures |
| `approve voice <REQ-ID>` | One voiced video with the paid voice | Exactly those lines; never in a scheduled run |
| `approve design-skill <ID>` | A design skill you imported | The visual designer reads it from then on |
| `approve design-rule <ID>` | A design rule learned from feedback or results | Saved as a new design version |
| `approve skill-change <ID>` | A change to how a skill works | Written to `skill-overrides/<skill>.md` |
| `posted <ITEM-ID>` | Not an approval: records that you posted an approved item | The calendar and the item's pack card show it as posted |
| `scheduled <ITEM-ID>` | Not an approval: records that you scheduled it in LinkedIn's own scheduler | Shown as scheduled; type `posted <ITEM-ID>` once it is live if the results review hasn't picked it up |

### Taking something back

| Line | Effect |
| --- | --- |
| `revoke <ITEM-ID>` | Withdraws an item approval; publishing is blocked again |
| `revoke plan <MONDAY>` | Withdraws the plan approval |
| `revoke brand <GUIDE-ID>` | Withdraws the brand approval (files stay until a new guide is approved) |
| `revoke images <REQ-ID>` | Pictures not yet made are no longer allowed |
| `revoke voice <REQ-ID>` | Withdraws it before it is used |
| `revoke design-skill <ID>` | Takes the imported design skill out of use (a copy is kept) |
| `revoke design-rule <ID>` | Declines a waiting rule, or removes a confirmed one |
| `rollback design <VERSION>` | Restores an earlier version of learned rules and brand kit, for example `rollback design v003` |
| `revoke skill-change <ID>` | Declines a waiting change, or removes a confirmed one |

### Switches

| Line | Effect |
| --- | --- |
| `gate plan on` / `gate plan off` | Plan stop on or off |
| `gate draft on` / `gate draft off` | Draft stop on or off (off by default) |
| `gate learnings on` / `gate learnings off` | Off lets the results review write learnings directly; voice and positioning still change only on your word |
| `rule dates on\|off` | Check for months, weekdays, relative dates and years |
| `rule quantities on\|off` | Check for digits, number words, percentages, money and counts |
| `rule banned_phrases on\|off` | Check for AI-signature phrases and engagement bait |
| `rule em_dash on\|off` | Check for em dashes |
| `rule replace_people on\|off` | Check for claims that AI replaces people or teams |
| `/setup tips --off` / `--on` | Turns the occasional tips off or on. Tips start after your first post reaches review, come at most once a day at the start of a session, and only cover features you haven't used yet |
| `hashtags <MIN> <MAX>` | Hashtag range; outside it you get a warning, for example `hashtags 3 5` |

The final approval (`approve <ITEM-ID>`) cannot be switched off. Your blocked names, the LinkedIn length limits and "every claim needs a source" are always on, whatever rule switches you change.

### Example

```text
approve plan 2027-01-04
```

Later, after reading the review pack:

```text
approve W2027-01-04-01
revoke W2027-01-04-02
```

Item IDs are the week's Monday plus a running number, so the first item of the week of 2027-01-04 is `W2027-01-04-01`. The review pack shows each ID.

## Publishing

Nothing goes out on its own. After you approve an item, the publisher acts only when you ask in your own words to schedule or publish it, and you have seen or named the time. Approving the text is not an instruction to publish.

### Two ways out

| Way | When | What happens |
| --- | --- | --- |
| Publora (auto) | Publora connected, LinkedIn linked in Publora, `--publish auto`, and the guards are running | The exact approved text and first comment are scheduled at the slot's time. The hook blocks the call if one word differs from what you approved |
| By hand (manual) | Everything else | You get the item's ready-to-post pack: the exact text, the first comment, the file and a checklist. Post it now, or schedule it with LinkedIn's own scheduler. The item is marked manual |

### The Publora check before scheduling

Before any Publora write, the publisher reads Publora's account and connections (read-only) and runs one check for the whole batch:

```bash
python3 skills/workflow-core/scripts/publish_preflight.py check <ITEM-ID> [<ITEM-ID> ...] \
  --connected yes --queue-limit 3 --queued 1 --horizon-days 7 --apply
```

Each item goes to Publora only when all of these hold: it is approved and its text still matches; the guards are running; your setup sends it to Publora; Publora takes the format; the post is up to 3,000 characters and the first comment up to 1,250; its time is at least 10 minutes away; LinkedIn is connected in Publora; the time is inside your Publora plan's horizon; and the queue has room (the soonest posts get the room first). Anything the publisher could not confirm counts as a no.

Every other item goes to its ready-to-post pack. With `--apply` it is marked manual, the reason is written on its card ("Why this pack: ..."), and the calendar is updated. If a Publora call fails later, the publisher runs the check again with `--publora-failed --apply` instead of trying another way. A post that went to its pack is never also sent to Publora: the publish guard refuses it, because it could post twice.

### The calendar and ready-to-post packs

Every post has a real day, time and time zone. The strategist sets them when it plans the week; any it leaves out get your setup's days and times when you approve the plan. `calendar.md` in your state folder lists every post, soonest first, with its format, route and status: planned, drafted, approved, scheduled, posted or missed. `/lw-status` shows today and the next seven days at the top.

When you approve an item, the hook writes its pack to `packs/<date>-<ITEM-ID>/`:

```text
post.txt           the exact approved text (checked against your approval)
first-comment.txt  if the post has one
visual.png, carousel.pdf, ebook.pdf or video.mp4 (+ poster.png)
alt-text.txt       what the visual shows, for screen readers
card.md            day, time and zone, route, status, approval, text check and a posting checklist
```

A by-hand card has two sets of steps for LinkedIn's own scheduler, one for a computer (Start a post, the clock icon next to Post, pick the date and time, Next, Schedule; scheduled posts are under View all scheduled posts) and one for the phone app (Post, the clock icon at the top, the date and time, Next, Schedule), then a reminder to add the first comment once the post is live. LinkedIn's scheduler takes times from about 10 minutes to about three months ahead; the card says so when a time falls outside that. A Publora card keeps the computer steps as a backup.

The date is only in the folder name, the card and the calendar, never in the post, the comment or the visual. Whatever the route, the pack is there: if Publora is down, full or not set up, post the pack by hand or with LinkedIn's scheduler. Then type `posted <ITEM-ID>` or `scheduled <ITEM-ID>` on its own line so the calendar keeps up. A post whose time passed without either shows as missed.

To move a post: `post_calendar.py slot <ITEM-ID> --date YYYY-MM-DD --time HH:MM`. The pack moves with it and the approval stays, because the text did not change. A post already scheduled in Publora is moved there first.

On a phone, or anywhere a folder is awkward, ask for a pack and Claude runs `post_calendar.py show <ITEM-ID>`: the approved text comes inline, ready to copy, with the picture attached. `post_calendar.py week-zip <monday>` makes one zip of the week's packs and the calendar for a single download.

Optional calendar file: `post_calendar.py ics on [--reminder 30]` also writes `calendar.ics`, one event per post with a reminder before it. Import it into your phone or Google Calendar yourself; nothing is added to a calendar for you. `post_calendar.py ics off` stops it.

### The scheduling guard

Before any Publora call the publisher runs a guard check:

- Every hook run writes a small file, `linkedin-state/.guard-alive`.
- The check passes only if that file is less than 12 hours old and the session is not chat or a scheduled run.
- If it fails, no Publora call is made at all; every item becomes a by-hand item and you are told why.
- Marking an item scheduled is refused on the same test.

In Claude Code and desktop Cowork this is a hard lock. In chat it is a rule Claude follows, because chat runs no hooks. If you connect Publora in a claude.ai chat, keep that in mind.

### What goes where

| Item | Publora | By hand |
| --- | --- | --- |
| Post with one image | Yes | Yes |
| Post with a motion loop | Yes, the approved video file only | Yes |
| Carousel | Only as its approved slide video | As a PDF document post |
| Poll | No (Publora does not take polls) | Yes |
| Article | No | Yes |
| Ebook | No | Yes, as a PDF |

### Videos

Your `approve <ITEM-ID>` covers the exact video file too. The publisher makes a draft, uploads that one file by its exact name, checks it is attached, then schedules. The hook refuses a carousel with no video, a PDF, a picture in place of the video, a different file name, and a video changed after approval.

### Connecting LinkedIn in Publora

This is your step, in Publora's own app: open Publora, connect your LinkedIn account, and approve the access LinkedIn asks for. Then run `/setup connectors --scheduler publora` and `/setup health` to check it is seen.

### What the publisher never does

Change a word of approved text; react, comment, reshare or delete on LinkedIn; post from the shell; retry a blocked call another way.

## Visuals, brand, motion and voice

The plugin learns your look from references, writes it down as a brand kit, and draws every visual in code so it is exact and repeatable. Every step that changes your look, or could cost money, waits for a line you type.

### From references to a finished visual

| Step | You do | The plugin does |
| --- | --- | --- |
| 1. References | `/setup refs`: add pictures or links, your logo, your fonts | Keeps each in `linkedin-state/brand/`, marked your own or third-party |
| 2. Style profile | Nothing (the `design-analyst` agent runs) | Measures colours, contrast and layout, and cites the reference behind each part |
| 3. Brand guide | Read the one-page guide | Proposes colours, type, logo use, picture notes, layout templates, a sample and the motion order |
| 4. Approve the look | `approve brand <ID>` | Writes `brand.json` and your design skill |
| 5. Each post | Nothing | The `visual-designer` draws versions, checks them, shows the best |
| 6. Final approval | `approve <ITEM-ID>` | Approves text, visual and video together |

Copy rule: third-party references teach style only. Their layouts are adapted (structure kept, spacing, art and type changed) and the guide is blocked if a template comes out too close. Your own posts, logo and fonts may be reused exactly.

If the analyst misses a colour you can see, say so. It sets it with `design_profile.py colour --role accent --hex #RRGGBB --refs <ref>`, which first checks the colour really appears in that reference.

Links to LinkedIn posts often cannot be fetched automatically. Use a screenshot instead.

### Bringing your own design skill

If you already have a design skill (a folder with a `SKILL.md`), `/setup refs` stages it with `design_import.py stage --from PATH`. Text, JSON and pictures are kept; scripts are kept as text and never run; any line that reaches beyond design is listed for you to read. Type `approve design-skill <ID>` to use it. If it describes a look different from your newest brand guide, choose one first, because the designer reads both.

### What each post gets

| Post type | Files |
| --- | --- |
| Single image | `<slug>.png`, a 360 px contact sheet, a check file; with motion on, `<slug>.mp4` (a loop that opens on the finished image) and a poster |
| Carousel | One PNG per page and `<slug>.pdf`; with motion on, `<slug>-slides.mp4` and a poster |
| Carousel with voiceover | The slide video reads the post aloud, captions burned in, plus `<slug>-slides.srt` |

### Quality checks on every version

The two-second glance test, one accent element per page, contrast, brand fonts and colours, spelling against the approved text, closeness to third-party references, and LinkedIn's file limits. Up to 3 tries are made; you see the best that passed. Say "show another" to see the next one.

### Settings

| Setting | Command | Default |
| --- | --- | --- |
| Motion loops and slide videos | `/setup motion --on`, `--off`, `--check` | On on your computer (needs ffmpeg); off in chat and cloud Cowork |
| Motion pace | `/setup brand --motion-pace calm\|steady\|lively` | Steady |
| Voiceover | `/setup narration --on`, `--off`, `--check` | Off |
| Free voice (Kokoro) | `/setup narration --install` | Not installed; about 350 MB one-time download, only on your yes; refused off your computer |
| Paid voice | `/setup narration --tool api ...` | Not set; each video needs `approve voice <REQ-ID>` |
| Picture tool | `/setup images --tool canva\|figma\|api\|none` | None: every picture drawn in code |

Without ffmpeg you still get the still image and an install hint.

### Voiceover text

The voice only reads words from the approved post. To read fewer lines, add a `## Voiceover` section to the item with the sentences to read; each must appear in the post. Voiced videos run 20 to 90 seconds.

### Pictures from an image tool

Code draws text, icons and layout. A picture tool (Canva, Figma or an API) is used only for a hero picture the code cannot draw, and only after `approve images <REQ-ID>`. Each picture is logged with where it came from. Scheduled runs never make pictures.

### How the look improves

Your notes on visuals and the post results become proposed design rules at the weekly review, each with its evidence. Nothing changes until you type `approve design-rule <ID>`. `revoke design-rule <ID>` removes one; `rollback design <VERSION>` restores an earlier version.

## Memory, learning, grill me and token use

### Memory

At the start of each session in Claude Code or Cowork you get a short digest: topics planned or used recently, what performed best, agreed learnings, what waits on you, and notes you saved. Agents search it before proposing a topic so angles are not repeated. In chat the digest is not loaded automatically (no hooks); type `/memory` to see it.

| Command | Does |
| --- | --- |
| `/memory` | Shows the digest |
| `/memory search agent gates` | Finds past items, notes, learnings, grill answers and skill changes, best match first. Understands word forms, synonym groups and small misspellings. It is keyword search, so try a second wording before deciding something is not there |
| `/memory note Prefer anchors on Tuesday` | Saves a note. Anything inside `<private>...</private>` is removed before saving |
| `/memory show <ITEM-ID>` | Shows one item's record |
| `/memory usage` | Token totals per model and per agent |

Memory is a record, never a permission: nothing in it approves a post.

### The results review and learnings

You start the review; it never runs in Chrome on a schedule. It reads only posts out since the last review.

- **Chrome:** with Chrome open and LinkedIn signed in, Claude in Chrome opens only your own analytics, activity and posts and reads impressions, reactions, comments and reposts. It does not type, fill forms or run scripts, and it stops after a small number of page loads. Works on your own computer only.
- **Paste:** if Chrome is closed, not signed in, or you are in chat or cloud Cowork, it asks you to paste the numbers. It never signs in for you.
- **Scraper:** if Apify is connected and chosen, it pulls reactions, comments and reposts (no impressions). This costs money on your Apify account. Only actors that read public posts with no login are used; your LinkedIn cookie is never asked for or sent.

Chrome and the scraper each carry some risk under LinkedIn's terms; paste carries none. See [LinkedIn's terms and the risks](LINKEDIN-TERMS.md).

Each post gets a row in `post-log.md`. The reach analyst then proposes Keep, Stop and Test lines; they become rules only when you agree (unless you typed `gate learnings off`). Voice and positioning change only on your word.

### Grill me

Before you approve a plan or a post, `/grill` asks hard questions one at a time: why this topic now, who it is for, what backs each claim, what a sceptic would say. Gaps come first (a claim with no source, no example of your own, no closing question, a pillar covered recently). Stop whenever you like; it never blocks a stop.

- `/grill plan 2027-01-04` grills the week plan.
- `/grill W2027-01-04-01` grills one post.
- `/grill` alone picks whatever waits on you now and says which.
- Answers are saved in `weeks/<monday>/grill/` as notes. Writers use them for redrafts; they are never post text and never an approval.
- The questions live in `skills/workflow-core/config/grill.json`; edit the wording freely.

### Skill changes from your feedback

When your feedback is about how a stage works ("always give me a poll option"), it is logged. When the same change comes up on two posts, or once if you said it applies from now on, it becomes a proposal at the weekly review with the feedback behind it.

- `approve skill-change <ID>` writes the line to `skill-overrides/<skill>.md`, which every agent reads before using that skill.
- `revoke skill-change <ID>` declines or removes it.
- The plugin's own skill files never change. The content rules and the workflow state cannot be changed this way (use your `rule` and `gate` lines), and a change that would remove a check, a review or an approval is refused.

### Token use

The Stop and SubagentStop hooks record each session's tokens (input, output, cache read, cache write) per model and per agent. `/memory usage` shows totals; `/lw-status` adds a one-line summary.

To use fewer tokens, lookup and bookkeeping agents run on smaller models: `release-watcher` on Haiku; `trend-scout`, `reach-analyst`, `design-analyst` and `publisher` on Sonnet. The agents that write or judge your words use your session's model. The digest is capped, and details come from search only when needed.

Limits: the report counts tokens, not money, and only sessions on your computer. Chat and cloud sessions and scheduled routines are not counted.

## Commands, skills and agents reference

### Commands

| Command | Use |
| --- | --- |
| `/setup [section]` | First-time setup, or redo one section (profile, connectors, voice, story, names, pillars, workflow, choices, chrome, refs, brand, images, motion, narration, routines, health) |
| `/weekly-cycle [monday]` | Run the stages that are due, up to the next stop |
| `/lw-status` | Today and the next seven days, what waits on you, what runs next, waiting rule changes, token line |
| `/memory [search ... \| note ... \| show <ID> \| usage]` | Workflow memory and token use |
| `/grill [plan <monday> \| <ITEM-ID>]` | Hard questions before you approve |

Every skill can also be run directly as `/sealquill:<skill>`, for example `/sealquill:post-drafting`. You can also just ask in plain words ("draft a reply to this comment") and Claude picks the skill.

### Writing skills (work any time, outside the weekly loop)

Everything they write is a draft. Comments and replies are handed to you to paste.

| Skill | Ask for |
| --- | --- |
| `post-drafting` | A post from a topic, notes, a transcript or an idea |
| `repurpose` | A post from your own talk, article, newsletter or slide deck |
| `humanizer` | Make a draft sound like you, check it for machine-sounding patterns, refresh your voice profile, or learn from edits you made |
| `story-interview` | Fill your story bank, or the material for one post |
| `hook-study` | Why another post's opening works (paste the post) |
| `comment-drafting` | A comment on someone's post, or a reshare line |
| `reply-drafting` | Replies to comments on your post |
| `comment-watch` | Which conversations still need you |
| `engager-review` | Whether the right people engage |
| `profile-review` | A profile check with drafted fixes (paste your profile) |
| `team-advocacy` | A plan for colleagues to post in their own voices |
| `poll-builder` | A poll: intro, question, options and a follow-up |
| `longform-outline` | An article or ebook outline and draft |

### Visual skills

| Skill | Makes |
| --- | --- |
| `metaphor-image` | One picture-led image built on a single visual metaphor |
| `explainer-visual` | An infographic: one icon per step, short labels |
| `carousel-builder` | A carousel of 6 to 9 pages as a PDF (and slide video with motion on) |
| `ebook-designer` | An ebook PDF with cover, contents and chapter pages |
| `visual-engine` | The shared drawing engine the others use |

### Workflow skills (used by the stages)

| Skill | Role |
| --- | --- |
| `trend-research` | Weekly trend scan and anchor topic |
| `release-watch` | Watch list of upcoming releases and events |
| `content-planning` | Turns research into the week plan |
| `content-rules` | Your rules as a checklist |
| `reach-review` | Weekly results review |
| `grill-me` | Hard questions before approval |
| `skill-learning` | Feedback into proposed skill changes |
| `workflow-memory` | Digest, search and notes |
| `workflow-state` | State folder, statuses, approval stops |
| `workflow-core` | Shared scripts and settings; loaded first |
| `setup-wizard` | Runs `/setup` |

### Agents (Claude Code and Cowork only)

| Agent | Stage | Model |
| --- | --- | --- |
| `reach-analyst` | Look back | Sonnet |
| `release-watcher` | Watch | Haiku |
| `trend-scout` | Scan | Sonnet |
| `content-strategist` | Plan | Your session's model |
| `post-writer` | Write posts, polls, comments | Your session's model |
| `longform-writer` | Write articles and ebooks | Your session's model |
| `design-analyst` | Style profile from references | Sonnet |
| `visual-designer` | Design | Your session's model |
| `compliance-reviewer` | Review | Your session's model |
| `publisher` | Publish | Sonnet |

### Hooks (Claude Code and Cowork only)

- **Session start:** shows where the week stands, loads the memory digest and marks the guards alive.
- **Your message:** records approval, revoke, gate, rule, hashtag and rollback lines you type.
- **Before Publora or LinkedIn tool calls:** blocks scheduling without a matching, unchanged approval.
- **Before file writes:** blocks agents from writing the approvals file.
- **Before picture or voice tool calls:** allows them only under your `approve images` or `approve voice` line.
- **Before Claude in Chrome calls:** keeps the results review to your own analytics pages.
- **Before Apify calls:** refuses any call that carries a LinkedIn login cookie, and any LinkedIn actor run while the scraper is off in setup.
- **After each write:** runs the rule check on the item just saved.
- **Session and agent stop:** rebuilds the memory digest and records token use.

### The state folder

```text
linkedin-state/
  profile.json        your settings and choices
  voice-profile.md    your voice
  story-bank.md       your stories and positions
  denylist.txt        blocked names
  brand.json, brand/  your brand kit and references
  weeks/<monday>/     research.md, plan.md, items/, visuals/, review/, grill/
  approvals.jsonl     your typed approvals (hooks only)
  post-log.md         results per post
  learnings.md        agreed learnings
  memory/             digest and notes
  skill-overrides/    confirmed skill changes
  usage/              token records
```

Keep this folder out of git. It is yours; the plugin never ships it.

## Using it in each place

### Feature matrix

| Feature | PC: Claude Code | Desktop: Cowork | Desktop: Chat | Web: Chat | Web or mobile: Cowork (cloud) | Mobile: Chat |
| --- | --- | --- | --- | --- | --- | --- |
| `/setup` wizard | Yes | Yes | Yes | Yes | Yes | Yes (typing long answers is slow) |
| Settings kept between sessions | Yes, in your folder | Yes, in your folder | Only if you re-upload the state zip | Same as desktop chat | Unconfirmed | Same as desktop chat |
| Research (free web search) | Yes | Yes | Yes | Yes | Yes | Yes |
| Deep research (Apify) | If connected | If connected | If connected | If connected | If connected | If connected |
| Week plan and drafts | Yes, by agents | Yes, by agents | Yes, run inline | Yes, run inline | Yes, by agents | Yes, run inline |
| Rule checks | On every save (hook) and at review | Same | At review only (no hook) | At review only | At review; on save only if hooks run | At review only |
| Approvals recorded | Yes (hook) | Yes (hook) | No | No | Only if hooks run | No |
| Still visuals (PNG, PDF) | Yes | Yes | If the sandbox installs CairoSVG and Pillow; else you get the spec | Same | If the tools install | Same |
| Motion loops and slide videos | Yes, with ffmpeg | Yes, with ffmpeg | Off by default | Off by default | Off by default | Off by default |
| Free voice (Kokoro) | Yes, after install | Yes, after install | Refused | Refused | Refused | Refused |
| Paid voice | Yes, per approval | Yes, per approval | No (no hook to check approval) | No | Only if hooks run | No |
| Results review in Chrome | Yes | Yes | No, paste numbers | No, paste numbers | No, paste numbers | No, paste numbers |
| Publish through Publora | Yes, with guards | Yes, with guards | Never; handed to you | Never | Only if `guard-check` passes | Never |
| Token use recorded | Yes | Yes | No | No | Only if hooks run | No |
| Tested by the author | Yes | Not yet | Not yet | Not yet | Not yet | Not yet |

### PC: Claude Code (terminal, IDE, desktop Code tab)

The full product. Use it for setup, the weekly cycle, approvals and publishing.

1. Open your LinkedIn work folder and start Claude Code there (`claude` in a terminal, or open the folder in VS Code or JetBrains with the Claude extension, or pick the folder in the desktop app's Code tab).
2. First time: `/setup`. After that: `/weekly-cycle` once a week, `/lw-status` whenever you want to see where things stand.
3. Approve by typing the lines in the chat panel. The hook confirms each one.
4. Keep Chrome open and signed in to LinkedIn if you use the Chrome results review.
5. Visual files are in `linkedin-state/weeks/<monday>/visuals/`; open them from your file explorer or the IDE.

### Desktop app: Cowork

Expected to work like Claude Code, because Cowork in the desktop app runs on your computer and loads agents and hooks. Not yet tested end to end.

1. Install the plugin in Customize > Plugins.
2. Start a Cowork task and choose your LinkedIn work folder, so `linkedin-state/` stays there between tasks.
3. Run `/setup doctor`. Expect "Running in: Cowork on your computer" and the hooks row OK.
4. Use `/setup`, `/weekly-cycle` and the approval lines as on a PC.
5. For motion, install ffmpeg on the computer first; for Chrome results, have Chrome and the extension ready.

### Desktop app: Chat

For drafting and reviewing, not for publishing.

1. Open a new chat and type `/` to see the commands.
2. If you set up before, upload your `linkedin-state` zip first and ask Claude to unpack it.
3. Run `/setup doctor`. Expect "Running in: chat on claude.ai" and "Publishing here: off".
4. Run `/weekly-cycle`; the stages run one after another and stop at the plan.
5. When you approve a post, you get its exact text and visual to post yourself on LinkedIn.
6. Before you leave, download the `linkedin-state` folder as a zip so the next chat can carry on.

### Web: claude.ai chat

Same as desktop Chat. Good for quick jobs from any computer: `/sealquill:post-drafting`, `:humanizer`, `:reply-drafting`, `:comment-drafting`, `:hook-study`, `:profile-review`.

### Web or mobile: Cowork in the cloud

A Cowork task started from claude.ai or the mobile app runs in Anthropic's cloud, not on your computer.

1. Start the task and run `/setup doctor`. Expect "Running in: Cowork in the cloud", with motion and voice off.
2. Run `/setup` or `/weekly-cycle` as usual; agents run the stages.
3. Before any scheduling, the publisher runs `guard-check`. If hooks run there, it passes and Publora works with the same locks. If not, everything is handed to you. Which one happens is not yet known; please note the result.
4. Chrome results and the free voice install are refused; paste your numbers for the review.

### Mobile app: Chat

Best for small jobs on the go:

- Read and approve a plan or review pack that was prepared on your PC (the approval still needs to be typed in a Claude Code or Cowork session to be recorded and to unlock publishing).
- Draft a comment or a reply: paste the post or comment and ask.
- Save an idea with `/memory note ...` (only if your state folder is in that chat).
- Run a quick `/grill` on a draft.

Plugins installed from the desktop app or the web show in mobile chat. Installing directly on the phone is not confirmed.

### Recommended way to work

- Monday on a PC (Claude Code or desktop Cowork): `/weekly-cycle` to the plan, approve the plan, let drafts and visuals run, review and approve, publish.
- During the week on any device: comments, replies and quick rewrites in chat.
- After posts go out, on the PC: the results review with Chrome, then agree the learnings.

## Troubleshooting

Start with `/setup health` (or `/setup doctor`). It shows where you are running and an OK, WARN or FAIL for each part, with the section that fixes each FAIL.

### Install

| Problem | Fix |
| --- | --- |
| `/setup` is not in the `/` list | Start a new session after installing. In the app, check Customize > Plugins shows the plugin as on |
| Marketplace add fails with an access error | The repo is private. On a PC run `gh auth login`, or install from a local clone. In the app, use the zip upload |
| Zip upload refused in the app | Zip the folder's contents so `.claude-plugin/` is at the top of the zip, and check it is under 200 MB and 5,000 files |
| Old version still running after an update | `/plugin marketplace update sealquill`, `/plugin update sealquill@sealquill`, then a new session |
| "workflow-core scripts not found" | In chat, ask Claude to load the `workflow-core` skill first, then run the command again (chat copies a skill's folder only once it is loaded). On a PC, reinstall the plugin |
| Visual commands cannot find the engine in chat | Ask Claude to load the `visual-engine` skill too before drawing |

### Setup and state

| Problem | Fix |
| --- | --- |
| "denylist is missing" | Run `/setup names` |
| Health check fails on git | Add `linkedin-state/` to `.gitignore` |
| Settings gone in a new chat | Chat keeps files only in that chat's sandbox. Upload your saved `linkedin-state` zip and ask Claude to unpack it |
| "Running in" shows the wrong place | Set the environment variable `LINKEDIN_SURFACE` to `claude-code`, `cowork`, `cowork-cloud`, `chat` or `scheduled` |
| Switch warning in the health check | Your gate lines do not match the stops you chose in `/setup choices`. Type the `gate ... on\|off` lines to match |

### Approvals

| Problem | Fix |
| --- | --- |
| `approve <ITEM-ID>` not recorded | The line must be on its own line, typed by you, in a short message without pasted or quoted text. The item must have passed review on its current text and pass the rule check now. The hook's note says which part failed |
| Approval voided | The text, first comment, visual or video changed after you approved. Read the new version and approve again |
| Approvals do nothing in chat | Expected: chat runs no hooks. Approve in Claude Code or desktop Cowork to record it |
| Hooks not running on a PC | Check the plugin is enabled and `python3` works in your terminal. Run `/setup health` |

### Visuals and video

| Problem | Fix |
| --- | --- |
| "can't draw pictures yet", "Cairo" or "cairosvg" error | Run `/setup install` and say yes: it adds resvg, which needs no Cairo |
| Only a spec, no picture, in chat | The chat sandbox could not install the drawing tools. Render it later in Claude Code or Cowork |
| No video, only the image | ffmpeg is missing or motion is off. Run `/setup motion --check` |
| Voice install refused | Expected off your computer. Install on a PC or desktop Cowork with `/setup narration --install` |
| Visual keeps failing checks | After 3 tries you are shown the best version with the check result. Say what to change, or add a note so it becomes a design rule |
| A reference link would not load | LinkedIn pages block automatic fetching. Use a screenshot |

### Publishing

| Problem | Fix |
| --- | --- |
| A post went to its pack instead of Publora | Its card says why under "Why this pack". Fix that (for example, connect LinkedIn in Publora or wait for room in the queue) and post this one by hand or with LinkedIn's scheduler |
| Everything is handed to me by hand | Check: Publora connected (`/setup connectors`), LinkedIn linked inside Publora, `--publish auto` chosen, and you are in Claude Code or desktop Cowork. In chat, by hand is expected |
| "Guards not running" | The guard file is older than 12 hours or hooks did not run. Start a new session in Claude Code or Cowork and try again. Never create the file by hand |
| Publora call blocked | The text differs from what you approved, or the video file changed. Re-approve the current version |
| Carousel not scheduled | Publora takes a carousel only as its approved slide video. Turn motion on, or post the PDF by hand |

### Results review

| Problem | Fix |
| --- | --- |
| It asks me to paste numbers | Chrome is closed, not signed in to LinkedIn, the extension is missing, or you are in chat or the cloud. Paste impressions, reactions, comments and reposts per post |
| "Nothing new to review" | No posts went out since the last review |

### Getting help

Run `/setup doctor`, copy the result, and note where you were running (for example "desktop app on Mac, Cowork"). That is the most useful report for the plugin's author.

## Limits and what is not tested yet

### Tested

- Claude Code on Linux: the full test suite (162 tests), the repo checks, `claude plugin validate`, and a clean install into an empty home folder. The hooks resolve, the guard check fails before the first hook run and passes after it, and the script locator works without `CLAUDE_PLUGIN_ROOT`.
- GitHub checks (verify and scan) were green on the v0.5.0 pull request.

### Not tested yet

The test list in `docs/APP-TEST.md` has not been run. Until it is, treat these as expected, not proven:

- Installing in the Claude app by marketplace or zip, and whether a private repo is accepted there.
- Which zip layout the app accepts.
- Desktop Cowork running agents and hooks as Claude Code does.
- Whether hooks run in Cowork started from web or mobile (Anthropic's pages do not say; an unofficial GitHub report says command hooks do run).
- Chat: whether the sandbox can install CairoSVG and Pillow, and whether the state folder survives between chats.
- Installing a plugin directly from the mobile app.
- Claude Code on macOS and Windows (the scripts are plain Python and expected to work, but were run on Linux).

### Known limits

- In chat the approval lock is a rule Claude follows, not a hard lock, because chat runs no hooks. Do not connect Publora in a claude.ai chat if you want the hard lock.
- Approvals typed in chat are not recorded.
- Publora does not take polls, articles or PDFs; those are always posted by hand.
- The scraper (Apify) gives reactions, comments and reposts, not impressions, and costs money on your Apify account.
- The Chrome review needs Chrome open and signed in, on your own computer; LinkedIn limits automated access, so it stays within what you could read by hand.
- Scheduled routines do not load plugins: they stop at drafts, cannot read Chrome, and never schedule or publish.
- Token reports count tokens, not money, and only sessions with hooks.
- The repo is private, so other people cannot install until it is made public or they are added.

### Help test it

Follow `docs/APP-TEST.md` in each app and note for each step what you expected, what happened, and the app and device. A screenshot of `/setup doctor` helps most.
