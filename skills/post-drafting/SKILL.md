---
name: post-drafting
description: "Write a LinkedIn post in the owner's voice from a topic, notes, a transcript or an interview spine: offer a few opening lines on different ideas, pick a structure that fits the post's goal, draft inside the owner's rules, and mark any opinion the owner still has to give. Use for every new post the workflow drafts. Not for reviewing a finished draft (use humanizer in audit mode)."
---

# Post drafting

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

Turn material the owner already has into a post that sounds like them and
holds up when checked. This skill drafts. It never posts, schedules or
approves anything: the post goes into an item file, through the review, and
waits for the owner's typed `approve <ITEM-ID>`.

## Read first, every time

From the state folder (`./linkedin-state`, or `LINKEDIN_STATE_DIR`):

- `voice-profile.md`: how the owner writes. Match its rhythm, openers,
  closers, words to use and words to avoid. Its hard rules beat anything in
  this skill.
- `story-bank.md`: what the owner has to say. Take moments, positions and
  details from here instead of asking mid-draft.
- `profile.json` (read only): focus, pillars and the rule switches.
- The `content-rules` skill: the checks every public line must pass. Where
  this skill and `content-rules` disagree, `content-rules` wins.
- `learnings.md` and the workflow memory digest, if they exist: what has
  worked for this owner before.

If `voice-profile.md` or `story-bank.md` is still the template, say once that
`/setup voice` and the `story-interview` skill fill them, then carry on with
plain, neutral writing.

## Ground rules for every draft

- **The owner's opinions are theirs.** If a point needs the owner's view and
  the material doesn't give it, write `[MY TAKE: what is needed]` in its
  place. The review can't pass while one is left, so the owner fills it.
- **Quotes are exact or absent.** Copy a quote word for word from its
  source, or paraphrase without quote marks.
- **Every fact has a source.** List each claim under `## Claims` as
  `- <words in the post> | <link>` or `| own: <what the owner saw>`. A claim
  with no source is cut (`state_cli.py cut-unsourced <ID>`), never softened.
- **Nothing invented.** No made-up numbers, names, results, dates or stories.
  If the post is weaker without a detail, it stays weaker.
- **Blocked names never appear.** Check `denylist.txt`; describe the owner's
  own builds instead of naming them.

## Modes

- **Default:** topic, notes or an article in, post out (steps below).
- **Transcript:** a voice note or call transcript in. Build the post from the
  owner's own phrases; keep their best lines close to how they said them
  instead of summarising.
- **Pair:** the owner writes the sentences. Fill only the bracket requests
  they leave, such as `[FIND: a source for this]` or `[EXPAND: one more
  line on why]`, and never rewrite their lines.
- **From a spine:** if `story-interview` handed over a spine (Moment,
  Detail, Turn, Who disagrees, Ask), that is the skeleton. Don't ask again for
  anything the spine holds, and leave an empty line empty.

## Steps

1. **Settle the inputs.** Topic, the item's pillar and slot, who the post is
   for (from the voice profile), and the length the owner wants: short (about
   500 characters), medium (900 to 1,300, the default) or long (up to about
   1,900). LinkedIn's hard limit is 3,000 characters.
2. **Find two or three ideas, not three phrasings of one.** From the
   material, pick distinct ideas (a moment, a position, a practical case) and
   write one opening line for each. Say where each comes from. Let the owner
   pick, or pick the strongest when the workflow runs unattended and note why
   in `## Notes`.
3. **Pick the goal, then the structure.** Decide what the post should earn:
   conversation, saves, reshares or warmth. Choose a structure from
   `references/structures.md` that serves that goal and fits the material.
   Use each structure at most once a week.
4. **Draft.**
   - The first line stands on its own and makes the point or sets the scene.
     It is a statement, not a question, and it fits before LinkedIn's
     "see more" cut (about the first 200 characters).
   - One idea per paragraph, one or two sentences each, a blank line between
     them, which is how the owner's readers read on a phone.
   - At most one contrast ("not this, but that") and one list of three per
     post.
   - A concrete moment or stake from the story bank, told plainly.
   - Close with a question a reader can actually answer, or a first step they
     can take. Never "Agree?" or "Thoughts?".
   - Links go in `## First comment`, not the post body.
   - Hashtags: follow the voice profile; if it says nothing, three to five
     relevant ones at the end.
5. **Humanize.** Run the `humanizer` skill in rewrite mode on the draft, then
   in audit mode. Fix every blocker.
6. **Check.** Fill `## Claims` and `## Sources`, cut what has no source, then
   run `python3 -I "$LWC/lint_content.py" <item.md>`
   and fix each error by rewriting.
7. **Hand over.** Write `## Visual text` (the few words the picture needs)
   and set the item to `drafted`. For a post that explains a setup, a
   workflow or how to do something, also write `## How-to`: `- Trigger:`,
   `- Tools:` (by name), one `- Step:` per step in order (no numbers),
   `- Approval:` and `- Output:`, with each label also in `## Visual text`. Report the opening line, the structure
   used and any claim that was cut.

## Never

- Open with a question, an all-caps line, "Here's what/how", "In today's
  fast-paced world" or an announced confession ("Let me be honest").
- Use "comment X to get Y", "tag someone who needs this" or "follow for
  more".
- Present the owner's product or project as a pitch. At most one natural
  mention, and only where the owner's rules allow it.
- Speak badly of LinkedIn in a LinkedIn post.
- Change a post after the owner approved it. A change needs a new approval.
