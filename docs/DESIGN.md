# Sealquill: design

Author: Amar Singh. Version 0.14.1. (Called LinkedIn Content Workflow up to 0.5.1.)

## Why this exists

Content work that starts with posts and visuals before the workflow is
settled tends to drift: trend research runs as a side step, the rules live in
prose, and approval is a convention in chat. There is no built-in focus: each owner
sets their own topics, audience and pillars in `/setup`. This plugin makes the workflow the product: each stage is an
agent with one job, the skills hold the method, and hooks enforce the rules
and the approval step mechanically.

## Gap audit (original goals against what existed)

| Goal | What existed | Gap | Fixed by |
| --- | --- | --- | --- |
| Research and latest trend checks | Ad hoc web searches inside the weekly-plan routine | No source list, no scoring against the owner's focus, no record of what was checked | `trend-scout` agent, `trend-research` skill, `research.md` with scores and sources |
| A main trending post each week | None | No fixed slot for the week's biggest story in the owner's field | `anchor` slot, required by the strategist's handoff check |
| Upcoming updates | None | Nothing watched announced releases or events | `release-watcher` agent, `release-watch` skill, `upcoming` slot |
| Post writing | A separate writing plugin, voice profile | A second install, and defaults that favour numbers and dated hooks that break the owner's rules | Writing skills inside the plugin (`post-drafting`, `humanizer`, `content-planning`, `story-interview`) that follow `content-rules`; lint hook on every draft |
| Polls | None | No format; Publora can't post polls | `poll-builder` skill, manual channel |
| Articles | None | No workflow | `longform-outline` skill, `longform-writer` agent |
| Ebooks | Ebook designer kept apart from the workflow | No writing step feeding it | `longform-writer` writes chapters and the designer spec |
| Visuals | Graphics PR skills plus an earlier design skill, copies out of sync | No place in a pipeline | `visual-designer` agent uses the visual engine that ships in this plugin, in the owner's brand |
| Rules (sources, blocked names, AI phrasing; optional stricter switches) | Prose in the voice profile; visual QA only | Nothing checked post text | `lint_content.py` with `skills/workflow-core/config/rules.json` and the owner's switches, run by hooks and agents |
| Approval before anything goes live | Chat convention | Nothing blocked a schedule call | Approval hook plus publish guard, hash-matched to the exact text |
| Scheduled posts | Publora connector (LinkedIn not yet connected) | No link between approval and the schedule call | `publisher` agent, guarded tools only |
| Learning loop | Empty learnings and post log | No process, no impressions source | `reach-analyst` agent, `reach-review` skill, Gate C |
| One source of truth | Several copies of the same files | Copies disagree | One state folder; routines read a copy of it |
| Context across sessions | None | Agents repeat topics and re-ask decisions | `workflow-memory` digest loaded at session start |
| First-time setup | Manual file edits | Nothing personal should live in the plugin | `/setup` wizard writing only the local state folder |

## Stages and agents

| Stage | Agent | Reads | Writes | Ends at |
| --- | --- | --- | --- | --- |
| Look back | `reach-analyst` | posts out since the last review; the owner's own analytics through Chrome, or pasted numbers, or scraper counts | `post-log.md`, proposed `learnings.md` lines | Gate C (the owner agrees a learning) |
| Watch | `release-watcher` | official roadmaps, changelogs, event pages | `watch/upcoming.md` with Due soon | |
| Scan | `trend-scout` | primary sources, top LinkedIn posts (format only) | `weeks/<monday>/research.md` | |
| Plan | `content-strategist` | research, watch, learnings | `plan.md`, one item file per slot (`planned`) | Gate A: `approve plan <monday>` |
| Write | `post-writer`, `longform-writer` | approved plan, voice profile, story bank | public sections of items (`drafted`) | |
| Design | `visual-designer` | `## Visual text` | rendered visual, spec (`designed`) | |
| Review | `compliance-reviewer` | items, sources | `review/<ID>.json` (`reviewed`), review pack | Gate B: `approve <ITEM-ID>` |
| Publish | `publisher` | approved items | Publora schedule (`scheduled`) or hand-off to the owner (`manual`) | |

The `weekly-cycle` command runs the stages that are due, in order, and stops
at each gate. Each agent runs `state_cli.py check <stage>` before it reports
done; a failed check stops the hand-off.

### Weekly slots

