---
name: comment-watch
description: "Track the comments the owner left on other people's posts and the threads under the owner's own posts, and say which ones need an answer now. Use in the weekly results review, or when the owner asks what conversations are waiting."
---

# Comment watch

Conversations go cold fast. This skill tells the owner which ones are still
worth answering and hands those to `reply-drafting`.

## What it reads

- `post-log.md` for the owner's posts and any comments they logged.
- Comment text the owner pastes, or the scraper's read of the owner's own
  posts if one is switched on.
- Nothing else. It doesn't watch other people's profiles.

## Sorting

Sort each thread by how much it is worth answering now:

- **Hot:** a direct question to the owner, or the post's author replied to
  the owner's comment, and nobody has answered yet. Answer today.
- **Warm:** an open discussion the owner can add to, still getting new
  replies.
- **Cool:** answered, or no new activity for a while. Nothing to do.
- **Closed:** spam, abuse or a finished exchange. Ignore.

How fast threads cool depends on the owner's audience; use what
`learnings.md` has recorded rather than a fixed rule, and say what you used.

## Output

A short table for the owner:

| Thread | Who | Status | Why | Next step |

Then hand every hot thread, and warm ones the owner picks, to
`reply-drafting`.

## Never

- Suggest messaging someone privately before the owner has replied in public.
- Record commenters' details beyond their name as shown and the thread link.
