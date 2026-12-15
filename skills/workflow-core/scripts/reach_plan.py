#!/usr/bin/env python3
"""Reach defaults: check a week's plan, and run the morning-versus-afternoon test.

    reach_plan.py check WEEK [--json]          plan checks for one week (warnings only)
    reach_plan.py time-test start [--morning HH:MM] [--afternoon HH:MM] [--weeks N] [--from MONDAY]
    reach_plan.py time-test stop
    reach_plan.py time-test status
    reach_plan.py compare [--json]             morning against afternoon, from logged results

The defaults live in profile.json under "reach" and "workflow"; the owner's own
settings override them. Nothing here schedules, posts or changes a setting the
owner didn't ask for: `check` only warns, and `compare` only proposes. A change
to the posting time is the owner's own `/setup workflow` run.

Plan checks (each a warning the planner fixes or the owner accepts):

  count     more posts in the week than the profile's posts_per_week
  mix       a kind from reach.mix (story, framework, opinion) missing, when the
            week has at least as many posts as the mix has kinds
  kind      a post without a kind, so the mix can't be checked
  polls     more polls in a calendar month than reach.polls_per_month
  same-day  two posts on the same day

The time test alternates whole weeks: the first test week posts at the morning
time, the next at the afternoon time, and so on for reach.time_test.weeks weeks.
Alternating weeks, not days, means every posting day is tried at both times.
`post_calendar.py assign` uses the test time while the test runs.

`compare` reads reach/results.jsonl (one line per logged result, written by
`reach_cli.py record`) and groups posts by the hour they went out: before noon
is morning, noon or later is afternoon. It needs at least MIN_PER_GROUP posts on
each side, and it says plainly that a few weeks of posts is a small sample.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MIN_PER_GROUP = 2
OUT_STATUSES = ("scheduled", "manual", "published")


def _reach(profile: dict) -> dict:
    reach = profile.get("reach") or {}
    test = reach.get("time_test") or {}
    return {**reach, "time_test": test}


def _at(meta: dict) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(str(meta.get("at"))) if meta.get("at") else None
    except ValueError:
        return None


def week_items(root: pathlib.Path, week: str) -> list[tuple[str, dict]]:
    out = []
    for path in sorted((root / "weeks" / week / "items").glob("*.md")):
        meta, _ = wf_state.read_item(path)
        if meta.get("status") == "dropped" or meta.get("type") == "comment":
            continue
        out.append((path.stem, meta))
    return out


# ---------------------------------------------------------------- plan checks

def check_week(root: pathlib.Path, week: str) -> list[dict]:
    profile = wf_state.load_profile(root)
    reach = _reach(profile)
    items = week_items(root, week)
    out: list[dict] = []

    limit = profile["workflow"].get("posts_per_week")
    if isinstance(limit, int) and len(items) > limit:
        out.append({"check": "count", "detail": f"{len(items)} posts planned; the setup says {limit} a week. "
                    "Move the extra ones to an 'if you have time' line."})

    allowed = [f for f in profile.get("formats") or [] if f in wf_state.FORMATS]
    off = [i for i, m in items if allowed and (m.get("type") or "post") in wf_state.FORMATS
           and (m.get("type") or "post") not in allowed]
    if off:
        out.append({"check": "format", "detail": f"{', '.join(off)} use a format this setup leaves out "
                    f"(allowed: {', '.join(allowed)}). Make it a text post, or switch with `/setup mode full`."})

    mix = [k for k in reach.get("mix") or [] if k in wf_state.POST_KINDS]
    posts = [(i, m) for i, m in items if m.get("type") != "poll"]
    no_kind = [i for i, m in posts if not m.get("kind")]
    if no_kind:
        out.append({"check": "kind", "detail": "No kind (story, framework, opinion or other) on: "
                    + ", ".join(no_kind) + ". Set one so the weekly mix can be checked."})
    if mix and len(posts) >= len(mix):
        have = {m.get("kind") for _, m in posts}
        missing = [k for k in mix if k not in have]
        if missing:
            out.append({"check": "mix", "detail": "The weekly mix has no " + " or ".join(missing)
                        + " post. The default week is one story, one framework and one opinion post."})

    cap = reach.get("polls_per_month")
    if isinstance(cap, int):
        months: dict[str, list[str]] = {}
        for path in wf_state.find_items(root):
            meta, _ = wf_state.read_item(path)
            when = _at(meta)
            if meta.get("type") != "poll" or meta.get("status") == "dropped" or not when:
                continue
            months.setdefault(when.strftime("%Y-%m"), []).append(path.stem)
        mine = {(_at(m) or dt.datetime.min).strftime("%Y-%m") for i, m in items if m.get("type") == "poll" and _at(m)}
        for month in sorted(mine):
            if len(months.get(month, [])) > cap:
                out.append({"check": "polls", "detail": f"{len(months[month])} polls in one month "
                            f"({', '.join(months[month])}); the setup allows {cap}."})

    days: dict[str, list[str]] = {}
    for i, m in items:
        when = _at(m)
        if when:
            days.setdefault(when.date().isoformat(), []).append(i)
    for day, ids in sorted(days.items()):
        if len(ids) > 1:
            out.append({"check": "same-day", "detail": f"{', '.join(ids)} go out on the same day. "
                        "One post a day gives each one room."})
    return out


def cmd_check(root, args) -> int:
    found = check_week(root, args.week)
    if args.json:
        print(json.dumps({"week": args.week, "warnings": found}, indent=2))
        return 0
    if not found:
        print(f"Week {args.week}: plan checks pass (count, formats, mix, polls, one post a day).")
        return 0
    print(f"Week {args.week}: {len(found)} plan warning(s). Fix them in the plan or tell the owner why not:")
    for f in found:
        print(f"- {f['check']}: {f['detail']}")
    return 0


# ---------------------------------------------------------------- time test

def test_clock(profile: dict, monday: dt.date) -> str | None:
    """The test time for the week starting `monday`, or None outside a running test."""
    test = _reach(profile)["time_test"]
    if not test.get("on") or not test.get("start"):
        return None
    try:
        start = dt.date.fromisoformat(test["start"])
    except ValueError:
        return None
    weeks = test.get("weeks") if isinstance(test.get("weeks"), int) else 4
    idx = (monday - start).days // 7
    if (monday - start).days % 7 or not 0 <= idx < weeks:
        return None
    clock = test.get("morning") if idx % 2 == 0 else test.get("afternoon")
    return clock if isinstance(clock, str) and CLOCK.fullmatch(clock) else None


def next_monday(today: dt.date) -> dt.date:
    return today + dt.timedelta(days=(7 - today.weekday()) % 7 or 7)


def cmd_time_test(root, args) -> int:
    profile = wf_state.load_profile(root)
    test = _reach(profile)["time_test"]
    if args.action == "status":
        if not test.get("on"):
            print("Time test: off. Start it with `reach_plan.py time-test start`.")
            return 0
        start = dt.date.fromisoformat(test["start"])
        end = start + dt.timedelta(weeks=int(test.get("weeks") or 4))
        state = "running" if dt.date.today() < end else "finished: run `reach_plan.py compare`"
        print(f"Time test: {state}. Weeks from {start.isoformat()} to {end.isoformat()}, "
              f"morning {test.get('morning')} and afternoon {test.get('afternoon')}, alternating by week.")
        return 0
    if wf_state.scheduled_run():
        print("The time test is started or stopped by the owner in a live session.", file=sys.stderr)
        return 3
    if args.action == "stop":
        profile.setdefault("reach", {}).setdefault("time_test", {})["on"] = False
        wf_state.save_profile(root, profile)
        print("Time test stopped. Posts go back to the setup's times.")
        return 0
    morning = args.morning or test.get("morning") or "08:30"
    afternoon = args.afternoon or test.get("afternoon") or "14:00"
    for clock in (morning, afternoon):
        if not CLOCK.fullmatch(clock):
            print("Times must be 24-hour HH:MM.", file=sys.stderr)
            return 2
    if int(morning[:2]) >= 12 or int(afternoon[:2]) < 12:
        print("The morning time must be before noon and the afternoon time noon or later.", file=sys.stderr)
        return 2
    weeks = args.weeks if args.weeks is not None else int(test.get("weeks") or 4)
    if not 2 <= weeks <= 12 or weeks % 2:
        print("Weeks must be an even number from 2 to 12, so both times get the same number of weeks.",
              file=sys.stderr)
        return 2
    if args.start:
        try:
            start = dt.date.fromisoformat(args.start)
        except ValueError:
            print("--from must be a date (YYYY-MM-DD).", file=sys.stderr)
            return 2
        if start.weekday() != 0:
            print("--from must be a Monday.", file=sys.stderr)
            return 2
    else:
        start = next_monday(dt.date.today())
    profile.setdefault("reach", {})["time_test"] = {"on": True, "morning": morning, "afternoon": afternoon,
                                                   "weeks": weeks, "start": start.isoformat()}
    wf_state.save_profile(root, profile)
    print(f"Time test set: {weeks} weeks from {start.isoformat()}, alternating {morning} and {afternoon} by week. "
          "Already dated posts keep their times. Log each post's results in the weekly review, then run "
          "`reach_plan.py compare` when it ends.")
    return 0


# ---------------------------------------------------------------- compare

def results(root: pathlib.Path) -> list[dict]:
    path = root / "reach" / "results.jsonl"
    latest: dict[str, dict] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("item"):
                latest[rec["item"]] = rec
    return list(latest.values())


def _avg(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def compare(root: pathlib.Path) -> dict:
    groups: dict[str, list[dict]] = {"morning": [], "afternoon": []}
    for rec in results(root):
        try:
            when = dt.datetime.fromisoformat(str(rec.get("at")))
        except ValueError:
            continue
        groups["morning" if when.hour < 12 else "afternoon"].append(rec)
    out: dict = {"groups": {}}
    for name, recs in groups.items():
        row = {"posts": len(recs)}
        for key in ("reactions", "comments", "reposts", "impressions"):
            row[key] = _avg([r[key] for r in recs if isinstance(r.get(key), int)])
        out["groups"][name] = row
    m, a = out["groups"]["morning"], out["groups"]["afternoon"]
    if m["posts"] < MIN_PER_GROUP or a["posts"] < MIN_PER_GROUP:
        out["verdict"] = "not-enough"
        return out
    # Impressions when both sides have them, else reactions plus comments.
    if m["impressions"] is not None and a["impressions"] is not None:
        metric, mv, av = "impressions", m["impressions"], a["impressions"]
    else:
        metric = "reactions and comments"
        mv = (m["reactions"] or 0) + (m["comments"] or 0)
        av = (a["reactions"] or 0) + (a["comments"] or 0)
    out["metric"] = metric
    if max(mv, av) == 0 or abs(mv - av) / max(mv, av) < 0.2:
        out["verdict"] = "no-clear-winner"
    else:
        out["verdict"] = "morning" if mv > av else "afternoon"
    return out


def cmd_compare(root, args) -> int:
    res = compare(root)
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    for name in ("morning", "afternoon"):
        g = res["groups"][name]
        parts = [f"{g['posts']} posts"] + [f"{k} {g[k]}" for k in ("reactions", "comments", "impressions")
                                          if g[k] is not None]
        print(f"{name.title()}: " + ", ".join(parts) + " (averages)")
    verdict = res["verdict"]
    if verdict == "not-enough":
        print(f"Not enough posts yet: the comparison needs at least {MIN_PER_GROUP} logged posts at each time.")
    elif verdict == "no-clear-winner":
        print(f"No clear winner on {res['metric']} (under a fifth apart). Keeping the current time is fine.")
    else:
        test = _reach(wf_state.load_profile(root))["time_test"]
        clock = test.get(verdict) or ""
        print(f"Proposal: {verdict} did better on {res['metric']}. This is a small sample, so treat it as "
              f"a hint, not proof. To switch, the owner runs `/setup workflow` with the time {clock}.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("week")
    c.add_argument("--json", action="store_true")
    t = sub.add_parser("time-test")
    t.add_argument("action", choices=["start", "stop", "status"])
    t.add_argument("--morning")
    t.add_argument("--afternoon")
    t.add_argument("--weeks", type=int)
    t.add_argument("--from", dest="start")
    cp = sub.add_parser("compare")
    cp.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    return {"check": cmd_check, "time-test": cmd_time_test, "compare": cmd_compare}[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main())
