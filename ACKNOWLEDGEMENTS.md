# Acknowledgements

This plugin is original work by Amar Singh, released under the MIT licence.
It copies no code, prompts or templates from the projects below. They are
credited because the plugin took ideas from them or calls them.

## Built on

| Project | Licence | How it's used here |
| --- | --- | --- |
| [linkedin-skills](https://github.com/sergebulaev/linkedin-skills) by Serge Bulaev | MIT | The idea of a voice profile, a story bank and a set of LinkedIn writing tasks (drafting, humanizing, planning, interviewing, comments, replies, profile and advocacy). This plugin's writing skills and templates are written fresh for its own state folder, rules and approval gate. This repository began as a fork of linkedin-skills, so its history holds that project's files; its notice is below. |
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

### linkedin-skills (repository history)

```text
MIT License

Copyright (c) 2026 Sergey Bulaev

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Names

LinkedIn is a trademark of LinkedIn Corporation. This plugin isn't made by,
endorsed by or connected with LinkedIn; the name only says which network the
posts are for.
