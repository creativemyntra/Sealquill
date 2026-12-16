#!/usr/bin/env python3
"""Setup steps behind the /setup wizard, plus the health check.

Every command writes only to the local state folder (LINKEDIN_STATE_DIR, else
./linkedin-state). Nothing here posts, schedules or commits anything.

    setup_wizard.py status                      which setup sections are done
    setup_wizard.py mode [lite|full]            pick Lite (default for new users) or Full; no value shows both
    setup_wizard.py install [--check | --yes]   check the software in one pass and print what to run;
                                                --yes (after the owner's yes) installs CairoSVG and Pillow
                                                into a private Python in <state>/tools/venv
    setup_wizard.py profile --owner NAME [--linkedin-url URL] [--timezone TZ]
    setup_wizard.py connectors --scheduler publora|none --scraper apify|none
    setup_wizard.py voice --posts N --source pasted|search|scraper
                                                how many past posts the voice came from
    setup_wizard.py voice --interview-done      the short interview filled the story bank
    setup_wizard.py voice --check               is the voice ready (filled, and from enough posts or the interview)?
    setup_wizard.py story --check               is story-bank.md started?
    setup_wizard.py names --add NAME [--add NAME ...] | --none
    setup_wizard.py pillars --focus TEXT --pillar TEXT [--pillar TEXT ...]
    setup_wizard.py phrases --add PHRASE [...]  extra banned phrases (only tightens)
    setup_wizard.py workflow --posts-per-week N [--days Tue,Wed,Thu] [--times 14:00]
                             --channel publora|manual
    setup_wizard.py reach [--mix story,framework,opinion] [--polls-per-month N] [--links-in-body on|off]
                                                the weekly mix the planner checks; no flags shows it
    setup_wizard.py choices --stops plan,draft,final --publish auto|manual
                            --research free|deep --trending on|off --upcoming on|off
                            --start on-demand|scheduled
    setup_wizard.py chrome --result ready|no-extension|no-chrome-tools|skipped
                           --analytics chrome|paste|scraper
    setup_wizard.py refs add --file PATH | --url URL --kind theme|font|logo|look|layout|asset
                             --owner own|third-party [--note TEXT]
                                                keep a design reference (picture, link, logo or font file)
    setup_wizard.py refs attach --id REF --file PICTURE   screenshot for a link (LinkedIn links need one)
    setup_wizard.py refs list [--json] | refs remove --id REF | refs check | refs --none
    setup_wizard.py brand --preset clean|calm|bold|agent [--accent HEX] [--background HEX] [--text HEX]
                          [--muted HEX] [--line HEX] [--surface HEX] [--display FILE] [--sans FILE]
                          [--fonts-dir DIR] [--author TEXT] [--header TEXT] [--stamp TEXT] [--look TEXT]
                          [--logo REF] [--image-style TEXT] [--motion-pace calm|steady|lively]
                                                write brand.json for every visual (colours, fonts, labels)
    setup_wizard.py brand --skip [--preset NAME]  no brand of your own: visuals use a neutral preset
    setup_wizard.py brand --check               does the brand load, and are its fonts there?
    setup_wizard.py images --tool none|canva|figma|api [--cost-note TEXT]
                           [--base-url URL --model NAME --key-env VAR --size WxH]
                                                where pictures come from; any tool but none needs
                                                the owner's `approve images <REQ-ID>` per request
    setup_wizard.py motion --on | --off | --check
                                                motion loops for single images (on by default;
                                                needs ffmpeg, which is free; stills work without it)
    setup_wizard.py narration --on | --off | --check | --install
                              [--tool kokoro|api] [--voice NAME] [--speed X] [--captions on|off]
                              [--base-url URL --model NAME --api-voice NAME --key-env VAR] [--cost-note TEXT]
                                                voiceover for carousel slide videos (off by default):
                                                kokoro is a free voice on this computer (--install
                                                downloads it once, about 350 MB, after the owner's yes);
                                                api may cost money and needs `approve voice <REQ-ID>`
    setup_wizard.py routines --enable NAME[,NAME] | --none
    setup_wizard.py tips --on | --off | --check  occasional tips about features you haven't used
                                                (at most one a day, at the start of a session; on by default)
    setup_wizard.py mark SECTION                record a section as done
    setup_wizard.py doctor                      health check (exit 1 on any FAIL)

Rule switches and gates are not set here. `choices --stops` records the
stops the owner picked and prints the line they type for each stop that
differs from the current gates. Only the owner changes them, by
typing `rule <name> on|off`, `gate plan|learnings on|off` or
`hashtags <min> <max>` in the chat, where the approval hook records them.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lint_content  # noqa: E402
import voice as voice_mod  # noqa: E402
import wf_state  # noqa: E402

VISUAL_ENGINE = wf_state.engine_dir().parent
sys.path.insert(0, str(VISUAL_ENGINE / "scripts"))
import brand as brand_mod  # noqa: E402
import refs as refs_mod  # noqa: E402
import brand_kit  # noqa: E402
import design_import  # noqa: E402
import design_learning  # noqa: E402
import skill_learning  # noqa: E402
import motion as motion_mod  # noqa: E402
import tools_env  # noqa: E402

SECTIONS = ["mode", "profile", "connectors", "voice", "story", "names", "pillars", "workflow", "choices", "chrome",
            "refs", "brand", "images", "routines", "health"]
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
        shutil.copy(wf_state.config_dir() / "templates" / "profile.json", root / "profile.json")
    wf_state.apply_surface_defaults(root)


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


VOICE_MIN_POSTS = 5


def voice_problem(root: pathlib.Path) -> str:
    """Why the voice isn't ready yet, or '' when it is (R8)."""
    if not filled(root / "voice-profile.md"):
        return ("voice-profile.md still looks like the template. Fill it in, then change "
                "'status: template' to 'status: filled'.")
    voice = wf_state.load_profile(root).get("voice", {})
    posts = voice.get("posts")
    if posts is None:
        return "Say how many past posts the voice came from: voice --posts N --source pasted|search|scraper."
    if posts < VOICE_MIN_POSTS and not voice.get("interview"):
        return (f"The voice came from {posts} post(s), fewer than {VOICE_MIN_POSTS}, so the short interview "
                "is needed. Run it, fill story-bank.md, then: voice --interview-done.")
    return ""


