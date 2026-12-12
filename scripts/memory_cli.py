#!/usr/bin/env python3
"""Workflow memory: what the agents should remember across sessions.

The idea (capture, compress, store, re-inject at session start, details on
demand) is inspired by claude-mem. This is a small, separate implementation
for one workflow: no database, no background service, no model calls. It
reads the workflow state the agents already write and keeps a compact,
human-readable digest the owner can open and edit.

    memory_cli.py build                 rebuild <state>/memory/ from the state folder
    memory_cli.py inject [--hook]       print the session-start digest
    memory_cli.py search TERM...        find past items, notes and learnings
    memory_cli.py note "text"           save a note on purpose (<private>...</private> is removed)
    memory_cli.py show ITEM-ID          full record for one past item

Files (all inside the gitignored state folder):
    memory/items.jsonl   one line per item: week, type, slot, pillar, title, hook, status, approval
    memory/notes.md      notes saved on purpose, newest last
    memory/digest.md     what `inject` prints, also readable by routines
"""
from __future__ import annotations

import datetime as _dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

PRIVATE = re.compile(r"<private>.*?</private>", re.S | re.I)
RECENT_WEEKS = 8
DIGEST_TOPICS = 12
DIGEST_NOTES = 5


def mem_dir(root: pathlib.Path) -> pathlib.Path:
    return root / "memory"


def first_line(text: str) -> str:
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line[:160]
    return ""


def performance(root: pathlib.Path) -> dict:
    """Reactions, comments and reposts per item from post-log.md, where filled in."""
    out = {}
    log = root / "post-log.md"
    if not log.is_file():
        return out
    header = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not header:
            header = [c.lower() for c in cells]
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        row = dict(zip(header, cells))
        item = row.get("item", "")
        if not item:
            continue

        def num(key):
            m = re.match(r"\d+", row.get(key, "") or "")
            return int(m.group(0)) if m else None
        out[item] = {k: num(k) for k in ("reactions", "comments", "reposts")}
    return out


def learnings(root: pathlib.Path) -> dict:
    out = {"keep": [], "stop": [], "test": []}
    path = root / "learnings.md"
    if not path.is_file():
        return out
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        low = line.lower()
        if low.startswith("## keep"):
            current = "keep"
        elif low.startswith("## stop"):
            current = "stop"
        elif low.startswith("## test"):
            current = "test"
        elif low.startswith("## "):
            current = None
        elif current and line.strip().startswith(("-", "*")) and line.strip("-* ").strip():
            out[current].append(line.strip("-* ").strip())
    return out


def build(root: pathlib.Path) -> list[dict]:
    perf = performance(root)
    records = []
    for path in wf_state.find_items(root):
        meta, body = wf_state.read_item(path)
        public = wf_state.public_text(body)
        rec = {
            "id": path.stem,
            "week": meta.get("week", ""),
            "type": meta.get("type", ""),
            "slot": meta.get("slot", ""),
            "pillar": meta.get("pillar", ""),
            "title": meta.get("title", ""),
            "hook": first_line(public.get("post", "") or public.get("article", "")),
            "status": meta.get("status", ""),
            "approved": bool(wf_state.active_approval(root, path.stem)),
        }
        if path.stem in perf:
            rec["results"] = perf[path.stem]
        records.append(rec)
    records.sort(key=lambda r: (r["week"], r["id"]))
    d = mem_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    with (d / "items.jsonl").open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    (d / "digest.md").write_text(digest(root, records), encoding="utf-8")
    return records


def load_items(root: pathlib.Path) -> list[dict]:
    path = mem_dir(root) / "items.jsonl"
    if not path.is_file():
        return build(root)
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def notes(root: pathlib.Path) -> list[str]:
    path = mem_dir(root) / "notes.md"
    if not path.is_file():
        return []
    return [line[2:].strip() for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("- ")]


def score(rec: dict) -> int:
    r = rec.get("results") or {}
    return (r.get("reactions") or 0) + 2 * (r.get("comments") or 0) + 3 * (r.get("reposts") or 0)


