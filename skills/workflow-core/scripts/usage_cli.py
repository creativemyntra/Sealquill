#!/usr/bin/env python3
"""Token use: what each workflow session actually used, read from Claude Code's own transcripts.

    usage_cli.py record [--hook]       read the session transcript named in the hook input (Stop and
                                       SubagentStop hooks) and save its totals
    usage_cli.py report [--week MONDAY] [--json] [--brief]
                                       totals per model and per agent, with the share read from cache

Where the numbers come from: every assistant message in a Claude Code
transcript carries a `usage` block (input, output, cache read and cache write
tokens) and the model name. This script adds those up, once per message.
Subagent transcripts are counted under the agent's name when Claude Code
stores them beside the session transcript or names them in the hook input.

What it can't see: anything not written to a transcript on this computer
(a scheduled routine run in the cloud, the claude.ai apps), and prices. It
reports tokens, not money, because prices change and differ by plan.

Files (inside the state folder; agents can't write them):
    usage/sessions/<session-id>.json   totals for one session, rewritten as it grows
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
SAFE_ID = re.compile(r"[^A-Za-z0-9._-]")


def usage_dir(root: pathlib.Path) -> pathlib.Path:
    return root / "usage" / "sessions"


def _empty() -> dict:
    return {f: 0 for f in FIELDS}


def read_transcript(path: pathlib.Path) -> dict:
    """{message_id: {"model", "agent", "usage", "time"}} from one JSONL transcript.
    A message can appear on several lines while it streams; the last one carries the final counts."""
    out: dict = {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict) or rec.get("type") != "assistant":
            continue
        msg = rec.get("message") or {}
        usage = msg.get("usage") or {}
        if not isinstance(usage, dict) or not any(isinstance(usage.get(f), int) for f in FIELDS):
            continue
        mid = msg.get("id") or rec.get("requestId") or rec.get("uuid")
        if not mid:
            continue
        model = msg.get("model") or "unknown"
        if model == "<synthetic>":
            continue
        out[mid] = {"model": model, "sidechain": bool(rec.get("isSidechain")),
                    "usage": {f: int(usage.get(f) or 0) for f in FIELDS},
                    "time": rec.get("timestamp", "")}
    return out


def subagent_files(transcript: pathlib.Path) -> list[pathlib.Path]:
    """Claude Code keeps subagent transcripts in <session>/subagents/*.jsonl beside <session>.jsonl."""
    folder = transcript.with_suffix("") / "subagents"
    return sorted(folder.glob("*.jsonl")) if folder.is_dir() else []


def agent_name(path: pathlib.Path) -> str:
    """The agent type, from the meta file Claude Code writes beside a subagent transcript, if any."""
    for meta in (path.with_suffix(".meta.json"), path.with_name(path.stem + ".json")):
        data = None
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            for key in ("agentType", "agent_type", "subagent_type", "name"):
                if isinstance(data.get(key), str) and data[key]:
                    return data[key]
    return "subagent"


def totals(messages: dict) -> dict:
    by_model: dict = {}
    by_agent: dict = {}
    first, last = "", ""
    for m in messages.values():
        for bucket, key in ((by_model, m["model"]), (by_agent, m["agent"])):
            row = bucket.setdefault(key, {**_empty(), "messages": 0})
            for f in FIELDS:
                row[f] += m["usage"][f]
            row["messages"] += 1
        t = m.get("time") or ""
        if t:
            first = min(first, t) if first else t
            last = max(last, t)
    return {"by_model": by_model, "by_agent": by_agent, "first": first, "last": last}


def record(root: pathlib.Path, event: dict) -> dict | None:
    session = SAFE_ID.sub("", str(event.get("session_id") or ""))[:80]
    tpath = event.get("transcript_path")
    if not session or not tpath:
        return None
    transcript = pathlib.Path(tpath).expanduser()
    messages: dict = {}
    for mid, m in read_transcript(transcript).items():
        messages[mid] = {**m, "agent": "subagent" if m["sidechain"] else "main"}
    extra = []
    if event.get("agent_transcript_path"):
        extra.append((pathlib.Path(event["agent_transcript_path"]).expanduser(),
                      str(event.get("agent_type") or "") or None))
    extra += [(p, None) for p in subagent_files(transcript)]
    seen = set()
    for path, name in extra:
        if path in seen:
            continue
        seen.add(path)
        label = name or agent_name(path)
        for mid, m in read_transcript(path).items():
            messages[mid] = {**m, "agent": label}
    if not messages:
        return None
    data = {"session": session, "recorded": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            **totals(messages)}
    folder = usage_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{session}.json"
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)
    return data


def sessions(root: pathlib.Path) -> list[dict]:
    out = []
    folder = usage_dir(root)
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            out.append(data)
    return out


def in_week(data: dict, monday: str) -> bool:
    try:
        start = _dt.date.fromisoformat(monday)
    except ValueError:
        return False
    stamp = (data.get("last") or data.get("recorded") or "")[:10]
    try:
        day = _dt.date.fromisoformat(stamp)
    except ValueError:
        return False
    return start <= day < start + _dt.timedelta(days=7)


def summarise(items: list[dict]) -> dict:
    by_model: dict = {}
    by_agent: dict = {}
    for data in items:
        for src, dst in ((data.get("by_model") or {}, by_model), (data.get("by_agent") or {}, by_agent)):
            for key, row in src.items():
                acc = dst.setdefault(key, {**_empty(), "messages": 0})
                for f in (*FIELDS, "messages"):
                    acc[f] += int(row.get(f) or 0)
    all_in = sum(r["input_tokens"] + r["cache_read_input_tokens"] + r["cache_creation_input_tokens"]
                 for r in by_model.values())
    cached = sum(r["cache_read_input_tokens"] for r in by_model.values())
    return {"sessions": len(items), "by_model": by_model, "by_agent": by_agent,
            "cache_read_share": round(cached / all_in, 3) if all_in else 0.0}


def _fmt(n: int) -> str:
    return f"{n:,}"


def report(root: pathlib.Path, week: str = "", as_json: bool = False, brief: bool = False) -> int:
    items = [d for d in sessions(root) if not week or in_week(d, week)]
    s = summarise(items)
    if as_json:
        print(json.dumps({"week": week or "all", **s}, indent=2))
        return 0
    scope = f"the week of {week}" if week else "all recorded sessions"
    if not items:
        print(f"Token use for {scope}: nothing recorded yet. The Stop hook records each session "
              "that runs on this computer.")
        return 0
    if brief:
        out = sum(r["output_tokens"] for r in s["by_model"].values())
        print(f"Token use for {scope}: {s['sessions']} session(s), {_fmt(out)} output tokens, "
              f"{round(s['cache_read_share'] * 100)}% of input read from cache.")
        return 0
    print(f"Token use for {scope} ({s['sessions']} session(s), from the transcripts on this computer)")
    print("")
    print("By model:")
    for model, r in sorted(s["by_model"].items(), key=lambda kv: -kv[1]["output_tokens"]):
        print(f"- {model}: input {_fmt(r['input_tokens'])}, output {_fmt(r['output_tokens'])}, "
              f"cache read {_fmt(r['cache_read_input_tokens'])}, cache write {_fmt(r['cache_creation_input_tokens'])}")
    print("By agent:")
    for agent, r in sorted(s["by_agent"].items(), key=lambda kv: -kv[1]["output_tokens"]):
        print(f"- {agent}: output {_fmt(r['output_tokens'])} over {r['messages']} message(s)")
    print(f"Share of input read from cache: {round(s['cache_read_share'] * 100)}%")
    print("Counts tokens only, not cost. Cloud routine runs are not on this computer, so they are not counted.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    rc = sub.add_parser("record")
    rc.add_argument("--hook", action="store_true")
    rp = sub.add_parser("report")
    rp.add_argument("--week", default="")
    rp.add_argument("--json", action="store_true")
    rp.add_argument("--brief", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "record":
        try:
            event = json.load(sys.stdin)
        except ValueError:
            return 0
        root = wf_state.state_dir(event.get("cwd"))
        if not root.is_dir():
            return 0
        try:
            record(root, event)
        except OSError:
            pass   # a hook never stops the session over bookkeeping
        return 0
    return report(wf_state.state_dir(), args.week, args.json, args.brief)


if __name__ == "__main__":
    sys.exit(main())
