# Usage

The workflow runs once a week. `/weekly-cycle` runs whichever stages are due,
in order, and stops whenever it needs you. `/lw-status` tells you where
things stand at any time.

## The weekly loop

| Stage | Agent | What it needs | What it leaves | Then |
| --- | --- | --- | --- | --- |
| Look back | `reach-analyst` | Published items; results from Apify or pasted by you | `post-log.md`, proposed `learnings.md` lines | Learnings gate |
| Watch | `release-watcher` | Official roadmaps, changelogs, event pages | `watch/upcoming.md` | |
| Scan | `trend-scout` | Primary sources, the memory digest | `weeks/<monday>/research.md` | |
| Plan | `content-strategist` | Research, watch list, learnings, memory | `plan.md` and one item per slot (`planned`) | Plan gate |
| Write | `post-writer`, `longform-writer` | Approved plan, voice profile, story bank | Item text (`drafted`) | |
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

## The three gates

- Plan gate. The strategist shows the plan in full and stops. Type
  `approve plan <monday>` on its own line to start drafting. Editing the plan
  afterwards voids the approval. You can switch this gate off with
  `gate plan off`.
- Text gate. The review pack shows each item's exact final text, first
  comment and visual. Type `approve <ITEM-ID>` for each one you accept. The
  approval stores a hash of that text; if anything changes afterwards, it's
  void and publishing is blocked until you approve again. `revoke <ITEM-ID>`
  withdraws it. This gate can't be switched off.
- Learnings gate. The reach analyst proposes Keep, Stop and Test lines; they
  become rules only when you agree. `gate learnings off` lets it write them
  directly. Voice and positioning still change only on your word.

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
- Polls, articles, carousels and ebooks are handed to you with the final text
  and files to post by hand, because Publora doesn't take them.
- Without Publora, everything is handed to you.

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
