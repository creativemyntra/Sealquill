#!/usr/bin/env python3
"""PreToolUse hook: agents can't write the approval ledger or loosen the rules.

Matched tools: Write, Edit, MultiEdit, NotebookEdit, Bash.

Blocked targets:
  approvals.jsonl                     only the approval hook writes it
  profile.json                        the owner's name and rule switches
  reach/current.json, reviews.jsonl   the results review's page-load count and
                                      history; only reach_cli.py writes them
  brand/refs.json                     the design references and their owner tags
                                      (own or third-party); only the setup
                                      wizard's refs command writes it
  brand/style-profile.json            the measured style profile; only
                                      design_profile.py writes it, so every
                                      entry keeps the references it came from
  brand/guide/, brand/versions/       the brand guide waiting for approval and
                                      earlier brand files; only brand_kit.py writes them
  design-skill/                       the owner's own design skill; written only
                                      when they type 'approve brand <ID>' or
                                      'approve design-skill <ID>'
  brand/imports/                      design skills staged by design_import.py
  design-learning/                    the feedback log, the proposed design rules and the
                                      versions; only design_learning.py writes them, and
                                      rules change only on the owner's typed line
  skill-learning/, skill-overrides/   the owner's feedback on skills, the proposed changes
                                      and the confirmed lines; only skill_learning.py writes
                                      them, and lines change only on the owner's typed line
  usage/                              the token use record; only usage_cli.py writes it
  any file inside the installed plugin (rules.json, hooks.json, scripts)
  denylist.txt (removing names)       an agent may add names, never edit or
                                      overwrite the file

The owner changes these files themselves, outside an agent session.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

PROTECTED = re.compile(r"approvals\.jsonl|(?:^|/)profile\.json$|reach/current\.json$|reach/reviews\.jsonl$|(?:^|/)brand/refs\.json$|(?:^|/)brand/style-profile\.json$|(?:^|/)brand/(?:guide|versions)/|(?:^|/)design-skill/|(?:^|/)brand/imports/|(?:^|/)design-learning/|(?:^|/)skill-learning/|(?:^|/)skill-overrides/|(?:^|/)usage/sessions/|(?:^|/)images/(?:requests/|usage\.jsonl$|provenance\.jsonl$|cache/index\.json$)|(?:sealquill|linkedin-content-workflow)/skills/workflow-core/config/rules\.json|"
                       r"(?:sealquill|linkedin-content-workflow)/hooks/hooks\.json|(?:^|/)hooks\.json$")
PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[3]  # skills/workflow-core/scripts -> plugin
RUN_SCRIPT = re.compile(r"(?:python3?(?:\.exe)?|py(?:\.exe)?\s+-3|\$\{?PY\}?)\s+(?:-I\s+)?[\"']?" + re.escape(str(PLUGIN_ROOT)) +
                        r"/skills/(?:workflow-core|visual-engine)/scripts/[\w-]+\.py[\"']?")
DENYLIST = re.compile(r"(?:^|/)denylist\.txt$")
BASH_WRITE = re.compile(r"(?:>|>>|\btee\b|\bsed\s+-i|\bmv\b|\bcp\b|\brm\b|\btruncate\b|\bpython3?\b|(?<![\w./\\-])py(?:\.exe)?\b|\$\{?PY\b|"
                        r"\bperl\b|\bdd\b|\bln\b|\bchmod\b|\bawk\b.*>)")


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": "[ledger guard] " + reason}}))


def inside_plugin(path: str) -> bool:
    if not path:
        return False
    try:
        pathlib.Path(path).resolve().relative_to(PLUGIN_ROOT)
        return True
    except (ValueError, OSError):
        return False


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, UnicodeDecodeError):
        deny("The hook input couldn't be read, so this write is blocked to keep the ledger safe.")
        return 0
    if not isinstance(event, dict):
        deny("The hook input wasn't an object, so this write is blocked to keep the ledger safe.")
        return 0
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        cmd = data.get("command", "")
        # Running the plugin's own scripts is fine; writing into the plugin is not.
        rest = RUN_SCRIPT.sub(" ", cmd)
        if (re.search(r"approvals\.jsonl|profile\.json|reach/current\.json|reach/reviews\.jsonl|brand/refs\.json|brand/style-profile\.json|brand/guide/|brand/versions/|design-skill/|brand/imports/|design-learning/|skill-learning/|skill-overrides/|usage/sessions/|images/requests/|images/usage\.jsonl|images/provenance\.jsonl|images/cache/index\.json|"
                       r"config/rules\.json|hooks/hooks\.json", rest)
                or str(PLUGIN_ROOT) in rest) and BASH_WRITE.search(rest):
            deny("This command could change the approval ledger or the rule files. "
                 "Approvals come only from the owner typing 'approve <ITEM-ID>'.")
            return 0
        if re.search(r"denylist\.txt", cmd) and re.search(r"(?<!>)>(?!>)|\bsed\s+-i|\brm\b|\bmv\b|\btruncate\b", cmd):
            deny("Agents may append names to denylist.txt (>>) but not overwrite or remove it.")
        return 0
    path = str(data.get("file_path") or data.get("notebook_path") or "").replace("\\", "/")
    if PROTECTED.search(path) or inside_plugin(path):
        deny(f"{path} is protected. Approvals come only from the owner's own 'approve <ITEM-ID>' "
             "message, and the profile and rule files are theirs to change.")
    elif DENYLIST.search(path) and tool != "Write":
        deny("Agents may not edit denylist.txt in place. The owner edits it.")
    elif DENYLIST.search(path) and tool == "Write":
        deny("Agents may not overwrite denylist.txt. Append a name with >> or ask the owner.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
