#!/usr/bin/env python3
"""Day-by-day calendar and ready-to-post packs.

Every item gets a real day, time and time zone, and every approved post gets one
folder that holds everything needed to post it by hand, schedule it in LinkedIn's
own scheduler, or check what the scheduler sent:

    <state>/calendar.md                     one line per post, soonest first
    <state>/calendar.ics                    optional: one event per post with a reminder
    <state>/packs/<YYYY-MM-DD>-<ITEM-ID>/
      post.txt            the exact approved text
      first-comment.txt   if the item has one
      visual.png | carousel.pdf | ebook.pdf | video.mp4 (+ poster.png)
      alt-text.txt        what the visual shows, for screen readers
      card.md             day, date, time and zone, route, status, approval and
                          text check, and the posting checklist

Dates live only in folder names, card.md and the calendar. They never go into
post text, comments or visuals.

    post_calendar.py slot ITEM-ID --date YYYY-MM-DD --time HH:MM [--tz ZONE]
    post_calendar.py assign WEEK            give undated items of the week the setup's days and times
    post_calendar.py calendar [--ics]       write calendar.md (and calendar.ics)
    post_calendar.py next [--days 7]        today and the next days, for /lw-status
    post_calendar.py pack ITEM-ID [--visual FILE]   write or refresh the ready-to-post pack
    post_calendar.py mark ITEM-ID posted|scheduled  record what the owner did by hand
    post_calendar.py ics on|off [--reminder MINUTES]  the optional calendar file
    post_calendar.py show ITEM-ID           the pack for a phone: text to copy inline, files to attach
    post_calendar.py week-zip WEEK          one zip of the week's packs and the calendar, for apps
                                            where a single download is easier than a folder

`mark` is for the owner's own word: the approval hook records a typed
`posted <ITEM-ID>` or `scheduled <ITEM-ID>` line; in chat, where hooks don't
run, Claude runs `mark` only after the owner typed that line.

Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import zipfile
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lint_content  # noqa: E402
import reach_plan  # noqa: E402
import wf_state  # noqa: E402

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
ITEM_ID = r"W\d{4}-\d{2}-\d{2}-\d{2,3}"
MARK_LINE = re.compile(r"^\s*/?(posted|scheduled)\s+(" + ITEM_ID + r")\s*\.?\s*$", re.I | re.M)

# Calendar words for the item statuses.
CAL_STATUS = {
    "idea": "planned", "planned": "planned", "plan-approved": "planned",
    "drafted": "drafted", "designed": "drafted", "reviewed": "drafted",
    "approved": "approved", "manual": "approved", "scheduled": "scheduled",
    "published": "posted", "dropped": "dropped",
}
DONE = {"scheduled", "posted", "dropped"}
OUT = {"approved", "scheduled", "manual", "published"}


# ---------------------------------------------------------------- time

def _private_tzdata() -> bool:
    """Python on Windows has no time zone database. `/setup install` puts the tzdata package into the
    private Python in the state folder; borrow it from there. Pure data, so any Python version can read it."""
    try:
        import importlib
        import wf_state
        base = wf_state.state_dir() / "tools" / "venv"
        for site in list(base.glob("Lib/site-packages")) + list(base.glob("lib/python3*/site-packages")):
            if (site / "tzdata").is_dir() and str(site) not in sys.path:
                sys.path.append(str(site))
                importlib.invalidate_caches()
                return True
    except Exception:
        pass
    return False


def zone(name: str):
    """A tzinfo for an IANA name (Asia/Kolkata), UTC, or a fixed offset like +05:30."""
    name = (name or "").strip()
    if not name:
        raise ValueError("no time zone")
    if name.upper() in ("UTC", "Z", "GMT"):
        return dt.timezone.utc
    m = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", name)
    if m:
        delta = dt.timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))
        return dt.timezone(-delta if m.group(1) == "-" else delta)
    try:
        from zoneinfo import ZoneInfo, available_timezones
        return ZoneInfo(name)
    except Exception as exc:  # unknown name, or no time zone data on this computer
        if _private_tzdata():
            try:
                ZoneInfo.clear_cache()
                return ZoneInfo(name)
            except Exception:
                pass
        try:
            no_data = not available_timezones()
        except Exception:
            no_data = True
        if no_data:  # Windows Python ships without the time zone database
            raise ValueError(f"this computer's Python has no time zone data, so {name!r} can't be read. "
                             "Run /setup install and say yes to add it, or use an offset like +05:30 "
                             "instead") from exc
        raise ValueError(f"unknown time zone {name!r} (use a name like Asia/Kolkata, or an offset like +05:30)") \
            from exc


def item_at(meta: dict):
    """The item's slot as an aware datetime, or None."""
    raw = str(meta.get("at") or "").strip()
    if not raw:
        return None
    try:
        when = dt.datetime.fromisoformat(raw)
    except ValueError:
        return None
    if when.tzinfo is None:
        return None
    try:
        return when.astimezone(zone(meta.get("tz", ""))) if meta.get("tz") else when
    except ValueError:
        return when


