"""Core of the visual engine.

A Page is composed in four layers, bottom to top:
  1. backdrop: the brand's page dressing (style.background: soft colour fields,
     a grid, dots or a glow), never under-contrast for text;
  2. picture: an optional raster picture (from the image tool chosen at setup, or
     any file the owner supplies), cropped into a box; its provenance is logged.
     Pictures carry no words: every word on the page is drawn in layer 4;
  3. graphics: SVG markup (shapes, icons, illustrated scenes), rendered by CairoSVG
     so every curve is anti-aliased vector art;
  4. text: drawn with Pillow + FreeType/Raqm from the brand's font files, so kerning
     and the exact weights are kept.
All are drawn at SCALE x size and downsampled once, which keeps edges crisp.

Colours and fonts come from the owner's brand (see brand.py): the brand file the
setup wizard saved, or a neutral preset when there is none.

Every text call is logged in page.manifest so qa.py can run the glance test
(word counts, sizes, contrast, accent use, picture present, content rules).
"""
import math
import base64
import hashlib
import io
import os
import re

from PIL import Image, ImageDraw, ImageFont

# Shapes and pictures are drawn by resvg (needs nothing else) or CairoSVG (needs the
# system Cairo library); words are drawn by Pillow either way.
try:
    import resvg_py
except ImportError:
    resvg_py = None
try:
    import cairosvg
except (ImportError, OSError):  # OSError: CairoSVG is there but the Cairo library isn't
    cairosvg = None
if resvg_py is None and cairosvg is None:  # pragma: no cover
    raise SystemExit("Sealquill can't draw pictures yet. Run /setup install and say yes: it installs the "
                     "drawing libraries into your state folder, nothing system-wide.")


def svg_to_png(doc: str) -> bytes:
    """PNG bytes for an SVG document. SEALQUILL_RENDERER=cairo or resvg picks one when both are there."""
    want = os.environ.get("SEALQUILL_RENDERER", "")
    if cairosvg is not None and (want != "resvg" or resvg_py is None):
        return cairosvg.svg2png(bytestring=doc.encode("utf-8"))
    return bytes(resvg_py.svg_to_bytes(svg_string=doc, skip_system_fonts=True))

import pathlib

import brand as brand_mod

HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = 2

