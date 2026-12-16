#!/usr/bin/env python3
"""Workflow state commands the agents call between stages.

    state_cli.py init
    state_cli.py new-item --week MONDAY --type post --slot anchor --pillar PILLAR --title "..." [--kind story]
    state_cli.py set-status ITEM-ID STATUS [--publora-id ID]
    state_cli.py set-video ITEM-ID FILE.mp4 | --clear   attach a checked slide video or loop
    state_cli.py link-draft ITEM-ID POST-GROUP-ID      tie an approved item to its Publora draft
    state_cli.py list [--week MONDAY] [--status STATUS]
    state_cli.py check STAGE [--week MONDAY]     handoff check for a stage
    state_cli.py review-pack --week MONDAY      Gate B pack the owner reads
    state_cli.py write-review ITEM-ID --verdict pass|fail [--note "..."]
    state_cli.py cut-unsourced ITEM-ID [--sentence "..."]   cut claims with no source
    state_cli.py summary [--hook]               what waits at each gate
    state_cli.py guard-check                    exit 0 only where the hooks run (scheduling allowed)

Agents never set "approved": only the owner's typed "approve <ITEM-ID>" does,
through the approval hook. "scheduled" needs an active approval.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import design_learning  # noqa: E402
import lint_content  # noqa: E402
import post_calendar  # noqa: E402
import voice  # noqa: E402
import wf_state  # noqa: E402

ITEM_TEMPLATE = {
    "post": ["Post", "First comment", "Visual text", "Visual spec", "Alt text", "Claims", "Sources", "Notes"],
    "poll": ["Post", "Poll question", "Poll options", "Claims", "Sources", "Notes"],
    "article": ["Post", "Article", "Claims", "Sources", "Notes"],
    "carousel": ["Post", "Visual text", "Visual spec", "Alt text", "Claims", "Sources", "Notes"],
    "ebook": ["Post", "Ebook", "Visual spec", "Alt text", "Claims", "Sources", "Notes"],
    "comment": ["Comment", "Target", "Claims", "Sources", "Notes"],
}

# What each stage must leave behind before the next one starts.
STAGE_OUTPUTS = {
    "trend-scout": ["weeks/{week}/research.md"],
    "release-watcher": ["watch/upcoming.md"],
    "content-strategist": ["weeks/{week}/plan.md"],
}
STAGE_ITEM_STATUS = {
    "post-writer": ("plan-approved", "drafted"),
    "longform-writer": ("plan-approved", "drafted"),
    "visual-designer": ("drafted", "designed"),
    "compliance-reviewer": ("designed", "reviewed"),
    "publisher": ("approved", "scheduled"),
}
RESEARCH_HEADINGS = ["## Research run", "## Anchor", "## Candidates", "## Sources checked"]
SOURCE_KINDS = {"primary", "web", "linkedin", "scraper"}
PLAN_HEADINGS = ["## Anchor post", "## Slots", "## Upcoming watch"]


def _section(text: str, heading: str) -> str:
    """The lines under a '## ' heading, up to the next '## ' heading."""
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == heading
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def _run_line(run: str, label: str) -> str | None:
    for line in run.splitlines():
        body = line.strip().lstrip("-* ").strip()
        if body.lower().startswith(label.lower() + ":"):
            return body.split(":", 1)[1].strip()
    return None


def research_sources(text: str) -> list[dict]:
    """Rows of the Sources checked table: source, kind, link, checked."""
    rows = []
    for line in _section(text, "## Sources checked").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|") or len(cells) < 4:
            continue
        if cells[0].lower() == "source" or set(cells[0]) <= set("-: "):
            continue
        rows.append({"source": cells[0], "kind": cells[1].lower(), "link": cells[2], "checked": cells[3]})
    return rows


def research_problems(text: str, profile: dict) -> list[str]:
    """R6 and R7: free sources by default, the scraper only as an extra, never silent."""
    problems = []
    run = _section(text, "## Research run")
    rows = research_sources(text)
    if not rows:
        return problems + ["research.md lists no sources in the 'Sources checked' table"]
    for row in rows:
        name = row["source"] or "a source"
        if row["kind"] not in SOURCE_KINDS:
            problems.append(f"source '{name}' has kind '{row['kind']}' (use primary, web, linkedin or scraper)")
        if not row["link"].startswith(("https://", "http://")):
            problems.append(f"source '{name}' has no link")
        try:
            dt.date.fromisoformat(row["checked"])
        except ValueError:
            problems.append(f"source '{name}' has no date checked (YYYY-MM-DD)")
    kinds = [r["kind"] for r in rows]
    if not any(k in ("primary", "web") for k in kinds):
        problems.append("no web sources: every run searches the web, scraper or not")
    primary_links = {r["link"] for r in rows if r["kind"] == "primary"}
    anchor = _section(text, "## Anchor")
    if not any(link and link in anchor for link in primary_links):
        problems.append("the anchor topic doesn't cite a primary source from the sources table")

    if _run_line(run, "Web search") is None:
        problems.append("'Research run' doesn't say the web search ran ('Web search: done')")
    linkedin = _run_line(run, "LinkedIn")
    if linkedin is None:
        problems.append("'Research run' doesn't say what the LinkedIn search found ('LinkedIn: ...')")
    elif "linkedin" not in kinds and "none" not in linkedin.lower():
        problems.append("no LinkedIn sources listed: say 'LinkedIn: none found' if the search found none")

    deep = profile.get("research", {}).get("depth") == "deep"
    has_scraper = profile.get("connectors", {}).get("scraper") == "apify"
    scraper = _run_line(run, "Scraper")
    state, _, reason = (scraper or "").partition(":")
    state, reason = state.strip().lower(), reason.strip()
    if deep and has_scraper:
        if state not in ("used", "skipped"):
            problems.append("deep research is on: say 'Scraper: used' or 'Scraper: skipped: <reason>'")
        elif state == "skipped" and not reason:
            problems.append("the scraper was skipped, but research.md doesn't say why")
    elif state == "used":
        problems.append("research.md says the scraper was used, but the owner's setup has it off")
    elif scraper is None:
        problems.append("'Research run' doesn't say the scraper's state ('Scraper: off')")
    if state == "used" and "scraper" not in kinds:
        problems.append("the scraper was used, but no scraper results are in the sources table")
    if state != "used" and "scraper" in kinds:
        problems.append("scraper results are listed, but 'Scraper' doesn't say it was used")
    return problems


def cmd_init(root: pathlib.Path, _args) -> int:
    for sub in ("weeks", "watch"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    templates = wf_state.config_dir() / "templates"
    for name in ("profile.json", "voice-profile.md", "story-bank.md"):
        if not (root / name).exists():
            shutil.copy(templates / name, root / name)
    if not (root / "denylist.txt").exists():
        shutil.copy(templates / "denylist.txt", root / "denylist.example.txt")
    for name, head in (("post-log.md", "# Post log\n\n| Item | Week | Type | Slot | Pillar | Hook type | "
                                       "Visual | Reactions | Comments | Reposts | Impressions (owner) | Notes |\n"
                                       "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"),
                       ("learnings.md", "# Learnings\n\n## Keep doing\n\n## Stop doing\n\n## Test next\n"),
                       ("watch/upcoming.md", "# Upcoming releases and events\n\n| Expected | What | Source | "
                                             "Angle | Status |\n| --- | --- | --- | --- | --- |\n")):
        path = root / name
        if not path.exists():
            path.write_text(head, encoding="utf-8")
    wf_state.apply_surface_defaults(root)
    print(f"State folder ready: {root}")
    if not wf_state.load_profile(root)["owner_name"]:
        print("Next: run /setup to add your name, voice, blocked names and workflow plan.")
    return 0


def next_id(root: pathlib.Path, week: str) -> str:
    items = sorted((root / "weeks" / week / "items").glob("*.md"))
    return f"W{week}-{len(items) + 1:02d}"


def cmd_new_item(root, args) -> int:
    if args.type not in wf_state.ITEM_TYPES:
        print(f"type must be one of {sorted(wf_state.ITEM_TYPES)}", file=sys.stderr)
        return 2
    folder = root / "weeks" / args.week / "items"
    folder.mkdir(parents=True, exist_ok=True)
    item_id = next_id(root, args.week)
    meta = {"id": item_id, "week": args.week, "type": args.type, "slot": args.slot,
            "pillar": args.pillar, "title": args.title, "status": "planned",
            "channel": "manual" if args.type in wf_state.MANUAL_TYPES else "publora"}
    if args.kind:
        meta["kind"] = args.kind
    body = "\n".join(f"## {h}\n\n" for h in ITEM_TEMPLATE[args.type])
    wf_state.write_item(folder / f"{item_id}.md", meta, body)
    print(item_id)
    return 0


VIDEO_LOCKED = {"approved", "scheduled", "manual", "published"}


def video_check(path: pathlib.Path) -> tuple[bool, str]:
    """Read the render's check file beside the video (<name>.json), else probe it now."""
    report = path.with_suffix(".json")
    if report.is_file():
        try:
            data = json.loads(report.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
        if data.get("facts", {}).get("file") == path.name:
            return bool(data.get("pass")), "; ".join(data.get("issues") or [])
    engine = wf_state.engine_dir()
    sys.path.insert(0, str(engine))
    try:
        import motion
        if not motion.ffprobe_path():
            return False, "no check file beside it and ffprobe isn't installed to check it"
        kind = "slides" if path.stem.endswith("-slides") else None
        result = motion.check(motion.probe(path), kind=kind)
    except Exception as exc:  # a broken file or a missing tool
        return False, str(exc)
    return result["pass"], "; ".join(result["issues"])


def cmd_set_video(root, args) -> int:
    path = wf_state.find_item(root, args.item)
    if not path:
        print(f"no item {args.item}", file=sys.stderr)
        return 2
    meta, body = wf_state.read_item(path)
    if meta.get("status") in VIDEO_LOCKED:
        print(f"{path.stem} is {meta.get('status')}; a new video needs a new review and approval "
              "(revoke it first).", file=sys.stderr)
        return 3
    if meta.get("type") not in wf_state.VIDEO_TYPES:
        print(f"Only {', '.join(sorted(wf_state.VIDEO_TYPES))} items carry a video.", file=sys.stderr)
        return 3
    if args.clear:
        meta.pop("video", None)
        if meta.get("type") == "carousel":
            meta["channel"] = "manual"
        wf_state.write_item(path, meta, body)
        print(f"{path.stem}: video cleared" + (", goes out as a manual PDF" if meta.get("type") == "carousel" else ""))
        return 0
    if not args.file:
        print("give the video file, or --clear", file=sys.stderr)
        return 2
    video = pathlib.Path(args.file).resolve()
    if not video.is_file() or video.suffix.lower() != ".mp4":
        print(f"{args.file} isn't an .mp4 file", file=sys.stderr)
        return 2
    ok, why = video_check(video)
    if not ok:
        print(f"The video check fails, so it isn't attached: {why}", file=sys.stderr)
        return 3
    old_video = meta.get("video")
    try:
        meta["video"] = str(video.relative_to(root.resolve()))
    except ValueError:
        meta["video"] = str(video)
    why = voice.video_lines_problem(root, meta, body)
    if why:
        print(f"The video isn't attached: {why}", file=sys.stderr)
        if old_video:
            meta["video"] = old_video
        return 3
    if meta.get("type") == "carousel":
        meta["channel"] = "publora"
    wf_state.write_item(path, meta, body)
    print(f"{path.stem}: video {video.name} attached" +
          ("; the carousel can be scheduled as a video once approved" if meta.get("type") == "carousel" else ""))
    return 0


def cmd_link_draft(root, args) -> int:
    path = wf_state.find_item(root, args.item)
    if not path:
        print(f"no item {args.item}", file=sys.stderr)
        return 2
    meta, body = wf_state.read_item(path)
    rec = wf_state.active_approval(root, path.stem)
    if meta.get("status") != "approved" or not rec or \
            rec.get("full_sha") != wf_state.item_hashes(body)["full_sha"]:
        print(f"{path.stem} has no approval matching its current text.", file=sys.stderr)
        return 3
    meta["publora_post_group_id"] = args.post_group_id
    wf_state.write_item(path, meta, body)
    print(f"{path.stem}: linked to Publora draft {args.post_group_id}")
    return 0


def cmd_set_status(root, args) -> int:
    path = wf_state.find_item(root, args.item)
    if not path:
        print(f"no item {args.item}", file=sys.stderr)
        return 2
    meta, body = wf_state.read_item(path)
    old, new = meta.get("status", "planned"), args.status
    if new == "approved":
        print("Only the owner's typed 'approve <ITEM-ID>' sets approved.", file=sys.stderr)
        return 3
    if new == "plan-approved" and not wf_state.plan_approved(root, meta.get("week", "")):
        print("The week plan isn't approved yet.", file=sys.stderr)
        return 3
    if old == "drafted" and new in ("designed", "reviewed") and \
            not wf_state.drafts_approved(root, meta.get("week", "")):
        print(f"The draft stop is on: {wf_state.owner_name(root)} types `approve drafts {meta.get('week', '')}` first.",
              file=sys.stderr)
        return 3
    if wf_state.scheduled_run() and new in ("scheduled", "manual", "published"):
        print("A scheduled run stops at drafts; publishing waits for the owner in a live session.", file=sys.stderr)
        return 3
    if new == "scheduled" and not wf_state.guards_alive(root):
        print("The scheduling guards are not running in this session (chat, a scheduled run, or hooks that "
              "never fired), so nothing is marked scheduled here. Hand the approved text and visual to the owner.",
              file=sys.stderr)
        return 3
    if new not in wf_state.TRANSITIONS.get(old, set()):
        print(f"{path.stem}: {old} -> {new} isn't an allowed move.", file=sys.stderr)
        return 3
    if new in ("scheduled", "manual"):
        rec = wf_state.active_approval(root, path.stem)
        if not rec or rec.get("full_sha") != wf_state.item_hashes(body)["full_sha"]:
            print(f"{path.stem} has no approval matching its current text.", file=sys.stderr)
            return 3
    if new == "scheduled" and meta.get("type") == "carousel":
        why = wf_state.video_problem(root, meta, rec)
        if why:
            print(f"{path.stem} is a carousel and {why}, so it goes manual (the scheduler takes no PDFs).",
                  file=sys.stderr)
            return 3
    if new == "manual" and meta.get("type") not in wf_state.MANUAL_TYPES and not args.force_manual:
        print("Only polls, articles, carousels and ebooks go manual (or pass --force-manual).", file=sys.stderr)
        return 3
    if new == "reviewed":
        review = path.parent.parent / "review" / f"{path.stem}.json"
        if not review.is_file() or json.loads(review.read_text(encoding="utf-8")).get("verdict") != "pass":
            print("Write a passing review first (write-review).", file=sys.stderr)
            return 3
    meta["status"] = new
    if args.publora_id:
        meta["publora_post_group_id"] = args.publora_id
    wf_state.write_item(path, meta, body)
    print(f"{path.stem}: {old} -> {new}")
    return 0


def cmd_list(root, args) -> int:
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        if args.week and meta.get("week") != args.week:
            continue
        if args.status and meta.get("status") != args.status:
            continue
        print(f"{path.stem}\t{meta.get('status')}\t{meta.get('type')}\t{meta.get('slot')}\t{meta.get('title')}")
    return 0


def cmd_check(root, args) -> int:
    stage, week = args.stage, args.week or wf_state.monday_of()
    problems = []
    for rel in STAGE_OUTPUTS.get(stage, []):
        path = root / rel.format(week=week)
        if not path.is_file():
            problems.append(f"missing {path}")
            continue
        text = path.read_text(encoding="utf-8")
        heads = RESEARCH_HEADINGS if stage == "trend-scout" else PLAN_HEADINGS if stage == "content-strategist" else []
        problems += [f"{path.name} lacks '{h}'" for h in heads if h not in text]
        if stage == "trend-scout":
            problems += research_problems(text, wf_state.load_profile(root))
    if stage == "content-strategist":
        items = sorted((root / "weeks" / week / "items").glob("*.md"))
        if not items:
            problems.append("plan has no item files")
        slots = [wf_state.read_item(p)[0].get("slot") for p in items]
        chosen = wf_state.load_profile(root)["workflow"].get("slots", {})
        if chosen.get("trending", True) and "anchor" not in slots:
            problems.append("no item in the 'anchor' slot (the week's main trending post)")
        if not chosen.get("trending", True) and "anchor" in slots:
            problems.append("an 'anchor' slot is planned, but the owner turned the main trending post off")
        if not chosen.get("upcoming", True) and "upcoming" in slots:
            problems.append("an 'upcoming' slot is planned, but the owner turned the upcoming watch off")
    if stage in STAGE_ITEM_STATUS:
        want_from, want_to = STAGE_ITEM_STATUS[stage]
        for path in sorted((root / "weeks" / week / "items").glob("*.md")):
            meta, body = wf_state.read_item(path)
            if meta.get("status") == want_from and stage != "visual-designer":
                problems.append(f"{path.stem} still at '{want_from}'")
            if meta.get("status") == want_to and stage in ("post-writer", "longform-writer"):
                rep = lint_content.lint_item(path, root)
                if not rep["ok"]:
                    problems.append(f"{path.stem} fails the rule check")
    if problems:
        print(f"{stage} handoff for {week}: NOT READY")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"{stage} handoff for {week}: ready")
    return 0


