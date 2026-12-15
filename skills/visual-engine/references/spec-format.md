# Spec format

A spec is one JSON file. `render.py` turns it into PNG pages, a PDF when there is more than one page, a 360 px contact sheet and a QA report.

```json
{
  "slug": "share-check-carousel",
  "series": {"header_left": "FIELD NOTES", "header_right": "SHARE CHECK",
             "footer_left": "YOUR NAME", "footer_right": "SHARE CHECK"},
  "dark": false,
  "pages": [ {"layout": "...", ...}, ... ]
}
```

Text rules for every field:
- Wrap one phrase in `*asterisks*` to set it in the brand's `display_italic` font. One phrase per headline at most.
- Use `\n` only to force a headline break; the engine already balances lines and avoids a single word alone on the last line.
- Words come from the approved post. The owner's rule switches and blocked names are checked on every field.
- `header_left` and `footer_left` default to the brand's `header` and `author`; leave them out to use the brand.
- `dark` (top level or per page) asks for the dark version of a page. When the brand's own page is already dark, it changes nothing.
- `allow_words` (top level, optional): words the content check should let through. Use it only when the owner has approved the wording.

## How-to graphics (`"howto"`, optional)

```json
"howto": {"trigger": "Monday morning", "tools": ["Claude Code", "Publora"],
          "steps": ["Agent reads the plan", "Agent drafts the posts"],
          "approval": "You approve each post", "output": "Posts queued in Publora"}
```

For a post that explains a setup, a workflow or how to do something. With `--item`, the item's `## How-to` section is used instead. The QA fails the visual unless every tool, the trigger, each step, the approval and the output appear in its words; steps carry no numbers. More than five steps, four tools or nine labels in all need more than one page. `"explains": "setup"` (or `"how-to"`, `"workflow"`) without a plan fails.

## Versions (`"variants"`, optional)

```json
"variants": [
  {"name": "funnel", "pages": [{"scene": {"type": "filter", "top_label": "Drafts", "bottom_label": "Signed"}}]},
  {"name": "dark", "dark": true}
]
```

The spec itself is the first version (`version_name`, default `a`). Each variant replaces any top-level key it names, and its `pages` list merges into the pages by position (`{}` leaves a page as it is). Names must differ. `render.py` draws and checks every version, shows the best and keeps the rest for "show another" (`--show-another`, `--version NAME`). `<slug>-check.json` records each version's layouts and scenes and, with `chosen_by_owner`, whether the owner picked a version other than the best; the design learning reads that once the item is approved.

## Single post image layouts (1080 x 1350)

| Layout | Keys | Use |
| --- | --- | --- |
| `metaphor` | `kicker`, `headline`, `headline_size` (80), `scene`, `takeaway` | One picture carries the idea; one line of takeaway under it |
| `flow` | same as `metaphor` | Same frame, used for process scenes such as `compare` |
| `steps` | `kicker`, `headline`, `steps` ([icon, title, note] x 3 to 5), `closing`, `stamp` ([line1, line2]) | Explainer or infographic: one icon tile per step |

## Carousel layouts (1080 x 1350 per page, 9 pages at most)

| Layout | Keys |
| --- | --- |
| `cover` | `kicker`, `headline`, `headline_size` (128), `strip` ([icon, LABEL] x 3), `sub` |
| `scene` | `tag`, `title`, `title_size` (80), `scene`, `body` |
| `point` | `tag`, `progress` ([index, total]), `icon`, `tint` (0 to 4), `accent` (true on the one accent page), `title`, `title_size` (100), `body` |
| `summary` | `tag`, `title`, `items` ([icon, label] x 3 to 6), `tip`, `tip_label` |
| `close` | `tag`, `question`, `size` (92), `icon` (chat), `prompt`, `stamp` (the brand stamp unless given as [line1, line2], or `false` for none), `dark` (true by default) |

## Ebook layouts (1240 x 1754, A4 ratio)