- Three posts a week by default; `/setup` sets the count, days and times.
- Slot one is always the `anchor`: the research anchor, from the owner's seat.
- One slot becomes `upcoming` when the watch has a due-soon item.
- The rest are `pillar` posts covering the owner's lead pillars.
- Every other week a pillar slot may be a `poll`; a `longform` slot (article
  or ebook) only when a theme has already carried several posts.

## Skills

| Skill | Used by | Holds |
| --- | --- | --- |
| `workflow-state` | all agents | state layout, item format, statuses, gates, commands |
| `trend-research` | trend-scout | sources, queries, scoring, anchor choice, format reverse-engineering |
| `release-watch` | release-watcher | what goes on the watch list, table format, due-soon hand-off |
| `content-rules` | strategist, writers, designer, reviewer | the hard rules as a checklist, rewrites for flagged lines, upstream overrides |
| `poll-builder` | strategist, post-writer | poll shape and limits, manual posting, follow-up |
| `longform-outline` | strategist, longform-writer | article and ebook method, hand-off to the ebook designer |
| `reach-review` | reach-analyst | data sources, post-log, learnings rule |

Writing skills: `post-drafting`, `humanizer`, `content-planning`,
`story-interview`, `hook-study`, `repurpose`, `comment-drafting`,
`reply-drafting`, `comment-watch`, `engager-review`, `profile-review` and
`team-advocacy`, each written for this plugin's state folder, rules and
approval gate. The visual skills (visual engine,
metaphor image, explainer, carousel, ebook designer) ship inside this plugin.

## Hooks

| Event | Script | What it enforces |
| --- | --- | --- |
| UserPromptSubmit | `record_approval.py` | Records an approval only from the owner's own typed line (`approve <ID>`, `approve plan <monday>`, `approve brand <ID>`, `approve images <REQ-ID>`, `approve voice <REQ-ID>`, `approve design-skill <ID>`, `approve design-rule <ID>`, `approve skill-change <ID>`, `revoke ...`, `rollback design <VERSION>`), and settings changes only from typed `rule`, `gate` and `hashtags` lines. An item approval needs a passing review of the current text and a clean rule check; the text hash is stored. |
| PreToolUse (Publora, LinkedIn tools, Bash) | `guard_publish.py` | Scheduling, publishing, comments and reshares pass only when the exact text and first comment match an active approval. Plain drafts pass if the rule check is clean. Every other write (reactions, deletes, company tools) is blocked. Shell posting scripts and direct API calls are blocked. Fails closed, including when the denylist is missing. |
| PreToolUse (Write, Edit, Bash) | `guard_ledger.py` | Agents can't write the approval ledger, `profile.json`, the results review's state (`reach/`), the design learning (`design-learning/`, `design-skill/`), the skill learning (`skill-learning/`, `skill-overrides/`), the token record (`usage/sessions/`) or any file inside the installed plugin, and can only append names to the denylist. Running the plugin's own scripts is allowed. |
| PreToolUse (Claude in Chrome) | `guard_chrome.py` | Only while a Chrome results review is open: pages opened must be the owner's own analytics, activity list or posts on linkedin.com, within the review's page-load cap; sign-in pages, typing, forms, scripts and uploads are blocked. Outside a review it does nothing. |
| PreToolUse (Apify) | `guard_scraper.py` | Refuses any Apify call that carries a LinkedIn login cookie (by name, or a cookie or session field on a LinkedIn actor), and any LinkedIn actor run while the scraper is off in setup. Reading docs, actor details and stored results is allowed, and so is Apify use that isn't LinkedIn. Fails closed only on calls that mention LinkedIn |
| PreToolUse (image and voice generate tools, Bash) | `guard_images.py` | A connector's generate-image tool runs only if it is the image tool picked at setup and an owner-approved picture request (`approve images <REQ-ID>`) has a picture left; each call is counted, then goes to the normal permission prompt. Never in scheduled runs. Direct calls to image endpoints from the shell are blocked; the plugin's `images.py` checks the approval itself. Connector voice tools and direct calls to speech APIs are blocked too; the plugin's `voice.py` runs a paid voice only on an approved request. Fails closed. |
| PostToolUse (Write, Edit) | `lint_hook.py` | Every item an agent writes is rule-checked; errors go back to the agent. Drafting before Gate A is flagged. Editing an approved item voids the approval and resets it to `drafted`. |
| SessionStart | `state_cli.py summary`, `memory_cli.py inject` | Shows what waits at each gate and loads the workflow memory digest. |
| Stop | `memory_cli.py build`, `usage_cli.py record` | Rebuilds the memory index and digest from the state folder, and records the session's token use from its transcript. |
| SubagentStop | `usage_cli.py record` | Records token use again when a subagent finishes, so each agent's share is counted. |