def section_state(root: pathlib.Path) -> dict:
    profile = wf_state.load_profile(root)
    done = profile.get("setup", {})
    return {
        "mode": profile.get("mode") in MODES,
        "profile": bool(profile["owner_name"]),
        "connectors": bool(profile["connectors"].get("scheduler") and profile["connectors"].get("scraper")),
        "voice": not voice_problem(root),
        "story": filled(root / "story-bank.md"),
        "names": (root / "denylist.txt").is_file(),
        "pillars": bool(profile.get("focus") and profile.get("pillars")),
        "workflow": bool(profile["workflow"].get("days") and profile["workflow"].get("publish_channel")),
        "choices": bool(done.get("choices")),
        "chrome": bool(done.get("chrome")),
        "refs": bool(done.get("refs")),
        "brand": bool(done.get("brand")),
        "images": bool(done.get("images")),
        "routines": bool(done.get("routines")),
        "health": bool(done.get("health")),
    }


def cmd_status(root, _args) -> int:
    ensure_state(root)
    state = section_state(root)
    nxt = next((s for s in SECTIONS if not state[s]), None)
    print(f"Setup for {wf_state.owner_name(root)} in {root}")
    mode = wf_state.load_profile(root).get("mode")
    print(f"Mode: {mode.title()}" if mode in MODES else "Mode: not picked yet (Lite is the default: /setup mode lite)")
    for name in SECTIONS:
        print(f"  [{'x' if state[name] else ' '}] {name}")
    print(f"Next section: {nxt}" if nxt else "All sections done.")
    return 0


MODES = {
    "lite": {
        "summary": "Lite: two posts a week, text posts with one still card, final approval only, a "
                   "ready-to-post pack for each post, results pasted in. Works in any Claude app and needs "
                   "only Python, CairoSVG and Pillow.",
        "posts_per_week": 2, "stops": ["final"], "formats": ["post"], "motion": False, "narration": False,
        "proposals": False, "routines": [],
    },
    "full": {
        "summary": "Full: three to five posts a week, carousels, polls and articles too, plan, draft and final "
                   "stops, motion loops and slide videos, Publora when connected, design and skill-change "
                   "proposals, optional routines. Best in Claude Code or Cowork on your own computer.",
        "posts_per_week": 3, "stops": ["plan", "draft", "final"], "formats": list(wf_state.FORMATS),
        "motion": True, "narration": None, "proposals": True, "routines": None,
    },
}


def cmd_mode(root, args) -> int:
    ensure_state(root)
    if not args.mode:
        current = wf_state.load_profile(root).get("mode")
        print("Mode: " + (current.title() if current in MODES else "not picked yet (Lite is the default)"))
        for name, preset in MODES.items():
            print(f"- {preset['summary']}")
        print("Switch with `/setup mode lite` or `/setup mode full`. Your voice, brand, names and rules stay as "
              "they are either way.")
        return 0
    preset = MODES[args.mode]
    notes = []

    def up(p):
        old_mode = p.get("mode")
        p["mode"] = args.mode
        wf = p["workflow"]
        if args.mode == "lite":
            wf["posts_per_week"] = preset["posts_per_week"]
        elif not 3 <= int(wf.get("posts_per_week") or 0) <= 5:
            wf["posts_per_week"] = preset["posts_per_week"]
        wf["requested_stops"] = list(preset["stops"])
        p["formats"] = list(preset["formats"])
        p.setdefault("learning", {})["proposals"] = preset["proposals"]
        if args.mode == "lite":
            wf["publish_channel"] = "manual"
            p["research"] = {"depth": "free"}
            p["images"] = {**(p.get("images") or {}), "tool": "none"}
            if (p.get("analytics") or {}).get("source") != "paste":
                p["analytics"] = {**(p.get("analytics") or {}), "source": "paste"}
                notes.append("Results review: back to pasting your numbers.")
            p["motion"] = {**(p.get("motion") or {}), "on": False}
            p.setdefault("narration", {})["on"] = False
            if p.get("routines"):
                notes.append("Routines: turned off here. If you already set one up in your Claude app, "
                             "pause or delete it there too.")
            p["routines"] = []
        else:
            if p["connectors"].get("scheduler") == "publora":
                wf["publish_channel"] = "publora"
            elif not wf.get("publish_channel"):
                wf["publish_channel"] = "manual"
            p["motion"] = {**(p.get("motion") or {}), "on": wf_state.local_tools_ok()}
            if not wf_state.local_tools_ok():
                notes.append("Motion: stays off here, because ffmpeg runs only on your own computer. "
                             "Turn it on there with `/setup motion --on`.")
        if old_mode and old_mode != args.mode:
            notes.insert(0, f"Switched from {old_mode.title()} to {args.mode.title()}.")
        mark(p, "mode")
    profile = save(root, up)
    print(preset["summary"])
    for line in notes:
        print(line)
    gates = profile["workflow"]["gates"]
    stops = profile["workflow"]["requested_stops"]
    to_type = [f"gate {g} {'on' if g in stops else 'off'}" for g in ("plan", "draft")
               if bool(gates.get(g)) != (g in stops)]
    if to_type:
        print("Only you can change approval stops. To match this mode, type these lines yourself in the chat: "
              + " / ".join(to_type))
    print("Final approval stays on in both modes. Next: `/setup install` checks the software this mode needs.")
    return 0


def wants_ffmpeg(root: pathlib.Path, mode: str) -> bool:
    """Full mode, or motion loops on (the default), use ffmpeg."""
    profile = wf_state.load_profile(root)
    return mode == "full" or (profile.get("motion") or {}).get("on", True)


def cmd_install(root, args) -> int:
    ensure_state(root)
    mode = wf_state.load_profile(root).get("mode") or "lite"
    if args.yes:
        if wf_state.scheduled_run():
            print("Installing needs the owner's yes, so it never runs in a scheduled run.", file=sys.stderr)
            return 3
        stopped = []
        if tools_env.picture_python(root):
            print("Drawing libraries are already there.")
        else:
            ok, result = tools_env.install(root)
            if ok:
                print(f"Installed the drawing libraries into {tools_env.venv_dir(root)}. The drawing scripts use "
                      "it by themselves; hooks and the workflow stay on your normal Python.")
                save(root, lambda p: p.setdefault("tools", {}).update({"python": result}))
            else:
                stopped.append(f"drawing libraries: {result}")
        if wants_ffmpeg(root, mode):
            ok, result = tools_env.install_ffmpeg()
            if ok:
                print(f"ffmpeg is ready: {result}")
            else:
                stopped.append(result)
        for why in stopped:
            print(f"Install stopped: {why}", file=sys.stderr)
    rows = tools_env.check(root, mode)
    print(f"Software check for {mode.title()} on {tools_env.platform_note()}:")
    for level, name, detail, line in rows:
        print(f"{level:8} {name}" + (f"  ({detail})" if detail else ""))
        if line:
            print(f"         run: {line}")
    missing = [r for r in rows if r[0] == "MISSING"]
    if not missing and not (args.yes and stopped):
        print("Everything this mode needs is here.")
        save(root, lambda p: mark(p, "install"))
        return 0
    if args.yes:
        return 1
    plan = installable(root, mode, rows)
    if plan:
        print("Should I install " + " and ".join(plan) + "? Say yes and I'll run `/setup install --yes`. "
              "Everything goes in for your user only, with no admin rights, and costs nothing.")
    manual = [r for r in missing if r[3] and not r[3].startswith("/setup")]
    if manual:
        print("The lines that start with sudo need your password, so you run them yourself; then run "
              "`/setup install` again and it checks once more.")
    return 1


