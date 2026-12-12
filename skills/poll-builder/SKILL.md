---
name: poll-builder
description: "Write a LinkedIn poll for the owner: intro post, question and options that respect their rules, and a follow-up post planned from the result. Polls go out by hand (Publora can't post polls). Not for normal text posts (use linkedin-post-writer)."
---

# Poll builder

A poll earns comments from readers who wouldn't write a post reply, and its result
becomes material for a follow-up post.

## Before you start

Read `content-rules` and the item file. The poll must sit in a lead pillar.

## Shape

- `## Post`: a short intro in their voice that says why the question matters
  to delivery, ending with "Vote, then tell me in the comments why."
- `## Poll question`: one plain question about the reader's own practice,
  140 characters at most.
- `## Poll options`: between two and four options, one per line, each 30
  characters at most. Options cover the real spread, with no joke option and
  no "Other" unless the comments are meant to carry it.
- No numbers in options either ("Every sprint", not "Weekly x1").

Good questions ask what readers do, not what they think of a tool: "Where does
your team's AI output get checked before a stakeholder sees it?"

## Publishing and follow-up

- `channel: manual`. After approval the publisher gives the owner the exact text
  to paste into LinkedIn's poll composer.
- Add a `## Notes` line with the follow-up idea: what each likely result
  would let them say next. The reach analyst records the result in words
  ("most voters picked the review step"), never as percentages in a post.
