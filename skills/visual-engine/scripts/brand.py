"""The owner's brand for every visual: colours, fonts and a few labels.

Where it comes from, first match wins:
  1. LINKEDIN_BRAND_FILE, a path to a brand JSON file;
  2. <state>/brand.json, written by the setup wizard's brand step
     (<state> is LINKEDIN_STATE_DIR, else ./linkedin-state);
  3. a preset from ../presets/, named by LINKEDIN_BRAND_PRESET, else "clean".

A brand file names a preset and overrides any part of it:

  {"preset": "clean",
   "colors": {"background": "#FFFFFF", "text": "#111827", "muted": "#4B5563",
              "line": "#D1D5DB", "accent": "#2563EB", "surface": "#F9FAFB"},
   "tints": ["#DBEAFE", "#E0E7FF", "#DCFCE7", "#FEF3C7", "#F3F4F6"],
   "fonts": {"display": "Inter-SemiBold.otf", "display_italic": "Inter-Medium.otf",
             "mono": "IBMPlexMono-Medium.ttf", "sans": "Inter-Regular.otf",
             "sans_medium": "Inter-Medium.otf", "sans_semibold": "Inter-SemiBold.otf"},
   "fonts_dir": "", "author": "", "header": "", "stamp": ["REVIEWED", ""], "look": "",
   "version": 2, "logo": "ref-1a2b3c4d5e", "image_style": "flat line drawings, no people",
   "motion": {"pace": "calm"}, "style": {"background": "wash", "panels": "soft"}}

Version 2 keys (all optional; a brand file without them still loads):
  logo         the id of a reference the owner added as their own logo
               (see refs.py); the renderer places it only where a layout asks
  image_style  one or two lines on the pictures the owner wants, passed to
               the picture tool chosen at setup
  motion       {"pace": "calm" | "steady" | "lively"} for animated visuals
  style        how pages are dressed (engine v2):
                 background  solid | wash (soft colour fields) | grid | dots | glow
                             (for dark brands: light fields over a dark page)
                 panels      outline | soft (tinted cards with a gentle shadow) |
                             bold (tinted cards, ink outline, offset shadow)
               Each preset sets a style and a brand file can override either key;
               with no style anywhere the page is plain: solid and outline.

Fonts are looked up in fonts_dir (if set), then in <state>/brand/fonts/ (the
owner's own font files added as references), then in ../assets/fonts/. A font
that is in neither place stops the render with its file name; there is no
download and no fallback to another font.
"""
from __future__ import annotations

import json
import os
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
PRESETS_DIR = HERE.parent / "presets"
FONTS_DIR = HERE.parent / "assets" / "fonts"
DEFAULT_PRESET = "clean"
COLOR_KEYS = ("background", "text", "muted", "line", "accent", "surface")
FONT_KEYS = ("display", "display_italic", "mono", "sans", "sans_medium", "sans_semibold")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
REF_ID = re.compile(r"^ref-[0-9a-f]{10}$")
PACES = ("calm", "steady", "lively")
IMAGE_STYLE_MAX = 300
BACKGROUNDS = ("solid", "wash", "grid", "dots", "glow")
PANELS = ("outline", "soft", "bold")
V2_DEFAULTS = {"logo": "", "image_style": "", "motion": {"pace": "steady"},
               "style": {"background": "solid", "panels": "outline"}}


class BrandError(SystemExit):
    """A brand problem the owner can fix; the message says what and where."""


def presets() -> list[str]:
    return sorted(p.stem for p in PRESETS_DIR.glob("*.json"))


def load_preset(name: str) -> dict:
    path = PRESETS_DIR / f"{name}.json"
    if not path.is_file():
        raise BrandError(f"Unknown brand preset '{name}'. Choose from: {', '.join(presets())}.")
    return json.loads(path.read_text(encoding="utf-8"))


def state_dir() -> pathlib.Path:
    env = os.environ.get("LINKEDIN_STATE_DIR")
    return pathlib.Path(env).expanduser() if env else pathlib.Path.cwd() / "linkedin-state"


def brand_path() -> pathlib.Path | None:
    env = os.environ.get("LINKEDIN_BRAND_FILE")
    if env:
        return pathlib.Path(env).expanduser()
    path = state_dir() / "brand.json"
    return path if path.is_file() else None


def merge(base: dict, over: dict) -> dict:
    out = json.loads(json.dumps(base))
    for key, value in over.items():
        if isinstance(out.get(key), dict) and isinstance(value, dict):
            out[key].update(value)
        else:
            out[key] = value
    return out


