#!/usr/bin/env python3
"""PreToolUse hook: no picture or paid voice is generated without the owner's approval.

Image tools can cost money, so every generation needs an approved picture
request (`images.py request`, then the owner types `approve images <REQ-ID>`).
Voice tools can too: the workflow's voiceover uses the voice picked with
/setup narration, and a paid one needs `approve voice <REQ-ID>` (voice.py).

  connector generate tools (Canva, Figma, any other image-generating MCP tool)
      denied in scheduled runs; denied unless the tool belongs to the image tool
      picked at setup and an approved request for it has a picture left; when
      not denied, one picture is counted against that request (a call that then
      fails still counts) and the call goes on to the normal permission prompt
  Bash
      a direct call to an image API (images/generations endpoints and known
      image services) is denied unless it is the plugin's own images.py, which
      checks the approval itself; a direct call to a text-to-speech API is denied
      the same way unless it is the plugin's own voice.py or render.py
  connector voice tools (text-to-speech, voiceover generate)
      denied: the workflow reads the approved post with the free local voice, or
      with the API voice after the owner's approve voice line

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
RAW_VOICE = re.compile(r"/audio/speech\b|api\.elevenlabs\.io|texttospeech\.googleapis\.com|api\.play\.ht|"
                       r"api\.cartesia\.ai|api\.murf\.ai|tts\.speech\.microsoft\.com|polly\.[\w.-]*amazonaws", re.I)
VOICE_TOOL = re.compile(r"text[-_]?to[-_]?speech|voiceover[-_]?generat|generate[-_]?(?:speech|voice)|"
                        r"(?:^|__|_)tts(?:_|$)", re.I)
_CORE = re.escape(str(wf_state.core_dir() / "scripts"))
_ENGINE = re.escape(str(wf_state.engine_dir()))
OWN_SCRIPT = re.compile(r"(?:python3?(?:\.exe)?|py(?:\.exe)?\s+-3|\$\{?PY\}?)\s+(?:-I\s+)?[\"']?" + _CORE + r"/images\.py[\"']?")
OWN_VOICE = re.compile(r"(?:python3?(?:\.exe)?|py(?:\.exe)?\s+-3|\$\{?PY\}?)\s+(?:-I\s+)?[\"']?(?:" + _CORE + r"/voice\.py|" + _ENGINE +
                       r"/render\.py)[\"']?")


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
        return
    if RAW_VOICE.search(OWN_VOICE.sub(" ", cmd)):
        decide("deny", "Direct calls to voice APIs are blocked: they may cost money. The voiceover "
                       "uses the voice picked with /setup narration; a paid one needs voice.py request "
                       "and the owner's approve voice line.")


def check_voice_tool() -> None:
    if wf_state.scheduled_run():
        decide("deny", "Scheduled runs use the free local voice only.")
        return
    decide("deny", "Voice tools may cost money. The voiceover reads the approved post with the voice "
                   "picked in /setup narration (free by default); a paid voice needs the owner's "
                   "approve voice line for each video.")


def main() -> int:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        decide("deny", "The picture guard couldn't read this call, so it is blocked.")
        return 0
    if not isinstance(data, dict):
        decide("deny", "The picture guard couldn't read this call, so it is blocked.")
        return 0
    tool = str(data.get("tool_name", ""))
    tool_input = data.get("tool_input") or {}
    try:
        if tool in ("Bash", "PowerShell"):
            check_bash(str(tool_input.get("command", "")))
        elif tool.startswith("mcp__") and GENERATE_TOOL.search(tool):
            check_mcp(wf_state.state_dir(data.get("cwd")), tool)
        elif tool.startswith("mcp__") and VOICE_TOOL.search(tool):
            check_voice_tool()
    except Exception as exc:  # noqa: BLE001 - fail closed: a wrong allow may cost money
        decide("deny", f"The picture guard couldn't check this call ({exc}), so it is blocked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