def installable(root: pathlib.Path, mode: str, rows: list) -> list:
    """What `install --yes` would put in place, in plain words."""
    plan = []
    if not any(r[0] == "PASS" for r in rows if r[1].startswith("Pillow")):
        plan.append("the drawing libraries and time zone data (Pillow, CairoSVG, resvg and tzdata, about 50 MB, into a private Python "
                    "in your state folder)")
    ff = next((r for r in rows if r[1].startswith("ffmpeg")), None)
    if ff and ff[0] != "PASS" and wants_ffmpeg(root, mode) and tools_env.ffmpeg_installer():
        plan.append("ffmpeg for motion loops and slide videos (" +
                    ("with winget" if tools_env.system_kind() == "windows" else "with Homebrew") + ")")
    return plan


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


SCRAPER_WARNING = (
    "Warning: LinkedIn's User Agreement forbids scraping and automated access to its site, so using a "
    "scraper may breach it and can put your LinkedIn account at risk. Sealquill only allows Apify actors that "
    "read public posts with no LinkedIn login cookie (the hook refuses any call that carries one) and never asks "
    "for your cookie. Apify may charge per run. Details: docs/LINKEDIN-TERMS.md. Turn it off any time in `/setup connectors`.")
CHROME_WARNING = (
    "Warning: LinkedIn limits automated access to its site, and its User Agreement names browser add-ons. "
    "Reading your own analytics in Chrome once a week, started by you, carries a small risk to the account; "
    "pasting your numbers carries none. Details: docs/LINKEDIN-TERMS.md.")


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
        print("Without a scheduler, every approved post gets a ready-to-post pack with steps to post it "
              "by hand or with LinkedIn's own scheduler, on a computer or the phone app.")
    else:
        print("Publora is optional. Before each schedule the publisher checks the LinkedIn connection, "
              "the queue and how far ahead your plan allows; anything that doesn't fit goes to its "
              "ready-to-post pack instead, with the reason.")
    if args.scraper == "none":
        print("Without a scraper, the reach review asks you to paste reactions and comments.")
    else:
        print(SCRAPER_WARNING)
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


def cmd_voice(root, args) -> int:
    ensure_state(root)
    if args.posts is not None:
        if args.posts < 0:
            print("The number of posts can't be negative.", file=sys.stderr)
            return 2
        if args.source == "scraper" and wf_state.load_profile(root)["connectors"].get("scraper") != "apify":
            print("The scraper isn't connected. Paste posts, or find them with web search.", file=sys.stderr)
            return 2

        def set_posts(p):
            p.setdefault("voice", {}).update({"posts": args.posts, "source": args.source})
        save(root, set_posts)
        if args.posts < VOICE_MIN_POSTS:
            print(f"Saved: {args.posts} post(s) from {args.source}. That's fewer than {VOICE_MIN_POSTS}, so "
                  "run the short interview next (stories, positions, practical cases) and fill story-bank.md.")
        else:
            print(f"Saved: {args.posts} posts from {args.source}. The voice comes from these posts; "
                  "the interview is optional and adds stories and opinions.")
        return 0
    if args.interview_done:
        if not filled(root / "story-bank.md"):
            print("story-bank.md is still the template. Fill it from the interview answers first.", file=sys.stderr)
            return 1
        save(root, lambda p: p.setdefault("voice", {}).update({"interview": True}))
        print("Recorded: the interview is done and the story bank is filled.")
        return 0
    problem = voice_problem(root)
    if problem:
        print(problem)
        return 1
    save(root, lambda p: mark(p, "voice"))
    print("The voice is ready.")
    return 0


def cmd_names(root, args) -> int:
    ensure_state(root)
    path = root / "denylist.txt"
    if not path.exists():
        shutil.copy(wf_state.config_dir() / "templates" / "denylist.txt", path)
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


# Reach defaults for anyone who doesn't pick: three posts a week, Tue to Thu, early
# afternoon in the owner's time zone. The time test can check morning against afternoon.
DEFAULT_DAYS = ("Tue", "Wed", "Thu")
DEFAULT_TIME = "14:00"
SUGGESTED_POSTS = (2, 5)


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
    lo, hi = SUGGESTED_POSTS
    if not lo <= args.posts_per_week <= hi:
        print(f"Note: {lo} to {hi} posts a week is the suggested range. More can wear the audience out; "
              "fewer makes it hard to learn what works.")
    if len(days) < args.posts_per_week:
        print(f"Note: {args.posts_per_week} posts a week but only {len(days)} posting day(s), so some posts "
              "get no day. Add days so each post gets its own.")
    return 0


def cmd_reach(root, args) -> int:
    ensure_state(root)
    mix = None
    if args.mix is not None:
        mix = [k.strip().lower() for k in args.mix.split(",") if k.strip()]
        bad = [k for k in mix if k not in wf_state.POST_KINDS]
        if bad or not mix:
            print(f"Kinds must be from {', '.join(wf_state.POST_KINDS)}.", file=sys.stderr)
            return 2
    if args.polls_per_month is not None and not 0 <= args.polls_per_month <= 8:
        print("Polls per month must be between 0 and 8.", file=sys.stderr)
        return 2

    def up(p):
        reach = p.setdefault("reach", {})
        if mix is not None:
            reach["mix"] = mix
        if args.polls_per_month is not None:
            reach["polls_per_month"] = args.polls_per_month
        if args.links_in_body is not None:
            reach["links_in_body"] = args.links_in_body == "on"
    profile = save(root, up)
    reach = profile.get("reach") or {}
    print(f"Weekly mix: {', '.join(reach.get('mix') or []) or 'none'}. "
          f"Polls a month: {reach.get('polls_per_month')}. "
          f"Links in the post body: {'allowed' if reach.get('links_in_body') else 'warned (put them in the first comment)'}.")
    return 0


STOPS = {"plan": "approve the week's plan before drafting",
         "draft": "approve the drafts before design and review",
         "final": "approve the exact final text before it is scheduled or handed over (always on)"}


