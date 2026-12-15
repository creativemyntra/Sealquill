#!/usr/bin/env python3
"""Design learning: feedback and post results become proposed design rules; only the owner confirms them.

    design_learning.py note --text "what the owner said" [--item ID] [--kind edit|reject|comment]
                            [--want KEY=VALUE] [--rule "plain rule"] [--standing]
                                  log one piece of the owner's feedback on a visual
    design_learning.py collect    log the owner's "show another" picks from the check files
                                  of visuals they approved
    design_learning.py propose    turn the feedback log and the post results into proposed
                                  rules, each with its evidence (the weekly review runs this)
    design_learning.py status [--json]
                                  proposals waiting, rules in use and the versions
    design_learning.py versions   every version of the learned rules, newest last

Nothing here changes the design. The owner confirms a proposal by typing
`approve design-rule <ID>` (the approval hook, record_approval.py, then calls
apply()). `revoke design-rule <ID>` declines a waiting proposal or takes a
confirmed rule out again. `rollback design <VERSION>` puts back an earlier
version. Every change is saved as a new version first, so a rollback can be
rolled back too.

What a rule can be:
  kit rules   KEY=VALUE for colors.<role>, motion.pace, style.background,
              style.panels or image_style; confirming one changes <state>/brand.json
              (and the copy in the design skill) after the brand checks pass
  look rules  prefer.scene, avoid.scene, prefer.layout or avoid.layout; written to
              the learned rules the visual designer reads
  plain rules a rule in the owner's words (--rule), written to the learned rules
  results     lean towards or use less of a visual style, from the post log

Files:
  <state>/design-learning/feedback.jsonl      the feedback log
  <state>/design-learning/proposals.json      every proposal and where it stands
  <state>/design-learning/versions/vNNN/      the kit and the learned rules after each change
  <state>/design-skill/learned/rules.json     the confirmed rules
  <state>/design-skill/learned/RULES.md       the same in words, for the visual designer

Standard library only, so the approval hook runs anywhere.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

ENGINE = wf_state.engine_dir()
sys.path.insert(0, str(ENGINE))
import brand as brand_mod  # noqa: E402

KIT_KEYS = {"colors." + k for k in brand_mod.COLOR_KEYS} | {"motion.pace", "style.background",
                                                            "style.panels", "image_style"}
LOOK_KEYS = {"prefer.scene", "avoid.scene", "prefer.layout", "avoid.layout"}
KINDS = ("edit", "reject", "comment")
ID_RE = re.compile(r"^dr-[0-9a-f]{10}$")
VERSION_RE = re.compile(r"^v\d{3,4}$")
DONE_STATUSES = ("approved", "scheduled", "manual", "published")
RULE_MAX = 300
LABELS = {"colors.background": "page colour", "colors.text": "text colour", "colors.muted": "muted text colour",
          "colors.line": "line colour", "colors.accent": "accent colour", "colors.surface": "surface colour",
          "motion.pace": "motion pace", "style.background": "page background",
          "style.panels": "panel style", "image_style": "picture style"}


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds")


def paths(root: pathlib.Path) -> dict:
    base = root / "design-learning"
    learned = root / "design-skill" / "learned"
    return {"base": base, "feedback": base / "feedback.jsonl", "proposals": base / "proposals.json",
            "versions": base / "versions", "index": base / "versions" / "versions.jsonl",
            "learned": learned, "rules": learned / "rules.json", "rules_md": learned / "RULES.md",
            "live": root / "brand.json", "skill_brand": root / "design-skill" / "brand.json",
            "skill_md": root / "design-skill" / "SKILL.md"}


def config() -> dict:
    cfg = {"min_items": 2, "results": {"min_posts": 2, "lift": 1.25}, "max_open": 6}
    path = wf_state.config_dir() / "learning.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        cfg.update({k: v for k, v in data.items() if not k.startswith("_")})
    except (OSError, ValueError):
        pass
    return cfg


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


def feedback(root: pathlib.Path) -> list:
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


def _append_feedback(root: pathlib.Path, rec: dict) -> dict:
    path = paths(root)["feedback"]
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": "fb-" + hashlib.sha256(json.dumps(rec, sort_keys=True).encode()
                                         + now().encode()).hexdigest()[:8], "date": now(), **rec}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def proposals(root: pathlib.Path) -> list:
    data = _read_json(paths(root)["proposals"], [])
    return data if isinstance(data, list) else []


def rules(root: pathlib.Path) -> list:
    data = _read_json(paths(root)["rules"], [])
    return data if isinstance(data, list) else []


# ---------- what a rule says ----------

def parse_want(want: str) -> tuple[str, str]:
    """'KEY=VALUE' -> (key, value); raises ValueError with the reason."""
    if "=" not in want:
        raise ValueError("--want takes KEY=VALUE, like motion.pace=lively")
    key, value = (part.strip() for part in want.split("=", 1))
    key = key.lower()
    if key not in KIT_KEYS | LOOK_KEYS:
        raise ValueError(f"--want can't change {key}. It takes one of: " + ", ".join(sorted(KIT_KEYS | LOOK_KEYS)))
    if not value:
        raise ValueError("--want needs a value after =")
    if key.startswith("colors.") and not brand_mod.HEX.match(value):
        raise ValueError(f"{key} must be a hex colour like #1A2B3C")
    if key == "motion.pace" and value not in brand_mod.PACES:
        raise ValueError("motion.pace must be one of " + ", ".join(brand_mod.PACES))
    if key == "style.background" and value not in brand_mod.BACKGROUNDS:
        raise ValueError("style.background must be one of " + ", ".join(brand_mod.BACKGROUNDS))
    if key == "style.panels" and value not in brand_mod.PANELS:
        raise ValueError("style.panels must be one of " + ", ".join(brand_mod.PANELS))
    if key == "image_style" and len(value) > brand_mod.IMAGE_STYLE_MAX:
        raise ValueError(f"image_style must be under {brand_mod.IMAGE_STYLE_MAX} characters")
    if key in LOOK_KEYS and not re.match(r"^[a-z][a-z0-9_]{1,40}$", value):
        raise ValueError(f"{key} takes a scene or layout name, like compare")
    if key.startswith("colors."):
        value = value.upper()
    return key, value


def describe(kind: str, key: str, value: str) -> str:
    if kind == "kit":
        if key == "image_style":
            return f"Picture style: {value}"
        return f"Set the {LABELS.get(key, key)} to {value}"
    if kind == "look":
        how, what = key.split(".")
        if how == "prefer":
            return f"Prefer the {value} {what} where it fits the post"
        return f"Avoid the {value} {what} unless the post needs it"
    if kind == "results":
        what, direction = key.split(":", 1)
        if direction == "up":
            return f"Lean towards {value} visuals: they drew more reactions, comments and reposts than the others"
        return f"Use {value} visuals less: they drew fewer reactions, comments and reposts than the others"
    return value


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().rstrip(".")).lower()


def proposal_id(kind: str, key: str, value: str) -> str:
    base = f"{kind}|{key}|{_norm(value) if kind == 'note' else value}"
    return "dr-" + hashlib.sha256(base.encode("utf-8")).hexdigest()[:10]


def proposal_sha(p: dict) -> str:
    return hashlib.sha256(json.dumps([p["kind"], p["key"], p["value"], p["text"]],
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


# ---------- feedback ----------

def note(root: pathlib.Path, text: str, item: str = "", kind: str = "comment", want: str = "",
         rule: str = "", standing: bool = False) -> dict:
    text = (text or "").strip()
    if not text:
        raise ValueError("--text needs the owner's words")
    if kind not in KINDS:
        raise ValueError("--kind must be one of " + ", ".join(KINDS))
    if item and not wf_state.find_item(root, item):
        raise ValueError(f"no item {item}")
    rec = {"item": item, "kind": kind, "text": text[:600], "source": "owner", "standing": bool(standing)}
    if want:
        key, value = parse_want(want)
        rec["want"] = f"{key}={value}"
    if rule:
        rule = re.sub(r"\s+", " ", rule.strip())
        if len(rule) > RULE_MAX:
            raise ValueError(f"--rule must be under {RULE_MAX} characters")
        rec["rule"] = rule
    if not want and not rule:
        rec["note_only"] = True   # kept as evidence; it proposes nothing by itself
    return _append_feedback(root, rec)


_VISUAL_FILE = re.compile(r"[^\s`'\"()<>]+\.(?:png|pdf|mp4|json)")
_VISUAL_SUFFIX = re.compile(r"(-p\d\d|-sheet|-qa|-check|-slides-poster|-poster|-slides|-motion)$")


def check_files(root: pathlib.Path, spec_text: str) -> list:
    out = []
    for token in _VISUAL_FILE.findall(spec_text):
        path = pathlib.Path(token)
        stem = _VISUAL_SUFFIX.sub("", path.stem)
        for folder in ([path.parent] if path.is_absolute() else [path.parent, root / path.parent]):
            check = folder / f"{stem}-check.json"
            if check.is_file() and check not in out:
                out.append(check)
    return out


def collect(root: pathlib.Path) -> list:
    """Log each approved visual where the owner picked another version than the best-ranked one."""
    seen = {f.get("key") for f in feedback(root) if f.get("key")}
    added = []
    for path in wf_state.find_items(root):
        meta, body = wf_state.read_item(path)
        if meta.get("status") not in DONE_STATUSES:
            continue
        spec_text = wf_state.sections(body).get("visual spec", "")
        for check in check_files(root, spec_text):
            data = _read_json(check, {})
            versions = data.get("versions") or []
            if not data.get("chosen_by_owner") or len(versions) < 2:
                continue
            shown = next((v for v in versions if v.get("name") == data.get("shown")), None)
            best = versions[0]
            if not shown or shown is best:
                continue
            key = f"pick:{path.stem}:{data.get('slug')}:{shown['name']}"
            if key in seen:
                continue
            seen.add(key)
            mine, theirs = shown.get("look") or {}, best.get("look") or {}
            for what in ("scenes", "layouts"):
                a, b = set(mine.get(what) or []), set(theirs.get(what) or [])
                single = what[:-1]
                for value in sorted(a - b):
                    added.append(_append_feedback(root, {
                        "item": path.stem, "kind": "pick", "source": "check", "key": key,
                        "want": f"prefer.{single}={value}",
                        "text": f"asked to see another version and approved {shown['name']} "
                                f"(the {value} {single}) over {best['name']}"}))
                for value in sorted(b - a):
                    added.append(_append_feedback(root, {
                        "item": path.stem, "kind": "pick", "source": "check", "key": key,
                        "want": f"avoid.{single}={value}",
                        "text": f"passed over {best['name']} (the {value} {single}) for {shown['name']}"}))
    return added


# ---------- proposals ----------

def _results_groups(root: pathlib.Path, cfg: dict) -> list:
    """[(key, value, evidence)] from the post log: visual styles that did clearly better or worse."""
    log = root / "post-log.md"
    if not log.is_file():
        return []
    header, rows = None, []
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append(dict(zip(header, cells)))
    groups: dict = {}
    for row in rows:
        visual = (row.get("visual") or "").strip()
        try:
            score = sum(int(row.get(k) or 0) for k in ("reactions", "comments", "reposts"))
        except ValueError:
            continue
        if not visual or not row.get("reactions"):
            continue
        groups.setdefault(visual, []).append((row.get("item", ""), score))
    res = cfg.get("results") or {}
    min_posts, lift = int(res.get("min_posts", 2)), float(res.get("lift", 1.25))
    out = []
    for visual, posts in groups.items():
        rest = [s for v, ps in groups.items() if v != visual for _, s in ps]
        if len(posts) < min_posts or len(rest) < min_posts:
            continue
        mine = sum(s for _, s in posts) / len(posts)
        theirs = sum(rest) / len(rest)
        evidence = [{"kind": "results", "visual": visual, "posts": [i for i, _ in posts],
                     "average": round(mine, 1), "others_average": round(theirs, 1),
                     "others_posts": len(rest),
                     "text": f"{visual} visuals averaged {mine:.1f} reactions, comments and reposts "
                             f"across {len(posts)} posts; the others averaged {theirs:.1f} across {len(rest)}. "
                             "A pattern in the post log, not proof."}]
        if theirs == 0 and mine > 0 or theirs > 0 and mine >= theirs * lift:
            out.append(("visual:up", visual, evidence))
        elif theirs > 0 and mine * lift <= theirs:
            out.append(("visual:down", visual, evidence))
    return out


def _closed_at(p: dict) -> str:
    """When the owner last closed this proposal (declined, removed, rolled back or replaced): only
    feedback after that brings it back."""
    if p.get("status") in ("declined", "removed", "rolled-back", "replaced"):
        return p.get("closed") or p.get("made") or ""
    return ""


def propose(root: pathlib.Path, cfg: Optional[dict] = None) -> dict:
    """Rebuild the open proposals from the evidence. Returns {"open": [...], "new": [...], "notes": [...]}."""
    cfg = cfg or config()
    current = {p["id"]: p for p in proposals(root)}
    confirmed = {r["id"] for r in rules(root)}
    min_items = max(1, int(cfg.get("min_items", 2)))
    groups: dict = {}
    for f in feedback(root):
        if f.get("want"):
            key, value = f["want"].split("=", 1)
            kind = "kit" if key in KIT_KEYS else "look"
        elif f.get("rule"):
            kind, key, value = "note", "rule", f["rule"]
        else:
            continue
        pid = proposal_id(kind, key, value)
        g = groups.setdefault(pid, {"kind": kind, "key": key, "value": value, "entries": []})
        g["entries"].append(f)
    candidates = []
    for pid, g in groups.items():
        since = _closed_at(current.get(pid) or {})
        entries = [e for e in g["entries"] if not since or e.get("date", "") > since]
        items = {e.get("item") or e.get("id") for e in entries}
        if not entries or (len(items) < min_items and not any(e.get("standing") for e in entries)):
            continue
        evidence = [{k: e.get(k) for k in ("item", "kind", "date", "text") if e.get(k)} for e in entries]
        candidates.append((pid, g["kind"], g["key"], g["value"], evidence, len(items)))
    for key, value, evidence in _results_groups(root, cfg):
        pid = proposal_id("results", key, value)
        if _closed_at(current.get(pid) or {}):
            continue   # the owner said no to this pattern; the post log alone doesn't bring it back
        candidates.append((pid, "results", key, value, evidence, len(evidence[0]["posts"])))
    notes = []
    # A kit key can take one value at a time: keep the value with the most evidence.
    best_kit: dict = {}
    for c in candidates:
        if c[1] == "kit" and (c[2] not in best_kit or c[5] > best_kit[c[2]][5]):
            best_kit[c[2]] = c
    kept = []
    for c in candidates:
        if c[1] == "kit" and best_kit[c[2]] is not c:
            notes.append(f"Left out {describe('kit', c[2], c[3])}: other feedback on the same setting is stronger.")
            continue
        kept.append(c)
    kept.sort(key=lambda c: -c[5])
    new, open_ids = [], []
    for pid, kind, key, value, evidence, weight in kept:
        if pid in confirmed:
            continue
        old = current.get(pid)
        if old and old.get("status") == "proposed":
            old["evidence"] = evidence
            old["weight"] = weight
            open_ids.append(pid)
            continue
        if len([p for p in current.values() if p.get("status") == "proposed"]) >= int(cfg.get("max_open", 6)):
            notes.append(f"More evidence is waiting ({describe(kind, key, value)}); "
                         "it is proposed once fewer proposals are open.")
            continue
        p = {"id": pid, "kind": kind, "key": key, "value": value, "text": describe(kind, key, value),
             "evidence": evidence, "weight": weight, "status": "proposed", "made": now()}
        p["sha"] = proposal_sha(p)
        current[pid] = p
        new.append(p)
        open_ids.append(pid)
    _write_json(paths(root)["proposals"], list(current.values()))
    return {"open": [current[i] for i in open_ids], "new": new, "notes": notes}


# ---------- versions ----------

def _skill_sha(root: pathlib.Path) -> str:
    p = paths(root)["skill_md"]
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def versions(root: pathlib.Path) -> list:
    path = paths(root)["index"]
    out = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def save_version(root: pathlib.Path, change: str) -> str:
    """Copy the kit and the learned rules as they are now into a new version folder."""
    p = paths(root)
    names = [v["version"] for v in versions(root)]
    name = f"v{len(names) + 1:03d}"
    folder = p["versions"] / name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    has = {}
    for key, fname in (("live", "brand.json"), ("skill_brand", "skill-brand.json")):
        has[key] = p[key].is_file()
        if has[key]:
            shutil.copy2(p[key], folder / fname)
    if p["learned"].is_dir():
        shutil.copytree(p["learned"], folder / "learned")
    rec = {"version": name, "date": now(), "change": change, "has": has, "skill_sha": _skill_sha(root),
           "rules": [r["id"] for r in rules(root)]}
    _write_json(folder / "manifest.json", rec)
    with p["index"].open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return name


def _baseline(root: pathlib.Path) -> None:
    if not versions(root):
        save_version(root, "before any learned rule")


# ---------- applying ----------

def write_rules(root: pathlib.Path, data: list) -> None:
    p = paths(root)
    _write_json(p["rules"], data)
    owner = wf_state.owner_name(root)
    lines = ["# Design rules learned from feedback", "",
             f"Each rule here was proposed from {owner}'s feedback or post results and confirmed by "
             f"{owner}. Follow them on every visual; where they differ from the brand guide, they win. "
             "Never edit this file: rules change only through `approve design-rule <ID>`, "
             "`revoke design-rule <ID>` or `rollback design <VERSION>`.", ""]
    if not data:
        lines.append("No rules yet.")
    groups = (("kit", "Kit changes (already in brand.json)"), ("look", "Scenes and layouts"),
              ("results", "From post results"), ("note", "In the owner's words"))
    for kind, title in groups:
        mine = [r for r in data if r.get("kind") == kind]
        if mine:
            lines += [f"## {title}", ""] + [f"- {r['text']} ({r['id']})" for r in mine] + [""]
    p["rules_md"].write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _set_kit(root: pathlib.Path, key: str, value) -> tuple[Optional[str], object]:
    """Set one kit key in brand.json (and the design skill's copy). Returns (problem, previous value)."""
    p = paths(root)
    data = _read_json(p["live"], None) if p["live"].is_file() else None
    if data is None and p["live"].is_file():
        return "brand.json can't be read", None
    if data is None:
        data = {"preset": os.environ.get("LINKEDIN_BRAND_PRESET") or brand_mod.DEFAULT_PRESET}
    preset = data.get("preset") or brand_mod.DEFAULT_PRESET
    parts = key.split(".")
    try:
        merged_before = brand_mod.merge(brand_mod.merge(brand_mod.V2_DEFAULTS, brand_mod.load_preset(preset)), data)
    except SystemExit as exc:
        return str(exc), None
    previous = merged_before.get(parts[0])
    if len(parts) == 2:
        previous = (previous or {}).get(parts[1]) if isinstance(previous, dict) else None
        section = dict(data.get(parts[0]) or {})
        section[parts[1]] = value
        data[parts[0]] = section
    else:
        data[key] = value
    merged = brand_mod.merge(brand_mod.merge(brand_mod.V2_DEFAULTS, brand_mod.load_preset(preset)), data)
    bad = brand_mod.problems(merged)
    if bad:
        return "; ".join(bad), previous
    _write_json(p["live"], data)
    if p["skill_brand"].is_file():
        skill = _read_json(p["skill_brand"], {}) or {}
        if len(parts) == 2:
            skill.setdefault(parts[0], {})[parts[1]] = value
        else:
            skill[key] = value
        _write_json(p["skill_brand"], skill)
    return None, previous


def _save_proposals(root: pathlib.Path, items: list) -> None:
    _write_json(paths(root)["proposals"], items)


def apply(root: pathlib.Path, pid: str, session: str = "") -> str:
    """Confirm one proposal (the owner typed `approve design-rule <ID>`). 'NOT ...' when refused."""
    if not ID_RE.match(pid):
        return f"NOT recorded: {pid} isn't a design rule id (they look like dr-1a2b3c4d5e)."
    items = proposals(root)
    p = next((x for x in items if x.get("id") == pid), None)
    if not p:
        return f"NOT recorded: there's no proposed design rule {pid}."
    if p.get("status") != "proposed":
        return f"NOT recorded: design rule {pid} is {p.get('status')}, not waiting for approval."
    if p.get("sha") != proposal_sha(p):
        return f"NOT recorded: proposal {pid} changed after it was made. Run the weekly review again."
    _baseline(root)
    current = rules(root)
    rule = {"id": pid, "kind": p["kind"], "key": p["key"], "value": p["value"], "text": p["text"],
            "confirmed": now()}
    if p["kind"] == "kit":
        problem, previous = _set_kit(root, p["key"], p["value"])
        if problem:
            return f"NOT recorded: the brand checks refused {p['text']}: {problem}."
        rule["previous"] = previous
        current = [r for r in current if not (r.get("kind") == "kit" and r.get("key") == p["key"])]
        for other in items:   # an older kit rule on the same setting is replaced
            if other.get("kind") == "kit" and other.get("key") == p["key"] and other.get("status") == "confirmed":
                other["status"] = "replaced"
                other["closed"] = now()
    if p["kind"] == "look":   # prefer and avoid of the same scene can't both stand
        how, what = p["key"].split(".")
        flip = ("avoid" if how == "prefer" else "prefer") + "." + what
        for r in [r for r in current if r.get("key") == flip and r.get("value") == p["value"]]:
            current.remove(r)
            for other in items:
                if other.get("id") == r["id"]:
                    other["status"] = "replaced"
                    other["closed"] = now()
    current.append(rule)
    write_rules(root, current)
    p["status"] = "confirmed"
    p["confirmed"] = rule["confirmed"]
    _save_proposals(root, items)
    wf_state.append_approval(root, {"action": "approve", "kind": "design-rule", "id": f"design-rule-{pid}",
                                    "post_sha": p["sha"], "session": session})
    version = save_version(root, f"confirmed {pid}: {p['text']}")
    return (f"Recorded {wf_state.owner_name(root)}'s approval of design rule {pid}: {p['text']}. "
            f"Saved as version {version}; `rollback design <VERSION>` puts back an earlier one.")


def withdraw(root: pathlib.Path, pid: str, session: str = "") -> str:
    """`revoke design-rule <ID>`: decline a waiting proposal or take a confirmed rule out."""
    items = proposals(root)
    p = next((x for x in items if x.get("id") == pid), None)
    if not p:
        return f" There's no design rule {pid}."
    if p.get("status") == "proposed":
        p["status"] = "declined"
        p["closed"] = now()
        _save_proposals(root, items)
        return f" Proposal {pid} declined; it comes back only if new feedback supports it."
    current = rules(root)
    rule = next((r for r in current if r.get("id") == pid), None)
    if not rule:
        return f" Design rule {pid} isn't in use ({p.get('status')})."
    _baseline(root)
    extra = ""
    if rule.get("kind") == "kit":
        live = _read_json(paths(root)["live"], {}) or {}
        parts = rule["key"].split(".")
        now_value = (live.get(parts[0]) or {}).get(parts[1]) if len(parts) == 2 else live.get(rule["key"])
        if now_value == rule["value"] and rule.get("previous") is not None:
            problem, _ = _set_kit(root, rule["key"], rule["previous"])
            extra = f" The {LABELS.get(rule['key'], rule['key'])} is back to {rule['previous']}." if not problem else ""
    current = [r for r in current if r.get("id") != pid]
    write_rules(root, current)
    p["status"] = "removed"
    p["closed"] = now()
    _save_proposals(root, items)
    version = save_version(root, f"removed {pid}: {p['text']}")
    return f" Design rule {pid} taken out ({p['text']}).{extra} Saved as version {version}."


def rollback(root: pathlib.Path, name: str, session: str = "") -> str:
    """`rollback design <VERSION>`: put back the kit and the learned rules of an earlier version."""
    if not VERSION_RE.match(name):
        return f"NOT done: {name} isn't a version name (they look like v002)."
    p = paths(root)
    found = next((v for v in versions(root) if v.get("version") == name), None)
    folder = p["versions"] / name
    if not found or not folder.is_dir():
        return f"NOT done: there's no design version {name}. `design_learning.py versions` lists them."
    if found.get("skill_sha", "") != _skill_sha(root):
        return (f"NOT done: version {name} was made under another brand guide. To go back to that look, "
                "approve that guide again; rollback only moves between rules learned under the guide in use.")
    has = found.get("has") or {}
    for key, fname in (("live", "brand.json"), ("skill_brand", "skill-brand.json")):
        if has.get(key) and (folder / fname).is_file():
            p[key].parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / fname, p[key])
        elif not has.get(key) and p[key].is_file() and key == "live":
            p[key].unlink()
    if p["learned"].is_dir():
        shutil.rmtree(p["learned"])
    if (folder / "learned").is_dir():
        shutil.copytree(folder / "learned", p["learned"])
    kept = {r["id"] for r in rules(root)}
    items = proposals(root)
    for item in items:
        if item["id"] in kept:
            item["status"] = "confirmed"
        elif item.get("status") in ("confirmed", "replaced") and item["id"] not in kept:
            item["status"] = "rolled-back"
            item["closed"] = now()
    _save_proposals(root, items)
    wf_state.append_approval(root, {"action": "rollback", "kind": "design", "id": f"design-{name}",
                                    "session": session})
    version = save_version(root, f"rolled back to {name}")
    return (f"Recorded {wf_state.owner_name(root)}'s rollback of the design to {name}: "
            f"{len(kept)} learned rule(s) in use. Saved as version {version}.")


