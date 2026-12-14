"""Turn a style profile into a brand kit proposal and a one-page brand guide.

    propose(root)  reads <state>/brand/style-profile.json and the current brand,
                   writes <state>/brand/guide/: brand.json (the proposed kit),
                   templates.json (layout templates), sample.png (a sample
                   visual in the proposed kit), brand-guide.png and .pdf, and
                   guide.json (its id, a hash of the proposal, the copy check).

Nothing here changes <state>/brand.json. The owner approves the guide by typing
`approve brand <id>`; the approval hook then applies it (workflow-core/scripts/brand_kit.py).

Layout templates follow the copy rule: a layout from the owner's own reference
is kept exactly; one from a third-party reference keeps its structure (columns,
alignment) but gets new spacing, and takes the owner's type, colour and art.
Each third-party template is drawn and compared with its source; one that is
still too close blocks the guide. Needs Pillow.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

import analyze
import brand as brand_mod
import refs as refs_mod
import similarity

HERE = pathlib.Path(__file__).resolve().parent
AA = 4.5
PAGE = (1240, 1754)    # the guide page, A4 proportions
SAMPLE_SPEC = {"slug": "sample", "pages": [{
    "layout": "metaphor", "kicker": "Brand guide", "headline": "Your look, *at a glance*",
    "scene": {"type": "inspect", "flaw_label": "The one detail to check"},
    "takeaway": "Every visual uses these colours and fonts."}]}


class KitError(SystemExit):
    """A problem the owner can fix; the message says what."""


def paths(root: pathlib.Path) -> dict:
    base = refs_mod.paths(root)["base"] / "guide"
    return {"dir": base, "brand": base / "brand.json", "templates": base / "templates.json",
            "sample": base / "sample.png", "png": base / "brand-guide.png", "pdf": base / "brand-guide.pdf",
            "guide": base / "guide.json"}


def digest(root: pathlib.Path) -> str:
    """Hash of what the owner approves: the proposed kit and the templates."""
    p = paths(root)
    h = hashlib.sha256()
    for key in ("brand", "templates"):
        h.update(p[key].read_bytes() if p[key].is_file() else b"")
    return h.hexdigest()


# ---------- the kit ----------

def _mix(a: str, b: str, t: float) -> str:
    ra, rb = analyze.rgbof(a), analyze.rgbof(b)
    return analyze.hexof(tuple(round(x + (y - x) * t) for x, y in zip(ra, rb)))


def current_brand(root: pathlib.Path) -> dict:
    path = root / "brand.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise KitError(f"{path} isn't valid JSON: {exc}")
    return data if isinstance(data, dict) else {}


def build_kit(root: pathlib.Path, profile: dict) -> tuple[dict, list[str]]:
    """The proposed brand.json and notes on anything changed to make it work."""
    cur = current_brand(root)
    base = brand_mod.merge(brand_mod.V2_DEFAULTS, brand_mod.load_preset(cur.get("preset") or brand_mod.DEFAULT_PRESET))
    base = brand_mod.merge(base, cur)
    colors = dict(base["colors"])
    pal = profile.get("palette", {})
    notes = []
    bg = pal.get("background", {}).get("hex", colors["background"])
    ink = pal.get("ink", {}).get("hex", colors["text"])
    if analyze.contrast(analyze.rgbof(ink), analyze.rgbof(bg)) < AA:
        dark_page = analyze.luminance(analyze.rgbof(bg)) < 0.2
        fixed = "#F5F5F5" if dark_page else "#111111"
        notes.append(f"Text colour {ink} was too faint on {bg}, so the kit uses {fixed} for text.")
        ink = fixed
    accent = pal.get("accent", {}).get("hex", colors["accent"])
    colors.update(background=bg, text=ink, accent=accent, muted=_mix(ink, bg, 0.35),
                  line=_mix(ink, bg, 0.8), surface=_mix(bg, ink, 0.04))
    if analyze.contrast(analyze.rgbof(colors["muted"]), analyze.rgbof(bg)) < AA:
        colors["muted"] = _mix(ink, bg, 0.2)
    tints = [_mix(accent, bg, 0.82)] + [_mix(s["hex"], bg, 0.75) for s in pal.get("support", [])][:3]
    while len(tints) < 5:
        tints.append(_mix(bg, ink, 0.05 * len(tints)))
    fonts = dict(base["fonts"])
    types = profile.get("type") or {}
    if "display" in types:
        d = types["display"]
        fonts["display"] = d["file"]
        fonts["display_italic"] = d.get("italic") or d["file"]
    if "body" in types:
        b = types["body"]
        if b.get("own") or b["category"] in ("serif", "slab", "mono", "heavy"):
            fonts.update(sans=b["file"], sans_medium=b["file"], sans_semibold=b["file"])
        else:
            fonts.update(sans="Inter-Regular.otf", sans_medium="Inter-Medium.otf", sans_semibold="Inter-SemiBold.otf")
    if "mono" in types:
        fonts["mono"] = types["mono"]["file"]
    kit = {k: v for k, v in cur.items() if k not in ("source",)}
    kit.update(preset=cur.get("preset") or brand_mod.DEFAULT_PRESET, version=2, colors=colors, tints=tints[:5],
               fonts=fonts)
    logos = [r["id"] for r in refs_mod.load(root)["refs"] if r["kind"] == "logo" and r["owner"] == "own"]
    if logos:
        kit["logo"] = logos[0]
    note = profile.get("notes") or {}
    if note.get("image_style"):
        kit["image_style"] = note["image_style"]["text"][:brand_mod.IMAGE_STYLE_MAX]
    if note.get("layout_notes"):
        kit["look"] = note["layout_notes"]["text"]
    bad = brand_mod.problems(brand_mod.merge(base, kit))
    if bad:
        raise KitError("The proposed kit can't be used: " + "; ".join(bad))
    return kit, notes


def _adapt(m: float) -> float:
    """New spacing for a third-party layout: clearly different, still sensible."""
    out = m * 1.5 + 0.03 if m < 0.12 else m * 0.6
    return round(min(0.25, max(0.05, out)), 3)


def build_templates(profile: dict) -> list[dict]:
    out = []
    for lay in profile.get("layouts", []):
        margins = lay.get("margins") or {}
        t = {"ref": lay["ref"], "use": lay["use"], "columns": lay.get("columns", 1),
             "alignment": lay.get("alignment", "left")}
        if lay["use"] == "exact":
            t["margins"] = margins
        else:
            t["margins"] = {k: _adapt(v) for k, v in margins.items()}
            t["changed"] = ["spacing", "type", "colour", "art"]
        out.append(t)
    return out


def draw_template(t: dict, kit: dict, size=(1080, 1350)) -> Image.Image:
    """A schematic of a template in the kit's colours, for the copy check."""
    c = kit["colors"]
    img = Image.new("RGB", size, c["background"])
    d = ImageDraw.Draw(img)
    w, h = size
    m = t.get("margins") or {}
    x0, x1 = int(w * m.get("left", 0.08)), int(w * (1 - m.get("right", 0.08)))
    y0, y1 = int(h * m.get("top", 0.08)), int(h * (1 - m.get("bottom", 0.08)))
    cols = max(1, int(t.get("columns", 1)))
    k = w / 1080                      # sizes below are for a 1080-wide page
    gap = int(w * 0.05)
    cw = (x1 - x0 - gap * (cols - 1)) // cols
    pic = int((y1 - y0) * 0.38)
    for ci in range(cols):
        cx = x0 + ci * (cw + gap)
        y = y0
        d.rectangle([cx, y, cx + int(cw * 0.85), y + max(2, int(70 * k))], fill=c["text"])
        y += max(4, int(120 * k))
        d.rectangle([cx, y, cx + cw, y + pic], fill=kit["tints"][0])
        y += pic + max(3, int(50 * k))
        row = 0
        while y < y1 - max(2, int(30 * k)) - max(3, int(60 * k)):
            lw = int(cw * (0.9 if row % 2 else 0.7))
            lx = cx + (cw - lw) // 2 if t.get("alignment") == "centered" else (cx + cw - lw if t.get("alignment") == "right" else cx)
            d.rectangle([lx, y, lx + lw, y + max(1, int(16 * k))], fill=c["muted"])
            y += max(3, int(44 * k))
            row += 1
        d.rectangle([cx, y1 - max(3, int(60 * k)), cx + int(cw * 0.4), y1], fill=c["accent"])
    return img


