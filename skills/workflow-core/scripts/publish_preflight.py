#!/usr/bin/env python3
"""Publishing pre-flight: Publora or the ready-to-post pack, item by item.

The publisher runs this before any Publora write. It decides, for each approved
item, whether it can go to Publora now or goes to the owner as a pack, and says
why in plain words. It never calls Publora itself: the publisher reads Publora's
`account_context` and `list_connections` first and passes what they showed as
flags. Anything the publisher couldn't confirm counts as a reason to use the pack,
so a missing answer never leads to a Publora call.

    publish_preflight.py check ITEM-ID [ITEM-ID ...]
        --connected yes|no          LinkedIn is connected in Publora (from list_connections)
        --queue-limit N             scheduled posts the plan allows in the queue (from account_context)
        --queued N                  posts already in the queue
        --horizon-days N            how far ahead the plan may schedule (from account_context)
        [--publora-failed]          a Publora call for these items failed: send them to the pack
        [--apply]                   move every item that goes to the pack to `manual`,
                                    record why, and refresh its pack and the calendar
        [--json]                    print the result as JSON

Checks, in order: the item is approved and its text still matches the approval;
the scheduling guards run in this session; setup sends this item to Publora;
Publora takes the format (no polls, articles, ebooks or PDF carousels; a carousel
needs its approved slide video); the text fits (post up to 3,000 characters,
first comment up to 1,250); the item has a day and time at least 10 minutes away;
LinkedIn is connected; the time is inside the plan's horizon; the queue has room.

Exit codes: 0 checked (see the result for each item), 2 bad input, 3 refused.
Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import post_calendar  # noqa: E402
import wf_state  # noqa: E402

POST_LIMIT = 3000
COMMENT_LIMIT = 1250
MIN_LEAD = dt.timedelta(minutes=10)
# LinkedIn's own scheduler takes times from about 10 minutes to about three months ahead.
LINKEDIN_WINDOW = dt.timedelta(days=90)
PACK_TYPES = {"poll": "a poll", "article": "an article", "ebook": "an ebook"}


def _pack(reason: str) -> dict:
    return {"route": "pack", "reason": reason}


def check_item(root: pathlib.Path, item_id: str, flags: dict, at_now: dt.datetime) -> dict:
    """One item's verdict, before the queue count. Keys: item, route, reason, when."""
    path = wf_state.find_item(root, item_id)
    if not path:
        return {"item": item_id, "route": "skip", "reason": "no such item"}
    meta, body = wf_state.read_item(path)
    item_id = path.stem
    out = {"item": item_id, "when": meta.get("at", "")}
    status = meta.get("status")
    if status != "approved":
        return out | {"route": "skip", "reason": f"it is {status}, not approved"}
    rec = wf_state.active_approval(root, item_id)
    if not rec or rec.get("full_sha") != wf_state.item_hashes(body)["full_sha"]:
        return out | {"route": "skip", "reason": "its text changed after approval, so it needs a new review"}
    if flags.get("publora_failed"):
        return out | _pack("the Publora call failed, and a failed call isn't retried another way")
    if not wf_state.guards_alive(root):
        return out | _pack("the scheduling guards don't run in this session, so nothing goes to Publora here")
    if post_calendar.route(root, meta) != "Publora":
        return out | _pack("setup sends this post by hand (no scheduler, or publishing is manual)")
    kind = meta.get("type", "post")
    if kind in PACK_TYPES:
        return out | _pack(f"it is {PACK_TYPES[kind]}, which Publora doesn't post")
    if kind == "carousel":
        why = wf_state.video_problem(root, meta, rec)
        if why:
            return out | _pack(f"it is a carousel and {why}; Publora doesn't take PDFs")
    sec = wf_state.sections(body)
    text = wf_state.normalise(sec.get("post") or sec.get("comment") or "")
    if len(text) > POST_LIMIT:
        return out | _pack(f"the post is {len(text)} characters; Publora takes up to {POST_LIMIT}")
    comment = wf_state.normalise(sec.get("first comment", ""))
    if len(comment) > COMMENT_LIMIT:
        return out | _pack(f"the first comment is {len(comment)} characters; Publora takes up to {COMMENT_LIMIT}")
    when = post_calendar.item_at(meta)
    if not when:
        return out | _pack("it has no day and time yet")
    if when - at_now < MIN_LEAD:
        return out | _pack("its time has passed or is less than 10 minutes away")
    connected = flags.get("connected")
    if connected != "yes":
        return out | _pack("LinkedIn isn't connected in Publora" if connected == "no"
                           else "the LinkedIn connection in Publora wasn't confirmed")
    horizon = flags.get("horizon_days")
    if horizon is None:
        return out | _pack("Publora's scheduling horizon wasn't confirmed")
    if when - at_now > dt.timedelta(days=horizon):
        return out | _pack(f"its time is beyond the {horizon} days ahead that the Publora plan allows")
    if flags.get("queue_limit") is None or flags.get("queued") is None:
        return out | _pack("the room in Publora's queue wasn't confirmed")
    return out | {"route": "publora", "reason": "ready for Publora"}


