#!/usr/bin/env python3
"""The weekly results review: read the owner's own post numbers, log them.

    reach_cli.py start [--source chrome|paste|scraper]
    reach_cli.py record ITEM-ID --source chrome|paste|scraper --reactions N --comments N
                        [--reposts N] [--impressions N] [--url URL] [--notes "..."]
    reach_cli.py chrome-blocked --reason not-signed-in|no-extension|chrome-closed|no-chrome-tools|page-error
    reach_cli.py finish

Where the numbers come from, in order:

  chrome   Claude in Chrome reads the owner's own post analytics in their
           signed-in browser. Only when /setup recorded Chrome as ready and
           the owner chose it. Started by the owner, in a live session, never
           by a scheduled run. Only the owner's own analytics pages on
           linkedin.com, and only for posts not yet reviewed, with a cap on
           page loads (guard_chrome.py enforces both while a review is open).
  paste    The owner pastes reactions, comments, reposts and impressions.
  scraper  Counts from the optional scraper connector: reactions, comments,
           reposts. Never impressions.

"Since the last review" means items that went out (scheduled, manual or
published) and are in no finished review. With none, the review reads nothing.

State: <state>/reach/current.json (the open review),
<state>/reach/reviews.jsonl (one line per finished review) and
<state>/reach/results.jsonl (one line per logged result, read by
`reach_plan.py compare` for the morning-versus-afternoon test).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
from urllib.parse import urlparse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

OUT_STATUSES = ("scheduled", "manual", "published")
SOURCES = ("chrome", "paste", "scraper")
BLOCK_REASONS = {
    "not-signed-in": "LinkedIn showed a sign-in page in Chrome",
    "no-extension": "the Claude in Chrome extension isn't connected",
    "chrome-closed": "Chrome isn't open",
    "no-chrome-tools": "this session has no Claude in Chrome tools",
    "page-error": "the analytics page didn't load",
}
# Page loads allowed per review: two per post plus one for the activity list,
# never more than this ceiling. Keeps automated access to LinkedIn low.
READS_PER_POST = 2
READS_CEILING = 20
LOGIN_PATHS = ("/login", "/uas/", "/checkpoint", "/signup", "/authwall")
POST_LOG_HEAD = ["Item", "Week", "Type", "Slot", "Pillar", "Hook type", "Visual", "Reactions",
                 "Comments", "Reposts", "Impressions (owner)", "Notes"]


def reach_dir(root: pathlib.Path) -> pathlib.Path:
    return root / "reach"


def current_path(root: pathlib.Path) -> pathlib.Path:
    return reach_dir(root) / "current.json"


def load_current(root: pathlib.Path) -> dict | None:
    path = current_path(root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_current(root: pathlib.Path, data: dict) -> None:
    reach_dir(root).mkdir(parents=True, exist_ok=True)
    tmp = current_path(root).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(current_path(root))


def reviews(root: pathlib.Path) -> list[dict]:
    path = reach_dir(root) / "reviews.jsonl"
    out = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    return out


def due_items(root: pathlib.Path) -> list[tuple[str, dict]]:
    """Items that went out and are in no finished review."""
    done = {i for rec in reviews(root) for i in rec.get("items", [])}
    out = []
    for path in wf_state.find_items(root):
        meta, _ = wf_state.read_item(path)
        if meta.get("type") == "comment":
            continue
        if meta.get("status") in OUT_STATUSES and path.stem not in done:
            out.append((path.stem, meta))
    return out


def owner_handle(root: pathlib.Path) -> str:
    url = wf_state.load_profile(root).get("linkedin_url") or ""
    m = re.search(r"linkedin\.com/in/([^/?#]+)", url)
    return m.group(1).lower() if m else ""


def is_linkedin(url: str) -> bool:
    try:
        parts = urlparse(url)
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and (host == "linkedin.com" or host.endswith(".linkedin.com"))


def own_page(url: str, handle: str) -> tuple[bool, str]:
    """Whether a URL is one of the owner's own analytics or post pages."""
    if not is_linkedin(url):
        return False, "only linkedin.com pages are read in the results review"
    path = urlparse(url).path.lower()
    if any(path.startswith(p) for p in LOGIN_PATHS):
        return False, ("that's a LinkedIn sign-in page: the owner signs in themselves; run "
                       "`reach_cli.py chrome-blocked --reason not-signed-in` and offer paste")
    if path.startswith("/analytics/"):
        return True, "own analytics"
    if path.startswith("/feed/update/urn:li:activity:"):
        return True, "post page"
    m = re.match(r"/in/([^/]+)/recent-activity/", path)
    if m:
        if handle and m.group(1) == handle:
            return True, "own activity"
        return False, "that activity list isn't the owner's (or their profile link isn't set in /setup)"
    m = re.match(r"/posts/([^/_]+)_", path)
    if m:
        if handle and m.group(1) == handle:
            return True, "own post"
        return False, "that post isn't the owner's (or their profile link isn't set in /setup)"
    return False, "only the owner's own analytics, activity and post pages are read"


