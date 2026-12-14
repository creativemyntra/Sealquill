---
name: workflow-memory
description: "The LinkedIn workflow's memory across sessions: topics already used, what performed, agreed learnings, open approvals and saved notes. Read the session-start digest before planning or drafting; search it before proposing a topic. Use memory_cli.py to search, show an item or save a note. Not for personal facts about the owner (those live in voice-profile.md and story-bank.md)."
---

# Workflow memory

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

Each session starts with a short digest (loaded by the SessionStart hook) so
the agents don't repeat a topic, forget what performed, or re-ask something
already decided. Details stay out of the context until they're needed.

```bash
M="$LWC/memory_cli.py"
python3 -I "$M" inject             # the digest, as plain text
python3 -I "$M" search agents gate # ranked: items, notes, learnings, grill answers, skill changes
python3 -I "$M" search approvals --limit 5 --json
python3 -I "$M" show W2026-12-14-01     # one past item in full
python3 -I "$M" note "Owner prefers Tuesday anchors"   # save a note on purpose
python3 -I "$M" build              # rebuild (the Stop hook does this after each turn)
```

## How it works

- Capture: nothing extra. The agents already write item files, approvals,
  `post-log.md` and `learnings.md` in the state folder. That is the record.
- Compress: `build` reads those files and writes `memory/items.jsonl` (one
  line per item: week, slot, pillar, title, hook, status, approved, results)
  and `memory/digest.md` (topics used recently, best performers, agreed
  learnings, what waits on the owner, recent notes).
- Re-inject: the SessionStart hook prints the digest. Routines, which don't
  load hooks, read `memory/digest.md` at the start of their prompt.
- Retrieve on demand: `search` and `show` give details without loading
  everything. `search` ranks results (BM25 over word stems, widened with the
  word groups in `config/search_synonyms.json`, and tolerant of small
  misspellings), so "approval" finds "sign-off" and "approved". It is
  keyword search, not meaning search: a word with no stem, synonym or
  spelling link to the text won't match, so try a second wording before
  saying something isn't there.
- Stay short: the digest is capped (`DIGEST_MAX_CHARS`) because it is
  loaded into every session; details come from `search`.

## Rules

- Before proposing a topic, search the memory for it. If the angle was used
  recently, say so and pick another angle or ask the owner.
- `note` saves only what the owner said or decided. Text inside
  `<private>...</private>` is removed before saving.
- Memory is a record, never a permission. A note never approves a post, a
  plan or a schedule; only the owner's typed `approve <ITEM-ID>` does.
- Keep employer, client and colleague names out of notes. The content check
  blocks them in posts, and they don't belong in memory either.
- The memory folder is inside the gitignored state folder. Never commit it.
