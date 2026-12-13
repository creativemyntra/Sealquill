#!/usr/bin/env python3
"""PreToolUse hook: no picture is generated without the owner's approval.

Image tools can cost money, so every generation needs an approved picture
request (`images.py request`, then the owner types `approve images <REQ-ID>`).

  connector generate tools (Canva, Figma, any other image-generating MCP tool)
      denied in scheduled runs; denied unless the tool belongs to the image tool
      picked at setup and an approved request for it has a picture left; when
      not denied, one picture is counted against that request (a call that then
      fails still counts) and the call goes on to the normal permission prompt
  Bash
      a direct call to an image API (images/generations endpoints and known
      image services) is denied unless it is the plugin's own images.py, which
      checks the approval itself

The existing approval gate for publishing is unchanged. On any error reading
the state the hook denies (fails closed), because a wrong allow may cost money.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import images  # noqa: E402
import wf_state  # noqa: E402

GENERATE_TOOL = re.compile(r"generate[-_]?image|image[-_]?generat|generate[-_]vector[-_]illustration|"
                           r"text[-_]to[-_]image|create[-_]image", re.I)
FAMILIES = {"canva": re.compile(r"canva", re.I), "figma": re.compile(r"figma", re.I)}
# Image endpoints and image-only services. General AI APIs are left alone unless
# the call goes to an image endpoint on them.
RAW_API = re.compile(r"/images/(?:generations|edits|variations)\b|/v\d+(?:beta)?/images/|"
                     r"imagen-[\w.-]*:predict|api\.stability\.ai|api\.bfl\.(?:ml|ai)|api\.ideogram\.ai|"
                     r"cloud\.leonardo\.ai|api\.runware\.ai|external\.api\.recraft\.ai", re.I)
OWN_SCRIPT = re.compile(r"python3?\s+(?:-I\s+)?[\"']?" + re.escape(str(wf_state.plugin_root())) +
                        r"/scripts/images\.py[\"']?")


def decide(decision: str, reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def family(tool: str) -> str:
    for name, pat in FAMILIES.items():
        if pat.search(tool):
            return name
    return "other"


def check_mcp(root: pathlib.Path, tool: str) -> None:
    if wf_state.scheduled_run():
        decide("deny", "Scheduled runs don't generate pictures: use the visual engine's code scenes.")
        return
    st = images.settings(root)
    fam = family(tool)
    if st["tool"] == "none":
        decide("deny", "No image tool was picked at setup, so pictures come from the code scenes. "
                       "The owner can pick one with /setup images.")
        return
    if fam != st["tool"]:
        decide("deny", f"This isn't the image tool picked at setup ({st['tool']}). "
                       "Pictures are generated only with that tool.")
        return
    for req in images.requests(root):
        if req.get("tool") == fam and images.remaining(root, req) > 0:
            # Counted, then left to the normal permission flow: the hook never auto-allows.
            images.record_use(root, req["id"], tool)
            return
    waiting = [r["id"] for r in images.requests(root) if r.get("tool") == fam and not images.approval(root, r)]
    hint = (f" The owner can type: approve images {waiting[-1]}" if waiting else
            " Ask first with images.py request, then wait for the owner's approval.")
    decide("deny", "No approved picture is left for this tool, and generating may cost money." + hint)


def check_bash(cmd: str) -> None:
    rest = OWN_SCRIPT.sub(" ", cmd)
    if RAW_API.search(rest):
        decide("deny", "Direct calls to image APIs are blocked: they may cost money. Use "
                       "images.py request and generate, which wait for the owner's approval.")


def main() -> int:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        data = {}
    tool = str(data.get("tool_name", ""))
    tool_input = data.get("tool_input") or {}
    try:
        if tool == "Bash":
            check_bash(str(tool_input.get("command", "")))
        elif tool.startswith("mcp__") and GENERATE_TOOL.search(tool):
            check_mcp(wf_state.state_dir(data.get("cwd")), tool)
    except Exception as exc:  # noqa: BLE001 - fail closed: a wrong allow may cost money
        decide("deny", f"The picture guard couldn't check this call ({exc}), so it is blocked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