def owner_zone(root: pathlib.Path):
    name = wf_state.load_profile(root).get("timezone") or ""
    try:
        return zone(name), name
    except ValueError:
        return None, ""


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def fmt(when: dt.datetime, tz_name: str = "") -> str:
    label = tz_name or when.strftime("%z")
    if re.fullmatch(r"[+-]\d{4}", label):
        label = f"UTC{label[:3]}:{label[3:]}"
    return f"{when.strftime('%a %d %b %Y, %H:%M')} {label}"


def set_slot(root: pathlib.Path, path: pathlib.Path, day: dt.date, clock: str, tz_name: str) -> dt.datetime:
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", clock):
        raise ValueError(f"time {clock!r} must be HH:MM, 24-hour")
    tzinfo = zone(tz_name)
    hour, minute = (int(x) for x in clock.split(":"))
    when = dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=tzinfo)
    meta, body = wf_state.read_item(path)
    meta.update({"date": day.isoformat(), "time": clock, "tz": tz_name, "at": when.isoformat()})
    wf_state.write_item(path, meta, body)
    return when


# ---------------------------------------------------------------- items

def route(root: pathlib.Path, meta: dict) -> str:
    if meta.get("route"):
        return str(meta["route"])
    if meta.get("status") == "scheduled":
        return "Publora"
    profile = wf_state.load_profile(root)
    manual = profile["workflow"].get("publish_channel") == "manual" or not profile["connectors"].get("scheduler")
    if meta.get("channel") == "publora" and not manual:
        return "Publora"
    return "by hand"


def cal_status(meta: dict, when, at_now: dt.datetime) -> str:
    status = CAL_STATUS.get(meta.get("status", "planned"), meta.get("status", "planned"))
    if meta.get("hand_scheduled") == "yes" and status == "approved":
        status = "scheduled"
    if when and when < at_now and status not in DONE:
        return "missed"
    return status


def rows(root: pathlib.Path, at_now: dt.datetime | None = None) -> list[dict]:
    at_now = at_now or now()
    out = []
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        if meta.get("type") == "comment":
            continue
        when = item_at(meta)
        out.append({"id": path.stem, "path": path, "meta": meta, "when": when,
                    "status": cal_status(meta, when, at_now), "route": route(root, meta)})
    far = dt.datetime.max.replace(tzinfo=dt.timezone.utc)
    out.sort(key=lambda r: (r["when"] or far, r["id"]))
    return out


# ---------------------------------------------------------------- calendar files

