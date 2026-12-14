#!/usr/bin/env python3
"""Workflow memory: what the agents should remember across sessions.

The idea (capture, compress, store, re-inject at session start, details on
demand) is inspired by claude-mem. This is a small, separate implementation
for one workflow: no database, no background service, no model calls. It
reads the workflow state the agents already write and keeps a compact,
human-readable digest the owner can open and edit.

    memory_cli.py build                 rebuild <state>/memory/ from the state folder
    memory_cli.py inject [--hook]       print the session-start digest
    memory_cli.py search TERM... [--limit N] [--json]
                                        ranked search over past items, notes, learnings,
                                        grill answers and the owner's skill changes
    memory_cli.py note "text"           save a note on purpose (<private>...</private> is removed)
    memory_cli.py show ITEM-ID          full record for one past item

Files (all inside the gitignored state folder):
    memory/items.jsonl   one line per item: week, type, slot, pillar, title, hook, status, approval
    memory/notes.md      notes saved on purpose, newest last
    memory/digest.md     what `inject` prints, also readable by routines

Search ranks results with BM25 (the classic keyword ranking used by search
engines) over word stems, widens each word with config/search_synonyms.json,
and matches near-misspellings. It runs locally with no model calls and no
extra installs. It is keyword search made smarter, not meaning (embedding)
search: a word with no stem, synonym or spelling link to the text won't match.
"""
from __future__ import annotations

import datetime as _dt
import difflib
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

PRIVATE = re.compile(r"<private>.*?</private>", re.S | re.I)
RECENT_WEEKS = 8
DIGEST_TOPICS = 12
DIGEST_NOTES = 5
DIGEST_MAX_CHARS = 4000   # the digest is loaded into every session, so it stays short
SEARCH_LIMIT = 10
BM25_K1 = 1.2
BM25_B = 0.75
FUZZY_CUTOFF = 0.82
STOP_WORDS = frozenset("a an and are as at be by for from has have in into is it its of on or our "
                       "that the their this to was we were what when where which who will with you your".split())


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
    changes = skill_changes(root)
    if changes:
        skills = sorted({c["skill"] for c in changes})
        lines += ["", "## Skill changes the owner confirmed",
                  f"- {len(changes)} line(s) for: {', '.join(skills)}. Read "
                  "skill-overrides/<skill>.md before using that skill."]
    lines += ["", "Details: memory_cli.py search <words> or memory_cli.py show <ITEM-ID>."]
    text = "\n".join(lines) + "\n"
    if len(text) > DIGEST_MAX_CHARS:
        cut = text[:DIGEST_MAX_CHARS].rsplit("\n", 1)[0]
        text = cut + "\n- (digest cut to stay short; memory_cli.py search finds the rest)\n"
    return text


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


def skill_changes(root: pathlib.Path) -> list[dict]:
    """The owner's confirmed skill-change lines (written by skill_learning.py)."""
    out = []
    folder = root / "skill-overrides"
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^- (.+?) \((sc-[0-9a-f]{10})\)$", line.strip())
            if m:
                out.append({"skill": path.stem, "text": m.group(1), "id": m.group(2)})
    return out


def grill_answers(root: pathlib.Path) -> list[dict]:
    out = []
    for path in sorted((root / "weeks").glob("*/grill/*.md")) if (root / "weeks").is_dir() else []:
        question = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("Q: "):
                question = line[3:].strip()
            elif line.startswith("A: ") and question:
                out.append({"target": path.stem, "week": path.parent.parent.name,
                            "text": f"{question} {line[3:].strip()}", "q": question, "a": line[3:].strip()})
    return out


