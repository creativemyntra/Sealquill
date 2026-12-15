"""Render a visual spec to PNG pages (and a PDF for carousels and ebooks), then run the glance test.

Usage:
  python3 -I render.py <spec.json> <out_dir> [--name slug] [--brand brand.json] [--state DIR]
                       [--motion | --no-motion] [--seconds N] [--item ITEM-ID] [--voiceover | --no-voiceover]
                       [--show-another | --version NAME]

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
               (--item also turns on the spelling check: every word a reader sees on the
               visual must be a word of the item's approved text)
  --show-another  show the next version that passed its checks instead of the one on show
               (the spec's "variants"); exit 3 when no other version passed
  --version    show this version by name

Writes to out_dir:
  <slug>-p01.png ...        each page at full size (1080 x 1350, ebook 1240 x 1754)
  <slug>.pdf                carousel / ebook only: all pages in one PDF (a carousel is posted as a LinkedIn document)
  <slug>-sheet.png          360 px thumbnails of every page: the glance-test view
  <slug>-qa.json            the automated checks, page by page
  <slug>-check.json         the version on show, how every version did, and the try count:
                            a fresh render after a failed check is the next try, and at
                            max_tries (config/qa.json) the designer stops and shows the owner
  <slug>-versions/<name>/   with "variants": every version drawn and checked; the best one
                            (passing first, then fewest issues, fewest words, most contrast)
                            is drawn again into out_dir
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
Exit code 1 if any automated check fails, 2 if the spec, brand or fonts can't be used,
3 if "show another" found no other version that passed.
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


VALUE_OPTIONS = ("--name", "--brand", "--state", "--seconds", "--item", "--version")
FLAG_OPTIONS = ("--motion", "--no-motion", "--voiceover", "--no-voiceover", "--show-another")


def versions_of(spec):
    """[(name, spec)]: the spec itself first, then each of its "variants" applied to it.

    A variant is {"name": ..., any top-level key to replace, "pages": [page changes by
    position]}; a page change is merged into that page, and an empty one leaves it as it is."""
    base = {k: v for k, v in spec.items() if k != "variants"}
    out = [(str(spec.get("version_name") or "a"), base)]
    for n, var in enumerate(spec.get("variants") or [], 1):
        name = str(var.get("name") or chr(ord("a") + n))
        alt = json.loads(json.dumps(base))
        for k, v in var.items():
            if k not in ("name", "pages"):
                alt[k] = v
        for i, change in enumerate(var.get("pages") or []):
            if change and i < len(alt["pages"]):
                alt["pages"][i] = {**alt["pages"][i], **change}
        out.append((name, alt))
    names = [n for n, _ in out]
    if len(set(names)) != len(names):
        raise ValueError(f"version names must differ: {', '.join(names)}")
    return out


def look_of(spec):
    """The layouts and scenes a version uses, kept in the check file so the design learning
    can tell what the owner picked when they asked to see another version."""
    pages = spec.get("pages") or []
    return {"layouts": [str(p.get("layout", "")) for p in pages],
            "scenes": [str(p["scene"].get("type", "")) for p in pages if isinstance(p.get("scene"), dict)]}


def resolve_pictures(spec, spec_dir):
    for pg in spec.get("pages") or []:
        pic = pg.get("picture")
        if isinstance(pic, dict) and pic.get("file") and not os.path.isabs(pic["file"]):
            pic["file"] = os.path.join(spec_dir, pic["file"])


def render_version(spec, out, slug, ctx):
    """Draw every page of one version into out and check it. Returns (pages, images, results)."""
    LAYOUTS, engine, qa = ctx["LAYOUTS"], ctx["engine"], ctx["qa"]
    os.makedirs(out, exist_ok=True)
    pages = [dict(pg) for pg in spec["pages"]]
    spec = {**spec, "pages": pages}
    images, results, made = [], [], []
    for i, pg in enumerate(pages, 1):
        layout = LAYOUTS.get(pg["layout"])
        if not layout:
            raise engine.SpecError(f"unknown layout {pg['layout']}. Known: {', '.join(LAYOUTS)}")
        pg.setdefault("name", f"{pg['layout']}" if len(pages) == 1 else f"{pg['layout']}-{i:02d}")
        page = layout(spec, pg, i if len(pages) > 1 else None)
        img = page.render()
        made.append(page)
        path = os.path.join(out, f"{slug}-p{i:02d}.png" if len(pages) > 1 else f"{slug}.png")
        img.save(path, optimize=True)
        images.append(img)
        result = qa.check(page.manifest, ctx["rules"], ctx["denylist"], ctx["allow"])
        qa.add(result, qa.spelling_issues(page.manifest, ctx["vocab"]))
        qa.add(result, *qa.brand_issues(img, page.manifest, ctx["palette"], ctx["fonts"], ctx["cfg"]["palette"]))
        qa.add(result, qa.copy_issues(img, ctx["state"]))
        if page.manifest["picture_layer"]:
            result["pictures_used"] = page.manifest["picture_layer"]
        results.append(result)
    qa.add(results[0], qa.howto_issues(spec, [p.manifest for p in made], ctx.get("howto")))
    if len(images) > 1:
        pdf = os.path.join(out, f"{slug}.pdf")
        images[0].save(pdf, save_all=True, append_images=images[1:], resolution=144)
        qa.add(results[0], qa.file_issues(pdf, ctx["cfg"]))
    else:
        qa.add(results[0], qa.file_issues(os.path.join(out, f"{slug}.png"), ctx["cfg"]))
    qa.contact_sheet(images, os.path.join(out, f"{slug}-sheet.png"), cols=min(3, len(images)),
                     bg=engine.mix(engine.PAPER, engine.INK, 0.08))
    return spec, made, images, results


def read_check(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def pick(ranked, argv, previous):
    """(name to show, message) or (None, why not)."""
    names = [v["name"] for v in ranked]
    wanted = option(argv, "--version")
    if wanted:
        if wanted not in names:
            return None, f"no version {wanted}. Versions: {', '.join(names)}"
        return wanted, ""
    if "--show-another" in argv:
        if len(ranked) == 1:
            return None, "no other version passed its checks (the spec has no variants)"
        passing = [v["name"] for v in ranked if v["summary"].get("pass")]
        shown = previous.get("shown")
        others = [n for n in passing if n != shown]
        if not others:
            return None, "no other version passed its checks"
        if shown in passing:   # the next one after the version on show, round to the best again
            i = passing.index(shown)
            return (passing[i + 1:] + passing[:i])[0], ""
        return others[0], ""
    return names[0], ""


def main(argv):
    args, skip = [], False
    for i, a in enumerate(argv):
        if skip:
            skip = False
            continue
        if a in VALUE_OPTIONS:
            skip = True
            continue
        if a in FLAG_OPTIONS:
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
    try:
        versions = versions_of(spec)
    except ValueError as exc:
        print(f"Render stopped: {exc}", file=sys.stderr)
        return 2
    for name, vspec in versions:
        resolve_pictures(vspec, spec_dir)
        problem = page_count_problem(vspec)
        if problem:
            print(f"Render stopped: {problem}" + (f" (version {name})" if len(versions) > 1 else ""), file=sys.stderr)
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
    vocab, vocab_note = qa.item_vocab(option(argv, "--item"))
    palette, fonts = qa.kit(engine)
    ctx = {"LAYOUTS": LAYOUTS, "engine": engine, "qa": qa, "rules": rules, "denylist": denylist,
           "allow": tuple(w.lower() for w in spec.get("allow_words", [])), "vocab": vocab,
           "palette": palette, "fonts": fonts, "cfg": qa.config(),
           "howto": qa.item_howto(option(argv, "--item")),
           "state": os.environ.get("LINKEDIN_STATE_DIR") or "linkedin-state"}
    check_path = os.path.join(out, f"{slug}-check.json")
    previous = read_check(check_path)

    try:
        ranked = []
        if len(versions) > 1:   # draw and check every version, then show the best
            for name, vspec in versions:
                folder = os.path.join(out, f"{slug}-versions", name)
                _, _, _, res = render_version(vspec, folder, slug, ctx)
                ranked.append({"name": name, "folder": folder, "summary": qa.summary(res),
                               "look": look_of(vspec)})
            ranked = qa.rank(ranked)
        else:
            ranked = [{"name": versions[0][0], "folder": out, "summary": {}, "look": look_of(versions[0][1])}]
        shown, why = pick(ranked, argv, previous)
        if not shown:
            print(f"Show another: {why}")
            return 3
        chosen = dict(versions)[shown]
        chosen, made, images, results = render_version(chosen, out, slug, ctx)
    except (brand.BrandError, engine.SpecError) as exc:
        print(f"Render stopped: {exc}", file=sys.stderr)
        return 2
    pages = chosen["pages"]
    page = made[-1]
    print(f"Brand: {engine.BRAND['source']} (preset {engine.BRAND['preset']})")
    if vocab_note:
        print(f"QA note: {vocab_note}")
    ok = qa.report(results, os.path.join(out, f"{slug}-qa.json"))
    write_check(check_path, slug, ranked, shown, results, previous, argv, ctx["cfg"], vocab_note, qa)
    if motion_wanted(argv, chosen, qa):
        if len(pages) == 1:
            ok = make_loop(page, images[0], out, slug, option(argv, "--seconds"), engine) and ok
        elif is_carousel(chosen):
            shots = list(zip(made, images))
            if pages[0]["layout"] == "cover":   # the video's cover has no swipe cue
                vc = LAYOUTS["cover"](chosen, {**pages[0], "swipe_cue": False}, 1)
                shots[0] = (vc, vc.render())
            ok = make_slides(shots, chosen, out, slug, option(argv, "--seconds"), engine, argv) and ok
    return 0 if ok else 1


def write_check(path, slug, ranked, shown, results, previous, argv, cfg, note, qa):
    """<slug>-check.json: which version is on show, how each version did, and the try count.

    A fresh render after a failed check is the next try; "show another" and --version
    don't count as tries. At max_tries the designer stops and shows the owner the issues;
    the render after that starts a new count."""
    result = qa.summary(results)
    choosing = "--show-another" in argv or option(argv, "--version")
    if choosing:
        attempt = previous.get("attempt", 1)
    elif previous and not previous.get("pass", True) and not previous.get("gave_up"):
        attempt = previous.get("attempt", 1) + 1
    else:
        attempt = 1
    max_tries = int(cfg.get("max_tries", 3))
    if len(ranked) == 1:
        ranked[0]["summary"] = result
    gave_up = not result["pass"] and attempt >= max_tries
    others = [v["name"] for v in ranked if v["name"] != shown and v["summary"].get("pass")]
    data = {"slug": slug, "shown": shown, "pass": result["pass"],
            "issues": [f"{r['page']}: {i}" for r in results for i in r["issues"]],
            "warnings": [f"{r['page']}: {w}" for r in results for w in r.get("warnings", [])],
            "attempt": attempt, "max_tries": max_tries,
            "gave_up": gave_up, "other_passing": others,
            # True when the owner asked for this version ("show another" or --version), so the
            # design learning can count it as their pick over the best-ranked one
            "chosen_by_owner": bool(choosing) and len(ranked) > 1 and shown != ranked[0]["name"],
            "versions": [{"name": v["name"], "folder": v["folder"], "look": v.get("look", {}),
                          **v["summary"]} for v in ranked]}
    if note:
        data["note"] = note
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    if len(ranked) > 1:
        print(f"Versions: {', '.join(v['name'] + (' PASS' if v['summary'].get('pass') else ' FAIL') for v in ranked)}"
              f"; showing {shown}" + (f"; other passing: {', '.join(others)}" if others else ""))
    if result["pass"]:
        return
    if gave_up:
        print(f"Tries used up ({attempt} of {max_tries}): stop and show the owner these issues.")
    else:
        print(f"Fix the issues and render again (try {attempt} of {max_tries}).")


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
    texts = [" ".join(x["text"] for x in page.manifest["texts"]) for page, _ in shots]
    end = "close page"
    if (spec["pages"][-1].get("layout") != "close"):
        frames.append(frames[0])     # no closing page: the cover comes back as the end slide
        texts.append("")             # nothing is read over the cover's return
        end = "cover again"
    if voice_data:
        voice_data["page_texts"] = texts   # so each line is read over the slide that shows it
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
    try:  # run on the state folder's private Python if this one lacks the picture libraries
        import core_path  # noqa: E402
        sys.path.insert(0, str(core_path.scripts_dir()))
        import tools_env  # noqa: E402
        tools_env.reexec_if_needed()
    except ImportError:
        pass
    sys.exit(main(sys.argv[1:]))