def write_calendar(root: pathlib.Path, ics: bool | None = None) -> pathlib.Path:
    tzinfo, tz_name = owner_zone(root)
    lines = ["# Post calendar", "",
             "Written by post_calendar.py. Times are in "
             + (tz_name or "each post's own time zone") + ". Statuses: planned, drafted, approved, "
             "scheduled, posted, missed.", "",
             "| Date | Time | Item | Title | Format | Route | Status |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    undated = []
    for r in rows(root):
        if r["status"] == "dropped":
            continue
        if not r["when"]:
            undated.append(r)
            continue
        when = r["when"].astimezone(tzinfo) if tzinfo else r["when"]
        title = str(r["meta"].get("title", "")).replace("|", "/")
        lines.append(f"| {when.strftime('%a %Y-%m-%d')} | {when.strftime('%H:%M')} | {r['id']} | {title} | "
                     f"{r['meta'].get('type', 'post')} | {r['route']} | {r['status']} |")
    if undated:
        lines += ["", "## No day yet", ""]
        lines += [f"- {r['id']}: {r['meta'].get('title', '')} ({r['status']}). Set it with "
                  f"`post_calendar.py slot {r['id']} --date YYYY-MM-DD --time HH:MM`." for r in undated]
    path = root / "calendar.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    want = ics if ics is not None else bool(wf_state.load_profile(root).get("calendar", {}).get("ics"))
    if want:
        write_ics(root)
    return path


def _ics_text(value: str) -> str:
    return (value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r", "").replace("\n", "\\n"))


def write_ics(root: pathlib.Path) -> pathlib.Path:
    minutes = int(wf_state.load_profile(root).get("calendar", {}).get("reminder_minutes", 30) or 30)
    stamp = now().strftime("%Y%m%dT%H%M%SZ")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Sealquill//post calendar//EN", "CALSCALE:GREGORIAN"]
    for r in rows(root):
        if not r["when"] or r["status"] in ("dropped", "posted"):
            continue
        start = r["when"].astimezone(dt.timezone.utc)
        end = start + dt.timedelta(minutes=15)
        out += ["BEGIN:VEVENT", f"UID:{r['id']}@sealquill", f"DTSTAMP:{stamp}",
                f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}", f"DTEND:{end.strftime('%Y%m%dT%H%M%SZ')}",
                "SUMMARY:" + _ics_text(f"LinkedIn post: {r['meta'].get('title', r['id'])}"),
                "DESCRIPTION:" + _ics_text(f"{r['id']} goes out {r['route']} ({r['status']}). "
                                           f"Pack: packs/{pack_name(r['meta'], r['id'])}/"),
                "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + _ics_text("Post on LinkedIn soon"),
                f"TRIGGER:-PT{minutes}M", "END:VALARM", "END:VEVENT"]
    out.append("END:VCALENDAR")
    path = root / "calendar.ics"
    path.write_text("\r\n".join(out) + "\r\n", encoding="utf-8")
    return path


def next_days(root: pathlib.Path, days: int = 7, at_now: dt.datetime | None = None) -> list[str]:
    at_now = at_now or now()
    tzinfo, _ = owner_zone(root)
    local_now = at_now.astimezone(tzinfo) if tzinfo else at_now
    today = local_now.date()
    end = today + dt.timedelta(days=days)
    lines, missed = [], []
    for r in rows(root, at_now):
        if not r["when"] or r["status"] == "dropped":
            continue
        when = r["when"].astimezone(tzinfo) if tzinfo else r["when"]
        if r["status"] == "missed" and when.date() < today:
            missed.append(f"{r['id']} ({when.strftime('%a %Y-%m-%d %H:%M')})")
            continue
        if today <= when.date() <= end:
            label = "Today" if when.date() == today else when.strftime("%a %d %b")
            lines.append(f"- {label} {when.strftime('%H:%M')}: {r['meta'].get('title', '')} "
                         f"[{r['id']}, {r['meta'].get('type', 'post')}, {r['route']}, {r['status']}]")
    head = [f"Next {days} days:"] + (lines or ["- nothing on the calendar"])
    if missed:
        head.append("Missed (not posted or scheduled by their time): " + ", ".join(missed))
    return head


# ---------------------------------------------------------------- assigning days

def assign_week(root: pathlib.Path, week: str) -> tuple[list[str], list[str]]:
    """Give the week's undated items the setup's posting days and times, in item order.

    Returns (assigned, left). Nothing is assigned without a time zone, days and times in setup.
    """
    profile = wf_state.load_profile(root)
    tz_name = profile.get("timezone") or ""
    days = [d for d in profile["workflow"].get("days") or [] if d in DAYS]
    times = [t for t in profile["workflow"].get("times") or [] if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t)]
    items = []
    for path in sorted((root / "weeks" / week / "items").glob("*.md")):
        meta, _ = wf_state.read_item(path)
        if meta.get("status") == "dropped" or meta.get("type") == "comment":
            continue
        items.append((path, meta))
    todo = [p for p, m in items if not m.get("at")]
    if not todo:
        return [], []
    try:
        zone(tz_name)
        monday = dt.date.fromisoformat(week)
    except ValueError:
        return [], [p.stem for p in todo]
    if not days or not times:
        return [], [p.stem for p in todo]
    taken = {str(m.get("at")) for _, m in items if m.get("at")}
    # A running morning-versus-afternoon test sets one time for the whole week.
    test_time = reach_plan.test_clock(profile, monday)
    slots = []
    for i, day in enumerate(days):
        clock = test_time or (times[min(i, len(times) - 1)] if len(times) > 1 else times[0])
        slots.append((monday + dt.timedelta(days=DAYS.index(day)), clock))
    slots.sort()
    assigned, left = [], []
    for path in todo:
        while slots:
            day, clock = slots.pop(0)
            hour, minute = (int(x) for x in clock.split(":"))
            iso = dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone(tz_name)).isoformat()
            if iso in taken:
                continue
            set_slot(root, path, day, clock, tz_name)
            assigned.append(path.stem)
            break
        else:
            left.append(path.stem)
    return assigned, left


