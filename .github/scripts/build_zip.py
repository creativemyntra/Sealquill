#!/usr/bin/env python3
"""Build the zip to upload in the Claude app (Customize > Plugins > Add > Upload plugin).

The zip holds one top-level folder, sealquill/, with .claude-plugin/plugin.json
inside it, which is one of the two layouts the app accepts. Only files tracked
in git go in, and the repository's own CI and tests are left out, so the zip
is exactly what a user needs. The script then checks the zip against the
upload rules (manifest place, no system files, 200 MB and 5,000 files) and,
when Claude Code is installed, runs `claude plugin validate` on its contents.

Run from the repository root:
    python3 .github/scripts/build_zip.py            # writes dist/sealquill-<version>.zip
    python3 .github/scripts/build_zip.py --out FILE
Exits 1 and says why when a check fails.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
LEFT_OUT = (".github/", "tests/", ".gitignore", ".gitattributes")
SYSTEM_FILES = {".DS_Store", "Thumbs.db", "desktop.ini", "__MACOSX"}
MAX_BYTES = 200 * 1024 * 1024
MAX_FILES = 5000


def shipped_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    names = [n for n in out.decode().split("\0") if n]
    return sorted(n for n in names if not n.startswith(LEFT_OUT) and n not in LEFT_OUT and (ROOT / n).is_file())


def build(out: pathlib.Path, name: str) -> list[str]:
    files = shipped_files()
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(ROOT / rel, f"{name}/{rel}")
    return files


def check(out: pathlib.Path, name: str) -> list[str]:
    problems = []
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        tops = {n.split("/", 1)[0] for n in names}
        if tops != {name}:
            problems.append(f"the zip should hold one top-level folder {name}/, it holds {sorted(tops)}")
        if f"{name}/.claude-plugin/plugin.json" not in names:
            problems.append("plugin.json is not at <folder>/.claude-plugin/plugin.json")
        if any(part in SYSTEM_FILES for n in names for part in n.split("/")):
            problems.append("the zip holds a macOS or Windows system file")
        if len(names) > MAX_FILES:
            problems.append(f"{len(names)} files; the upload takes at most {MAX_FILES}")
        if out.stat().st_size > MAX_BYTES:
            problems.append(f"{out.stat().st_size} bytes; the upload takes at most 200 MB")
        if any(n.startswith(f"{name}/bin/") for n in names):
            problems.append("a top-level bin/ folder stops claude.ai and Cowork from installing the plugin")
        claude = shutil.which("claude")
        if claude and not problems:
            with tempfile.TemporaryDirectory() as tmp:
                z.extractall(tmp)
                r = subprocess.run([claude, "plugin", "validate", str(pathlib.Path(tmp) / name)],
                                   capture_output=True, text=True, timeout=120)
                if r.returncode != 0:
                    problems.append("claude plugin validate failed:\n" + (r.stdout + r.stderr)[-2000:])
                else:
                    print("claude plugin validate: passed")
    return problems


def main() -> int:
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    name, version = manifest["name"], manifest["version"]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "dist" / f"{name}-{version}.zip")
    args = ap.parse_args()
    files = build(args.out, name)
    problems = check(args.out, name)
    if problems:
        print("FAIL")
        for p in problems:
            print("  " + p)
        return 1
    print(f"PASS  {args.out} ({len(files)} files, {args.out.stat().st_size // 1024} KB)")
    print("Upload it in the Claude app: Customize > Plugins > Add > Upload plugin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
