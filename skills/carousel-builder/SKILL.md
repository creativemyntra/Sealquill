---
name: carousel-builder
description: Build a LinkedIn document carousel (6 to 9 pages, 1080 x 1350, exported as a PDF) from an approved post, with one idea and one large picture per page, a cover that names the promise, a summary page and a closing page with the post's question. Use when a post has several points that deserve a page each.
---

# Carousel builder

A swipeable PDF where every page is understood at a glance. Readers see the cover in the feed, so the cover sells the swipe; each page after that makes one point with one picture.

## Before you start

- Read the approved post and its closing question.
- Read `../visual-engine/references/quality-bar.md` and `../visual-engine/references/spec-format.md`.

## Content rules

- Words come from the approved post. No new claims.
- The owner's rule switches apply (`rule dates`, `rule quantities`); `qa.py` checks them. With those switches on, carousels show position with progress dots, not page numbers.
- No names from the owner's blocked list.
- Nothing is posted or scheduled without the owner's approval.

## Page plan (6 to 9 pages)

| Page | Layout | Job |
| --- | --- | --- |
| 1 | `cover` | The promise in 10 words or fewer, a three-icon strip showing the journey, one sub line, a swipe cue |
| 2 | `scene` | Why it matters: one illustrated scene (`inspect`, `filter`, `compare` or `road`) |
| 3 to 7 | `point` | One point per page: a large icon panel, a title of 9 words or fewer, one sentence. Mark the decisive page with `accent: true` (the one accent use) |
| 8 | `summary` | Every point as icon plus label on one page, and one "start here" tip |
| 9 | `close` | The post's own question, a prompt to comment, the stamp. Dark page for contrast |

Drop the scene page or the summary for a shorter post. The renderer stops a carousel over nine pages and says why.

## Steps

1. Write the page plan as one line per page. Each line must make sense alone.
2. Keep words from the post: 40 words to read per page at most.
3. Use the same `series` header on every page so the PDF reads as one document.
4. Render: `python3 -I "$LVE/render.py" spec.json out/` (set `LVE` as the workflow-core skill says)
5. Open `-sheet.png`. Every page at 360 px must pass the first-glance test on its own. Re-render until `qa.json` is green.
6. Save the PDF in the week's folder in the state folder.

## Posting note

LinkedIn takes a carousel as a document upload (PDF). The scheduler does not take PDFs, so an approved carousel always goes to manual hand-over: the owner gets the PDF and the post text and posts it by hand. The publish guard refuses a scheduler call for a carousel.

## Example

`examples/share-check.json`: a neutral "check before you share" carousel in eight pages.
