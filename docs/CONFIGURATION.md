# Configuration

All configuration is per user and lives in the state folder. The plugin's own
files hold only defaults and templates.

## Where the state folder is

`LINKEDIN_STATE_DIR` if set, otherwise `./linkedin-state` in the folder where
you start Claude Code. Keep it out of version control.

```text
linkedin-state/
  profile.json        owner, connectors, pillars, workflow plan, routines, rule switches
  voice-profile.md    how you write
  story-bank.md       material your posts draw on
  denylist.txt        names that must never appear
  brand.json          colours, fonts and labels for every visual (from /setup brand)
  brand/refs.json     your design references and their owner tags (from /setup refs)
  brand/refs/         the stored reference files
  brand/style-profile.json  the design analyst's proposed style (from design_profile.py)
  brand/fonts/        your own font files, found by the renderer without fonts_dir
  approvals.jsonl     approval ledger (written only by the approval hook)
  post-log.md         one row per published item
  learnings.md        Keep, Stop, Test
  watch/upcoming.md   upcoming releases and events
  weeks/<monday>/     research, plan, items, reviews, visuals
  memory/             items.jsonl, digest.md, notes.md
```

`/setup` creates these from `skills/workflow-core/config/templates/`.

## profile.json

| Key | Set by | Meaning |
| --- | --- | --- |
| `owner_name` | `/setup profile` | Shown in messages and the memory digest |
| `linkedin_url` | `/setup profile` | Your profile, used to pull your posts |
| `timezone` | `/setup profile` | For posting times |
| `connectors.scheduler` | `/setup connectors` | `publora` or `none` |
| `connectors.scraper` | `/setup connectors` | `apify` or `none` |
| `focus`, `pillars` | `/setup pillars` | Main focus and content pillars |
| `workflow.posts_per_week`, `days`, `times` | `/setup workflow` | Posting plan |
| `workflow.publish_channel` | `/setup choices` | `publora` (auto) or `manual`; manual makes no scheduler call |
| `workflow.gates.plan` | you type `gate plan on\|off` | Plan approval before drafting |
| `workflow.gates.draft` | you type `gate draft on\|off` | Draft approval before visuals and the review pack; approve with `approve drafts <monday>` |
| `workflow.requested_stops` | `/setup choices` | The stops you asked for; the health check warns if a gate doesn't match |
| `workflow.slots.trending`, `slots.upcoming` | `/setup choices` | Weekly main trending post and upcoming watch, on or off |
| `workflow.start` | `/setup choices` | `on-demand` or `scheduled` |
| `voice.posts`, `voice.source`, `voice.interview` | `/setup voice` | How many past posts the voice came from and where; under 5 posts the interview is required |
| `research.depth` | `/setup choices` | `free` (web search) or `deep` (adds the scraper) |
| `analytics.source`, `analytics.chrome` | `/setup chrome` | Where the weekly review gets your numbers: `chrome`, `paste` or `scraper` |
| `workflow.gates.learnings` | you type `gate learnings on\|off` | Your OK before learnings become rules |
| `workflow.gates.text` | fixed | Always on |
| `images.tool` | `/setup images` | Where pictures come from: `none` (code scenes, free), `canva`, `figma` or `api` |
| `images.cost_note` | `/setup images` | What the tool charges, in your words; shown on every picture request |
| `images.api.base_url`, `model`, `size`, `key_env` | `/setup images --tool api` | An OpenAI-compatible images endpoint (https), the model, the picture size and the NAME of the environment variable that holds the key. The key itself is never saved |
| `mode` | `/setup mode lite\|full` | Lite or Full. Empty until picked (Lite is the default for new users); a profile without it keeps working as before |
| `formats` | `/setup mode` | Post formats the planner may use: `post`, `carousel`, `poll`, `article`. Lite keeps `post` only; `reach_plan.py check` warns on the rest |
| `learning.proposals` | `/setup mode` | Whether feedback becomes design-rule and skill-change proposals (Full) or stays as notes (Lite) |
| `tools.python` | `/setup install --yes` | The private Python in `tools/venv` that holds CairoSVG and Pillow, written after the owner's yes; the drawing scripts use it when the normal Python lacks them |
| `motion.on` | `/setup motion --on\|--off` | Single images also get an MP4 loop and its poster frame, and carousels a slide video. On by default; needs ffmpeg, stills and PDFs work without it |
| `narration.on` | `/setup narration --on\|--off` | Slide videos read the post aloud with captions. Off by default |
| `narration.tool`, `voice`, `speed`, `captions` | `/setup narration` | `kokoro` (free, on your computer) or `api`; the voice name; speed 0.5 to 2.0; captions on the picture |
| `narration.api.base_url`, `model`, `voice`, `key_env` | `/setup narration --tool api` | An OpenAI-compatible speech endpoint (https), the model, its voice and the NAME of the environment variable that holds the key. The key itself is never saved |
| `narration.cost_note` | `/setup narration --cost-note` | What the paid voice charges, in your words; shown on every voice request |
| `reach.mix`, `reach.polls_per_month`, `reach.links_in_body` | `/setup reach` | The weekly mix of kinds the planner checks, polls allowed a month, and whether a link in the post body is fine (off: it gets a warning) |
| `reach.time_test` | `reach_plan.py time-test start\|stop` | The optional morning-versus-afternoon test: the two times, how many weeks, and the Monday it starts |
| `routines` | `/setup routines` | Which scheduled runs you chose |
| `rules.<group>` | you type `rule <group> on\|off` | `dates`, `quantities`, `banned_phrases`, `em_dash`, `replace_people` |
| `rules.hashtags` | you type `hashtags <min> <max>` | Allowed hashtag range |
| `rules.extra_banned_phrases` | `/setup` (phrases) | Your own banned phrases; can only add |
| `setup` | the wizard | Which setup sections are done |

