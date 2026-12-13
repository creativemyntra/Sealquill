"""Render a visual spec to PNG pages (and a PDF for carousels and ebooks), then run the glance test.

Usage:
  python3 -I render.py <spec.json> <out_dir> [--name slug] [--brand brand.json] [--state DIR]

  --brand  a brand file to use instead of <state>/brand.json
  --state  the workflow state folder (default: LINKEDIN_STATE_DIR, else ./linkedin-state);
           its brand.json, profile.json rule switches and denylist.txt are used

Writes to out_dir:
  <slug>-p01.png ...        each page at full size (1080 x 1350, ebook 1240 x 1754)
  <slug>.pdf                carousel / ebook only: all pages in one PDF (a carousel is posted as a LinkedIn document)
  <slug>-sheet.png          360 px thumbnails of every page: the glance-test view
  <slug>-qa.json            the automated checks
Exit code 1 if any automated check fails, 2 if the spec, brand or fonts can't be used.

Spec shape: see ../references/spec-format.md

A page's "picture" ({"file": ..., "box": "scene" | "full", "provenance": {...}}) is
read from a path relative to the spec file. Its name, SHA-256 and provenance are
listed in the QA report so the review pack can say where each picture came from.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CAROUSEL_LAYOUTS = {"cover", "scene", "point", "summary", "close"}
CAROUSEL_MIN_PAGES, CAROUSEL_MAX_PAGES = 2, 9


def option(argv, name):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
        raise SystemExit(f"{name} needs a value")
    return None


def page_count_problem(spec):
    """Why a carousel's page count can't be rendered, or ''."""
    pages = spec.get("pages") or []
    is_carousel = spec.get("format") == "carousel" or any(p.get("layout") in CAROUSEL_LAYOUTS for p in pages)
    if not is_carousel:
        return ""
    n = len(pages)
    if n > CAROUSEL_MAX_PAGES:
        return (f"This carousel has {n} pages and the limit is {CAROUSEL_MAX_PAGES}. "
                "Merge or cut pages so each one carries one idea.")
    if n < CAROUSEL_MIN_PAGES:
        return f"A carousel needs at least {CAROUSEL_MIN_PAGES} pages; use a single image layout instead."
    return ""


def main(argv):
    args, skip = [], False
    for i, a in enumerate(argv):
        if skip:
            skip = False
            continue
        if a in ("--name", "--brand", "--state"):
            skip = True
            continue
        args.append(a)
    if len(args) < 2:
        raise SystemExit(__doc__)
    state = option(argv, "--state")
    if state:
        os.environ["LINKEDIN_STATE_DIR"] = state
    brand_file = option(argv, "--brand")
    if brand_file:
        os.environ["LINKEDIN_BRAND_FILE"] = brand_file

    spec = json.load(open(args[0], encoding="utf-8"))
    spec_dir = os.path.dirname(os.path.abspath(args[0]))
    for pg in spec.get("pages") or []:
        pic = pg.get("picture")
        if isinstance(pic, dict) and pic.get("file") and not os.path.isabs(pic["file"]):
            pic["file"] = os.path.join(spec_dir, pic["file"])
    problem = page_count_problem(spec)
    if problem:
        print(f"Render stopped: {problem}", file=sys.stderr)
        return 2

    import brand  # noqa: E402  (after the environment is set)
    try:
        from layouts import LAYOUTS  # noqa: E402  (loads the brand)
    except brand.BrandError as exc:
        print(f"Render stopped: {exc}", file=sys.stderr)
        return 2
    import engine  # noqa: E402
    import qa  # noqa: E402

    out = args[1]
    os.makedirs(out, exist_ok=True)
    slug = option(argv, "--name") or spec.get("slug") or os.path.splitext(os.path.basename(args[0]))[0]
    rules, denylist = qa.content_rules(os.environ.get("LINKEDIN_STATE_DIR"))
    allow = tuple(w.lower() for w in spec.get("allow_words", []))
    images, results = [], []
    pages = spec["pages"]
    try:
        for i, pg in enumerate(pages, 1):
            layout = LAYOUTS.get(pg["layout"])
            if not layout:
                print(f"Render stopped: unknown layout {pg['layout']}. Known: {', '.join(LAYOUTS)}", file=sys.stderr)
                return 2
            pg.setdefault("name", f"{pg['layout']}" if len(pages) == 1 else f"{pg['layout']}-{i:02d}")
            page = layout(spec, pg, i if len(pages) > 1 else None)
            img = page.render()
            path = os.path.join(out, f"{slug}-p{i:02d}.png" if len(pages) > 1 else f"{slug}.png")
            img.save(path, optimize=True)
            images.append(img)
            result = qa.check(page.manifest, rules, denylist, allow)
            if page.manifest["picture_layer"]:
                result["pictures_used"] = page.manifest["picture_layer"]
            results.append(result)
    except (brand.BrandError, engine.SpecError) as exc:
        print(f"Render stopped: {exc}", file=sys.stderr)
        return 2
    if len(images) > 1:
        pdf = os.path.join(out, f"{slug}.pdf")
        images[0].save(pdf, save_all=True, append_images=images[1:], resolution=144)
    qa.contact_sheet(images, os.path.join(out, f"{slug}-sheet.png"), cols=min(3, len(images)),
                     bg=engine.mix(engine.PAPER, engine.INK, 0.08))
    print(f"Brand: {engine.BRAND['source']} (preset {engine.BRAND['preset']})")
    ok = qa.report(results, os.path.join(out, f"{slug}-qa.json"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
