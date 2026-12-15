#!/usr/bin/env python3
"""Repository checks run in CI for the LinkedIn Content Workflow plugin.

1. No credentials or private state files are tracked.
2. Every skill, agent and command file has front matter with a name or
   description, and every skill's name matches its folder.
3. Every relative link in a Markdown file points at a file that exists.

Run from the repository root: python3 .github/scripts/check_repo.py
Exits 1 and lists every problem when a check fails.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),              # OpenAI-style keys
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),          # Anthropic keys
    re.compile(r"apify_api_[A-Za-z0-9]{20,}"),         # Apify tokens
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),         # GitHub tokens
    re.compile(r"AKIA[0-9A-Z]{16}"),                   # AWS access keys
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]
PRIVATE_PATHS = re.compile(r"(^|/)(\.env|linkedin-state/|approvals\.jsonl$|denylist\.txt$)")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def tracked_files() -> list[pathlib.Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [ROOT / p for p in out.decode().split("\0") if p]


def check_secrets(files) -> list[str]:
    problems = []
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if PRIVATE_PATHS.search(rel) and "/templates/" not in rel and not rel.endswith(".example"):
            problems.append(f"{rel}: private file is tracked")
            continue
        if f.suffix.lower() in {".png", ".jpg", ".ttf", ".otf", ".mp4", ".pdf", ".woff2"}:
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                problems.append(f"{rel}: looks like a credential ({pat.pattern[:20]})")
    return problems


def front_matter(path: pathlib.Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    fields = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            fields[m.group(1)] = m.group(2).strip().strip('"')
    return fields


def check_front_matter() -> list[str]:
    problems = []
    for skill in sorted(PLUGIN.glob("skills/*/SKILL.md")):
        fm = front_matter(skill)
        rel = skill.relative_to(ROOT)
        if fm is None:
            problems.append(f"{rel}: no front matter")
        elif fm.get("name") != skill.parent.name:
            problems.append(f"{rel}: name '{fm.get('name')}' doesn't match folder '{skill.parent.name}'")
        elif not fm.get("description"):
            problems.append(f"{rel}: no description")
    for kind in ("agents", "commands"):
        for f in sorted(PLUGIN.glob(f"{kind}/*.md")):
            fm = front_matter(f)
            if fm is None or not fm.get("description"):
                problems.append(f"{f.relative_to(ROOT)}: front matter needs a description")
    return problems


def check_links(files) -> list[str]:
    problems = []
    for f in files:
        if f.suffix != ".md":
            continue
        text = re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S)
        text = re.sub(r"`[^`\n]*`", "", text)  # links shown as code are examples, not links
        for target in LINK.findall(text):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            if not path:
                continue
            if not (f.parent / path).exists():
                problems.append(f"{f.relative_to(ROOT)}: broken link {target}")
    return problems


def main() -> int:
    files = [f for f in tracked_files() if f.exists()]
    checks = {
        "no credentials or private files": check_secrets(files),
        "skill, agent and command front matter": check_front_matter(),
        "relative Markdown links": check_links(files),
    }
    failed = False
    for name, problems in checks.items():
        if problems:
            failed = True
            print(f"FAIL  {name}")
            for p in problems:
                print(f"      {p}")
        else:
            print(f"PASS  {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
