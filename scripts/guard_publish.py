#!/usr/bin/env python3
"""PreToolUse hook: nothing reaches LinkedIn without the owner's recorded approval.

Matched tools: every Publora tool, any MCP tool with "linkedin" in its name,
and Bash (to stop the bundle's posting scripts and raw API calls).

  read-only tools (list_*, get_*, *_stats, lookups)  allowed
  create_post as a plain draft (no time, no publishNow) allowed if the rule
                                                       check passes
  create_post / update_post that schedules or publishes, and LinkedIn
  comments or reshares                                 allowed only when the
                                                       exact text matches an
                                                       active approval
  every other write (reactions, deletes, company_*)    denied: the owner does it
                                                       in Publora himself
  Bash running schedule_post.py, post_comment.py, or calling the Publora or
  LinkedIn API directly                                denied
  a scheduler call that would put a carousel (or any PDF) live
                                                       denied: carousels go
                                                       to manual hand-over

The hook fails closed: if it can't read the state or the denylist, it denies.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lint_content  # noqa: E402
import wf_state  # noqa: E402

READ_ONLY = re.compile(r"(?:^|__)(?:list_|get_|account_context|post_stats|profile_stats|"
                       r"linkedin_company_lookup|linkedin_list_mentionables|company_get_|company_list_)")
TEXT_KEYS = ("content", "text", "commentary", "message", "comment")
BASH_BLOCK = re.compile(r"schedule_post\.py|post_comment\.py|api\.publora\.|api\.linkedin\.com|"
                        r"publora\.com/api", re.I)


def decide(decision: str, reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def lint_errors(text: str, root: pathlib.Path) -> tuple[list[dict], bool]:
    denylist, found = lint_content.load_denylist(root)
    findings = lint_content.lint_text(text, "post", lint_content.load_rules(root), denylist)
    return [f for f in findings if f["severity"] == "error"], found


def comment_text(tool_input: dict):
    fc = tool_input.get("firstComment")
    if isinstance(fc, dict):
        return fc.get("text")
    many = tool_input.get("firstComments")
    if isinstance(many, list) and many:
        return "\n\n".join(c.get("text", "") for c in many if isinstance(c, dict))
    return None


def check_approved_text(root, text, comment) -> str:
    """Return '' if allowed, else the reason to deny."""
    rec = wf_state.approved_by_hash(root, wf_state.sha(text))
    if not rec:
        return ("No active approval matches this exact text. The owner approves an item by typing "
                "'approve <ITEM-ID>' after the review pack; any edit after that needs a new approval.")
    if comment is not None and wf_state.sha(comment) != rec.get("comment_sha", ""):
        return f"The first comment differs from the one {wf_state.owner_name(root)} approved for {rec['id']}."
    if comment is None and rec.get("comment_sha"):
        return f"{wf_state.owner_name(root)} approved {rec['id']} with a first comment; send the same comment or get a new approval."
    return ""


def item_by_post_id(root: pathlib.Path, post_id: str):
    for path in wf_state.find_items(root):
        meta, body = wf_state.read_item(path)
        if meta.get("publora_post_group_id") == post_id:
            return path, meta, body
    return None


CAROUSEL_REASON = ("Carousels are PDFs and the scheduler doesn't take PDFs, so an approved carousel "
                   "goes to manual hand-over: the publisher gives the owner the PDF and the post text "
                   "to post by hand. Text with an image can still be scheduled.")


def has_pdf(data: dict) -> bool:
    media = data.get("mediaUrls") or data.get("media") or []
    if isinstance(media, str):
        media = [media]
    return any(isinstance(m, str) and m.lower().split("?")[0].endswith(".pdf") for m in media)


def is_carousel(root: pathlib.Path, item_id: str) -> bool:
    path = wf_state.find_item(root, item_id) if item_id else None
    if not path:
        return False
    meta, _ = wf_state.read_item(path)
    return str(meta.get("type", "")).strip().lower() == "carousel"


def publishing_blocked(root: pathlib.Path) -> str:
    """Why nothing may go live from this session, or '' when the normal checks apply."""
    if wf_state.scheduled_run():
        return ("This is a scheduled run, which stops at drafts. Publishing waits for the owner "
                "in a live session.")
    if wf_state.load_profile(root)["workflow"].get("publish_channel") == "manual":
        return ("Publishing is set to manual: the publisher hands the approved text and visual to the "
                "owner to post by hand, and makes no scheduler call.")
    return ""


def guard(event: dict) -> tuple[str, str]:
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    root = wf_state.state_dir(event.get("cwd"))

    if tool == "Bash":
        cmd = data.get("command", "")
        if BASH_BLOCK.search(cmd):
            return "deny", ("Posting from the shell is off in this workflow. The publisher agent "
                            "schedules approved items through the Publora connector, where the "
                            "approval check runs.")
        return "allow", ""

    short = tool.split("__")[-1]
    if READ_ONLY.search(tool) or READ_ONLY.search(short):
        return "allow", ""

    _, found = lint_content.load_denylist(root)
    if not found:
        return "deny", f"No denylist.txt in {root}; names can't be checked, so publishing is blocked."

    live_block = publishing_blocked(root)

    if short == "create_post":
        text = data.get("content", "")
        goes_live = bool(data.get("scheduledTime")) or bool(data.get("publishNow"))
        if goes_live and live_block:
            return "deny", live_block
        if goes_live and has_pdf(data):
            return "deny", CAROUSEL_REASON
        errors, _ = lint_errors(text, root)
        if errors:
            return "deny", "Rule check fails: " + "; ".join(f"{e['rule']} '{e['match']}'" for e in errors[:6])
        if not goes_live:
            return "allow", ""
        why = check_approved_text(root, text, comment_text(data))
        if why:
            return "deny", why
        rec = wf_state.approved_by_hash(root, wf_state.sha(text))
        if rec and is_carousel(root, rec.get("id", "")):
            return "deny", CAROUSEL_REASON
        return "allow", ""

    if short == "update_post":
        goes_live = (data.get("status") == "scheduled" or bool(data.get("scheduledTime"))
                     or bool(data.get("publishNow")))
        changes_text = "content" in data or "firstComment" in data or "firstComments" in data
        if goes_live and live_block:
            return "deny", live_block
        if goes_live and has_pdf(data):
            return "deny", CAROUSEL_REASON
        found_item = item_by_post_id(root, str(data.get("postGroupId", "")))
        if not found_item:
            if goes_live or changes_text:
                return "deny", ("This Publora post isn't linked to an item in the workflow state "
                                "(publora_post_group_id), so its approval can't be checked.")
            return "allow", ""
        path, meta, body = found_item
        if goes_live and str(meta.get("type", "")).strip().lower() == "carousel":
            return "deny", CAROUSEL_REASON
        rec = wf_state.active_approval(root, path.stem)
        if not rec:
            return "deny", f"{path.stem} has no active approval."
        hashes = wf_state.item_hashes(body)
        if hashes["post_sha"] != rec.get("post_sha") or hashes["comment_sha"] != rec.get("comment_sha", ""):
            return "deny", f"{path.stem} was edited after {wf_state.owner_name(root)} approved it."
        if "content" in data and wf_state.sha(data["content"]) != rec.get("post_sha"):
            return "deny", f"The new content differs from the text {wf_state.owner_name(root)} approved for {path.stem}."
        if ("firstComment" in data or "firstComments" in data) and \
                wf_state.sha(comment_text(data)) != rec.get("comment_sha", ""):
            return "deny", f"The first comment differs from the one {wf_state.owner_name(root)} approved for {path.stem}."
        return "allow", ""

    if short in ("linkedin_create_comment", "linkedin_create_reshare"):
        if live_block:
            return "deny", live_block
        text = next((data[k] for k in TEXT_KEYS if isinstance(data.get(k), str)), "")
        if not text:
            return "deny", "No text found to check against an approval."
        why = check_approved_text(root, text, None)
        return ("deny", why) if why else ("allow", "")

    return "deny", (f"{short} is outside this workflow's publishing path, so it's blocked. "
                    "The owner can do it in Publora directly.")


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        decide("deny", "The publish guard couldn't read the tool call.")
        return 0
    try:
        decision, reason = guard(event)
    except Exception as exc:  # fail closed
        decision, reason = "deny", f"The publish guard hit an error and blocked the call: {exc}"
    if decision == "deny":
        decide("deny", "[publish guard] " + reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
