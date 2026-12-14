---
name: ebook-designer
description: Design an ebook or lead-magnet PDF (A4 ratio, 1240 x 1754) in the owner's brand, with an illustrated cover, an icon contents page and chapter pages that open with an icon, short paragraphs, a "try this" callout and a pull quote. Use when the owner turns a post series or framework into a downloadable guide.
---

# Ebook designer

A calm, editorial guide that looks like the owner's own field notes, not a template. The cover must still pass the two-second test; inner pages are for reading, so they get more words but keep one picture per chapter.

## Before you start

- Get the owner's approved outline: title, subtitle, chapters, and the text of each chapter.
- Read `../visual-engine/references/quality-bar.md` and `../visual-engine/references/spec-format.md`.

## Content rules

- Words come from the approved post. No new claims.
- The owner's rule switches apply (`rule dates`, `rule quantities`); `qa.py` checks them on every word in the visual.
- No names from the owner's blocked list.
- Nothing is posted or scheduled without the owner's approval.

## Page plan

| Page | Layout | Rules |
| --- | --- | --- |
| Cover | `ebook_cover` | Short title with one italic phrase, a subtitle of one sentence, an illustration of three or four house icons joined by arrows, 25 words to read at most |
| Contents | `ebook_toc` | One row per chapter: icon, title, one-line note |
| Chapter | `ebook_chapter` | Icon and title opener, two to four short paragraphs, one `callout` the reader can act on, one `pull_quote`. The pull quote bar is the page's one accent use |

## Steps

1. Map each chapter to a house icon; the same icon is used on the contents row and the chapter opener.
2. Keep paragraphs short (three sentences or fewer). Wording comes from the owner's outline.
3. Render: `python3 -I "$LVE/render.py" spec.json out/` (set `LVE` as the workflow-core skill says)
4. Check the cover on the 360 px sheet (it is what people see when the guide is shared), then read every inner page at full size for overflow. Run the anti-generic checklist.
5. Save the PDF in the state folder.

## Example

`examples/share-check-guide.json`: a cover, contents page and first chapter for a neutral review guide.

Nothing is shared, posted or scheduled from this skill.