Agents can't edit `profile.json`. The wizard can change your profile and
workflow answers but never the rule switches or gates; those change only when
you type the line yourself, and each change is recorded in the approval
ledger.

## denylist.txt

One name per line; lines starting with `#` are comments. Put in anything
that must never appear in a post: an employer, clients, products, colleagues,
private project names. Matching ignores case. Publishing is blocked while
this file is missing, so even "none" needs `/setup names --none`.

Agents may append a name; they can't remove one or rewrite the file.

## brand.json

Written by `/setup brand`. Every visual reads it; without it, visuals use the
`clean` preset. It names a preset (`clean`, `calm`, `bold` or `agent`) and overrides
only what differs:

```json
{"preset": "clean", "colors": {"accent": "#0F766E"},
 "fonts": {"display": "MyBrand-Bold.ttf"}, "fonts_dir": "~/brand/fonts",
 "author": "YOUR NAME", "header": "FIELD NOTES", "stamp": ["CHECKED"], "look": "calm, editorial"}
```

Version 2 adds three optional keys: `logo` (the id of a reference you added
as your own logo), `image_style` (a line on the pictures you want) and
`motion` (`{"pace": "calm" | "steady" | "lively"}`). Older files load as they are.

`style` sets how pages look: `{"background": "solid" | "wash" | "grid" | "dots" | "glow",
"panels": "outline" | "soft" | "bold"}`. Each preset sets one; override either key, or leave
it out to keep the preset's.

Colours are hex. Fonts are file names, found in `fonts_dir`, then in
`brand/fonts/`, then in the plugin's bundled fonts; a missing font stops the
render and names the file.

## brand/refs.json

Written only by `/setup refs`. Each reference has a kind (`theme`, `font`,
`logo`, `look`, `layout`, `asset`) and an owner tag:

| Tag | Meaning | How it may be used |
| --- | --- | --- |
| `own` | You made it or hold the rights | Reused exactly, including layouts |
| `third-party` | Someone else's work | Style learned, layouts adapted; never a logo, font or placed asset |

Files are recognised by their content and kept in `brand/refs/` with a
checksum; `refs check` and `/setup health` fail when one changes or goes
missing. LinkedIn links need a screenshot (`refs attach`), since LinkedIn
pages can't be read by a fetch. Agents can't edit this file directly.
The visual checks use the same rule switches and blocked names as posts.
See `skills/visual-engine/SKILL.md` for every key.

