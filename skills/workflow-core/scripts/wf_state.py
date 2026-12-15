"""Shared state helpers for the LinkedIn content workflow.

Everything the agents hand to each other lives in one state folder:

    <state>/
      weeks/<monday>/research.md        trend-scout output
      weeks/<monday>/plan.md            content-strategist output (Gate A)
      weeks/<monday>/items/<ID>.md      one file per post, poll, article, ebook
      weeks/<monday>/review/<ID>.json   compliance-reviewer verdict
      watch/upcoming.md                 release-watcher output
      approvals.jsonl                   written ONLY by the approval hook
      post-log.md, learnings.md         reach-analyst output (Gate C)
      reach/                            results review state, written by reach_cli.py
      profile.json                      owner name and rule switches (setup)
      voice-profile.md, story-bank.md   the owner's voice and material
      denylist.txt                      local names that must never appear

The folder is resolved from LINKEDIN_STATE_DIR, else ./linkedin-state under
the session's working folder. It is personal data and is gitignored.

Standard library only, so the hooks run anywhere Python 3.9+ runs.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import pathlib
import re
from typing import Optional

STATUSES = [
    "idea",        # trend-scout or release-watcher suggested it
    "planned",     # in the week plan, waiting on Gate A
    "plan-approved",  # the owner approved the plan (Gate A)
    "drafted",     # post-writer or longform-writer wrote it
    "designed",    # visual-designer attached a visual (optional step)
    "reviewed",    # compliance-reviewer passed it
    "approved",    # the owner approved the exact text (Gate B), hook-written
    "scheduled",   # publisher scheduled it in Publora
    "manual",      # publisher handed it to the owner to post by hand (poll, PDF, article)
    "published",   # live; reach-analyst may read it
    "dropped",
]

# Which stage may move an item from which status to which.
TRANSITIONS = {
    "planned": {"plan-approved", "dropped"},
    "idea": {"planned", "dropped"},
    "plan-approved": {"drafted", "dropped"},
    "drafted": {"designed", "reviewed", "drafted", "dropped"},
    "designed": {"reviewed", "drafted", "dropped"},
    "reviewed": {"approved", "drafted", "dropped"},
    "approved": {"scheduled", "manual", "drafted", "dropped"},
    "scheduled": {"published", "approved", "dropped"},
    "manual": {"published", "dropped"},
    "published": set(),
    "dropped": set(),
}

ITEM_TYPES = {"post", "poll", "article", "carousel", "ebook", "comment"}
# What a post does for the weekly mix (profile reach.mix): set by the planner on new-item.
FORMATS = ("post", "carousel", "poll", "article")
POST_KINDS = ("story", "framework", "opinion", "other")
# Types Publora cannot carry; the publisher hands these to the owner. A carousel with a
# checked slide video (state_cli.py set-video) is the exception: the video can be scheduled.
MANUAL_TYPES = {"poll", "article", "carousel", "ebook"}
VIDEO_TYPES = {"post", "carousel"}

APPROVALS = "approvals.jsonl"


def state_dir(cwd: Optional[str] = None) -> pathlib.Path:
    env = os.environ.get("LINKEDIN_STATE_DIR")
    if env:
        return pathlib.Path(env).expanduser()
    return pathlib.Path(cwd or os.getcwd()) / "linkedin-state"


# Where the plugin's own files are. The shared scripts and settings live in the
# workflow-core skill (skills/workflow-core/scripts and .../config), so they travel
# with a skill folder: in chat on claude.ai only the folders of loaded skills are
# copied into the sandbox, and the plugin root is not there.
_CORE = pathlib.Path(__file__).resolve().parent.parent


def core_dir() -> pathlib.Path:
    """The workflow-core skill folder (holds scripts/ and config/)."""
    return _CORE


def config_dir() -> pathlib.Path:
    return _CORE / "config"


def skills_dir() -> pathlib.Path:
    """The folder that holds the plugin's skills (the parent of workflow-core)."""
    return _CORE.parent


def plugin_root() -> pathlib.Path:
    """The plugin folder in Claude Code and Cowork (where hooks/ and agents/ sit)."""
    return _CORE.parent.parent


def _find_skill_dir(name: str, marker: str) -> Optional[pathlib.Path]:
    """A sibling skill folder, or the same folder found near this one (chat sandbox)."""
    direct = skills_dir() / name
    if (direct / marker).is_file():
        return direct
    for base in list(_CORE.parents)[:4]:
        for hit in sorted(base.glob(f"*/{name}/{marker}")) + sorted(base.glob(f"*/*/{name}/{marker}")):
            return hit.parent.parent if "/" in marker else hit.parent
    return None


