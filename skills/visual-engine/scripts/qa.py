"""Glance test for rendered pages.

Automated checks (per page, from the manifest the layouts write):
  picture     at least one scene or large icon on every LinkedIn page
  headline    10 words or fewer (single, explainer, carousel cover); 9 or fewer on carousel inner pages, 14 on the closing question
  words       words a reader must read (headline + body + labels; header/footer excluded):
              single 35, explainer 60, carousel page 40, ebook cover 25 (ebook inner pages exempt)
  size        no text under 20 px on a 1080 canvas; body copy 28 px or more
  contrast    4.5:1 for text under 40 px, 3:1 for larger text (WCAG AA)
  accent      the brand's accent colour used on at most one element
  content     every text on the asset, header, footer and stamp included, goes through the
              same rule check as the post (lint_content.py): the owner's blocked names and
              AI-phrasing list always, and dates, quantities and the em dash only when the
              owner has switched those rules on in profile.json
  spelling    with the item (render.py --item) and its Visual text written, every word a
              reader sees is a word of the approved text (Visual text, Post, First comment):
              a near miss is a spelling mistake, anything else is a word nobody approved
  fonts       every text is set in one of the brand kit's fonts
  palette     the page's colours are the kit's colours or blends of two of them (edges,
              tints, glows); a picture from the image tool is measured on its own and only
              warned about, since a photo style may be what the owner chose
  copy        the page against every third-party reference (similarity.py); too close fails
  limits      the file against what LinkedIn accepts (config/qa.json): an image's size and
              shape, a carousel PDF's size and page count

A visual can come in several versions (the spec's "variants"). Each is checked, and
rank() puts the best first: passing versions before failing ones, then fewer issues,
fewer words to read, more contrast. The review pack shows the best one; the owner can
ask for "show another".

The human half of the test is in the SKILL.md files: look at the 360 px thumbnail and say
the one idea in a sentence. qa.py writes that thumbnail and a contact sheet for it.
"""
import difflib
import json
import os
import pathlib
import re
import sys

if __name__ == "__main__":  # run on the state folder's private Python if this one lacks the picture libraries
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    try:
        import core_path  # noqa: E402
        sys.path.insert(0, str(core_path.scripts_dir()))
        import tools_env  # noqa: E402
        tools_env.reexec_if_needed()
    except ImportError:
        pass

from PIL import Image  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import core_path  # noqa: E402

PLUGIN_SCRIPTS = core_path.scripts_dir()
sys.path.insert(0, str(PLUGIN_SCRIPTS))
import lint_content  # noqa: E402

CONFIG_FILE = core_path.config_dir() / "qa.json"
WORD = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)*")


def config():
    with open(CONFIG_FILE, encoding="utf-8") as fh:
        return json.load(fh)


LIMITS = {"single": (10, 35), "explainer": (12, 60), "carousel": (10, 40), "ebook_cover": (12, 25), "ebook": (14, 10_000)}


def content_rules(state_root=None):
    """(rules, denylist) for the owner: the same word lists and switches as the post check."""
    root = pathlib.Path(state_root) if state_root else None
    rules = lint_content.load_rules(root)
    denylist, _ = lint_content.load_denylist(root or lint_content.wf_state.state_dir())
    return rules, denylist


def content_issues(text, rules, denylist, allow=()):
    """Rule findings for one text on a visual, as readable strings."""
    findings = lint_content.lint_text(text, "visual", rules, denylist, list(allow))
    return [f"{f['rule']} '{f['match']}'" for f in findings if f["severity"] == "error"]


def check(manifest, rules, denylist=(), allow=()):
    kind = manifest.get("kind") or "single"
    head_max, words_max = LIMITS.get(kind, (10, 40))
    issues = []
    texts = manifest["texts"]
    reading = [t for t in texts if t["kind"] != "meta"]
    words = sum(t["words"] for t in reading)
    heads = [t for t in texts if t["kind"] == "headline"]
    if kind == "carousel" and manifest["name"].startswith("close"):
        head_max = 14  # the closing question is the post's own question
    elif kind == "carousel" and not manifest["name"].startswith("cover"):
        head_max = 9
    for h in heads:
        if h["words"] > head_max:
            issues.append(f"headline has {h['words']} words (max {head_max}): {h['text'][:60]}")
    if words > words_max:
        issues.append(f"{words} words to read (max {words_max}); cut copy or split the page")
    if kind != "ebook" and manifest["pictures"] < 1:
        issues.append("no picture: add a scene or a large icon")
    for t in texts:
        if t["size"] < 20:
            issues.append(f"text {t['size']} px is too small: {t['text'][:40]}")
        if t["kind"] == "body" and t["size"] < 28:
            issues.append(f"body text {t['size']} px under 28 px: {t['text'][:40]}")
        need = 3.0 if t["size"] >= 40 else 4.5
        if t["contrast"] < need:
            issues.append(f"contrast {t['contrast']}:1 under {need}:1 for '{t['text'][:30]}'")
    for t in texts:
        for hit in content_issues(t["text"], rules, list(denylist), allow):
            issues.append(f"content rule: {hit} in '{t['text'][:40]}'")
    if manifest["signal_uses"] > 1:
        issues.append(f"accent colour used on {manifest['signal_uses']} elements (max 1)")
    return {"page": manifest["name"], "kind": kind, "words": words, "pictures": manifest["pictures"],
            "signal_uses": manifest["signal_uses"], "pass": not issues, "issues": issues, "warnings": [],
            "min_contrast": [min((t["contrast"] for t in reading), default=21.0)]}


