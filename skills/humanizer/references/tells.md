# Patterns the humanizer checks

The lists below are starting points. The owner's `voice-profile.md` and the
`banned_phrases` setting in `profile.json` add to them. A word on these lists
is fine when the owner genuinely uses it and the voice profile says so.

## Leaks (always a blocker)

Text that shows the draft came from a tool:

- Prompt or instruction text left in: "Here is your post", "Sure, here's",
  "As requested", "Certainly!", "I hope this helps".
- The model talking about itself: "As an AI", "I don't have personal
  experience", "my training data".
- Placeholders: `[MY TAKE ...]`, `[FIND ...]`, `[EXPAND ...]`, `[Name]`,
  `{topic}`, `TODO`, `XX`, lorem ipsum.
- Markdown that LinkedIn shows as raw symbols: `**bold**`, `## headings`,
  backticks, `[text](link)`.
- Odd characters from copy and paste: zero-width spaces, non-breaking spaces
  in the middle of words, smart quotes mixed with straight ones inside one
  word.

## Strict tier (rewrite on sight)

### Inflated vocabulary

Words that sound important but say little. Three or more in one paragraph is
a blocker; one or two is a warning.

delve, tapestry, landscape, realm, navigate (for anything but travel),
leverage (as a verb), unlock, unleash, elevate, empower, harness, foster,
seamless, robust (outside engineering), pivotal, paramount, crucial,
game-changer, cutting-edge, transformative, holistic, synergy, ecosystem
(outside biology or platforms), journey (for anything but travel), deep dive,
testament to, in today's fast-paced world, ever-evolving, at the end of the
day, moving the needle.

Replace with the plain word ("use", "start", "important") or cut.

### Reveal bridges

A line that builds suspense before the point instead of making it:
"Here's the thing:", "The truth is:", "But here's what nobody tells you:",
"Let that sink in.", "Read that again.", "The result?", "The kicker?",
"Plot twist:", "Spoiler:". Cut the bridge and state the point.

### Negative parallelism

"It's not X, it's Y." / "This isn't about X. It's about Y." / "It was never
X. It was never Y. It was Z." One per post at most, and only if it carries
the post's main point. Otherwise state Y directly.

### Stacked triads

Lists of three adjectives, three nouns or three short clauses, used again and
again: "clear, concise, and compelling". One triad per post at most.

### Fragment runs

Strings of two- to four-word sentences for drama: "No meetings. No delays.
Just results." Keep at most two fragments in a row, and join the rest into a
normal sentence.

### Dash habit

Em dashes used as all-purpose punctuation. At most about one per hundred
words, and none if the voice profile says the owner doesn't use them. Use a
full stop, comma or colon instead.

### Announced sincerity

"Honestly,", "To be honest,", "Let me be real", "I'll be transparent",
"Hot take:", "Unpopular opinion:". Cut them; the line should carry its own
weight.

### Padding hedges

"It's worth noting that", "It's important to remember", "In many ways",
"arguably", "to some extent", added to sentences that don't need them. Cut.

### Neat closers

A final line that sums the post up in a slogan ("That's the real shift.",
"Simple as that.", "And that changes everything.") or a generic question
("Agree?", "Thoughts?", "What do you think?"). Replace with the specific
question or first step the post is about.

## Style tier (only on request or when the voice profile asks)

- Every paragraph the same length.
- Every sentence starting with the same word or shape.
- Opening on a rhetorical question.
- Emoji used as bullet points.
- Hashtags inside sentences rather than at the end.
- Words in capitals for emphasis.
- Sign-off lines such as "Follow for more", "Repost if this helped".