# ---------------------------------------------------------------- colour maths
def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexcol):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a, b, t):
    """Blend colour a toward b by t (0..1)."""
    ha, hb = a.lstrip("#"), b.lstrip("#")
    ca = [int(ha[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(hb[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ca, cb))


def readable(color, bg, need=4.5):
    """The colour itself, or moved toward black or white until it reads on bg."""
    if contrast(color, bg) >= need:
        return color
    target = "#000000" if luminance(bg) > 0.4 else "#FFFFFF"
    for i in range(1, 21):
        c = mix(color, target, i / 20)
        if contrast(c, bg) >= need:
            return c
    return target


# ---------------------------------------------------------------- tokens (from the brand)
BRAND = brand_mod.active()
_c = BRAND["colors"]
PAPER = _c["background"]
INK = _c["text"]
GRAPHITE = _c["muted"]
HAIR = _c["line"]
SIGNAL = _c["accent"]
SURFACE = _c["surface"]
SIGNAL_TEXT = readable(SIGNAL, PAPER)  # the accent, darkened if needed, for small text
# Illustration tints: fills for pictures only, never for text.
TINT_NAMES = ["clay", "sky", "sage", "sand", "stone"]
TINTS = dict(zip(TINT_NAMES, BRAND["tints"]))
DARK = {"PAPER": INK, "INK": PAPER, "GRAPHITE": mix(PAPER, INK, 0.35), "HAIR": mix(INK, PAPER, 0.25)}
AUTHOR = BRAND.get("author") or ""
HEADER = BRAND.get("header") or ""
STAMP = list(BRAND.get("stamp") or ["REVIEWED"])
STYLE = {"background": "solid", "panels": "outline", **(BRAND.get("style") or {})}
DARK_BRAND = luminance(PAPER) < 0.2

FONT_FILES = {
    "display": BRAND["fonts"]["display"],
    "display_i": BRAND["fonts"]["display_italic"],
    "mono": BRAND["fonts"]["mono"],
    "sans": BRAND["fonts"]["sans"],
    "sans_m": BRAND["fonts"]["sans_medium"],
    "sans_sb": BRAND["fonts"]["sans_semibold"],
}


def font_path(name):
    """The font file from the brand's fonts_dir or the bundled fonts; never a silent fallback."""
    return str(brand_mod.find_font(BRAND, name))


_font_cache = {}


def font(role, size):
    key = (role, int(round(size * SCALE)))
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(font_path(FONT_FILES[role]), key[1])
    return _font_cache[key]


# ---------------------------------------------------------------- page
class Page:
    def __init__(self, w=1080, h=1350, dark=False, bg=None, name="page"):
        self.w, self.h, self.name = w, h, name
        self.c = {"PAPER": PAPER, "INK": INK, "GRAPHITE": GRAPHITE, "HAIR": HAIR, "SIGNAL": SIGNAL}
        # "dark" asks for the dark version of the page. A dark brand's page already
        # is that version; swapping it would put a light page under scenes drawn
        # for a dark one.
        if dark and not DARK_BRAND:
            self.c.update(DARK)
        self.bg = bg or self.c["PAPER"]
        self.svg = []
        self.under = []      # backdrop layer
        self.pics = []       # picture layer
        self.text_ops = []
        self._ids = 0
        self.manifest = {"name": name, "w": w, "h": h, "bg": self.bg, "texts": [],
                         "signal_uses": 0, "pictures": 0, "kind": None,
                         "backdrop": STYLE["background"], "picture_layer": []}
        backdrop(self, STYLE["background"])

    def uid(self, stem="g"):
        self._ids += 1
        return f"{stem}{self._ids}"

    # ---- picture layer
    def picture(self, file, x, y, w, h, fit="cover", radius=24, provenance=None, scrim=0.0):
        """Place a raster picture in a box, cropped (cover) or letterboxed (contain).

        The picture is embedded in the page, so the PNG and PDF carry it; its file name,
        SHA-256 and provenance go into the manifest for the review pack."""
        path = pathlib.Path(file)
        if not path.is_file():
            raise PictureError(f"Picture file {file} not found.")
        try:
            raw = path.read_bytes()
            img = Image.open(io.BytesIO(raw))
            img.load()
        except (OSError, ValueError) as exc:
            raise PictureError(f"Picture file {file} can't be read as an image: {exc}")
        img = img.convert("RGBA")
        bw, bh = int(round(w * SCALE)), int(round(h * SCALE))
        if fit == "contain":
            img.thumbnail((bw, bh), Image.LANCZOS)
        else:
            ratio = max(bw / img.width, bh / img.height)
            img = img.resize((max(bw, round(img.width * ratio)), max(bh, round(img.height * ratio))), Image.LANCZOS)
            left, top = (img.width - bw) // 2, (img.height - bh) // 2
            img = img.crop((left, top, left + bw, top + bh))
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        data = base64.b64encode(buf.getvalue()).decode("ascii")
        iw, ih = img.width / SCALE, img.height / SCALE
        ix, iy = x + (w - iw) / 2, y + (h - ih) / 2
        clip = self.uid("clip")
        self.pics.append(f'<defs><clipPath id="{clip}"><rect x="{x}" y="{y}" width="{w}" height="{h}" '
                         f'rx="{radius}"/></clipPath></defs>'
                         f'<image x="{ix:.1f}" y="{iy:.1f}" width="{iw:.1f}" height="{ih:.1f}" '
                         f'clip-path="url(#{clip})" preserveAspectRatio="none" '
                         f'href="data:image/png;base64,{data}"/>')
        if scrim:
            self.pics.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{self.bg}" '
                             f'fill-opacity="{scrim}"/>')
        self.manifest["pictures"] += 1
        self.manifest["picture_layer"].append({
            "file": path.name, "sha256": hashlib.sha256(raw).hexdigest(),
            "box": [round(x), round(y), round(w), round(h)], "fit": fit,
            "provenance": provenance or {"source": "owner file"}})

    # ---- graphics layer
    def add(self, markup, picture=False, signal=False):
        self.svg.append(markup)
        if picture:
            self.manifest["pictures"] += 1
        if signal:
            self.manifest["signal_uses"] += 1

    def rect(self, x, y, w, h, fill="none", stroke=None, sw=2, r=0, dash=None):
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"{s}{d}/>')

    def line(self, x1, y1, x2, y2, stroke=None, sw=2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke or self.c["INK"]}" '
                 f'stroke-width="{sw}" stroke-linecap="round"{d}/>')

    def place(self, inner, x, y, w, h, vb, picture=True, signal=False):
        """Place an SVG fragment drawn in viewBox vb=(vw, vh) into a box."""
        vw, vh = vb
        self.add(f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="0 0 {vw} {vh}" '
                 f'overflow="visible">{inner}</svg>', picture=picture, signal=signal)

    # ---- text layer
    def text(self, x, y, txt, role="sans", size=28, color=None, kind="body", anchor="la",
             tracking=0.0, upper=False, signal=False):
        """Single line. anchor: la (left top), ra (right top), ma (centre top)."""
        color = color or self.c["INK"]
        if upper:
            txt = txt.upper()
        f = font(role, size)
        width = self._width(txt, f, tracking)
        if anchor == "ra":
            x -= width
        elif anchor == "ma":
            x -= width / 2
        self.text_ops.append(("line", x, y, txt, role, size, color, tracking))
        self._log(txt, role, size, color, kind, signal)
        if signal:
            self.manifest["signal_uses"] += 1
        return width

    def para(self, x, y, txt, maxw, role="sans", size=28, color=None, kind="body", leading=1.35,
             align="left", italic_role=None, signal_words=False):
        """Wrapped paragraph. *phrase* switches to italic_role (serif headlines).
        Returns the height used."""
        color = color or self.c["INK"]
        lines = self.wrap(txt, maxw, role, size, italic_role)
        lh = size * leading
        for i, ln in enumerate(lines):
            lw = sum(self._width(w, font(r, size)) for w, r in ln) + font(role, size).getlength(" ") / SCALE * (len(ln) - 1)
            lx = x if align == "left" else (x + (maxw - lw) / 2 if align == "center" else x + maxw - lw)
            self.text_ops.append(("rich", lx, y + i * lh, ln, size, color, role))
        plain = txt.replace("*", "")
        self._log(plain, role, size, color, kind, False, lines=len(lines))
        return len(lines) * lh

    def wrap(self, txt, maxw, role, size, italic_role=None):
        words, italic = [], False
        for tok in txt.split():
            start = tok.startswith("*")
            if start:
                italic = True
            r = italic_role if (italic and italic_role) else role
            clean = tok.replace("*", "")
            if tok.endswith("*") or (start and tok.count("*") == 2):
                words.append((clean, r))
                italic = False
            else:
                words.append((clean, r))
        lines, cur, curw = [], [], 0.0
        space = font(role, size).getlength(" ") / SCALE
        for w, r in words:
            ww = self._width(w, font(r, size))
            add = ww if not cur else ww + space
            if cur and curw + add > maxw:
                lines.append(cur)
                cur, curw = [(w, r)], ww
            else:
                cur.append((w, r))
                curw += add
        if cur:
            lines.append(cur)
        # avoid a single orphan word on the last line
        if len(lines) > 1 and len(lines[-1]) == 1 and len(lines[-2]) > 2:
            lines[-1].insert(0, lines[-2].pop())
        return lines

    def measure_para(self, txt, maxw, role="sans", size=28, leading=1.35, italic_role=None):
        return len(self.wrap(txt, maxw, role, size, italic_role)) * size * leading

    @staticmethod
    def _width(txt, f, tracking=0.0):
        if not tracking:
            return f.getlength(txt) / SCALE
        return sum(f.getlength(ch) / SCALE + tracking for ch in txt) - tracking

    def _log(self, txt, role, size, color, kind, signal, lines=1):
        self.manifest["texts"].append({
            "text": txt, "role": role, "font": FONT_FILES.get(role, role), "size": size,
            "color": color, "kind": kind, "words": len(re.findall(r"[A-Za-z0-9'’-]+", txt)), "lines": lines,
            "contrast": round(contrast(color, self.bg), 2), "signal": signal,
        })

    # ---- output
    def render_backdrop(self):
        """The page with its backdrop only: no picture, graphics or words (motion loops start here)."""
        return self.render(backdrop_only=True)

    def render(self, backdrop_only=False):
        S = SCALE
        body = "".join(self.under) + ("" if backdrop_only else "".join(self.pics) + "".join(self.svg))
        doc = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="{self.w * S}" height="{self.h * S}" '
               f'viewBox="0 0 {self.w} {self.h}"><rect width="100%" height="100%" fill="{self.bg}"/>{body}</svg>')
        png = svg_to_png(doc)
        img = Image.open(io.BytesIO(png)).convert("RGB")
        d = ImageDraw.Draw(img)
        for op in ([] if backdrop_only else self.text_ops):
            if op[0] == "line":
                _, x, y, txt, role, size, color, tracking = op
                f = font(role, size)
                if tracking:
                    cx = x * S
                    for ch in txt:
                        d.text((cx, y * S), ch, font=f, fill=color)
                        cx += f.getlength(ch) + tracking * S
                else:
                    d.text((x * S, y * S), txt, font=f, fill=color)
            else:
                _, x, y, words, size, color, base_role = op
                cx = x * S
                space = font(base_role, size).getlength(" ")
                for w, r in words:
                    f = font(r, size)
                    d.text((cx, y * S), w, font=f, fill=color)
                    cx += f.getlength(w) + space
        return img.resize((self.w, self.h), Image.LANCZOS)