def stem(word: str) -> str:
    """A light suffix stripper: approvals, approved, approving -> approv."""
    for suffix in ("ational", "ization", "ations", "ation", "ments", "ment", "ness", "ings", "ing",
                   "ies", "ied", "ers", "er", "ed", "es", "ly", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            if suffix == "ies" or suffix == "ied":
                word += "y"
            break
    return word


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", (text or "").lower())
    out = []
    for w in words:
        w = w.replace("'", "")
        if w in STOP_WORDS:
            continue
        out.append(stem(w))
        if "-" in w:
            out += [stem(p) for p in w.split("-") if p and p not in STOP_WORDS]
    return out


def synonyms() -> dict[str, set[str]]:
    """config/search_synonyms.json: groups of words that mean the same here. Stemmed both ways."""
    path = wf_state.plugin_root() / "config" / "search_synonyms.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, set[str]] = {}
    for group in data.get("groups", []):
        stems = {t for word in group for t in tokens(word)}
        for t in stems:
            out.setdefault(t, set()).update(stems)
    return out


def documents(root: pathlib.Path) -> list[dict]:
    docs = []
    for rec in load_items(root):
        text = " ".join(str(rec.get(k, "")) for k in ("title", "hook", "pillar", "slot", "type", "week"))
        docs.append({"kind": "item", "line": f"{rec['id']} {rec['week']} {rec['slot']} [{rec['status']}] "
                                             f"{rec['title'] or rec['hook']}", "text": text, "id": rec["id"]})
    for n in notes(root):
        docs.append({"kind": "note", "line": n, "text": n})
    for kind, rows in learnings(root).items():
        for row in rows:
            docs.append({"kind": "learn", "line": f"{kind}: {row}", "text": row})
    for g in grill_answers(root):
        docs.append({"kind": "grill", "line": f"{g['target']}: {g['q']} -> {g['a']}", "text": g["text"]})
    for c in skill_changes(root):
        docs.append({"kind": "skill", "line": f"{c['skill']}: {c['text']} ({c['id']})", "text": c["text"]})
    return docs


def rank(docs: list[dict], query: list[str], limit: int = SEARCH_LIMIT) -> list[tuple[float, dict]]:
    """BM25 over stems. Each query word is widened with its synonyms and, when it appears nowhere,
    with the closest spellings in the text. A synonym or spelling match counts a little less than the
    word itself."""
    toks = [tokens(d["text"]) for d in docs]
    if not docs:
        return []
    avg = sum(len(t) for t in toks) / len(toks) or 1.0
    df: dict[str, int] = {}
    for t in toks:
        for w in set(t):
            df[w] = df.get(w, 0) + 1
    vocab = sorted(df)
    syn = synonyms()
    expanded = []   # [(stem, weight)] per query word
    for word in query:
        for q in tokens(word):
            terms = {q: 1.0}
            for s_ in syn.get(q, ()):
                terms.setdefault(s_, 0.7)
            if q not in df:
                for close in difflib.get_close_matches(q, vocab, n=2, cutoff=FUZZY_CUTOFF):
                    terms.setdefault(close, 0.6)
            expanded.append(terms)
    if not expanded:
        return []
    n = len(docs)
    scored = []
    for d, t in zip(docs, toks):
        counts: dict[str, int] = {}
        for w in t:
            counts[w] = counts.get(w, 0) + 1
        total, matched = 0.0, 0
        for terms in expanded:
            best = 0.0
            for term, weight in terms.items():
                f = counts.get(term, 0)
                if not f:
                    continue
                idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                part = idf * f * (BM25_K1 + 1) / (f + BM25_K1 * (1 - BM25_B + BM25_B * len(t) / avg))
                best = max(best, weight * part)
            if best:
                matched += 1
            total += best
        if total > 0:
            # Results that match every query word rank above ones that match some of them.
            total *= (1 + matched) / (1 + len(expanded))
            scored.append((round(total, 3), d))
    scored.sort(key=lambda x: -x[0])
    return scored[:limit]


def cmd_search(root: pathlib.Path, terms: list[str]) -> int:
    limit, as_json, words = SEARCH_LIMIT, False, []
    it = iter(terms)
    for t in it:
        if t == "--json":
            as_json = True
        elif t == "--limit":
            try:
                limit = max(1, int(next(it, "")))
            except ValueError:
                print("--limit takes a number.", file=sys.stderr)
                return 2
        elif t.strip():
            words.append(t)
    if not words:
        print("Give one or more words to search for.", file=sys.stderr)
        return 2
    hits = rank(documents(root), words, limit)
    if as_json:
        print(json.dumps([{"score": s, "kind": d["kind"], "text": d["line"]} for s, d in hits],
                         indent=2, ensure_ascii=False))
        return 0
    if not hits:
        print("No matches.")
    for s, d in hits:
        print(f"{d['kind']:<5} {s:>6.2f}  {d['line']}")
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