def cmd_choices(root, args) -> int:
    ensure_state(root)
    stops = [s.strip().lower() for s in args.stops.split(",") if s.strip()]
    unknown = [s for s in stops if s not in STOPS]
    if unknown:
        print(f"Unknown stops: {', '.join(unknown)}. Choose from {', '.join(STOPS)}.", file=sys.stderr)
        return 2
    profile = wf_state.load_profile(root)
    conn = profile["connectors"]
    if args.publish == "auto" and conn.get("scheduler") != "publora":
        print("Auto publishing needs a scheduler. Connect Publora and record it in the connectors "
              "section, or choose manual.", file=sys.stderr)
        return 2
    if args.research == "deep" and conn.get("scraper") != "apify":
        print("Deep research needs the optional scraper. Record Apify in the connectors section, "
              "or choose free.", file=sys.stderr)
        return 2
    if "final" not in stops:
        stops.append("final")
        print("Final approval is locked on, so it stays in your stops.")

    def up(p):
        p["workflow"]["requested_stops"] = [s for s in STOPS if s in stops]
        p["workflow"]["publish_channel"] = "publora" if args.publish == "auto" else "manual"
        p["workflow"]["slots"] = {"trending": args.trending == "on", "upcoming": args.upcoming == "on"}
        p["workflow"]["start"] = args.start
        p["research"] = {"depth": args.research}
        mark(p, "choices")
    profile = save(root, up)
    gates = profile["workflow"]["gates"]
    print("Stops: " + "; ".join(STOPS[s] for s in profile["workflow"]["requested_stops"]) + ".")
    to_type = [f"gate {g} {'on' if g in stops else 'off'}" for g in ("plan", "draft")
               if bool(gates.get(g)) != (g in stops)]
    if to_type:
        print("To apply your stops, type these lines yourself in the chat: " + " / ".join(to_type))
    print(f"Publishing: {args.publish}. Research: {args.research}. Main trending post: {args.trending}. "
          f"Upcoming watch: {args.upcoming}. Start: {args.start}.")
    if args.start == "scheduled":
        print("Scheduled runs stop at drafts: nothing is approved, scheduled or posted until you review "
              "in a live session, and the checks run again then.")
    return 0


def cmd_chrome(root, args) -> int:
    ensure_state(root)
    profile = wf_state.load_profile(root)
    if args.analytics == "chrome" and not wf_state.local_tools_ok():
        print("Chrome is only reachable from your own computer (Claude Code or Cowork in the desktop "
              "app). Choose paste here (or scraper, if recorded).", file=sys.stderr)
        return 2
    if args.analytics == "chrome" and args.result != "ready":
        print("The weekly review can read your analytics through Chrome only when Chrome and the Claude "
              "in Chrome extension are ready. Choose paste (or scraper, if recorded) for now.", file=sys.stderr)
        return 2
    if args.analytics == "scraper" and profile["connectors"].get("scraper") != "apify":
        print("The scraper isn't recorded in the connectors section. Choose paste or chrome.", file=sys.stderr)
        return 2

    def up(p):
        p["analytics"] = {"source": args.analytics, "chrome": args.result}
        mark(p, "chrome")
    save(root, up)
    notes = {"ready": "Chrome is ready for the weekly review. Keep Chrome open when the review runs.",
             "no-extension": "Chrome is there but the Claude in Chrome extension isn't connected.",
             "no-chrome-tools": "This session has no Claude in Chrome tools, so Chrome isn't available here.",
             "skipped": "Chrome check skipped."}
    print(notes[args.result])
    print(f"Weekly review numbers come from: {args.analytics}.")
    if args.analytics == "chrome":
        print(CHROME_WARNING)
    elif args.analytics == "scraper":
        print(SCRAPER_WARNING)
    return 0


IMAGE_NOTES = {
    "none": "No image tool: pictures are the visual engine's code scenes. Nothing is paid for.",
    "canva": "Canva's generate tool makes the pictures. Canva must be connected in this app.",
    "figma": "Figma's generate tool makes the pictures. Figma must be connected in this app.",
    "api": "Your image API makes the pictures, with the key from your environment variable.",
}
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")


def cmd_images(root, args) -> int:
    ensure_state(root)
    api = dict(wf_state.PROFILE_DEFAULTS["images"]["api"])
    if args.tool == "api":
        if not (args.base_url and args.model):
            print("The API tool needs --base-url and --model (an OpenAI-compatible images endpoint).",
                  file=sys.stderr)
            return 2
        if not args.base_url.startswith("https://"):
            print("The base URL must start with https:// so the key is never sent in the clear.", file=sys.stderr)
            return 2
        key_env = args.key_env or api["key_env"]
        if not ENV_NAME.match(key_env):
            print("--key-env takes the NAME of an environment variable (like LINKEDIN_IMAGE_API_KEY), "
                  "never the key itself.", file=sys.stderr)
            return 2
        api.update({"base_url": args.base_url.rstrip("/"), "model": args.model, "key_env": key_env,
                    "size": args.size or ""})
    elif args.base_url or args.model or args.key_env or args.size:
        print("--base-url, --model, --key-env and --size are only for --tool api.", file=sys.stderr)
        return 2

    def up(p):
        p["images"] = {"tool": args.tool, "cost_note": (args.cost_note or "").strip()[:200], "api": api}
        mark(p, "images")
    save(root, up)
    print(IMAGE_NOTES[args.tool])
    if args.tool != "none":
        print("Each picture request waits for you to type `approve images <REQ-ID>`; scheduled runs never "
              "make pictures. Words on the visuals are always drawn by code.")
        if not args.cost_note:
            print("Add what this tool charges with --cost-note, so each request shows it.")
    if args.tool == "api" and not os.environ.get(api["key_env"]):
        print(f"Set the key in the {api['key_env']} environment variable before making pictures.")
    return 0


def images_rows(profile: dict) -> list:
    """Doctor rows for the image tool (read only)."""
    images = profile.get("images") or {}
    tool = images.get("tool", "none")
    if tool == "none":
        return [(True, "image tool", "none: pictures are drawn in code", True)]
    if tool in ("canva", "figma"):
        return [(True, "image tool", f"{tool}: connect it in this app; each request needs your approval", True)]
    api = images.get("api") or {}
    rows = [(str(api.get("base_url", "")).startswith("https://") and bool(api.get("model")),
             "image API settings", "base URL (https) and model are set" if api.get("model") else
             "run /setup images --tool api with --base-url and --model")]
    key_env = api.get("key_env") or "LINKEDIN_IMAGE_API_KEY"
    rows.append((bool(os.environ.get(key_env)), "image API key present", f"set {key_env} in your environment", True))
    return rows


def motion_row(profile: dict) -> tuple:
    """Doctor row for motion loops (read only): (ok, check, detail)."""
    if not (profile.get("motion") or {}).get("on", True):
        return True, "motion loops", "off: visuals are stills (/setup motion --on to turn them on)"
    if motion_mod.ffmpeg_path() and motion_mod.ffprobe_path():
        return True, "motion loops", "on: ffmpeg found"
    return False, "motion loops", "on, but ffmpeg is missing. " + motion_mod.INSTALL_HINT


