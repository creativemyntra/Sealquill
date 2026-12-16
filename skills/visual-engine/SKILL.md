---
name: visual-engine
description: Shared drawing engine for picture-led LinkedIn visuals in the user's own brand. Turns a JSON spec into PNG pages, a PDF, a 360 px glance sheet and a QA report, using an original house icon set and illustrated scenes (road, inspect, compare, filter, strip). Colours and fonts come from the user's brand file, or from a neutral preset when setup skipped the brand step. Use it through the carousel, explainer, metaphor and ebook skills, or directly when a visual needs a custom spec.
---

# Visual engine

The engine behind four skills: `metaphor-image`, `explainer-visual`, `carousel-builder` and `ebook-designer`. Every page it makes is picture-first: an illustrated scene or a large icon carries the idea, and words are labels.

## Before you start

1. Read the approved post. Visuals are made only for a post the owner has approved or asked to see a visual for.
2. Read `references/quality-bar.md`: the glance test, the automated limits and the anti-generic checklist.
3. Read `references/spec-format.md` for every layout, scene and icon.
4. Load the workflow-core skill too (the engine uses its content checks and settings) and set `LWC` and `LVE` as it says. In chat both skill folders must be loaded, or the scripts are not in the sandbox.

## Setup (once per machine)

Run `/setup install`. It checks what is there and asks once; on the owner's yes it puts Pillow and a drawing library (CairoSVG, or resvg where the Cairo library is missing) into a private Python in the state folder, and the drawing scripts use it by themselves. Never install anything without that yes. Run `/setup health` to check the libraries, the fonts and the brand file.

In chat on claude.ai the install runs in the chat's sandbox each time. If the sandbox can't install CairoSVG, say so and hand over the spec; the visual can be made later in Claude Code or Cowork.

Motion loops also need ffmpeg (free; macOS `brew install ffmpeg`, Debian or Ubuntu `sudo apt install ffmpeg`, Windows `winget install ffmpeg`). The plugin calls it and never bundles it. Without it, stills are made as usual and the loop is skipped with this hint.

## Brand

The engine reads one brand, in this order:

1. The file named by `--brand` or `LINKEDIN_BRAND_FILE`.
2. `brand.json` in the state folder (`--state`, `LINKEDIN_STATE_DIR`, or `./linkedin-state`). `/setup brand` writes it.
3. A preset: `LINKEDIN_BRAND_PRESET`, or `clean` when nothing is set.

Presets live in `presets/`: `clean` (cool white with a soft blue wash, blue accent, Inter, soft cards), `calm` (soft grey-green with a dot field, teal accent, a Source Serif headline), `bold` (white grid, violet accent, heavy sans, cards with a hard offset shadow) and `agent` (dark night blue with a glow and fine grid, cyan accent, made for posts about AI agents and automation). A brand file can name a preset and override only what differs:

```json
{"preset": "clean",
 "colors": {"accent": "#0F766E"},
 "fonts": {"display": "MyBrand-Bold.ttf"},
 "fonts_dir": "~/brand/fonts",
 "author": "YOUR NAME", "header": "FIELD NOTES", "stamp": ["CHECKED"]}
```

Keys: `colors` (`background`, `text`, `muted`, `line`, `accent`, `surface`, all hex), `tints` (five soft fills behind pictures), `fonts` (`display`, `display_italic`, `mono`, `sans`, `sans_medium`, `sans_semibold`, as file names), `fonts_dir`, `author` (footer), `header` (running header), `stamp` (one or two short lines), `look` (a note on the look the owner likes, for the designer agent). Version 2 adds `logo` (the id of an own logo reference from `/setup refs`), `image_style` (a line on the pictures the owner wants) and `motion` (`{"pace": "calm" | "steady" | "lively"}`); all optional. `style` sets the page treatment: `background` (`solid`, `wash`, `grid`, `dots` or `glow`) and `panels` (`outline`, `soft` or `bold`). Each preset sets a style; a brand can override either key, and with no style anywhere the page is plain (`solid`, `outline`).

Fonts are found in `fonts_dir`, then in `<state>/brand/fonts/` (own font files added with `/setup refs`), then in `assets/fonts/`. A missing font stops the render and names the file; there is no silent fallback and no download. The bundled fonts are open-licence: Source Serif 4 (Semibold, Semibold Italic), IBM Plex Mono Medium, Inter (Regular, Medium, SemiBold), with their licence texts beside them.

## Layers

Every page is built in four layers, bottom to top:

