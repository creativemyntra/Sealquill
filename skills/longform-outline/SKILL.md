---
name: longform-outline
description: "Plan and write the owner's LinkedIn articles and ebooks: pick a theme their recent posts already proved, outline, draft in their voice, and hand ebook pages to linkedin-ebook-designer. Both go out by hand. Not for single posts (use linkedin-post-writer)."
---

# Articles and ebooks

Long form collects what their posts already established into something their audience saves
and share. It is never where a new, untested idea starts.

## When the strategist adds a longform slot

- An article when a theme has carried several posts and the comments asked
  for more depth.
- An ebook when a series is complete enough to become a practical guide (for
  example, a practical guide to one recurring task in the owner's field).

## Article

- `## Post`: the share post that introduces the article (short, their voice).
- `## Article`: headline, a short opening that names the delivery problem,
  sections with plain headings, a practical checklist section, and a close
  with a first step. Same rules as posts: no dates, quantities, statistics,
  names or named builds.
- LinkedIn articles are published from the LinkedIn editor; the publisher
  hands the owner the text.

## Ebook

1. Outline in `## Ebook`: title, who it is for, chapters with a one-line
   promise each, the checklist or template each chapter gives.
2. Draft each chapter in their voice; each chapter makes one point and ends with
   something the reader can do this sprint.
3. Visual: write the spec for `creative-skills/linkedin-ebook-designer`
   (repo folder from the graphics PR) in `## Visual spec`; the visual
   designer renders it.
4. The ebook's own words are checked by the same hook as posts: no page
   numbers, no dated examples, no counts in chapter titles.

## Sources

Every claim in long form needs a line in `## Claims` with a link from
`## Sources` (or `own:` for the owner's own experience), or it is cut with
`state_cli.py cut-unsourced <ID>`.
