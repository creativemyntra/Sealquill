---
name: engager-review
description: "Look at who reacted to and commented on the owner's own LinkedIn posts and group them against the audience the owner says they want to reach. Use in the weekly results review when the owner wants to know whether posts reach the right people."
---

# Engager review

Reach only matters if it is the right people. This skill compares who engaged
with the audience the owner names.

## Limits

- **Only the owner's own posts.** Don't collect engagers from other people's
  posts.
- **The owner defines the audience.** Ask for it in one line (roles,
  seniority, industries) if `voice-profile.md` doesn't state it. Never guess
  it.
- **Public details only:** name, headline and the post they engaged with, as
  LinkedIn shows them. Nothing about them goes into memory; the summary does.

## Getting the data

- The owner pastes the list of reactions and comments, or exports it.
- The scraper, if switched on at setup, can read engagers on the owner's own
  posts. Say before running it that it may use the owner's scraper credits.
  Follow the scraper rule in the workflow-core skill (no login cookie, ever).
- The results review through Claude in Chrome, if set up, reads the owner's
  own analytics in their signed-in browser.

## Steps

1. Group engagers by headline into the owner's audience groups, plus "other".
   Mark a headline you can't place as "unclear" rather than forcing it.
2. For each post, give the share of engagers in the target audience in words
   ("most", "about half", "few") unless the owner's rules allow numbers.
3. Note which topics and structures drew the target audience. Add a line to
   `learnings.md` only when the same pattern shows on more than one post.
4. List a few people in the target audience who comment often, by name as
   shown, if the owner wants to follow up. The owner decides what to do.

## Never

- Build a list for private messages unless the owner has defined the audience
  and asks for it.
- Infer anything sensitive about a person from their headline or comments.