1. Backdrop: the brand's `style.background` (a wash of soft colour, a grid, a dot field or a glow), drawn in code.
2. Picture: an optional picture file (`"picture"` on a page), cropped to its box and logged in the QA report with its file name, SHA-256 and where it came from. Pictures never carry words. `$LWC/images.py` (in the workflow-core skill) fills this layer from the image tool picked at `/setup images`, after the owner approves the request; its printed `file` and `provenance` go straight into the page's `picture`.
3. Graphics: scenes, icons and cards (`style.panels`), drawn in code.
4. Text: every word, drawn in code with the brand fonts, so nothing in the final image is AI-drawn lettering.

A page with neither a picture nor a scene stops the render (exit 2), and so does a picture file that is missing or unreadable.

## Style profile

The `design-analyst` agent writes `<state>/brand/style-profile.json` with
`$LWC/design_profile.py` (`analyze`, `note`, `font`, `show`). It is a
proposal measured from the owner's references and never changes `brand.json`.
Third-party layouts in it are marked `adapt`: keep the structure, change the
spacing, art and type. Only the owner's own layouts (`exact`) may be reused
as they are. See `docs/CONFIGURATION.md` for the keys.

## Brand guide and design skill

`$LWC/brand_kit.py propose` (in the workflow-core skill) turns the profile
into a proposed kit and a one-page brand guide in `<state>/brand/guide/`. Its
helpers live here: `kit.py` builds the kit, the layout templates and the
guide page; `similarity.py` is the copy check. Two pictures score from 0 to 1
on where their content sits and on their colours; at 0.85 or above a visual
is too close to a third-party reference. Check any finished visual with
`brand_kit.py similar --image FILE` (exit 1 when too close). The owner's own
references are never checked.

When the owner types `approve brand <ID>`, the kit becomes `<state>/brand.json`
and their design skill is written to `<state>/design-skill/SKILL.md` with the
kit, the templates, the guide and the logo beside it.

## Render

```bash
$PY -I "$LVE/render.py" <spec.json> <out_dir> [--name slug] [--brand brand.json] [--state linkedin-state] [--motion | --no-motion] [--seconds N] [--item ID] [--voiceover | --no-voiceover] [--show-another | --version NAME]
```

Output in `out_dir`:
- `<slug>.png` for one page, or `<slug>-p01.png` onwards plus `<slug>.pdf` for several pages.
- `<slug>-sheet.png`: every page at 360 px, for the glance test.
- `<slug>-qa.json`: the automated checks, page by page.
- `<slug>-check.json`: the version on show, how every version did, its issues and warnings, and the try count.
- `<slug>-versions/<name>/`: with `variants` in the spec, every version drawn and checked.

Exit codes: 0 when every check passes, 1 when a QA check fails, 2 when the render stops before drawing (a bad brand file, a missing font, or a carousel over the page limit), 3 when `--show-another` finds no other version that passed.

## Best version and "show another"

A spec can carry `variants` (see `references/spec-format.md`). The render draws and checks each one, ranks them (passing first, then fewest issues and warnings, fewest words to read, highest contrast) and draws the best one again into `out_dir`, so the review pack only ever shows one. `--show-another` draws the next passing version instead, round to the best again; `--version NAME` draws a named one. Neither counts as a try.

A fresh render after a failed check is the next try. At `max_tries` in `config/qa.json` the render prints "Tries used up": the designer stops and shows the owner the issues. The render after that starts a new count.

## Motion loops

For a single image, when `motion.on` is true in `profile.json` (the default), the render also writes:
- `<slug>.mp4`: a loop (default 8 seconds, 30 frames a second, 1080 x 1350, H.264, silent unless a voiceover is on) that opens on the finished image, clears the elements back to the backdrop, brings them in one after another top to bottom, and holds the finished image to the end, so the loop has no jump. The running header and footer stay put. A tall element (a scene or picture) is wiped in from the top; a row of icon and label lifts in, left to right.
- `<slug>-poster.png`: the finished image, which is also the loop's first frame.
- `<slug>-motion.json`: the video check, or why the loop was skipped.

The brand's `motion.pace` sets the feel: `calm` (slow, soft), `steady` or `lively` (quick, with a small settle). `--seconds N` changes the length inside the loop range; `--motion` or `--no-motion` overrides the profile for one render. Ebooks stay as documents; carousels also get a slide video (below).

