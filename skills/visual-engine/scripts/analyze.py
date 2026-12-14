"""Measure an owner's design references and turn them into a proposed style profile.

Code measures what can be measured in a picture: the palette and which colour
plays which role (background, ink, accent, support), contrast, light or dark
theme, margins, alignment, columns and how full the page is. What needs a
designer's eye (image style, icon style, motion, logo rules, the type's
category) is added by the design-analyst agent with `design_profile.py note`
and `design_profile.py font`, each citing the references it came from. When
the measurement misses a colour the analyst can see (a thin accent ring, light
text on a busy dark page), `design_profile.py colour` sets that role, and only
to a colour that is really in one of the cited pictures.

The profile is a proposal (status "proposed"). Nothing here changes brand.json;
the owner approves the brand guide first.

Only pictures are measured: PNG, JPG, WebP and GIF files, and screenshots
added to link references. SVG, PDF, MP4 and links without a screenshot are
listed as skipped with the reason. Needs Pillow.
"""
from __future__ import annotations

import colorsys
import datetime
import json
import pathlib
import re

from PIL import Image, ImageOps

import refs as refs_mod

MEASURABLE = ("png", "jpg", "webp", "gif")
SAMPLE = 480          # analyse a copy no wider or taller than this
COLOURS = 24          # palette size before merging near colours
COLOUR_ROLES = ("background", "ink", "accent")
SEEN_MIN = 20         # pixels a colour set by the analyst must cover in a cited picture
NEAR = 28             # RGB distance under which two colours count as one
CONTENT_DIFF = 48     # RGB distance from the background that counts as content
PROFILE_NAME = "style-profile.json"
TEXT_FIELDS = ("image_style", "icon_style", "motion_style", "logo_rules", "layout_notes")
TEXT_MAX = 300

# Open-licence fonts by category. The first of each is bundled with the
# plugin; the rest are suggestions the owner can download (Google Fonts),
# never downloaded by the plugin.
FONT_CATALOGUE = {
    "serif": {"bundled": {"regular": "SourceSerif4-Semibold.ttf", "italic": "SourceSerif4-SemiboldIt.ttf"},
              "family": "Source Serif 4", "alternatives": ["Fraunces", "Lora", "Libre Baskerville", "Playfair Display"]},
    "sans": {"bundled": {"regular": "Inter-Regular.otf", "medium": "Inter-Medium.otf", "semibold": "Inter-SemiBold.otf"},
             "family": "Inter", "alternatives": ["Manrope", "DM Sans", "Work Sans", "IBM Plex Sans"]},
    "geometric": {"bundled": {"regular": "Inter-Regular.otf", "semibold": "Inter-SemiBold.otf"},
                  "family": "Inter", "alternatives": ["Outfit", "Sora", "Plus Jakarta Sans"]},
    "grotesque": {"bundled": {"regular": "Inter-Regular.otf", "semibold": "Inter-SemiBold.otf"},
                  "family": "Inter", "alternatives": ["Space Grotesk", "Archivo", "Bricolage Grotesque"]},
    "heavy": {"bundled": {"regular": "Inter-SemiBold.otf"},
              "family": "Inter", "alternatives": ["Archivo Black", "Anton"]},
    "slab": {"bundled": {"regular": "SourceSerif4-Semibold.ttf"},
             "family": "Source Serif 4", "alternatives": ["Zilla Slab", "Roboto Slab"]},
    "mono": {"bundled": {"regular": "IBMPlexMono-Medium.ttf"},
             "family": "IBM Plex Mono", "alternatives": ["JetBrains Mono", "Space Mono"]},
}
FONT_ROLES = ("display", "body", "mono")


class AnalyzeError(SystemExit):
    """A problem the owner can fix; the message says what."""


# ---------- colour helpers ----------

def hexof(rgb) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb[:3])


def rgbof(hexstr: str) -> tuple:
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def dist(a, b) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def luminance(rgb) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def saturation(rgb) -> float:
    _, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb[:3]))
    return s * v


# ---------- one picture ----------

def _palette(img: Image.Image) -> tuple[list[dict], Image.Image]:
    method = getattr(getattr(Image, "Quantize", Image), "MEDIANCUT", 0)
    q = img.quantize(colors=COLOURS, method=method)
    pal = q.getpalette() or []
    total = img.width * img.height
    merged: list[dict] = []
    for count, idx in sorted(q.getcolors() or [], reverse=True):
        rgb = tuple(pal[idx * 3: idx * 3 + 3])
        for m in merged:
            if dist(m["rgb"], rgb) < NEAR:
                m["share"] += count / total
                break
        else:
            merged.append({"rgb": rgb, "share": count / total})
    return merged, q