def cmd_motion(root, args) -> int:
    ensure_state(root)
    if args.check:
        ok, _, detail = motion_row(wf_state.load_profile(root))
        print(("PASS  " if ok else "WARN  ") + detail)
        return 0 if ok else 1

    def up(p):
        p["motion"] = {"on": bool(args.on)}
        mark(p, "motion")
    profile = save(root, up)
    ok, _, detail = motion_row(profile)
    print("Motion loops " + detail)
    if args.on:
        print("Each approved single image also gets a short MP4 loop and its poster frame. "
              "Carousels and ebooks stay as documents.")
    return 0


def narration_row(profile: dict, root: pathlib.Path) -> tuple:
    """Doctor row for the voiceover (read only): (ok, check, detail)."""
    st = profile.get("narration") or {}
    if not st.get("on"):
        return True, "voiceover", "off: slide videos are silent (/setup narration --on to read posts aloud)"
    ok, detail = voice_mod.ready(root, voice_mod.settings(root))
    return ok, "voiceover", ("on: " if ok else "on, but ") + detail


def cmd_narration(root, args) -> int:
    ensure_state(root)
    if args.check:
        ok, _, detail = narration_row(wf_state.load_profile(root), root)
        print(("PASS  " if ok else "WARN  ") + detail)
        return 0 if ok else 1
    if args.install:
        if not wf_state.local_tools_ok():
            print("The free voice installs only on your own computer (Claude Code or Cowork in the "
                  "desktop app). Here, slide videos stay silent; turn narration on from your computer.",
                  file=sys.stderr)
            return 2
        try:
            voice_mod.install(root)
        except (voice_mod.VoiceError, OSError, subprocess.SubprocessError) as exc:
            print(f"The free voice was not installed: {exc}", file=sys.stderr)
            return 3
        return 0
    current = wf_state.load_profile(root).get("narration") or {}
    st = json.loads(json.dumps({**wf_state.PROFILE_DEFAULTS["narration"], **current}))
    if args.tool:
        st["tool"] = args.tool
    if args.voice:
        st["voice"] = args.voice
    if args.speed is not None:
        if not 0.5 <= args.speed <= 2.0:
            print("--speed takes 0.5 to 2.0.", file=sys.stderr)
            return 2
        st["speed"] = args.speed
    if args.captions:
        st["captions"] = args.captions == "on"
    if args.cost_note is not None:
        st["cost_note"] = args.cost_note.strip()[:200]
    api_flags = (args.base_url, args.model, args.api_voice, args.key_env)
    if st["tool"] == "api":
        api = dict(wf_state.PROFILE_DEFAULTS["narration"]["api"], **(st.get("api") or {}))
        if args.base_url:
            if not args.base_url.startswith("https://"):
                print("The base URL must start with https:// so the key is never sent in the clear.",
                      file=sys.stderr)
                return 2
            api["base_url"] = args.base_url.rstrip("/")
        if args.model:
            api["model"] = args.model
        if args.api_voice:
            api["voice"] = args.api_voice
        if args.key_env:
            if not ENV_NAME.match(args.key_env):
                print("--key-env takes the NAME of an environment variable (like LINKEDIN_VOICE_API_KEY), "
                      "never the key itself.", file=sys.stderr)
                return 2
            api["key_env"] = args.key_env
        if not (api["base_url"] and api["model"] and api["voice"]):
            print("The API voice needs --base-url, --model and --api-voice (an OpenAI-compatible "
                  "/audio/speech endpoint).", file=sys.stderr)
            return 2
        st["api"] = api
    elif any(api_flags):
        print("--base-url, --model, --api-voice and --key-env are only for --tool api.", file=sys.stderr)
        return 2
    if args.on:
        st["on"] = True
    elif args.off:
        st["on"] = False

    def up(p):
        p["narration"] = st
        mark(p, "narration")
    profile = save(root, up)
    ok, _, detail = narration_row(profile, root)
    print("Voiceover " + detail)
    if st["on"]:
        print("A carousel rendered with --item gets a slide video that reads the approved post aloud, "
              "with captions and an SRT file. The post text is the only script.")
        if st["tool"] == "api":
            print("Each voiced video waits for you to type `approve voice <REQ-ID>`; scheduled runs use "
                  "the free voice only and make the video silent otherwise.")
            if not st.get("cost_note"):
                print("Add what this voice charges with --cost-note, so each request shows it.")
    return 0


BRAND_COLORS = ("accent", "background", "text", "muted", "line", "surface")


def brand_file(root: pathlib.Path) -> pathlib.Path:
    return root / "brand.json"


def describe_ref(r: dict) -> str:
    where = r.get("url") or r.get("original_name", "")
    extra = f", font {r['font_file']}" if r.get("font_file") else ""
    return f"{r['id']}  {r['kind']:6} {r['owner']:11} {r['status']:16} {where}{extra}"


def cmd_refs(root, args) -> int:
    ensure_state(root)
    try:
        if args.none:
            save(root, lambda p: mark(p, "refs"))
            print("No references: the brand step builds your look from your answers or a preset. "
                  "Add references any time with refs add.")
            return 0
        action = args.action
        if action == "add":
            if bool(args.file) == bool(args.url):
                print("Give exactly one of --file or --url.", file=sys.stderr)
                return 2
            if not args.kind or not args.owner:
                print("Say what the reference is (--kind) and whose it is (--owner own|third-party).",
                      file=sys.stderr)
                return 2
            note = args.note or ""
            ref = (refs_mod.add_file(args.file, args.kind, args.owner, note, root) if args.file
                   else refs_mod.add_url(args.url, args.kind, args.owner, note, root))
            save(root, lambda p: mark(p, "refs"))
            print("Added " + describe_ref(ref))
            if ref.get("font_file"):
                print(f"Font saved as {ref['font_file']}: name it in the brand step (--display or --sans).")
            if ref["status"] == "needs-screenshot":
                print("LinkedIn pages can't be read automatically. Add a screenshot: "
                      f"refs attach --id {ref['id']} --file PICTURE")
            if ref["owner"] == "third-party":
                print("Third-party: its style is learned and its layouts adapted, never copied exactly.")
            return 0
        if action == "attach":
            ref = refs_mod.attach(args.id, args.file or "", root)
            print("Screenshot added: " + describe_ref(ref))
            return 0
        if action == "remove":
            ref = refs_mod.remove(args.id, root)
            print(f"Removed {ref['id']} and its stored files.")
            return 0
        if action == "list":
            data = refs_mod.load(root)
            if args.json:
                print(json.dumps(data, indent=2, ensure_ascii=False))
            elif not data["refs"]:
                print("No references yet.")
            else:
                for r in data["refs"]:
                    print(describe_ref(r) + (f"  ({r['note']})" if r.get("note") else ""))
            return 0
        if action == "check":
            broken, todo = refs_mod.problems(root)
            for line in broken:
                print("FAIL  " + line)
            for line in todo:
                print("TODO  " + line)
            count = len(refs_mod.load(root)["refs"])
            print(f"References: {'broken' if broken else 'ok'} ({count} kept)")
            return 1 if broken else 0
    except refs_mod.RefError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print("Choose add, attach, list, remove or check (or --none).", file=sys.stderr)
    return 2