def cmd_write_review(root, args) -> int:
    path = wf_state.find_item(root, args.item)
    if not path:
        print(f"no item {args.item}", file=sys.stderr)
        return 2
    meta, body = wf_state.read_item(path)
    if not wf_state.drafts_approved(root, meta.get("week", "")):
        print(f"The draft stop is on: {wf_state.owner_name(root)} types `approve drafts {meta.get('week', '')}` "
              "before the review.", file=sys.stderr)
        return 3
    report = lint_content.lint_item(path, root)
    verdict = args.verdict
    if verdict == "pass" and not report["ok"]:
        print("The rule check fails, so the verdict can't be pass:\n" + lint_content.format_report(report), file=sys.stderr)
        return 3
    if verdict == "pass" and not report["denylist_found"]:
        print("No denylist.txt, so names can't be checked; the verdict can't be pass.", file=sys.stderr)
        return 3
    review_dir = path.parent.parent / "review"
    review_dir.mkdir(exist_ok=True)
    record = {"id": path.stem, "verdict": verdict, "note": args.note or "",
              "full_sha": wf_state.item_hashes(body)["full_sha"], "lint": report,
              "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    (review_dir / f"{path.stem}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"{path.stem}: review {verdict}")
    return 0


CUT_FROM = {"plan-approved", "drafted", "designed"}