def engine_dir() -> pathlib.Path:
    """The visual engine's scripts folder. LINKEDIN_ENGINE_DIR overrides the search."""
    env = os.environ.get("LINKEDIN_ENGINE_DIR")
    if env:
        return pathlib.Path(env).expanduser()
    found = _find_skill_dir("visual-engine", "scripts/render.py")
    return (found or skills_dir() / "visual-engine") / "scripts"


# Where the session runs. Hooks (the approval guard, the content lint, the picture
# and Chrome guards) run in Claude Code and Cowork, never in chat on claude.ai, so
# chat stays drafts only. LINKEDIN_SURFACE overrides the detection.
SURFACES = ("claude-code", "cowork", "cowork-cloud", "chat", "scheduled")
HEARTBEAT = ".guard-alive"
HEARTBEAT_MAX_AGE = 12 * 3600


def surface() -> str:
    env = (os.environ.get("LINKEDIN_SURFACE") or "").strip().lower()
    if env in SURFACES:
        return env
    if scheduled_run():
        return "scheduled"
    entry = (os.environ.get("CLAUDE_CODE_ENTRYPOINT") or "").lower()
    if "cowork" in entry:
        remote = (os.environ.get("CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE") or "").lower()
        return "cowork-cloud" if (remote.startswith("cloud") or entry.startswith("remote")) else "cowork"
    if entry or os.environ.get("CLAUDECODE"):
        return "claude-code"
    return "chat"


def local_tools_ok() -> bool:
    """True where ffmpeg, Kokoro and Claude in Chrome can be used (the user's own computer)."""
    return surface() in ("claude-code", "cowork")


def touch_heartbeat(root: pathlib.Path) -> None:
    """Written by the hooks; its presence shows the guards are running in this setup."""
    try:
        root.mkdir(parents=True, exist_ok=True)
        (root / HEARTBEAT).write_text(_dt.datetime.now(_dt.timezone.utc).isoformat() + "\n", encoding="utf-8")
    except OSError:
        pass


def apply_surface_defaults(root: pathlib.Path) -> None:
    """Once per state folder, away from the owner's own computer (Cowork in the
    cloud, chat): motion loops and the local voice start off. The owner can turn
    motion back on; nothing changes on later runs."""
    if local_tools_ok() or not (root / "profile.json").is_file():
        return
    profile = load_profile(root)
    if (profile.get("setup") or {}).get("surface_defaults"):
        return
    profile["motion"] = {**(profile.get("motion") or {}), "on": False}
    profile.setdefault("narration", {})["on"] = False
    profile.setdefault("setup", {})["surface_defaults"] = surface()
    save_profile(root, profile)


def guards_alive(root: pathlib.Path) -> bool:
    """The hooks have run recently against this state folder (never true in chat)."""
    if surface() in ("chat", "scheduled"):
        return False
    path = root / HEARTBEAT
    try:
        age = _dt.datetime.now().timestamp() - path.stat().st_mtime
    except OSError:
        return False
    return age <= HEARTBEAT_MAX_AGE