def problems(brand: dict) -> list[str]:
    """What is wrong with a merged brand, in words the owner can act on."""
    out = []
    colors = brand.get("colors") or {}
    for key in COLOR_KEYS:
        if not HEX.match(str(colors.get(key, ""))):
            out.append(f"colors.{key} must be a hex colour like #1A2B3C (got {colors.get(key)!r})")
    tints = brand.get("tints") or []
    if not (isinstance(tints, list) and len(tints) == 5 and all(HEX.match(str(t)) for t in tints)):
        out.append("tints must be a list of five hex colours")
    fonts = brand.get("fonts") or {}
    for key in FONT_KEYS:
        if not isinstance(fonts.get(key), str) or not fonts.get(key):
            out.append(f"fonts.{key} must name a font file")
    stamp = brand.get("stamp")
    if stamp is not None and not (isinstance(stamp, list) and 1 <= len(stamp) <= 2
                                  and all(isinstance(s, str) for s in stamp)):
        out.append("stamp must be one or two short lines of text")
    version = brand.get("version", 1)
    if not (isinstance(version, int) and not isinstance(version, bool) and version in (1, 2)):
        out.append("version must be 1 or 2")
    logo = brand.get("logo", "")
    if not (logo == "" or (isinstance(logo, str) and REF_ID.match(logo))):
        out.append("logo must be the id of one of your references, like ref-1a2b3c4d5e")
    style = brand.get("image_style", "")
    if not isinstance(style, str) or len(style) > IMAGE_STYLE_MAX:
        out.append(f"image_style must be text under {IMAGE_STYLE_MAX} characters")
    motion = brand.get("motion", {})
    if not (isinstance(motion, dict) and motion.get("pace", "steady") in PACES):
        out.append(f"motion.pace must be one of {', '.join(PACES)}")
    style = brand.get("style", {})
    if not isinstance(style, dict):
        out.append("style must be an object like {\"background\": \"wash\", \"panels\": \"soft\"}")
    else:
        if style.get("background", "solid") not in BACKGROUNDS:
            out.append(f"style.background must be one of {', '.join(BACKGROUNDS)}")
        if style.get("panels", "outline") not in PANELS:
            out.append(f"style.panels must be one of {', '.join(PANELS)}")
    return out


def load(path: pathlib.Path | None = None, preset: str | None = None) -> dict:
    """The merged brand. Raises BrandError with the reason when it can't be used."""
    data = {}
    if path is not None:
        try:
            data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except OSError as exc:
            raise BrandError(f"Brand file {path} can't be read: {exc}")
        except ValueError as exc:
            raise BrandError(f"Brand file {path} isn't valid JSON: {exc}")
        if not isinstance(data, dict):
            raise BrandError(f"Brand file {path} must hold a JSON object.")
    name = data.get("preset") or preset or os.environ.get("LINKEDIN_BRAND_PRESET") or DEFAULT_PRESET
    brand = merge(merge(V2_DEFAULTS, load_preset(name)), data)
    brand["preset"] = name
    brand["source"] = str(path) if path is not None else f"preset {name}"
    bad = problems(brand)
    if bad:
        raise BrandError(f"Brand from {brand['source']} can't be used: " + "; ".join(bad))
    return brand


def active() -> dict:
    return load(brand_path())


def font_dirs(brand: dict) -> list[pathlib.Path]:
    dirs = []
    if brand.get("fonts_dir"):
        dirs.append(pathlib.Path(brand["fonts_dir"]).expanduser())
    own = state_dir() / "brand" / "fonts"
    if own.is_dir():
        dirs.append(own)
    dirs.append(FONTS_DIR)
    return dirs


def find_font(brand: dict, filename: str) -> pathlib.Path:
    """Path to a font file, or BrandError naming the file and where it looked."""
    dirs = font_dirs(brand)
    for d in dirs:
        candidate = d / filename
        if candidate.is_file():
            return candidate
    raise BrandError(f"Font file '{filename}' not found. Looked in: {', '.join(str(d) for d in dirs)}. "
                     "Put the file there or change fonts in the brand file.")


def missing_fonts(brand: dict) -> list[str]:
    out = []
    for key in FONT_KEYS:
        try:
            find_font(brand, brand["fonts"][key])
        except BrandError:
            out.append(brand["fonts"][key])
    return sorted(set(out))
