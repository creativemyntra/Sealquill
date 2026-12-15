#!/usr/bin/env python3
"""PreToolUse hook for Apify calls: no LinkedIn cookie, and LinkedIn actors only when setup chose the scraper.

Scrapers that sign in to LinkedIn with the user's own session cookie are the
ones that get LinkedIn accounts restricted. So this hook:

  any Apify call carrying a LinkedIn session   denied, always (a li_at or JSESSIONID
  cookie, or a cookie field on a LinkedIn     value, or a cookie/session field on an
  actor)                                      actor whose name mentions LinkedIn)
  running a LinkedIn actor while the          denied: the owner turns the scraper on
  scraper is off in setup                     in `/setup connectors`
  reading docs, actor details, runs and       allowed: these run nothing
  datasets
  anything else                               allowed, so the owner's other use of
                                              Apify is untouched

It never stores or prints a cookie value. If the hook itself fails on a call
that mentions LinkedIn, it denies (fails closed); otherwise it allows.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

APIFY = re.compile(r"apify", re.I)
LINKEDIN = re.compile(r"linked[-_ ]?in", re.I)
# Tools that only read: docs, the store, an actor's details, a run's status and its stored results.
READ_ONLY = re.compile(r"(search[-_]actors|fetch[-_]actor[-_]details|fetch[-_]actor[-_]mcp[-_]tool[-_]list|"
                       r"apify[-_]docs|get[-_]actor[-_]run|get[-_]dataset|get[-_]key[-_]value|"
                       r"abort[-_]actor[-_]run)", re.I)
# A LinkedIn session cookie by name, wherever it shows up (a key or inside a value).
SESSION = re.compile(r"\b(li_at|li_a|liap|li_rm|JSESSIONID)\b", re.I)
# Input field names that carry a login session.
COOKIE_KEY = re.compile(r"cookie|session|li_at|auth[-_]?token|csrf", re.I)


def decide(decision: str, reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def walk(value, key: str = ""):
    """Yield (key, string value) pairs from nested input."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield from walk(v, str(k))
    elif isinstance(value, list):
        for v in value:
            yield from walk(v, key)
    elif value is not None:
        yield key, str(value)


def has_session(tool: str, tool_input) -> bool:
    linkedin = bool(LINKEDIN.search(tool) or LINKEDIN.search(json.dumps(tool_input, default=str)))
    for key, text in walk(tool_input):
        if SESSION.search(key) or SESSION.search(text):
            return True
        if linkedin and COOKIE_KEY.search(key) and text.strip() and text.strip().lower() not in ("false", "none", "0"):
            return True
    return False


def mentions_linkedin(tool: str, tool_input) -> bool:
    return bool(LINKEDIN.search(tool) or LINKEDIN.search(json.dumps(tool_input, default=str)))


def scraper_on(root: pathlib.Path) -> bool:
    if not (root / "profile.json").is_file():
        return False
    return (wf_state.load_profile(root).get("connectors") or {}).get("scraper") == "apify"


def main(raw: str) -> int:
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        if APIFY.search(raw) and LINKEDIN.search(raw):
            decide("deny", "The scraper guard couldn't read this Apify call, which mentions LinkedIn, so it is refused.")
        return 0
    if not isinstance(data, dict):
        return 0
    tool = str(data.get("tool_name", ""))
    if not APIFY.search(tool):
        return 0
    tool_input = data.get("tool_input") or {}
    if has_session(tool, tool_input):
        decide("deny", "Apify calls never carry a LinkedIn login cookie: scrapers that sign in as you are the "
                       "ones that get LinkedIn accounts restricted. Use an actor that reads public posts with "
                       "no cookie, or have the owner paste the numbers.")
        return 0
    if READ_ONLY.search(tool) or not mentions_linkedin(tool, tool_input):
        return 0
    root = wf_state.state_dir(data.get("cwd"))
    if not scraper_on(root):
        decide("deny", "The LinkedIn scraper is off in setup. The owner can turn it on with `/setup connectors` "
                       "after reading the LinkedIn terms warning; until then use free web search or pasted numbers.")
    return 0


if __name__ == "__main__":
    RAW = sys.stdin.read()
    try:
        sys.exit(main(RAW))
    except Exception as err:  # fail closed only for Apify calls that mention LinkedIn
        if APIFY.search(RAW) and LINKEDIN.search(RAW):
            decide("deny", f"Scraper guard error on an Apify call that mentions LinkedIn: {err}")
        sys.exit(0)
