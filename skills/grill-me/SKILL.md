---
name: grill-me
description: "Grill the owner with hard questions, one at a time, before they approve a week plan (Gate A) or a post (Gate B): why now, who it's for, what backs each claim, what a sceptic would say. Questions are picked by what the plan or post is missing. Answers are kept as internal notes the writers use on the next draft. Optional; never blocks a gate. Use on /grill, or when the owner asks to be challenged or grilled."
---

# Grill me

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

The owner approves faster and better when their own thinking has been
tested first. This skill asks the questions a sharp editor would ask, one at
a time, and keeps the answers so the next draft can use them.

```bash
G="$LWC/grill_cli.py"
python3 -I "$G" questions --plan 2030-01-07        # questions for a week plan
python3 -I "$G" questions --item W2030-01-07-01    # questions for one post
python3 -I "$G" save --item W2030-01-07-01 --question "..." --answer "..."
python3 -I "$G" show --item W2030-01-07-01
python3 -I "$G" status --week 2030-01-07
```

## How to grill

1. Run `questions` for the plan or item. It picks from `config/grill.json`:
   questions that point at a gap first (a claim without a source, no
   first-person example, no closing question, near the length limit, a
   pillar used recently), then general ones. It skips questions already
   answered.
2. Ask one question per message, in your own short words, quoting the line
   of the post it is about where that helps. Wait for the answer.
3. Save each answer with `save`, in the owner's words. Text inside
   `<private>...</private>` is removed.
4. Push back once if an answer is vague ("it's important") by asking for the
   specific moment or reader. Don't argue a second time; the owner decides.
5. Stop when the questions run out or the owner says stop, skip or enough.
   Then give a short summary: what the answers change, and which line of the
   post or which slot you suggest changing. Change nothing yourself; the
   owner says whether to redraft.

## Rules

- Grilling is optional. It never blocks Gate A or Gate B, and an answer is
  never an approval. Only `approve plan <monday>` and `approve <ITEM-ID>`,
  typed by the owner, approve anything.
- Answers are internal notes, not post text. A writer may use an answer in
  a redraft only after the owner asks for the redraft, and the new text goes
  through the rule check and compliance review like any other.
- Never ask for employer, client or colleague names, numbers, dates or
  quantities. If an answer contains them, don't save those parts; say so.
- An answer about the owner's own experience may also belong in the story
  bank. Offer to add it; add it only on their yes.
- In a scheduled run there is no one to answer, so don't grill there.
