# Quality bar for every visual

Shared by all visual skills. A visual is shown to the owner only when it passes every part.

## 1. First-glance test (the human half)

Open the `-sheet.png` contact sheet, where each page is 360 px wide, the size of a phone feed.

- Look for about two seconds per page. Say the one idea in one sentence. If you cannot, the picture is not doing the work: redesign, don't polish.
- The idea is carried by a picture (scene, large icon, diagram), not by sentences.
- One focal point and one reading path, top to bottom or along the road.
- Each point is an icon plus a label of one to five words, with at most one short line under it.
- The headline reads as balanced lines, with no single word alone on a line.

## 2. Automated checks (`qa.py`, run by `render.py`)

| Check | Rule |
| --- | --- |
| Picture | Every LinkedIn page has at least one scene or large icon |
| Headline | Single image and cover: 10 words or fewer. Carousel inner pages: 9. Closing question: 14 |
| Words to read | Single image 35, explainer 60, carousel page 40, ebook cover 25 (headers and footers not counted) |
| Size | No text under 20 px on a 1080 canvas; body text 28 px or more |
| Contrast | WCAG AA: 4.5:1 under 40 px, 3:1 at 40 px and above |
| Accent | The brand accent colour on one element at most |
| Content rules | Every word, header, footer and stamp included, goes through the same lint as posts. The owner's `rule dates` and `rule quantities` switches decide whether months, dates and quantities are flagged. Blocked names are always flagged |
| Spelling | With `--item`: every word a reader sees is in the item's approved text (Visual text, Post, First comment) |
| How-to | When the item has `## How-to` (or the spec a `howto` block): the tools by name, the trigger, each step, the approval point and the output are all on the graphic; no numbered steps; a plan too big for one phone image (more than five steps, four tools or nine labels) needs more than one page |
| Brand | Fonts from the brand kit; colours from the kit or blends of two kit colours, at most 2% of the page outside (pictures only warned) |
| Copy | Not too close to any third-party reference |
| LinkedIn limits | Image size, shape and width; PDF size and page count (`config/qa.json`) |

`render.py` exits with code 1 and prints the issue when a check fails. Fix the spec (cut words, split the page) and render again, up to `max_tries` in `config/qa.json`; then stop and show the owner the issues. With `variants`, only the best version is shown, and "show another" shows the next one that passed.

## 3. Anti-generic checklist (fail any one, redesign)

- Navy or purple gradients, glow, circuit boards, robot heads, brains, neural-network meshes.
- Stock photos, smiling people, handshakes, laptops on desks, 3D renders.
- Downloaded icon packs or clichés: lightbulbs, gears, rockets, targets.
- Everything centred with equal spacing and no hierarchy.
- Fonts beyond the brand's own families.
- Emoji, clip-art arrows, drop shadows, bevels, glass effects.
- The post repeated word for word as a wall of text.
- Accent colour sprinkled on several elements.
- Could be posted by any AI influencer unchanged.

## 4. Content rules

- Words match the approved post. No new claims.
- The owner's rule switches apply to visuals exactly as they apply to posts. With `rule quantities` on, write "the checks", not a count, and show carousel position with progress dots, not page numbers.
- No names from the owner's blocked list. Describe a private build; don't name it if the owner asked for that.
- Calm and precise tone, not hype.
- Nothing is posted or scheduled from these skills. Every asset goes to the owner for approval first.
