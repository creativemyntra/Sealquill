---
name: story-interview
description: "Interview the owner for the raw material posts are made of: real moments, positions they hold, things they changed their mind about. Bank mode builds story-bank.md during setup or a refresh; post mode collects one post's spine before drafting. Use whenever the story bank is thin or a post needs the owner's own view."
---

# Story interview

Posts sound real when they come from things that happened to the owner and
views the owner holds. A model can't supply either. This skill asks for them,
one question at a time, and writes down the answers in the owner's words.

## Rules for every interview

- **One question per message.** Wait for the answer before the next.
- **Ask for a moment, not an opinion about a topic.** "When did a status
  report you trusted turn out to be wrong?" gets more than "What do you think
  about reporting?"
- **Press a vague answer once.** If an answer is general ("it was a mess"),
  ask once for the specific: what happened, who noticed, what changed. If it
  is still vague, move on.
- **Chase reversals and disagreements.** "What did you believe a few years
  ago that you don't now?" and "Who would push back on this, and what would
  they say?" are worth asking in every interview.
- **Keep their words.** Record phrases the way the owner said them. Tidy
  spelling, not wording.
- **Record off-limits topics** the owner names, and never ask about them
  again.
- **No names of employers, clients or colleagues.** If the owner gives one,
  record the story with the name replaced ("a client in a regulated
  industry") and say so.
- Stop when the owner says stop. A short bank is fine.

## Bank mode

Used by `/setup voice` and whenever the owner asks to refresh the bank.

Cover these areas, roughly in this order, skipping what the owner has
already answered:

- What they do now and who they do it for, in a sentence.
- Moments from work that taught them something (good and bad).
- Opinions they hold that their peers might not.
- Things they changed their mind about, and what changed it.
- Mistakes they've seen repeated, and what they do instead.
- Practical habits or tools they rely on (described, not named if the
  denylist covers them).
- Topics that are off limits.

Write each answer to `story-bank.md` under the matching heading as:

```
- <short label>: <the moment or position in the owner's words>
  (asked <topic>; usable for <pillar>)
```

Show the owner the new entries before saving, and save only what they keep.

## Post mode

Used when a planned post needs material the bank doesn't hold. Ask only for
the empty lines of this spine, then hand it to `post-drafting`:

- **Moment:** what happened, where and to whom (de-identified).
- **Detail:** one concrete thing that makes it real (something said, seen or
  done). A number only if the owner gives it and their rules allow numbers.
- **Turn:** what they realised or changed because of it.
- **Who disagrees:** the view someone reasonable would push back with.
- **Ask:** what they want readers to answer or try.

Leave a line empty if the owner has nothing for it; `post-drafting` keeps it
empty rather than filling it in.

## Never

- Suggest an answer or put words in the owner's mouth.
- Add the interview's answers to anything public without the post going
  through the normal review and approval.
