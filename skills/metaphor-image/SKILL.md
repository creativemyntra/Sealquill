---
name: metaphor-image
description: Make one picture-led LinkedIn image (1080 x 1350) that explains an approved post through a single visual metaphor, such as a road with checkpoints, a document under a magnifier, a filter, or two routes compared. Use when the owner wants a single image for a post rather than a carousel.
---

# Metaphor image

One image, one idea, read in about two seconds. The picture does the explaining; the headline names it; one takeaway line closes it.

## Before you start

- Read the approved post and write its one idea as one sentence.
- Read `../visual-engine/references/quality-bar.md`.
- Layout and scene keys are in `../visual-engine/references/spec-format.md`.

## Content rules

- Words come from the approved post. No new claims.
- The owner's rule switches apply (`rule dates`, `rule quantities`); `qa.py` checks them on every word in the visual.
- No names from the owner's blocked list.
- Nothing is posted or scheduled without the owner's approval.

## Pick the metaphor

| The post is about | Scene | Picture |
| --- | --- | --- |
| A sequence of checks or steps | `road` | A draft travels a road through one checkpoint per step to the reader, with the stamp before it arrives |
| One hidden flaw | `inspect` | A document with one wrong line under a magnifier |
| Where to spend effort | `filter` | Many outputs pour into a funnel; one signed item comes out |
| The risky way and the right way | `compare` (layout `flow`) | Two lanes side by side |
| An AI agent and its guardrails or tools | `agent_hub` (spec `"dark": true`) | The agent at the centre, wired to the checks around it, glowing links |

If none fits, write the metaphor in one line and add a scene to the engine rather than falling back to text.

## A generated picture under the scene

If the owner picked an image tool at `/setup images`, a picture can sit under
the scene (`"picture"` on the page, see the spec format). Ask for it with
`"$LWC/images.py" request` (load workflow-core first), wait for the owner's `approve images <REQ-ID>`,
then generate or keep it as the visual-designer agent describes. With no image
tool, or before the approval, the code scene alone carries the idea. Words
always come from the spec, never from the picture.

## Steps

1. Write two metaphor options in one line each and pick the one a stranger would get without the caption.
2. Write the spec with the `metaphor` layout (or `flow` for `compare`):
   - `kicker`: a short tag, in mono caps.
   - `headline`: 10 words or fewer, one italic phrase.
   - Scene labels: one to five words each, taken from the post.
   - `takeaway`: one sentence from the post.
3. Render: `python3 -I "$LVE/render.py" spec.json out/` (set `LVE` as the workflow-core skill says)
4. Open the PNG at full size and the `-sheet.png` at 360 px. Run the first-glance test and the anti-generic checklist. Fix and re-render until both pass and `qa.json` is green.
5. Save the image in the week's folder in the state folder and note the scene in the post log.

## Examples

- `examples/share-check-road.json`: a review routine as a road to the reader.
- `examples/share-check-filter.json`: where the review gate belongs.

## Output to the owner

The image, the scene chosen and why in one line, and what the checks fixed. Nothing is posted or scheduled from this skill.