# ---------- the guide page ----------

def _font_path(root: pathlib.Path, kit: dict, name: str) -> pathlib.Path:
    for d in ([pathlib.Path(kit["fonts_dir"]).expanduser()] if kit.get("fonts_dir") else []) + \
             [refs_mod.paths(root)["base"] / "fonts", brand_mod.FONTS_DIR]:
        if (d / name).is_file():
            return d / name
    raise KitError(f"Font {name} isn't in your fonts folder, your font references or the bundled fonts.")


def render_sample(root: pathlib.Path, brand_file: pathlib.Path, out_dir: pathlib.Path) -> pathlib.Path:
    spec = out_dir / "sample-spec.json"
    spec.write_text(json.dumps(SAMPLE_SPEC), encoding="utf-8")
    env = {**os.environ, "LINKEDIN_STATE_DIR": str(root)}
    done = subprocess.run([sys.executable, "-I", str(HERE / "render.py"), str(spec), str(out_dir),
                           "--brand", str(brand_file), "--state", str(root)],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=300)
    spec.unlink()
    for extra in ("sample-sheet.png", "sample-qa.json"):
        (out_dir / extra).unlink(missing_ok=True)
    if done.returncode == 2 or not (out_dir / "sample.png").is_file():
        raise KitError("The sample visual didn't render: " + (done.stderr or done.stdout).strip())
    return out_dir / "sample.png"