# ---------------------------------------------------------------- packs

def pack_name(meta: dict, item_id: str) -> str:
    return f"{meta.get('date') or 'undated'}-{item_id}"


def _visual_files(root: pathlib.Path, path: pathlib.Path, meta: dict) -> list[tuple[pathlib.Path, str]]:
    """(source, name in the pack) for the item's approved visual files."""
    out = []
    folder = path.parent.parent / "visuals"
    item_id = path.stem
    kind = meta.get("type", "post")
    if meta.get("visual"):
        src = pathlib.Path(meta["visual"])
        src = src if src.is_absolute() else root / src
        if src.is_file():
            out.append((src, f"{'carousel' if kind == 'carousel' else 'ebook' if kind == 'ebook' else 'visual'}"
                             f"{src.suffix.lower()}"))
    elif kind in ("carousel", "ebook") and (folder / f"{item_id}.pdf").is_file():
        out.append((folder / f"{item_id}.pdf", f"{kind}.pdf"))
    else:
        for name in (f"{item_id}-p01.png", f"{item_id}.png"):
            if (folder / name).is_file():
                out.append((folder / name, "visual.png"))
                break
    video = wf_state.video_path(root, meta)
    if video and video.is_file():
        out.append((video, "video.mp4"))
        poster = video.with_name(video.stem + "-poster.png")
        if poster.is_file():
            out.append((poster, "poster.png"))
    return out


def alt_text(body: str) -> str:
    sec = wf_state.sections(body)
    if sec.get("alt text", "").strip():
        return sec["alt text"].strip()
    words = [ln.lstrip("-*• ").strip() for ln in sec.get("visual text", "").splitlines() if ln.strip()]
    return ("A graphic that reads: " + "; ".join(words) + ".") if words else ""


CHECKLIST = {
    "Publora": ["Publora has it queued: open the post in Publora and check the time and the visual.",
                "If Publora shows an error, post this pack by hand or with LinkedIn's own scheduler "
                "(steps below), then type `scheduled <ID>` or `posted <ID>`."],
    # LinkedIn's own scheduler, as LinkedIn's help describes it: the clock icon next to Post,
    # a date and time from about 10 minutes to about three months ahead, Next, then Schedule.
    "computer": ["On linkedin.com, select Start a post.",
                 "Paste post.txt exactly as it is.",
                 "Add the visual (or the PDF as a document, or the video) and give it alt-text.txt as its alt text.",
                 "To post later, select the clock icon next to Post, pick the date and time above, "
                 "select Next, then Schedule. To post now, select Post.",
                 "Scheduled posts are listed under the clock icon, View all scheduled posts, "
                 "where you can change the time or the text."],
    "phone": ["In the LinkedIn app, tap Post and paste post.txt exactly as it is.",
              "Add the visual or the video from your phone's photos, with alt-text.txt as its alt text.",
              "To post later, tap the clock icon at the top, pick the date and time above, "
              "tap Next, then Schedule. To post now, tap Post."],
    "after": ["If there is a first comment, add first-comment.txt as the first comment right after it goes live "
              "(LinkedIn's scheduler doesn't hold first comments).",
              "Be around for the first hour or so to reply to early comments; ask Claude for reply drafts "
              "if that helps."],
}