### The rule check

`skills/workflow-core/config/rules.json` holds the rules as data: months, weekdays, relative dates,
quantity words and phrases, digits, %, currency, banned AI-signature phrases,
"replaces the team" claims, em dashes, length limits and the hashtag range.
Names the owner wants blocked (employer, clients, colleagues, private
project names) go in the local `denylist.txt` in the state folder, never in the repo. An item can pass a word
that is truly not a date or quantity (a product version) through its `allow:`
line; the denylist and the em dash can't be allowed, and the review pack shows
the owner every allowed word. Rule groups can be switched off by the owner
typing `rule <name> on|off`; the denylist is always on.

The source rule is checked on the item file, also with no switch: each
public sentence with a digit or a phrase from `claim_markers` must be covered
by a `## Claims` line whose link is listed in `## Sources` (or marked `own:`).
`state_cli.py cut-unsourced` cuts what fails and keeps a list under
`## Cut claims` for the review pack. The words of a claim, not the link,
are what the check matches; whether the page really says it is the
reviewer's job, and the owner sees every claim and link before approving.

## State and approvals

One folder, `LINKEDIN_STATE_DIR` or `./linkedin-state` (gitignored):
`weeks/<monday>/{research.md, plan.md, items/, review/, visuals/}`,
`watch/upcoming.md`, `approvals.jsonl`, `post-log.md`, `learnings.md`,
`voice-profile.md`, `story-bank.md`, `denylist.txt`, `profile.json`,
`memory/`.

Handoffs are by status, never by chat: an agent picks up only items at the
status its stage expects and leaves them at the next one. `state_cli.py
set-status` enforces the status table and refuses `approved`.

Approvals are a ledger of hashes. The approval hook writes one line per
approve or revoke with the hash of the post text, the first comment and all
public sections. The publish guard compares the tool call's text to those
hashes, so an edit after approval, by anyone, blocks the schedule until the owner
approves again.

## Setup and per-user configuration

Nothing personal ships in the plugin. `/setup` (the `setup-wizard` skill over
`skills/workflow-core/scripts/setup_wizard.py`) asks one section at a time and writes only to the
state folder: `profile.json` (owner, connectors, pillars, workflow plan,
routines), `voice-profile.md`, `story-bank.md` and `denylist.txt`, each
started from `skills/workflow-core/config/templates/`. It is resumable (`status`), any section can
be re-run, and it ends with `doctor`, which checks the scripts, hooks, rules,
config and that the state folder is gitignored. The wizard can't change rule
switches or gates; those change only from the owner's typed lines.

## Workflow memory

Inspired by claude-mem's capture, compress, re-inject loop, written fresh and
much smaller. Capture is the state folder the agents already write; `build`
compresses it into `memory/items.jsonl` and `memory/digest.md` (recent topics,
best performers, agreed learnings, open approvals, saved notes); the
SessionStart hook injects the digest; `search` and `show` give details on
demand; `<private>` text is stripped from notes.

Chosen: plain files plus Claude Code hooks. Not chosen: a database, vector
search or a background worker. The data is small (a few items a week), the
files stay readable and editable by the owner, nothing needs installing, and
routines that can't load hooks can still read `digest.md`.

Search (0.4.0) ranks with BM25 over light word stems, widens each word with
`skills/workflow-core/config/search_synonyms.json`, and matches near-misspellings with Python's
difflib. Chosen over embedding search because it needs no model download, no
extra package and no network, and it explains itself. Its limit is stated in
the docs: a word with no stem, synonym or spelling link to the text won't
match.

## Learning and grilling

- Skill changes follow the design-learning pattern: feedback is logged,
  repeated feedback becomes a proposal with its evidence, and only the
  owner's typed `approve skill-change <ID>` puts it into use. The plugin's
  skill files never change; confirmed lines sit in `skill-overrides/` in the
  state folder, so an update of the plugin keeps them and the owner can read
  every one. The locked skills and anything that would remove a check are
  refused in code, not only in instructions.
- Grill me asks questions and keeps answers; it never edits a post and never
  approves. The questions come from a file the owner can edit, ordered so the
  ones pointing at a real gap come first.

## Token use

- Agents that look things up or keep records run on smaller models
  (`model:` in their front matter); the writers and the reviewer keep the
  session's model, because they shape the owner's words.
- The session digest has a length cap, and detail comes from search on
  demand.
- `usage_cli.py` reads the usage block Claude Code writes on every assistant
  message, counts each message once, and splits totals by model and agent.
  It reports tokens, not money: prices change and differ by plan, and a wrong
  figure would mislead.