def check(root: pathlib.Path, items: list[str], flags: dict, at_now: dt.datetime | None = None) -> list[dict]:
    at_now = at_now or post_calendar.now()
    results = [check_item(root, item, flags, at_now) for item in items]
    room = None
    if flags.get("queue_limit") is not None and flags.get("queued") is not None:
        room = max(flags["queue_limit"] - flags["queued"], 0)
    # Soonest first, so the queue's room goes to the posts that are due first.
    for res in sorted((r for r in results if r["route"] == "publora"), key=lambda r: r.get("when", "")):
        if room is not None and room <= 0:
            res.update(_pack("Publora's queue is full for this plan"))
        elif room is not None:
            room -= 1
    for res in results:
        when = post_calendar.item_at({"at": res.get("when", "")})
        res["linkedin_scheduler_ok"] = bool(when and MIN_LEAD <= when - at_now <= LINKEDIN_WINDOW)
    return results


def apply(root: pathlib.Path, results: list[dict], session: str = "") -> list[str]:
    """Move pack items to manual with their reason, and refresh packs and the calendar."""
    notes = []
    for res in results:
        if res["route"] != "pack":
            continue
        path = wf_state.find_item(root, res["item"])
        meta, body = wf_state.read_item(path)
        meta.update({"status": "manual", "route": "by hand", "fallback_reason": res["reason"]})
        wf_state.write_item(path, meta, body)
        wf_state.append_approval(root, {"action": "fallback", "id": f"fallback-{path.stem}",
                                        "value": res["reason"], "session": session})
        folder, msg = post_calendar.write_pack(root, path.stem)
        notes.append(f"{path.stem}: to the pack ({res['reason']}). {msg}")
    post_calendar.write_calendar(root)
    return notes


def summary(results: list[dict], root: pathlib.Path) -> str:
    lines = []
    for res in results:
        when = post_calendar.item_at({"at": res.get("when", "")})
        at = post_calendar.fmt(when) if when else "no time set"
        word = {"publora": "Publora", "pack": "pack (post by hand or with LinkedIn's scheduler)",
                "skip": "skipped"}[res["route"]]
        line = f"- {res['item']} ({at}): {word}. {res['reason'][:1].upper()}{res['reason'][1:]}."
        if res["route"] == "pack" and not res["linkedin_scheduler_ok"] and when:
            line += " LinkedIn's own scheduler takes times up to about three months ahead, so post or schedule it nearer the day."
        lines.append(line)
    return "\n".join(lines)


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("items", nargs="+")
    c.add_argument("--connected", choices=["yes", "no"])
    c.add_argument("--queue-limit", type=int)
    c.add_argument("--queued", type=int)
    c.add_argument("--horizon-days", type=int)
    c.add_argument("--publora-failed", action="store_true")
    c.add_argument("--apply", action="store_true")
    c.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    for name in ("queue_limit", "queued", "horizon_days"):
        value = getattr(args, name)
        if value is not None and value < 0:
            print(f"--{name.replace('_', '-')} can't be negative", file=sys.stderr)
            return 2
    root = wf_state.state_dir()
    flags = {"connected": args.connected, "queue_limit": args.queue_limit,
             "queued": args.queued, "horizon_days": args.horizon_days,
             "publora_failed": args.publora_failed}
    results = check(root, args.items, flags)
    if args.apply and wf_state.scheduled_run():
        print("A scheduled run stops at drafts; the pre-flight only reports here.", file=sys.stderr)
        return 3
    notes = apply(root, results) if args.apply else []
    if args.json:
        print(json.dumps({"items": results, "applied": notes}, indent=2))
    else:
        print(summary(results, root))
        for note in notes:
            print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
