# LinkedIn's terms and the risks you choose

Sealquill writes, checks and organises your posts on your own computer or in
your Claude chat. A few optional features touch LinkedIn or a third-party
service, and those carry risks that are yours to weigh. This page says which
ones, what Sealquill does to keep the risk small, and what stays your choice.

This page is not legal advice. Read LinkedIn's current
[User Agreement](https://www.linkedin.com/legal/user-agreement) yourself,
because it can change.

## What LinkedIn's terms say, in plain words

LinkedIn's User Agreement forbids scraping its site and using bots or other
automated ways to access it, and it names browser plugins and add-ons among
those ways. LinkedIn can restrict or close an account that breaks these rules.

## Each feature and its risk

| Feature | Default | What touches LinkedIn | Risk to your account | What Sealquill does |
| --- | --- | --- | --- | --- |
| Writing, checks, visuals, packs | On | Nothing | None | Works offline from LinkedIn |
| Posting by hand or with LinkedIn's own scheduler | On | You, in LinkedIn | None | Gives you the text, visual and steps |
| Publora scheduling | Off | Publora, through its own LinkedIn connection | Low: Publora is a third party with posting access | Schedules only the exact text you approved; checks the connection and limits first, else hands you the pack |
| Free research | On | Web search results, including public LinkedIn posts that search engines show | None from Sealquill | Reads search results, not LinkedIn's site |
| Weekly results by paste | On | Nothing | None | You paste your own numbers |
| Weekly results in Chrome | Off | Claude in Chrome reads your own analytics pages | Small: it is still a browser add-on reading LinkedIn | Opt-in with a warning; started by you, once a week, your own pages only, a cap on page loads, no typing or forms, never signs in, never from a scheduled run |
| Apify scraper | Off | An Apify actor reads LinkedIn pages | Higher: scraping breaches the terms; users of actors that sign in with their own cookie have reported their accounts being restricted | Opt-in with a warning; public-post actors with no login only; never asks for or passes your cookie; may cost Apify credits |

## The scraper rules Sealquill enforces

Where hooks run (Claude Code, and Cowork where hooks are on), the scraper
guard refuses:

- any Apify call that carries a LinkedIn session cookie (such as `li_at` or
  `JSESSIONID`), or a cookie, session or login field on a LinkedIn actor
- any LinkedIn actor run while the scraper is off in `/setup connectors`

Reading Apify's docs, an actor's details and stored results stays allowed,
and so does your use of Apify for anything that isn't LinkedIn.

In chat on the web, desktop and phone, hooks don't run. Claude follows the
same rules as instructions there, but nothing hard-locks them, so keep the
scraper off if you use Sealquill only in chat.

## If you want no risk at all

Choose these in setup: in `/setup connectors`, no scheduler and no scraper;
in `/setup chrome`, paste for the weekly numbers.

You then post by hand or with LinkedIn's own scheduler, research uses free
web search, and you paste your weekly numbers. Every Sealquill feature still
works; only the deeper LinkedIn scan and the automatic results read are gone.

## Turning a feature off later

- Scraper: run `/setup connectors` and choose no scraper.
- Chrome results: run `/setup chrome` and choose paste.
- Publora: run `/setup connectors` and choose no scheduler; approved posts
  then get ready-to-post packs.
