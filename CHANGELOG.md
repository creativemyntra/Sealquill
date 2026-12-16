# Changelog

All notable changes to this plugin. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [0.14.1]

Fixes for hook blocks seen on a Windows laptop.

### Fixed

- Reading tools whose names mention LinkedIn, such as the Apify profile-posts
  actor, are no longer stopped by the publish guard. Only Publora tools and
  tools whose names say they write (create, post, share, comment and the like)
  go through it. The scraper guard still decides on Apify calls.
- Connector names are read the same however Claude prefixes them:
  `mcp__Publora__`, `mcp__claude_ai_Publora__` and a plugin's own copy. Every
  form still needs your typed `approve <ITEM-ID>` before anything is scheduled
  or published.
- Reading tools never need `denylist.txt`; only Publora drafts and publishing
  do. When it is missing, the guard says how to create it, and setup treats
  "none for now" as `names --none` (an empty list).
- A "Python was not found" error on a hook doesn't come from Sealquill's own
  hooks. The session start and `/setup health` now name its source: an older
  copy of this plugin (for example under the old name
  linkedin-content-workflow), another plugin, or your own settings calling
  python3 by name.

## [0.14.0]

One yes in setup installs everything pictures and videos need, `/start`
guides a new user to a first draft, and problems show as one plain line.

### Added

- One yes in `/setup install` puts in place everything pictures and videos
  need, for the user only and with no admin rights: Pillow, CairoSVG and
  resvg in a private Python in the state folder, and ffmpeg through winget on
  Windows or Homebrew on macOS. On Linux, ffmpeg needs `sudo`, so the check
  prints the line. Scheduled runs and hooks never install anything.
- Pictures draw without the Cairo library: the engine uses CairoSVG where
  Cairo is there and resvg otherwise (`SEALQUILL_RENDERER` picks one).
- ffmpeg is found right after it is installed, before the terminal picks up
  the new PATH.
- `/start` guides a new user from an empty folder to a first post ready for
  review, one step at a time, and resumes where they stopped: the steps are
  read from the state folder, so nothing extra is saved. Until the first post
  reaches review, the session start names the next step.
- Occasional tips about features you haven't used yet: at most one a day at
  the start of a session, after the first post reaches review, never in a
  scheduled run. `/setup tips --off` turns them off.