Every limit (LinkedIn's length, size, shape and frame rate, and the loop range) is in the workflow-core skill's `config/video_limits.json`; `scripts/motion.py` checks the finished file against it with ffprobe, and a failed check makes the render exit 1. Check any video with `$PY -I scripts/motion.py check <file.mp4>`. A mostly still loop can come out under LinkedIn's minimum file size, so the encoder raises the quality until it is over it.

## Slide videos

For a carousel with motion on, the render also writes:
- `<slug>-slides.mp4`: a slide video (20 to 45 seconds, 30 frames a second, 1080 x 1350, H.264, no sound). It opens on the finished cover (so the first frame works as the thumbnail), then each page pushes in from the right, its elements arrive in reading order at the brand's pace and it holds before the next swipe. A thin progress marker along the bottom edge shows one segment per page. It ends on the closing page, or on the cover again when the deck has no closing page.
- `<slug>-slides-poster.png`: the cover as the video shows it (without the swipe cue).
- `<slug>-slides.json`: the video check, the pace, the seconds per page and the end slide, or why it was skipped.

The length follows the pace (seconds per page from `motion.pace`) and is stretched or squeezed into the slides range in the workflow-core skill's `config/video_limits.json`; `--seconds N` asks for a length inside it. A deck too long to give each page its time at that range stops with exit 1 and says so. The PDF carousel is always made too.

## Voiceover and captions

With `narration.on` in `profile.json` (off by default) and `--item ID`, the slide video reads the item's approved words aloud: the sentences of `## Post` (links, hashtag lines and list marks dropped), or only the lines in `## Voiceover` when that section is there, each of which must appear in the post. `--voiceover` or `--no-voiceover` overrides the profile for one render.

- Each slide holds until its lines are read, so the length follows the speech, inside the `voiced` range in the workflow-core skill's `config/video_limits.json` (20 to 90 seconds). Too long stops with exit 1: list fewer lines in `## Voiceover`.
- Captions are burned in above the progress marker, in short balanced lines, and written to `<slug>-slides.srt`. `narration.captions: false` leaves them off the picture; the SRT is still written.
- The sound is AAC in the same MP4, and the check requires it. `<slug>-slides.json` records the lines, the voice and the tool.
- The free voice is Kokoro, run by `$LWC/tts_kokoro.py` in its own Python under `<state>/models/kokoro/` (`/setup narration --install`). When it isn't installed the video is made silent and the report says how to install. A paid voice runs only on an approved request (`approve voice <REQ-ID>`), never in scheduled runs.
- If the post changes after the video is made, `set-video` and the approval refuse the old video: render it again.

## How it draws

- Pictures are SVG (icons, scenes, panels, stamp), rasterised with CairoSVG at 2x.
- Text is drawn with Pillow at 2x with the brand fonts, then scaled down for clean edges.
- Every text call records its words, size and contrast, so `qa.py` checks the page without guessing.
- The accent colour goes on one element per page. Small accent text is darkened automatically until it passes AA contrast on the page.

## Content checks follow the owner's switches

`qa.py` runs the same lint as posts (`$LWC/lint_content.py` in the workflow-core skill) on every word in the visual. The owner's `rule dates` and `rule quantities` switches in `profile.json` decide whether months, dates and quantities are flagged; the blocked-names list is always checked. A spec can let named words through with `allow_words`.

With `--item ID` and the item's `## How-to` written (a setup, workflow or how-to post), the graphic must also show every tool by name, the trigger, each step, the approval point and the output; numbered steps fail, and a plan too big for one phone image fails until it has more than one page. A spec can carry the same plan in a `howto` block, and `"explains": "setup"` without a plan fails.

With `--item ID` and the item's `## Visual text` written, every word a reader sees (headers and footers aside) must also be a word of the item's approved text: a near miss is reported as a spelling mistake, anything else as a word nobody approved.

## Brand, copy and file checks

- Fonts: every text must be set in one of the brand kit's font files.
- Colours: the page's colours must be the kit's colours, its tints, black and white, or a blend of two of them (edges, glows, shadows). Over 2% of the page outside that fails. A picture from the image tool is measured on its own and only warned about, since a photo style may be the owner's choice.
- Copy: each page is scored against every third-party reference (`similarity.py`); too close fails.
- LinkedIn limits: a single image's size, shape and width, a carousel or ebook PDF's size and page count, from `config/qa.json`.

## Extend it

- New icon: add a function to `scripts/icons.py` on the 64 grid with the same stroke and register it in `ICONS`.
- New scene: add a function to `scripts/scenes.py` that takes `(p, x, y, w, h, ...)`, scales to the box it is given, and marks its main shape with `picture=True`. Register it in `SCENES` and in `layouts._scene`.
- New layout: add it to `scripts/layouts.py`, set `p.manifest["kind"]`, and register it in `LAYOUTS`.

## Optional routes

- Canva, Figma or an image API can make a picture when the house scenes can't, only if the owner picked that tool at `/setup images` and approved the request (`approve images <REQ-ID>`); `guard_images.py` blocks anything else. Any generated picture still has to pass the quality bar.

## Limits

- Nothing is posted or scheduled from this skill. A video goes to the scheduler only when it is attached to the item with `state_cli.py set-video` before review, so the owner's approval covers that exact file; otherwise the owner can download the MP4 and post it by hand.
- Words come from the approved post. No names from the owner's blocked list.