def cmd_brand(root, args) -> int:
    ensure_state(root)
    path = brand_file(root)
    if args.check:
        try:
            brand = brand_mod.load(path if path.is_file() else None)
        except brand_mod.BrandError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        missing = brand_mod.missing_fonts(brand)
        if missing:
            print("Font files not found: " + ", ".join(missing) + ". Looked in: " +
                  ", ".join(str(d) for d in brand_mod.font_dirs(brand)) + ".", file=sys.stderr)
            return 1
        if brand.get("logo"):
            try:
                refs_mod.usable_logo(brand["logo"], root)
            except refs_mod.RefError as exc:
                print(str(exc), file=sys.stderr)
                return 1
        print(f"Brand ready: {brand['source']} (accent {brand['colors']['accent']}).")
        return 0
    data = {"preset": args.preset}
    if not args.skip:
        colors = {k: getattr(args, k) for k in BRAND_COLORS if getattr(args, k)}
        fonts = {}
        if args.display:
            fonts["display"] = args.display
            fonts.setdefault("display_italic", args.display_italic or args.display)
        if args.display_italic:
            fonts["display_italic"] = args.display_italic
        if args.sans:
            fonts.update(sans=args.sans, sans_medium=args.sans_medium or args.sans,
                         sans_semibold=args.sans_semibold or args.sans)
        if args.mono:
            fonts["mono"] = args.mono
        if colors:
            data["colors"] = colors
        if fonts:
            data["fonts"] = fonts
        for key in ("fonts_dir", "author", "header", "look"):
            if getattr(args, key):
                data[key] = getattr(args, key)
        if args.stamp:
            data["stamp"] = [s.strip() for s in args.stamp.split("/") if s.strip()][:2]
        if args.logo:
            try:
                refs_mod.usable_logo(args.logo, root)
            except refs_mod.RefError as exc:
                print(str(exc), file=sys.stderr)
                return 2
            data["logo"] = args.logo
        if args.image_style:
            data["image_style"] = args.image_style.strip()
        if args.motion_pace:
            data["motion"] = {"pace": args.motion_pace}
        if any(k in data for k in ("logo", "image_style", "motion")):
            data["version"] = 2
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        brand = brand_mod.load(tmp)
    except brand_mod.BrandError as exc:
        tmp.unlink()
        print("These brand answers can't be used: " + str(exc).split("can't be used: ", 1)[-1], file=sys.stderr)
        return 2
    missing = brand_mod.missing_fonts(brand)
    if missing:
        tmp.unlink()
        print("Font files not found: " + ", ".join(missing) + ". Looked in: " +
              ", ".join(str(d) for d in brand_mod.font_dirs(brand)) +
              ". Add them there or give --fonts-dir.", file=sys.stderr)
        return 2
    tmp.replace(path)
    save(root, lambda p: mark(p, "brand"))
    if args.skip:
        print(f"No brand of your own: visuals use the {args.preset} preset. Run /setup brand again any time.")
    else:
        print(f"Brand saved to {path} (preset {args.preset}, accent {brand['colors']['accent']}).")
    return 0


WRITING_SKILLS = ("post-drafting", "humanizer", "content-planning", "story-interview",
                  "hook-study", "repurpose", "comment-drafting", "reply-drafting",
                  "comment-watch", "engager-review", "profile-review", "team-advocacy")


SURFACE_NOTES = {
    "claude-code": "Claude Code: everything runs, hooks and agents included",
    "cowork": "Cowork on this computer: everything runs, hooks and agents included",
    "cowork-cloud": "Cowork in the cloud: hooks and agents load; motion, voice and Chrome are off",
    "chat": "Chat: skills only, no hooks or agents, so drafts only and nothing is scheduled",
    "scheduled": "Scheduled run: stops at drafts, never publishes",
}


def missing_writing_skills() -> list:
    """The plugin's own writing skills that aren't on disk (normally none)."""
    skills = wf_state.skills_dir()
    return [s for s in WRITING_SKILLS if not (skills / s / "SKILL.md").is_file()]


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