- Plainer messages where things go wrong: a hook that crashes shows one line
  ("Sealquill skipped its ... step after an unexpected error. Nothing was
  posted or lost.") and keeps the details in a file, instead of a Python
  traceback; guards still block on any error. Messages that used to say
  `pip install` now say `/setup install`.
- Time zone names work on Windows: `/setup install` adds the time zone data,
  and the calendar reads it from the private Python.
- Windows CI: the one-yes install runs for real, then a card and a motion
  loop render on a runner with no Cairo.

## [0.13.0]

Works on Windows from the first launch, and setup installs Python for you.

### Fixed

- Every hook called `python3`. On Windows that name is usually only a shortcut
  that opens the Microsoft Store, so each hook failed with "Python was not
  found" even after Python was installed. Hooks now start through
  `hooks/run.sh` (macOS, Linux, Git Bash) or `hooks/run.ps1` (Windows
  PowerShell 5.1 and PowerShell 7) from one command that works in both
  shells, and find a Python that really runs: `python3`, `python`, then
  `py -3`, plus a Python that setup just installed for the user.
- Skills, agents and commands run scripts with `$PY -I`, set by the
  workflow-core skill the same way, instead of `python3 -I`.
- Guards treat Claude Code's PowerShell tool like Bash (matchers and checks).

### Added

- With no Python, hooks never fail: the publish, picture, scraper, ledger and
  Chrome guards block only the calls they guard; every other hook does
  nothing; the session start shows one notice that `/setup` can install
  Python.
- `/setup` asks first if Python is missing. On Windows, after the owner's yes,
  `install_python.ps1` installs Python 3.13 for the user only, with no admin
  rights: winget first, then the python.org installer after checking the
  Python Software Foundation's signature. Hooks and skills find it without a
  restart. Nothing is ever installed from a hook.
- `SEALQUILL_PYTHON` picks the Python to use.
- Windows CI: the hook launchers run in Git Bash, Windows PowerShell and
  PowerShell 7, with and without Python, and the installer is run for real
  on a runner.

## [0.12.0]

How-to graphics now show how the thing is done, not only that there is a flow.

### Added

- How-to rule for the visual-designer, post-writer and compliance-reviewer
  agents: when a post explains a setup, a workflow or how to do something,
  the writer records the trigger, the tools by name, each step, the approval
  point and the output in the item's new `## How-to` section, and the graphic
  shows all of them as text labels (no logos, no step numbers). A plan too big
  for one phone-sized image becomes a slide version.
- QA how-to check (`qa.py howto_issues`, run by `render.py --item`): fails a
  how-to graphic that leaves out a tool, the trigger, a step, the approval
  point or the output, numbers its steps, or crowds too much onto one image.
  A spec can carry the same plan in a `howto` block.
- `Release zip` workflow: when the owner publishes a GitHub release tagged
  `v<version>`, it checks the tag against the plugin version, runs the checks
  and tests, and attaches the app-upload zip and its SHA-256 to the release.

## [0.11.0]

Lite and Full modes, a one-pass software check that can install the picture
libraries into a private Python, and packs that work on a phone.

### Added

- `/setup mode lite|full`. Lite, the default for new users: two posts a
  week, text posts with one still card, final approval only, ready-to-post
  packs, pasted results, no proposals and no routines. Full: three to five
  posts, every format, plan, draft and final stops, motion, Publora when
  connected, proposals. Setup prints the `gate` lines to type and never flips
  a gate; final approval stays on in both.
- `/setup install`: checks Python, CairoSVG and Pillow, the Cairo library,
  ffmpeg and the voice in one pass and prints the exact line for this
  computer. On the owner's yes (`--yes`, refused in scheduled runs) it makes
  `linkedin-state/tools/venv` and installs CairoSVG and Pillow there. The
  drawing scripts re-run on it when the normal Python lacks them; hooks
  never use it.
- `post_calendar.py show <ID>` (approved text inline, files to attach) and
  `post_calendar.py week-zip <monday>` (one zip of the week's packs and the
  calendar).
- Profile keys `mode`, `formats`, `learning.proposals` and `tools.python`;
  doctor rows for the mode and formats; a `format` plan check.

### Changed

- The doctor's picture-library row accepts the private Python and points to
  `/setup install` instead of a system-wide `pip install`.
- Existing profiles are unchanged: no mode picked, every format allowed,
  proposals on.

## [0.10.0]

Risk controls: the scraper can't sign in to LinkedIn as the owner, LinkedIn
scrapers run only when setup turned them on, and every risky choice comes
with the LinkedIn terms warning and a page that explains it.

### Added

- `guard_scraper.py` (PreToolUse on Apify tools): refuses any call that
  carries a LinkedIn login cookie, and any LinkedIn actor run while the
  scraper is off in setup. Reading docs, actor details and results, and
  Apify use that isn't LinkedIn, stay allowed.
- `docs/LINKEDIN-TERMS.md`: what LinkedIn's terms say in plain words, the
  risk of each optional feature, and the no-risk setup.
- The scraper rule in the workflow-core skill, followed by every skill that
  may use Apify (public-post actors with no login only; check an actor's
  input schema first; never ask for a cookie).

### Changed

- `/setup connectors` with the scraper, and `/setup chrome` with Chrome or the
  scraper as the source, now print the LinkedIn terms warning.

## [0.9.0]

Reach defaults: new setups start with a posting rhythm aimed at reach, the
planner checks each week against it, and an optional test compares a morning
and an afternoon posting time. Saved settings are kept as they are.

### Added

- `reach_plan.py check <monday>`: warns on more posts than the setup's count,
  a post without a kind, a week without one story, one framework and one
  opinion post, more polls in a month than allowed, and two posts on one day.
- `reach_plan.py time-test start|stop|status`: alternates whole weeks between
  a morning and an afternoon time (four weeks by default). Started and stopped
  only by the owner in a live session; the calendar uses the test time while
  it runs.
- `reach_plan.py compare`: compares the two times from logged results once
  each side has two posts, and only proposes a change with a small-sample
  warning. `reach_cli.py record` now keeps every result in
  `reach/results.jsonl`.
- `/setup reach`: change the weekly mix, polls a month and links in the body.
- `state_cli.py new-item --kind story|framework|opinion|other`.
- A `link-in-body` warning for a link in the post text (the first comment is
  fine), switchable with `reach.links_in_body`.
- The posting checklist reminds the owner to be around for early comments.

### Changed

- New profiles: hashtags two to three (was none to five), a `reach` block
  with the weekly mix, polls per month and the time test.
- `/setup workflow`: days default to Tue, Wed and Thu and time to 14:00 when
  none are given, with a note outside two to five posts a week or when there
  are fewer days than posts.

## [0.8.0]

Publishing routes: every approved post goes to Publora or to its
ready-to-post pack, with the reason, and the pack has LinkedIn's own scheduler
steps for a computer and for the phone app.

### Added

- `publish_preflight.py`: one check before any Publora write. It confirms the
  approval, the guards, the setup's route, the format, the text and first
  comment lengths, the time, the LinkedIn connection, the plan's horizon and
  the room in the queue. Anything not confirmed sends the post to its pack.
  `--apply` marks those posts manual and writes the reason on the card and
  in the approvals log; `--publora-failed` does the same after a failed call.
- Pack cards: separate steps for LinkedIn's scheduler on a computer and in
  the phone app, the first comment as its own step, a note when the time is
  outside LinkedIn's scheduling window, and "Why this pack" on a fallback.

### Changed

- The publisher agent runs the pre-flight once per batch and schedules only
  the posts it clears.
- The publish guard refuses to send a post to Publora once it was handed to
  the owner as a pack, so a post can't go out twice.
- Setup says Publora is optional and what happens to a post that doesn't fit.

## [0.7.1]

Go-live checks: the plugin installs from its GitHub marketplace and from a zip
in the Claude apps. The Claude plugin directory is on hold (see
`docs/SUBMISSION.md`).

### Added

- `.github/scripts/build_zip.py`: builds `dist/sealquill-<version>.zip` for
  Upload plugin in the Claude apps and checks it.
- `check_repo.py` now checks the directory's file rules, every documented
  script call against the script's own commands, and one version number
  across the manifest, marketplace, README, guide and changelog.
- `plugin.json`: `icon`, `documentationUrl`, `supportUrl` and `network.hosts`.
- `docs/SUBMISSION.md`: how Sealquill ships through GitHub, why the Claude
  plugin directory is on hold (it accepts hooks, scripts and fonts only from
  Verified organizations), and what a future submission would need.
- Setup warns in one line before the owner turns on the scraper, Publora or
  Chrome review.
- Issue templates, a pull request template, `CODE_OF_CONDUCT.md`, README
  badges and `docs/assets/social-preview.png` for the repository page.

### Changed

- README rewritten: use cases, quick start, every install route, data and
  privacy, where it runs and an FAQ.
- `docs/APP-TEST.md`: zip upload by script and a results sheet.
- `docs/INSTALL.md`: both marketplaces, the zip, and notes for `python3` and
  time zone data on Windows.
- `SECURITY.md`: lists what the scripts send when a feature is on.
- A missing time zone database now says how to fix it instead of
  "unknown time zone".

### Fixed

- Approval and setting lines count only in a short message the owner types.
  A line inside a longer pasted email or document, or in quoted text, is not
  recorded, so text someone else wrote can't approve a post.
- The ledger and picture guards now block the call when their input can't be
  read, as the publishing guard already did.
- Owner-specific words no longer appear in the shipped tests.

## [0.7.0]

Posts are organised day by day, and every approved post has a ready-to-post
pack, so Publora is optional and any failure falls back to posting by hand or
with LinkedIn's own scheduler (publishing plan, phase P1).

### Added

- `post_calendar.py`: a day, time and time zone on every item (`slot`, or the
  setup's days and times on plan approval with `assign`), `calendar.md`, the
  optional `calendar.ics` with a reminder (`ics on|off`), today and the next
  seven days (`next`) and missed posts.
- Ready-to-post packs in `packs/<date>-<ITEM-ID>/`: exact approved text
  (checked against the approval hash), first comment, visual, PDF or video,
  alt text and a card with the posting checklist. Written by the approval
  hook; rewritten when a post moves to another day.
- Typed `posted <ITEM-ID>` and `scheduled <ITEM-ID>` lines record what the
  owner did by hand.
- `## Alt text` section on post, carousel and ebook items.

### Changed

- `/lw-status` and `state_cli.py summary` show the next seven days first.
- The strategist sets each item's day and time; the publisher points to the
  pack for manual items and when Publora fails.

## [0.6.0]

The plugin is renamed Sealquill. A quill writes and a seal approves: it writes
your posts and nothing goes out without your typed approval. Nothing in the
plugin's behaviour changes.

### Changed

- Plugin name `sealquill`, display name Sealquill, marketplace name
  `sealquill`, repository `creativemyntra/sealquill`. Install with
  `/plugin install sealquill@sealquill`.
- Skills run directly use the new prefix, for example `/sealquill:post-drafting`.
- README, guide, install and app test docs and CI use the new name. LinkedIn
  stays in the descriptions only.
- The approval guard protects the rules and hooks files under either folder
  name, so an install made before the rename stays protected.

### Added

- `docs/INSTALL.md`: steps to move from `linkedin-content-workflow@creativemyntra-linkedin`.
  Your `linkedin-state/` folder is unchanged.

## [0.5.1]

The plugin now lives in its own repository, creativemyntra/linkedin-content-workflow,
with the plugin at the repository root. Nothing in the plugin's behaviour changes.

### Changed

- Install from `creativemyntra/linkedin-content-workflow`. The marketplace name
  stays `creativemyntra-linkedin`, so the plugin is still
  `linkedin-content-workflow@creativemyntra-linkedin`.
- The marketplace file sits beside the plugin manifest and points at `./`.
- README, guide, install and app test docs, CI workflows and test commands use
  the new paths (run tests with `python3 -m unittest discover -s tests`).

### Added

- `docs/GUIDE.md`: a full how-to guide covering install, setup, the weekly
  cycle, every approval line, publishing, visuals, memory, a feature matrix
  for Claude Code, desktop Cowork, desktop and web chat, cloud Cowork and
  mobile, troubleshooting and what is not yet tested.

## [0.5.0]

Runs in the Claude apps (desktop, web and mobile), not only Claude Code.

### Added

- `workflow-core` skill: holds the shared scripts and settings, says what
  works where, and gives a short locator so skills find the scripts in
  Claude Code, Cowork and chat.
- Surface check: `wf_state.surface()` tells Claude Code, Cowork on the
  owner's computer, Cowork in the cloud, chat and scheduled runs apart
  (`LINKEDIN_SURFACE` overrides it). `/setup doctor` shows a "Running in"
  row and, in chat, "Publishing here: off".
- Scheduling guard for places without hooks: hooks write
  `<state>/.guard-alive`; `state_cli.py guard-check` exits 0 only where they
  ran in the last 12 hours and the session is not chat or a scheduled run.
  The publisher runs it before any Publora call, and
  `set-status ... scheduled` is refused on the same test.
- `docs/SURFACES.md` (what runs where, with sources) and `docs/APP-TEST.md`
  (install in the Claude app and a test list).

### Changed

- Shared scripts moved from `scripts/` to `skills/workflow-core/scripts/` and
  settings from `config/` to `skills/workflow-core/config/`, because chat
  copies only skill folders into its sandbox. Hooks, agents, skills,
  commands and docs use the new paths. The drawing engine stays in
  `skills/visual-engine/scripts/`. Scheduled-run prompts that call
  `scripts/state_cli.py` (or any other moved script) need the new path.
- `/weekly-cycle` runs each stage itself, in order and with the same stops,
  where agents aren't available (chat).
- Away from the owner's computer (Cowork in the cloud, chat), a new state
  folder starts with motion and voice off; installing the local voice and
  Chrome results are refused there, and the weekly review uses pasted
  numbers. Motion can still be switched on.

## [0.4.0]

Four additions the owner asked for: hard questions before approval, token
use, skills that improve from feedback, and smarter memory search.

### Added

- Grill me: the `grill-me` skill, the `/grill` command and `grill_cli.py`.
  Hard questions, one at a time, on a week plan or a post before approval,
  picked from `config/grill.json` by what the plan or post is missing.
  Answers are internal notes in `weeks/<monday>/grill/`; the review pack says
  whether each post was grilled. Optional; it never blocks a stop.
- Skill-change proposals: the `skill-learning` skill and `skill_learning.py`.
  Repeated feedback on how a stage works becomes a proposed change; the
  owner types `approve skill-change <ID>` (or `revoke skill-change <ID>`).
  Confirmed lines go to `skill-overrides/<skill>.md`, which agents read
  before using that skill. Locked skills, links and changes that would remove
  a check are refused. The health check shows waiting changes.
- Token use: `usage_cli.py` records each session's input, output, cache read
  and cache write tokens per model and per agent from Claude Code's
  transcript (Stop and SubagentStop hooks), and `report` shows the totals;
  `/memory usage` and `/lw-status` show them.

### Changed

- Smaller models for lookup and bookkeeping agents: `release-watcher` on
  Haiku; `trend-scout`, `reach-analyst`, `design-analyst` and `publisher` on
  Sonnet. Writing and review agents keep the session's model.
- Memory search ranks results (BM25 over word stems), widens words with
  `config/search_synonyms.json`, matches small misspellings, and also
  searches grill answers and confirmed skill changes. `--limit` and `--json`
  added. Still keyword search, not meaning search.
- The session digest is capped in length and lists confirmed skill changes.
- The ledger guard also protects `skill-learning/`, `skill-overrides/` and
  `usage/sessions/`.

## [0.3.0]

The design plan (references, brand kit, picture engine v2, pictures from a
tool, motion, slide videos, voiceover, quality checks, design learning) has
all landed since 0.2.0, and the plugin now installs on its own, so this is a
minor release.

### Changed

- One plugin, one install: the writing skills now ship inside the plugin and
  the separate `linkedin-skills` install is gone. The marketplace lists only
  this plugin, the repository holds only this plugin, and the health check
  looks for the plugin's own writing skills instead of a second plugin
  (`LINKEDIN_SKILLS_DIR` is no longer read).

### Added

- Writing skills, written for this plugin: `post-drafting` (with a structures
  reference), `humanizer` (rewrite, audit, voice profile and learning from
  your edits, with a patterns reference), `content-planning`,
  `story-interview`, `hook-study`, `repurpose`, `comment-drafting`,
  `reply-drafting`, `comment-watch`, `engager-review`, `profile-review` and
  `team-advocacy`. The post writer, compliance reviewer, content strategist
  and setup interview use them.

- Agent hub scene (`agent_hub`): one agent in the middle with linked tools around it, drawn in the brand kit's own colours so the palette check passes.
- A test that runs a full week from `/setup` to an approved post (plan stop, draft stop, rendered visual with spelling checked, review pack, typed approval, scheduler allowed) and stops before any real scheduler call. Scheduled mode is checked in the same test.
- Plugin icon (`.claude-plugin/icon.png`) and a sample gallery (`docs/assets/gallery.png`) rendered from the shipped example specs.
- Docs rewritten from what the plugin does now: README, install, usage, visuals, design limits, routines, and acknowledgements with the bundled font notices.
- Visuals guide and first run: the new `docs/VISUALS.md` covers references, the brand guide, your own design skill, what each post gets, motion and voiceover settings, design learning, every approve and revoke line, and a first run that stops before scheduling. The README, usage and install docs list the new requirements (ffmpeg, the optional free voice) and approval lines. `/setup` lists `motion` as a section, the brand help lists the `agent` preset, and the health check shows learned design rules waiting for the owner.
- Set a colour by eye: `design_profile.py colour --role background|ink|accent --hex #RRGGBB --refs REF` lets the design analyst set a colour the measurement missed, after checking that it appears in the cited pictures. A colour set this way survives a fresh `analyze`, which now samples pictures at 480 px with a 24-colour palette, so light text on dark pages is measured more closely.
- Design learning, propose then confirm: the new `scripts/design_learning.py` logs the owner's feedback on visuals in their words (`note`, with an optional setting, look or plain rule, and `--standing`), logs the version they picked with "show another" on visuals they approved (`collect`, from the check file, which now records each version's layouts and scenes and whether the owner chose it), and at the weekly review turns repeated feedback and clear differences in the post log into proposed design rules, each with its evidence (`propose`, limits in the new `config/learning.json`). Nothing changes until the owner types `approve design-rule <ID>`: a kit rule changes `brand.json` after the brand checks pass, other rules go to `<state>/design-skill/learned/RULES.md`, which the visual designer reads. Every change is saved as a version in `design-learning/versions/`; `revoke design-rule <ID>` declines or removes a rule and `rollback design <VERSION>` puts back an earlier version. A new brand guide keeps learned look and plain rules and drops kit rules. The ledger guard blocks direct writes to the learning files, and the session summary lists proposals waiting.
- Quality checks and the best version: every visual is now also checked for spelling against the item's approved text (`render.py --item`), fonts and colours inside the brand kit (blends of two kit colours allowed; a picture from the image tool is only warned about), closeness to third-party references, and LinkedIn's file limits for images and PDF documents. A spec can carry `variants`; the render draws and checks each one into `<slug>-versions/`, draws the best one again (passing first, then fewest issues, fewest words, most contrast) and writes `<slug>-check.json`. `--show-another` shows the next version that passed (exit 3 when none did) and `--version NAME` a named one. A fresh render after a failed check counts as the next try; at `max_tries` in the new `config/qa.json` the render says to stop and show the owner the issues. The review pack shows each visual's check result and offers "show another" when another version passed. The locked final approval still gates scheduling.
- Voiceover and captions: with `narration.on`, a carousel's slide video reads the approved post aloud, one sentence at a time (or only the lines in an item's `## Voiceover` section, each of which must be words from the post), with captions burned in and a `<slug>-slides.srt` file. Each slide holds until its lines are read, so a voiced video runs 20 to 90 seconds (`config/video_limits.json`, `voiced`). The free voice is Kokoro (kokoro-onnx, MIT; model weights Apache 2.0), run in its own folder under the state folder; `/setup narration --install` sets it up once (about 350 MB) and `--check` reports it. Without it the video is made silent and the report says how to install. A paid voice is an OpenAI-compatible speech API with your own key (only the name of its environment variable is saved): `voice.py request --item ID` shows the lines, the characters and your cost note, and nothing is read until you type `approve voice <REQ-ID>`, one approval per video. `guard_images.py` now also blocks voice tools from connectors and direct calls to speech APIs, and scheduled runs never use a paid voice. A video whose voiceover no longer matches the post can't be attached or approved.
- Slide videos: with motion on, a carousel also becomes `<slug>-slides.mp4` (20 to 45 seconds) that opens on the finished cover, pushes each page in with its elements arriving in reading order, shows a progress marker and ends on the closing page (or the cover again), plus a poster and a check report; the PDF is still made. Limits are in `config/video_limits.json` (`slides`). The scheduler can now post a carousel as its slide video: `state_cli.py set-video` attaches a checked video before review, the approval records its hash, `link-draft` ties the Publora draft to the item, and the publish hook allows `get_upload_url` only for that file name, `complete_media`, and scheduling only while the video is the approved one. Without a video a carousel still goes manual.
- Motion loops: a single image also gets `<slug>.mp4`, a short loop (8 seconds by default, 6 to 15) that opens on the finished image, clears it to the backdrop, brings the elements in top to bottom at the brand's motion pace (`calm`, `steady` or `lively`) and holds the finished image to the end, plus `<slug>-poster.png`. Frames are drawn with Pillow and piped to ffmpeg (H.264); ffprobe checks the file against the new `config/video_limits.json`, and `motion.py check` checks any video. On by default (`/setup motion --on|--off|--check`); without ffmpeg the loop is skipped with an install hint and the health check warns.
- Your own design skill: `/setup` asks whether you already have one, and `scripts/design_import.py stage --from PATH` brings it in as text and pictures (scripts kept as text, never run), listing any lines that reach beyond design. `approve design-skill <ID>` puts it into use in `<state>/design-skill/imported/`, where the visual designer reads it; a new brand guide keeps it, and `revoke design-skill <ID>` takes it out.
- Image tools and the picture guard: `/setup images` picks where pictures
  come from (Canva or Figma when connected, an OpenAI-compatible image API
  with your own key, or none for code scenes, the default) and saves what it
  costs. `scripts/images.py` builds brand-styled prompts that ask for no
  words, writes a picture request, and makes (API) or keeps (Canva, Figma)
  pictures only after you type `approve images <REQ-ID>`; pictures are cached
  and each gets a provenance line that the QA report carries. The new
  `guard_images.py` hook counts each Canva or Figma generate call against an
  approved request, blocks other image tools, direct image API calls and any
  generation in scheduled runs, and fails closed. The API key is never stored,
  only the name of its environment variable.
