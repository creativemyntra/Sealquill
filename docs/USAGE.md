# Usage

The workflow runs once a week. `/weekly-cycle` runs whichever stages are due,
in order, and stops whenever it needs you. `/lw-status` tells you where
things stand at any time.

## The weekly loop

| Stage | Agent | What it needs | What it leaves | Then |
| --- | --- | --- | --- | --- |
| Look back | `reach-analyst` | Posts out since the last review; your own analytics read in Chrome, or numbers you paste, or scraper counts | `post-log.md`, proposed `learnings.md` lines | Learnings gate |
| Watch | `release-watcher` | Official roadmaps, changelogs, event pages | `watch/upcoming.md` | |
| Scan | `trend-scout` | Primary sources, the memory digest | `weeks/<monday>/research.md` | |
| Plan | `content-strategist` | Research, watch list, learnings, memory | `plan.md` and one item per slot (`planned`) | Plan gate |
| Write | `post-writer`, `longform-writer` | Approved plan, voice profile, story bank | Item text (`drafted`) | Draft stop (optional) |
| Design | `visual-designer` | The item's visual text | Rendered visual (`designed`) | |
| Review | `compliance-reviewer` | Items and sources | Review record (`reviewed`), review pack | Text gate |
| Publish | `publisher` | Approved items | Publora schedule (`scheduled`) or hand-off (`manual`) | |

Agents never hand work over in chat. Each one writes files in the state
folder and moves items to the next status; the next agent picks up only items
at the status it expects. Before reporting done, each agent runs a hand-off
check, and a failed check stops the cycle.

### Slots

By default each week has three posting slots: an `anchor` on the week's main
trending topic, a `pillar` post, and either an `upcoming` post (when a watched
release is due soon) or another pillar post. Polls and long-form pieces
(articles, ebooks) come in occasionally. `/setup workflow` sets the count,
days and times.

## The stops

The plan, draft and learnings stops are optional; the text gate is locked
on. `/setup choices` records which plan and draft stops you want. You switch
each stop yourself by typing its line, and the health check warns when the
switches don't match what you chose.

- Plan gate. The strategist shows the plan in full and stops. Type
  `approve plan <monday>` on its own line to start drafting. Editing the plan
  afterwards voids the approval. You can switch this gate off with
  `gate plan off`.
- Draft stop. Off unless you turn it on with `gate draft on`. After the
  writers finish, the visuals and the review wait until you've read the
  drafts and typed `approve drafts <monday>`. Editing a draft afterwards
  needs a fresh approval.
- Text gate. The review pack shows each item's exact final text, first
  comment and visual. Type `approve <ITEM-ID>` for each one you accept. The
  approval stores a hash of that text; if anything changes afterwards, it's
  void and publishing is blocked until you approve again. `revoke <ITEM-ID>`
  withdraws it. This gate can't be switched off.
- Learnings gate. The reach analyst proposes Keep, Stop and Test lines; they
  become rules only when you agree. `gate learnings off` lets it write them
  directly. Voice and positioning still change only on your word.

## The results review

You start it; it never runs on a schedule in Chrome. It reads only posts that
went out since the last review (`reach_cli.py start` lists them, or says there
is nothing new and stops).

- **Chrome** (if `/setup chrome` found it ready and you chose it): with Chrome
  open and LinkedIn signed in, Claude in Chrome opens only your own analytics,
  activity list and posts, and reads impressions, reactions, comments and
  reposts. It doesn't type, fill forms or run scripts, and it stops after a
  small number of page loads. LinkedIn limits automated access to its site, so
  the review stays inside what you could do by hand.
- **Not signed in, Chrome closed or no extension:** it stops, never signs in
  for you, and asks you to paste the numbers instead.
- **Scraper** (if connected and chosen): reactions, comments and reposts, no
  impressions.

Each post gets a row in `post-log.md`, with the source and the day it was read
in the Notes column.

Approvals and settings are recorded only from lines you type yourself in the
chat. An agent can't approve anything, and text that merely quotes an
approval line doesn't count.

## The rule check

Every item an agent writes is checked right after it's saved, and again at
review and before publishing. Default rule groups:

| Group | Catches |
| --- | --- |
| `dates` | Months, weekdays, relative dates ("last week"), years |
| `quantities` | Number words, digits, percentages, currency, counts ("five checks", "one person") |
| `banned_phrases` | AI-signature phrases and engagement bait from `skills/workflow-core/config/rules.json`, plus your own |
| `em_dash` | Em dashes |
| `replace_people` | Claims that AI replaces people or teams |

Always on, whatever you switch off: your blocked names in `denylist.txt`
and the LinkedIn length limits. Hashtags outside your range get a warning.

Also always on: every claim needs a source. The writer lists each claim in
the item's `## Claims` with the link that backs it, or marks it `own:` when
it comes from your own experience. A sentence with a digit or a phrase such
as "according to", "a survey found" or "announced" fails the check until it
has a sourced line. A claim with no source is cut, not flagged: the review
pack shows each claim with its source, asks you to confirm the `own:` ones,
and lists everything that was cut.

If a word is flagged but isn't really a date or quantity (a product
version, for example), the writer can list it on the item's `allow:` line.
The review pack shows you every allowed word. Blocked names and em dashes
can't be allowed.

## Publishing