def brand_replaced(root: pathlib.Path, guide_id: str) -> None:
    """A new brand guide sets the whole kit: kit rules learned before it stop applying."""
    current = rules(root)
    kit = [r for r in current if r.get("kind") == "kit"]
    if not kit and not paths(root)["rules"].is_file():
        return
    items = proposals(root)
    gone = {r["id"] for r in kit}
    for item in items:
        if item["id"] in gone:
            item["status"] = "replaced"
            item["closed"] = now()
            item["replaced_by"] = f"brand guide {guide_id}"
    _save_proposals(root, items)
    write_rules(root, [r for r in current if r.get("kind") != "kit"])
    save_version(root, f"brand guide {guide_id} approved; it sets the kit")


# ---------- command line ----------

def _print_proposal(p: dict) -> None:
    print(f"{p['id']}: {p['text']}")
    for e in p.get("evidence", [])[:6]:
        where = e.get("item") or "general"
        print(f"  - {where}, {e.get('kind', '')}: {e.get('text', '')}")
    print(f"  To use it: approve design-rule {p['id']}   To decline: revoke design-rule {p['id']}")


def cmd_note(root, args) -> int:
    try:
        rec = note(root, args.text, item=args.item or "", kind=args.kind, want=args.want or "",
                   rule=args.rule or "", standing=args.standing)
    except ValueError as exc:
        print(f"Not logged: {exc}", file=sys.stderr)
        return 2
    print(f"Logged {rec['id']}" + (f" ({rec['want']})" if rec.get("want") else "")
          + (" as standing" if rec.get("standing") else "") + ". It becomes a proposal at the weekly review.")
    return 0


