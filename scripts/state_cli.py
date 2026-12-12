#!/usr/bin/env python3
"""Workflow state commands the agents call between stages.

    state_cli.py init
    state_cli.py new-item --week MONDAY --type post --slot anchor --pillar PILLAR --title "..."
    state_cli.py set-status ITEM-ID STATUS [--publora-id ID]
    state_cli.py list [--week MONDAY] [--status STATUS]
    state_cli.py check STAGE [--week MONDAY]     handoff check for a stage
    state_cli.py review-pack --week MONDAY      Gate B pack the owner reads
    state_cli.py write-review ITEM-ID --verdict pass|fail [--note "..."]
    state_cli.py summary                        what waits at each gate

Agents never set "approved": only the owner's typed "approve <ITEM-ID>" does,
through the approval hook. "scheduled" needs an active approval.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lint_content  # noqa: E402
import wf_state  # noqa: E402

ITEM_TEMPLATE = {
    "post": ["Post", "First comment", "Visual text", "Visual spec", "Sources", "Notes"],
    "poll": ["Post", "Poll question", "Poll options", "Sources", "Notes"],
    "article": ["Post", "Article", "Sources", "Notes"],
    "carousel": ["Post", "Visual text", "Visual spec", "Sources", "Notes"],
    "ebook": ["Post", "Ebook", "Visual spec", "Sources", "Notes"],
    "comment": ["Comment", "Target", "Notes"],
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
RESEARCH_HEADINGS = ["## Anchor", "## Candidates", "## Sources checked"]
PLAN_HEADINGS = ["## Anchor post", "## Slots", "## Upcoming watch"]


def cmd_init(root: pathlib.Path, _args) -> int:
    for sub in ("weeks", "watch"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    templates = wf_state.plugin_root() / "config" / "templates"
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
    body = "\n".join(f"## {h}\n\n" for h in ITEM_TEMPLATE[args.type])
    wf_state.write_item(folder / f"{item_id}.md", meta, body)
    print(item_id)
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
    if new not in wf_state.TRANSITIONS.get(old, set()):
        print(f"{path.stem}: {old} -> {new} isn't an allowed move.", file=sys.stderr)
        return 3
    if new in ("scheduled", "manual"):
        rec = wf_state.active_approval(root, path.stem)
        if not rec or rec.get("full_sha") != wf_state.item_hashes(body)["full_sha"]:
            print(f"{path.stem} has no approval matching its current text.", file=sys.stderr)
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
        if stage == "trend-scout" and "http" not in text:
            problems.append("research.md cites no source links")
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
        if rep["allowed"]:
            out += [f"Words allowed past the date and quantity check: {', '.join(rep['allowed'])}", ""]
        warns = [f for f in rep["findings"] if f["severity"] == "warn"]
        if warns:
            out += ["Warnings: " + "; ".join(f"{w['rule']} ({w['match']})" for w in warns), ""]
    print("\n".join(out))
    return 0


def cmd_summary(root, _args) -> int:
    if not root.is_dir():
        print(f"LinkedIn workflow: no state folder at {root} yet (run state_cli.py init).")
        return 0
    counts: dict = {}
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        counts.setdefault(meta.get("week", "?"), {}).setdefault(meta.get("status", "?"), []).append(path.stem)
    lines = ["LinkedIn workflow state:"]
    if not root.is_dir() or not wf_state.load_profile(root)["owner_name"]:
        lines.append("- setup not finished: run /setup (it walks through profile, voice, blocked names "
                     "and workflow plan)")
    for week in sorted(counts)[-3:]:
        gate_a = "approved" if wf_state.plan_approved(root, week) else f"waiting on {wf_state.owner_name(root)}"
        parts = ", ".join(f"{s}: {len(ids)}" for s, ids in sorted(counts[week].items()))
        lines.append(f"- week of {week}: plan {gate_a}; {parts}")
        if counts[week].get("reviewed"):
            lines.append(f"  Gate B waiting on {wf_state.owner_name(root)}: {', '.join(counts[week]['reviewed'])}")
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
    if not (root / "denylist.txt").is_file():
        lines.append(f"- denylist.txt missing: publishing stays blocked until {wf_state.owner_name(root)} fills it in")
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
    s = sub.add_parser("set-status")
    s.add_argument("item")
    s.add_argument("status", choices=wf_state.STATUSES)
    s.add_argument("--publora-id")
    s.add_argument("--force-manual", action="store_true")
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
    sub.add_parser("summary")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    return {"init": cmd_init, "new-item": cmd_new_item, "set-status": cmd_set_status, "list": cmd_list,
            "check": cmd_check, "review-pack": cmd_review_pack, "write-review": cmd_write_review,
            "summary": cmd_summary}[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
