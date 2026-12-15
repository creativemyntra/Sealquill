---
name: explainer-visual
description: Make an infographic or explainer image (1080 x 1350) for an approved LinkedIn post, with one illustrated icon per step, short labels and one-line notes, or a two-lane comparison of the risky route and the checked route. Use for checklists, frameworks, step-by-step posts and before-and-after posts.
---

# Explainer visual

An infographic that teaches the post's list or process at a glance. Each point gets its own picture; text stays as labels.

## Before you start

- Read the approved post and list its points. Three to five points fit one image. More than five: use `carousel-builder`.
- Read `../visual-engine/references/quality-bar.md` and `../visual-engine/references/spec-format.md`.

## Content rules

- Words come from the approved post. No new claims.
- The owner's rule switches apply (`rule dates`, `rule quantities`); `qa.py` checks them on every word in the visual.
- No names from the owner's blocked list.
- Nothing is posted or scheduled without the owner's approval.

## Pick the form

| Post shape | Layout | Notes |
| --- | --- | --- |
| A checklist or set of steps | `steps` | Icon tile, a title of one to four words, one short note. Optional closing line and stamp |
| Before and after, or two ways of working | `flow` with scene `compare` | Two to four steps per lane; the checked lane ends on the sign-off |
| A chain of three or four stages | `metaphor` with scene `strip` | Icons joined by arrows, mono labels |
| How to set something up, or how a workflow runs | `steps`, or `metaphor` with scene `pipeline` | Show the tools by name, the trigger, each step, the approval point (accent) and the output, as the item's `## How-to` lists them. No step numbers. Too much for one image: `carousel-builder` |

## Steps

1. Map each point to a house icon (`source`, `assumption`, `missing`, `risk`, `signoff`, `checklist`, `handoff`, and others in the spec format). Draw a new icon in the engine if none fits; never use a downloaded one.
2. Cut each point to a title of one to four words and a note of one short line from the post.
3. Write the spec; headline 12 words or fewer, 60 words to read at most.
4. Render: `python3 -I "$LVE/render.py" spec.json out/` (set `LVE` as the workflow-core skill says)
5. Run the first-glance test on the 360 px sheet and the anti-generic checklist. Re-render until `qa.json` passes and the idea is clear without reading the notes.
6. Save the image in the week's folder in the state folder.

## Examples

- `examples/share-check-steps.json`: a review routine as an icon list.
- `examples/share-check-compare.json`: sent as is versus checked first.

## Output to the owner

The image, which form was used and why, and what the checks fixed. Nothing is posted or scheduled from this skill.
