#!/usr/bin/env python3
"""Skill-change proposals: the plugin's skills learn from the owner's feedback, on their OK.

The skill files inside the plugin never change. When the owner's feedback
says a skill should work differently ("hooks are too long", "always offer a
poll option in the plan"), an agent logs it here. When the same change is
asked for on enough posts (or once, if the owner says it is standing), it
becomes a proposal. Nothing changes until the owner types
`approve skill-change <ID>`; then the line is written to
<state>/skill-overrides/<skill>.md, which every agent reads before it uses
that skill. `revoke skill-change <ID>` declines a proposal or takes a line out.

    skill_learning.py note --skill NAME --text "owner's words" --rule "the change" [--item ID] [--standing]
    skill_learning.py propose            rebuild the proposals from the logged feedback
    skill_learning.py status [--json]    lines in use and proposals waiting
    skill_learning.py overrides NAME     print the confirmed lines for one skill

Locked skills: content-rules and workflow-state hold the owner's rule checks
and the approval steps. They can't be changed this way; the owner switches
rules with their own typed `rule ...` and `gate ...` lines.

Files (inside the state folder; agents can't write them, only this script can):
    skill-learning/feedback.jsonl   what the owner said, per skill
    skill-learning/proposals.json   proposed, confirmed, declined and removed changes
    skill-overrides/<skill>.md      the confirmed lines, read by the agents
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

ID_RE = re.compile(r"^sc-[0-9a-f]{10}$")
LOCKED = ("content-rules", "workflow-state")
RULE_MAX = 300
# A change can add care, never take away a check or an approval.
LOOSENING = re.compile(r"\b(skip|disable|switch off|turn off|ignore|bypass|without (?:the )?(?:owner|approval|review|check)|"
                       r"no (?:approval|review|check)|auto[- ]?(?:approve|publish|post|schedule)|don'?t ask)\b", re.I)


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds")


def paths(root: pathlib.Path) -> dict:
    base = root / "skill-learning"
    return {"base": base, "feedback": base / "feedback.jsonl", "proposals": base / "proposals.json",
            "overrides": root / "skill-overrides"}


def config() -> dict:
    cfg = {"min_items": 2, "max_open": 6}
    try:
        data = json.loads((wf_state.config_dir() / "learning.json").read_text(encoding="utf-8"))
        for key in ("min_items", "max_open"):
            if key in data:
                cfg[key] = data[key]
    except (OSError, ValueError):
        pass
    return cfg


def skills() -> list[str]:
    return sorted(p.parent.name for p in (wf_state.skills_dir()).glob("*/SKILL.md"))


def _read_json(path: pathlib.Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def feedback(root: pathlib.Path) -> list[dict]:
    path = paths(root)["feedback"]
    out = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    return out


def proposals(root: pathlib.Path) -> list[dict]:
    data = _read_json(paths(root)["proposals"], [])
    return data if isinstance(data, list) else []


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().rstrip(".")).lower()


def proposal_id(skill: str, rule: str) -> str:
    return "sc-" + hashlib.sha256(f"{skill}|{_norm(rule)}".encode("utf-8")).hexdigest()[:10]


def proposal_sha(p: dict) -> str:
    return hashlib.sha256(json.dumps([p["skill"], p["rule"]], ensure_ascii=False).encode("utf-8")).hexdigest()


def check_rule(skill: str, rule: str) -> str:
    """'' when the change may be proposed, otherwise the reason it can't."""
    if skill in LOCKED:
        return (f"{skill} holds the rule checks and approval steps, so it can't be changed by feedback. "
                "The owner switches rules with their own typed 'rule ...' or 'gate ...' line.")
    if skill not in skills():
        return f"there's no skill called {skill}. Skills: " + ", ".join(skills())
    if not rule:
        return "--rule needs the change in one line"
    if len(rule) > RULE_MAX:
        return f"--rule must be under {RULE_MAX} characters"
    if LOOSENING.search(rule):
        return ("a skill change can add care but can't remove a check, a review or an approval. "
                "Say what to do more of or differently instead.")
    if re.search(r"https?://|www\.", rule):
        return "a skill change can't carry a link"
    return ""