PROFILE_DEFAULTS = {
    # lite or full, picked with `/setup mode` (Lite is the default for new users).
    # Empty until picked; existing profiles keep working as they were.
    "mode": "",
    "owner_name": "",
    "linkedin_url": "",
    "timezone": "",
    "focus": "",
    "pillars": [],
    "connectors": {"scheduler": "", "scraper": ""},
    "workflow": {
        "posts_per_week": 3,
        "days": [],
        "times": [],
        "publish_channel": "",
        # Stops: text (the final approval) is locked on; plan and draft are the
        # owner's choice and change only by a typed `gate <name> on|off`.
        "gates": {"plan": True, "draft": False, "text": True, "learnings": True},
        # What the owner picked in /setup; the wizard records it but never flips a gate.
        "requested_stops": [],
        # Optional plan slots: the week's main trending post and the upcoming watch.
        "slots": {"trending": True, "upcoming": True},
        # How a cycle starts: on-demand (/weekly-cycle) or scheduled routines too.
        "start": "on-demand",
    },
    # Reach defaults for everyone (the owner's own settings override them):
    # the weekly mix of post kinds, polls at most this many a month, links kept
    # out of the post body (a warning, so the link goes in the first comment),
    # and the morning-versus-afternoon test, off until `reach_plan.py time-test start`.
    "reach": {
        "mix": ["story", "framework", "opinion"],
        "polls_per_month": 1,
        "links_in_body": False,
        "time_test": {"on": False, "morning": "08:30", "afternoon": "14:00", "weeks": 4, "start": ""},
    },
    # free = Claude's web search only; deep = also the optional LinkedIn scraper.
    "research": {"depth": "free"},
    "voice": {"posts": None, "source": "", "interview": False},
    # Where the weekly review gets numbers: chrome (owner's signed-in browser),
    # paste (owner pastes them) or scraper (reactions and comments only).
    "analytics": {"source": "paste", "chrome": ""},
    # Where pictures come from: none (code scenes), canva, figma or api. Any tool
    # but none may cost money, so each picture request needs the owner's typed
    # `approve images <REQ-ID>`. The API key itself is never stored, only the
    # name of the environment variable that holds it.
    "images": {"tool": "none", "cost_note": "",
               "api": {"base_url": "", "model": "", "key_env": "LINKEDIN_IMAGE_API_KEY", "size": ""}},
    # Motion loops for single images (MP4 made with ffmpeg, which is free). On by
    # default; `/setup motion --off` keeps visuals as stills.
    "motion": {"on": True},
    # Voiceover for slide videos: the approved post text read aloud, with burned-in
    # captions and an SRT file. Off until /setup narration turns it on. kokoro is a
    # free voice on the owner's computer (one-time install); api may cost money, so
    # each video needs the owner's typed `approve voice <REQ-ID>` and scheduled runs
    # never use it. Not "voice", which is the writing-voice profile above.
    "narration": {"on": False, "tool": "kokoro", "voice": "af_heart", "speed": 1.0, "lang": "en-us",
                  "captions": True, "python": "", "model_dir": "", "cost_note": "",
                  "api": {"base_url": "", "model": "", "voice": "", "key_env": "LINKEDIN_VOICE_API_KEY"}},
    # Post formats the planner may use (Lite keeps to text posts with one still card).
    "formats": ["post", "carousel", "poll", "article"],
    # Design-rule and skill-change proposals from feedback (Lite keeps the notes only).
    "learning": {"proposals": True},
    "routines": [],
    "setup": {},
    "rules": {
        # Default checks for every owner: AI-signature phrasing (plus the
        # denylist, sources and the locked approval, which have no switch).
        "banned_phrases": True,
        # Stricter rules, off until the owner types `rule <name> on`.
        "dates": False,
        "quantities": False,
        "em_dash": False,
        "replace_people": False,
        "hashtags": {"min": 2, "max": 3},
        "extra_banned_phrases": [],
    },
}


def load_profile(root: pathlib.Path) -> dict:
    """The owner's setup from <state>/profile.json, filled in over the defaults.

    Nothing personal is hardcoded in the plugin: the owner's name and any
    rule switches come from this file, which `state_cli.py init` creates.
    """
    profile = json.loads(json.dumps(PROFILE_DEFAULTS))
    path = root / "profile.json"
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(profile.get(key), dict) and isinstance(value, dict):
                    for sub, subval in value.items():
                        if isinstance(profile[key].get(sub), dict) and isinstance(subval, dict):
                            profile[key][sub].update(subval)
                        else:
                            profile[key][sub] = subval
                else:
                    profile[key] = value
            if isinstance(profile.get("owner_name"), str):
                profile["owner_name"] = profile["owner_name"].strip()
            else:
                profile["owner_name"] = ""
    # The text gate (approval of the exact words before publishing) can't be
    # switched off: the publish guard depends on it.
    profile["workflow"]["gates"]["text"] = True
    return profile


def save_profile(root: pathlib.Path, profile: dict) -> None:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "profile.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def owner_name(root: pathlib.Path) -> str:
    """The owner's name for messages, or 'the owner' before setup."""
    return load_profile(root)["owner_name"] or "the owner"


def monday_of(day: Optional[_dt.date] = None) -> str:
    day = day or _dt.date.today()
    return (day - _dt.timedelta(days=day.weekday())).isoformat()


# ---------------------------------------------------------------- items

_FRONT = re.compile(r"\A---\n(.*?)\n---\n?", re.S)


def parse_front(text: str) -> tuple[dict, str]:
    """Tiny frontmatter reader: `key: value` lines only, no nesting."""
    m = _FRONT.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta, text[m.end():]


def dump_front(meta: dict, body: str) -> str:
    lines = ["---"] + [f"{k}: {v}" for k, v in meta.items()] + ["---", ""]
    return "\n".join(lines) + body.lstrip("\n")


def sections(body: str) -> dict:
    """Split '## Heading' sections. Keys are lower-cased headings."""
    out, current, buf = {}, None, []
    for line in body.splitlines():
        if line.startswith("## "):
            if current is not None:
                out[current] = "\n".join(buf).strip("\n")
            current, buf = line[3:].strip().lower(), []
        elif current is not None:
            buf.append(line)
    if current is not None:
        out[current] = "\n".join(buf).strip("\n")
    return out


# Sections whose words go public. Everything else (notes, sources, spec
# paths) is internal and is not linted for dates.
PUBLIC_SECTIONS = ("post", "comment", "first comment", "poll question", "poll options",
                   "article", "visual text", "ebook")


def public_text(body: str) -> dict:
    sec = sections(body)
    return {k: v for k, v in sec.items() if k in PUBLIC_SECTIONS and v.strip()}


