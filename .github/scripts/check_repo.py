#!/usr/bin/env python3
"""Repository checks run in CI for the Sealquill plugin.

1. No credentials or private state files are tracked.
2. Every skill, agent and command file has front matter with a name or
   description, and every skill's name matches its folder.
3. Every relative link in a Markdown file points at a file that exists.
4. The plugin folder meets the Claude plugin directory's file rules
   (README length, licence, file count and sizes, file types and names).
5. Every `script.py subcommand` that a command, skill or agent tells Claude
   to run names a script and a subcommand that exist.
6. The version is the same in plugin.json, marketplace.json, the README,
   the guide and the newest CHANGELOG entry.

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


IMAGE_OR_FONT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ttf", ".otf", ".woff", ".woff2"}
NOT_SHIPPED = re.compile(r"^(\.github/|tests/|\.gitignore$|\.gitattributes$)")
WINDOWS_NAMES = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


def readme_words(text: str) -> int:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", text))


def check_directory_rules(files) -> list[str]:
    """The developer portal's file checks (claude.com/docs/plugins/pre-submission-checklist)."""
    problems = []
    readme = PLUGIN / "README.md"
    if not readme.exists() or readme_words(readme.read_text(encoding="utf-8")) < 40:
        problems.append("README.md: missing or under 40 words outside code blocks (blocks submission)")
    if not (PLUGIN / "LICENSE").exists():
        problems.append("LICENSE: missing (blocks submission)")
    shipped = [f for f in files if not NOT_SHIPPED.search(f.relative_to(PLUGIN).as_posix())]
    if len(shipped) > 512:
        problems.append(f"{len(shipped)} files ship in the plugin; over 512 holds it for a reviewer")
    seen = {}
    for f in files:
        rel = f.relative_to(PLUGIN).as_posix()
        size = f.stat().st_size
        if size > 5 * 1024 * 1024:
            problems.append(f"{rel}: over 5 MiB (validation stops)")
        for part in rel.split("/"):
            stem = part.split(".")[0].lower()
            if ":" in part or part.endswith((".", " ")) or stem in WINDOWS_NAMES:
                problems.append(f"{rel}: name not valid on Windows (validation stops)")
            if part in {".DS_Store", "Thumbs.db", "desktop.ini", "__MACOSX"}:
                problems.append(f"{rel}: system file (blocks submission)")
        low = rel.lower()
        if low in seen and seen[low] != rel:
            problems.append(f"{rel}: differs from {seen[low]} only by capitals (validation stops)")
        seen[low] = rel
        if NOT_SHIPPED.search(rel):
            continue
        if f.suffix.lower() not in IMAGE_OR_FONT:
            if size > 256 * 1024:
                problems.append(f"{rel}: over 256 KiB (held for a reviewer)")
            try:
                f.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                problems.append(f"{rel}: binary file that isn't an image or font (held for a reviewer)")
    if (PLUGIN / "bin").exists():
        problems.append("bin/: a top-level bin folder stops claude.ai and Cowork from installing the plugin")
    return problems


SCRIPT_CALL = re.compile(r"([a-z_]+\.py)\s+([a-z][a-z-]*)")
CODE = re.compile(r"```[a-z]*\n(.*?)```|`([^`\n]+)`", re.S)
PROSE_WORDS = {"only"}  # words that follow a script name in a file tree, not subcommands


def check_script_calls() -> list[str]:
    scripts = {p.name: p for p in PLUGIN.glob("skills/*/scripts/*.py")}
    docs = [*PLUGIN.glob("commands/*.md"), *PLUGIN.glob("agents/*.md"), *PLUGIN.glob("skills/**/*.md")]
    helps: dict[str, str] = {}
    problems = []
    for md in sorted(docs):
        text = md.read_text(encoding="utf-8")
        for m in CODE.finditer(text):
            for s, sub in SCRIPT_CALL.findall(m.group(1) or m.group(2)):
                rel = md.relative_to(PLUGIN)
                if s not in scripts:
                    problems.append(f"{rel}: names {s}, which isn't in any skills/*/scripts folder")
                    continue
                if sub in PROSE_WORDS:
                    continue
                if s not in helps:
                    r = subprocess.run([sys.executable, "-I", str(scripts[s]), "--help"], capture_output=True,
                                       text=True, timeout=60, env={"LINKEDIN_STATE_DIR": "/nonexistent-state",
                                                                   "PATH": "/usr/bin:/bin"})
                    helps[s] = r.stdout + r.stderr
                choices = re.search(r"\{([a-z0-9_,-]+)\}", helps[s])
                if choices and sub not in choices.group(1).split(","):
                    problems.append(f"{rel}: `{s} {sub}`, but {s} has no subcommand {sub}")
    return sorted(set(problems))


def check_versions() -> list[str]:
    import json
    found = {}
    found["plugin.json"] = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())["version"]
    market = json.loads((PLUGIN / ".claude-plugin/marketplace.json").read_text())
    found["marketplace.json metadata"] = market.get("metadata", {}).get("version")
    found["marketplace.json entry"] = market["plugins"][0].get("version")
    for name, pattern in (("README.md", r"[Vv]ersion:?\s*\**\s*(\d+\.\d+\.\d+)"),
                          ("docs/GUIDE.md", r"\(version (\d+\.\d+\.\d+)\)"),
                          ("CHANGELOG.md", r"^## \[(\d+\.\d+\.\d+)\]")):
        m = re.search(pattern, (PLUGIN / name).read_text(encoding="utf-8"), re.M)
        found[name] = m.group(1) if m else None
    want = found["plugin.json"]
    return [f"{k}: version {v}, plugin.json says {want}" for k, v in found.items() if v != want]


def main() -> int:
    files = [f for f in tracked_files() if f.exists()]
    checks = {
        "no credentials or private files": check_secrets(files),
        "skill, agent and command front matter": check_front_matter(),
        "relative Markdown links": check_links(files),
        "plugin directory file rules": check_directory_rules(files),
        "script calls in commands, skills and agents": check_script_calls(),
        "one version everywhere": check_versions(),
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
