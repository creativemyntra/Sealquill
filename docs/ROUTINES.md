# Optional routines

Routines are scheduled runs you set up in your Claude app. They don't load
plugins, so the hooks can't run there: the prompts below carry the rules
instead, and no routine ever schedules or publishes. Approval and publishing
happen in a Claude Code session with this plugin, where the hooks apply.

Routines also may not be able to open your local state folder. Keep a copy
of it somewhere the routine can read and write (for example your project's
memory), using the same file names, and copy changes back before approving
or publishing.

Replace `<STATE>` with that location.

Scheduled runs stop at drafts. If a scheduled run can use the plugin's
scripts, set `LINKEDIN_RUN_MODE=scheduled` for it: the state tool and the
publish guard then refuse to schedule, hand over or mark anything published.
When you review a scheduled run's drafts later in a session with the plugin,
the checks run again before your approval is recorded.

## reach-review (weekly, before planning)

```text
Read <STATE>/memory/digest.md, <STATE>/post-log.md and <STATE>/learnings.md.
For items published last week, pull reactions, comments and reposts from the
LinkedIn profile posts connector if available (never Chrome: the Chrome read
is started by the owner in a live session). Update post-log.md. Propose
Keep, Stop and Test lines in learnings.md marked "proposed". Don't change
voice rules or positioning. Report what worked, what missed and one test for
next week. Don't post, schedule or comment anywhere.
```

## weekly-plan (weekly)

```text
Read <STATE>/voice-profile.md, <STATE>/learnings.md, <STATE>/memory/digest.md
and <STATE>/watch/upcoming.md. Find this week's main trending topic in the
owner's focus from primary sources, and anything due soon on the watch list.
Use web search for the web and for public LinkedIn posts
(site:linkedin.com/posts). Use the scraper only if the profile turns deep
research on; if it fails, finish on the free results and say it was skipped
and why. List every source with its kind, link and the date checked.
Write weeks/<monday>/research.md and weeks/<monday>/plan.md: an anchor slot,
pillar slots and an upcoming slot if one is due, each with angle, hook,
outline, close and visual idea. Don't repeat an angle listed in the digest.
Follow the content rules in voice-profile.md. Show the whole plan and stop:
the owner approves it by typing "approve plan <monday>". Don't draft posts.
```

## draft-batch (weekly, approved plans only)

```text
Continue only if the owner has approved this week's plan. Read
<STATE>/voice-profile.md, <STATE>/story-bank.md and the plan. Draft each
slot's post, first comment and visual text. Check every line against the
rules in voice-profile.md and the names in denylist.txt; rewrite anything
flagged. Show each item's full final text in the chat and stop: the owner
approves each one by typing "approve <ITEM-ID>" in a Claude Code session with
the plugin. Don't schedule or publish anything.
```

`/setup routines` records which of these you chose. Creating the routine in
your Claude app is a separate step you confirm there.