def cmd_cut_unsourced(root, args) -> int:
    """Cut every claim the source rule names (and any --sentence) from the
    public text, and list what was cut under `## Cut claims`."""
    path = wf_state.find_item(root, args.item)
    if not path:
        print(f"no item {args.item}", file=sys.stderr)
        return 2
    meta, body = wf_state.read_item(path)
    if meta.get("status") not in CUT_FROM:
        print(f"{path.stem} is '{meta.get('status')}'. Claims are cut while drafting or reviewing, before approval; "
              "set it back to 'drafted' first.", file=sys.stderr)
        return 3
    report = lint_content.lint_item(path, root)
    targets = [f["match"] for f in report["findings"] if f["rule"] == "unsourced-claim"]
    no_source = [f["words"] for f in report["findings"] if f["rule"] == "claim-no-source"]
    targets += no_source + list(args.sentence or [])
    if not targets:
        print(f"{path.stem}: every claim has a source; nothing to cut.")
        return 0
    cut = []
    out_lines, current = [], None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip().lower()
            out_lines.append(line)
            continue
        if current in lint_content.CLAIM_SECTIONS:
            kept = []
            for sentence in lint_content.split_sentences(line):
                bare = lint_content._bare(sentence)
                if bare and any(lint_content._covers(t, bare) for t in targets):
                    cut.append((current, sentence.strip()))
                else:
                    kept.append(sentence)
            if not kept and line.strip():
                continue  # the whole line was the claim
            if len(kept) != len(lint_content.split_sentences(line)):
                prefix = re.match(r"\s*(?:[-*\u2022>]\s*)?", line).group(0)
                line = " ".join(kept)
                if prefix.strip() and not line.startswith(prefix):
                    line = prefix + line.lstrip()
        elif current == "claims" and line.strip():
            words = lint_content.parse_claims("## Claims\n" + line)
            if words and words[0]["words"] in no_source:
                continue
        out_lines.append(line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines) + "\n")
    listing = "\n".join(f"- [{sec}] {sentence}" for sec, sentence in cut) or "- (no sentence matched in the text)"
    if "\n## Cut claims" in "\n" + text:
        text = text.replace("## Cut claims\n", "## Cut claims\n\n" + listing + "\n", 1)
    else:
        text = text.rstrip("\n") + "\n\n## Cut claims\n\n" + listing + "\n"
    wf_state.write_item(path, meta, text)
    print(f"{path.stem}: cut {len(cut)} sentence(s) with no source")
    for sec, sentence in cut:
        print(f"  [{sec}] {sentence}")
    return 0