## Routines and the chat

Routine sessions can't open files outside their session and don't load this
plugin, so hooks can't run there. They work from a copy of the state folder kept where the routine can
read it, using the same relative paths (`weeks/<monday>/
plan.md` and so on), and they never publish. Routine prompts are in [ROUTINES.md](ROUTINES.md):

| Routine | Becomes |
| --- | --- |
| Reach review (Mon) | `reach-analyst` steps, writing memory copies |
| Weekly plan (Mon) | `release-watcher` + `trend-scout` + `content-strategist`, stopping at Gate A in chat |
| Draft batch (Mon, approved plans only) | `post-writer` + `visual-designer` + `compliance-reviewer`, stopping at Gate B in chat |

A Claude Code session with this plugin and the state folder does any
approval and publishing, where the hooks apply.

## Visuals and brand

The visual engine ships in `skills/visual-engine/`. Colours, fonts, header,
footer and stamp come from `<state>/brand.json`, written by `/setup brand`;
without it the engine uses a neutral preset (`clean`, `calm`, `bold`, `agent`). Pages are
layered: a code backdrop, an optional picture (logged with its SHA-256 and source), code
graphics, and code text on top, so no AI-drawn lettering reaches a visual.
Pictures come from the image tool picked at `/setup images` (Canva or Figma
when connected, an image API key, or none for code scenes) through
`skills/workflow-core/scripts/images.py`: brand-styled prompts, a request the owner approves with
`approve images <REQ-ID>`, a cache, and a provenance line per picture. Fonts
are found in the brand's `fonts_dir`, the owner's `brand/fonts/` or the bundled `assets/fonts/`; a missing
font stops the render and names the file. The visual QA calls
`lint_content.lint_text`, so visuals follow the same rule switches and blocked
names as posts. It also checks every word against the item's approved text,
the fonts and colours against the brand kit, each page against third-party
references and the file against LinkedIn's limits (`skills/workflow-core/config/qa.json`). A spec
can carry variants: all are drawn and checked, the best one is shown, the
owner can ask for "show another", and a failing visual is redone up to
`max_tries` before the owner sees its issues. Carousels (PDF) always go to manual hand-over.

Design references (`/setup refs`) are kept in `<state>/brand/refs.json` with
an owner tag. `own` references may be reused exactly; `third-party` ones are
style references only, so their layouts are adapted and they can never be a
logo, font file or placed asset. The ledger guard keeps agents from editing
the list, so a tag changes only through the wizard.

The `design-analyst` agent turns those references into a proposed style
profile (`<state>/brand/style-profile.json`) with `skills/workflow-core/scripts/design_profile.py`.
Code measures colours, contrast and layout; the agent adds what only an eye
sees and the type category. Each entry names its references, third-party
layouts are marked `adapt`, and the profile changes nothing in `brand.json`
until the owner approves a brand guide.

`skills/workflow-core/scripts/brand_kit.py propose` turns the profile into a proposed kit and a
one-page brand guide (PNG and PDF) in `<state>/brand/guide/`. Text that fails
the 4.5:1 reading minimum is made darker (or lighter on a dark page) and the
guide says so. Layout templates keep the owner's own layouts exactly; a
layout from someone else's reference keeps its columns and alignment but gets
new margins, and the owner's type, colour and art. Each adapted template, and
the sample visual, is compared with its third-party source by
`skills/visual-engine/scripts/similarity.py` (where the content sits, and the
colour mix); a score of 0.85 or more blocks the guide.

The owner approves by typing `approve brand <ID>`. The approval hook checks
that the guide matches the files it was made from and that the style profile
hasn't changed since, records the approval in the ledger with a hash of the
kit, then applies it: the old `brand.json` goes to `brand/versions/`, the kit
becomes `brand.json`, and the owner's own design skill is written to
`<state>/design-skill/` (never into the plugin). The visual designer reads
that skill on every run and checks finished visuals with
`brand_kit.py similar`. The guard keeps agents out of the guide, the old
versions and the design skill. The guide's motion panel shows the order
elements enter as still frames, and the renderer makes that order move.

Motion loops: for a single image with `motion.on` (the default), the renderer
compares the finished image with its backdrop, finds the elements row by row
in reading order, and draws a loop that opens on the finished image, clears it
to the backdrop, brings the elements in at the brand's pace and holds the
finished image to the end. Frames are drawn with Pillow and piped to ffmpeg
(H.264); ffprobe then checks the file against `skills/workflow-core/config/video_limits.json`.
Remotion was ruled out by its licence for a marketplace plugin. ffmpeg is
called, never bundled: without it the still is used on its own. Loops cost
nothing, so scheduled runs make them too.

