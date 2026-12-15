# Distribution: GitHub marketplace, Claude plugin directory on hold

Sealquill ships through GitHub. A listing in Anthropic's Claude plugin
directory is on hold. This page explains why, which installs work today, and
what would have to change before a directory submission.

## How Sealquill ships today

Install from GitHub in Claude Code or Cowork, as [INSTALL.md](INSTALL.md)
describes. The plugin's own repository is a marketplace:

```text
/plugin marketplace add creativemyntra/sealquill
/plugin install sealquill@sealquill
```

The `creativemyntra` marketplace (`sealquill@creativemyntra`) lists the same
plugin. Use one route, not both. In the Claude desktop and web apps you can
upload the zip that `.github/scripts/build_zip.py` builds (Customize >
Plugins > Add > Upload plugin). Users get an update when the version number
is raised.

## Why the directory is on hold

The directory's validation (December 2026) accepts the following only from
organizations that Anthropic marks as Verified:

- hooks of any type, including Sealquill's command hooks;
- scripts and programs, including every Python file under `skills/`;
- font files;
- code that downloads other code (the free voice model);
- `plugin.json` fields outside the directory's allowed lists.

Sealquill's approval gate, content checks, picture and voice guards, workflow
memory, visual engine and voiceover all depend on hooks and Python scripts.
Without them the approval gate would be only an instruction to Claude, not an
enforced check, so a directory listing would not deliver the plugin as
designed.

When this page was written, Anthropic's published pages did not describe how
an organization becomes Verified, and the developer portal had no step to
apply for it. Check the portal and Anthropic's "Plugin pre-submission
checklist" again before planning a submission, as the rules can change.

## Before any future directory submission

None of these is needed for the GitHub marketplace.

1. **Verified status:** confirm how the owning organization can become
   Verified, or decide to ship a separate skills-only edition without hooks,
   scripts or fonts, submitted from a subfolder with its own `plugin.json`.
2. **Credentials:** the directory asks for API keys through a `userConfig`
   option with `sensitive: true`, not from an environment variable. The image
   and speech scripts currently read a variable named at setup.
3. **Public repository:** a listing can go live only once the repository is
   public. While it is private, the portal needs the Claude GitHub App on the
   repository and the owner's consent to upload the source for scanning.
4. **Data-handling answers:** the portal asks what the plugin reads, sends and
   keeps. The README's "Data and privacy" section is the starting point.

## What the repository checks on every pull request

`python3 .github/scripts/check_repo.py` checks the README length, the licence,
file names and sizes, hook commands written from `${CLAUDE_PLUGIN_ROOT}`, one
version number across the manifest, marketplace, README, guide and changelog,
and that every script call in the docs matches the script's own commands.
`claude plugin validate .` must pass. These checks keep the plugin installable
from GitHub. They don't make it pass the directory's rules for organizations
that aren't Verified.
