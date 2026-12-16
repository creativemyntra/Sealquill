#!/usr/bin/env python3
"""Occasional tips about features the owner hasn't used yet.

At most one tip a day, shown at the start of a session, only for a feature the
state folder shows unused, and never the same tip again within 30 days. No tips
during the first run (it has its own next step), in a scheduled run, or once
the owner turns them off with `/setup tips --off`. Reading a tip changes
nothing but <state>/tips.json, which records when each tip was shown.

    tips.py next [--hook]        the tip for now, or nothing
    tips.py list                 every tip and whether its feature is used
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

REPEAT_DAYS = 30


def _items(root):
    return [wf_state.read_item(p)[0] for p in wf_state.find_items(root)]


def _any(root, pattern):
    return any(root.glob(pattern))


# (id, used(root, items), tip). Each tip names the command, so the owner can act on it straight away.
TIPS = [
    ("grill", lambda r, i: _any(r, "weeks/*/grill/*.md"),
     "Before you approve a plan or a post, /grill asks you hard questions one at a time, and your answers "
     "shape the next draft."),
    ("status", lambda r, i: (r / "usage").is_dir() and _any(r, "usage/sessions/*"),
     "/lw-status shows today, the next seven days and what waits on you, in a few lines."),
    ("carousel", lambda r, i: any(m.get("type") == "carousel" for m in i),
     "Ask for a carousel in your week plan: Sealquill makes the slides, a PDF for LinkedIn and, with motion "
     "on, a slide video."),
    ("memory", lambda r, i: _any(r, "memory/notes*") or _any(r, "memory/*.md"),
     "/memory search <words> finds topics you've already covered, what performed and your saved notes, so "
     "a new post doesn't repeat an old one."),
    ("reach", lambda r, i: _any(r, "reach/*.json") or _any(r, "reach/*.md"),
     "After a post has been live a few days, the weekly cycle's reach review logs how it did and suggests "
     "what to keep doing. Results feed the next plan."),
    ("brand", lambda r, i: (r / "brand.json").is_file(),
     "/setup brand gives every card your colours, fonts and name; /setup refs learns a look from pictures "
     "or posts you like."),
    ("poll", lambda r, i: any(m.get("type") == "poll" for m in i),
     "Polls can go in a week plan too. Sealquill drafts the question and options, and you post it by hand."),
]


def _store(root):
    return root / "tips.json"


def _load(root):
    try:
        return json.loads(_store(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tips_on(root) -> bool:
    return (wf_state.load_profile(root).get("tips") or {}).get("on", True)


def pick(root: pathlib.Path, today: dt.date = None):
    """The tip to show now, or None."""
    today = today or dt.date.today()
    if not root.is_dir() or wf_state.scheduled_run() or not tips_on(root):
        return None
    try:
        import first_run  # noqa: E402
        if not first_run.finished(root):
            return None
    except Exception:  # noqa: BLE001
        return None
    seen = _load(root)
    last = seen.get("_last")
    if last == today.isoformat():
        return None
    items = _items(root)
    for tid, used, text in TIPS:
        shown = seen.get(tid)
        if shown and (today - dt.date.fromisoformat(shown)).days < REPEAT_DAYS:
            continue
        try:
            if used(root, items):
                continue
        except Exception:  # noqa: BLE001
            continue
        return tid, text
    return None


def take(root) -> str:
    """Pick the tip for now, record that it was shown, and return its text (or '')."""
    got = pick(root)
    if not got:
        return ""
    tid, text = got
    today = dt.date.today().isoformat()
    seen = _load(root)
    seen.update({tid: today, "_last": today})
    try:
        _store(root).write_text(json.dumps(seen, indent=1), encoding="utf-8")
    except OSError:
        return ""
    return text


HOOK_LINE = ("- tip to share in one line if the moment suits (the owner can turn tips off with "
             "/setup tips --off): {}")


def cmd_next(root, hook: bool) -> int:
    text = take(root)
    if text:
        print(HOOK_LINE.format(text) if hook else f"Tip: {text}\n(Turn tips off any time with /setup tips --off.)")
    return 0


def cmd_list(root) -> int:
    items = _items(root) if root.is_dir() else []
    print("Tips are " + ("on" if root.is_dir() and tips_on(root) else "off" if root.is_dir() else "on (no state folder yet)"))
    for tid, used, text in TIPS:
        try:
            mark = "used" if root.is_dir() and used(root, items) else "not used yet"
        except Exception:  # noqa: BLE001
            mark = "unknown"
        print(f"  {tid:9} {mark:13} {text}")
    return 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("next")
    n.add_argument("--hook", action="store_true")
    sub.add_parser("list")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    try:
        return cmd_list(root) if args.cmd == "list" else cmd_next(root, args.hook)
    except Exception as exc:  # noqa: BLE001 (a session start must never fail on a tip)
        if getattr(args, "hook", False):
            return 0
        print(f"Couldn't read the tips: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
