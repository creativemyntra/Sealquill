"""Render a visual spec to PNG pages (and a PDF for carousels and ebooks), then run the glance test.

Usage:
  python3 -I render.py <spec.json> <out_dir> [--name slug] [--brand brand.json] [--state DIR]
                       [--motion | --no-motion] [--seconds N] [--item ITEM-ID] [--voiceover | --no-voiceover]

  --brand      a brand file to use instead of <state>/brand.json
  --state      the workflow state folder (default: LINKEDIN_STATE_DIR, else ./linkedin-state);
               its brand.json, profile.json rule switches and denylist.txt are used
  --motion     make the motion loop (single image) or slide video (carousel) even if profile.json has motion off
  --no-motion  stills only, even if profile.json has motion on (the default)
  --seconds N  loop length (6 to 15) or slide video length (20 to 45); fitted to the pages when left out
  --seconds    loop length, inside the loop range in config/video_limits.json (default there)
  --item       the workflow item this carousel belongs to: with narration on (/setup narration),
               its slide video reads the item's approved post text aloud, with captions
  --voiceover  read it aloud even if profile.json has narration off (still needs --item)
  --no-voiceover  a silent slide video, even if narration is on

Writes to out_dir:
  <slug>-p01.png ...        each page at full size (1080 x 1350, ebook 1240 x 1754)
  <slug>.pdf                carousel / ebook only: all pages in one PDF (a carousel is posted as a LinkedIn document)
  <slug>-sheet.png          360 px thumbnails of every page: the glance-test view
  <slug>-qa.json            the automated checks
  carousel, motion on:
  <slug>-slides.mp4         a slide video (20 to 45 seconds): each page swipes in, its elements arrive,
                            it holds, and the video ends on the closing page; a marker along the
                            bottom edge shows progress. This is the carousel the scheduler can take.
  <slug>-slides-poster.png  the cover, for the video's thumbnail
  <slug>-slides.json        the video check, or why it was skipped; with a voiceover, the lines it reads
  carousel, motion on, voiceover (--item and narration on):
  the slide video also reads the post aloud with the voice picked at setup: every page holds
  until its lines are read, the same words are burned in as captions, and
  <slug>-slides.srt         the captions as a subtitle file
  Without the voice installed (or, for a paid voice, without the owner's approve voice line),
  the video is made silent and the report says why.
  single image, motion on:
  <slug>.mp4                a short loop that brings the elements in, in the brand's motion pace
  <slug>-poster.png         the still that opens and closes the loop (the video's poster frame)
  <slug>-motion.json        the video check (ffprobe against config/video_limits.json), or why it was skipped
Exit code 1 if any automated check fails, 2 if the spec, brand or fonts can't be used.
Without ffmpeg the loop is skipped with an install hint and the still is used on its own.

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
        if a in ("--name", "--brand", "--state", "--seconds", "--item"):
            skip = True
            continue
        if a in ("--motion", "--no-motion", "--voiceover", "--no-voiceover"):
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
    images, results, made = [], [], []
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
            made.append(page)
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
    if motion_wanted(argv, spec, qa):
        if len(pages) == 1:
            ok = make_loop(page, images[0], out, slug, option(argv, "--seconds"), engine) and ok
        elif is_carousel(spec):
            shots = list(zip(made, images))
            if pages[0]["layout"] == "cover":   # the video's cover has no swipe cue
                vc = LAYOUTS["cover"](spec, {**pages[0], "swipe_cue": False}, 1)
                shots[0] = (vc, vc.render())
            ok = make_slides(shots, spec, out, slug, option(argv, "--seconds"), engine, argv) and ok
    return 0 if ok else 1


def is_carousel(spec):
    return spec.get("format") == "carousel" or any(p.get("layout") in CAROUSEL_LAYOUTS
                                                   for p in spec.get("pages") or [])


def skip_report(report, motion):
    print(f"Motion: skipped. {motion.INSTALL_HINT}")
    with open(report, "w", encoding="utf-8") as fh:
        json.dump({"skipped": "ffmpeg is not installed", "hint": motion.INSTALL_HINT}, fh, indent=2)
    return True


def voiceover(argv, out, slug, engine, workdir):
    """(voice dict for motion.make_slides or None, report notes, ok).

    Reads the item's approved post text with the voice picked at setup. A missing voice
    install or a paid voice without the owner's approval gives a silent video and a note;
    lines that aren't the post's words stop the video (ok False)."""
    if "--no-voiceover" in argv:
        return None, {}, True
    item = option(argv, "--item")
    import voice  # the plugin's scripts folder is on the path (qa imports lint_content from it)
    root = voice.wf_state.state_dir()
    st = voice.settings(root)
    if not (st.get("on") or "--voiceover" in argv):
        return None, {}, True
    if not item:
        note = "no item was given (--item), so there is no approved text to read"
        print(f"Voiceover: skipped, {note}")
        return None, {"voiceover_skipped": note}, True
    try:
        sc = voice.script(root, item)
    except voice.VoiceError as exc:
        print(f"Voiceover: FAIL  {exc}")
        return None, {"voiceover_skipped": str(exc)}, False
    ok, detail = voice.ready(root, st)
    if not ok:
        print(f"Voiceover: skipped, {detail}")
        return None, {"voiceover_skipped": detail, "item": sc["item"]}, True
    try:
        clips = voice.synth(root, sc["lines"], workdir, sc["item"])
    except voice.VoiceError as exc:
        print(f"Voiceover: skipped, {exc}")
        return None, {"voiceover_skipped": str(exc), "item": sc["item"]}, True
    data = {"lines": sc["lines"], "clips": clips, "captions": bool(st.get("captions", True)),
            "font": engine.font_path(engine.FONT_FILES["sans_m"]),
            "srt": os.path.join(out, f"{slug}-slides.srt")}
    notes = {"item": sc["item"], "source": sc["source"], "lines_sha": voice.lines_sha(sc["lines"]),
             "voice": st["voice"] if st["tool"] == "kokoro" else st["api"]["voice"], "tool": st["tool"]}
    return data, notes, True


def make_slides(shots, spec, out, slug, seconds, engine, argv=()):
    """Write <slug>-slides.mp4, its poster and <slug>-slides.json (and <slug>-slides.srt with a
    voiceover). False if the video check fails."""
    import shutil
    import tempfile
    import motion
    report = os.path.join(out, f"{slug}-slides.json")
    pace = (engine.BRAND.get("motion") or {}).get("pace", "steady")
    if not motion.ffmpeg_path() or not motion.ffprobe_path():
        return skip_report(report, motion)
    workdir = tempfile.mkdtemp(prefix="voice-")
    try:
        return _make_slides(shots, spec, out, slug, seconds, engine, argv, motion, report, pace, workdir)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _make_slides(shots, spec, out, slug, seconds, engine, argv, motion, report, pace, workdir):
    voice_data, voice_notes, voice_ok = voiceover(argv, out, slug, engine, workdir)
    if not voice_ok:
        with open(report, "w", encoding="utf-8") as fh:
            json.dump({"pass": False, "issues": [voice_notes.get("voiceover_skipped", "voiceover failed")]},
                      fh, indent=2)
        return False
    frames = []
    for page, img in shots:
        bg = page.manifest["bg"]
        dark = engine.luminance(bg) < 0.2
        frames.append((img, page.render_backdrop(),
                       {"fill": engine.readable(engine.SIGNAL, bg, 3.0),
                        "track": engine.mix(bg, "#FFFFFF" if dark else "#000000", 0.14)}))
    end = "close page"
    if (spec["pages"][-1].get("layout") != "close"):
        frames.append(frames[0])     # no closing page: the cover comes back as the end slide
        end = "cover again"
    try:
        secs = float(seconds) if seconds else None
        if voice_data and secs is not None:
            print("Motion: --seconds is ignored with a voiceover; the reading sets the length")
            secs = None
        result = motion.make_slides(frames, os.path.join(out, f"{slug}-slides.mp4"), pace, secs,
                                    margin=engine.M, voice=voice_data)
    except ValueError:
        print("Motion: --seconds takes a number", file=sys.stderr)
        return False
    except motion.MotionError as exc:
        print(f"Motion: FAIL  {exc}")
        with open(report, "w", encoding="utf-8") as fh:
            json.dump({"pass": False, "issues": [str(exc)]}, fh, indent=2)
        return False
    shots[0][1].save(os.path.join(out, f"{slug}-slides-poster.png"), optimize=True)
    result.update({"poster": f"{slug}-slides-poster.png", "end_slide": end})
    if voice_data:
        result["voiceover"] = {**result.get("voiceover", {}), **voice_notes, "lines": voice_data["lines"]}
    elif voice_notes:
        result.update(voice_notes)
    with open(report, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    f = result["facts"]
    print(("PASS" if result["pass"] else "FAIL") + f"  slide video        {f['seconds']}s {f['fps']:g}fps "
          f"{f['width']}x{f['height']} {f['bytes'] // 1024} KB, pace {pace}, ends on the {end}"
          + (f", voiceover {len(voice_data['lines'])} lines" if voice_data else ""))
    for i in result["issues"]:
        print(f"      - {i}")
    return result["pass"]


def motion_wanted(argv, spec, qa):
    """Loops (single images) and slide videos (carousels): on when profile.json says so (the
    default), or by flag. Ebooks are documents and never move."""
    if "--no-motion" in argv:
        return False
    if spec.get("format") == "ebook" or any(str(p.get("layout", "")).startswith("ebook")
                                            for p in spec.get("pages") or []):
        return False
    if "--motion" in argv:
        return True
    wf = qa.lint_content.wf_state
    return bool((wf.load_profile(wf.state_dir()).get("motion") or {}).get("on", True))


def make_loop(page, still, out, slug, seconds, engine):
    """Write <slug>.mp4, <slug>-poster.png and <slug>-motion.json. False if the video check fails."""
    import motion
    report = os.path.join(out, f"{slug}-motion.json")
    pace = (engine.BRAND.get("motion") or {}).get("pace", "steady")
    if not motion.ffmpeg_path() or not motion.ffprobe_path():
        return skip_report(report, motion)
    try:
        secs = float(seconds) if seconds else None
        result = motion.make(still, page.render_backdrop(), os.path.join(out, f"{slug}.mp4"), pace, secs)
    except ValueError:
        print("Motion: --seconds takes a number", file=sys.stderr)
        return False
    except motion.MotionError as exc:
        print(f"Motion: FAIL  {exc}")
        with open(report, "w", encoding="utf-8") as fh:
            json.dump({"pass": False, "issues": [str(exc)]}, fh, indent=2)
        return False
    still.save(os.path.join(out, f"{slug}-poster.png"), optimize=True)
    result["poster"] = f"{slug}-poster.png"
    with open(report, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    f = result["facts"]
    print(("PASS" if result["pass"] else "FAIL") + f"  motion loop        {f['seconds']}s {f['fps']:g}fps "
          f"{f['width']}x{f['height']} {f['bytes'] // 1024} KB, pace {pace}, {result['beats']} elements")
    for i in result["issues"]:
        print(f"      - {i}")
    return result["pass"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