## brand/style-profile.json

Written only by `skills/workflow-core/scripts/design_profile.py`, which the `design-analyst` agent
runs after `/setup refs`. It is a proposal (`"status": "proposed"`) and never
changes `brand.json`.

| Key | Meaning |
| --- | --- |
| `palette` | `background`, `ink`, `accent` and up to three `support` colours, each with the references it came from; `accent.from` is `logo` when your own logo set it |
| `contrast` | text-on-background ratio, whether it passes the 4.5:1 reading minimum, and the accent's ratio |
| `theme` | `light` or `dark` |
| `grid` | side margin (share of the width), alignment and columns, voted across the pictures |
| `layouts` | one row per layout picture; `use` is `exact` for your own, `adapt` for someone else's |
| `type` | `display`, `body`, `mono`: category, weight, the bundled or own font file, alternatives to try |
| `notes` | `image_style`, `icon_style`, `motion_style`, `logo_rules`, `layout_notes`, each with its references |
| `measured`, `skipped` | what was measured, and what wasn't and why (a link with no screenshot, a font, a vector file) |

Analysing again keeps the notes and type, and drops any entry whose
references are all gone.

## brand/guide/ and design-skill/

`skills/workflow-core/scripts/brand_kit.py propose` writes the proposal to `brand/guide/`:
`brand.json` (the proposed kit), `templates.json` (layout templates),
`sample.png`, `brand-guide.png`, `brand-guide.pdf` and `guide.json` (the ID,
a hash of the kit and templates, notes and the copy check). Nothing changes
your visuals until you type `approve brand <ID>`. Then:

- the kit becomes `brand.json`; the previous one is kept in `brand/versions/`;
- `design-skill/` gets your design skill (`SKILL.md`), the kit, the
  templates, the guide and your logo;
- the style profile's status becomes `approved`.

`brand_kit.py status` says whether a guide is waiting, in use, or needs
making again (the copy check failed, or the profile changed since).
`brand_kit.py similar --image FILE` checks any picture against your
third-party references. Agents can't edit these folders; `revoke brand <ID>`
records that you withdrew a guide.

## brand/imports/ and design-skill/imported/

A design skill you already have can be brought in beside the guide:

```bash
python3 -I skills/workflow-core/scripts/design_import.py stage --from PATH   # a folder with SKILL.md, or the SKILL.md
python3 -I skills/workflow-core/scripts/design_import.py show --id ID         # read what was staged
python3 -I skills/workflow-core/scripts/design_import.py status               # staged and in use
```

`stage` copies it to `brand/imports/<ID>/` with an `import.json` (name,
description, the files kept and left out, lines that reach beyond design, a
hash of the files). Markdown, text, JSON, YAML, CSV and pictures are kept, at
most 60 files and 8 MB; scripts are kept as `.txt` and never run; links,
hidden files and other types are left out. It goes into use when you type
`approve design-skill <ID>`: the hook checks the files still match the hash,
records the approval and copies them to `design-skill/imported/`, where the
visual designer reads them. The one it replaces goes to `brand/versions/`.
Approving a new brand guide keeps it. `revoke design-skill <ID>` takes it out
of use. Your content rules, the final-text approval and the picture guard
still come first, and `brand.json` still sets the colours and fonts the
renderer uses.

## design-learning/ and design-skill/learned/

Feedback on visuals and post results become proposed design rules; nothing
changes until you confirm one.

```bash
python3 -I skills/workflow-core/scripts/design_learning.py note --item ID --kind edit --text "the accent is too loud" --want colors.accent=#2F6FEB
python3 -I skills/workflow-core/scripts/design_learning.py collect    # your "show another" picks on approved visuals
python3 -I skills/workflow-core/scripts/design_learning.py propose    # the weekly review runs this
python3 -I skills/workflow-core/scripts/design_learning.py status     # waiting proposals, rules in use, latest version
python3 -I skills/workflow-core/scripts/design_learning.py versions
```

