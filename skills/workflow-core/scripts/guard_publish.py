#!/usr/bin/env python3
"""PreToolUse hook: nothing reaches LinkedIn without the owner's recorded approval.

Matched tools: every Publora tool, any MCP tool with "linkedin" in its name,
and Bash (to stop the bundle's posting scripts and raw API calls). Tool names
are read the same however Claude prefixes the connector (mcp__Publora__,
mcp__claude_ai_Publora__, a plugin's own copy).

  another connector's tool with "linkedin" in its
  name (an Apify actor, a lookup)                     allowed, unless its name
                                                       says it writes (create,
                                                       post, share, comment...)

  read-only tools (list_*, get_*, *_stats, lookups)  allowed
  create_post as a plain draft (no time, no publishNow) allowed if the rule
                                                       check passes
  create_post / update_post that schedules or publishes, and LinkedIn
  comments or reshares                                 allowed only when the
                                                       exact text matches an
                                                       active approval
  get_upload_url for a video                          allowed only for a draft
                                                       linked to an item whose
                                                       approval covers a video
                                                       of that file name
  complete_media (finishes an upload on a draft)      allowed unless publishing
                                                       is off in this session
  every other write (reactions, deletes, company_*)    denied: the owner does it
                                                       in Publora himself
  Bash running schedule_post.py, post_comment.py, or calling the Publora or
  LinkedIn API directly                                denied
  a scheduler call that would put a PDF live          denied
  a scheduler call that would put a carousel live     allowed only as its
                                                       slide video, when the
                                                       owner's approval
                                                       covers that exact file;
                                                       otherwise manual hand-over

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
# Another connector's tool that only mentions LinkedIn in its name (a scraper such as an Apify
# actor, a lookup) is not a publishing tool. It is treated as one only when its name says it writes.
WRITE_WORD = re.compile(r"(?:^|[-_.])(?:create|publish|schedule|reschedule|unschedule|post|repost|share|reshare|"
                        r"comment|react|reaction|reply|send|delete|remove|update|edit|upload|complete|attach|"
                        r"like|follow|connect|invite|message)(?:[-_.]|$)", re.I)
TEXT_KEYS = ("content", "text", "commentary", "message", "comment")
BASH_BLOCK = re.compile(r"schedule_post\.py|post_comment\.py|api\.publora\.|api\.linkedin\.com|"
                        r"publora\.com/api", re.I)


def server_name(tool: str) -> str:
    """The connector a tool belongs to, the same for every way Claude names it:
    mcp__Publora__x, mcp__claude_ai_Publora__x and mcp__plugin_<p>_publora__x all give 'publora'."""
    parts = tool.split("__")
    server = parts[1].lower() if len(parts) >= 3 and parts[0] == "mcp" else ""
    server = re.sub(r"^claude[-_]ai[-_]", "", server)
    return re.sub(r"^plugin[-_][\w-]*?[-_](?=publora|linkedin|apify)", "", server)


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
                   "to post by hand. Text with an image can still be scheduled, and so can a carousel's "
                   "slide video once the owner's approval covers it.")
VIDEO_EXT = (".mp4", ".mov", ".m4v")


def media_list(data: dict) -> list:
    media = data.get("mediaUrls") or data.get("media") or []
    if isinstance(media, str):
        media = [media]
    return [m for m in media if isinstance(m, str)]


def has_video(data: dict) -> bool:
    return any(m.lower().split("?")[0].endswith(VIDEO_EXT) for m in media_list(data))


def carousel_video_ok(root: pathlib.Path, item_id: str, data: dict, rec, needs_media: bool) -> str:
    # needs_media: the call itself must carry the video (create_post going live); otherwise any
    # media it adds must be a video (update_post, where the upload may already be on the draft)
    """'' when a carousel may go live as its approved slide video, else the reason it can't."""
    path = wf_state.find_item(root, item_id) if item_id else None
    if not path:
        return CAROUSEL_REASON
    meta, _ = wf_state.read_item(path)
    why = wf_state.video_problem(root, meta, rec)
    if why:
        return f"{item_id} is a carousel and {why}. " + CAROUSEL_REASON
    if (needs_media or media_list(data)) and not has_video(data):
        return (f"{item_id} is a carousel: schedule its approved slide video, not an image or a PDF. "
                + CAROUSEL_REASON)
    return ""


def has_pdf(data: dict) -> bool:
    return any(m.lower().split("?")[0].endswith(".pdf") for m in media_list(data))


def is_carousel(root: pathlib.Path, item_id: str) -> bool:
    path = wf_state.find_item(root, item_id) if item_id else None
    if not path:
        return False
    meta, _ = wf_state.read_item(path)
    return str(meta.get("type", "")).strip().lower() == "carousel"


