#!/usr/bin/env python3
"""Setup steps behind the /setup wizard, plus the health check.

Every command writes only to the local state folder (LINKEDIN_STATE_DIR, else
./linkedin-state). Nothing here posts, schedules or commits anything.

    setup_wizard.py status                      which setup sections are done
    setup_wizard.py profile --owner NAME [--linkedin-url URL] [--timezone TZ]
    setup_wizard.py connectors --scheduler publora|none --scraper apify|none
    setup_wizard.py voice --check               is voice-profile.md filled in?
    setup_wizard.py story --check               is story-bank.md started?
    setup_wizard.py names --add NAME [--add NAME ...] | --none
    setup_wizard.py pillars --focus TEXT --pillar TEXT [--pillar TEXT ...]
    setup_wizard.py phrases --add PHRASE [...]  extra banned phrases (only tightens)
    setup_wizard.py workflow --posts-per-week N --days Mon,Wed,Fri --times 08:30
                             --channel publora|manual
    setup_wizard.py routines --enable NAME[,NAME] | --none
    setup_wizard.py mark SECTION                record a section as done
    setup_wizard.py doctor                      health check (exit 1 on any FAIL)

Rule switches and gates are not set here. Only the owner changes them, by
typing `rule <name> on|off`, `gate plan|learnings on|off` or
`hashtags <min> <max>` in the chat, where the approval hook records them.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lint_content  # noqa: E402
import wf_state  # noqa: E402

SECTIONS = ["profile", "connectors", "voice", "story", "names", "pillars", "workflow", "routines", "health"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
ROUTINES = {
    "reach-review": "weekly: logs last week's results and proposes learnings",
    "weekly-plan": "weekly: release watch, trend scan and the week plan, stopping at plan approval",
    "draft-batch": "weekly, after plan approval: drafts, visuals and the review pack, stopping at text approval",
}
TEMPLATE_MARK = re.compile(r"^status:\s*template\s*$", re.M)


def ensure_state(root: pathlib.Path) -> None:
    if not (root / "profile.json").exists():
        subprocess.run([sys.executable, "-I", str(pathlib.Path(__file__).with_name("state_cli.py")), "init"],
                       check=False, capture_output=True, text=True, encoding="utf-8")
    if not (root / "profile.json").exists():
        root.mkdir(parents=True, exist_ok=True)
        shutil.copy(wf_state.plugin_root() / "config" / "templates" / "profile.json", root / "profile.json")


def save(root: pathlib.Path, update) -> dict:
    """Apply update(profile) and save, keeping rule switches and gates as they were."""
    profile = wf_state.load_profile(root)
    rules = json.loads(json.dumps(profile["rules"]))
    gates = dict(profile["workflow"]["gates"])
    update(profile)
    profile["rules"] = rules
    profile["workflow"]["gates"] = gates
    wf_state.save_profile(root, profile)
    return profile


def mark(profile: dict, section: str) -> None:
    profile.setdefault("setup", {})[section] = True


def filled(path: pathlib.Path) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    return not TEMPLATE_MARK.search(text) and len(text.strip()) > 200


def section_state(root: pathlib.Path) -> dict:
    profile = wf_state.load_profile(root)
    done = profile.get("setup", {})
    return {
        "profile": bool(profile["owner_name"]),
        "connectors": bool(profile["connectors"].get("scheduler") and profile["connectors"].get("scraper")),
        "voice": filled(root / "voice-profile.md"),
        "story": filled(root / "story-bank.md"),
        "names": (root / "denylist.txt").is_file(),
        "pillars": bool(profile.get("focus") and profile.get("pillars")),
        "workflow": bool(profile["workflow"].get("days") and profile["workflow"].get("publish_channel")),
        "routines": bool(done.get("routines")),
        "health": bool(done.get("health")),
    }


def cmd_status(root, _args) -> int:
    ensure_state(root)
    state = section_state(root)
    nxt = next((s for s in SECTIONS if not state[s]), None)
    print(f"Setup for {wf_state.owner_name(root)} in {root}")
    for name in SECTIONS:
        print(f"  [{'x' if state[name] else ' '}] {name}")
    print(f"Next section: {nxt}" if nxt else "All sections done.")
    return 0


def cmd_profile(root, args) -> int:
    ensure_state(root)
    if not args.owner.strip():
        print("The owner name can't be empty.", file=sys.stderr)
        return 2
    if args.linkedin_url and not re.match(r"^https://(www\.)?linkedin\.com/in/[\w%-]+/?$", args.linkedin_url):
        print("The LinkedIn URL should look like https://www.linkedin.com/in/your-handle", file=sys.stderr)
        return 2

    def up(p):
        p["owner_name"] = args.owner.strip()
        if args.linkedin_url:
            p["linkedin_url"] = args.linkedin_url
        if args.timezone:
            p["timezone"] = args.timezone
        mark(p, "profile")
    save(root, up)
    print(f"Profile saved for {args.owner.strip()}.")
    return 0


def cmd_connectors(root, args) -> int:
    ensure_state(root)

    def up(p):
        p["connectors"] = {"scheduler": args.scheduler, "scraper": args.scraper}
        if args.scheduler == "none" and p["workflow"].get("publish_channel") in ("", "publora"):
            p["workflow"]["publish_channel"] = "manual"
        mark(p, "connectors")
    save(root, up)
    print(f"Connectors recorded: scheduler {args.scheduler}, scraper {args.scraper}.")
    if args.scheduler == "none":
        print("Without a scheduler, approved posts are handed to you to post by hand.")
    if args.scraper == "none":
        print("Without a scraper, the reach review asks you to paste reactions and comments.")
    return 0


def cmd_check_file(name: str):
    def run(root, _args) -> int:
        ensure_state(root)
        path = root / name
        if filled(path):
            save(root, lambda p: mark(p, name.split("-")[0] if name != "story-bank.md" else "story"))
            print(f"{name} is filled in.")
            return 0
        print(f"{name} still looks like the template. Fill it in, then change 'status: template' "
              "to 'status: filled'.")
        return 1
    return run


def cmd_names(root, args) -> int:
    ensure_state(root)
    path = root / "denylist.txt"
    if not path.exists():
        shutil.copy(wf_state.plugin_root() / "config" / "templates" / "denylist.txt", path)
    existing = {n.lower() for n in lint_content.load_denylist(root)[0]}
    added = []
    with path.open("a", encoding="utf-8") as fh:
        for name in args.add or []:
            name = name.strip()
            if name and not name.startswith("#") and name.lower() not in existing:
                fh.write(name + "\n")
                existing.add(name.lower())
                added.append(name)
    save(root, lambda p: mark(p, "names"))
    count = len(lint_content.load_denylist(root)[0])
    print(f"Blocked-names list ready at {path}: {len(added)} added, {count} in total.")
    return 0


def cmd_pillars(root, args) -> int:
    ensure_state(root)
    pillars = [p.strip() for p in args.pillar if p.strip()]
    if not args.focus.strip() or not pillars:
        print("Give a focus and at least one pillar.", file=sys.stderr)
        return 2

    def up(p):
        p["focus"] = args.focus.strip()
        p["pillars"] = pillars
        mark(p, "pillars")
    save(root, up)
    print(f"Focus and {len(pillars)} pillars saved.")
    return 0


def cmd_phrases(root, args) -> int:
    ensure_state(root)
    profile = wf_state.load_profile(root)
    extra = list(profile["rules"].get("extra_banned_phrases") or [])
    for phrase in args.add:
        phrase = phrase.strip()
        if phrase and phrase.lower() not in {e.lower() for e in extra}:
            extra.append(phrase)
    profile["rules"]["extra_banned_phrases"] = extra
    wf_state.save_profile(root, profile)
    print(f"{len(extra)} extra banned phrases.")
    return 0


def cmd_workflow(root, args) -> int:
    ensure_state(root)
    days = [d.strip().title()[:3] for d in args.days.split(",") if d.strip()]
    bad = [d for d in days if d not in DAYS]
    times = [t.strip() for t in args.times.split(",") if t.strip()]
    if bad or not days:
        print(f"Days must be from {', '.join(DAYS)}.", file=sys.stderr)
        return 2
    if not times or any(not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", t) for t in times):
        print("Times must be 24-hour HH:MM, comma separated.", file=sys.stderr)
        return 2
    if not 1 <= args.posts_per_week <= 14:
        print("Posts per week must be between 1 and 14.", file=sys.stderr)
        return 2

    def up(p):
        p["workflow"].update({"posts_per_week": args.posts_per_week, "days": days, "times": times,
                              "publish_channel": args.channel})
        mark(p, "workflow")
    profile = save(root, up)
    gates = profile["workflow"]["gates"]
    print(f"Workflow saved: {args.posts_per_week} posts a week on {', '.join(days)} at {', '.join(times)}, "
          f"published via {args.channel}.")
    print("Gates: plan " + ("on" if gates.get("plan") else "off") + ", text on (always), learnings "
          + ("on" if gates.get("learnings") else "off") + ".")
    return 0


def cmd_routines(root, args) -> int:
    ensure_state(root)
    chosen = [] if args.none else [r.strip() for r in (args.enable or "").split(",") if r.strip()]
    unknown = [r for r in chosen if r not in ROUTINES]
    if unknown:
        print(f"Unknown routines: {', '.join(unknown)}. Choose from {', '.join(ROUTINES)}.", file=sys.stderr)
        return 2

    def up(p):
        p["routines"] = chosen
        mark(p, "routines")
    save(root, up)
    print("Routines recorded: " + (", ".join(chosen) or "none") +
          ". Set them up in your scheduler with the prompts in docs/ROUTINES.md.")
    return 0


def cmd_mark(root, args) -> int:
    ensure_state(root)
    if args.section not in SECTIONS:
        print(f"Unknown section. Choose from {', '.join(SECTIONS)}.", file=sys.stderr)
        return 2
    save(root, lambda p: mark(p, args.section))
    print(f"Marked {args.section} as done.")
    return 0


def doctor(root: pathlib.Path) -> list[tuple[str, str, str]]:
    """Return (level, check, detail) rows. Level is PASS, WARN or FAIL."""
    rows = []

    def add(ok, check, detail="", warn=False):
        rows.append(("PASS" if ok else ("WARN" if warn else "FAIL"), check, detail))

    plugin = wf_state.plugin_root()
    add(sys.version_info >= (3, 9), "Python 3.9 or newer", sys.version.split()[0])
    try:
        json.loads((plugin / "config" / "rules.json").read_text(encoding="utf-8"))
        add(True, "rules.json parses")
    except (OSError, ValueError) as exc:
        add(False, "rules.json parses", str(exc))
    try:
        hooks = json.loads((plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        missing = []
        for groups in hooks.get("hooks", {}).values():
            for group in groups:
                for hook in group.get("hooks", []):
                    for script in re.findall(r"scripts/([\w.]+\.py)", hook.get("command", "")):
                        if not (plugin / "scripts" / script).is_file():
                            missing.append(script)
        add(not missing, "hooks.json scripts present", ", ".join(missing))
    except (OSError, ValueError) as exc:
        add(False, "hooks.json parses", str(exc))
    broken = []
    for script in sorted((plugin / "scripts").glob("*.py")):
        try:
            compile(script.read_text(encoding="utf-8"), str(script), "exec")
        except SyntaxError as exc:
            broken.append(f"{script.name}: {exc}")
    add(not broken, "hook scripts compile", "; ".join(broken))

    rules = lint_content.load_rules(root)
    bad = lint_content.lint_text("We cut review time by 40% in May.", "post", rules, [])
    good = lint_content.lint_text("A clear plan helps the team.", "post", rules, [])
    sw = rules.get("switches", {})
    expect_bad = bool(sw.get("dates", False) or sw.get("quantities", False))
    add((any(f["severity"] == "error" for f in bad) == expect_bad)
        and not any(f["severity"] == "error" for f in good), "rule check self-test")

    add(root.is_dir(), "state folder exists", str(root))
    profile_path = root / "profile.json"
    try:
        if profile_path.is_file():
            json.loads(profile_path.read_text(encoding="utf-8"))
        add(profile_path.is_file(), "profile.json present and valid", str(profile_path))
    except ValueError as exc:
        add(False, "profile.json present and valid", str(exc))
    profile = wf_state.load_profile(root)
    state = section_state(root)
    add(state["profile"], "owner name set", profile["owner_name"])
    add((root / "denylist.txt").is_file(), "blocked-names list exists",
        "publishing stays blocked until it does")
    add(state["voice"], "voice profile filled in", "", warn=True)
    add(state["story"], "story bank started", "", warn=True)
    add(state["pillars"], "focus and pillars set", "", warn=True)
    add(state["workflow"], "workflow plan set", "", warn=True)
    add(state["connectors"], "connectors recorded", "", warn=True)
    gates = profile["workflow"]["gates"]
    add(gates.get("text") is True, "text approval gate on")

    try:
        inside = subprocess.run(["git", "-C", str(root.parent), "rev-parse", "--is-inside-work-tree"],
                                capture_output=True, text=True, encoding="utf-8", timeout=10)
        if inside.returncode == 0 and inside.stdout.strip() == "true":
            ignored = subprocess.run(["git", "-C", str(root.parent), "check-ignore", "-q", str(root)],
                                     capture_output=True, timeout=10)
            add(ignored.returncode == 0, "state folder is gitignored",
                "add it to .gitignore so personal data is never committed")
        else:
            add(True, "state folder is outside a git repository")
    except (OSError, subprocess.SubprocessError):
        add(True, "git not available; skipped the gitignore check", warn=True)
    return rows


def cmd_doctor(root, _args) -> int:
    rows = doctor(root)
    for level, check, detail in rows:
        print(f"{level:4}  {check}" + (f"  ({detail})" if detail else ""))
    fails = [r for r in rows if r[0] == "FAIL"]
    if not fails and root.is_dir() and (root / "profile.json").is_file():
        save(root, lambda p: mark(p, "health"))
    print("Health check: " + ("FAIL" if fails else "PASS") +
          f" ({len(fails)} failed, {sum(r[0] == 'WARN' for r in rows)} warnings)")
    return 1 if fails else 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    a = sub.add_parser("profile")
    a.add_argument("--owner", required=True)
    a.add_argument("--linkedin-url")
    a.add_argument("--timezone")
    c = sub.add_parser("connectors")
    c.add_argument("--scheduler", choices=["publora", "none"], required=True)
    c.add_argument("--scraper", choices=["apify", "none"], required=True)
    for name in ("voice", "story"):
        v = sub.add_parser(name)
        v.add_argument("--check", action="store_true", required=True)
    n = sub.add_parser("names")
    g = n.add_mutually_exclusive_group(required=True)
    g.add_argument("--add", action="append")
    g.add_argument("--none", action="store_true")
    pl = sub.add_parser("pillars")
    pl.add_argument("--focus", required=True)
    pl.add_argument("--pillar", action="append", required=True)
    ph = sub.add_parser("phrases")
    ph.add_argument("--add", action="append", required=True)
    w = sub.add_parser("workflow")
    w.add_argument("--posts-per-week", type=int, default=3)
    w.add_argument("--days", required=True)
    w.add_argument("--times", required=True)
    w.add_argument("--channel", choices=["publora", "manual"], required=True)
    r = sub.add_parser("routines")
    rg = r.add_mutually_exclusive_group(required=True)
    rg.add_argument("--enable")
    rg.add_argument("--none", action="store_true")
    m = sub.add_parser("mark")
    m.add_argument("section")
    sub.add_parser("doctor")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    handlers = {"status": cmd_status, "profile": cmd_profile, "connectors": cmd_connectors,
                "voice": cmd_check_file("voice-profile.md"), "story": cmd_check_file("story-bank.md"),
                "names": cmd_names, "pillars": cmd_pillars, "phrases": cmd_phrases,
                "workflow": cmd_workflow, "routines": cmd_routines, "mark": cmd_mark, "doctor": cmd_doctor}
    return handlers[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