def render_guide(root: pathlib.Path, kit: dict, profile: dict, guide_id: str, sample: pathlib.Path,
                 owner: str = "", templates: list | None = None) -> Image.Image:
    templates = templates or []
    full = brand_mod.merge(brand_mod.merge(brand_mod.V2_DEFAULTS,
                                           brand_mod.load_preset(kit.get("preset") or brand_mod.DEFAULT_PRESET)), kit)
    c, f = full["colors"], full["fonts"]

    def font(key, size):
        return ImageFont.truetype(str(_font_path(root, full, f[key])), size)

    img = Image.new("RGB", PAGE, c["background"])
    d = ImageDraw.Draw(img)
    W, H = PAGE
    M = 80
    d.text((M, 70), "BRAND GUIDE", font=font("mono", 22), fill=c["muted"])
    d.text((M, 104), (owner + " brand") if owner else "Your brand", font=font("display", 64), fill=c["text"])
    d.line([(M, 196), (W - M, 196)], fill=c["line"], width=2)

    # colour
    y = 226
    d.text((M, y), "COLOUR", font=font("mono", 20), fill=c["muted"])
    y += 40
    sw = (W - 2 * M - 3 * 24) // 4
    for i, (role, key) in enumerate((("Page", "background"), ("Text", "text"), ("Accent", "accent"), ("Muted", "muted"))):
        x = M + i * (sw + 24)
        d.rectangle([x, y, x + sw, y + 110], fill=c[key], outline=c["line"], width=2)
        d.text((x, y + 122), role, font=font("sans_semibold", 24), fill=c["text"])
        d.text((x, y + 154), c[key], font=font("mono", 20), fill=c["muted"])
    y += 198
    tw = (W - 2 * M - 4 * 16) // 5
    for i, t in enumerate(full["tints"]):
        x = M + i * (tw + 16)
        d.rectangle([x, y, x + tw, y + 44], fill=t, outline=c["line"], width=1)
    y += 60
    ratio = analyze.contrast(analyze.rgbof(c["text"]), analyze.rgbof(c["background"]))
    d.text((M, y), f"Text on page {ratio}:1, {'passes' if ratio >= AA else 'fails'} the 4.5:1 reading minimum. "
                   "Use the accent on one element per visual.", font=font("sans", 22), fill=c["muted"])

    # type
    y += 60
    d.text((M, y), "TYPE", font=font("mono", 20), fill=c["muted"])
    y += 36
    d.text((M, y), "Headlines look like this", font=font("display", 52), fill=c["text"])
    d.text((M, y + 66), f["display"], font=font("mono", 18), fill=c["muted"])
    d.text((M, y + 104), "Body text is set like this, for labels and short notes.", font=font("sans", 28), fill=c["text"])
    d.text((M, y + 146), f["sans"], font=font("mono", 18), fill=c["muted"])
    d.text((M, y + 184), "LABELS AND TAGS USE THE MONO FONT", font=font("mono", 22), fill=c["text"])

    # logo and pictures, side by side
    y += 250
    half = (W - 2 * M - 40) // 2
    d.text((M, y), "LOGO", font=font("mono", 20), fill=c["muted"])
    d.text((M + half + 40, y), "PICTURES AND LAYOUT", font=font("mono", 20), fill=c["muted"])
    y += 36
    logo = None
    if full.get("logo"):
        try:
            logo = refs_mod.usable_logo(full["logo"], root)
        except refs_mod.RefError:
            logo = None
    box = 150
    for i, page in enumerate((c["background"], c["text"])):
        x = M + i * (box + 30)
        d.rectangle([x, y, x + box, y + box], fill=page, outline=c["line"], width=2)
        if logo and pathlib.Path(logo).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            with Image.open(logo) as lg:
                lg = lg.convert("RGBA")
                lg.thumbnail((box - 50, box - 50))
                img.paste(lg, (x + (box - lg.width) // 2, y + (box - lg.height) // 2), lg)
    if not logo:
        d.text((M, y + box + 12), "No logo added. Add one with refs add --kind logo.", font=font("sans", 20), fill=c["muted"])
    else:
        d.text((M, y + box + 12), "Keep clear space around it, on light and dark pages.", font=font("sans", 20), fill=c["muted"])
    notes = profile.get("notes") or {}
    lines = []
    for key, label in (("image_style", "Pictures"), ("icon_style", "Icons"), ("layout_notes", "Layout")):
        if notes.get(key):
            lines.append(f"{label}: {notes[key]['text']}")
    grid = profile.get("grid")
    if grid:
        cols = "a single column" if grid["columns"] == 1 else f"{grid['columns']} columns"
        lines.append(f"Grid: {grid['alignment']} aligned, {cols}.")
    ty = _fit_wrap(d, M + half + 40, y, half, lines or ["No picture notes yet."],
                   lambda size: font("sans", size), c["text"], y + box + 60)
    tx = M + half + 40
    for t in templates[:3]:
        th = draw_template(t, full, (96, 120))
        if ty + 120 + 28 > y + box + 60:
            break
        img.paste(th, (tx, ty))
        d.rectangle([tx, ty, tx + 96, ty + 120], outline=c["line"], width=1)
        d.text((tx, ty + 126), "exact" if t["use"] == "exact" else "adapted", font=font("mono", 16), fill=c["muted"])
        tx += 120

    # sample visual and motion frame
    y += box + 70
    d.text((M, y), "SAMPLE VISUAL", font=font("mono", 20), fill=c["muted"])
    d.text((M + half + 40, y), "MOTION", font=font("mono", 20), fill=c["muted"])
    y += 36
    with Image.open(sample) as sm:
        sm = sm.convert("RGB")
        sm.thumbnail((half, H - y - 130))
        img.paste(sm, (M, y))
        d.rectangle([M, y, M + sm.width, y + sm.height], outline=c["line"], width=2)
        frame = sm.copy()
        fw = (half - 2 * 16) // 3
        frame.thumbnail((fw, half))
        fx = M + half + 40
        for i, share in enumerate((0.38, 0.72, 1.0)):
            step = frame.copy()
            cut = int(step.height * share)
            if cut < step.height:
                ImageDraw.Draw(step).rectangle([0, cut, step.width, step.height], fill=c["background"])
            img.paste(step, (fx, y))
            d.rectangle([fx, y, fx + step.width, y + step.height], outline=c["line"], width=1)
            fx += fw + 16
        pace = full.get("motion", {}).get("pace", "steady")
        _wrap(d, M + half + 40, y + frame.height + 16, half,
              [f"Pace: {pace}. Elements enter in reading order: headline, picture, then the line that "
               "closes it. The last frame is the poster that shows before a loop plays."],
              font("sans", 20), c["muted"], 28)

    d.line([(M, H - 90), (W - M, H - 90)], fill=c["line"], width=2)
    d.text((M, H - 70), f"GUIDE {guide_id}", font=font("mono", 20), fill=c["text"])
    msg = f"To use it, type: approve brand {guide_id}"
    mf = font("mono", 20)
    d.text((W - M - d.textlength(msg, font=mf), H - 70), msg, font=mf, fill=c["accent"])
    return img


def _layout(d, width, paragraphs, fnt):
    """Break paragraphs into lines that fit width; None marks a paragraph gap."""
    out = []
    for para in paragraphs:
        line = ""
        for word in para.split():
            test = (line + " " + word).strip()
            if d.textlength(test, font=fnt) > width and line:
                out.append(line)
                line = word
            else:
                line = test
        if line:
            out.append(line)
        out.append(None)
    return out


def _wrap(d, x, y, width, paragraphs, fnt, fill, lead, bottom=None):
    """Draw wrapped text. With bottom, stop before it and end with an ellipsis."""
    lines = _layout(d, width, paragraphs, fnt)
    for i, line in enumerate(lines):
        if line is None:
            y += 8
            continue
        if bottom is not None and y + lead > bottom:
            break
        last = bottom is not None and y + 2 * lead > bottom and any(l for l in lines[i + 1:])
        if last:
            while line and d.textlength(line + " \u2026", font=fnt) > width:
                line = line.rsplit(" ", 1)[0] if " " in line else line[:-1]
            line = line.rstrip(" ,.;:") + " \u2026"
        d.text((x, y), line, font=fnt, fill=fill)
        y += lead
        if last:
            break
    return y


def _fit_wrap(d, x, y, width, paragraphs, make_font, fill, bottom, sizes=(22, 20, 18)):
    """Wrap at the largest size that fits above bottom; cut the smallest with an ellipsis."""
    for size in sizes:
        fnt = make_font(size)
        lead = size + 8
        need = sum(lead if l is not None else 8 for l in _layout(d, width, paragraphs, fnt))
        if y + need <= bottom:
            return _wrap(d, x, y, width, paragraphs, fnt, fill, lead)
    size = sizes[-1]
    return _wrap(d, x, y, width, paragraphs, make_font(size), fill, size + 8, bottom=bottom)


# ---------- propose ----------

def propose(root: pathlib.Path, owner: str = "", profile_sha: str = "") -> dict:
    profile = analyze.load_profile(root)
    if not profile:
        raise KitError("No style profile yet. Run the design analyst first: design_profile.py analyze.")
    kit, notes = build_kit(root, profile)
    templates = build_templates(profile)
    p = paths(root)
    p["dir"].mkdir(parents=True, exist_ok=True)
    for old in ("png", "pdf", "sample", "guide"):
        p[old].unlink(missing_ok=True)
    p["brand"].write_text(json.dumps(kit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p["templates"].write_text(json.dumps(templates, indent=2) + "\n", encoding="utf-8")
    full = brand_mod.merge(brand_mod.merge(brand_mod.V2_DEFAULTS, brand_mod.load_preset(kit["preset"])), kit)
    checks, blocked = [], []
    sources = dict(similarity.third_party_pictures(root))
    for t in templates:
        if t["use"] != "adapt" or t["ref"] not in sources:
            continue
        r = similarity.score(draw_template(t, full), sources[t["ref"]])
        checks.append({"what": f"template from {t['ref']}", "ref": t["ref"], **r})
        if r["too_close"]:
            blocked.append(f"the template adapted from {t['ref']} is still too close to it ({r['score']})")
    sample = render_sample(root, p["brand"], p["dir"])
    for r in similarity.check(sample, root):
        checks.append({"what": "sample visual", **r})
        if r["too_close"]:
            blocked.append(f"the sample visual is too close to {r['ref']} ({r['score']})")
    sha = digest(root)
    guide_id = sha[:10]
    guide = render_guide(root, kit, profile, guide_id, sample, owner, templates)
    guide.save(p["png"], optimize=True)
    guide.save(p["pdf"], resolution=150)
    record = {"id": guide_id, "sha": sha, "created": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "profile_sha": profile_sha, "notes": notes, "copy_check": checks, "blocked": blocked, "limit": similarity.LIMIT}
    p["guide"].write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record
