---
name: content-planning
description: "Turn the week's research into a LinkedIn plan: which slots to fill, which pillar and goal each post serves, the angle from the owner's story bank, the format, and posts by others worth commenting on. Use when the content strategist writes weeks/<monday>/plan.md."
---

# Content planning

A plan the owner can approve in a minute: what goes out, why, and from which
of their own stories. It decides topics and angles only; drafting happens
later, after the owner approves the plan (or straight away if the plan gate
is off in `profile.json`).

## Read first

- `profile.json` (read only): focus, pillars and their weights, posting slots,
  formats switched on, trend options (main trending post, upcoming watch).
- `weeks/<monday>/research.md`: this week's trends and sources.
- `story-bank.md`: moments, positions and reversals the owner can speak to.
- `learnings.md` and `post-log.md`: what worked, what didn't, and which
  structures were used recently.
- The `content-rules` skill: every plan line is public-facing and must pass
  it too.

## Steps

1. **Count the slots.** Use the posting slots in `profile.json`. Don't add
   posts beyond them; suggest extras in a separate "if you have time" line.
2. **Spread the pillars.** Follow the pillar weights. A pillar with the
   largest weight leads the week; don't put the same pillar in two slots in a
   row unless it is the only one.
3. **Spread the goals.** Give each post one goal: conversation, saves,
   reshares or warmth. Across a week, use at least two different goals so the
   feed doesn't feel engineered.
4. **Pick each angle from the owner, not the trend.** A trend is the reason
   to post now; the angle must come from the story bank or a position the
   owner holds. If no story fits a trend, say so and pick another trend, or
   mark the slot `[MY TAKE: what the owner thinks of this]`.
5. **Choose format and structure.** Use only formats switched on. Pick a
   structure from `post-drafting`'s `references/structures.md`, never the
   same structure twice in one week, and prefer ones `learnings.md` says
   worked.
6. **Add comment targets.** If research found posts by others worth a
   thoughtful comment, list up to a handful with the angle the owner could
   add. These are suggestions; `comment-drafting` writes them later.
7. **Write the plan file** with `state_cli.py new-item` for each slot (type,
   slot, pillar, title) and a plan table in `weeks/<monday>/plan.md`:

   | Item | Slot | Pillar | Goal | Format | Angle (from) | Structure | Main source |

   Then a short "why this week" paragraph and the comment targets.

## Checks before handing over

- Every angle names where it came from: a story-bank entry, a learning, or a
  `[MY TAKE]` request. Nothing invented.
- Every trend line has a source link from `research.md`.
- No blocked name, and no date or quantity if the owner switched those rules
  on.
- Titles are plain and describe the post, not clickbait.

## Never

- Schedule anything or set a post live. Planning ends at the plan gate.
- Fill a slot with a topic the owner has marked off limits in the story bank.
