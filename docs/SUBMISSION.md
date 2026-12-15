# Submitting to the Claude plugin directory

How to submit Sealquill to Anthropic's plugin directory, what the repository
already meets, and what only the owner can do. Anthropic's own pages are the
reference: "Plugin pre-submission checklist" and "Submit a plugin" in the
Claude docs. Check them again before submitting, as the rules can change.

## What the repository already meets

`python3 .github/scripts/check_repo.py` checks these on every pull request:

- A README of more than 40 words outside code blocks, saying what the plugin
  does, how to use it, and what data it sends ("Data and privacy").
- A `LICENSE` file (MIT) and a `license` field in `plugin.json`.
- Shipped files: 512 or fewer, each under 5 MiB, text under 256 KiB, only
  text, images and fonts, names that are safe on every operating system, no
  `.DS_Store` or similar, no `bin/` folder (it stops claude.ai and Cowork from
  installing a plugin).
- Hook commands written from `${CLAUDE_PLUGIN_ROOT}`.
- One version number in `plugin.json`, the marketplace, the README, the guide
  and the changelog.
- `claude plugin validate .` passes.

`plugin.json` also carries the listing fields: `icon`, `documentationUrl`,
`supportUrl`, and `network.hosts` for the free voice download (github.com,
objects.githubusercontent.com, release-assets.githubusercontent.com,
pypi.org, files.pythonhosted.org). The image and speech APIs are left out of
`network.hosts` because each owner names their own.

## Steps (owner only)

1. Make sure your GitHub account is connected to Claude and can push to
   `creativemyntra/sealquill`.
2. While the repository is private: install the Claude GitHub App on it
   (github.com/apps/claude, choose the repository), and agree to upload the
   source for scanning when the portal asks. Without both, Validate shows
   "Couldn't find that repository, branch, tag, or commit". This is the most
   likely cause of the earlier failed validation.
3. In the submission portal choose Submit new, then Plugin bundle.
4. Repository: `creativemyntra/sealquill`. Plugin path: leave empty (the
   plugin is at the repository root). Branch: `master`.
5. Press Validate. If it fails, copy the exact message into a GitHub issue.
6. Fill in the data-handling answers (drafts below), then submit.
7. Before the listing goes live, the repository has to be public. Making it
   public is the owner's decision and step.

## Draft data-handling answers

Edit these to match your own words before submitting.

- **What data does the plugin access?** The user's own LinkedIn drafts,
  settings, brand references and approvals in a local folder on their
  computer. Optionally the user's own post analytics, read on screen in their
  signed-in Chrome when they start a review.
- **Does it send data anywhere?** Not by itself. Optional features send data
  only after the user turns them on: post text and media to Publora through
  its connector, requests to Apify through its connector, picture prompts to
  an image API the user names, narration text to a speech API the user names,
  and a one-time download of a free voice model from GitHub and PyPI.
- **Credentials:** API keys for the image and speech APIs are read from an
  environment variable the user names. The plugin never asks for, stores,
  logs or prints a key.
- **Does it act on the user's behalf?** It can schedule a LinkedIn post
  through Publora only after the user types `approve <ITEM-ID>` for that exact
  content. Hooks enforce this; scheduled runs never publish.

## What a reviewer may look at

These are expected and documented, not defects:

- Scripts read an API key from the user's environment and send it to the API
  the user named (images and voice). The directory may hold a plugin that
  does this for a human review. Moving the keys to `userConfig` with
  `sensitive: true` would not reach the scripts, which run through the Bash
  tool, so environment variables stay.
- Hooks run Python (`python3 -I`) from the plugin folder.
- The plugin drives a third-party scheduler (Publora) and optionally a
  scraper (Apify). Setup warns the user before they turn on the scraper or
  Chrome review, because LinkedIn restricts automated access to its site.