def read_cap(n_items: int) -> int:
    return min(READS_CEILING, READS_PER_POST * n_items + 1)


def pick_source(root: pathlib.Path, asked: str | None) -> tuple[str, str]:
    """The source for this review and a note on why."""
    profile = wf_state.load_profile(root)
    analytics = profile.get("analytics") or {}
    chosen = asked or analytics.get("source") or "paste"
    chrome_ready = analytics.get("chrome") == "ready"
    scraper_on = bool((profile.get("connectors") or {}).get("scraper"))
    if wf_state.scheduled_run():
        if scraper_on:
            return "scraper", "a scheduled run can only take scraper counts; Chrome and paste need the owner"
        return "", ("the results review is started by the owner in a live session; a scheduled run "
                    "has no Chrome and nobody to paste numbers")
    if chosen == "chrome" and not chrome_ready:
        return "paste", ("Chrome isn't recorded as ready (run `/setup chrome`), so this review takes "
                         "pasted numbers")
    if chosen == "scraper" and not scraper_on:
        return "paste", "the scraper isn't connected, so this review takes pasted numbers"
    return chosen, ""


def paste_template(items: list[str]) -> str:
    lines = ["Paste one line per post (impressions optional):"]
    lines += [f"  {i}: reactions N, comments N, reposts N, impressions N" for i in items]
    return "\n".join(lines)


# ---------------------------------------------------------------- commands


def cmd_start(root, args) -> int:
    open_review = load_current(root)
    if open_review:
        print(f"A review started {open_review.get('started')} is still open "
              f"(source {open_review.get('source')}). Record the rest, then `reach_cli.py finish`.")
        return 0
    last = reviews(root)
    last_date = last[-1].get("date") if last else "none yet"
    due = due_items(root)
    if not due:
        print(f"Nothing new since the last review ({last_date}): no posts to read, nothing opened.")
        return 0
    source, why = pick_source(root, args.source)
    if not source:
        print(why, file=sys.stderr)
        return 3
    ids = [i for i, _ in due]
    data = {"started": dt.date.today().isoformat(), "source": source, "items": ids, "recorded": [],
            "reads": 0, "cap": read_cap(len(ids)) if source == "chrome" else 0, "blocked": []}
    save_current(root, data)
    print(f"Results review open. Last review: {last_date}. Posts to read: {', '.join(ids)}")
    if why:
        print(f"Note: {why}.")
    if source == "chrome":
        handle = owner_handle(root)
        print("Source: chrome (the owner's signed-in browser).")
        print("Rules while the review is open (the Chrome guard enforces them):")
        print("  - Read only the owner's own pages on linkedin.com: their post analytics, their own "
              "activity list and their own posts.")
        if not handle:
            print("    Their profile link isn't set in /setup, so their activity list and /posts/ pages "
                  "are off limits: use the analytics pages.")
        print(f"  - At most {data['cap']} page loads in this review. No typing, forms or scripts in the page.")
        print("  - Chrome must be open. If LinkedIn shows a sign-in page, don't sign in for the owner: run "
              "`reach_cli.py chrome-blocked --reason not-signed-in` and offer paste.")
        print("  - Record each post with `reach_cli.py record ITEM --source chrome --url <the page you read> ...`.")
    elif source == "paste":
        print("Source: paste.")
        print(paste_template(ids))
    else:
        print("Source: scraper (reactions, comments, reposts; no impressions).")
    return 0