def digest(root: pathlib.Path, records: list[dict]) -> str:
    owner = wf_state.owner_name(root)
    weeks = sorted({r["week"] for r in records if r["week"]})[-RECENT_WEEKS:]
    used = [r for r in records if r["week"] in weeks and r["status"] not in ("idea", "dropped")]
    lines = [f"# Workflow memory for {owner}", ""]
    lines.append("## Topics planned or used recently (don't repeat the angle)")
    if used:
        for r in used[-DIGEST_TOPICS:]:
            lines.append(f"- {r['week']} {r['slot'] or r['type']}: {r['title'] or r['hook']} [{r['status']}]")
    else:
        lines.append("- none yet")
    ranked = sorted((r for r in records if r.get("results")), key=score, reverse=True)[:3]
    lines += ["", "## What performed best (from post-log)"]
    lines += [f"- {r['id']}: {r['title'] or r['hook']} ({r['pillar'] or r['slot']})" for r in ranked] or \
        ["- no results logged yet"]
    learn = learnings(root)
    lines += ["", "## Learnings the owner agreed"]
    lines += [f"- keep: {x}" for x in learn["keep"]] + [f"- stop: {x}" for x in learn["stop"]] or ["- none yet"]
    if learn["test"]:
        lines.append(f"- testing next: {learn['test'][0]}")
    waiting = [r for r in records if r["status"] == "reviewed"]
    planned = [r for r in records if r["status"] == "planned"]
    lines += ["", "## Waiting on the owner"]
    lines += [f"- text approval: {r['id']} {r['title']}" for r in waiting]
    if planned and wf_state.plan_gate_on(root):
        lines.append(f"- plan approval: week of {planned[-1]['week']}")
    if not waiting and not planned:
        lines.append("- nothing")
    recent_notes = notes(root)[-DIGEST_NOTES:]
    if recent_notes:
        lines += ["", "## Notes saved on purpose"] + [f"- {n}" for n in recent_notes]
    lines += ["", "Details: memory_cli.py search <words> or memory_cli.py show <ITEM-ID>."]
    return "\n".join(lines) + "\n"


def cmd_inject(root: pathlib.Path, hook: bool) -> int:
    if not root.is_dir():
        text = "LinkedIn workflow: no state folder yet. Run /setup."
    else:
        build(root)
        text = (mem_dir(root) / "digest.md").read_text(encoding="utf-8")
    if hook:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": text}}))
    else:
        print(text, end="")
    return 0


def cmd_search(root: pathlib.Path, terms: list[str]) -> int:
    words = [t.lower() for t in terms if t.strip()]
    if not words:
        print("Give one or more words to search for.", file=sys.stderr)
        return 2
    hits = 0
    for rec in load_items(root):
        hay = " ".join(str(v) for v in rec.values()).lower()
        if all(w in hay for w in words):
            hits += 1
            print(f"item  {rec['id']} {rec['week']} {rec['slot']} [{rec['status']}] {rec['title'] or rec['hook']}")
    for note in notes(root):
        if all(w in note.lower() for w in words):
            hits += 1
            print(f"note  {note}")
    for kind, rows in learnings(root).items():
        for row in rows:
            if all(w in row.lower() for w in words):
                hits += 1
                print(f"learn {kind}: {row}")
    if not hits:
        print("No matches.")
    return 0


def cmd_note(root: pathlib.Path, text: str) -> int:
    clean = re.sub(r"\s+", " ", PRIVATE.sub("", text)).strip()
    if not clean:
        print("Nothing to save after removing private parts.", file=sys.stderr)
        return 2
    d = mem_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    path = d / "notes.md"
    if not path.exists():
        path.write_text("# Notes saved on purpose\n\n", encoding="utf-8")
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"- {_dt.date.today().isoformat()} {clean}\n")
    build(root)
    print("Saved.")
    return 0


def cmd_show(root: pathlib.Path, item_id: str) -> int:
    for rec in load_items(root):
        if rec["id"].lower() == item_id.lower():
            print(json.dumps(rec, indent=2, ensure_ascii=False))
            return 0
    print(f"No item {item_id} in memory.", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    root = wf_state.state_dir()
    cmd, rest = argv[0], argv[1:]
    if cmd == "build":
        if not root.is_dir():
            return 0
        recs = build(root)
        if "--quiet" not in rest:
            print(f"Memory rebuilt: {len(recs)} items.")
        return 0
    if cmd == "inject":
        return cmd_inject(root, "--hook" in rest)
    if cmd == "search":
        return cmd_search(root, rest)
    if cmd == "note" and rest:
        return cmd_note(root, " ".join(rest))
    if cmd == "show" and rest:
        return cmd_show(root, rest[0])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