def upload_check(root: pathlib.Path, data: dict) -> tuple[str, str]:
    """A video upload goes only to a linked draft, and only as the file the owner approved."""
    why = publishing_blocked(root)
    if why:
        return "deny", why
    found_item = item_by_post_id(root, str(data.get("postGroupId", "")))
    if not found_item:
        return "deny", ("Link the Publora draft to its item first (state_cli.py link-draft <ITEM-ID> "
                        "<postGroupId>), so the upload can be checked against the approved video.")
    path, meta, _ = found_item
    rec = wf_state.active_approval(root, path.stem)
    why = wf_state.video_problem(root, meta, rec)
    if why:
        return "deny", f"{path.stem}: {why}."
    want = pathlib.Path(str(meta.get("video"))).name
    if str(data.get("fileName", "")) != want:
        return "deny", f"Upload the approved video {want} for {path.stem}, under that file name."
    return "allow", ""


def handed_over(root: pathlib.Path, item_id: str) -> str:
    """Why an item that went to the owner as a pack must not also go to Publora, or ''."""
    path = wf_state.find_item(root, item_id) if item_id else None
    if not path:
        return ""
    meta, _ = wf_state.read_item(path)
    if meta.get("status") in ("manual", "published"):
        why = meta.get("fallback_reason") or "it is set to be posted by hand"
        return (f"{path.stem} was handed to {wf_state.owner_name(root)} as a ready-to-post pack ({why}), "
                "so it doesn't also go to Publora: that could post it twice.")
    return ""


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

    if tool in ("Bash", "PowerShell"):
        cmd = data.get("command", "")
        if BASH_BLOCK.search(cmd):
            return "deny", ("Posting from the shell is off in this workflow. The publisher agent "
                            "schedules approved items through the Publora connector, where the "
                            "approval check runs.")
        return "allow", ""

    short = tool.split("__")[-1]
    if "publora" not in server_name(tool):
        # Matched only because "linkedin" is in its name: reads pass (the scraper guard looks after
        # Apify); anything named as a write goes the Publora way, where the approval check runs.
        if WRITE_WORD.search(short):
            return "deny", (f"{short} would write to LinkedIn outside this workflow's publishing path, so "
                            "it's blocked. Approved items go out through Publora, where the approval "
                            "check runs; the owner can do anything else on LinkedIn directly.")
        return "allow", ""
    if short == "get_upload_url" and str(data.get("type", "")).lower() == "video":
        return upload_check(root, data)
    if READ_ONLY.search(tool) or READ_ONLY.search(short):
        return "allow", ""

    _, found = lint_content.load_denylist(root)
    if not found:
        return "deny", (f"No denylist.txt in {root}; names can't be checked, so publishing is blocked. "
                        "Run /setup names, or `setup_wizard.py names --none` when there are no names to block.")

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
        rec = wf_state.approved_by_hash(root, wf_state.sha(text))
        why = handed_over(root, rec.get("id", "")) if rec else ""
        if why:
            return "deny", why
        why = check_approved_text(root, text, comment_text(data))
        if why:
            return "deny", why
        if rec and is_carousel(root, rec.get("id", "")):
            why = carousel_video_ok(root, rec["id"], data, rec, needs_media=True)
            if why:
                return "deny", why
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
        rec = wf_state.active_approval(root, path.stem)
        if not rec:
            return "deny", f"{path.stem} has no active approval."
        if goes_live:
            why = handed_over(root, path.stem)
            if why:
                return "deny", why
        if (goes_live or media_list(data)) and str(meta.get("type", "")).strip().lower() == "carousel":
            why = carousel_video_ok(root, path.stem, data, rec, needs_media=False)
            if why:
                return "deny", why
        hashes = wf_state.item_hashes(body)
        if hashes["post_sha"] != rec.get("post_sha") or hashes["comment_sha"] != rec.get("comment_sha", ""):
            return "deny", f"{path.stem} was edited after {wf_state.owner_name(root)} approved it."
        if "content" in data and wf_state.sha(data["content"]) != rec.get("post_sha"):
            return "deny", f"The new content differs from the text {wf_state.owner_name(root)} approved for {path.stem}."
        if ("firstComment" in data or "firstComments" in data) and \
                wf_state.sha(comment_text(data)) != rec.get("comment_sha", ""):
            return "deny", f"The first comment differs from the one {wf_state.owner_name(root)} approved for {path.stem}."
        return "allow", ""

    if short == "complete_media":
        return ("deny", live_block) if live_block else ("allow", "")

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
