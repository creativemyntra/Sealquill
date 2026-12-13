---
name: content-rules
description: "The owner's LinkedIn content rules as a working checklist: focus and positioning from their voice profile, the default checks every owner gets (sources for claims, blocked names, AI-signature phrasing, approval before publishing), the optional stricter switches in their profile.json (dates, quantities, em dashes, replaces-people claims), and how to rewrite a flagged line. Use before writing, reviewing or designing any public text."
---

# The owner's content rules

Three local files decide the rules. All live in the state folder and are
filled in by `/setup`:

- `voice-profile.md`: focus, pillars, positioning, voice and the hard rules in
  the owner's own words. It is the source of truth for anything a script can't
  check (tone, positioning, what to avoid saying).
- `profile.json` → `rules`: switches for the mechanical checks. The default
  checks are on for everyone; the stricter ones are off until the owner turns
  them on. Only the owner can change a switch, by typing `rule <name> on` or
  `rule <name> off` in the chat (see `docs/CONFIGURATION.md`).
- `denylist.txt`: names that must never appear (companies, clients, people,
  the owner's own project names). Always checked; no switch.

The hooks run the same checks mechanically (`scripts/lint_content.py`, word
lists in `config/rules.json`).

## Focus and positioning

Read them from the voice profile and `profile.json` (`focus`, `pillars`)
every time. The plugin has no built-in focus or audience: write for the
readers the owner named in setup, from the seat the owner described.

## Default checks, on for every owner

Post, first comment, poll, article and visual text:

- Sources: every factual claim has a source the reader can open. The writer
  lists each claim in the item's `## Claims` as
  `- <words as they appear in the text> | <link>`, and the link also goes in
  `## Sources`. The owner's own experience is written
  `- <words> | own: <what they saw>`, and the review pack asks the owner to
  confirm each one. A sentence with a digit or a claim phrase (according to,
  a survey found, announced, per cent, doubled and the rest in
  `config/rules.json` `claim_markers`) fails the check until it has a sourced
  line. A claim with no source is cut with `state_cli.py cut-unsourced <ID>`,
  never kept with a note; the cut sentences move to `## Cut claims` and the
  review pack lists them. The check can't spot every claim, so the writer and
  reviewer still read for claims without those markers and list or cut them
  (`cut-unsourced <ID> --sentence "<the sentence>"`).
- `banned_phrases`: AI-signature phrasing such as leverage, landscape,
  journey, deep dive, unlock, streamline, game changer, "it's not just X,
  it's Y", "That's the shift", "Agree?", "Thoughts?", "follow for more",
  plus the owner's `extra_banned_phrases`.
- Always: names in `denylist.txt`. Describe the owner's own builds instead
  ("a tool I built that drafts my weekly report and stops for my approval").
- Nothing is scheduled or published without the owner's typed approval of
  the exact final text (this one can't be switched off).

## Stricter switches, off until the owner turns them on

- `dates`: a specific month, weekday, year, or relative date ("last week",
  "this year"), and any digit.
- `quantities`: any quantity in digits or words (counts, durations,
  percentages, money, team sizes) and the symbols % $ € £ ₹ ×. Use bullets,
  not numbered lists or "Step 1". Write "a named approver", not "one named
  approver".
- `em_dash`: em dashes.
- `replace_people`: claims that AI replaces a team or a role.

With `dates` on, timing words with no date are fine: recently, every week,
now, soon. With `quantities` on, leave statistics out altogether; with it off
they stay, each with its source.

## Upstream defaults this overrides

The linkedin-skills bundle prefers odd-precision numbers, money hooks, time
anchors and "one number per post". When the `dates` or `quantities` switch is
on, pick hook shapes that work without a figure: contrast ("Most teams don't
have a tooling problem"), an admitted wrong assumption, "the bottleneck moved",
a direct question, a practical rule.

## Rewriting a flagged line

| Flagged | Rewrite |
| --- | --- |
| "Five checks before go-live" | "The checks I run before go-live" |
| "In May I tried..." | "Recently I tried..." |
| "Saved 3 hours a week" | "Took the weekly report off my plate" |
| "Our client's Jira" | "A delivery team's Jira" |
| "<project name>'s gates" | "the gates in a delivery framework I built" |
| "Step 1, Step 2" | bullets |
| "30% fewer defects" | drop the figure, keep the pattern you saw |

## Every post also

- Ends with a practical first step or a genuine question about the reader's
  own work.
- Follows the voice profile's formatting and the hashtag range in
  `profile.json`.
- Examples from the owner's work are de-identified unless the voice profile
  says otherwise.

With both off, a figure is fine when the item's sources back it.

When the rule check flags a word that is genuinely not a date or quantity
(a product name with a digit), the reviewer may add it to the item's
`allow:` line with a note. The owner sees every allowed word in the review
pack. The allow line never covers blocked names, em dashes or
replaces-people claims.