def write_pack(root: pathlib.Path, item_id: str, visual: str | None = None) -> tuple[pathlib.Path | None, str]:
    """Write or refresh an approved item's pack. Returns (folder, message)."""
    path = wf_state.find_item(root, item_id)
    if not path:
        return None, f"no item {item_id}"
    meta, body = wf_state.read_item(path)
    item_id = path.stem
    if meta.get("status") not in OUT:
        return None, f"{item_id} is {meta.get('status')}; a pack is written once the owner approves the text"
    hashes = wf_state.item_hashes(body)
    rec = wf_state.active_approval(root, item_id)
    if not rec or rec.get("full_sha") != hashes["full_sha"]:
        return None, f"{item_id} has no approval matching its current text, so no pack is written"
    report = lint_content.lint_item(path, root)
    if not report["ok"]:
        return None, f"{item_id} fails the rule check now, so no pack is written:\n" + \
            lint_content.format_report(report)
    alt = alt_text(body)
    rules = lint_content.load_rules(root)
    denylist, _ = lint_content.load_denylist(root)
    allow = [a.strip() for a in meta.get("allow", "").split(";") if a.strip()]
    bad = [f for f in lint_content.lint_text(alt, "alt text", rules, denylist, allow) if f["severity"] == "error"]
    if bad:
        return None, f"{item_id}: the alt text breaks a rule ({bad[0]['rule']}: {bad[0]['match']}); fix the Alt text section"
    if visual:
        meta["visual"] = visual
    sec = wf_state.sections(body)
    text = sec.get("post") or sec.get("comment") or ""
    packs = root / "packs"
    for old in packs.glob(f"*-{item_id}"):
        if old.is_dir():
            shutil.rmtree(old)
    folder = packs / pack_name(meta, item_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "post.txt").write_text(wf_state.normalise(text) + "\n", encoding="utf-8")
    if wf_state.sha((folder / "post.txt").read_text(encoding="utf-8")) != hashes["post_sha"]:
        shutil.rmtree(folder)
        return None, f"{item_id}: the pack text didn't match the approved text, so the pack was removed"
    if sec.get("first comment", "").strip():
        (folder / "first-comment.txt").write_text(wf_state.normalise(sec["first comment"]) + "\n", encoding="utf-8")
    extra = []
    for label in ("poll question", "poll options", "article", "ebook"):
        if sec.get(label, "").strip():
            name = label.replace(" ", "-") + ".txt"
            (folder / name).write_text(wf_state.normalise(sec[label]) + "\n", encoding="utf-8")
            extra.append(name)
    files = _visual_files(root, path, meta)
    if visual and not any(n.startswith(("visual", "carousel", "ebook")) for _, n in files):
        return None, f"{item_id}: visual file {visual} not found"
    for src, name in files:
        shutil.copy2(src, folder / name)
    if alt:
        (folder / "alt-text.txt").write_text(alt + "\n", encoding="utf-8")
    if visual:
        wf_state.write_item(path, meta, body)
    (folder / "card.md").write_text(card(root, path, meta, hashes, rec, [n for _, n in files] + extra),
                                    encoding="utf-8")
    write_calendar(root)
    return folder, f"Pack ready: packs/{folder.name}/"


