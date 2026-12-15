#!/usr/bin/env python3
"""UserPromptSubmit hook: record the owner's approvals from their own typed message.

Only a prompt the user submits reaches this hook, so a line here is the one
mechanical proof that the owner approved something. Agents cannot write the
ledger (guard_ledger.py blocks it).

Recognised lines (one per line, case-insensitive). They count only in a short
message the owner typed: up to three other lines of their own words, and no
quoted or forwarded text (lines starting with '>', 'From:', 'Subject:', 'Sent:'
or a '---' rule). A command line inside a longer pasted email or document is
not recorded, so text someone else wrote can't approve anything.
    approve <ITEM-ID>          Gate B: the exact reviewed text of one item
    approve plan <YYYY-MM-DD>  Gate A: the week plan for that Monday
    revoke <ITEM-ID>           withdraw an item approval
    revoke plan <YYYY-MM-DD>
    approve brand <GUIDE-ID>   the brand guide from brand_kit.py propose: the kit
                               becomes brand.json and the owner's design skill is written
    revoke brand <GUIDE-ID>    withdraw it (the files stay until a new guide is approved)
    approve images <REQ-ID>    a picture request from images.py request: up to its count
                               of pictures may be made with the image tool picked at setup
    revoke images <REQ-ID>     withdraw it (pictures not yet made are no longer allowed)
    approve voice <REQ-ID>     a voice request from voice.py request: one voiced video with
                               the paid voice picked at setup, for exactly those lines
    revoke voice <REQ-ID>      withdraw it before it is used
    approve design-skill <ID>  a design skill staged by design_import.py stage: the
                               visual designer reads it from then on
    revoke design-skill <ID>   take it out of use (kept in brand/versions/)
    approve design-rule <ID>   a rule design_learning.py proposed from feedback or post
                               results: it is written to the design skill's learned rules
                               (a kit rule also changes brand.json), saved as a new version
    revoke design-rule <ID>    decline a waiting proposal, or take a confirmed rule out
    rollback design <VERSION>  put back the learned rules and kit of an earlier version
    posted <ITEM-ID>           the owner posted an approved item by hand (or it went live)
    scheduled <ITEM-ID>        the owner scheduled it in LinkedIn's own scheduler
    approve skill-change <ID>  a change to how a skill works, proposed by skill_learning.py
                               from feedback: written to skill-overrides/<skill>.md
    revoke skill-change <ID>   decline a waiting proposal, or take a confirmed line out

An item approval is recorded only when the item exists, its compliance review
passed on the current text, and the rule check passes now. The hash of the
text is stored, so any later edit voids the approval.

The hook never blocks the prompt; it adds a short note to the context so
Claude can tell the owner what was or wasn't recorded.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import brand_kit  # noqa: E402
import design_import  # noqa: E402
import design_learning  # noqa: E402
import images  # noqa: E402
import lint_content  # noqa: E402
import post_calendar  # noqa: E402
import skill_learning  # noqa: E402
import voice  # noqa: E402
import wf_state  # noqa: E402

RULE_LINE = re.compile(r"^\s*/?rule\s+(dates|quantities|banned_phrases|em_dash|replace_people)\s+(on|off)\s*\.?\s*$",
                       re.I | re.M)
GATE_LINE = re.compile(r"^\s*/?gate\s+(plan|draft|learnings|text)\s+(on|off)\s*\.?\s*$", re.I | re.M)
HASHTAG_LINE = re.compile(r"^\s*/?hashtags\s+(\d{1,2})\s+(\d{1,2})\s*\.?\s*$", re.I | re.M)
ROLLBACK_LINE = re.compile(r"^\s*/?rollback\s+design\s+(v\d{3,4})\s*\.?\s*$", re.I | re.M)
LINE = re.compile(r"^\s*/?(approve|revoke)\s+(plan\s+|drafts\s+|brand\s+|images\s+|voice\s+|design-skill\s+|design-rule\s+|skill-change\s+)?([A-Za-z0-9._-]+)\s*\.?\s*$", re.I | re.M)


def review_ok(root: pathlib.Path, path: pathlib.Path, item_id: str, full_sha: str) -> tuple[bool, str]:
    review = path.parent.parent / "review" / f"{item_id}.json"
    if not review.is_file():
        return False, "no compliance review on file"
    try:
        data = json.loads(review.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False, "compliance review file is not valid JSON"
    if data.get("verdict") != "pass":
        return False, f"compliance review verdict is {data.get('verdict')!r}"
    if data.get("full_sha") != full_sha:
        return False, "the text changed after the compliance review"
    return True, ""


def approve_item(root: pathlib.Path, item_id: str, session: str) -> str:
    path = wf_state.find_item(root, item_id)
    if not path:
        return f"NOT recorded: no item {item_id} in {root}"
    meta, body = wf_state.read_item(path)
    hashes = wf_state.item_hashes(body)
    ok, why = review_ok(root, path, path.stem, hashes["full_sha"])
    if not ok:
        return f"NOT recorded for {path.stem}: {why}. Run the compliance reviewer first."
    report = lint_content.lint_item(path, root)
    if not report["ok"]:
        return f"NOT recorded for {path.stem}: the rule check fails now.\n" + lint_content.format_report(report)
    if not report["denylist_found"]:
        return f"NOT recorded for {path.stem}: no denylist.txt in {root}, so names cannot be checked."
    video = {}
    if meta.get("video"):
        vpath = wf_state.video_path(root, meta)
        if not vpath or not vpath.is_file():
            return (f"NOT recorded for {path.stem}: its video {meta['video']} is missing. Render it again "
                    "or clear it with state_cli.py set-video --clear.")
        why = voice.video_lines_problem(root, meta, body)
        if why:
            return f"NOT recorded for {path.stem}: {why}."
        video = {"video": meta["video"], "video_sha": wf_state.file_sha(vpath)}
    wf_state.append_approval(root, {"action": "approve", "kind": "item", "id": path.stem,
                                    "type": meta.get("type", "post"), "session": session, **hashes, **video})
    meta["status"] = "approved"
    meta["approved_sha"] = hashes["full_sha"][:16]
    wf_state.write_item(path, meta, body)
    note = f"Recorded {wf_state.owner_name(root)}'s approval of {path.stem} (text hash {hashes['post_sha'][:12]})."
    try:
        folder, pack_note = post_calendar.write_pack(root, path.stem)
    except Exception as exc:  # the approval stands even if the pack can't be written
        folder, pack_note = None, f"pack not written ({exc})"
    tail = f" {pack_note}." if folder else f" No pack yet: {pack_note}."
    if video:
        note += f" The approval covers its video {pathlib.Path(video['video']).name}."
    if report["allowed"]:
        note += " Words allowed past the date and quantity check: " + ", ".join(report["allowed"]) + "."
    return note + tail


def approve_plan(root: pathlib.Path, week: str, session: str) -> str:
    plan = wf_state.plan_path(root, week)
    if not plan.is_file():
        return f"NOT recorded: no plan for the week of {week}"
    digest = wf_state.sha(plan.read_text(encoding="utf-8"))
    wf_state.append_approval(root, {"action": "approve", "kind": "plan", "id": f"plan-{week}",
                                    "post_sha": digest, "session": session})
    moved = []
    for path in sorted((root / "weeks" / week / "items").glob("*.md")):
        meta, body = wf_state.read_item(path)
        if meta.get("status") == "planned":
            meta["status"] = "plan-approved"
            wf_state.write_item(path, meta, body)
            moved.append(path.stem)
    note = f"Recorded {wf_state.owner_name(root)}'s approval of the plan for {week}. Ready to draft: {', '.join(moved) or 'none'}."
    try:
        assigned, left = post_calendar.assign_week(root, week)
        post_calendar.write_calendar(root)
    except Exception as exc:  # the approval stands even if the calendar can't be written
        return note + f" Calendar not updated ({exc})."
    if assigned:
        note += " Given the setup's days and times: " + ", ".join(assigned) + "."
    if left:
        note += (" No day and time yet for " + ", ".join(left) + ": set them with post_calendar.py slot "
                 "(or add the time zone, days and times in /setup).")
    return note


def approve_drafts(root: pathlib.Path, week: str, session: str) -> str:
    items = sorted((root / "weeks" / week / "items").glob("*.md"))
    drafted = [p.stem for p in items if wf_state.read_item(p)[0].get("status") not in
               ("planned", "idea", "plan-approved", "dropped")]
    if not drafted:
        return f"NOT recorded: no drafts for the week of {week}"
    failing = [p.stem for p in items if p.stem in drafted and not lint_content.lint_item(p, root)["ok"]]
    if failing:
        return f"NOT recorded: the rule check fails now on {', '.join(failing)}."
    wf_state.append_approval(root, {"action": "approve", "kind": "drafts", "id": f"drafts-{week}",
                                    "post_sha": wf_state.drafts_digest(root, week), "session": session})
    return (f"Recorded {wf_state.owner_name(root)}'s approval of the drafts for {week}: {', '.join(drafted)}. "
            "Design and review can go ahead; the final text still needs `approve <ITEM-ID>`.")


def revoke(root: pathlib.Path, target: str, is_plan: bool, session: str, prefix: str = "") -> str:
    item_id = f"{prefix or 'plan'}-{target}" if (is_plan or prefix) else target
    wf_state.append_approval(root, {"action": "revoke", "id": item_id, "session": session})
    if not is_plan:
        path = wf_state.find_item(root, target)
        if path:
            meta, body = wf_state.read_item(path)
            if meta.get("status") == "approved":
                meta["status"] = "reviewed"
                wf_state.write_item(path, meta, body)
    return f"Recorded {wf_state.owner_name(root)}'s withdrawal of {item_id}."


def config_changes(root: pathlib.Path, prompt: str, session: str) -> list[str]:
    """Rule and gate switches, typed by the owner. Agents can't make these."""
    notes = []
    found = RULE_LINE.findall(prompt) + [("gate:" + g, v) for g, v in GATE_LINE.findall(prompt)] + \
        [("hashtags", f"{lo} {hi}") for lo, hi in HASHTAG_LINE.findall(prompt)]
    if not found:
        return notes
    profile = wf_state.load_profile(root)
    for name, value in found:
        name = name.lower()
        if name == "gate:text":
            notes.append("NOT changed: the text gate can't be switched off. Nothing is published "
                         "without approval of the exact text.")
            continue
        if name.startswith("gate:"):
            profile["workflow"]["gates"][name[5:]] = value.lower() == "on"
            notes.append(f"{name[5:]} gate is now {value.lower()}.")
        elif name == "hashtags":
            lo, hi = (int(x) for x in value.split())
            if lo > hi:
                notes.append("NOT changed: the hashtag minimum is above the maximum.")
                continue
            profile["rules"]["hashtags"] = {"min": lo, "max": hi}
            notes.append(f"Hashtag range is now {lo} to {hi}.")
        else:
            profile["rules"][name] = value.lower() == "on"
            notes.append(f"Rule check '{name}' is now {value.lower()}.")
        wf_state.append_approval(root, {"action": "config", "id": name, "value": value.lower(),
                                        "session": session})
    wf_state.save_profile(root, profile)
    return notes