VISUAL_FILE = re.compile(r"[^\s`'\"()<>]+\.(?:png|pdf|mp4|json)")
VISUAL_SUFFIX = re.compile(r"(-p\d\d|-sheet|-qa|-check|-slides-poster|-poster|-slides|-motion)$")


def visual_checks(root: pathlib.Path, spec_text: str) -> list:
    """Review-pack lines from the <slug>-check.json beside each visual the Visual spec names."""
    lines, seen = [], set()
    for token in VISUAL_FILE.findall(spec_text):
        path = pathlib.Path(token)
        stem = VISUAL_SUFFIX.sub("", path.stem)
        for folder in ([path.parent] if path.is_absolute() else [path.parent, root / path.parent]):
            check = folder / f"{stem}-check.json"
            if check in seen or not check.is_file():
                continue
            seen.add(check)
            try:
                data = json.loads(check.read_text(encoding="utf-8"))
            except ValueError:
                continue
            drawn = len(data.get("versions") or [])
            which = f"version {data.get('shown')}, the best of {drawn} drawn" if drawn > 1 else "one version drawn"
            if data.get("pass"):
                lines.append(f"Checks: {stem} passed all automatic checks ({which}).")
            else:
                tries = f"try {data.get('attempt', 1)} of {data.get('max_tries', 3)}"
                lines.append(f"Checks: {stem} still fails after {tries} ({which}). Look at these before you approve:")
                lines += [f"- {i}" for i in data.get("issues") or []]
            lines += [f"- Note: {w}" for w in data.get("warnings") or []]
            if data.get("other_passing"):
                lines.append('Another version also passed. Say "show another" to see it before you approve.')
            break
    return lines