class SpecError(SystemExit):
    """A page spec asks for something the engine can't draw (render exits 2)."""


class PictureError(SpecError):
    """A picture file the owner (or the image tool) gave can't be used."""


# ---------------------------------------------------------------- backdrop layer
def _glow(p, cx, cy, r, color, opacity):
    gid = p.uid("glow")
    p.under.append(f'<defs><radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="{r}" gradientUnits="userSpaceOnUse">'
                   f'<stop offset="0" stop-color="{color}" stop-opacity="{opacity}"/>'
                   f'<stop offset="0.6" stop-color="{color}" stop-opacity="{opacity * 0.45:.3f}"/>'
                   f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient></defs>'
                   f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#{gid})"/>')


def backdrop(p, kind):
    """Dress the page. Fields sit in the corners away from the top-left, so running
    headers stay on the plain page colour, and stay soft enough that text contrast
    against the page colour still holds."""
    w, h = p.w, p.h
    t = BRAND["tints"]
    dark = luminance(p.bg) < 0.2
    if kind == "solid":
        return
    if kind in ("wash", "dots"):
        _glow(p, w * 1.02, h * 0.18, w * 0.62, t[1], 0.85 if not dark else 0.5)
        _glow(p, -w * 0.05, h * 0.96, w * 0.66, t[0], 0.75 if not dark else 0.45)
    if kind == "dots":
        pid = p.uid("dots")
        dot = mix(p.bg, p.c["INK"], 0.16)
        p.under.append(f'<defs><pattern id="{pid}" x="0" y="0" width="36" height="36" patternUnits="userSpaceOnUse">'
                       f'<circle cx="18" cy="18" r="1.8" fill="{dot}"/></pattern></defs>'
                       f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#{pid})"/>')
    if kind in ("grid", "glow"):
        col = mix(p.bg, p.c["INK"], 0.07 if not dark else 0.09)
        lines = "".join(f'<path d="M{x} 0V{h}"/>' for x in range(27, w, 54))
        lines += "".join(f'<path d="M0 {y}H{w}"/>' for y in range(27, h, 54))
        p.under.append(f'<g stroke="{col}" stroke-width="1">{lines}</g>')
    if kind == "grid":
        _glow(p, w * 0.98, h * 0.12, w * 0.55, t[1], 0.8)
    if kind == "glow":
        _glow(p, w * 0.95, h * 0.16, w * 0.62, SIGNAL, 0.22 if dark else 0.12)
        _glow(p, w * 0.02, h * 0.92, w * 0.7, t[1], 0.55 if dark else 0.6)


def panel(p, x, y, w, h, fill=None, r=22, opacity=None):
    """A card behind a picture or a group of icons, dressed by style.panels."""
    fill = fill or SURFACE
    kind = STYLE["panels"]
    ink = p.c["INK"]
    if kind == "bold":
        p.add(f'<rect x="{x + 10}" y="{y + 10}" width="{w}" height="{h}" rx="{r}" fill="{ink}"/>'
              f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{ink}" stroke-width="3"/>')
    elif kind == "soft":
        shadow = mix(p.bg, "#000000", 0.35 if luminance(p.bg) < 0.2 else 0.07)
        op = 0.85 if opacity is None else opacity
        p.add(f'<rect x="{x}" y="{y + 12}" width="{w}" height="{h}" rx="{r}" fill="{shadow}" fill-opacity="0.8"/>'
              f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" fill-opacity="{op}"/>')
    else:
        op = 0.5 if opacity is None else opacity
        p.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" fill-opacity="{op}"/>')


# ---------------------------------------------------------------- shared furniture
M = 88  # outer margin on a 1080 canvas


def chrome(p, left=None, right="", footer_left=None, footer_right="", page_no=None):
    """Running header and footer strip that makes every asset read as one series."""
    c = p.c
    left = HEADER if left is None else left
    footer_left = AUTHOR if footer_left is None else footer_left
    if left:
        p.text(M, 64, left, "mono", 20, c["INK"], kind="meta", tracking=3)
    if right:
        p.text(p.w - M, 64, right, "mono", 20, c["GRAPHITE"], kind="meta", anchor="ra", tracking=3)
    p.line(M, 100, p.w - M, 100, c["INK"], 2)
    p.line(M, p.h - 96, p.w - M, p.h - 96, c["INK"], 2)
    if footer_left:
        p.text(M, p.h - 76, footer_left, "mono", 20, c["INK"], kind="meta", tracking=3)
    # page_no is accepted but not drawn: carousel pages show position with progress dots,
    # which keeps pages clean whichever rule switches the owner has on.
    fr = footer_right
    if fr:
        p.text(p.w - M, p.h - 76, fr, "mono", 20, c["GRAPHITE"], kind="meta", anchor="ra", tracking=3)


def stamp(p, cx, cy, r=86, line1=None, line2=None, rot=-12):
    """Review seal in the accent colour. Counts as the page's one accent element."""
    if line1 is None:
        line1 = STAMP[0]
        line2 = STAMP[1] if len(STAMP) > 1 else ""
    line2 = line2 or ""
    # A word that can't split (like REVIEWED) widens the seal instead of spilling past its ring.
    words = [line1.strip(), line2.strip()] if line2 else line1.strip().split(" ")
    longest_word = max((len(wd) for wd in words), default=0)
    r = max(r, math.ceil(longest_word * 0.72 * 20 / 1.45) + 2)
    p.add(f'<g transform="rotate({rot} {cx} {cy})">'
          f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{p.bg}" stroke="{SIGNAL}" stroke-width="{max(3, r / 17):.1f}"/>'
          f'<circle cx="{cx}" cy="{cy}" r="{r * 0.86:.1f}" fill="none" stroke="{SIGNAL}" stroke-width="2"/>'
          f'</g>', signal=True)
    size = max(20, round(r * 0.27))
    room = r * 1.45  # usable width inside the inner ring
    per_char = 0.72  # mono advance plus tracking, as a share of the font size
    if not line2 and " " in line1.strip() and len(line1) * per_char * size > room:
        line1, line2 = line1.strip().split(" ", 1)  # two short lines read better than one tiny one
    longest = max(len(line1), len(line2))
    if longest:
        size = max(20, min(size, int(room / (longest * per_char))))  # 20 px is the smallest readable size
    col = readable(SIGNAL, p.manifest["bg"])
    if line2:
        p.text(cx, cy - size * 1.2, line1, "mono", size, col, kind="meta", anchor="ma", tracking=size * 0.12)
        p.text(cx, cy + size * 0.1, line2, "mono", size, col, kind="meta", anchor="ma", tracking=size * 0.12)
    else:
        p.text(cx, cy - size * 0.55, line1, "mono", size, col, kind="meta", anchor="ma", tracking=size * 0.12)