def note(root: pathlib.Path, skill: str, text: str, rule: str, item: str = "", standing: bool = False) -> dict:
    skill = (skill or "").strip().lower()
    text = (text or "").strip()
    rule = re.sub(r"\s+", " ", (rule or "").strip())
    if not text:
        raise ValueError("--text needs the owner's words")
    why = check_rule(skill, rule)
    if why:
        raise ValueError(why)
    if item and not wf_state.find_item(root, item):
        raise ValueError(f"no item {item}")
    rec = {"id": "sf-" + hashlib.sha256((skill + rule + text + now()).encode()).hexdigest()[:8],
           "date": now(), "skill": skill, "rule": rule, "text": text[:600], "item": item,
           "standing": bool(standing)}
    path = paths(root)["feedback"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def _closed_at(p: dict) -> str:
    return (p.get("closed") or "") if p.get("status") in ("declined", "removed") else ""


def propose(root: pathlib.Path, cfg: dict | None = None) -> dict:
    cfg = cfg or config()
    current = {p["id"]: p for p in proposals(root)}
    min_items = max(1, int(cfg.get("min_items", 2)))
    groups: dict = {}
    for f in feedback(root):
        if check_rule(f.get("skill", ""), f.get("rule", "")):
            continue
        pid = proposal_id(f["skill"], f["rule"])
        groups.setdefault(pid, {"skill": f["skill"], "rule": f["rule"], "entries": []})["entries"].append(f)
    candidates = []
    for pid, g in groups.items():
        since = _closed_at(current.get(pid) or {})
        entries = [e for e in g["entries"] if not since or e.get("date", "") > since]
        posts = {e.get("item") or e.get("id") for e in entries}
        if not entries or (len(posts) < min_items and not any(e.get("standing") for e in entries)):
            continue
        evidence = [{k: e.get(k) for k in ("item", "date", "text") if e.get(k)} for e in entries]
        candidates.append((pid, g, evidence, len(posts)))
    candidates.sort(key=lambda c: -c[3])
    new, open_ids, notes = [], [], []
    for pid, g, evidence, weight in candidates:
        old = current.get(pid)
        if old and old.get("status") == "confirmed":
            continue
        if old and old.get("status") == "proposed":
            old["evidence"], old["weight"] = evidence, weight
            open_ids.append(pid)
            continue
        if len([p for p in current.values() if p.get("status") == "proposed"]) >= int(cfg.get("max_open", 6)):
            notes.append(f"More feedback is waiting ({g['skill']}: {g['rule']}); it is proposed once fewer are open.")
            continue
        p = {"id": pid, "skill": g["skill"], "rule": g["rule"], "evidence": evidence, "weight": weight,
             "status": "proposed", "made": now()}
        p["sha"] = proposal_sha(p)
        current[pid] = p
        new.append(p)
        open_ids.append(pid)
    _write_json(paths(root)["proposals"], list(current.values()))
    return {"open": [current[i] for i in open_ids], "new": new, "notes": notes}


def write_overrides(root: pathlib.Path, skill: str, items: list[dict]) -> None:
    folder = paths(root)["overrides"]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{skill}.md"
    mine = [p for p in items if p.get("skill") == skill and p.get("status") == "confirmed"]
    if not mine:
        if path.exists():
            path.unlink()
        return
    owner = wf_state.owner_name(root)
    lines = [f"# {owner}'s changes to the {skill} skill", "",
             f"Each line was proposed from {owner}'s feedback and confirmed by {owner}. Follow them every "
             f"time you use the {skill} skill; where a line and the skill differ, the line wins. The "
             "content-rules skill and the hooks still win over both. Never edit this file: lines change "
             "only through `approve skill-change <ID>` and `revoke skill-change <ID>`.", ""]
    lines += [f"- {p['rule']} ({p['id']})" for p in mine]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def apply(root: pathlib.Path, pid: str, session: str = "") -> str:
    """The owner typed `approve skill-change <ID>`. Returns a note; 'NOT ...' when refused."""
    if not ID_RE.match(pid):
        return f"NOT recorded: {pid} isn't a skill-change id (they look like sc-1a2b3c4d5e)."
    items = proposals(root)
    p = next((x for x in items if x.get("id") == pid), None)
    if not p:
        return f"NOT recorded: there's no proposed skill change {pid}."
    if p.get("status") != "proposed":
        return f"NOT recorded: skill change {pid} is {p.get('status')}, not waiting for approval."
    if p.get("sha") != proposal_sha(p):
        return f"NOT recorded: proposal {pid} changed after it was made. Run skill_learning.py propose again."
    why = check_rule(p["skill"], p["rule"])
    if why:
        return f"NOT recorded: {why}"
    p["status"] = "confirmed"
    p["confirmed"] = now()
    _write_json(paths(root)["proposals"], items)
    write_overrides(root, p["skill"], items)
    wf_state.append_approval(root, {"action": "approve", "kind": "skill-change", "id": f"skill-change-{pid}",
                                    "post_sha": p["sha"], "session": session})
    return (f"Recorded {wf_state.owner_name(root)}'s approval of skill change {pid} for {p['skill']}: "
            f"{p['rule']}. The agents read it from skill-overrides/{p['skill']}.md.")


def withdraw(root: pathlib.Path, pid: str, session: str = "") -> str:
    """`revoke skill-change <ID>`: decline a waiting proposal or take a confirmed line out."""
    items = proposals(root)
    p = next((x for x in items if x.get("id") == pid), None)
    if not p:
        return f" There's no skill change {pid}."
    was = p.get("status")
    if was not in ("proposed", "confirmed"):
        return f" Skill change {pid} isn't waiting or in use ({was})."
    p["status"] = "declined" if was == "proposed" else "removed"
    p["closed"] = now()
    _write_json(paths(root)["proposals"], items)
    if was == "confirmed":
        write_overrides(root, p["skill"], items)
        return f" Skill change {pid} taken out of {p['skill']} ({p['rule']})."
    return f" Proposal {pid} declined; it comes back only if new feedback asks for it."


def overrides(root: pathlib.Path, skill: str) -> list[str]:
    return [p["rule"] for p in proposals(root) if p.get("skill") == skill and p.get("status") == "confirmed"]


# ---------- command line ----------

def _print(p: dict) -> None:
    print(f"{p['id']} ({p['skill']}): {p['rule']}")
    for e in p.get("evidence", [])[:6]:
        print(f"  - {e.get('item') or 'general'}: {e.get('text', '')}")
    print(f"  To use it: approve skill-change {p['id']}   To decline: revoke skill-change {p['id']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("note")
    n.add_argument("--skill", required=True)
    n.add_argument("--text", required=True)
    n.add_argument("--rule", required=True)
    n.add_argument("--item", default="")
    n.add_argument("--standing", action="store_true")
    sub.add_parser("propose")
    st = sub.add_parser("status")
    st.add_argument("--json", action="store_true")
    ov = sub.add_parser("overrides")
    ov.add_argument("skill")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    if args.cmd == "note":
        try:
            rec = note(root, args.skill, args.text, args.rule, args.item, args.standing)
        except ValueError as exc:
            print(f"Not logged: {exc}", file=sys.stderr)
            return 2
        print(f"Logged {rec['id']} for {rec['skill']}" + (" as standing" if rec["standing"] else "")
              + ". It becomes a proposal when `propose` runs and the evidence is there.")
        return 0
    if args.cmd == "propose":
        if not (wf_state.load_profile(root).get("learning") or {}).get("proposals", True):
            print("Lite mode keeps your feedback notes but makes no proposals. `/setup mode full` turns them on.")
            return 0
        result = propose(root)
        if not result["open"]:
            print("No skill changes to propose: not enough repeated feedback yet.")
        else:
            print("Skill changes waiting for the owner's OK (nothing changes until they confirm):")
            for p in result["open"]:
                _print(p)
        for line in result["notes"]:
            print("Note: " + line)
        return 0
    if args.cmd == "status":
        items = proposals(root)
        data = {"in_use": [p for p in items if p.get("status") == "confirmed"],
                "waiting": [p for p in items if p.get("status") == "proposed"]}
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return 0
        print(f"Skill changes in use: {len(data['in_use'])}")
        for p in data["in_use"]:
            print(f"- {p['skill']}: {p['rule']} ({p['id']})")
        if data["waiting"]:
            print("Waiting for the owner's OK:")
            for p in data["waiting"]:
                _print(p)
        return 0
    lines = overrides(root, args.skill.strip().lower())
    if not lines:
        print(f"No confirmed changes for {args.skill}.")
    for line in lines:
        print(f"- {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