def normalise(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    return "\n".join(lines).strip()


def sha(text: Optional[str]) -> str:
    if text is None or not normalise(text):
        return ""
    return hashlib.sha256(normalise(text).encode("utf-8")).hexdigest()


def find_items(root: pathlib.Path) -> list[pathlib.Path]:
    return sorted(root.glob("weeks/*/items/*.md"))


def find_item(root: pathlib.Path, item_id: str) -> Optional[pathlib.Path]:
    for path in find_items(root):
        if path.stem.lower() == item_id.lower():
            return path
    return None


def read_item(path: pathlib.Path) -> tuple[dict, str]:
    return parse_front(path.read_text(encoding="utf-8"))


def write_item(path: pathlib.Path, meta: dict, body: str) -> None:
    path.write_text(dump_front(meta, body), encoding="utf-8")


def item_hashes(body: str) -> dict:
    sec = sections(body)
    return {
        "post_sha": sha(sec.get("post") or sec.get("comment") or sec.get("poll question") or sec.get("article")),
        "comment_sha": sha(sec.get("first comment")),
        "full_sha": sha(json.dumps(public_text(body), sort_keys=True)),
    }


def video_path(root: pathlib.Path, meta: dict) -> Optional[pathlib.Path]:
    """The item's video file (a slide video or loop set with set-video), or None."""
    name = str(meta.get("video") or "").strip()
    if not name:
        return None
    path = pathlib.Path(name)
    return path if path.is_absolute() else root / path


def file_sha(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def video_problem(root: pathlib.Path, meta: dict, rec: Optional[dict]) -> str:
    """Why the item's video can't go out under this approval, or ''."""
    if not rec or not rec.get("video_sha"):
        return "the approval doesn't include a video"
    path = video_path(root, meta)
    if not path or not path.is_file():
        return "the approved video file is missing"
    if file_sha(path) != rec["video_sha"]:
        return "the video changed after it was approved"
    return ""


# ---------------------------------------------------------------- approvals

def approvals(root: pathlib.Path) -> list[dict]:
    path = root / APPROVALS
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def active_approval(root: pathlib.Path, item_id: str) -> Optional[dict]:
    """Latest approve/revoke record for an item; None if revoked or absent."""
    latest = None
    for rec in approvals(root):
        if rec.get("id", "").lower() == item_id.lower():
            latest = rec
    if latest and latest.get("action") == "approve":
        return latest
    return None


def append_approval(root: pathlib.Path, record: dict) -> None:
    root.mkdir(parents=True, exist_ok=True)
    record = {"ts": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"), **record}
    with (root / APPROVALS).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def approved_by_hash(root: pathlib.Path, post_sha: str) -> Optional[dict]:
    """Find an active item approval whose approved post text has this hash."""
    if not post_sha:
        return None
    ids = {rec.get("id") for rec in approvals(root) if rec.get("post_sha") == post_sha}
    for item_id in ids:
        rec = active_approval(root, item_id)
        if rec and rec.get("post_sha") == post_sha:
            return rec
    return None


def plan_path(root: pathlib.Path, week: str) -> pathlib.Path:
    return root / "weeks" / week / "plan.md"


def plan_gate_on(root: pathlib.Path) -> bool:
    return bool(load_profile(root)["workflow"]["gates"].get("plan", True))


def draft_gate_on(root: pathlib.Path) -> bool:
    return bool(load_profile(root)["workflow"]["gates"].get("draft", False))


def drafts_digest(root: pathlib.Path, week: str) -> str:
    """Hash of the post text of every drafted item in the week (status drafted or later)."""
    parts = []
    for path in sorted((root / "weeks" / week / "items").glob("*.md")):
        meta, body = read_item(path)
        if meta.get("status") in ("planned", "idea", "plan-approved", "dropped"):
            continue
        parts.append(f"{path.stem}:{item_hashes(body)['post_sha']}")
    return sha("\n".join(parts))


def drafts_approved(root: pathlib.Path, week: str) -> bool:
    """The optional draft stop: the owner typed `approve drafts <monday>` on these drafts."""
    if not draft_gate_on(root):
        return True
    rec = active_approval(root, f"drafts-{week}")
    return bool(rec and rec.get("post_sha") == drafts_digest(root, week))


def scheduled_run() -> bool:
    """True inside a scheduled routine run, which stops at drafts and never publishes."""
    return os.environ.get("LINKEDIN_RUN_MODE", "").strip().lower() == "scheduled"


def plan_approved(root: pathlib.Path, week: str) -> bool:
    if not plan_gate_on(root):
        return True
    plan = plan_path(root, week)
    if not plan.is_file():
        return False
    rec = active_approval(root, f"plan-{week}")
    return bool(rec and rec.get("post_sha") == sha(plan.read_text(encoding="utf-8")))