COMMAND_LINES = (LINE, RULE_LINE, GATE_LINE, HASHTAG_LINE, ROLLBACK_LINE, post_calendar.MARK_LINE)
QUOTED = re.compile(r"^\s*(>|from:|subject:|sent:|to:|cc:|-{3,}|_{3,}|={3,}|begin forwarded|-+\s*original message)", re.I)
MAX_OTHER_LINES = 3


def pasted_text(prompt: str) -> bool:
    """True when command lines sit inside a longer message or quoted text, so they don't count."""
    other = [ln for ln in prompt.splitlines()
             if ln.strip() and not any(rx.fullmatch(ln) for rx in COMMAND_LINES)]
    return len(other) > MAX_OTHER_LINES or any(QUOTED.match(ln) for ln in other)


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    prompt = event.get("prompt") or ""
    if any(rx.search(prompt) for rx in COMMAND_LINES) and pasted_text(prompt):
        out = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
               "additionalContext": "[approval hook] NOT recorded: approval and setting lines only count "
                                    "in a short message the owner types, not inside pasted or quoted text. "
                                    "Ask the owner to send the line on its own if they meant it."}}
        print(json.dumps(out))
        return 0
    matches = LINE.findall(prompt)
    root = wf_state.state_dir(event.get("cwd"))
    session = event.get("session_id", "")
    if root.is_dir():
        wf_state.touch_heartbeat(root)  # shows the guards run in this setup
    notes = config_changes(root, prompt, session) if root.is_dir() else []
    rollbacks = ROLLBACK_LINE.findall(prompt) if root.is_dir() else []
    if root.is_dir():
        notes += post_calendar.record_marks(root, prompt, session)
    if not matches and not notes and not rollbacks:
        return 0
    for verb, scope, target in matches:
        scope = scope.strip().lower()
        # Phones add a full stop at the end of a line; "2026-12-14." means the same week.
        target = target.rstrip(".")
        if not scope and target.lower() in ("plan", "drafts"):
            notes.append(f"NOT recorded: '{verb} {target}' needs the week, for example "
                         f"'{verb.lower()} {target.lower()} 2026-12-14'.")
            continue
        if verb.lower() == "revoke":
            note = revoke(root, target, scope == "plan", session, prefix=scope)
            if scope == "design-skill":
                note += design_import.withdraw(root, target)
            elif scope == "design-rule":
                note += design_learning.withdraw(root, target, session)
            elif scope == "skill-change":
                note += skill_learning.withdraw(root, target, session)
            notes.append(note)
        elif scope == "design-rule":
            notes.append(design_learning.apply(root, target, session))
        elif scope == "skill-change":
            notes.append(skill_learning.apply(root, target, session))
        elif scope == "design-skill":
            notes.append(design_import.apply(root, target, session))
        elif scope == "brand":
            notes.append(brand_kit.apply(root, target, session))
        elif scope == "images":
            notes.append(images.approve(root, target, session))
        elif scope == "voice":
            notes.append(voice.approve(root, target, session))
        elif scope == "drafts":
            notes.append(approve_drafts(root, target, session))
        elif scope == "plan":
            notes.append(approve_plan(root, target, session))
        else:
            notes.append(approve_item(root, target, session))
    for version in rollbacks:
        notes.append(design_learning.rollback(root, version.lower(), session))
    out = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                  "additionalContext": "[approval hook] " + "\n".join(notes)}}
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
