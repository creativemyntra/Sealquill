# Acknowledgements

This plugin is original work by Amar Singh, released under the MIT licence.
It copies no code, prompts or templates from the projects below. They are
credited because the plugin works alongside them, bundles them, or took
ideas from them.

## Built on

| Project | Licence | How it's used here |
| --- | --- | --- |
| [linkedin-skills](https://github.com/sergebulaev/linkedin-skills) by Serge Bulaev | MIT | Required companion plugin, installed separately from the same marketplace. The plugin calls these of its skills by name: `linkedin-post-writer` (post writer, longform and poll skills), `linkedin-humanizer` (post writer and compliance reviewer), `linkedin-content-planner` (content strategist) and `linkedin-interviewer` (setup interview). The ideas of a voice profile and a story bank come from it; this plugin's templates are written fresh. This repository is a fork of linkedin-skills and carries its files at the root, under its own MIT notice in the root `LICENSE`. |
| [claude-mem](https://github.com/thedotmack/claude-mem) by Alex Newman | Apache-2.0 | Inspiration for the workflow memory: capture, compress, re-inject at session start, details on demand, and `<private>` tags. Written from scratch as plain files and hooks; no code, prompts or schema reused. |
| [Claude Code](https://docs.claude.com/en/docs/claude-code) plugins, hooks and skills by Anthropic | Product documentation | Plugin layout, hook events and skill format follow the documented conventions. |

## Downloaded at your request, not bundled

| Project | Licence | Use |
| --- | --- | --- |
| [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) and the Kokoro-82M voice model | MIT (code), Apache 2.0 (model weights) | The free voiceover. `/setup narration --install` downloads it into your own state folder; nothing ships in the plugin. |
| [CairoSVG](https://cairosvg.org/), [Pillow](https://python-pillow.org/), [FFmpeg](https://ffmpeg.org/) | LGPL-3.0, MIT-CMU, LGPL/GPL | Installed by you with pip or your system's package manager. The plugin calls them; it doesn't include them. |

## Third-party notices

The visual engine bundles open-licence fonts in
`skills/visual-engine/assets/fonts/`, each with its full licence file beside
it. Sources and versions are listed in `skills/visual-engine/SOURCES.md`.

| Font | Copyright | Licence |
| --- | --- | --- |
| Inter (Regular, Medium, SemiBold) | Copyright 2020 The Inter Project Authors | SIL Open Font License 1.1 (`inter-OFL.txt`) |
| IBM Plex Mono Medium | Copyright 2017 IBM Corp., Reserved Font Name "Plex" | SIL Open Font License 1.1 (`ibmplexmono-OFL.txt`) |
| Source Serif 4 (Semibold, Semibold Italic) | Copyright 2014-2023 Adobe, Reserved Font Name "Source" | SIL Open Font License 1.1 (`sourceserif4-OFL.txt`) |

The OFL lets these fonts be bundled and redistributed with software as long
as the licence files stay with them and the fonts aren't sold on their own.

The icons, scenes, sample visuals and the plugin icon are drawn in code by
this plugin.

## Names

LinkedIn is a trademark of LinkedIn Corporation. This plugin isn't made by,
endorsed by or connected with LinkedIn; the name only says which network the
posts are for.