def _nonneg(name: str, value) -> int | None:
    if value is None:
        return None
    if value < 0:
        raise ValueError(f"{name} can't be negative")
    return value


def write_log_row(root: pathlib.Path, item: str, meta: dict, nums: dict, note: str) -> None:
    log = root / "post-log.md"
    if not log.is_file():
        log.write_text("# Post log\n\n| " + " | ".join(POST_LOG_HEAD) + " |\n| "
                       + " | ".join("---" for _ in POST_LOG_HEAD) + " |\n", encoding="utf-8")
    lines = log.read_text(encoding="utf-8").splitlines()
    header = None
    for line in lines:
        if line.startswith("|"):
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            break
    header = header or POST_LOG_HEAD
    keys = [h.lower() for h in header]
    old = {}
    row_at = None
    for n, line in enumerate(lines):
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and cells[0] == item:
                old = dict(zip(keys, cells))
                row_at = n
                break
    values = {
        "item": item, "week": meta.get("week", ""), "type": meta.get("type", ""),
        "slot": meta.get("slot", ""), "pillar": meta.get("pillar", ""),
        "hook type": meta.get("hook_type", old.get("hook type", "")),
        "visual": meta.get("visual", old.get("visual", "")),
        "reactions": nums["reactions"], "comments": nums["comments"], "reposts": nums["reposts"],
        "impressions (owner)": nums["impressions"], "notes": note,
    }
    cells = []
    for k in keys:
        v = values.get(k, old.get(k, ""))
        if v is None:
            v = old.get(k, "")
        cells.append(str(v).replace("|", "/").replace("\n", " "))
    row = "| " + " | ".join(cells) + " |"
    if row_at is None:
        lines.append(row)
    else:
        lines[row_at] = row
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_record(root, args) -> int:
    path = wf_state.find_item(root, args.item)
    if not path:
        print(f"no item {args.item}", file=sys.stderr)
        return 2
    meta, _ = wf_state.read_item(path)
    if meta.get("status") not in OUT_STATUSES:
        print(f"{args.item} is {meta.get('status')}: only posts that went out get results.", file=sys.stderr)
        return 3
    review = load_current(root)
    if not review:
        print("No results review is open: run `reach_cli.py start` first.", file=sys.stderr)
        return 3
    if args.source == "chrome" and review.get("source") != "chrome":
        print(f"This review takes {review.get('source')} numbers, not Chrome.", file=sys.stderr)
        return 3
    if args.source == "scraper":
        if not (wf_state.load_profile(root).get("connectors") or {}).get("scraper"):
            print("The scraper isn't connected.", file=sys.stderr)
            return 3
        if args.impressions is not None:
            print("The scraper can't see impressions; only the owner (paste) or Chrome can.", file=sys.stderr)
            return 3
    if args.source == "paste" and wf_state.scheduled_run():
        print("Pasted numbers come from the owner in a live session.", file=sys.stderr)
        return 3
    if args.source == "chrome":
        if not args.url:
            print("Give --url: the analytics or post page the numbers were read from.", file=sys.stderr)
            return 3
        ok, why = own_page(args.url, owner_handle(root))
        if not ok:
            print(f"Not recorded: {why}.", file=sys.stderr)
            return 3
    try:
        nums = {k: _nonneg(k, getattr(args, k)) for k in ("reactions", "comments", "reposts", "impressions")}
    except ValueError as err:
        print(str(err), file=sys.stderr)
        return 3
    note = f"{args.source}, read {dt.date.today().isoformat()}"
    if args.notes:
        note += f"; {args.notes}"
    write_log_row(root, path.stem, meta, nums, note)
    reach_dir(root).mkdir(parents=True, exist_ok=True)
    with (reach_dir(root) / "results.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"item": path.stem, "at": meta.get("at", ""), "kind": meta.get("kind", ""),
                             "type": meta.get("type", ""), "source": args.source,
                             "read": dt.date.today().isoformat(), **nums}) + "\n")
    moved = ""
    if meta.get("status") in ("scheduled", "manual"):
        if wf_state.scheduled_run():
            moved = " (status left as is: a scheduled run doesn't mark posts published)"
        else:
            old = meta["status"]
            meta["status"] = "published"
            wf_state.write_item(path, meta, wf_state.read_item(path)[1])
            moved = f"; {old} -> published"
    if path.stem not in review.setdefault("recorded", []):
        review["recorded"].append(path.stem)
    save_current(root, review)
    print(f"{path.stem}: logged from {args.source}{moved}")
    return 0


