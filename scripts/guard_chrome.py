#!/usr/bin/env python3
"""PreToolUse hook for Claude in Chrome during the weekly results review.

Only acts while a results review that reads through Chrome is open
(<state>/reach/current.json with source "chrome"). Outside that review it
allows everything, so the owner's other use of Chrome is untouched.

While the review is open:

  opening a page (any tool given a url)   allowed only for the owner's own
                                          analytics, activity and post pages
                                          on linkedin.com, and only up to the
                                          review's page-load cap
  LinkedIn sign-in pages                  denied: the owner signs in themselves
  typing, form filling, scripts, uploads  denied: the review only reads
  clicks, scrolling, reading the page     allowed

If the review file exists but can't be read, the hook denies (fails closed).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import reach_cli  # noqa: E402
import wf_state  # noqa: E402

DENY_TOOLS = re.compile(r"javascript|form_input|file_upload|upload_image|shortcuts_execute", re.I)
TYPING_ACTIONS = {"type", "key"}


def decide(decision: str, reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def main() -> int:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        data = {}
    tool = str(data.get("tool_name", ""))
    tool_input = data.get("tool_input") or {}
    root = wf_state.state_dir(data.get("cwd"))
    path = reach_cli.current_path(root)
    if not path.exists():
        return 0
    review = reach_cli.load_current(root)
    if review is None:
        decide("deny", "The results review file can't be read, so Chrome stays closed to it. "
                       "Run `reach_cli.py finish` or remove reach/current.json.")
        return 0
    if review.get("source") != "chrome":
        return 0
    if DENY_TOOLS.search(tool):
        decide("deny", "The results review only reads pages: no scripts, forms or uploads in Chrome.")
        return 0
    if isinstance(tool_input, dict) and str(tool_input.get("action", "")).lower() in TYPING_ACTIONS:
        decide("deny", "The results review only reads pages: no typing in Chrome.")
        return 0
    url = tool_input.get("url") if isinstance(tool_input, dict) else None
    if not url:
        return 0
    url = str(url)
    if url not in ("back", "forward"):
        ok, why = reach_cli.own_page(url, reach_cli.owner_handle(root))
        if not ok:
            decide("deny", f"Results review: {why}.")
            return 0
    cap = int(review.get("cap") or 0)
    reads = int(review.get("reads") or 0)
    if reads >= cap:
        decide("deny", f"Results review: the cap of {cap} page loads is used up. Record what you have, "
                       "then take pasted numbers for the rest (`reach_cli.py chrome-blocked --reason page-error` "
                       "if a page wouldn't load).")
        return 0
    review["reads"] = reads + 1
    reach_cli.save_current(root, review)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as err:  # fail closed only when a review is open
        try:
            root = wf_state.state_dir()
            if reach_cli.current_path(root).exists():
                decide("deny", f"Chrome guard error during the results review: {err}")
        except Exception:
            pass
        sys.exit(0)