def cmd_tips(root, args) -> int:
    ensure_state(root)
    if args.on or args.off:
        save(root, lambda p: p.update({"tips": {"on": bool(args.on)}}))
    on = (wf_state.load_profile(root).get("tips") or {}).get("on", True)
    print("Tips are on: at most one a day, at the start of a session, only about features you haven't used. "
          "Turn them off with /setup tips --off." if on else
          "Tips are off. Turn them on again with /setup tips --on.")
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
        json.loads((wf_state.config_dir() / "rules.json").read_text(encoding="utf-8"))
        add(True, "rules.json parses")
    except (OSError, ValueError) as exc:
        add(False, "rules.json parses", str(exc))
    where = wf_state.surface()
    add(True, "Running in", SURFACE_NOTES.get(where, where))
    if where in ("chat", "scheduled"):
        add(False, "Publishing here", "off: drafts only, the owner posts or schedules by hand", warn=True)
    try:
        if not (plugin / "hooks" / "hooks.json").is_file() and where == "chat":
            raise FileNotFoundError("hooks/hooks.json is not here; chat runs no hooks")
        hooks = json.loads((plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        missing = []
        for groups in hooks.get("hooks", {}).values():
            for group in groups:
                for hook in group.get("hooks", []):
                    for script in re.findall(r"workflow-core/scripts/([\w.]+\.py)", hook.get("command", "")):
                        if not (wf_state.core_dir() / "scripts" / script).is_file():
                            missing.append(script)
        add(not missing, "hooks.json scripts present", ", ".join(missing))
    except (OSError, ValueError) as exc:
        add(False, "hooks.json parses", str(exc), warn=(where == "chat"))
    broken = []
    for script in sorted((wf_state.core_dir() / "scripts").glob("*.py")):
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
    add(state["mode"], "mode picked", (profile.get("mode") or "").title() if state["mode"]
        else "Lite is the default: /setup mode lite (or full)", warn=True)
    fmts = [f for f in profile.get("formats") or [] if f in wf_state.FORMATS]
    add(bool(fmts), "post formats set", ", ".join(fmts) if fmts else "no known format: run /setup mode", warn=True)
    add(state["profile"], "owner name set", profile["owner_name"])
    add((root / "denylist.txt").is_file(), "blocked-names list exists",
        "publishing stays blocked until it does (no names to block: /setup names --none)")
    try:
        import install_check  # noqa: E402
        others = install_check.findings(plugin)
    except Exception as exc:  # the health check must never fail on this check
        others = [f"couldn't read the plugin list: {exc}"]
    add(not others, "no other copies or Python-by-name hooks", " | ".join(others), warn=True)
    add(state["voice"], "voice ready (from enough posts, or the interview)", voice_problem(root), warn=True)
    add(state["story"], "story bank started", "", warn=True)
    add(state["pillars"], "focus and pillars set", "", warn=True)
    add(state["workflow"], "workflow plan set", "", warn=True)
    add(state["connectors"], "connectors recorded", "", warn=True)
    gates = profile["workflow"]["gates"]
    add(gates.get("text") is True, "text approval gate on")
    wf = profile["workflow"]
    if wf.get("publish_channel") == "publora":
        add(profile["connectors"].get("scheduler") == "publora", "auto publishing has a scheduler",
            "record Publora in connectors or switch publishing to manual")
    if profile["research"].get("depth") == "deep":
        add(profile["connectors"].get("scraper") == "apify", "deep research has the scraper",
            "record Apify in connectors or switch research to free")
    requested = wf.get("requested_stops") or []
    if requested:
        for g in ("plan", "draft"):
            add(bool(gates.get(g)) == (g in requested), f"{g} stop matches setup",
                f"type `gate {g} {'on' if g in requested else 'off'}` to apply it", warn=True)
    source = profile["analytics"].get("source")
    if source == "chrome":
        add(profile["analytics"].get("chrome") == "ready", "Chrome ready for the weekly review",
            "connect Claude in Chrome or switch the review to paste", warn=True)
    add(state["chrome"], "Chrome check done", "fallback: paste your numbers in", warn=True)

    gone = missing_writing_skills()
    add(not gone, "writing skills present (drafting, humanizer, planning, interview)",
        ("missing " + ", ".join(gone) + ": reinstall the plugin") if gone else "")
    renderer = VISUAL_ENGINE / "scripts" / "render.py"
    add(renderer.is_file(), "visual renderer present", str(renderer))
    pic_py = tools_env.picture_python(root)
    add(bool(pic_py), "image libraries for visuals",
        ("in the private Python in the state folder" if pic_py and pic_py != sys.executable else "")
        if pic_py else "pictures can't be drawn yet: run /setup install and say yes", warn=True)
    bpath = brand_file(root)
    try:
        brand = brand_mod.load(bpath if bpath.is_file() else None)
        add(True, "brand loads", brand["source"])
        missing = brand_mod.missing_fonts(brand)
        add(not missing, "brand fonts found",
            ("missing " + ", ".join(missing) + " in " + ", ".join(str(d) for d in brand_mod.font_dirs(brand)))
            if missing else "")
    except brand_mod.BrandError as exc:
        add(False, "brand loads", str(exc))
    try:
        broken, todo = refs_mod.problems(root)
        kept = refs_mod.load(root)["refs"]
        add(not broken, "design references intact", "; ".join(broken))
        add(bool(kept) or state["refs"], "design references added",
            "" if kept else "add pictures or links of the look you want with /setup refs", warn=True)
        for line in todo:
            add(False, "reference screenshot", line, warn=True)
        if kept:
            add(*style_profile_check(root, kept), warn=True)
            add(*brand_guide_check(root), warn=True)
    except refs_mod.RefError as exc:
        add(False, "design references intact", str(exc))
    add(*design_import_check(root), warn=True)
    add(*design_learning_check(root), warn=True)
    add(*skill_learning_check(root), warn=True)
    for ok, check, detail, *warn in images_rows(profile):
        add(ok, check, detail, warn=bool(warn and warn[0]))
    add(*motion_row(profile), warn=True)
    add(*narration_row(profile, root), warn=True)
    add(state["brand"], "brand step done",
        "" if state["brand"] else "visuals use the clean preset until you run /setup brand", warn=True)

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


def style_profile_check(root: pathlib.Path, kept: list) -> tuple:
    """Has the design analyst measured every reference? (Read only; the analyst writes it.)"""
    path = refs_mod.paths(root)["base"] / "style-profile.json"
    if not path.is_file():
        return False, "style profile", "run the design analyst so your references shape your visuals"
    try:
        prof = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return False, "style profile", f"{path} isn't valid JSON; run the design analyst again"
    seen = {m.get("ref") for m in prof.get("measured", []) + prof.get("skipped", [])}
    new = [r["id"] for r in kept if r["id"] not in seen]
    if new:
        return False, "style profile", f"references added since the last analysis: {', '.join(new)}"
    return True, "style profile", ""


def design_import_check(root: pathlib.Path) -> tuple:
    """Doctor row for a design skill the owner brought in (read only)."""
    cur = design_import.in_use(root)
    rows = design_import.staged(root)
    last = rows[-1] if rows else None
    if last and (not cur or (last["id"] != cur.get("id") and last.get("made", "") > cur.get("made", ""))):
        return (False, "imported design skill", f"waiting for: approve design-skill {last['id']}")
    if cur:
        return (True, "imported design skill", f"{cur.get('name', '')} is in use")
    return (True, "imported design skill", "none (optional: design_import.py stage --from PATH)")


def design_learning_check(root: pathlib.Path) -> tuple:
    """Doctor row for design rules learned from feedback and results (read only)."""
    try:
        waiting = [p for p in design_learning.proposals(root) if p.get("status") == "proposed"]
        in_use = design_learning.rules(root)
    except (OSError, ValueError) as exc:
        return (False, "learned design rules", f"can't read them: {exc}")
    if waiting:
        ids = ", ".join(p["id"] for p in waiting[:3]) + (" and more" if len(waiting) > 3 else "")
        return (False, "learned design rules", f"waiting for the owner: approve design-rule {ids} (or revoke)")
    if in_use:
        return (True, "learned design rules", f"{len(in_use)} in use (design_learning.py status)")
    return (True, "learned design rules", "none yet; they come from your notes on visuals and post results")


def skill_learning_check(root: pathlib.Path) -> tuple:
    """Doctor row for skill changes learned from the owner's feedback (read only)."""
    items = skill_learning.proposals(root)
    waiting = [p for p in items if p.get("status") == "proposed"]
    in_use = [p for p in items if p.get("status") == "confirmed"]
    if waiting:
        ids = ", ".join(p["id"] for p in waiting[:3]) + (" and more" if len(waiting) > 3 else "")
        return (False, "skill changes", f"waiting for the owner: approve skill-change {ids} (or revoke)")
    if in_use:
        return (True, "skill changes", f"{len(in_use)} in use (skill_learning.py status)")
    return (True, "skill changes", "none yet; they come from your feedback on how a stage works")


def brand_guide_check(root: pathlib.Path) -> tuple:
    """Has the owner approved a brand guide built from their references?"""
    if not (refs_mod.paths(root)["base"] / "style-profile.json").is_file():
        return True, "brand guide", "comes after the style profile"
    s = brand_kit.status(root)
    detail = {"none": "make it with brand_kit.py propose and show it to the owner",
              "waiting": f"waiting for the owner to type: approve brand {s.get('id')}",
              "blocked": "the last guide failed the copy check; propose again",
              "changed": "the proposal changed after the guide was made; propose again",
              "stale": "the style profile changed after the guide was made; propose again"}.get(s["state"], "")
    return s["state"] == "in-use", "brand guide", detail


def cmd_doctor(root, _args) -> int:
    if (root / "profile.json").is_file():
        wf_state.apply_surface_defaults(root)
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
    tp = sub.add_parser("tips")
    tg = tp.add_mutually_exclusive_group()
    tg.add_argument("--on", action="store_true")
    tg.add_argument("--off", action="store_true")
    tg.add_argument("--check", action="store_true")
    mo_ = sub.add_parser("mode")
    mo_.add_argument("mode", nargs="?", choices=list(MODES))
    ins = sub.add_parser("install")
    ig = ins.add_mutually_exclusive_group()
    ig.add_argument("--check", action="store_true")
    ig.add_argument("--yes", action="store_true")
    a = sub.add_parser("profile")
    a.add_argument("--owner", required=True)
    a.add_argument("--linkedin-url")
    a.add_argument("--timezone")
    c = sub.add_parser("connectors")
    c.add_argument("--scheduler", choices=["publora", "none"], required=True)
    c.add_argument("--scraper", choices=["apify", "none"], required=True)
    v = sub.add_parser("voice")
    vg = v.add_mutually_exclusive_group(required=True)
    vg.add_argument("--check", action="store_true")
    vg.add_argument("--posts", type=int)
    vg.add_argument("--interview-done", action="store_true")
    v.add_argument("--source", choices=["pasted", "search", "scraper"], default="pasted")
    st = sub.add_parser("story")
    st.add_argument("--check", action="store_true", required=True)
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
    w.add_argument("--days", default=",".join(DEFAULT_DAYS),
                   help="posting days; default Tue,Wed,Thu")
    w.add_argument("--times", default=DEFAULT_TIME,
                   help="24-hour posting time(s) in the owner's time zone; default 14:00")
    w.add_argument("--channel", choices=["publora", "manual"], required=True)
    rc = sub.add_parser("reach")
    rc.add_argument("--mix")
    rc.add_argument("--polls-per-month", type=int)
    rc.add_argument("--links-in-body", choices=["on", "off"])
    ch = sub.add_parser("choices")
    ch.add_argument("--stops", required=True)
    ch.add_argument("--publish", choices=["auto", "manual"], required=True)
    ch.add_argument("--research", choices=["free", "deep"], default="free")
    ch.add_argument("--trending", choices=["on", "off"], default="on")
    ch.add_argument("--upcoming", choices=["on", "off"], default="on")
    ch.add_argument("--start", choices=["on-demand", "scheduled"], default="on-demand")
    cr = sub.add_parser("chrome")
    cr.add_argument("--result", choices=["ready", "no-extension", "no-chrome-tools", "skipped"], required=True)
    cr.add_argument("--analytics", choices=["chrome", "paste", "scraper"], default="paste")
    b = sub.add_parser("brand")
    bg = b.add_mutually_exclusive_group()
    bg.add_argument("--check", action="store_true")
    bg.add_argument("--skip", action="store_true")
    b.add_argument("--preset", choices=brand_mod.presets(), default=brand_mod.DEFAULT_PRESET)
    for key in BRAND_COLORS:
        b.add_argument(f"--{key}")
    for key in ("display", "display-italic", "sans", "sans-medium", "sans-semibold", "mono",
                "fonts-dir", "author", "header", "stamp", "look", "logo", "image-style"):
        b.add_argument(f"--{key}")
    b.add_argument("--motion-pace", choices=list(brand_mod.PACES))
    rf = sub.add_parser("refs")
    rf.add_argument("action", nargs="?", choices=["add", "attach", "list", "remove", "check"])
    rf.add_argument("--none", action="store_true")
    rf.add_argument("--file")
    rf.add_argument("--url")
    rf.add_argument("--kind", choices=list(refs_mod.KINDS))
    rf.add_argument("--owner", choices=list(refs_mod.OWNERS))
    rf.add_argument("--note")
    rf.add_argument("--id")
    rf.add_argument("--json", action="store_true")
    im = sub.add_parser("images")
    im.add_argument("--tool", choices=["none", "canva", "figma", "api"], required=True)
    im.add_argument("--cost-note")
    im.add_argument("--base-url")
    im.add_argument("--model")
    im.add_argument("--key-env")
    im.add_argument("--size")
    mo = sub.add_parser("motion")
    mg = mo.add_mutually_exclusive_group(required=True)
    mg.add_argument("--on", action="store_true")
    mg.add_argument("--off", action="store_true")
    mg.add_argument("--check", action="store_true")
    na = sub.add_parser("narration")
    ng = na.add_mutually_exclusive_group()
    ng.add_argument("--on", action="store_true")
    ng.add_argument("--off", action="store_true")
    ng.add_argument("--check", action="store_true")
    ng.add_argument("--install", action="store_true")
    na.add_argument("--tool", choices=list(voice_mod.TOOLS))
    na.add_argument("--voice")
    na.add_argument("--speed", type=float)
    na.add_argument("--captions", choices=["on", "off"])
    na.add_argument("--cost-note")
    na.add_argument("--base-url")
    na.add_argument("--model")
    na.add_argument("--api-voice")
    na.add_argument("--key-env")
    r = sub.add_parser("routines")
    rg = r.add_mutually_exclusive_group(required=True)
    rg.add_argument("--enable")
    rg.add_argument("--none", action="store_true")
    m = sub.add_parser("mark")
    m.add_argument("section")
    sub.add_parser("doctor")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    handlers = {"status": cmd_status, "mode": cmd_mode, "install": cmd_install, "profile": cmd_profile, "connectors": cmd_connectors,
                "voice": cmd_voice, "story": cmd_check_file("story-bank.md"),
                "names": cmd_names, "pillars": cmd_pillars, "phrases": cmd_phrases,
                "workflow": cmd_workflow, "reach": cmd_reach, "choices": cmd_choices,
                "chrome": cmd_chrome, "brand": cmd_brand, "images": cmd_images, "motion": cmd_motion, "narration": cmd_narration, "refs": cmd_refs, "routines": cmd_routines, "tips": cmd_tips, "mark": cmd_mark, "doctor": cmd_doctor}
    return handlers[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
