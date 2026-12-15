---
name: content-planning
description: "Turn the week's research into a LinkedIn plan: which slots to fill, which pillar and goal each post serves, the angle from the owner's story bank, the format, and posts by others worth commenting on. Use when the content strategist writes weeks/<monday>/plan.md."
---

# Content planning

A plan the owner can approve in a minute: what goes out, why, and from which
of their own stories. It decides topics and angles only; drafting happens
later, after the owner approves the plan (or straight away if the plan gate
is off in `profile.json`).

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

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
5. **Spread the kinds.** Give each post a kind: `story`, `framework`,
   `opinion` or `other`. The default week (profile `reach.mix`) is one story,
   one framework and one opinion post. A poll counts as `other` and goes in at
   most once a calendar month (`reach.polls_per_month`). One post a day.
   Links go in the first comment, not the post body (`reach.links_in_body`).
6. **Choose format and structure.** Use only the formats in `profile.json`
   `formats` (Lite allows text posts only; `reach_plan.py check` warns otherwise). Pick a
   structure from `post-drafting`'s `references/structures.md`, never the
   same structure twice in one week, and prefer ones `learnings.md` says
   worked.
7. **Add comment targets.** If research found posts by others worth a
   thoughtful comment, list up to a handful with the angle the owner could
   add. These are suggestions; `comment-drafting` writes them later.
8. **Write the plan file** with `state_cli.py new-item` for each slot (type,
   slot, pillar, title, `--kind`) and a plan table in `weeks/<monday>/plan.md`:

   | Item | Slot | Pillar | Kind | Goal | Format | Angle (from) | Structure | Main source |

   Then a short "why this week" paragraph and the comment targets.
9. **Run the reach checks:** `python3 -I "$LWC/reach_plan.py" check <monday>`.
   It warns on too many posts, a missing kind, a week without the full mix,
   too many polls in a month and two posts on one day. Fix each warning, or
   say in the plan why it stays (the owner decides).

## Checks before handing over

- Every angle names where it came from: a story-bank entry, a learning, or a
  `[MY TAKE]` request. Nothing invented.
- Every trend line has a source link from `research.md`.
- No blocked name, and no date or quantity if the owner switched those rules
  on.
- Titles are plain and describe the post, not clickbait.
- `reach_plan.py check` shows no warning, or the plan says why each one stays.

## Never

- Schedule anything or set a post live. Planning ends at the plan gate.
- Fill a slot with a topic the owner has marked off limits in the story bank.