def _background(img: Image.Image, palette: list[dict]) -> tuple:
    w, h = img.size
    px = img.load()
    border = [px[x, 0] for x in range(w)] + [px[x, h - 1] for x in range(w)]
    border += [px[0, y] for y in range(h)] + [px[w - 1, y] for y in range(h)]
    votes = [0] * len(palette)
    for p in border:
        i = min(range(len(palette)), key=lambda k: dist(palette[k]["rgb"], p))
        votes[i] += 1
    return palette[max(range(len(palette)), key=lambda k: votes[k])]["rgb"]


def _layout(img: Image.Image, bg: tuple) -> dict:
    w, h = img.size
    px = img.load()
    mask = [[dist(px[x, y], bg) > CONTENT_DIFF for x in range(w)] for y in range(h)]
    cols = [sum(mask[y][x] for y in range(h)) for x in range(w)]
    rows = [sum(r) for r in mask]
    content = sum(rows)
    if not content:
        return {"empty": True}
    col_min, row_min = max(1, h // 200), max(1, w // 200)
    xs = [x for x, c in enumerate(cols) if c >= col_min] or [0, w - 1]
    ys = [y for y, r in enumerate(rows) if r >= row_min] or [0, h - 1]
    left, right, top, bottom = xs[0], xs[-1], ys[0], ys[-1]
    margins = {"left": round(left / w, 3), "right": round((w - 1 - right) / w, 3),
               "top": round(top / h, 3), "bottom": round((h - 1 - bottom) / h, 3)}
    # columns: a run of empty columns in the middle of the content box
    box_w = right - left + 1
    gap_need = max(2, int(w * 0.03))
    columns, run = 1, 0
    for x in range(left + int(box_w * 0.25), left + int(box_w * 0.75)):
        run = run + 1 if cols[x] < col_min else 0
        if run >= gap_need:
            columns = 2
            break
    # alignment from where each content row starts and ends
    starts, ends = [], []
    for y in range(top, bottom + 1):
        if rows[y] >= row_min:
            line = mask[y]
            starts.append(next(x for x in range(w) if line[x]))
            ends.append(w - 1 - next(x for x in range(w) if line[w - 1 - x]))

    def spread(v):
        m = sum(v) / len(v)
        return (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5

    s_left, s_right = spread(starts), spread([w - 1 - e for e in ends])
    centres = [(s + e) / 2 / w for s, e in zip(starts, ends)]
    if max(margins["left"], margins["right"], margins["top"], margins["bottom"]) < 0.02:
        alignment = "full-bleed"
    elif s_left < 0.6 * s_right:
        alignment = "left"
    elif s_right < 0.6 * s_left:
        alignment = "right"
    elif abs(sum(centres) / len(centres) - 0.5) < 0.05:
        alignment = "centered"
    else:
        alignment = "mixed"
    return {"margins": margins, "columns": columns, "alignment": alignment,
            "density": round(content / (w * h), 3)}


def analyse_image(path: pathlib.Path) -> dict:
    """Measure one picture. Returns palette with roles, theme, contrast and layout."""
    try:
        with Image.open(path) as im:
            img = ImageOps.exif_transpose(im).convert("RGB")
    except Exception as exc:  # Pillow raises several types for a bad file
        raise AnalyzeError(f"{path.name} can't be opened as a picture: {exc}")
    ratio = round(img.width / img.height, 3)
    img.thumbnail((SAMPLE, SAMPLE))
    palette, _ = _palette(img)
    bg = _background(img, palette)
    others = [p for p in palette if dist(p["rgb"], bg) >= NEAR and p["share"] >= 0.005]
    ink = max(others, key=lambda p: contrast(p["rgb"], bg))["rgb"] if others else None
    vivid = [p for p in others if p["rgb"] != ink and saturation(p["rgb"]) >= 0.35]
    accent = max(vivid, key=lambda p: saturation(p["rgb"]) * p["share"] ** 0.5)["rgb"] if vivid else None
    support = [hexof(p["rgb"]) for p in others if p["rgb"] not in (ink, accent)][:3]
    return {
        "ratio": ratio,
        "theme": "dark" if luminance(bg) < 0.2 else "light",
        "palette": [{"hex": hexof(p["rgb"]), "share": round(p["share"], 3)} for p in palette],
        "roles": {"background": hexof(bg), "ink": hexof(ink) if ink else None,
                  "accent": hexof(accent) if accent else None, "support": support},
        "contrast": contrast(ink, bg) if ink else None,
        "layout": _layout(img, bg),
    }


# ---------- the profile ----------

def profile_path(root: pathlib.Path) -> pathlib.Path:
    return refs_mod.paths(root)["base"] / PROFILE_NAME


def load_profile(root: pathlib.Path) -> dict:
    p = profile_path(root)
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise AnalyzeError(f"{p} isn't valid JSON: {exc}")


def save_profile(root: pathlib.Path, data: dict) -> None:
    p = profile_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    data["updated"] = datetime.date.today().isoformat()
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p)


def logo_colour(roles: dict):
    """A logo's brand colour: its vivid accent, or its one colour when that is vivid."""
    if roles.get("accent"):
        return roles["accent"]
    ink = roles.get("ink")
    return ink if ink and saturation(rgbof(ink)) >= 0.35 else None


def picture_of(ref: dict, root: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    files = refs_mod.paths(root)["files"]
    if ref.get("source") == "link":
        if ref.get("screenshot"):
            return files / ref["screenshot"], ""
        return None, "link without a screenshot (add one with refs attach)"
    if ref.get("type") in MEASURABLE:
        return files / ref["file"], ""
    if ref.get("kind") == "font":
        return None, "font file (used for type, not measured)"
    return None, f"{ref.get('type')} files are read by the design analyst, not measured"


def _cluster(votes: list[tuple[str, float, str]]) -> list[dict]:
    """Group (hex, weight, ref) votes by nearness; heaviest group first."""
    groups: list[dict] = []
    for hx, weight, rid in votes:
        rgb = rgbof(hx)
        for g in groups:
            if dist(g["rgb"], rgb) < NEAR * 1.5:
                g["weight"] += weight
                if rid not in g["refs"]:
                    g["refs"].append(rid)
                break
        else:
            groups.append({"rgb": rgb, "hex": hx, "weight": weight, "refs": [rid]})
    return sorted(groups, key=lambda g: -g["weight"])


def build(root: pathlib.Path) -> dict:
    """Measure every reference and write a fresh proposed profile.

    Notes and font picks the analyst already recorded are kept, so measuring
    again after adding a reference doesn't lose them.
    """
    data = refs_mod.load(root)
    if not data["refs"]:
        raise AnalyzeError("No references yet. Add some with refs add, or skip: refs --none.")
    broken, _ = refs_mod.problems(root)
    if broken:
        raise AnalyzeError("Fix the references first: " + "; ".join(broken))
    old = load_profile(root)
    measured, skipped = [], []
    for ref in data["refs"]:
        pic, why = picture_of(ref, root)
        if pic is None:
            skipped.append({"ref": ref["id"], "reason": why})
            continue
        m = analyse_image(pic)
        m.update(ref=ref["id"], kind=ref["kind"], owner=ref["owner"])
        measured.append(m)

    def weight(m):  # the owner's own work and their logo say most about their brand
        return (2.0 if m["owner"] == "own" else 1.0) * (1.5 if m["kind"] in ("theme", "logo") else 1.0)

    page = [m for m in measured if m["kind"] != "logo"]
    roles: dict = {}
    if page:
        bgs = _cluster([(m["roles"]["background"], weight(m), m["ref"]) for m in page])
        roles["background"] = {"hex": bgs[0]["hex"], "refs": bgs[0]["refs"]}
        inks = _cluster([(m["roles"]["ink"], weight(m), m["ref"]) for m in page if m["roles"]["ink"]])
        if inks:
            roles["ink"] = {"hex": inks[0]["hex"], "refs": inks[0]["refs"]}
    logo_accents = [(c, weight(m), m["ref"]) for m in measured
                    if m["kind"] == "logo" and (c := logo_colour(m["roles"]))]
    accents = _cluster(logo_accents or [(m["roles"]["accent"], weight(m), m["ref"])
                                        for m in measured if m["roles"]["accent"]])
    if accents:
        roles["accent"] = {"hex": accents[0]["hex"], "refs": accents[0]["refs"],
                           "from": "logo" if logo_accents else "references"}
    known_ids = {r["id"] for r in data["refs"]}
    for role, item in (old.get("palette") or {}).items():
        # a colour the analyst set by eye stays while a reference still backs it
        if role in COLOUR_ROLES and isinstance(item, dict) and item.get("from") == "analyst":
            backed = [r for r in item.get("refs", []) if r in known_ids]
            if backed:
                roles[role] = dict(item, refs=backed)
    taken = [rgbof(r["hex"]) for r in roles.values()]
    support = [g for g in _cluster([(s, weight(m), m["ref"]) for m in measured for s in m["roles"]["support"]])
               if all(dist(g["rgb"], t) >= NEAR * 1.5 for t in taken)][:3]
    roles["support"] = [{"hex": g["hex"], "refs": g["refs"]} for g in support]

    profile = {"version": 1, "status": "proposed", "palette": roles}
    if "background" in roles and "ink" in roles:
        c = contrast(rgbof(roles["ink"]["hex"]), rgbof(roles["background"]["hex"]))
        profile["contrast"] = {"ink_on_background": c, "passes_aa": c >= 4.5}
    if "background" in roles and "accent" in roles:
        profile["contrast"] = dict(profile.get("contrast", {}),
                                   accent_on_background=contrast(rgbof(roles["accent"]["hex"]),
                                                                 rgbof(roles["background"]["hex"])))
    if page:
        themes = _vote([(m["theme"], weight(m), m["ref"]) for m in page])
        profile["theme"] = themes
        laid = [m for m in page if not m["layout"].get("empty")]
        if laid:
            margin = sorted(min(m["layout"]["margins"]["left"], m["layout"]["margins"]["right"]) for m in laid)
            profile["grid"] = {
                "margin": margin[len(margin) // 2],
                "alignment": _vote([(m["layout"]["alignment"], weight(m), m["ref"]) for m in laid]),
                "columns": _vote([(m["layout"]["columns"], weight(m), m["ref"]) for m in laid]),
                "refs": [m["ref"] for m in laid],
            }
        profile["layouts"] = [
            {"ref": m["ref"], "owner": m["owner"], "use": "exact" if m["owner"] == "own" else "adapt",
             "ratio": m["ratio"], **{k: v for k, v in m["layout"].items() if k != "empty"}}
            for m in laid if m["kind"] in ("layout", "theme", "look")]
    profile["measured"] = [{"ref": m["ref"], "roles": m["roles"], "theme": m["theme"],
                            "contrast": m["contrast"]} for m in measured]
    profile["skipped"] = skipped
    for key in ("type", "notes"):
        if key in old:
            profile[key] = old[key]
    known = {r["id"] for r in data["refs"]}
    own_fonts = [r["font_file"] for r in data["refs"] if r.get("font_file")]
    for section in ("type", "notes"):
        kept = {}
        for name, item in (profile.get(section) or {}).items():
            item["refs"] = [r for r in item.get("refs", []) if r in known]
            # an entry stays only while a reference still backs it (and an own font while its file is kept)
            if item["refs"] and not (item.get("own") and item.get("file") not in own_fonts):
                kept[name] = item
        if kept:
            profile[section] = kept
        else:
            profile.pop(section, None)
    if own_fonts:
        profile["own_fonts"] = own_fonts
    save_profile(root, profile)
    return profile


def _vote(votes):
    tally: dict = {}
    for value, w, _ in votes:
        tally[value] = tally.get(value, 0) + w
    return max(tally, key=tally.get) if tally else None


def _check_refs(root: pathlib.Path, ids: list[str]) -> list[str]:
    known = {r["id"]: r for r in refs_mod.load(root)["refs"]}
    missing = [i for i in ids if i not in known]
    if missing:
        raise AnalyzeError(f"Unknown reference(s): {', '.join(missing)}. See refs list.")
    return ids


def note(root: pathlib.Path, field: str, text: str, ref_ids: list[str]) -> dict:
    """Record what the analyst saw, citing the references it came from."""
    if field not in TEXT_FIELDS:
        raise AnalyzeError(f"Field must be one of: {', '.join(TEXT_FIELDS)}.")
    text = " ".join(text.split())
    if not text or len(text) > TEXT_MAX:
        raise AnalyzeError(f"Keep the note between 1 and {TEXT_MAX} characters.")
    if not ref_ids:
        raise AnalyzeError("Say which references this comes from (--refs ref-a,ref-b).")
    profile = load_profile(root)
    if not profile:
        raise AnalyzeError("Measure the references first: design_profile.py analyze.")
    profile.setdefault("notes", {})[field] = {"text": text, "refs": _check_refs(root, ref_ids)}
    profile["status"] = "proposed"
    save_profile(root, profile)
    return profile


def _seen_in(root: pathlib.Path, ref_ids: list[str], hexstr: str) -> list[str]:
    """The cited picture references that really contain this colour."""
    want = rgbof(hexstr)
    by_id = {r["id"]: r for r in refs_mod.load(root)["refs"]}
    found = []
    for rid in ref_ids:
        pic, _ = picture_of(by_id[rid], root)
        if pic is None:
            continue
        with Image.open(pic) as im:
            img = ImageOps.exif_transpose(im).convert("RGB")
        img.thumbnail((SAMPLE, SAMPLE))
        pixels = img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()
        hits = sum(1 for px in pixels if dist(px, want) < NEAR)
        if hits >= SEEN_MIN:
            found.append(rid)
    return found


def set_colour(root: pathlib.Path, role: str, hexstr: str, ref_ids: list[str]) -> dict:
    """Set a palette role the measurement missed, to a colour seen in a cited picture."""
    if role not in COLOUR_ROLES:
        raise AnalyzeError(f"Role must be one of: {', '.join(COLOUR_ROLES)}.")
    hexstr = (hexstr or "").strip().upper()
    if not re.fullmatch(r"#[0-9A-F]{6}", hexstr):
        raise AnalyzeError("Give the colour as a hex value like #D9452B.")
    if not ref_ids:
        raise AnalyzeError("Say which references this colour is in (--refs ref-a,ref-b).")
    profile = load_profile(root)
    if not profile:
        raise AnalyzeError("Measure the references first: design_profile.py analyze.")
    _check_refs(root, ref_ids)
    seen = _seen_in(root, ref_ids, hexstr)
    if not seen:
        raise AnalyzeError(f"{hexstr} isn't in the cited pictures (or covers too little of them to count). "
                           "Set only colours the references really use.")
    pal = profile.setdefault("palette", {})
    pal[role] = {"hex": hexstr, "refs": seen, "from": "analyst"}
    bg, ink, acc = (pal.get(k, {}).get("hex") for k in COLOUR_ROLES)
    c = dict(profile.get("contrast") or {})
    if bg and ink:
        v = contrast(rgbof(ink), rgbof(bg))
        c.update(ink_on_background=v, passes_aa=v >= 4.5)
    if bg and acc:
        c["accent_on_background"] = contrast(rgbof(acc), rgbof(bg))
    profile["contrast"] = c
    profile["status"] = "proposed"
    save_profile(root, profile)
    return profile


def match_font(category: str, weight: str = "regular") -> dict:
    if category not in FONT_CATALOGUE:
        raise AnalyzeError(f"Category must be one of: {', '.join(FONT_CATALOGUE)}.")
    entry = FONT_CATALOGUE[category]
    files = entry["bundled"]
    file = files.get(weight) or files.get("semibold" if weight == "bold" else "regular") or next(iter(files.values()))
    return {"category": category, "weight": weight, "family": entry["family"], "file": file,
            "italic": files.get("italic", ""), "alternatives": entry["alternatives"]}


def set_font(root: pathlib.Path, role: str, category: str, weight: str, ref_ids: list[str],
             own_file: str = "") -> dict:
    """Pick the type for a role: the owner's own font file, else the closest bundled open-licence font."""
    if role not in FONT_ROLES:
        raise AnalyzeError(f"Role must be one of: {', '.join(FONT_ROLES)}.")
    profile = load_profile(root)
    if not profile:
        raise AnalyzeError("Measure the references first: design_profile.py analyze.")
    if own_file:
        fonts = [r for r in refs_mod.load(root)["refs"] if r.get("font_file")]
        by_id = {r["id"]: r["font_file"] for r in fonts}
        own_file = by_id.get(own_file, own_file)  # a font reference id or its stored file name
        if own_file not in by_id.values():
            raise AnalyzeError(f"{own_file} isn't one of your font references. Add it: refs add --file FONT "
                               "--kind font --owner own.")
        font_ref = next(i for i, f in by_id.items() if f == own_file)
        ref_ids = list(dict.fromkeys(list(ref_ids) + [font_ref]))  # the font file is a source too
        pick = {"category": category, "weight": weight, "family": own_file.rsplit(".", 1)[0],
                "file": own_file, "own": True, "alternatives": []}
    else:
        pick = match_font(category, weight)
        pick["own"] = False
    pick["refs"] = _check_refs(root, ref_ids)
    profile.setdefault("type", {})[role] = pick
    profile["status"] = "proposed"
    save_profile(root, profile)
    return profile
