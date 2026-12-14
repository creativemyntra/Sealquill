#!/usr/bin/env python3
"""Grill me: hard questions before a gate, so the owner's thinking is tested before they approve.

    grill_cli.py questions --plan MONDAY | --item ITEM-ID [--json]
                                    the questions for this plan or post, picked from config/grill.json
                                    by what the plan or post is missing
    grill_cli.py save --plan MONDAY | --item ITEM-ID --question "..." --answer "..."
                                    keep one answer (<private>...</private> is removed)
    grill_cli.py show --plan MONDAY | --item ITEM-ID
    grill_cli.py status --week MONDAY   which plan and items of that week were grilled

Grilling is optional and never blocks a gate: the owner can stop at any
question. Answers are internal notes in weeks/<monday>/grill/<target>.md,
never public text. The writers read them when they redraft, and the review
pack says which items were grilled. Answers are the owner's own words, so
they never approve anything.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

PRIVATE = re.compile(r"<private>.*?</private>", re.S | re.I)
OWN = re.compile(r"\b(I|I've|I'm|I'd|my|we|we've|our)\b")
LINK = re.compile(r"https?://")
ANSWER_MAX = 1200


def bank() -> dict:
    try:
        data = json.loads((wf_state.plugin_root() / "config" / "grill.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return {"max": int(data.get("max_questions", 6)), "plan": data.get("plan") or [], "post": data.get("post") or []}


def post_limit() -> int:
    try:
        rules = json.loads((wf_state.plugin_root() / "config" / "rules.json").read_text(encoding="utf-8"))
        return int((rules.get("length") or {}).get("post_max_chars") or 3000)
    except (OSError, ValueError, TypeError, AttributeError):
        return 3000


def item_signals(path: pathlib.Path) -> set:
    meta, body = wf_state.read_item(path)
    sec = wf_state.sections(body)
    text = sec.get("post") or sec.get("article") or ""
    found = {"always"}
    claims = [ln for ln in (sec.get("claims") or "").splitlines() if ln.strip().startswith("-")]
    if any("|" not in ln or not (LINK.search(ln) or "own:" in ln) for ln in claims):
        found.add("no_sources")
    if text and not OWN.search(text):
        found.add("no_own")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if lines and not lines[-1].endswith("?") and not re.match(r"^(start|try|pick|write|ask|begin|list)\b",
                                                                lines[-1], re.I):
        found.add("no_question")
    if text and len(text) > 0.85 * post_limit():
        found.add("long")
    return found


def plan_signals(root: pathlib.Path, week: str) -> set:
    found = {"always"}
    pillars = []
    for path in sorted((root / "weeks" / week / "items").glob("*.md")):
        pillars.append(wf_state.read_item(path)[0].get("pillar", ""))
    start = _dt.date.fromisoformat(week)
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        try:
            other = _dt.date.fromisoformat(meta.get("week", ""))
        except ValueError:
            continue
        if start - _dt.timedelta(weeks=3) <= other < start and meta.get("pillar") in pillars \
                and meta.get("status") not in ("idea", "dropped"):
            found.add("repeat")
            break
    return found


def target_of(root: pathlib.Path, plan: str, item: str) -> tuple[str, str, str]:
    """(kind, week, name) for a plan or an item; raises ValueError."""
    if plan:
        try:
            _dt.date.fromisoformat(plan)
        except ValueError:
            raise ValueError("--plan takes the Monday, like 2030-01-07")
        if not wf_state.plan_path(root, plan).is_file():
            raise ValueError(f"no plan for the week of {plan}")
        return "plan", plan, "plan"
    path = wf_state.find_item(root, item)
    if not path:
        raise ValueError(f"no item {item}")
    return "post", path.parent.parent.name, path.stem


def questions(root: pathlib.Path, plan: str = "", item: str = "") -> list[dict]:
    kind, week, name = target_of(root, plan, item)
    signals = plan_signals(root, week) if kind == "plan" else item_signals(wf_state.find_item(root, item))
    b = bank()
    asked = {q for q, _ in answers(root, week, name)}
    picked = [q for q in b[kind] if q.get("when", "always") in signals and q.get("q") not in asked]
    # Questions that point at a gap come first; the always-questions fill the rest.
    picked.sort(key=lambda q: q.get("when") == "always")
    return [{"id": q["id"], "question": q["q"], "why": q.get("when", "always")} for q in picked[:b["max"]]]


def grill_file(root: pathlib.Path, week: str, name: str) -> pathlib.Path:
    return root / "weeks" / week / "grill" / f"{name}.md"


def answers(root: pathlib.Path, week: str, name: str) -> list[tuple[str, str]]:
    path = grill_file(root, week, name)
    out, q = [], ""
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("Q: "):
                q = line[3:].strip()
            elif line.startswith("A: ") and q:
                out.append((q, line[3:].strip()))
                q = ""
    return out


def save(root: pathlib.Path, plan: str, item: str, question: str, answer: str) -> pathlib.Path:
    kind, week, name = target_of(root, plan, item)
    question = re.sub(r"\s+", " ", (question or "").strip())
    answer = re.sub(r"\s+", " ", PRIVATE.sub("", answer or "")).strip()
    if not question or not answer:
        raise ValueError("both --question and --answer are needed (the answer is empty after removing private parts)")
    path = grill_file(root, week, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        title = f"week plan {week}" if kind == "plan" else name
        path.write_text(f"# Grill notes: {title}\n\nThe owner's own answers. Internal; never public text, "
                        "never an approval.\n\n", encoding="utf-8")
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"Q: {question}\nA: {answer[:ANSWER_MAX]}\n\n")
    return path


def status(root: pathlib.Path, week: str) -> dict:
    folder = root / "weeks" / week / "grill"
    out = {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        out[path.stem] = len(answers(root, week, path.stem))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("questions", "save", "show"):
        p = sub.add_parser(name)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--plan", default="")
        g.add_argument("--item", default="")
        if name == "questions":
            p.add_argument("--json", action="store_true")
        if name == "save":
            p.add_argument("--question", required=True)
            p.add_argument("--answer", required=True)
    st = sub.add_parser("status")
    st.add_argument("--week", default="")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    try:
        if args.cmd == "questions":
            qs = questions(root, args.plan, args.item)
            if args.json:
                print(json.dumps(qs, indent=2, ensure_ascii=False))
            elif not qs:
                print("No questions left: everything in the bank for this one was asked already.")
            else:
                for i, q in enumerate(qs, 1):
                    print(f"{i}. {q['question']}")
            return 0
        if args.cmd == "save":
            path = save(root, args.plan, args.item, args.question, args.answer)
            print(f"Saved to {path.relative_to(root)}.")
            return 0
        if args.cmd == "show":
            kind, week, name = target_of(root, args.plan, args.item)
            got = answers(root, week, name)
            if not got:
                print("No grill answers yet.")
            for q, a in got:
                print(f"Q: {q}\nA: {a}\n")
            return 0
    except ValueError as exc:
        print(f"Not done: {exc}", file=sys.stderr)
        return 2
    week = args.week or wf_state.monday_of()
    data = status(root, week)
    if not data:
        print(f"Nothing grilled for the week of {week}.")
    for name, n in data.items():
        print(f"- {name}: {n} answer(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