def cmd_collect(root, _args) -> int:
    added = collect(root)
    print(f"Logged {len(added)} pick(s) from the check files." if added else "No new picks to log.")
    return 0


def proposals_on(root) -> bool:
    return bool((wf_state.load_profile(root).get("learning") or {}).get("proposals", True))


def cmd_propose(root, _args) -> int:
    if not proposals_on(root):
        print("Lite mode keeps your feedback notes but makes no proposals. `/setup mode full` turns them on.")
        return 0
    result = propose(root)
    if not result["open"]:
        print("No design rules to propose: not enough repeated feedback or clear post results yet.")
    else:
        print("Design rules waiting for the owner's OK (nothing changes until they confirm):")
        for p in result["open"]:
            _print_proposal(p)
    for n in result["notes"]:
        print("Note: " + n)
    return 0


def cmd_status(root, args) -> int:
    data = {"waiting": [p for p in proposals(root) if p.get("status") == "proposed"],
            "rules": rules(root), "versions": versions(root)}
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    print(f"Learned design rules in use: {len(data['rules'])}")
    for r in data["rules"]:
        print(f"- {r['text']} ({r['id']})")
    if data["waiting"]:
        print("Waiting for the owner's OK:")
        for p in data["waiting"]:
            _print_proposal(p)
    if data["versions"]:
        print(f"Latest version: {data['versions'][-1]['version']}")
    return 0


def cmd_versions(root, _args) -> int:
    vs = versions(root)
    if not vs:
        print("No design versions yet: the first is saved when a rule is confirmed.")
        return 0
    for v in vs:
        print(f"{v['version']}  {v['date'][:10]}  {v['change']}  ({len(v.get('rules', []))} rule(s))")
    print("To go back: the owner types `rollback design <VERSION>`.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("note")
    n.add_argument("--text", required=True)
    n.add_argument("--item")
    n.add_argument("--kind", choices=KINDS, default="comment")
    n.add_argument("--want")
    n.add_argument("--rule")
    n.add_argument("--standing", action="store_true")
    sub.add_parser("collect")
    sub.add_parser("propose")
    st = sub.add_parser("status")
    st.add_argument("--json", action="store_true")
    sub.add_parser("versions")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    return {"note": cmd_note, "collect": cmd_collect, "propose": cmd_propose, "status": cmd_status,
            "versions": cmd_versions}[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main())
