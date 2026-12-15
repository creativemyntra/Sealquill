#!/usr/bin/env python3
"""Brand kit and brand guide: propose from the style profile, approve, apply.

    brand_kit.py propose [--owner NAME]   build the proposed kit and the one-page brand guide
                                          (PNG and PDF) in <state>/brand/guide/ from the style
                                          profile; checks templates and the sample visual
                                          against third-party references
    brand_kit.py similar --image FILE [--ref REF]
                                          compare a picture with third-party references;
                                          exit 1 when it is too close to one
    brand_kit.py status [--json]          where the guide stands: waiting, blocked or in use

Nothing here changes <state>/brand.json. The owner approves the guide by typing
`approve brand <ID>` (the approval hook, record_approval.py, then calls
apply()): the kit becomes <state>/brand.json, the old one is kept in
<state>/brand/versions/, and the owner's own design skill is written to
<state>/design-skill/ (SKILL.md, brand.json, templates.json, the guide and the
logo), never into the plugin.

apply(), status() and digest() are standard library only, so the hook runs
anywhere; propose and similar need Pillow.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

ENGINE = wf_state.engine_dir()
sys.path.insert(0, str(ENGINE))
import refs as refs_mod  # noqa: E402

SKILL_DIR = "design-skill"


def paths(root: pathlib.Path) -> dict:
    base = refs_mod.paths(root)["base"]
    g = base / "guide"
    return {"guide_dir": g, "brand": g / "brand.json", "templates": g / "templates.json",
            "png": g / "brand-guide.png", "pdf": g / "brand-guide.pdf", "guide": g / "guide.json",
            "versions": base / "versions", "profile": base / "style-profile.json",
            "skill": root / SKILL_DIR, "live": root / "brand.json"}


def digest(root: pathlib.Path) -> str:
    """Hash of what the owner approves: the proposed kit and its templates."""
    p = paths(root)
    h = hashlib.sha256()
    for key in ("brand", "templates"):
        h.update(p[key].read_bytes() if p[key].is_file() else b"")
    return h.hexdigest()


def profile_sha(root: pathlib.Path) -> str:
    p = paths(root)["profile"]
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def _json(path: pathlib.Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def status(root: pathlib.Path) -> dict:
    """{state: none|waiting|blocked|stale|changed|in-use, id, notes, blocked, file}"""
    p = paths(root)
    guide = _json(p["guide"]) if p["guide"].is_file() else None
    if not guide:
        return {"state": "none"}
    out = {"id": guide.get("id", ""), "file": str(p["png"]), "notes": guide.get("notes", []),
           "blocked": guide.get("blocked", []), "copy_check": guide.get("copy_check", [])}
    rec = wf_state.active_approval(root, f"brand-{out['id']}")
    if rec and rec.get("action") == "approve" and rec.get("post_sha") == guide.get("sha"):
        out["state"] = "in-use"
    elif guide.get("blocked"):
        out["state"] = "blocked"
    elif digest(root) != guide.get("sha"):
        out["state"] = "changed"
    elif guide.get("profile_sha") and guide["profile_sha"] != profile_sha(root):
        out["state"] = "stale"
    else:
        out["state"] = "waiting"
    return out


# ---------- the owner's design skill ----------

def _rows(pairs):
    return "\n".join(f"| {a} | {b} |" for a, b in pairs)


def skill_markdown(kit: dict, templates: list, profile: dict, guide_id: str, owner: str) -> str:
    c = kit.get("colors", {})
    f = kit.get("fonts", {})
    notes = profile.get("notes") or {}
    whose = f"{owner}'s" if owner else "Your"
    lines = [
        "---",
        "name: my-design",
        f"description: \"{whose} own design rules for LinkedIn visuals, written from the brand guide "
        f"they approved ({guide_id}). Read before designing any visual; the visual-designer agent "
        "uses it on every run.\"",
        "---",
        "",
        f"# {whose} design",
        "",
        f"Approved brand guide {guide_id}. The kit is in `brand.json` beside this file and in "
        "`<state>/brand.json`; the guide is `brand-guide.png`. Change the look only through a new "
        "guide (`brand_kit.py propose`, then `approve brand <ID>`), never by editing these files.",
        "",
        "Rules learned from feedback and post results, each confirmed by the owner, are in "
        "`learned/RULES.md` when that file exists. Follow them too; where they differ from this page, "
        "they win.",
        "",
        "## Colour",
        "",
        "| Role | Colour |",
        "| --- | --- |",
        _rows([("Page", c.get("background", "")), ("Text", c.get("text", "")), ("Accent", c.get("accent", "")),
               ("Muted text", c.get("muted", "")), ("Lines", c.get("line", "")), ("Surface", c.get("surface", ""))]),
        "",
        f"Tints for panels and scenes: {', '.join(kit.get('tints', []))}.",
        "Use the accent on one element per visual. Keep text at 4.5:1 contrast or more.",
        "",
        "## Type",
        "",
        "| Use | Font file |",
        "| --- | --- |",
        _rows([("Headlines", f.get("display", "")), ("Emphasis in headlines", f.get("display_italic", "")),
               ("Labels and notes", f.get("sans", "")), ("Strong labels", f.get("sans_semibold", "")),
               ("Tags and metadata", f.get("mono", ""))]),
        "",
        "## Logo",
        "",
        ("The logo is in `assets/` (reference " + kit["logo"] + "). Place it only where a layout asks for it, "
         "with clear space, never stretched or recoloured.") if kit.get("logo") else
        "No logo. Don't add one.",
        "",
        "## Pictures",
        "",
        kit.get("image_style") or "No picture style recorded yet; keep pictures flat and in the kit's colours.",
        "",
        "## Layouts",
        "",
    ]
    if templates:
        lines += ["| From reference | Use | Columns | Alignment | Margins (share of size) |",
                  "| --- | --- | --- | --- | --- |"]
        for t in templates:
            m = t.get("margins") or {}
            how = "exact (own)" if t["use"] == "exact" else "adapted (someone else's)"
            lines.append(f"| {t['ref']} | {how} | {t.get('columns', 1)} | {t.get('alignment', '')} | "
                         + ", ".join(f"{k} {v}" for k, v in sorted(m.items())) + " |")
        lines.append("")
    else:
        lines += ["No layout templates yet; use the visual engine's layouts.", ""]
    for key, label in (("layout_notes", "Layout notes"), ("icon_style", "Icons"), ("motion_style", "Motion"),
                       ("logo_rules", "Logo rules")):
        if notes.get(key):
            lines.append(f"- **{label}:** {notes[key]['text']} (from {', '.join(notes[key]['refs'])})")
    pace = (kit.get("motion") or {}).get("pace", "steady")
    lines += [f"- **Motion pace:** {pace}.", "", "## Rules", "",
              "- An exact layout is allowed only from the owner's own references. A layout from someone "
              "else's reference keeps its structure but takes new spacing, art, type and colour.",
              "- When third-party references exist, check each finished visual with "
              "`brand_kit.py similar --image FILE`; redesign anything it calls too close.",
              "- Words on a visual come only from the item's `## Visual text`, and the owner's content "
              "rules still apply.", ""]
    return "\n".join(lines)


def apply(root: pathlib.Path, guide_id: str, session: str = "") -> str:
    """Put an approved guide into use. Returns a note for the owner; 'NOT ...' when refused."""
    p = paths(root)
    guide = _json(p["guide"]) if p["guide"].is_file() else None
    if not guide:
        return "NOT recorded: there's no brand guide waiting. Run brand_kit.py propose first."
    if guide.get("id") != guide_id:
        return f"NOT recorded: the brand guide waiting is {guide.get('id')}, not {guide_id}."
    if guide.get("blocked"):
        return "NOT recorded: this guide failed the copy check (" + "; ".join(guide["blocked"]) + "). " \
               "Make a new guide."
    sha = digest(root)
    if sha != guide.get("sha"):
        return "NOT recorded: the proposed kit changed after the guide was made. Make a new guide."
    if guide.get("profile_sha") and guide["profile_sha"] != profile_sha(root):
        return "NOT recorded: the style profile changed after the guide was made. Make a new guide."
    kit = _json(p["brand"])
    templates = _json(p["templates"]) or []
    if not isinstance(kit, dict):
        return "NOT recorded: the proposed kit can't be read. Make a new guide."
    wf_state.append_approval(root, {"action": "approve", "kind": "brand", "id": f"brand-{guide_id}",
                                    "post_sha": sha, "session": session})
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    kept = ""
    if p["live"].is_file():
        p["versions"].mkdir(parents=True, exist_ok=True)
        backup = p["versions"] / f"brand-{stamp}.json"
        shutil.copy2(p["live"], backup)
        kept = f" Your previous brand is kept as {backup.name}."
    tmp = p["live"].with_suffix(".json.tmp")
    tmp.write_text(json.dumps(kit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p["live"])
    profile = _json(p["profile"]) or {}
    owner = wf_state.load_profile(root)["owner_name"]
    skill = p["skill"]
    # An imported design skill and the rules learned from feedback, both approved by the
    # owner, stay in use across a new guide.
    keep = [(skill / sub, root / "brand" / f".{sub}-hold") for sub in ("imported", "learned")]
    for live_dir, held in keep:
        if live_dir.is_dir():
            if held.exists():
                shutil.rmtree(held)
            shutil.move(str(live_dir), str(held))
    if skill.is_dir():
        shutil.rmtree(skill)
    (skill / "assets").mkdir(parents=True)
    for live_dir, held in keep:
        if held.is_dir():
            shutil.move(str(held), str(live_dir))
    (skill / "SKILL.md").write_text(skill_markdown(kit, templates, profile, guide_id, owner), encoding="utf-8")
    shutil.copy2(p["brand"], skill / "brand.json")
    shutil.copy2(p["templates"], skill / "templates.json")
    for key in ("png", "pdf"):
        if p[key].is_file():
            shutil.copy2(p[key], skill / p[key].name)
    if kit.get("logo"):
        try:
            logo = refs_mod.usable_logo(kit["logo"], root)
            shutil.copy2(logo, skill / "assets" / ("logo" + logo.suffix.lower()))
        except refs_mod.RefError:
            pass
    if profile:
        profile["status"] = "approved"
        profile["guide"] = guide_id
        p["profile"].write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    prof = wf_state.load_profile(root)
    prof.setdefault("setup", {})["brand"] = True
    wf_state.save_profile(root, prof)
    import design_learning  # the new guide sets the whole kit; learned kit rules stop applying
    design_learning.brand_replaced(root, guide_id)
    return (f"Recorded {wf_state.owner_name(root)}'s approval of brand guide {guide_id}. Visuals now use it, "
            f"and the design skill is in {skill}.{kept}")


# ---------- command line ----------

def cmd_propose(root, args) -> int:
    import kit  # needs Pillow
    try:
        rec = kit.propose(root, owner=args.owner or wf_state.load_profile(root)["owner_name"],
                          profile_sha=profile_sha(root))
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 2
        raise
    p = paths(root)
    print(f"Brand guide {rec['id']}: {p['png']} (and {p['pdf'].name})")
    for n in rec["notes"]:
        print("Note: " + n)
    for c in rec["copy_check"]:
        print(f"Copy check, {c['what']} vs {c['ref']}: {c['score']} "
              f"({'too close' if c['too_close'] else 'different enough'})")
    if rec["blocked"]:
        print("Blocked: " + "; ".join(rec["blocked"]) + ". Change the references or the profile and propose again.")
        return 1
    print(f"Show the guide to the owner. To use it, they type: approve brand {rec['id']}")
    return 0


def cmd_similar(root, args) -> int:
    import similarity  # needs Pillow
    img = pathlib.Path(args.image)
    if not img.is_file():
        print(f"No picture at {img}.", file=sys.stderr)
        return 2
    try:
        results = similarity.check(img, root, only=args.ref or "")
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 2
        raise
    if not results:
        print("No third-party picture references to compare with.")
        return 0
    for r in results:
        print(f"{r['ref']}: layout {r['layout']}, colour {r['colour']}, score {r['score']} "
              f"({'TOO CLOSE' if r['too_close'] else 'ok'})")
    close = [r["ref"] for r in results if r["too_close"]]
    if close:
        print("Too close to " + ", ".join(close) + ": change the spacing, art, type or colour and check again.")
        return 1
    return 0


def cmd_status(root, args) -> int:
    s = status(root)
    if args.json:
        print(json.dumps(s, indent=2))
        return 0
    words = {"none": "No brand guide yet. Run brand_kit.py propose after the design analyst.",
             "waiting": f"Brand guide {s.get('id')} is waiting for approval: approve brand {s.get('id')}",
             "blocked": f"Brand guide {s.get('id')} failed the copy check: " + "; ".join(s.get("blocked", [])),
             "changed": f"Brand guide {s.get('id')} no longer matches its files. Propose again.",
             "stale": f"The style profile changed after brand guide {s.get('id')}. Propose again.",
             "in-use": f"Brand guide {s.get('id')} is approved and in use."}
    print(words[s["state"]])
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("propose")
    pr.add_argument("--owner", default="")
    si = sub.add_parser("similar")
    si.add_argument("--image", required=True)
    si.add_argument("--ref", default="")
    st = sub.add_parser("status")
    st.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    return {"propose": cmd_propose, "similar": cmd_similar, "status": cmd_status}[args.cmd](root, args)


if __name__ == "__main__":
    import tools_env  # noqa: E402  (run on the state folder's private Python if this one lacks the picture libraries)
    tools_env.reexec_if_needed()
    sys.exit(main())
