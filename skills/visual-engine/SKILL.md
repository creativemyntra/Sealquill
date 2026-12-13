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

## Setup (once per machine)

```bash
python3 -m pip install cairosvg pillow
```

CairoSVG needs the system Cairo library (present on most Linux images; on a Mac `brew install cairo`). Run `/setup health` to check the libraries, the fonts and the brand file.

## Brand

The engine reads one brand, in this order:

1. The file named by `--brand` or `LINKEDIN_BRAND_FILE`.
2. `brand.json` in the state folder (`--state`, `LINKEDIN_STATE_DIR`, or `./linkedin-state`). `/setup brand` writes it.
3. A preset: `LINKEDIN_BRAND_PRESET`, or `clean` when nothing is set.

Presets live in `presets/`: `clean` (white, blue accent, Inter), `calm` (soft grey-green, teal accent, a Source Serif headline) and `bold` (white, violet accent, heavy sans). A brand file can name a preset and override only what differs:

```json
{"preset": "clean",
 "colors": {"accent": "#0F766E"},
 "fonts": {"display": "MyBrand-Bold.ttf"},
 "fonts_dir": "~/brand/fonts",
 "author": "YOUR NAME", "header": "FIELD NOTES", "stamp": ["CHECKED"]}
```

Keys: `colors` (`background`, `text`, `muted`, `line`, `accent`, `surface`, all hex), `tints` (five soft fills behind pictures), `fonts` (`display`, `display_italic`, `mono`, `sans`, `sans_medium`, `sans_semibold`, as file names), `fonts_dir`, `author` (footer), `header` (running header), `stamp` (one or two short lines), `look` (a note on the look the owner likes, for the designer agent). Version 2 adds `logo` (the id of an own logo reference from `/setup refs`), `image_style` (a line on the pictures the owner wants) and `motion` (`{"pace": "calm" | "steady" | "lively"}`); all optional.

Fonts are found in `fonts_dir`, then in `<state>/brand/fonts/` (own font files added with `/setup refs`), then in `assets/fonts/`. A missing font stops the render and names the file; there is no silent fallback and no download. The bundled fonts are open-licence: Source Serif 4 (Semibold, Semibold Italic), IBM Plex Mono Medium, Inter (Regular, Medium, SemiBold), with their licence texts beside them.

## Style profile

The `design-analyst` agent writes `<state>/brand/style-profile.json` with
`scripts/design_profile.py` (`analyze`, `note`, `font`, `show`). It is a
proposal measured from the owner's references and never changes `brand.json`.
Third-party layouts in it are marked `adapt`: keep the structure, change the
spacing, art and type. Only the owner's own layouts (`exact`) may be reused
as they are. See `docs/CONFIGURATION.md` for the keys.

## Brand guide and design skill

`scripts/brand_kit.py propose` (in the plugin's `scripts/`) turns the profile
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
python3 -I scripts/render.py <spec.json> <out_dir> [--name slug] [--brand brand.json] [--state linkedin-state]
```

Output in `out_dir`:
- `<slug>.png` for one page, or `<slug>-p01.png` onwards plus `<slug>.pdf` for several pages.
- `<slug>-sheet.png`: every page at 360 px, for the glance test.
- `<slug>-qa.json`: the automated checks.

Exit codes: 0 when every check passes, 1 when a QA check fails, 2 when the render stops before drawing (a bad brand file, a missing font, or a carousel over the page limit).

## How it draws

- Pictures are SVG (icons, scenes, panels, stamp), rasterised with CairoSVG at 2x.
- Text is drawn with Pillow at 2x with the brand fonts, then scaled down for clean edges.
- Every text call records its words, size and contrast, so `qa.py` checks the page without guessing.
- The accent colour goes on one element per page. Small accent text is darkened automatically until it passes AA contrast on the page.

## Content checks follow the owner's switches

`qa.py` runs the same lint as posts (`scripts/lint_content.py` in the plugin) on every word in the visual. The owner's `rule dates` and `rule quantities` switches in `profile.json` decide whether months, dates and quantities are flagged; the blocked-names list is always checked. A spec can let named words through with `allow_words`.

## Extend it

- New icon: add a function to `scripts/icons.py` on the 64 grid with the same stroke and register it in `ICONS`.
- New scene: add a function to `scripts/scenes.py` that takes `(p, x, y, w, h, ...)`, scales to the box it is given, and marks its main shape with `picture=True`. Register it in `SCENES` and in `layouts._scene`.
- New layout: add it to `scripts/layouts.py`, set `p.manifest["kind"]`, and register it in `LAYOUTS`.

## Optional routes

- Canva or Figma image generation can make one hero picture when the house scenes can't. Both may use paid credits, so use them only after the owner says yes for that piece. Any generated picture still has to pass the quality bar.

## Limits

- Nothing is posted or scheduled from this skill.
- Words come from the approved post. No names from the owner's blocked list.