- Visual engine v2: pages are built in layers (a code backdrop, an optional
  picture, code graphics, code text on top), so words are never AI-drawn. A
  page can take a `picture` file; the QA report logs its name, SHA-256 and
  source, and a missing or unreadable file stops the render. Four agent
  scenes (`agent_loop`, `orchestrate`, `pipeline`, `dashboard`) and nine
  agent icons. Brands gain an optional `style` (backdrop: solid, wash, grid,
  dots or glow; cards: outline, soft or bold). The `clean`, `calm` and `bold`
  presets are refreshed with richer colour and texture, and a new dark
  `agent` preset suits posts about AI agents. Spec problems such as an
  unknown scene or a page with nothing to draw now exit 2.
- Brand guide and your own design skill: `scripts/brand_kit.py propose`
  turns the style profile into a proposed kit and a one-page brand guide (PNG
  and PDF) showing colours with their contrast, type, the logo on light and
  dark pages, picture and layout notes, layout templates, a sample visual and
  the order elements enter in motion. Faint text colours are made readable and
  the guide says so. Type `approve brand <ID>` to use it: the kit becomes
  `brand.json` (the old one is kept in `brand/versions/`) and your design
  skill is written to `<state>/design-skill/`, which the visual designer reads
  on every run. The guide is refused if it changed after it was made or if the
  style profile changed since.
