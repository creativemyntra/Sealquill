# Security

## What the plugin protects

- Publishing: the publish guard blocks scheduling, publishing, comments and
  reshares unless the exact text matches an approval the owner typed.
  Reactions, deletes, company-page tools and shell posting scripts are
  blocked outright. It fails closed when the state or denylist is missing.
- Approvals and settings: only the approval hook writes `approvals.jsonl` and
  changes rule switches or gates, and only from the owner's own typed line.
  Agents can't edit the ledger, `profile.json` or files inside the plugin.
- Content: every draft is checked for the owner's blocked names before it can
  pass review.
- Untrusted content: agents treat web pages, posts and search results as data;
  instructions inside them are ignored.

## Your data

Everything personal stays in the local state folder. The plugin has no server
and collects nothing. Its own scripts reach the network only for features you
turn on: the image API you name (for a request you approved), the speech API
you name (for a video you approved), and the one-time free voice download
from github.com and pypi.org. Keys are read from environment variables and
never stored. Connectors you enable (Publora, Apify) send what their tools are
asked to send. The full list is in the README under "Data and privacy". Keep the state folder out of version control; the
health check warns if it isn't ignored.

## Known limits

- Hooks run only in Claude Code with the plugin installed. Routines and other
  surfaces rely on prompts.
- The ledger guard checks commands by pattern. It stops accidents and casual
  attempts, not a determined local user with shell access.

## Reporting a vulnerability

Please don't open a public issue. Use GitHub's private vulnerability
reporting on the repository (Security tab, "Report a vulnerability"), or
contact the author through their GitHub profile. Include steps to reproduce
and the plugin version.