| Layout | Keys |
| --- | --- |
| `ebook_cover` | `series`, `edition`, `title`, `title_size` (150), `subtitle`, `illustration` (icons, 3 or 4), `author`, `tag` |
| `ebook_toc` | `running`, `title`, `entries` ([icon, title, one-line note] x 3 to 6) |
| `ebook_chapter` | `part`, `running`, `icon`, `title`, `paragraphs`, `callout` ({icon, label, text}), `pull_quote` |

## Scenes (`"scene": {"type": ...}`)

| Type | Keys | Picture |
| --- | --- | --- |
| `road` | `steps` ([icon, label] x 2 to 6), `start` ([icon, LABEL], default report DRAFT), `end` (default person READER), `stamp_text` (default the brand stamp; `false` for none), `label_size` | Serpentine road from the start to the end with one checkpoint per step and the stamp before the end |
| `inspect` | `flaw_label`, `lines` | A document with one wrong line under a magnifier and a leader line to the label |
| `compare` | `left_title`, `right_title`, `left`, `right` ([icon, label] x 2 to 4 each) | Two lanes: the risky route and the checked route |
| `filter` | `top_label`, `bottom_label` | Many AI outputs pour into a funnel; one signed item comes out |
| `strip` | `items` ([icon, LABEL]), `size`, `label_size`, `accent_last` | A left-to-right chain of icons with arrows |
| `agent_loop` | `stages` ([icon, label] x 3 to 6), `center` ([icon, LABEL], default agent AGENT), `accent_last` (true), `label_size` | An agent core with its stages on an orbit and arrows round the loop; the last stage (usually a person approving) in the accent |
| `orchestrate` | `agents` ([icon, label] x 2 to 4), `lead` ([icon, LABEL], default orchestrator LEAD AGENT), `end` ([icon, LABEL], default approve A PERSON SIGNS OFF) | A lead agent hands work to helper agents, and their work meets at a person who signs off |
| `pipeline` | `stages` ([icon, label] x 2 to 5), `end` ([icon, LABEL], default approve APPROVED BY A PERSON) | A vertical line of agent stages with work passing between them, ending at a sign-off |
| `dashboard` | `agents` ([icon, label, status] x 2 to 6; status `ok`, `busy` or `flag`), `title` (AGENTS) | A control panel of agent cards; the first `flag` card (NEEDS A PERSON) takes the accent |
| `agent_hub` | `nodes` ([icon, label] x 3 to 6), `core` ([icon, LABEL], default agent AGENT), `stamp_text` (default the brand stamp; `false` for none), `label_size` | An AI agent at the centre wired to the checks or tools around it, with a glow and data moving along the links. Best with `"dark": true` at the top of the spec |

## Pictures (`"picture": {...}` on `metaphor`, `flow`, `scene` and `point` pages)

| Key | Meaning |
| --- | --- |
| `file` | A PNG, JPEG or WebP file; a relative path is read from the spec's folder |
| `fit` | `cover` (default, crops to fill) or `contain` (letterboxes on the page colour) |
| `box` | `scene` (default, the picture box) or `full` (behind the whole page, under a scrim so the text stays readable) |
| `radius` | Corner radius in px (24) |
| `provenance` | Where the picture came from, copied into the QA report (default `{"source": "owner file"}`) |

A page may have a picture, a scene, or both (the scene is drawn over the picture). The picture must hold no words; all words are drawn by code.

## House icons

`source`, `assumption`, `missing`, `risk`, `signoff`, `magnifier`, `ai_output`, `person`, `team`, `gate`, `client`, `leader`, `checklist`, `stack`, `chat`, `clock`, `lock`, `eye`, `flag`, `handoff`, `code`, `report`, and for agent posts `agent`, `orchestrator`, `tool`, `memory`, `loop`, `plan`, `spark`, `plug`, `approve`.

All are drawn in `scripts/icons.py` on a 64-unit grid: ink line art, one stroke weight, round caps, a soft tint shape behind. Add new icons there in the same style; never import downloaded icon sets.

Tints rotate through the brand's five `tints` (`tint` 0 to 4). They are fills behind pictures only, never text colours.
