# Visuals, motion and voiceover

How the plugin learns your look and turns each approved post into a picture,
a short loop or a narrated slide video. Every step that changes your look, or
that could cost money, waits for a line you type.

## The path from references to a finished visual

| Step | What you do | What the plugin does |
| --- | --- | --- |
| 1. References | `/setup refs`: add pictures, links, your logo, your fonts | Keeps each one in `<state>/brand/`, marked as your own or someone else's |
| 2. Style profile | Nothing; the `design-analyst` agent runs | Measures colours, contrast and layout, adds what only an eye can see, and cites the reference behind each part |
| 3. Brand guide | Read the one-page guide | `brand_kit.py propose` draws colours, type, logo use, picture notes, layout templates, a sample visual and the motion order |
| 4. Approve the look | Type `approve brand <ID>` | Writes `brand.json` and your design skill in `<state>/design-skill/` |
| 5. Each post | Nothing | The `visual-designer` agent draws versions, checks them and shows you the best one |
| 6. Final approval | Type `approve <ITEM-ID>` | Approves the text, the visual and its video together |

Someone else's work (`--owner third-party`) teaches style only. Its layouts
are adapted, never copied, and the guide is blocked if a template or the
sample comes out too close to it. Your own posts, logo and fonts
(`--owner own`) may be reused exactly.

If the analyst misses a colour you can see (an accent used only on a thin line
is easy to miss), say so. It sets the colour by eye with
`design_profile.py colour --role accent --hex #RRGGBB --refs <ref>`, and the
command checks that the colour really appears in the reference before it
keeps it.

## Your own design skill

If you already wrote a design skill (a folder with a `SKILL.md`), `/setup refs`
asks for it and stages it with `design_import.py stage --from PATH`. Text,
JSON and pictures are kept, scripts are kept as text and never run, and any
line that reaches beyond design is listed for you to read. Type
`approve design-skill <ID>` to put it into use, or `revoke design-skill <ID>`
to take it out. If it describes a look different from your newest brand guide,
decide which one you want before you approve it: the visual designer reads
both.

## What each post gets

| Post type | Files |
| --- | --- |
| Single image | `<slug>.png`, a 360 px contact sheet, `<slug>-qa.json`, `<slug>-check.json`; with motion on, `<slug>.mp4` (a loop that opens on the finished image) and `<slug>-poster.png` |
| Carousel | One PNG per page and `<slug>.pdf`; with motion on, `<slug>-slides.mp4` and its poster |
| Carousel with voiceover | The slide video reads the post aloud, each line over the slide that shows it, with captions burned in and `<slug>-slides.srt` |

Every version is checked before you see it: the two-second glance test, one
accent element per page, contrast, brand fonts and colours, spelling against
the approved text, closeness to someone else's references, and LinkedIn's file
limits. You see the best version; say "show another" to see the next one that
passed.

## Motion and voiceover settings

| Setting | Command | Default |
| --- | --- | --- |
| Motion loops and slide videos | `/setup motion --on`, `--off`, `--check` | On; needs ffmpeg on your computer |
| Motion pace | `/setup brand --motion-pace calm\|steady\|lively` | Steady |
| Voiceover | `/setup narration --on`, `--off`, `--check` | Off |
| Free voice | `/setup narration --install` | Not installed; a one-time download of about 350 MB, run only on your yes |
| Paid voice | `/setup narration --tool api ...` | Not set; each video needs `approve voice <REQ-ID>` |
| Pictures from an image tool | `/setup images --tool canva\|figma\|api\|none` | None: every picture is drawn in code |

The voiceover only ever reads words from the approved post. To read fewer
lines, add a `## Voiceover` section to the item with the sentences to read;
each must be in the post.

## How the look keeps improving

Your notes on visuals ("too busy", "use the pipeline version") and the post
results feed proposed design rules at the weekly review. Each proposal shows
its evidence. Nothing changes until you type `approve design-rule <ID>`;
`revoke design-rule <ID>` declines or removes one, and
`rollback design <VERSION>` puts back an earlier version.

## Every line you can type

| You type | What it does |
| --- | --- |
| `approve brand <ID>` / `revoke brand <ID>` | Puts a brand guide into use, or withdraws it |
| `approve design-skill <ID>` / `revoke design-skill <ID>` | Uses your own staged design skill, or stops using it |
| `approve images <REQ-ID>` / `revoke images <REQ-ID>` | Allows the pictures in one request from your image tool |
| `approve voice <REQ-ID>` / `revoke voice <REQ-ID>` | Allows one video read by the paid voice |
| `approve design-rule <ID>` / `revoke design-rule <ID>` | Confirms or declines a learned design rule |
| `rollback design <VERSION>` | Puts back an earlier set of learned rules and kit |
| `approve <ITEM-ID>` | The final approval: the text, the words on the visual and the video together |

## A first run, stopping before scheduling

A good first run uses one post you have already written:

1. `/setup refs`: add two or three of your own visuals and your font files.
2. Let the design analyst propose the style profile, and correct anything it
   got wrong.
3. Read the brand guide and type `approve brand <ID>`.
4. `/setup motion --check`, and `/setup narration --check` if you want
   voiceover.
5. `/weekly-cycle`, or ask the visual designer to draw the post. Watch the
   loop or slide video, and say "show another" if you want to compare.
6. Read the review pack. It shows each visual's check result and the video
   that your approval covers.
7. Stop there. Nothing is scheduled until you type `approve <ITEM-ID>`, and
   with publishing set to manual, nothing is scheduled at all.