def card(root: pathlib.Path, path: pathlib.Path, meta: dict, hashes: dict, rec: dict, files: list[str]) -> str:
    when = item_at(meta)
    tzinfo, tz_name = owner_zone(root)
    how = route(root, meta)
    status = cal_status(meta, when, now())
    lines = [f"# {path.stem}: {meta.get('title', '')}", ""]
    if when:
        lines.append(f"- When: {fmt(when, meta.get('tz', ''))}")
        if tzinfo and when.utcoffset() != when.astimezone(tzinfo).utcoffset():
            lines.append(f"- In your time zone: {fmt(when.astimezone(tzinfo), tz_name)}")
    else:
        lines.append("- When: no day set yet (`post_calendar.py slot "
                     f"{path.stem} --date YYYY-MM-DD --time HH:MM`)")
    lines += [f"- Format: {meta.get('type', 'post')}",
              f"- Route: {how}",
              f"- Status: {status}",
              f"- Approval: {rec.get('id')} recorded {rec.get('ts', '')}",
              f"- Text check: {hashes['post_sha'][:12]} (post.txt must hash to this; any edit needs a new approval)",
              f"- Files: post.txt" + ("" if not files else ", " + ", ".join(sorted(set(files))))
              + (", first-comment.txt" if (path and wf_state.sections(wf_state.read_item(path)[1])
                                           .get("first comment", "").strip()) else "")
              + ", alt-text.txt", "",
              "## Posting checklist", ""]
    if meta.get("fallback_reason"):
        lines[lines.index("## Posting checklist")] = (
            f"Why this pack: it was going to Publora, but {meta['fallback_reason']}, so it is yours to post.\n\n"
            "## Posting checklist")
    if meta.get("type") == "poll":
        steps = ["Open LinkedIn, start a post and choose Create a poll.",
                 "Paste post.txt, then poll-question.txt and each line of poll-options.txt.",
                 "Post it at the time above (polls are posted by hand)."]
        lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    elif how == "Publora":
        lines += [f"{i}. {s}" for i, s in enumerate(CHECKLIST["Publora"], 1)]
        lines += ["", "### If you post it yourself instead", ""]
        lines += [f"{i}. {s}" for i, s in enumerate(CHECKLIST["computer"] + CHECKLIST["after"], 1)]
    else:
        if when and not (now() + dt.timedelta(minutes=10) <= when <= now() + dt.timedelta(days=90)):
            lines += ["LinkedIn's scheduler takes times from about 10 minutes to about three months ahead. "
                      "If this time is outside that, post it on the day or schedule it nearer the time.", ""]
        lines += ["### On a computer", ""]
        lines += [f"{i}. {s}" for i, s in enumerate(CHECKLIST["computer"], 1)]
        lines += ["", "### On the phone app", ""]
        lines += [f"{i}. {s}" for i, s in enumerate(CHECKLIST["phone"], 1)]
        lines += ["", "### After it goes live", ""]
        lines += [f"{i}. {s}" for i, s in enumerate(CHECKLIST["after"], 1)]
    lines += ["", f"When it is live or scheduled, type `posted {path.stem}` or `scheduled {path.stem}` "
              "on its own line so the calendar keeps up.", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- marks

def mark(root: pathlib.Path, item_id: str, what: str, session: str = "") -> str:
    path = wf_state.find_item(root, item_id)
    if not path:
        return f"NOT recorded: no item {item_id}"
    meta, body = wf_state.read_item(path)
    item_id = path.stem
    what = what.lower()
    if wf_state.scheduled_run():
        return f"NOT recorded for {item_id}: a scheduled run doesn't record posts."
    rec = wf_state.active_approval(root, item_id)
    status = meta.get("status")
    if status == "published":
        return f"{item_id} is already marked posted."
    if status not in ("approved", "manual", "scheduled") or not rec or \
            rec.get("full_sha") != wf_state.item_hashes(body)["full_sha"]:
        return (f"NOT recorded for {item_id}: it has no approval matching its current text "
                f"(status {status}). Only approved text goes out.")
    if what == "posted":
        meta["status"] = "published"
        if not meta.get("route"):
            meta["route"] = "Publora" if status == "scheduled" else "by hand"
    else:
        if status == "scheduled":
            return f"{item_id} is already scheduled in Publora."
        meta["status"] = "manual"
        meta["hand_scheduled"] = "yes"
        meta["route"] = "LinkedIn scheduler"
    wf_state.write_item(path, meta, body)
    wf_state.append_approval(root, {"action": "mark", "id": f"mark-{item_id}", "value": what, "session": session})
    if any((root / "packs").glob(f"*-{item_id}")):
        write_pack(root, item_id)
    write_calendar(root)
    return f"Recorded: {item_id} {'posted' if what == 'posted' else 'scheduled in LinkedIn'}; calendar updated."


def record_marks(root: pathlib.Path, prompt: str, session: str) -> list[str]:
    """Called by the approval hook with the owner's typed prompt."""
    return [mark(root, item_id, what, session) for what, item_id in MARK_LINE.findall(prompt)]


# ---------------------------------------------------------------- phone and zip

ATTACH = (".png", ".jpg", ".pdf", ".mp4")


def pack_folder(root: pathlib.Path, item_id: str):
    hits = sorted(p for p in (root / "packs").glob(f"*-{item_id}") if p.is_dir())
    return hits[-1] if hits else None


def show(root: pathlib.Path, item_id: str) -> tuple[int, str]:
    """A pack laid out for a phone chat: the text inline, ready to copy, then the files to attach."""
    path = wf_state.find_item(root, item_id)
    folder = pack_folder(root, path.stem if path else item_id)
    if not folder:
        return 2, f"No ready-to-post pack for {item_id} yet: it is made once the text is approved."
    lines = [f"{folder.name}", ""]
    card_text = (folder / "card.md").read_text(encoding="utf-8") if (folder / "card.md").is_file() else ""
    when = next((ln[len("- When: "):] for ln in card_text.splitlines() if ln.startswith("- When: ")), "")
    if when:
        lines += [f"When: {when}", ""]
    lines += ["Post text (copy it exactly; any edit needs a new approval):", "",
              (folder / "post.txt").read_text(encoding="utf-8").rstrip(), ""]
    if (folder / "first-comment.txt").is_file():
        lines += ["First comment:", "", (folder / "first-comment.txt").read_text(encoding="utf-8").rstrip(), ""]
    for extra in ("poll-question.txt", "poll-options.txt"):
        if (folder / extra).is_file():
            lines += [extra.replace("-", " ").replace(".txt", "").capitalize() + ":", "",
                      (folder / extra).read_text(encoding="utf-8").rstrip(), ""]
    files = sorted(f for f in folder.iterdir() if f.suffix.lower() in ATTACH and f.name != "poster.png")
    if files:
        lines += ["Attach:"] + [f"- {f}" for f in files]
    if (folder / "alt-text.txt").is_file():
        lines += ["", "Alt text: " + (folder / "alt-text.txt").read_text(encoding="utf-8").strip()]
    return 0, "\n".join(lines)


def week_zip(root: pathlib.Path, week: str) -> tuple[int, str]:
    """Zip the packs of the week's items and the calendar into packs/week-<WEEK>.zip."""
    ids = sorted(p.stem for p in (root / "weeks" / week / "items").glob("*.md"))
    folders = [f for f in (pack_folder(root, i) for i in ids) if f]
    if not folders:
        return 2, f"Week {week} has no ready-to-post packs yet."
    write_calendar(root)
    target = root / "packs" / f"week-{week}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for folder in folders:
            for f in sorted(folder.rglob("*")):
                if f.is_file():
                    z.write(f, f"{folder.name}/{f.relative_to(folder)}")
        if (root / "calendar.md").is_file():
            z.write(root / "calendar.md", "calendar.md")
    return 0, f"Week zip ready: {target} ({len(folders)} pack(s))"


# ---------------------------------------------------------------- command line

def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("slot")
    s.add_argument("item")
    s.add_argument("--date", required=True)
    s.add_argument("--time", required=True)
    s.add_argument("--tz")
    a = sub.add_parser("assign")
    a.add_argument("week")
    c = sub.add_parser("calendar")
    c.add_argument("--ics", action="store_true")
    n = sub.add_parser("next")
    n.add_argument("--days", type=int, default=7)
    k = sub.add_parser("pack")
    k.add_argument("item")
    k.add_argument("--visual")
    m = sub.add_parser("mark")
    m.add_argument("item")
    m.add_argument("what", choices=["posted", "scheduled"])
    sh = sub.add_parser("show")
    sh.add_argument("item")
    wz = sub.add_parser("week-zip")
    wz.add_argument("week")
    i = sub.add_parser("ics")
    i.add_argument("state", choices=["on", "off"])
    i.add_argument("--reminder", type=int)
    args = p.parse_args(argv)
    root = wf_state.state_dir()

    if args.cmd in ("show", "week-zip"):
        code, text = show(root, args.item) if args.cmd == "show" else week_zip(root, args.week)
        print(text, file=sys.stdout if code == 0 else sys.stderr)
        return code
    if args.cmd == "slot":
        path = wf_state.find_item(root, args.item)
        if not path:
            print(f"no item {args.item}", file=sys.stderr)
            return 2
        meta, _ = wf_state.read_item(path)
        if meta.get("status") in ("published", "dropped"):
            print(f"{path.stem} is {meta.get('status')}; its day can't change.", file=sys.stderr)
            return 3
        if meta.get("status") == "scheduled":
            print(f"{path.stem} is scheduled in Publora: move it there first (the publisher reschedules it), "
                  "then set the new day here.", file=sys.stderr)
            return 3
        tz_name = args.tz or wf_state.load_profile(root).get("timezone") or ""
        try:
            day = dt.date.fromisoformat(args.date)
            when = set_slot(root, path, day, args.time, tz_name)
        except ValueError as exc:
            msg = str(exc)
            if msg == "no time zone":
                msg = "no time zone: pass --tz, or add yours with /setup (setup_wizard.py profile --timezone)"
            print(msg, file=sys.stderr)
            return 2
        note = ""
        if any((root / "packs").glob(f"*-{path.stem}")):
            _, note = write_pack(root, path.stem)
            note = " " + note
        write_calendar(root)
        print(f"{path.stem}: {fmt(when, tz_name)}.{note}")
        return 0
    if args.cmd == "assign":
        assigned, left = assign_week(root, args.week)
        write_calendar(root)
        if assigned:
            print("Given a day and time: " + ", ".join(assigned))
        if left:
            print("Still without a day (set the time zone, days and times in /setup, or use slot): "
                  + ", ".join(left))
        if not assigned and not left:
            print("Every item of the week already has a day and time.")
        return 0
    if args.cmd == "calendar":
        path = write_calendar(root, ics=True if args.ics else None)
        print(f"Wrote {path.name}" + (" and calendar.ics" if (root / "calendar.ics").is_file() and
                                       (args.ics or wf_state.load_profile(root).get("calendar", {}).get("ics"))
                                       else ""))
        return 0
    if args.cmd == "next":
        print("\n".join(next_days(root, args.days)))
        return 0
    if args.cmd == "pack":
        folder, msg = write_pack(root, args.item, args.visual)
        print(msg, file=sys.stdout if folder else sys.stderr)
        return 0 if folder else 3
    if args.cmd == "mark":
        msg = mark(root, args.item, args.what)
        print(msg, file=sys.stderr if msg.startswith("NOT") else sys.stdout)
        return 3 if msg.startswith("NOT") else 0
    if args.cmd == "ics":
        profile = wf_state.load_profile(root)
        cal = profile.setdefault("calendar", {})
        cal["ics"] = args.state == "on"
        if args.reminder is not None:
            if not 0 <= args.reminder <= 1440:
                print("reminder must be 0 to 1440 minutes", file=sys.stderr)
                return 2
            cal["reminder_minutes"] = args.reminder
        wf_state.save_profile(root, profile)
        write_calendar(root)
        print(f"Calendar file {'on: calendar.ics is written with the calendar' if cal['ics'] else 'off'}."
              + (" Import it into your phone or Google Calendar yourself; nothing is added for you."
                 if cal["ics"] else ""))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