- `design-learning/feedback.jsonl` is the log. `--want` takes a kit setting
  (`colors.<role>`, `motion.pace`, `style.background`, `style.panels`,
  `image_style`) or a look (`prefer.scene`, `avoid.scene`, `prefer.layout`,
  `avoid.layout`); `--rule` takes a rule in your words; `--standing` means
  you said it applies from now on.
- `design-learning/proposals.json` holds every proposal with its evidence
  and status (proposed, confirmed, declined, removed, replaced, rolled-back).
  A proposal needs the same feedback on `min_items` different posts, or one
  standing note. Results proposals need `min_posts` posts in each group and a
  difference of `lift` (`skills/workflow-core/config/learning.json`). At most `max_open` wait at once.
- You type `approve design-rule <ID>` to confirm, `revoke design-rule <ID>`
  to decline or remove, and `rollback design <VERSION>` to go back. Each
  change is saved first in `design-learning/versions/vNNN/` (the kit and the
  learned rules).
- `design-skill/learned/rules.json` and `RULES.md` are the confirmed rules.
  Agents can't write any of these files directly.

## skill-learning/ and skill-overrides/

Feedback on how a stage works becomes a proposed skill change; nothing changes
until you confirm one.

```bash
python3 -I skills/workflow-core/scripts/skill_learning.py note --skill post-drafting --item ID --text "your words" --rule "Keep the hook to one short line"
python3 -I skills/workflow-core/scripts/skill_learning.py propose     # the weekly review runs this
python3 -I skills/workflow-core/scripts/skill_learning.py status
python3 -I skills/workflow-core/scripts/skill_learning.py overrides post-drafting
```

- `skill-learning/feedback.jsonl` is the log; `skill-learning/proposals.json`
  holds each proposal with its evidence and status (proposed, confirmed,
  declined, removed). The thresholds are `min_items` and `max_open` in
  `skills/workflow-core/config/learning.json`, shared with design learning.
- `skill-overrides/<skill>.md` holds the confirmed lines. Agents read it
  before using that skill; `content-rules` and the hooks still win.
- Refused: `content-rules` and `workflow-state`, a change with a link, and a
  change that would remove a check, a review or an approval.
- Agents can't write these folders directly.

## weeks/<monday>/grill/

Your answers from `/grill`, one file per plan or item. The questions come from
`skills/workflow-core/config/grill.json`: `max_questions` per grilling, and for each question the
stage (`plan` or `post`) and when to ask it (`always`, `no_sources`,
`no_own`, `no_question`, `long`, `repeat`).

## usage/

