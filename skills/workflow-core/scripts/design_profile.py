#!/usr/bin/env python3
"""The design analyst's tools: measure references into a proposed style profile.

    design_profile.py analyze                   measure every picture reference; writes
                                                <state>/brand/style-profile.json (status: proposed)
    design_profile.py note --field image_style|icon_style|motion_style|logo_rules|layout_notes
                           --text TEXT --refs REF[,REF]
                                                record what the analyst saw, citing references
    design_profile.py font --role display|body|mono
                           --category serif|sans|geometric|grotesque|heavy|slab|mono
                           [--weight regular|medium|semibold|bold] --refs REF[,REF] [--own FONT_REF]
                                                pick type: the owner's own font file, else the
                                                closest bundled open-licence font
    design_profile.py colour --role background|ink|accent --hex #RRGGBB --refs REF[,REF]
                                                set a colour the measurement missed; it must
                                                really be in one of the cited pictures
    design_profile.py show [--json]             the profile in words

Nothing here changes brand.json or posts anything. The profile stays a proposal
until the owner approves the brand guide. Needs Pillow for analyze.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

ENGINE = wf_state.engine_dir()
sys.path.insert(0, str(ENGINE))
import refs as refs_mod  # noqa: E402

try:
    import analyze  # noqa: E402
except ImportError as exc:  # Pillow missing
    analyze = None
    IMPORT_ERROR = str(exc)


def need_engine() -> None:
    if analyze is None:
        raise SystemExit("Pillow is needed to measure pictures. Run /setup install and say yes, "
                         f"then try again. ({IMPORT_ERROR})")


def ids(text: str) -> list[str]:
    return [s.strip() for s in (text or "").split(",") if s.strip()]


def describe(p: dict) -> str:
    lines = [f"Style profile ({p.get('status', 'proposed')}, updated {p.get('updated', '?')})"]
    pal = p.get("palette", {})
    for role in ("background", "ink", "accent"):
        if role in pal:
            extra = {"logo": " from your logo", "analyst": " (set by eye)"}.get(pal[role].get("from"), "")
            lines.append(f"  {role:10} {pal[role]['hex']}{extra}  (from {', '.join(pal[role]['refs'])})")
    for s in pal.get("support", []):
        lines.append(f"  support    {s['hex']}  (from {', '.join(s['refs'])})")
    c = p.get("contrast", {})
    if "ink_on_background" in c:
        lines.append(f"  contrast   text {c['ink_on_background']}:1 "
                     f"({'passes' if c['passes_aa'] else 'fails'} the 4.5:1 reading minimum)")
    if p.get("theme"):
        lines.append(f"  theme      {p['theme']}")
    g = p.get("grid")
    if g:
        lines.append(f"  grid       {g['alignment']} aligned, {g['columns']} column(s), side margin about "
                     f"{round(g['margin'] * 100)}% of the width")
    for lay in p.get("layouts", []):
        how = "may be reused exactly" if lay["use"] == "exact" else "adapt only (someone else's)"
        lines.append(f"  layout     {lay['ref']}: {lay.get('alignment')}, {lay.get('columns')} column(s), {how}")
    for role, t in (p.get("type") or {}).items():
        src = "your own file" if t.get("own") else "bundled open-licence font"
        alts = f"; others to try: {', '.join(t['alternatives'])}" if t.get("alternatives") else ""
        lines.append(f"  type       {role}: {t['family']} ({t['file']}, {src}){alts}")
    for field, n in (p.get("notes") or {}).items():
        lines.append(f"  {field.replace('_', ' ')}: {n['text']}  (from {', '.join(n['refs'])})")
    for s in p.get("skipped", []):
        lines.append(f"  skipped    {s['ref']}: {s['reason']}")
    return "\n".join(lines)


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("analyze")
    n = sub.add_parser("note")
    n.add_argument("--field", required=True)
    n.add_argument("--text", required=True)
    n.add_argument("--refs", required=True)
    f = sub.add_parser("font")
    f.add_argument("--role", required=True)
    f.add_argument("--category", required=True)
    f.add_argument("--weight", default="regular", choices=["regular", "medium", "semibold", "bold"])
    f.add_argument("--refs", required=True)
    f.add_argument("--own", default="")
    c = sub.add_parser("colour")
    c.add_argument("--role", required=True)
    c.add_argument("--hex", required=True)
    c.add_argument("--refs", required=True)
    s = sub.add_parser("show")
    s.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    try:
        need_engine()
        if args.cmd == "analyze":
            print(describe(analyze.build(root)))
            print("This is a proposal. Add what code can't measure with note and font, then show it to the owner.")
        elif args.cmd == "note":
            analyze.note(root, args.field, args.text, ids(args.refs))
            print(f"Noted {args.field}.")
        elif args.cmd == "font":
            p = analyze.set_font(root, args.role, args.category, args.weight, ids(args.refs), args.own)
            t = p["type"][args.role]
            print(f"{args.role}: {t['family']} ({t['file']}).")
        elif args.cmd == "colour":
            p = analyze.set_colour(root, args.role, args.hex, ids(args.refs))
            print(f"{args.role}: {p['palette'][args.role]['hex']} "
                  f"(seen in {', '.join(p['palette'][args.role]['refs'])}).")
        else:
            p = analyze.load_profile(root)
            if not p:
                print("No style profile yet. Run: design_profile.py analyze", file=sys.stderr)
                return 1
            print(json.dumps(p, indent=2, ensure_ascii=False) if args.json else describe(p))
    except (refs_mod.RefError, SystemExit) as exc:
        if isinstance(exc.code, int):
            raise
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    import tools_env  # noqa: E402  (run on the state folder's private Python if this one lacks the picture libraries)
    tools_env.reexec_if_needed()
    sys.exit(main(sys.argv[1:]))