def cmd_chrome_blocked(root, args) -> int:
    review = load_current(root)
    if not review:
        print("No results review is open.", file=sys.stderr)
        return 3
    review.setdefault("blocked", []).append({"reason": args.reason, "date": dt.date.today().isoformat()})
    review["source"] = "paste"
    review["cap"] = 0
    save_current(root, review)
    left = [i for i in review.get("items", []) if i not in review.get("recorded", [])]
    print(f"Stopped reading in Chrome: {BLOCK_REASONS[args.reason]}.")
    if args.reason == "not-signed-in":
        print("Don't sign in for the owner. They can sign in to LinkedIn in Chrome themselves and start "
              "a new review later.")
    print("This review now takes pasted numbers.")
    if left:
        print(paste_template(left))
    return 0


def cmd_finish(root, _args) -> int:
    review = load_current(root)
    if not review:
        print("No results review is open.")
        return 0
    recorded = review.get("recorded", [])
    rec = {"date": dt.date.today().isoformat(), "started": review.get("started"),
           "source": review.get("source"), "items": recorded, "reads": review.get("reads", 0),
           "blocked": [b.get("reason") for b in review.get("blocked", [])]}
    reach_dir(root).mkdir(parents=True, exist_ok=True)
    with (reach_dir(root) / "reviews.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    current_path(root).unlink()
    left = [i for i in review.get("items", []) if i not in recorded]
    print(f"Review closed: {len(recorded)} logged" + (f"; not logged, kept for next time: {', '.join(left)}"
                                                     if left else "") + ".")
    print("Next: compare like with like and propose Keep, Stop and Test lines in learnings.md.")
    test = (wf_state.load_profile(root).get("reach") or {}).get("time_test") or {}
    if test.get("on"):
        print("A morning-versus-afternoon test is on: run `reach_plan.py compare` and add its result.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("start")
    st.add_argument("--source", choices=SOURCES)
    rc = sub.add_parser("record")
    rc.add_argument("item")
    rc.add_argument("--source", choices=SOURCES, required=True)
    rc.add_argument("--reactions", type=int, required=True)
    rc.add_argument("--comments", type=int, required=True)
    rc.add_argument("--reposts", type=int)
    rc.add_argument("--impressions", type=int)
    rc.add_argument("--url")
    rc.add_argument("--notes")
    cb = sub.add_parser("chrome-blocked")
    cb.add_argument("--reason", choices=sorted(BLOCK_REASONS), required=True)
    sub.add_parser("finish")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    return {"start": cmd_start, "record": cmd_record, "chrome-blocked": cmd_chrome_blocked,
            "finish": cmd_finish}[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main())
