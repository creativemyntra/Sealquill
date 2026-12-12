#!/usr/bin/env python3
"""PostToolUse hook: check every item file an agent writes.

Matched tools: Write, Edit, MultiEdit. Acts only on
<state>/weeks/<monday>/items/<ID>.md.

  1. Runs the rule check on the item's public sections. Errors go back to
     the agent as a block, so it fixes the text before moving on.
  2. Stops drafting ahead of Gate A: an item past "planned" in a week whose
     plan the owner hasn't approved is flagged.
  3. Voids a stale approval: if an approved item's text no longer matches
     the approved hash, its status goes back to "drafted" and the agent is told.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lint_content  # noqa: E402
import wf_state  # noqa: E402

ITEM = re.compile(r"/weeks/(\d{4}-\d{2}-\d{2})/items/[^/]+\.md$")
DRAFTED_OR_LATER = {"drafted", "designed", "reviewed", "approved", "scheduled", "manual", "published"}


def block(reason: str) -> None:
    print(json.dumps({"decision": "block", "reason": "[content check] " + reason}))


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    data = event.get("tool_input") or {}
    raw = str(data.get("file_path") or "").replace("\\", "/")
    m = ITEM.search(raw)
    if not m:
        return 0
    path = pathlib.Path(raw)
    if not path.is_file():
        return 0
    root = path.resolve().parents[3]
    week = m.group(1)
    meta, body = wf_state.read_item(path)
    status = meta.get("status", "")
    problems = []

    if status in DRAFTED_OR_LATER and not wf_state.plan_approved(root, week):
        problems.append(f"The plan for {week} isn't approved (Gate A), so items can't be drafted yet. "
                        f"Set this item back to 'planned' and wait for {wf_state.owner_name(root)}'s 'approve plan {week}'.")

    if status == "approved":
        rec = wf_state.active_approval(root, path.stem)
        hashes = wf_state.item_hashes(body)
        if not rec or rec.get("full_sha") != hashes["full_sha"]:
            meta["status"] = "drafted"
            meta.pop("approved_sha", None)
            wf_state.write_item(path, meta, body)
            problems.append(f"{path.stem} changed after {wf_state.owner_name(root)} approved it, so its status is back to "
                            "'drafted'. It needs a new review and a new approval.")

    has_public = bool(wf_state.public_text(body))
    if has_public and status not in ("idea", "planned", "plan-approved"):
        report = lint_content.lint_item(path, root)
        if not report["ok"]:
            problems.append("Rule check failed. Fix the text, keep the meaning:\n" + lint_content.format_report(report))

    if problems:
        block("\n\n".join(problems))
    return 0


if __name__ == "__main__":
    sys.exit(main())