`usage/sessions/<session-id>.json` holds one session's token totals per model
and per agent, written by `usage_cli.py record` from the Stop and SubagentStop
hooks. Agents can't write it. `usage_cli.py report [--week MONDAY] [--json]
[--brief]` reads it. It counts tokens, not cost, and only transcripts on this
computer.

## Memory search

`skills/workflow-core/config/search_synonyms.json` lists groups of words that mean the same thing
in your work. `memory_cli.py search` widens each search word with its group.
Add your own groups; keep them free of company and client names.

## images/

Pictures from the image tool you picked. Any tool but `none` may cost money,
so each batch of pictures is a request you approve:

1. The visual designer runs `skills/workflow-core/scripts/images.py request --item ID --subject TEXT`
   (one `--subject` per picture). It builds each prompt from your brand's
   colours and `image_style`, always asking for no words or logos, and writes
   `images/requests/<REQ-ID>.json` with the tool, the count and your cost note.
2. You type `approve images <REQ-ID>`. The approval hook records it with a hash
   of the request; changing the request afterwards voids it. `revoke images
   <REQ-ID>` withdraws it.
3. With Canva or Figma, each call to the connector's generate tool is counted
   against the request by `guard_images.py`; the result is kept with
   `images.py add --request REQ --file PICTURE`. With an API key,
   `images.py generate --request REQ` makes the picture. A call that fails
   after it is sent still counts, because the provider may have charged it.

Kept pictures go in `images/cache/` (as PNG, named by their hash) and each one
gets a line in `images/provenance.jsonl`: file, SHA-256, tool, model, request,
item and prompt. The same prompt with the same API settings is served from the
cache without a new call. The renderer copies the provenance into the QA
report. `images.py status` shows what is approved and left; `images.py list`
shows what was kept. Agents can't edit the requests, usage or provenance files.
Scheduled runs never ask for or make pictures.

## voice/ and models/kokoro/

`models/kokoro/` holds the free voice: its own Python (`venv/`) and the two
model files, checked by SHA-256 when `/setup narration --install` downloads
them. Delete the folder to remove it.

`voice/requests/<REQ-ID>.json` is a paid voice request: the item, the lines
to be read, the character count and your cost note. You type
`approve voice <REQ-ID>` (or `revoke voice <REQ-ID>`); the approval is tied
to a hash of the request, and changing the lines or the voice settings voids
it. `voice/usage.jsonl` records each use before the call is made, so one
approval reads one video. `voice.py status` shows the voice and the requests.

## Video limits

`skills/workflow-core/config/video_limits.json` (in the plugin, not the state folder) holds every
video limit in one place: what LinkedIn accepts for an uploaded video (length,
file size, shape, frame rate, codec) and the plugin's own range for motion
loops (length, default length, frame rate) and for carousel slide videos
(`slides`: shortest, longest, frame rate) and for voiced slide videos
(`voiced`). The renderer and
`skills/visual-engine/scripts/motion.py check` read it. LinkedIn can change its
limits, so check them against its help pages and edit this file rather than
the code.

## Visual checks

`skills/workflow-core/config/qa.json` (in the plugin) holds the settings for the checks every
visual goes through: `max_tries` (how many renders the designer makes to fix
failed checks before it stops and shows you the issues, default 3), `palette`
(how far a colour may sit from your brand kit, and how much of a page may be
off the kit before the check fails), and `linkedin_image` and
`linkedin_document` (what LinkedIn accepts for an image and for a PDF
document). LinkedIn can change its limits, so check them against its help
pages and edit this file rather than the code.

## Content rules

On for every owner: AI-signature phrasing (`banned_phrases`), the blocked
names in `denylist.txt`, a source for every claim (claims with none are cut
and listed in the review pack), and your typed approval of
the finished text before anything is scheduled or handed over. The approval
can't be turned off.

Off until you turn them on: `dates` (no dates or timing words), `quantities`
(no counts, figures or durations), `em_dash` and `replace_people` (no lines
that say people can be replaced). Type `rule <name> on` to switch one on.

`skills/workflow-core/config/rules.json` in the plugin holds the word lists and patterns behind
each rule group. To change them for everyone, open a pull request (see
[CONTRIBUTING](../CONTRIBUTING.md)). To change them for yourself, use the
switches and `extra_banned_phrases` above.

## Connectors

| Connector | Adds | Without it |
| --- | --- | --- |
| Publora | Schedules approved posts with one image | The publisher hands you the final text and image |
| Apify (LinkedIn profile posts) | Pulls your posts for the voice profile; reactions, comments and reposts for the results review if you choose it | Paste posts in yourself; the review reads Chrome or takes pasted numbers |
| Canva or Figma | Makes pictures for visuals, if you pick it at `/setup images` (each request needs your approval) | Code scenes, or your own image API key |
| Claude in Chrome | The results review reads your own post analytics, impressions included, in your signed-in browser | Paste your numbers in |

Impressions come only from Chrome or from you; the scraper and Publora don't
have them.

## Environment variables

| Variable | Use |
| --- | --- |
| `LINKEDIN_STATE_DIR` | Where the state folder is |
| `LINKEDIN_BRAND_FILE` | A brand file to use instead of `<state>/brand.json` |
| `LINKEDIN_BRAND_PRESET` | The preset to use when there is no brand file (default `clean`) |
| `LINKEDIN_IMAGE_API_KEY` | Your image API key, if you picked `api` (or the variable named at `/setup images`). Never stored by the plugin |
| `LINKEDIN_VOICE_API_KEY` | Your speech API key, if you picked a paid voice (or the variable named at `/setup narration`). Never stored by the plugin |
| `CLAUDE_PLUGIN_ROOT` | Set by Claude Code for hooks and commands |