- Posts with one image go to Publora when it's connected, at the slot's time.
- Polls, articles and ebooks are handed to you with the final text and files
  to post by hand, because Publora doesn't take them.
- A carousel goes to Publora only as its slide video, when your approval
  covers that exact video. Otherwise it is handed to you as a PDF: the publish
  hook refuses any PDF.
- Without Publora, everything is handed to you.

## Visuals

The visual designer draws each visual in your brand, checks every version
and shows you the best one; with motion on it also makes a loop or a slide
video. Your final `approve <ITEM-ID>` covers the visual and the video too.
See [VISUALS.md](VISUALS.md).

## Writing help outside the weekly loop

The writing skills the agents use also work when you ask for them directly.
Everything they write is a draft; nothing is posted without the approval
gate, and comments and replies are handed to you to paste unless you make a
comment item and approve it.

| Ask for | Skill |
| --- | --- |
| A post from notes, a transcript or an idea | `post-drafting` |
| A post from your own talk, article or newsletter | `repurpose` |
| Make a draft sound like you, or check it before review | `humanizer` (rewrite or audit) |
| Refresh your voice profile, or learn from edits you made before posting | `humanizer` (profile or learn) |
| Fill your story bank, or the material for one post | `story-interview` |
| Why another post's opening works | `hook-study` (paste the post) |
| A comment on someone's post, or a reshare line | `comment-drafting` |
| Replies to comments on your post | `reply-drafting` |
| Which conversations still need you | `comment-watch` |
| Whether the right people engage | `engager-review` |
| A profile check with drafted fixes | `profile-review` (paste your profile) |
| A plan for colleagues to post in their own voices | `team-advocacy` |

## Memory

At the start of each session you get a short digest: topics planned or used
recently, what performed best, agreed learnings, what waits on you and notes
you saved. Agents search it before proposing a topic so angles aren't
repeated.

- `/memory` shows the digest.
- `/memory search agent gates` finds past items, notes, learnings, grill
  answers and skill changes, best match first. It understands word forms
  ("approved" finds "approval"), the word groups in
  `skills/workflow-core/config/search_synonyms.json` ("approval" finds "sign-off") and small
  misspellings. It is keyword search, not meaning search, so try a second
  wording before deciding something isn't there.
- `/memory note Prefer anchors on Tuesday` saves a note. Anything inside
  `<private>...</private>` is removed before saving.

Memory is a record, never a permission: nothing in it approves a post.
The digest is kept short on purpose, because it loads into every session.

## Grill me

Before you approve a plan or a post, `/grill` asks you hard questions, one
at a time: why this topic now, who it's for, what backs each claim, what a
sceptic would say. Questions that point at a gap come first (a claim with no
source, no example of your own, no closing question, a pillar you covered
recently). Stop whenever you like; grilling never blocks a stop.

- `/grill plan 2030-01-07` grills the week plan.
- `/grill W2030-01-07-01` grills one post.
- Answers are kept in `weeks/<monday>/grill/` as internal notes. The writers
  use them when you ask for a redraft, the review pack says which posts were
  grilled, and memory search finds them. They are never post text and never
  an approval.

The questions are in `skills/workflow-core/config/grill.json`; edit the wording freely.

## Skill changes from your feedback

When your feedback is about how a stage works ("the hooks run too long",
"always give me a poll option"), the agents log it with
`skill_learning.py note`. When the same change comes up on two posts, or once
if you said it applies from now on, it becomes a proposal at the weekly
review, with the feedback behind it.

- `approve skill-change <ID>` puts it into use: the line goes into
  `skill-overrides/<skill>.md`, which every agent reads before using that
  skill.
- `revoke skill-change <ID>` declines it, or takes it out later.
- The plugin's skill files never change. `content-rules` and
  `workflow-state` can't be changed this way (use your `rule` and `gate`
  lines), and a change that would remove a check, a review or an approval is
  refused.

## Token use

Each session's token use is recorded by the Stop and SubagentStop hooks from
Claude Code's own transcript: input, output, cache read and cache write
tokens, per model and per agent. `/memory usage` (or
`usage_cli.py report --week <monday>`) shows the totals, and `/lw-status`
adds a one-line summary.

To use fewer tokens, the agents that do lookup and bookkeeping run on
smaller models: `release-watcher` on Haiku; `trend-scout`, `reach-analyst`,
`design-analyst` and `publisher` on Sonnet. The agents that write or judge
your words (`content-strategist`, `post-writer`, `longform-writer`,
`visual-designer`, `compliance-reviewer`) use the model of your session. The
session digest is capped, and details come from search only when needed.

The report counts tokens, not money, and only sessions on this computer;
scheduled routines in the cloud aren't counted.

## Commands

| Command | Use |
| --- | --- |
| `/setup [section]` | First-time setup, or redo one section |
| `/weekly-cycle` | Run the stages that are due |
| `/lw-status` | What waits on you, what runs next |
| `/memory [search ... \| note ... \| show <ID> \| usage]` | Workflow memory and token use |
| `/grill [plan <monday> \| <ITEM-ID>]` | Hard questions before you approve |

Every line you can type (approvals, revokes, gates and rule switches) is in
the [README](../README.md#daily-use) and, for visuals, in
[VISUALS.md](VISUALS.md#every-line-you-can-type).