Slide videos: a carousel with motion on also becomes a 20 to 45 second
video, so it can be scheduled (the scheduler takes video, not PDF). The same
element finder animates each page; pages push in from the right, a progress
marker tracks the deck, and the video opens on the finished cover and ends
on the closing page. A video reaches the scheduler only through
`state_cli.py set-video` before review: the approval records the file's hash,
and the publish hook refuses a carousel with no video, a PDF or picture in
its place, an upload under another file name, and a video changed after
approval. The PDF stays the manual hand-over.

Voiceover: with narration on, the slide video reads the approved post aloud.
The script is never written by an agent: it is the post's own sentences, or
lines in `## Voiceover` that must each appear in the post. Each line is
spoken by the chosen voice, slides hold until their lines are read, captions
are burned in and an SRT is written. The free default is Kokoro (kokoro-onnx,
MIT, weights Apache 2.0) in its own Python under the state folder, because
the plugin's scripts run isolated with the standard library. A paid speech
API needs `approve voice <REQ-ID>` per video, counted once and never in a
scheduled run. The video's report keeps the lines it read, so a post edited
after the render can't be approved with the old video.

An owner who already has a design skill brings it in with
`skills/workflow-core/scripts/design_import.py stage --from PATH`: it is copied into
`<state>/brand/imports/<ID>/` (text and pictures only; scripts kept as text,
never run) with a hash, and lines that reach beyond design (posting, sending,
keys, links) are listed for the owner to read. `approve design-skill <ID>`
copies it to `<state>/design-skill/imported/`, which the visual designer reads
after the content rules, and which a later brand guide approval keeps. The
plugin never ships anyone's skill; it only reads the one the owner approved.

Design learning is propose-then-confirm. The visual designer logs the
owner's feedback on a visual in their words (`design_learning.py note`),
and the render's check file records which version the owner picked when
they asked to see another. At the weekly review, `design_learning.py
collect` and `propose` turn that log and the post log into proposed rules:
the same feedback on different posts (or once, when the owner said it
should stand), picks of one scene or layout over another, and visual styles
that clearly did better or worse. Each proposal lists its evidence. Only the
owner's typed `approve design-rule <ID>` makes it a rule: a kit rule changes
`brand.json` after the brand checks pass; a look, results or plain rule is
written to `<state>/design-skill/learned/RULES.md`, which the visual
designer reads. Every change is saved as a version first
(`design-learning/versions/`), `revoke design-rule <ID>` takes a rule out,
and `rollback design <VERSION>` puts back an earlier version. A new brand
guide keeps the learned look and plain rules and drops the kit rules,
because it sets the whole kit; rollback doesn't cross a brand guide.

## Limits and what isn't verified

- Hooks run only where the plugin is installed in Claude Code. Routines and
  the claude.ai chat don't load it, so there the rules rely on the prompts.
- The rule check is lexical. It catches dates, quantities, listed names and
  listed phrases; it can't judge tone, positioning or whether a claim is true.
  The compliance reviewer and the owner still do that.
- Publora tool names differ between installs; the guard matches any MCP tool
  with "publora" or "linkedin" in its name and checks the final part.
- The approval covers the item's text, first comment, the words on its
  visual and the video file's hash. A still image file isn't hashed, so
  re-rendering a picture with the same words doesn't void the approval;
  the review pack shows the picture you're approving.
- Checked without the owner's accounts: a clean marketplace install, the
  plugin validator, the test suite (including one full week from setup to an
  approved post, stopping before the scheduler) and the health check.
- Not yet run live: a full agent cycle on a real week, the publish guard
  against a real Publora call, the Chrome analytics review and routines
  reading a copy of the state folder.

## Running outside Claude Code (0.5.0)

Chat on claude.ai copies only the folders of loaded skills into its sandbox
and loads no hooks or agents. So the shared scripts and settings live in the
`workflow-core` skill, every script-running skill loads it first and finds
the scripts with a short locator, and `wf_state.surface()` tells the places
apart. Because only hooks can block a scheduling call, hooks write a
heartbeat (`<state>/.guard-alive`); `state_cli.py guard-check` and
`set-status scheduled` require a fresh one and refuse in chat and scheduled
runs. In chat this is a rule the workflow follows, not a lock. Details:
[SURFACES.md](SURFACES.md).
