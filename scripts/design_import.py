#!/usr/bin/env python3
"""Bring in a design skill the owner already made, as their own design skill.

Some owners have written their own design skill (a SKILL.md with their look,
layouts and quality bar). This puts it to work without copying it into the
plugin: it is staged in the state folder, the owner reads the summary, and it
goes into use only when they type `approve design-skill <ID>`.

    design_import.py stage --from PATH     PATH is a folder holding SKILL.md, or the SKILL.md itself
    design_import.py status [--json]       what is staged and what is in use
    design_import.py show --id ID          the staged SKILL.md, for the owner to read

Once approved, the files are in <state>/design-skill/imported/ and the
visual-designer agent reads them on every run, after the content rules and
before anything less strict. Approving a new brand guide later keeps them.
`revoke design-skill <ID>` takes them out of use (they are kept in
<state>/brand/versions/).

What is kept: Markdown, text, JSON, YAML, CSV and pictures (PNG, JPEG, WebP,
SVG), at most 60 files and 8 MB in all, no links and nothing outside the
folder. Scripts in an imported skill are kept only as text and never run by
the plugin: the plugin's own renderer draws every visual.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import re
import shutil
import sys
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

KEEP = {".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".png", ".jpg", ".jpeg", ".webp", ".svg"}
AS_TEXT = {".py", ".sh", ".js", ".ts"}   # kept as .txt so nothing can run them
MAX_FILES, MAX_BYTES = 60, 8 * 1024 * 1024
ID_RE = re.compile(r"^ds-[0-9a-f]{10}$")
FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
# Lines the owner should look at before approving: anything that reaches outside design.
WATCH = re.compile(r"\b(publish|schedule|post(?:s|ing)? (?:it|to)|send|approve|upload|api[_ ]?key|password|"
                   r"curl|wget|https?://)\b", re.I)


def base(root: pathlib.Path) -> pathlib.Path:
    return root / "brand" / "imports"


def live(root: pathlib.Path) -> pathlib.Path:
    return root / "design-skill" / "imported"


def _json(path: pathlib.Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def folder_sha(folder: pathlib.Path) -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in folder.rglob("*") if p.is_file() and p.name != "import.json"):
        h.update(str(f.relative_to(folder)).encode("utf-8") + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def frontmatter(text: str) -> dict:
    m = FRONT.match(text)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def stage(root: pathlib.Path, source: str) -> dict:
    src = pathlib.Path(source).expanduser()
    if src.is_file() and src.name.lower() == "skill.md":
        src = src.parent
    skill_md = src / "SKILL.md"
    if not src.is_dir() or not skill_md.is_file():
        raise SystemExit(f"No SKILL.md in {src}. Point --from at the skill's folder or its SKILL.md.")
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    meta = frontmatter(text)
    if not meta.get("name") or not meta.get("description"):
        raise SystemExit("SKILL.md needs front matter with a name and a description.")
    files, skipped, total = [], [], 0
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if f.is_symlink():
            skipped.append(f"{rel} (a link)")
            continue
        if not f.is_file():
            continue
        ext = f.suffix.lower()
        if ext not in KEEP and ext not in AS_TEXT:
            skipped.append(f"{rel} (type not kept)")
            continue
        size = f.stat().st_size
        if len(files) >= MAX_FILES or total + size > MAX_BYTES:
            raise SystemExit(f"The skill is too big to bring in (at most {MAX_FILES} files and 8 MB).")
        total += size
        files.append((f, rel, ext))
    stamp = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="microseconds")
    imp_id = "ds-" + hashlib.sha256(f"{src}|{stamp}|{len(files)}".encode("utf-8")).hexdigest()[:10]
    dest = base(root) / imp_id
    dest.mkdir(parents=True)
    kept = []
    for f, rel, ext in files:
        target = dest / rel
        if ext in AS_TEXT:
            target = target.with_name(target.name + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)
        kept.append(str(target.relative_to(dest)))
    watch = [f"{n}: {line.strip()[:120]}" for n, line in enumerate(text.splitlines(), 1) if WATCH.search(line)]
    record = {"id": imp_id, "name": meta["name"], "description": meta["description"][:300],
              "source": str(src), "made": stamp, "files": kept, "skipped": skipped,
              "watch": watch[:20], "sha": folder_sha(dest)}
    (dest / "import.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def staged(root: pathlib.Path) -> list:
    out = []
    for path in sorted(base(root).glob("ds-*/import.json")):
        rec = _json(path)
        if rec and ID_RE.match(rec.get("id", "")):
            out.append(rec)
    return sorted(out, key=lambda r: r.get("made", ""))


def in_use(root: pathlib.Path) -> Optional[dict]:
    return _json(live(root) / "import.json")


def _put_aside(root: pathlib.Path) -> str:
    cur = live(root)
    if not cur.is_dir():
        return ""
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = root / "brand" / "versions" / f"design-skill-{stamp}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(cur), str(dest))
    return dest.name


def apply(root: pathlib.Path, imp_id: str, session: str = "") -> str:
    """Called by the approval hook when the owner types `approve design-skill <ID>`."""
    if not ID_RE.match(imp_id):
        return f"NOT recorded: {imp_id} isn't a design skill import ID."
    folder = base(root) / imp_id
    rec = _json(folder / "import.json")
    if not rec:
        return f"NOT recorded: nothing staged as {imp_id}. Run design_import.py stage first."
    sha = folder_sha(folder)
    if sha != rec.get("sha"):
        return f"NOT recorded: the files in {imp_id} changed after they were staged. Stage the skill again."
    wf_state.append_approval(root, {"action": "approve", "kind": "design-skill", "id": f"design-skill-{imp_id}",
                                    "post_sha": sha, "session": session})
    kept = _put_aside(root)
    live(root).parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(folder, live(root))
    note = f" The one it replaces is kept as brand/versions/{kept}." if kept else ""
    return (f"Recorded {wf_state.owner_name(root)}'s approval of design skill {imp_id} ({rec['name']}). "
            f"The visual designer reads it from {live(root)} on every run.{note}")


def withdraw(root: pathlib.Path, imp_id: str) -> str:
    cur = in_use(root)
    if cur and cur.get("id") == imp_id:
        kept = _put_aside(root)
        return f" Design skill {imp_id} is out of use (kept as brand/versions/{kept})."
    return ""


def cmd_stage(root, args) -> int:
    rec = stage(root, args.source)
    print(f"Staged {rec['name']} as {rec['id']}: {len(rec['files'])} file(s) from {rec['source']}.")
    if rec["skipped"]:
        print("Left out: " + "; ".join(rec["skipped"]))
    if any(f.endswith((".py.txt", ".sh.txt", ".js.txt", ".ts.txt")) for f in rec["files"]):
        print("Scripts are kept as text only; the plugin never runs them. Its own renderer draws the visuals.")
    if rec["watch"]:
        print("Lines to read before approving (they reach beyond design):")
        for line in rec["watch"]:
            print(f"  {line}")
    print("The content rules and the approval of the final text still come first, whatever the skill says.")
    print(f"Nothing changes until the owner types: approve design-skill {rec['id']}")
    return 0


def cmd_status(root, args) -> int:
    cur = in_use(root)
    rows = staged(root)
    if args.json:
        print(json.dumps({"in_use": cur, "staged": rows}, indent=2))
        return 0
    print(f"In use: {cur['name']} ({cur['id']})" if cur else "In use: none")
    for r in rows:
        if not cur or r["id"] != cur.get("id"):
            print(f"  staged {r['id']}  {r['name']}  waiting for: approve design-skill {r['id']}")
    return 0


def cmd_show(root, args) -> int:
    if not ID_RE.match(args.id) or not (base(root) / args.id / "SKILL.md").is_file():
        raise SystemExit(f"Nothing staged as {args.id}.")
    print((base(root) / args.id / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
    return 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--from", dest="source", required=True)
    st = sub.add_parser("status")
    st.add_argument("--json", action="store_true")
    sh = sub.add_parser("show")
    sh.add_argument("--id", required=True)
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    return {"stage": cmd_stage, "status": cmd_status, "show": cmd_show}[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