def cmd_review_pack(root, args) -> int:
    week = args.week or wf_state.monday_of()
    out = [f"# Review pack, week of {week}", "",
           "Approve an item by typing `approve <ITEM-ID>` on its own line. Any edit after that voids it.", ""]
    for path in sorted((root / "weeks" / week / "items").glob("*.md")):
        meta, body = wf_state.read_item(path)
        if meta.get("status") != "reviewed":
            continue
        sec = wf_state.sections(body)
        rep = lint_content.lint_item(path, root)
        out += [f"## {path.stem}: {meta.get('title')}",
                f"Type: {meta.get('type')} | Slot: {meta.get('slot')} | Goes out via: {meta.get('channel')}", ""]
        for name in wf_state.PUBLIC_SECTIONS:
            if sec.get(name):
                out += [f"### {name.capitalize()}", "", sec[name], ""]
        if sec.get("visual spec"):
            out += ["### Visual", "", sec["visual spec"], ""]
            checks = visual_checks(root, sec["visual spec"])
            if checks:
                out += checks + [""]
        if meta.get("video"):
            out += ["### Video", "", f"{meta['video']} (approving this item approves this video too; "
                    "watch it before you approve)", ""]
            spoken = voice.video_report(root, meta).get("voiceover") or {}
            if spoken.get("lines"):
                out += ["It reads these lines from the post aloud, with captions:", ""]
                out += [f"> {ln}" for ln in spoken["lines"]] + [""]
        claims = rep.get("claims") or []
        if claims:
            out += ["### Claims and sources", ""]
            out += [f"- {c['words']} | {c['source'] or 'no source'}" for c in claims] + [""]
        own = [c["words"] for c in claims if c["kind"] == "own"]
        if own:
            out += ["Claims resting on your own experience (confirm they are true): " + "; ".join(own), ""]
        if sec.get("cut claims"):
            out += ["### Cut for having no source", "", sec["cut claims"], ""]
        if rep["allowed"]:
            out += [f"Words allowed past the date and quantity check: {', '.join(rep['allowed'])}", ""]
        warns = [f for f in rep["findings"] if f["severity"] == "warn"]
        if warns:
            out += ["Warnings: " + "; ".join(f"{w['rule']} ({w['match']})" for w in warns), ""]
        grilled = path.parent.parent / "grill" / f"{path.stem}.md"
        n = grilled.read_text(encoding="utf-8").count("\nA: ") if grilled.is_file() else 0
        out += [f"Grill: {n} answer(s) on file (weeks/{week}/grill/{path.stem}.md)." if n else
                f"Grill: not grilled. Type `/grill {path.stem}` for hard questions before you approve "
                "(optional).", ""]
    print("\n".join(out))
    return 0


