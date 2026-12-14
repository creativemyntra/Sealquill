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
| `banned_phrases` | AI-signature phrases and engagement bait from `config/rules.json`, plus your own |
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
- `/memory search agent gates` finds past items, notes and learnings.
- `/memory note Prefer anchors on Tuesday` saves a note. Anything inside
  `<private>...</private>` is removed before saving.

Memory is a record, never a permission: nothing in it approves a post.

## Commands

| Command | Use |
| --- | --- |
| `/setup [section]` | First-time setup, or redo one section |
| `/weekly-cycle` | Run the stages that are due |
| `/lw-status` | What waits on you, what runs next |
| `/memory [search ... \| note ... \| show <ID>]` | Workflow memory |

Every line you can type (approvals, revokes, gates and rule switches) is in
the [README](../README.md#daily-use) and, for visuals, in
[VISUALS.md](VISUALS.md#every-line-you-can-type).
