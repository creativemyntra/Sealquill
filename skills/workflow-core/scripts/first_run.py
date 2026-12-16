#!/usr/bin/env python3
"""The guided first run: from an empty folder to a first post ready for review.

Every step is read from the state folder, so the first run resumes by itself:
run `next` again at any time and it names the step after the last one done.
Nothing here posts, schedules, installs or changes anything.

    first_run.py next            where the first run stands and the one next step
    first_run.py status          every step, done or not
    first_run.py next --hook     one line for the session start, or nothing once it's finished
"""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

LATER = ["plan-approved", "drafted", "designed", "reviewed", "approved", "scheduled", "manual", "published"]


def _setup(root):
    import setup_wizard  # noqa: E402 (imported late: it loads the visual engine's brand module)
    return setup_wizard


def _items(root: pathlib.Path) -> list:
    out = []
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        out.append(meta)
    return out


def _reached(items: list, status: str) -> bool:
    later = LATER[LATER.index(status):]
    return any(m.get("status") in later for m in items)


def _plans(root: pathlib.Path) -> list:
    weeks = root / "weeks"
    return sorted(p.parent.name for p in weeks.glob("*/plan.md")) if weeks.is_dir() else []


def steps(root: pathlib.Path) -> list:
    """(key, done, what it is, how to do it) in order."""
    if not root.is_dir():
        return [("setup", False, "Start the setup", "run /setup: it makes the state folder and walks you through")]
    sw = _setup(root)
    import tools_env  # noqa: E402
    state = sw.section_state(root)
    profile = wf_state.load_profile(root)
    items = _items(root)
    plans = _plans(root)
    approved_plan = any(wf_state.plan_approved(root, w) for w in plans) or _reached(items, "plan-approved")
    return [
        ("mode", state["mode"], "Pick Lite or Full", "/setup mode (Lite is the easy start: two posts a week)"),
        ("software", bool(tools_env.picture_python(root)) or bool((profile.get("setup") or {}).get("install")),
         "Put the software in place", "/setup install, then say yes once"),
        ("profile", state["profile"], "Tell Sealquill who you are", "/setup profile"),
        ("connectors", state["connectors"], "Choose how posts go out", "/setup connectors (posting by hand is fine)"),
        ("voice", state["voice"], "Teach it your voice", "/setup voice (paste a few past posts, or a short interview)"),
        ("names", state["names"], "List names it must never use", "/setup names (or say there are none)"),
        ("pillars", state["pillars"], "Pick what you post about", "/setup pillars"),
        ("workflow", state["workflow"], "Pick your posting days", "/setup workflow"),
        ("plan", bool(plans), "Make your first week plan", "/weekly-cycle (it stops when the plan is ready)"),
        ("plan-approved", approved_plan, "Approve the plan", "read the plan, then type approve plan <monday>"),
        ("draft", _reached(items, "drafted"), "Write the first post", "/weekly-cycle (it drafts the approved items)"),
        ("visual", _reached(items, "designed") or _reached(items, "reviewed"),
         "Make its card", "/weekly-cycle (the visual designer makes the card)"),
        ("review", _reached(items, "reviewed"), "Check it against your rules",
         "/weekly-cycle (the compliance reviewer checks it and builds the review pack)"),
    ]


def finished(root: pathlib.Path) -> bool:
    return root.is_dir() and _reached(_items(root), "reviewed")


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def cmd_next(root: pathlib.Path, hook: bool) -> int:
    if not root.is_dir():
        print("- first run: not started. Offer /start, which sets everything up step by step." if hook else
              "First run: not started. Next: run /setup, which makes the state folder and walks you through.")
        return 0
    rows = steps(root)
    done = sum(1 for r in rows if r[1])
    nxt = next((r for r in rows if not r[1]), None)
    if nxt is None or finished(root):
        if not hook:
            print("First run finished: your first post is ready for review. Read it in the review pack, then "
                  "type approve <ITEM-ID> when you're happy. Nothing is posted until you do.")
        return 0
    if hook:
        print(f"- first run: {done} of {len(rows)} steps done; next: {_lower(nxt[2])}. "
              "Offer to continue with /start.")
        return 0
    print(f"First run: {done} of {len(rows)} steps done.")
    print(f"Next: {nxt[2]}. How: {nxt[3]}.")
    print("You can stop at any point; /start picks up here next time.")
    return 0


def cmd_status(root: pathlib.Path) -> int:
    for key, ok, what, _how in steps(root):
        print(f"  [{'x' if ok else ' '}] {what} ({key})")
    return 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("next")
    n.add_argument("--hook", action="store_true")
    sub.add_parser("status")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    try:
        if args.cmd == "status":
            return cmd_status(root)
        return cmd_next(root, args.hook)
    except Exception as exc:  # noqa: BLE001 (a session start must never fail on this)
        if getattr(args, "hook", False):
            return 0
        print(f"Couldn't read the first run: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