def add(result, issues=(), warnings=()):
    """Fold more findings into a page result."""
    result["issues"] += list(issues)
    result["warnings"] += list(warnings)
    result["pass"] = not result["issues"]
    return result


# ------------------------------------------------------------------ spelling against the approved text
def words_of(text):
    t = text.lower().replace("’", "'").replace("‘", "'")
    return WORD.findall(t)


def approved_vocab(sections):
    """Every word the owner approves with the item: its Visual text and public sections."""
    vocab = set()
    for name in ("visual text",) + tuple(lint_content.wf_state.PUBLIC_SECTIONS):
        vocab.update(words_of(sections.get(name, "") or ""))
    return vocab


def item_vocab(item_id):
    """(vocabulary, note): the approved words of a workflow item, or (None, why not)."""
    if not item_id:
        return None, "spelling not checked: no item given (render.py --item)"
    wf = lint_content.wf_state
    path = wf.find_item(wf.state_dir(), item_id)
    if not path:
        return None, f"spelling not checked: no item {item_id}"
    _, body = wf.read_item(path)
    sec = wf.sections(body)
    if not (sec.get("visual text") or "").strip():
        return None, f"spelling not checked: {item_id} has no Visual text yet"
    return approved_vocab(sec), ""


def kit(engine):
    """(palette, font files) of the brand in use: the colours a page may use, blends of two
    of them included, and the font files its text may be set in."""
    palette = [engine.PAPER, engine.INK, engine.GRAPHITE, engine.HAIR, engine.SIGNAL, engine.SURFACE,
               *engine.TINTS.values(), "#000000", "#FFFFFF"]
    return palette, sorted(set(engine.FONT_FILES.values()))


def spelling_issues(manifest, vocab):
    """Words a reader sees on the page that aren't in the approved text."""
    if vocab is None:
        return []
    issues, seen = [], set()
    for t in manifest["texts"]:
        if t["kind"] == "meta":
            continue
        for w in words_of(t["text"]):
            if w in vocab or w in seen or w.isdigit():
                continue
            seen.add(w)
            near = difflib.get_close_matches(w, sorted(vocab), n=1, cutoff=0.8)
            if near:
                issues.append(f"spelling: '{w}' looks like '{near[0]}' from the approved text")
            else:
                issues.append(f"'{w}' is not in the approved text ({t['text'][:40]})")
    return issues


# ------------------------------------------------------------------ fonts and palette inside the kit
def font_issues(manifest, kit_fonts):
    """Every text set in one of the kit's font files."""
    bad = sorted({t.get("font", "") for t in manifest["texts"]} - set(kit_fonts))
    return [f"font {f or 'unknown'} is not in the brand kit" for f in bad]


def _rgb(hexcol):
    h = hexcol.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _segments(palette):
    pts = sorted({_rgb(c) for c in palette})
    return pts, [(a, b) for i, a in enumerate(pts) for b in pts[i + 1:]]


def _distance(c, pts, segs):
    best = min(sum((x - y) ** 2 for x, y in zip(c, p)) for p in pts)
    for a, b in segs:
        ab = [y - x for x, y in zip(a, b)]
        n = sum(v * v for v in ab)
        t = max(0.0, min(1.0, sum((ci - ai) * v for ci, ai, v in zip(c, a, ab)) / n))
        d = sum((ci - (ai + t * v)) ** 2 for ci, ai, v in zip(c, a, ab))
        if d < best:
            best = d
    return best ** 0.5


def off_palette(img, palette, boxes=(), inside=False, limit=28, width=216):
    """(share of pixels off the kit, the most common off-kit colours) for the page outside the
    picture boxes, or inside them when inside=True. Colours on a straight blend between two
    kit colours count as the kit's (anti-aliased edges, tints, glows, shadows)."""
    small = img.convert("RGB").resize((width, round(img.height * width / img.width)), Image.NEAREST)
    k = width / img.width
    rects = [(x * k, y * k, (x + w) * k, (y + h) * k) for x, y, w, h in boxes]
    pts, segs = _segments(palette)
    counts, total, cache = {}, 0, {}
    px = small.load()
    for yy in range(small.height):
        for xx in range(small.width):
            hit = any(x0 <= xx < x1 and y0 <= yy < y1 for x0, y0, x1, y1 in rects)
            if hit != inside:
                continue
            total += 1
            c = px[xx, yy]
            if c not in cache:
                cache[c] = _distance(c, pts, segs) > limit
            if cache[c]:
                counts[c] = counts.get(c, 0) + 1
    off = sum(counts.values())
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:3]
    return (off / total if total else 0.0), ["#%02X%02X%02X" % c for c, _ in top]


