---
name: humanizer
description: "Make a LinkedIn draft read like the owner wrote it, check a draft for machine-sounding patterns, build the owner's voice profile from their past posts, or learn from the edits the owner made before posting. Modes: rewrite, audit, profile, learn. Use after every draft and inside the compliance review. Never promises anything about AI detectors."
---

# Humanizer

Readers stop trusting a post the moment it sounds generated. This skill finds
the patterns that cause that and rewrites them in the owner's voice, without
changing what the post says.

It works on text only. It never posts, schedules or approves, and it never
adds a fact, number, name or quote that isn't already in the draft or its
sources. Where `content-rules` and this skill disagree, `content-rules` wins.

## Read first

- `voice-profile.md` in the state folder: the owner's rhythm, words they use,
  words they avoid, punctuation habits. This is the target.
- `references/tells.md` beside this file: the pattern lists the checks use.
- `profile.json` (read only) for the rule switches.

## Modes

### rewrite (default)

1. Read the whole draft once. Note its point, its facts and its closing
   question; these must survive unchanged in meaning.
2. Run the checks in `references/tells.md` in this order: leaks, strict,
   then style (style only if the owner asked for it or the voice profile
   says so).
3. Rewrite each flagged line in the owner's voice. Prefer the plain word,
   the specific noun and the active verb. Shorter is usually better, but
   don't strip a line the owner would keep.
4. Run the over-correction check below.
5. Return the rewritten text and a short list of what changed and why.

### audit

Used by the compliance reviewer and before any review pack. Change nothing.
Return:

- **Blockers:** leaks (prompt text, placeholders, model self-reference), any
  `[MY TAKE]` or `[FIND]` left, and strict-tier hits at the density limits
  in `tells.md`.
- **Warnings:** single strict-tier hits and style-tier hits.
- **Suggested fixes:** one line each, in the owner's voice.

A draft with any blocker fails the review.

### profile

Build or refresh `voice-profile.md` from the owner's past posts (pasted, found
through search, or read by the scraper if the owner switched one on).

- Use only posts the owner wrote. Skip shares of certificates, reposts and
  posts that are mostly someone else's words.
- Record what is there: line rhythm, typical length, openers, closers,
  recurring moves, words they lean on, punctuation, emoji and hashtag habits.
- Where older posts already carry machine patterns, record the structure but
  put the patterned words under "words to avoid".
- Write the file in the template's sections and show the owner a summary
  before saving. The owner's corrections become rules in their own words.

### learn

After a post goes out, compare the approved draft with what the owner actually
posted (from `post-log.md`, or the text the owner pastes).

- List each change the owner made: words swapped, lines cut, lines added,
  order changed.
- When the same kind of change shows up on two posts or more, propose a rule
  for `voice-profile.md` with both examples.
- Write a rule only after the owner says yes to it. A single edit is a note
  in `learnings.md`, not a rule.

## Over-correction check

Rewrites can swing too far and create a new pattern. Before returning:

- Not every sentence is short. A run of fragments reads as machine-written
  too; keep at most two in a row.
- Not every paragraph is a single line, unless that is the owner's habit.
- No forced slang, typos or casualness the owner doesn't use.
- The point, facts, claims and closing question are unchanged in meaning.
- Character count still fits the item's target length.

## Never

- Claim a post will pass an AI detector or "read as 100% human". Say what was
  changed, not what a tool will decide.
- Invent a detail, story, number, name or quote to make text feel human.
- Remove a `## Claims` source or soften a claim instead of cutting it.
- Change an approved post. Any change needs a new approval.
