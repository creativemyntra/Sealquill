"""How close a visual is to someone else's design: the copy check for layouts.

Two pictures are compared on two things that make a layout recognisable:
  layout  where the content sits: both are shrunk to a coarse grid, each cell
          marked as content or page, and the share of cells that agree is
          counted (content cells only, so two mostly empty pages don't match
          on their empty space);
  colour  how much of each picture is which colour, by a coarse histogram.
score = 0.6 * layout + 0.4 * colour, from 0 (nothing alike) to 1 (the same).

A visual or template whose score against any third-party reference is at or
above LIMIT is too close and must change (spacing, art, type, colour) before
it is used. The owner's own references are never checked: reusing your own
layout exactly is allowed. Needs Pillow.
"""
from __future__ import annotations

import pathlib

from PIL import Image, ImageOps

import analyze
import refs as refs_mod

GRID = (24, 30)        # cells across and down (4:5)
LEVELS = 4             # colour levels per channel in the histogram
LIMIT = 0.85           # at or above this, too close to the reference


def _load(img) -> Image.Image:
    if isinstance(img, Image.Image):
        return img.convert("RGB")
    with Image.open(img) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def _mask(img: Image.Image) -> list[bool]:
    small = img.resize(GRID, Image.BILINEAR)
    px = list(small.getdata())
    w, h = GRID
    border = px[:w] + px[-w:] + [px[y * w] for y in range(h)] + [px[y * w + w - 1] for y in range(h)]
    counts: dict = {}
    for p in border:
        key = tuple(c // 32 for c in p)
        counts[key] = counts.get(key, 0) + 1
    common = max(counts, key=counts.get)
    bg = [p for p in border if tuple(c // 32 for c in p) == common]
    bg = tuple(sum(c[i] for c in bg) / len(bg) for i in range(3))
    return [analyze.dist(p, bg) > analyze.CONTENT_DIFF for p in px]


def _histogram(img: Image.Image) -> list[float]:
    small = img.resize((96, 120), Image.BILINEAR)
    step = 256 // LEVELS
    hist = [0] * LEVELS ** 3
    for r, g, b in small.getdata():
        hist[(r // step) * LEVELS * LEVELS + (g // step) * LEVELS + b // step] += 1
    total = sum(hist)
    return [v / total for v in hist]


def score(a, b) -> dict:
    """Compare two pictures (paths or PIL images)."""
    ia, ib = _load(a), _load(b)
    ma, mb = _mask(ia), _mask(ib)
    both = sum(1 for x, y in zip(ma, mb) if x and y)
    either = sum(1 for x, y in zip(ma, mb) if x or y)
    layout = both / either if either else 1.0
    colour = sum(min(x, y) for x, y in zip(_histogram(ia), _histogram(ib)))
    total = round(0.6 * layout + 0.4 * colour, 3)
    return {"layout": round(layout, 3), "colour": round(colour, 3), "score": total, "too_close": total >= LIMIT}


def third_party_pictures(root: pathlib.Path) -> list[tuple[str, pathlib.Path]]:
    out = []
    for ref in refs_mod.load(root)["refs"]:
        if ref.get("owner") != "third-party":
            continue
        pic, _ = analyze.picture_of(ref, root)
        if pic is not None and pic.is_file():
            out.append((ref["id"], pic))
    return out


def check(img, root: pathlib.Path, only: str = "") -> list[dict]:
    """Score a picture against every third-party reference (or just `only`)."""
    results = []
    for ref_id, pic in third_party_pictures(root):
        if only and ref_id != only:
            continue
        results.append({"ref": ref_id, **score(img, pic)})
    return results