- Copy check: layouts from someone else's reference keep their columns and
  alignment but get new spacing and your type, colour and art; each adapted
  template and the sample visual are compared with the source, and a score of
  0.85 or more blocks the guide. `brand_kit.py similar --image FILE` checks
  any finished visual. Your own layouts may be reused exactly. The health
  check warns while a guide waits for approval, and the ledger guard keeps
  agents out of the guide, old brand files and the design skill.
- Design analyst: a new `design-analyst` agent and `scripts/design_profile.py`
  turn your references into a proposed style profile
  (`<state>/brand/style-profile.json`). Code measures the background, text and
  accent colours (your own logo's colour wins the accent), text contrast
  against the 4.5:1 reading minimum, side margins, columns and alignment. The
  agent adds what only an eye can see (image style, icon style, motion, logo
  rules, layout notes) and the type category, matched to a bundled
  open-licence font or your own font file. Every entry names the references
  it came from; your own layouts are marked `exact`, someone else's `adapt`.
  The profile is a proposal and changes nothing in `brand.json`. The health
  check warns until every reference has been analysed, and the ledger guard
  keeps agents from editing the profile directly.
- Design references: `/setup refs` keeps the pictures, links, logo and font
  files you want your visuals to follow, each tagged `own` (reuse allowed) or
  `third-party` (style only, layouts adapted, never copied). Someone else's
  logo, font or asset is refused. LinkedIn links wait for a screenshot.
  Files are checked by content and kept in `<state>/brand/`; the health check
  fails when a stored file changes or goes missing.
- Brand kit version 2: `brand.json` can name your logo (an own reference),
  the pictures you want (`image_style`) and the pace of animated visuals
  (`motion`). Older brand files load unchanged.
- Your own font files added as references are found without `--fonts-dir`.
- The ledger guard keeps agents from editing `brand/refs.json`, so owner tags
  change only through `/setup refs`.
- `agent_hub` scene and `agent` icon for posts about AI agents: the agent at
  the centre wired to the checks around it, with a glow and colour on a dark
  page.
- Your brand on every visual: `/setup brand` saves `brand.json` (colours,
  fonts, footer, header, stamp, a note on the look you like). Without it,
  visuals use a neutral preset: `clean`, `calm` or `bold`. The `calm`
  preset's headline font is Source Serif 4 (bundled, open licence).
- The visual skills now ship inside the plugin (`visual-engine`,
  `metaphor-image`, `explainer-visual`, `carousel-builder`,
  `ebook-designer`), with neutral examples. The renderer reads the brand, never
  downloads fonts, and stops naming the file when a font is missing.
- Visual checks run the same content lint as posts, so they follow your rule
  switches and blocked names.
- Carousels always go to manual hand-over; the publish hook refuses a
  scheduler call for a carousel or a PDF. Text with an image can still be
  scheduled. The renderer stops a carousel over nine pages and says why.
- `/setup health` checks for `linkedin-skills`, the renderer, the image
  libraries (with the install line), the brand file and its fonts.

- `/setup choices`: pick the optional stops (plan, draft), auto or manual
  publishing, free or deep research, the weekly main trending post, the
  upcoming watch, and on-demand or scheduled start. The wizard saves the
  choices and prints the `gate` lines to type; it never switches a stop.
- `/setup chrome`: checks Claude in Chrome for the weekly review and saves
  where the numbers come from (chrome, paste or scraper).
- The weekly results review reads your own post analytics through Claude in
  Chrome (`reach_cli.py`): only posts out since the last review, only your
  own analytics, activity and post pages on linkedin.com, a cap on page loads,
  never from a scheduled run. Not signed in, no extension or Chrome closed:
  it stops and takes pasted numbers. Scraper counts are the other fallback and
  never carry impressions. A Chrome guard hook enforces the limits while a
  review is open.
- Free research by default: every run searches the web and public LinkedIn
  posts with web search, and lists each source with its kind, link and date
  checked. The scraper is an optional extra when deep research is on; if it
  fails, the run finishes on the free results and says why. The trend-scout
  check enforces all of this.
- Voice from your own posts: `/setup voice` builds the voice profile from
  pasted posts, posts found with web search, or the scraper if connected, and
  records how many. With fewer than 5 posts, the short interview must fill
  the story bank before the voice counts as ready.
- Optional draft stop: `gate draft on`, then `approve drafts <monday>` before
  visuals and the review pack.
- Manual publishing makes no scheduler call; scheduled runs
  (`LINKEDIN_RUN_MODE=scheduled`) never schedule, hand over or publish.
- Every claim needs a source: items list their claims in `## Claims` with a
  link from `## Sources` (or `own:` for the owner's own experience). The rule
  check fails a sentence with a digit or a claim phrase that has no sourced
  line, `state_cli.py cut-unsourced` cuts it and keeps a list under
  `## Cut claims`, and the review pack shows every claim, its source and
  what was cut. No switch turns this off.

### Fixed

- Voiced slide videos read each line over the slide that shows it: lines are matched to slides by their words, in reading order, and only lines no slide shows are placed by their share of the reading. Captions sit above the page footer instead of over the author line.
- A page asked to be `dark` on a brand whose page is already dark keeps the brand's own page, instead of turning light under scenes drawn for a dark page.
- The closing page of a carousel shows the brand stamp by default, as the spec format said; `"stamp": false` leaves it out.
- The brand guide fits long picture and layout notes into their box (smaller type, then a cut with an ellipsis) instead of running into the motion section.

### Changed

- The repository's top-level `creative-skills/` folder is gone: its skills
  moved into this plugin under `skills/`, and the old personal design concept
  skill and sample renders were removed. The renderer is now at
  `skills/visual-engine/scripts/render.py`.
- Each visual skill drops the `linkedin-` prefix from its name.

- Renamed from `linkedin-pm-workflow` to `linkedin-content-workflow`, and the
  `pm-content-rules` skill to `content-rules`. Reinstall with
  `/plugin install linkedin-content-workflow@creativemyntra-linkedin`.
- No built-in focus: research, release watch, planning, writing and visual
  checks read the owner's topics, audience and pillars from `/setup`.
- Default checks for every owner: a source for every claim, blocked names,
  AI-signature phrasing and the locked final approval. The date, quantity,
  em dash and replace-people rules are now off until the owner types
  `rule <name> on`. Default hashtag range is 0 to 5.
- Owner-specific phrases removed from the shared banned list (add your own
  with `/setup phrases`).

### Added

- Slide videos: with motion on, a carousel also becomes `<slug>-slides.mp4` (20 to 45 seconds) that opens on the finished cover, pushes each page in with its elements arriving in reading order, shows a progress marker and ends on the closing page (or the cover again), plus a poster and a check report; the PDF is still made. Limits are in `config/video_limits.json` (`slides`). The scheduler can now post a carousel as its slide video: `state_cli.py set-video` attaches a checked video before review, the approval records its hash, `link-draft` ties the Publora draft to the item, and the publish hook allows `get_upload_url` only for that file name, `complete_media`, and scheduling only while the video is the approved one. Without a video a carousel still goes manual.
- Tests for the neutral defaults and a scan that fails if owner-specific
  wording ships in the plugin; the plugin tests now run in CI.

### Fixed

- Road scene: checkpoints, labels, the end icon and the stamp no longer overlap; bends are drawn as ellipses so short rows still fit.
- The review stamp widens its ring when a word is too long for it.
- `approve plan 2026-12-14.` with a full stop at the end is now recorded, and
  `approve plan` with no week says the week is needed.
- A one-line stamp too wide for its ring now splits onto two lines and fits.

## [0.2.0]

### Added

- Slide videos: with motion on, a carousel also becomes `<slug>-slides.mp4` (20 to 45 seconds) that opens on the finished cover, pushes each page in with its elements arriving in reading order, shows a progress marker and ends on the closing page (or the cover again), plus a poster and a check report; the PDF is still made. Limits are in `config/video_limits.json` (`slides`). The scheduler can now post a carousel as its slide video: `state_cli.py set-video` attaches a checked video before review, the approval records its hash, `link-draft` ties the Publora draft to the item, and the publish hook allows `get_upload_url` only for that file name, `complete_media`, and scheduling only while the video is the approved one. Without a video a carousel still goes manual.
- `/setup` wizard (`setup-wizard` skill, `setup_wizard.py`): profile,
  connectors, voice, story bank, blocked names, pillars, workflow plan,
  routines and a `doctor` health check. Resumable and re-runnable per section.
- Per-user `profile.json` with templates in `config/templates/`.
- Typed settings lines recorded by the approval hook: `rule <group> on|off`,
  `gate plan|learnings on|off`, `hashtags <min> <max>`.
- Workflow memory (`workflow-memory` skill, `memory_cli.py`, `/memory`):
  digest injected at session start, rebuilt after each turn, search and notes
  with `<private>` stripping.
- Marketplace entry, install, usage, configuration and routines guides,
  licence, contributing, security and acknowledgements files.

### Changed

- No personal names, voice or settings ship in the plugin; everything personal
  lives in the local state folder.
- The ledger guard protects `profile.json` and every file inside the installed
  plugin, while still allowing the plugin's own scripts to run.
- The plan gate and learnings gate can be switched off by the owner; the text
  gate can't.

## [0.1.0]

### Added

- Slide videos: with motion on, a carousel also becomes `<slug>-slides.mp4` (20 to 45 seconds) that opens on the finished cover, pushes each page in with its elements arriving in reading order, shows a progress marker and ends on the closing page (or the cover again), plus a poster and a check report; the PDF is still made. Limits are in `config/video_limits.json` (`slides`). The scheduler can now post a carousel as its slide video: `state_cli.py set-video` attaches a checked video before review, the approval records its hash, `link-draft` ties the Publora draft to the item, and the publish hook allows `get_upload_url` only for that file name, `complete_media`, and scheduling only while the video is the approved one. Without a video a carousel still goes manual.
- Stage agents (reach analyst, release watcher, trend scout, content
  strategist, post and long-form writers, visual designer, compliance
  reviewer, publisher), method skills, the rule check, and hooks for the
  approval ledger, publish guard, ledger guard and draft linting.
