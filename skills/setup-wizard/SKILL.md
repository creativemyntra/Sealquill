---
name: setup-wizard
description: "Runs the /setup wizard for the LinkedIn content workflow: one section at a time, asking the owner short questions and saving answers to the local state folder with setup_wizard.py. Resumable and re-runnable per section. Use for first-time setup, or when the owner asks to redo their profile, voice, pillars, workflow plan or routines. Never posts, schedules or commits."
---

# Setup wizard

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

The wizard turns a fresh install into a working setup for one person. It asks,
the owner answers, and `setup_wizard.py` saves the answers into the state
folder (`LINKEDIN_STATE_DIR`, else `./linkedin-state`). That folder is personal
and gitignored. Nothing in this skill posts, schedules, commits or pushes.

## First: Python

Every script here needs Python 3.9 or later. The workflow-core lines that set
`LWC` also set `PY`. If they print "No Python 3.9+ found", nothing else in
setup can run yet, so sort out Python first:

- **Windows** (`uname -s` starts with MINGW or MSYS, or `$OS` is
  `Windows_NT`): ask once, in these words or close to them: "Sealquill needs
  Python, and this computer doesn't have it yet. Should I install Python 3.13
  for you now? It installs for your user only, needs no admin rights, and
  accepts Python's free licence." Only on the owner's yes, run:

  ```bash
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$LWC/install_python.ps1"
  ```

  It tries winget first, then the official python.org installer (checked for
  the Python Software Foundation's signature), both per user. The last line is
  `PYTHON_OK <path>` or `PYTHON_FAILED <reason>`. On `PYTHON_OK`, run the
  workflow-core lines again (they find the new Python without a restart) and
  carry on with setup. On `PYTHON_FAILED`, say what failed in one line and
  offer the manual route: install Python 3.13 from python.org with "Add
  python.exe to PATH" ticked, then run `/setup` again.
- **macOS:** ask once whether to install it with Homebrew
  (`brew install python`); if Homebrew is missing, point to the python.org
  installer.
- **Linux:** show `sudo apt install python3 python3-venv` (or the dnf line) and
  let the owner run it; don't run `sudo` yourself.

If Python is there but `python3` still shows "Python was not found ...
Microsoft Store" somewhere, the hooks and skills already skip that shortcut.
Only if it still gets in the way, tell the owner in one line they can turn off
the `python.exe` and `python3.exe` entries under Settings > Apps > Advanced app
settings > App execution aliases. Never change that setting by script, and
never install anything from a hook or a scheduled run.

## Start

```bash
W="$LWC/setup_wizard.py"
$PY -I "$LWC/state_cli.py" init   # creates the folder from templates
$PY -I "$W" status                                        # which sections are done
```

## How to run it

- Run `status`, then start at the first section marked `todo`. If the owner
  named a section, do only that one, then `health`.
- Ask one short question at a time. Offer a sensible default the owner can
  accept with "yes". Don't ask for anything a section below doesn't need.
- After each section, save with the command shown, then `mark <section>`, and
  say in one line what was saved. The owner can stop at any time and pick up
  later with `/setup`.
- Never invent answers. If the owner skips a question, leave the default and
  say so in the summary.

## Sections

### 0. mode and software

Start here when `status` shows no mode. Offer the two modes in one short
message, with Lite as the default the owner accepts with "yes":

- **Lite** (default for new users): two posts a week, text posts with one
  still card, final approval only, a ready-to-post pack for each post, results
  pasted in. Works in any Claude app (phone, desktop, web) and needs only
  Python, CairoSVG and Pillow.
- **Full**: three to five posts a week, carousels, polls and articles,
  plan, draft and final stops, motion loops and slide videos, Publora when
  connected, design and skill-change proposals, optional routines. Best in
  Claude Code or Cowork on the owner's own computer.

```bash
$PY -I "$W" mode lite        # or: mode full; no value shows both
```

The script prints any `gate ...` lines that match the mode. Setup never flips a
gate: show the lines and let the owner type them. Final approval is on in both
modes. The owner can switch later with `/setup mode full` or `/setup mode lite`;
their voice, brand, names and rules stay as they are.

Then check the software in one pass:

```bash
$PY -I "$W" install          # check only; prints a line to run for anything missing
```

- When anything is missing, the check ends with one question listing what it
  can put in place itself (the drawing libraries, and ffmpeg on Windows through
  winget or on macOS through Homebrew). Ask that question once, in those words.
  Only on the owner's yes, run `$PY -I "$W" install --yes`: it installs all of
  them in one go, for this user only, with no admin rights. It refuses in a
  scheduled run, and hooks never install anything.
- The drawing libraries go into a private Python inside the state folder
  (about 50 MB, free). They include resvg, which needs no Cairo, so a missing
  Cairo library no longer blocks pictures.
- A line that starts with `sudo` (ffmpeg on Linux) needs the owner's password.
  Show them the line, let them run it, then run `install` again. Never run
  `sudo` yourself.
- ffmpeg shows as OPTIONAL in Lite, which makes still cards only.

### 1. profile

Ask for the name to show as owner, the LinkedIn profile URL (optional) and
the time zone (for example `Asia/Kolkata`).

```bash
$PY -I "$W" profile --owner "<name>" --linkedin-url "<url>" --timezone "<tz>"
```

### 2. connectors

Check which tools this session has, with ToolSearch: a Publora tool
(`mcp__*Publora*`) and an Apify tool (`mcp__*apify*`). Tell the owner what
each one adds and what works without it:

- Publora schedules approved posts. Without it, the publisher hands the owner
  the final text and image to post by hand (channel `manual`).
- Apify pulls their recent posts for the voice profile, and counts (no
  impressions) for the results review if they choose it.
  Without it, the owner pastes posts or numbers in.

Before they choose, give each warning in one line, then record only what they
pick. Both stay off unless they turn them on:

- Apify: a service that may charge per run. LinkedIn's terms restrict
  automated collection of data from its site, so a scraper may breach them
  and can put the LinkedIn account at risk. The choice and the risk are the owner's.
- Publora: a third-party service that gets posting access to their LinkedIn
  account through its own connection. The approval gate still decides what it
  may schedule.

```bash
$PY -I "$W" connectors --scheduler publora|none --scraper apify|none
```

Don't connect anything or open sign-in pages yourself. If the owner wants a
connector, tell them where they connect it in their Claude settings.

### 3. voice

Goal: a filled-in `voice-profile.md` built from the owner's own posts, plus a
short interview when they have fewer than 5 posts.

1. Collect their past posts, in this order:
   - Pasted: ask them to paste posts they wrote (their own, not shares).
   - Found by search: with web search, look for their public posts
     (`site:linkedin.com/posts` with their name, or their profile URL). Show
     what you found and keep only posts they confirm are theirs.
   - Scraper: only if the scraper is connected, pull their recent posts.
2. Build the voice from those posts: sentence rhythm, openers and closers they
   actually use, words they use, words to avoid, emoji and hashtag habits, who
   they write for. Write only what the posts show; mark guesses as guesses.
   Mark it `status: filled`.
3. Record how many posts it came from:

```bash
$PY -I "$W" voice --posts 10 --source pasted    # pasted | search | scraper
```

4. Fewer than 5 posts: run the short interview (stories, positions, practical
   cases, hard rules in their own words). Use the `story-interview`
   skill in bank mode.
   Fill `story-bank.md` from the answers, then:

```bash
$PY -I "$W" voice --interview-done
```

   With 5 or more posts the interview is optional; offer it for stories and
   opinions.

```bash
$PY -I "$W" voice --check
```

### 4. story

Goal: a started `story-bank.md`: timeline, positions they hold, practical
cases they can talk about, and things that are off limits. Use the
`story-interview` skill in bank mode. Keep employer, client and colleague
names out of the file entirely.

```bash
$PY -I "$W" story --check
```

### 5. names

Ask which names must never appear in a post: an employer, clients, products,
colleagues, private project names. These go only into the local
`denylist.txt`; the content check blocks them.

```bash
$PY -I "$W" names --add "<name>" --add "<name>"     # or: names --none
```

Any answer that means no names yet ("none", "none for now", "not yet",
"skip") is `names --none`: it writes an empty `denylist.txt`, which records
that the owner checked. Names can be added later with `names --add`. Reading
tools (Publora lists, Apify actors, lookups) never need this file; only
drafting to Publora and publishing do.

### 6. pillars

Ask for the main focus in one line and the content pillars (two to five).

```bash
$PY -I "$W" pillars --focus "<focus>" --pillar "<pillar>" --pillar "<pillar>"
```

### 7. workflow

Ask how many posts a week, on which days, at what time, and whether approved
posts go to Publora or are posted by hand. Explain the gates in plain words:

- Plan gate: the owner approves the week's plan before drafting. On by default.
- Text gate: the owner types `approve <ITEM-ID>` on the exact final text
  before anything is scheduled. Always on; it can't be switched off.
- Learnings gate: changes to the rules from the reach review wait for the
  owner. On by default.

```bash
$PY -I "$W" workflow --posts-per-week 3 --days Tue,Wed,Thu --times 14:00 --channel publora
```

If the owner has no view, offer the reach defaults: three posts a week on
Tue, Wed and Thu in the afternoon (`--days` and `--times` can then be left
out). Two to five posts a week is the suggested range; the script notes a
number outside it and a week with fewer days than posts. Each week aims for
one story, one framework and one opinion post, a poll at most once a month,
links in the first comment rather than the post, and two or three hashtags.
The owner can change the mix, polls a month and links in the body with
`/setup reach`, which runs
`$PY -I "$W" reach --mix story,framework,opinion --polls-per-month 1 --links-in-body off`.

Then offer the posting-time test once, as an option with its catch: it
alternates whole weeks between a morning and an afternoon time for four
weeks, so the owner can see which does better for them. The catch is that a
few weeks of posts is a small sample, so the result is a hint, not proof.
Start it only on the owner's yes:

```bash
$PY -I "$LWC/reach_plan.py" time-test start --morning 08:30 --afternoon 14:00 --weeks 4
```

`time-test stop` ends it early. The weekly review compares the two times and
only proposes a change.

The owner changes gates, rule switches and the hashtag range only by typing
these lines themselves in the chat: `gate plan on|off`,
`gate learnings on|off`, `rule <name> on|off`, `hashtags <min> <max>`. You
can tell them the lines; never type them on their behalf and never write
`profile.json` directly.

### 8. choices

The owner's workflow choices. Ask each one plainly and save the answers.

- Stops: which of the optional approval stops they want (`plan`, `draft`).
  The final approval of the finished post is always on and can't be turned
  off; say so.
- Publishing: `auto` (the scheduler posts the exact approved text at the
  approved time) or `manual` (they get the text and the visual and post it
  themselves). Auto needs the scheduler from the connectors step.
  Auto only works in Claude Code or Cowork, where the hooks run. In chat on
  claude.ai every post is handed over by hand whatever this says; tell the
  owner so when the doctor's "Running in" row says chat.
- Research: `free` (web search, including public LinkedIn posts that search
  engines show) or `deep` (adds the LinkedIn scraper). Deep needs the scraper.
- Weekly main trending post: on or off.
- Upcoming releases and events watch: on or off.
- How the cycle starts: `on-demand` (the weekly command) or `scheduled`
  (optional routines as well; scheduled runs stop at drafts).

```bash
$PY -I "$W" choices --stops plan,final --publish manual --research free \
  --trending on --upcoming on --start on-demand
```

The wizard saves the choices but never switches a stop itself. It prints the
lines the owner types in the chat to apply them (for example `gate draft on`).
Show those lines and let the owner type them. Don't type them for the owner.

### 9. chrome

Checks whether the weekly review can read the owner's own post results in
their signed-in browser with Claude in Chrome.

1. Look for Claude in Chrome tools in this session (`mcp__claude-in-chrome__*`,
   or an `enable__` tool for them). If there are none, record
   `--result no-chrome-tools`.
2. If there are, ask the owner to open Chrome with the extension and to be
   signed in to LinkedIn, then check that the browser responds. Record `ready`,
   or `no-extension` if it doesn't.
3. Pick where the weekly review gets its numbers: `chrome` (only when ready),
   `paste` (the owner pastes them), or `scraper` (counts from the scraper, if
   connected; no impressions).

```bash
$PY -I "$W" chrome --result ready --analytics chrome
```

Before they pick `chrome`, warn in one line: LinkedIn limits automated access
to its site, so even reading their own analytics this way carries a small
risk to the account; `paste` carries none.

Chrome only ever reads the owner's own analytics, started by the owner, at a
low volume, and never from a scheduled run. Chrome must be open when the
weekly review runs. If LinkedIn isn't signed in then, the review stops and asks
for pasted numbers; it never signs in for the owner.

### 10. refs (design references)

Before the brand questions, ask for references: what they want their visuals
to look like, as pictures, links or both. One kind at a time:

1. **Theme and look:** posts, pages or designs whose look they like (kind
   `theme` or `look`), and any layouts they want to follow (kind `layout`).
2. **Logo:** their own logo file, if they have one (kind `logo`).
3. **Fonts:** their own font files, if they have them (kind `font`).
4. **Assets:** their own pictures they want placed in visuals (kind `asset`).

For every reference, ask whose it is and pass `--owner`:
- `own`: they made it or hold the rights (their posts, their logo, fonts they
  licensed). It may be reused exactly.
- `third-party`: someone else's work. Its style is learned and its layouts
  adapted, never copied. A third-party reference can't be a logo, a font file
  or an asset; the command refuses it and says so.

```bash
$PY -I "$W" refs add --file ~/brand/logo.png --kind logo --owner own
$PY -I "$W" refs add --file ~/Downloads/admired-post.png --kind look --owner third-party --note "the colour blocks"
$PY -I "$W" refs add --url https://example.com/portfolio --kind theme --owner own
$PY -I "$W" refs add --file ~/brand/MyBrand-Bold.otf --kind font --owner own
$PY -I "$W" refs list
$PY -I "$W" refs check
$PY -I "$W" refs --none        # no references: the brand step works from answers or a preset
```

LinkedIn pages can't be read by a fetch. When they give a LinkedIn link, the
command marks it as needing a screenshot: ask them for one and add it with
`refs attach --id <ref-id> --file <picture>`. Files are recognised by their
content (pictures, PDF, MP4, font files) and kept in `<state>/brand/`; never
copy or edit `brand/refs.json` yourself.

A font file they add is saved under `<state>/brand/fonts/` and can be named
in the brand step without `--fonts-dir`.

Once references are in, run the `design-analyst` agent. It measures them,
adds what it sees, and shows the owner a proposed style profile with the
references each part came from. Nothing changes in their visuals yet; the
answers it finds can fill in the brand questions below (accent, fonts, the
look), so ask the owner to confirm them there. If the owner says a colour is
missing or wrong (an accent used only on a thin line is easy to miss), the
design analyst sets it by eye with `design_profile.py colour`, which checks the
colour is really in the references it cites.

Then make the brand guide from the profile and show it to the owner:

```bash
$PY -I "$LWC/brand_kit.py" propose
```

It writes a one-page guide (`<state>/brand/guide/brand-guide.png` and `.pdf`):
colours with their contrast, type, the logo on light and dark pages, picture
and layout notes, layout templates, a sample visual and the motion order. It
also checks every template adapted from someone else's reference, and the
sample visual, against those references; one that is too close blocks the
guide. Show the PNG to the owner and say what the notes say (for example a
text colour made darker so it can be read).

The guide goes into use only when the owner types `approve brand <ID>` (the
ID is printed under the guide). That replaces their brand.json (the old one
is kept in `<state>/brand/versions/`) and writes their own design skill to
`<state>/design-skill/`. If they want changes, change the notes or type with
the design analyst and propose again. When they approve the guide, the brand
step below is done; skip it, or use it only for labels (`--author`, header,
stamp) after asking them.

#### A design skill they already have

Ask whether they already have a design skill of their own (a folder with a
`SKILL.md` that describes their look, layouts and checks). If they do, ask
where it is and bring it in; it does not replace the references or the brand
guide, it sits beside them:

```bash
$PY -I "$LWC/design_import.py" stage --from PATH
```

`PATH` is the folder or its `SKILL.md`. Text, JSON, YAML, CSV and pictures are
kept; scripts are kept as text only and never run; links and other files are
left out. Tell the owner what it printed, read out any lines it lists as
reaching beyond design, and offer `design_import.py show --id <ID>` so they
can read it. It goes into use only when they type
`approve design-skill <ID>`; the visual designer reads it from then on, and a
later brand guide approval keeps it. `revoke design-skill <ID>` takes it out
of use. Their content rules and the approval of the final text still come
first whatever the skill says, and where it names colours or fonts, offer to
put them into the brand step so the renderer uses them.

### 11. brand

Every visual uses the owner's own colours and fonts. Ask, one at a time:

1. Do they have brand colours? Get the accent colour (the one colour that
   marks the key element) and, if they have them, the page and text colours,
   as hex values. If they give a colour by name, suggest a hex value and
   check it with them.
2. Do they have brand fonts? Font files must be on this machine: get the
   folder (`--fonts-dir`) and the file names. Without their own fonts, the
   bundled open-licence fonts are used.
3. A look they like, in a sentence (for example "calm and editorial", or a
   page or post they admire). Saved as `look` for the visual designer.
4. Optional labels: the footer name (`--author`), a running header, and the
   stamp text (one or two short lines, split with `/`).
5. Their logo: if they added one in the refs step, pass its id with
   `--logo <ref-id>`. Only an own reference of kind `logo` is accepted.
6. The pictures they want, in a line (`--image-style`, for example "flat line
   drawings, no people"), and how lively animated visuals should feel
   (`--motion-pace calm|steady|lively`).

Start from the preset closest to what they described: `clean` (cool white,
soft blue wash, Inter), `calm` (soft grey-green dot field, teal accent, serif
headline), `bold` (white grid, violet accent, heavy sans) or `agent` (dark
night blue with a glow, cyan accent, for posts about AI agents), and pass only
what differs.

```bash
$PY -I "$W" brand --preset clean --accent "#0F766E" --author "THEIR NAME" --look "calm, editorial"
$PY -I "$W" brand --preset calm --logo ref-1a2b3c4d5e --image-style "flat line drawings" --motion-pace calm
$PY -I "$W" brand --skip --preset calm      # no brand of their own: a neutral preset
$PY -I "$W" brand --check
```

If the command reports a bad colour or a missing font file, tell the owner
exactly what it says and ask again; nothing is saved until it passes.
Offer to render one sample (`"$LVE/render.py"` with an
example spec and `--state`) so they see the brand before the first post.

### 12. images

Where the pictures behind the visuals come from. Words, icons, charts and
layout are always drawn by code; the image tool only makes the picture under
them. Offer the choices in this order, and say what each costs:

1. `canva` or `figma`, if that connector is connected in this app (check your
   tools for its generate tool). It may use the owner's credits on that plan.
2. `api`, if they have an image API key: an OpenAI-compatible
   `/images/generations` endpoint. Ask for the base URL (https), the model and
   the NAME of the environment variable that holds the key (default
   `LINKEDIN_IMAGE_API_KEY`). Never ask for the key itself, never type it into
   a command and never save it; the owner sets the variable themselves.
3. `none`: the visual engine's code scenes are the pictures. Free.

Ask what the tool charges, in their words, for `--cost-note`; every picture
request shows it.

```bash
$PY -I "$W" images --tool canva --cost-note "uses Canva credits"
$PY -I "$W" images --tool api --base-url https://api.example.com/v1 --model MODEL \
        --key-env LINKEDIN_IMAGE_API_KEY --cost-note "charged per picture"
$PY -I "$W" images --tool none
```

Tell the owner how pictures are made from then on: the visual designer asks
for them with `images.py request`, which prints the prompts, the count and the
cost note, and nothing is made until they type `approve images <REQ-ID>`.
Scheduled runs never make pictures. Providers change models and prices, so the
tool and model live in these settings, never in the plugin's code; run this
step again to change them.

#### Motion loops

Single images also get a short MP4 loop by default. Ask if they want that
(it is free); if not, turn it off. Motion needs ffmpeg. If the install check
above already put it in place, say so. If it is still missing, `install --yes`
adds it on Windows and macOS after the owner's yes; on Linux, show the `sudo`
line from the check. Stills work without it.

```bash
$PY -I "$W" motion --check
$PY -I "$W" motion --off      # stills only
$PY -I "$W" motion --on       # back on
```

The loop's feel follows the brand's motion pace (`brand --motion-pace`).

#### Voiceover

Slide videos can read the post aloud with captions. It is off by default; ask
if they want it. The free voice runs on their own computer and needs a
one-time download of about 350 MB into the state folder, which `--install`
does. That is an install on their computer, so run it only on their yes.

```bash
$PY -I "$W" narration --check
$PY -I "$W" narration --on                 # free voice (Kokoro), af_heart
$PY -I "$W" narration --install            # one time, on their yes
$PY -I "$W" narration --voice am_michael --speed 1.0 --captions on
$PY -I "$W" narration --off
```

A paid voice (`--tool api --base-url https://... --model M --api-voice V
--key-env NAME --cost-note "..."`) is an OpenAI-compatible speech endpoint
with their own key in the environment variable they name; the key is never
saved. Every voiced video with it needs `approve voice <REQ-ID>` from them,
and scheduled runs never use it. The script is always the approved post's
own words.

### 13. routines

Optional scheduled runs, each with what it does. See `docs/ROUTINES.md` for
the prompts.

- `reach-review`: weekly, logs scraper counts for last week's posts and
  proposes learnings. A scheduled run can't read Chrome or take pasted
  numbers, so without the scraper it does nothing; run the review yourself.
- `weekly-plan`: weekly, researches trends and drafts next week's plan for the
  plan gate.
- `draft-batch`: weekly, drafts the approved plan's items and builds the
  review pack.

```bash
$PY -I "$W" routines --enable reach-review,weekly-plan   # or: routines --none
```

This only records the choice. Creating the routine itself is a separate step
the owner confirms in their Claude app.

### 14. health

```bash
$PY -I "$W" doctor
```

Show the result. For each FAIL, say what to fix and which section fixes it.
End with a short summary: what was saved, what was skipped, and the next
step (usually `/weekly-cycle` or waiting for the first weekly plan).

### Tips (any time)

```bash
$PY -I "$W" tips --check      # or --on / --off
```

Once the first post has reached review, a session start may carry one tip
about a feature the state folder shows unused: at most one a day, never the
same tip within 30 days, never in a scheduled run. Share it in one line only
if the moment suits. If the owner says they don't want tips, run
`tips --off` and tell them `/setup tips --on` brings them back.