def cmd_guard_check(root, _args) -> int:
    """Exit 0 only where the hooks are shown to run, so scheduling may go ahead."""
    where = wf_state.surface()
    if wf_state.guards_alive(root):
        print(f"Guards running ({where}): scheduling may go ahead after the owner's typed approval.")
        return 0
    why = {"chat": "chat on claude.ai runs no hooks",
           "scheduled": "scheduled runs stop at drafts"}.get(
        where, "the hooks haven't run against this state folder in this session")
    print(f"Scheduling is off here: {why}. Hand the owner the approved text and visual to post or "
          "schedule by hand, or continue in Claude Code or Cowork.")
    return 4


def cmd_summary(root, args) -> int:
    if getattr(args, "hook", False) and root.is_dir():
        wf_state.touch_heartbeat(root)
    if not root.is_dir():
        print(f"LinkedIn workflow: no state folder at {root} yet (run state_cli.py init).")
        return 0
    counts: dict = {}
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        counts.setdefault(meta.get("week", "?"), {}).setdefault(meta.get("status", "?"), []).append(path.stem)
    lines = ["LinkedIn workflow state:"]
    try:
        import first_run  # noqa: E402
        if not first_run.finished(root):
            rows = first_run.steps(root)
            nxt = next((r for r in rows if not r[1]), None)
            if nxt:
                lines.append(f"- first run: {sum(1 for r in rows if r[1])} of {len(rows)} steps done; next: "
                             f"{first_run._lower(nxt[2])}. Offer to continue with /start.")
    except Exception:  # the summary must never fail on the first run
        if not wf_state.load_profile(root)["owner_name"]:
            lines.append("- setup not finished: run /setup")
    for week in sorted(counts)[-3:]:
        gate_a = "approved" if wf_state.plan_approved(root, week) else f"waiting on {wf_state.owner_name(root)}"
        parts = ", ".join(f"{s}: {len(ids)}" for s, ids in sorted(counts[week].items()))
        lines.append(f"- week of {week}: plan {gate_a}; {parts}")
        if counts[week].get("reviewed"):
            lines.append(f"  Gate B waiting on {wf_state.owner_name(root)}: {', '.join(counts[week]['reviewed'])}")
    try:
        lines += ["- " + ln.lstrip("- ") if not ln.startswith("- ") else "  " + ln
                  for ln in post_calendar.next_days(root, 7)]
    except Exception:  # the summary must never fail on the calendar
        pass
    watch = root / "watch" / "upcoming.md"
    if watch.is_file():
        soon = []
        today = dt.date.today()
        for line in watch.read_text(encoding="utf-8").splitlines():
            cell = line.strip("|").split("|")[0].strip() if line.startswith("|") else ""
            try:
                day = dt.date.fromisoformat(cell)
            except ValueError:
                continue
            if 0 <= (day - today).days <= 14:
                soon.append(line.strip())
        if soon:
            lines.append("- upcoming in the next fortnight: " + str(len(soon)) + " watch items")
    waiting = [x for x in design_learning.proposals(root) if x.get("status") == "proposed"]
    if waiting:
        lines.append(f"- design rules waiting on {wf_state.owner_name(root)}: "
                     + "; ".join(f"{x['id']} ({x['text']})" for x in waiting[:4])
                     + ". Show each with its evidence; it changes nothing until they type "
                     "approve design-rule <ID>")
    if not (root / "denylist.txt").is_file():
        lines.append(f"- denylist.txt missing: publishing stays blocked until {wf_state.owner_name(root)} fills it in")
    try:
        import install_check  # noqa: E402
        lines += ["- " + ln for ln in install_check.findings(wf_state.plugin_root())]
    except Exception:  # the summary must never fail on this check
        pass
    if getattr(args, "hook", False):
        try:
            import tips  # noqa: E402
            tip = tips.take(root)
            if tip:
                lines.append(tips.HOOK_LINE.format(tip))
        except Exception:  # a session start must never fail on a tip
            pass
    print("\n".join(lines))
    return 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    n = sub.add_parser("new-item")
    n.add_argument("--week", required=True)
    n.add_argument("--type", default="post")
    n.add_argument("--slot", default="pillar")
    n.add_argument("--pillar", default="general")
    n.add_argument("--title", required=True)
    n.add_argument("--kind", choices=wf_state.POST_KINDS,
                   help="what the post does for the weekly mix: story, framework, opinion or other")
    s = sub.add_parser("set-status")
    s.add_argument("item")
    s.add_argument("status", choices=wf_state.STATUSES)
    s.add_argument("--publora-id")
    s.add_argument("--force-manual", action="store_true")
    v = sub.add_parser("set-video")
    v.add_argument("item")
    v.add_argument("file", nargs="?")
    v.add_argument("--clear", action="store_true")
    ld = sub.add_parser("link-draft")
    ld.add_argument("item")
    ld.add_argument("post_group_id")
    li = sub.add_parser("list")
    li.add_argument("--week")
    li.add_argument("--status")
    c = sub.add_parser("check")
    c.add_argument("stage")
    c.add_argument("--week")
    r = sub.add_parser("review-pack")
    r.add_argument("--week")
    w = sub.add_parser("write-review")
    w.add_argument("item")
    w.add_argument("--verdict", choices=["pass", "fail"], required=True)
    w.add_argument("--note")
    cu = sub.add_parser("cut-unsourced")
    cu.add_argument("item")
    cu.add_argument("--sentence", action="append", help="also cut this sentence (a claim the check missed)")
    sm = sub.add_parser("summary")
    sm.add_argument("--hook", action="store_true", help="called by the SessionStart hook")
    sub.add_parser("guard-check")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    return {"init": cmd_init, "new-item": cmd_new_item, "set-status": cmd_set_status,
            "set-video": cmd_set_video, "link-draft": cmd_link_draft, "list": cmd_list,
            "check": cmd_check, "review-pack": cmd_review_pack, "write-review": cmd_write_review,
            "cut-unsourced": cmd_cut_unsourced, "summary": cmd_summary,
            "guard-check": cmd_guard_check}[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