def brand_issues(img, manifest, palette, kit_fonts, settings=None):
    """(issues, warnings) for fonts and colours against the brand kit."""
    cfg = settings or config()["palette"]
    issues = font_issues(manifest, kit_fonts)
    warnings = []
    boxes = [p["box"] for p in manifest.get("picture_layer") or []]
    share, top = off_palette(img, palette, boxes, False, cfg["distance"])
    if share > cfg["page_off_share"]:
        issues.append(f"colours outside the brand kit cover {share:.0%} of the page "
                      f"(max {cfg['page_off_share']:.0%}): {', '.join(top)}")
    if boxes:
        share, top = off_palette(img, palette, boxes, True, cfg["distance"])
        if share > cfg["picture_off_share"]:
            warnings.append(f"the picture is mostly outside the brand palette ({share:.0%}): "
                            f"{', '.join(top)}; fine if the owner's image style is photos")
    return issues, warnings


# ------------------------------------------------------------------ copy check and LinkedIn limits
def copy_issues(img, state_root):
    """Too close to a third-party reference (the layout guardrail)."""
    if not state_root:
        return []
    try:
        import similarity
        results = similarity.check(img, pathlib.Path(state_root))
    except Exception as exc:  # a broken reference must not hide the page's other checks
        return [f"copy check could not run: {exc}"]
    return [f"too close to third-party reference {r['ref']} (score {r['score']}): change spacing, art, type or colour"
            for r in results if r["too_close"]]


def file_issues(path, limits=None):
    """An image or a carousel PDF against LinkedIn's limits in config/qa.json."""
    cfg = limits or config()
    path = pathlib.Path(path)
    size = path.stat().st_size
    if path.suffix.lower() == ".pdf":
        lim = cfg["linkedin_document"]
        issues = []
        if size > lim["max_bytes"]:
            issues.append(f"{path.name} is {size // 1048576} MB; LinkedIn takes documents up to "
                          f"{lim['max_bytes'] // 1048576} MB")
        pages = len(re.findall(rb"/Type\s*/Page[^s]", path.read_bytes()))
        if pages > lim["max_pages"]:
            issues.append(f"{path.name} has {pages} pages; LinkedIn takes up to {lim['max_pages']}")
        return issues
    lim = cfg["linkedin_image"]
    issues = []
    if size > lim["max_bytes"]:
        issues.append(f"{path.name} is {size / 1048576:.1f} MB; keep images under {lim['max_bytes'] // 1048576} MB")
    with Image.open(path) as im:
        w, h = im.size
    ratio = w / h
    if not lim["min_ratio"] - 0.005 <= ratio <= lim["max_ratio"] + 0.005:
        issues.append(f"{path.name} is {w} x {h}; LinkedIn shows images from {lim['min_ratio']} to "
                      f"{lim['max_ratio']} wide for each unit of height")
    if w < lim["min_width"]:
        issues.append(f"{path.name} is {w} px wide; use at least {lim['min_width']}")
    return issues


# ------------------------------------------------------------------ versions: the best one first
def summary(results, files_issues=()):
    """One line per version for ranking and the review pack."""
    issues = sum(len(r["issues"]) for r in results) + len(files_issues)
    contrast = min((t for r in results for t in r.get("min_contrast", [])), default=21.0)
    return {"pass": issues == 0, "issues": issues, "words": sum(r["words"] for r in results),
            "warnings": sum(len(r.get("warnings", [])) for r in results), "min_contrast": contrast}


def rank(versions):
    """versions: [{"name": ..., "summary": {...}}]; best first."""
    def key(v):
        s = v["summary"]
        return (not s["pass"], s["issues"], s["warnings"], s["words"], -s["min_contrast"])
    return sorted(versions, key=key)


def thumbnail(img, width=360):
    h = int(img.height * width / img.width)
    return img.resize((width, h), Image.LANCZOS)


def contact_sheet(images, out, width=360, cols=3, pad=24, bg="#E9E4D8"):
    thumbs = [thumbnail(i, width) for i in images]
    rows = (len(thumbs) + cols - 1) // cols
    th = max(t.height for t in thumbs)
    sheet = Image.new("RGB", (cols * width + (cols + 1) * pad, rows * th + (rows + 1) * pad), bg)
    for i, t in enumerate(thumbs):
        sheet.paste(t, (pad + (i % cols) * (width + pad), pad + (i // cols) * (th + pad)))
    sheet.save(out)
    return out


def report(results, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    ok = all(r["pass"] for r in results)
    for r in results:
        mark = "PASS" if r["pass"] else "FAIL"
        print(f"{mark}  {r['page']:<18} words={r['words']:<3} pictures={r['pictures']} signal={r['signal_uses']}")
        for i in r["issues"]:
            print(f"      - {i}")
        for w in r.get("warnings", []):
            print(f"      ~ {w}")
    return ok


if __name__ == "__main__":
    # qa.py <manifest.json>: re-print a saved report
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    sys.exit(0 if report(data, os.devnull) else 1)
