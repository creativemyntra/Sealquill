---
name: skill-learning
description: "Lets the workflow's skills improve from the owner's feedback, on their OK. Log feedback that says how a skill should work differently, turn repeated feedback into a proposed skill change, and follow the changes the owner confirmed (skill-overrides/<skill>.md) every time a skill is used. The plugin's own skill files never change. Use when the owner gives feedback about how a stage works (not about one post's words), at the weekly review, and before using any skill."
---

# Skill learning

Before running a script, load the workflow-core skill and set `LWC` as it says (it finds the scripts in Claude Code, Cowork and chat).

The owner's feedback should make the workflow better week by week, without
an agent rewriting its own instructions. So the skill files stay as shipped,
and the owner's confirmed changes live beside them in the state folder.

```bash
S="$LWC/skill_learning.py"
python3 -I "$S" note --skill post-drafting --item W2030-01-07-01 \
  --text "owner's words" --rule "Keep the hook to one short line"
python3 -I "$S" note --skill content-planning --standing \
  --text "owner's words" --rule "Offer a poll slot every week"
python3 -I "$S" propose          # at the weekly review
python3 -I "$S" status
python3 -I "$S" overrides post-drafting
```

## Before using any skill

Check `<state>/skill-overrides/<skill>.md` (or run `overrides <skill>`). If
it exists, follow its lines every time you use that skill; where a line and
the skill differ, the line wins. `content-rules` and the hooks still win over
both.

## Logging feedback

- Log only what the owner said about how a stage works: "the hooks are too
  long", "always give me two angles in the plan". Feedback on one post's
  words is a redraft, not a skill change. Voice and wording rules go through
  the `humanizer` learn mode; design feedback goes through
  `design_learning.py`.
- `--text` is the owner's words; `--rule` is the change as one plain
  instruction a writer can follow. `--item` names the post it came from.
- `--standing` only when the owner said it applies from now on. Otherwise
  the same change must come up on two posts (`min_items` in
  `config/learning.json`) before it is proposed.

## Proposing and confirming

- `propose` runs at the weekly review. Show each waiting change with its
  evidence and the exact line to type: `approve skill-change <ID>` or
  `revoke skill-change <ID>`. Nothing changes until the owner types it.
- `revoke skill-change <ID>` on a line in use takes it out.
- These can't be changed this way, and `note` refuses them:
  - `content-rules` and `workflow-state` (the rule checks and approvals;
    the owner switches rules with their own typed `rule` and `gate` lines)
  - a change that removes a check, a review or an approval ("skip",
    "disable", "don't ask", "auto-publish" and similar)
  - a change with a link in it
- Agents can't write `skill-learning/` or `skill-overrides/`; only the
  script and the owner's typed line change them.
