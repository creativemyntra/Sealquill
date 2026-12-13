"""Page layouts. Every layout is picture-first: a scene or a large icon carries the idea,
and the words are cut to what the picture cannot say.

Canvas sizes: LinkedIn 1080 x 1350 (4:5). Ebook pages 1240 x 1754 (A4 at 150 dpi).
"""
from engine import Page, SpecError, chrome, stamp, panel, M, INK, GRAPHITE, SIGNAL, TINTS, HAIR, AUTHOR, HEADER
from icons import icon, LIGHT
import scenes

W, H = 1080, 1350
EW, EH = 1240, 1754


def _series(spec, key, default=""):
    return spec.get("series", {}).get(key, default)


def _chrome(p, spec, page_no=None):
    chrome(p, _series(spec, "header_left", HEADER), _series(spec, "header_right"),
           _series(spec, "footer_left", AUTHOR), _series(spec, "footer_right"), page_no)


def _headline(p, x, y, text, maxw, size, kind="headline", color=None):
    return p.para(x, y, text, maxw, "display", size, color or p.c["INK"], kind=kind, leading=1.02,
                  italic_role="display_i")


def _kicker(p, y, text):
    p.text(M, y, text, "mono", 22, p.c["GRAPHITE"], kind="meta", tracking=3, upper=True)


def _scene(p, sc, x, y, w, h):
    kind = sc["type"]
    args = {k: v for k, v in sc.items() if k != "type"}
    if kind == "road":
        args["steps"] = [tuple(s) for s in args["steps"]]
        for k in ("start", "end", "stamp_text"):
            if k in args and args[k]:
                args[k] = tuple(args[k])
        return scenes.road(p, x, y, w, h, **args)
    if kind == "agent_hub":
        args["nodes"] = [tuple(s) for s in args["nodes"]]
        if args.get("core"):
            args["core"] = tuple(args["core"])
        if isinstance(args.get("stamp_text"), list):
            args["stamp_text"] = tuple(args["stamp_text"])
        return scenes.agent_hub(p, x, y, w, h, **args)
    if kind == "inspect":
        return scenes.inspect(p, x, y, w, h, **args)
    if kind == "compare":
        return scenes.compare(p, x, y, w, h, [tuple(a) for a in args.pop("left")],
                              [tuple(a) for a in args.pop("right")], **args)
    if kind == "filter":
        return scenes.filter_scene(p, x, y, w, h, **args)
    if kind == "strip":
        return scenes.strip(p, x, y, w, [tuple(a) for a in args.pop("items")], **args)
    if kind in ("agent_loop", "orchestrate", "pipeline", "dashboard"):
        for key in ("stages", "agents"):
            if key in args:
                args[key] = [tuple(a) for a in args[key]]
        for key in ("center", "lead", "end"):
            if key in args:
                args[key] = tuple(args[key])
        return scenes.SCENES[kind](p, x, y, w, h, **args)
    raise SpecError(f"Unknown scene {kind}. Known: {', '.join(scenes.SCENES)}")


def _picture(p, pic, x, y, w, h):
    """The picture layer: a supplied picture in the scene box, or behind the whole page."""
    if pic.get("box") == "full":
        return p.picture(pic["file"], 0, 0, p.w, p.h, pic.get("fit", "cover"), 0, pic.get("provenance"),
                         scrim=pic.get("scrim", 0.82))
    return p.picture(pic["file"], x, y, w, h, pic.get("fit", "cover"), pic.get("radius", 24),
                     pic.get("provenance"), scrim=pic.get("scrim", 0.0))


def _visual(p, pg, x, y, w, h):
    """What fills the picture box: a supplied picture, a code scene, or a picture with a scene drawn over it."""
    if pg.get("picture"):
        _picture(p, pg["picture"], x, y, w, h)
    if pg.get("scene"):
        _scene(p, pg["scene"], x, y, w, h)
    if not pg.get("picture") and not pg.get("scene"):
        raise SpecError(f"Page {pg.get('name', '')} needs a scene or a picture.")


# ------------------------------------------------------------ single post image
def metaphor(spec, pg, n=None):
    """One picture, one headline, one takeaway."""
    p = Page(W, H, spec.get("dark", False), name=pg.get("name", "metaphor"))
    p.manifest["kind"] = "single"
    _chrome(p, spec)
    _kicker(p, 132, pg.get("kicker", ""))
    hh = _headline(p, M, 172, pg["headline"], W - 2 * M, pg.get("headline_size", 80))
    top = 172 + hh + 36
    bottom = H - 96 - (170 if pg.get("takeaway") else 40)
    _visual(p, pg, M, top, W - 2 * M, bottom - top)
    if pg.get("takeaway"):
        p.line(M, H - 214, M + 60, H - 214, p.c["INK"], 3)
        p.para(M, H - 194, pg["takeaway"], W - 2 * M - 40, "sans_m", 32, p.c["INK"], kind="body", leading=1.25)
    return p


# ------------------------------------------------------------ explainer / infographic
def steps(spec, pg, n=None):
    """Numbered-free step list: each row = large icon tile + short title + one line."""
    p = Page(W, H, spec.get("dark", False), name=pg.get("name", "steps"))
    p.manifest["kind"] = "explainer"
    _chrome(p, spec)
    _kicker(p, 132, pg.get("kicker", ""))
    hh = _headline(p, M, 172, pg["headline"], W - 2 * M, pg.get("headline_size", 74))
    rows = pg["steps"]
    top = 172 + hh + 40
    bottom = H - 96 - (110 if pg.get("closing") else 30)
    rh = (bottom - top) / len(rows)
    tile = min(132, rh - 22)
    for i, (ic, title, note) in enumerate(rows):
        ry = top + i * rh
        p.line(M, ry, W - M, ry, p.c["HAIR"], 2)
        ty = ry + (rh - tile) / 2
        p.place(icon(ic, INK, scenes.tint(i)), M, ty, tile, tile, (64, 64))
        tx = M + tile + 36
        th = p.measure_para(title, W - M - tx, "sans_sb", 36, 1.15)
        nh = p.measure_para(note, W - M - tx, "sans", 28, 1.3) if note else 0
        cy = ry + (rh - th - nh - 8) / 2
        p.para(tx, cy, title, W - M - tx, "sans_sb", 36, p.c["INK"], kind="label", leading=1.15)
        if note:
            p.para(tx, cy + th + 8, note, W - M - tx, "sans", 28, p.c["GRAPHITE"], kind="body", leading=1.3)
    p.line(M, bottom, W - M, bottom, p.c["INK"], 2)
    if pg.get("closing"):
        p.para(M, bottom + 26, pg["closing"], W - 2 * M - 240, "display_i", 44, p.c["INK"], kind="body", leading=1.05)
    if pg.get("stamp"):
        stamp(p, W - M - 80, bottom + 50, 62, *pg["stamp"])
    return p


def flow(spec, pg, n=None):
    """Explainer built around a scene (road, filter, compare, inspect)."""
    return metaphor(spec, pg, n)


# ------------------------------------------------------------ carousel pages
def cover(spec, pg, n=None):
    p = Page(W, H, spec.get("dark", False), name=pg.get("name", "cover"))
    p.manifest["kind"] = "carousel"
    _chrome(p, spec)
    _kicker(p, 150, pg.get("kicker", ""))
    hh = _headline(p, M, 196, pg["headline"], W - 2 * M, pg.get("headline_size", 128))
    if pg.get("strip"):
        sy = 196 + hh + 110
        panel(p, M, sy - 50, W - 2 * M, 360, TINTS["stone"], r=24, opacity=0.5)
        scenes.strip(p, M + 50, sy, W - 2 * M - 100, [tuple(a) for a in pg["strip"]], size=210, label_size=22)
    if pg.get("sub"):
        p.para(M, (196 + hh + 110 + 370) if pg.get("strip") else 1040, pg["sub"], W - 2 * M - 200, "sans_m", 36, p.c["INK"], kind="body", leading=1.25)
    # swipe cue (left off the slide video's cover, where nobody swipes)
    if pg.get("swipe_cue", True):
        p.text(W - M - 96, 1166, "SWIPE", "mono", 22, p.c["INK"], kind="meta", anchor="ra", tracking=3)
        scenes._arrow(p, W - M - 80, 1180, W - M, 1180, p.c["INK"], 4)
    return p


def _progress(p, i, n, y):
    for k in range(n):
        x = M + k * 34
        if k == i:
            p.add(f'<rect x="{x}" y="{y}" width="24" height="10" rx="5" fill="{p.c["INK"]}"/>')
        else:
            p.add(f'<rect x="{x}" y="{y}" width="24" height="10" rx="5" fill="none" stroke="{p.c["INK"]}" '
                  f'stroke-width="2"/>')


def point(spec, pg, n=None):
    """One idea per page: big picture, a question-style title, one or two lines."""
    p = Page(W, H, spec.get("dark", False), name=pg.get("name", "point"))
    p.manifest["kind"] = "carousel"
    _chrome(p, spec, n)
    if pg.get("progress"):
        _progress(p, pg["progress"][0], pg["progress"][1], 140)
    _kicker(p, 176, pg.get("tag", ""))
    # picture block
    bx, by, bs = M, 236, 560
    panel(p, bx, by, W - 2 * M, bs, scenes.tint(pg.get("tint", 0)), r=24, opacity=0.45)
    if pg.get("picture"):
        _picture(p, pg["picture"], bx, by, W - 2 * M, bs)
    else:
        p.place(icon(pg["icon"], INK, LIGHT, SIGNAL if pg.get("accent") else None), (W - 440) / 2, by + 60, 440, 440,
                (64, 64), signal=bool(pg.get("accent")))
    p.manifest["pictures"] = max(p.manifest["pictures"], 1)
    ty = by + bs + 56
    th = _headline(p, M, ty, pg["title"], W - 2 * M, pg.get("title_size", 100))
    p.para(M, ty + th + 28, pg["body"], W - 2 * M - 40, "sans", 38, p.c["INK"], kind="body", leading=1.3)
    return p


def scene_page(spec, pg, n=None):
    p = Page(W, H, spec.get("dark", False), name=pg.get("name", "scene"))
    p.manifest["kind"] = "carousel"
    _chrome(p, spec, n)
    _kicker(p, 140, pg.get("tag", ""))
    th = _headline(p, M, 184, pg["title"], W - 2 * M, pg.get("title_size", 80))
    top = 184 + th + 40
    bottom = H - 96 - (150 if pg.get("body") else 40)
    _visual(p, pg, M, top, W - 2 * M, bottom - top)
    if pg.get("body"):
        p.para(M, H - 96 - 130, pg["body"], W - 2 * M - 40, "sans", 32, p.c["INK"], kind="body", leading=1.3)
    return p


def summary(spec, pg, n=None):
    p = Page(W, H, spec.get("dark", False), name=pg.get("name", "summary"))
    p.manifest["kind"] = "carousel"
    _chrome(p, spec, n)
    _kicker(p, 140, pg.get("tag", "THE WHOLE CHECK"))
    th = _headline(p, M, 184, pg["title"], W - 2 * M, pg.get("title_size", 80))
    items = pg["items"]
    top = 184 + th + 50
    cols = 2
    cw = (W - 2 * M - 40) / cols
    rh = 168
    for i, (ic, label) in enumerate(items):
        cx = M + (i % cols) * (cw + 40)
        cy = top + (i // cols) * rh
        if len(items) % 2 == 1 and i == len(items) - 1:
            cx = M + (W - 2 * M - cw) / 2
        p.place(icon(ic, INK, scenes.tint(i)), cx, cy, 128, 128, (64, 64))
        p.para(cx + 150, cy + 30, label, cw - 160, "sans_sb", 32, p.c["INK"], kind="label", leading=1.15)
    if pg.get("tip"):
        ty = top + ((len(items) + 1) // 2) * rh + 30
        bh = p.measure_para(pg["tip"], W - 2 * M - 72, "sans_m", 32, 1.28) + 120
        p.rect(M, ty, W - 2 * M, bh, fill=LIGHT, stroke=p.c["INK"], sw=2, r=16)
        p.text(M + 36, ty + 34, pg.get("tip_label", "START HERE"), "mono", 22, p.c["GRAPHITE"], kind="meta", tracking=3)
        p.para(M + 36, ty + 76, pg["tip"], W - 2 * M - 72, "sans_m", 32, p.c["INK"], kind="body", leading=1.28)
    return p


def close(spec, pg, n=None):
    p = Page(W, H, pg.get("dark", True), name=pg.get("name", "close"))
    p.manifest["kind"] = "carousel"
    _chrome(p, spec, n)
    _kicker(p, 150, pg.get("tag", "OVER TO YOU"))
    th = _headline(p, M, 200, pg["question"], W - 2 * M, pg.get("size", 92), color=p.c["INK"])
    p.place(icon(pg.get("icon", "chat"), INK, TINTS["sand"]), M - 10, 200 + th + 70, 300, 300, (64, 64))
    if pg.get("prompt"):
        p.para(M, H - 96 - 230, pg["prompt"], W - 2 * M - 300, "sans_m", 32, p.c["INK"], kind="body", leading=1.3)
    st = pg.get("stamp", True)     # the brand stamp unless the spec gives lines or false
    if st:
        stamp(p, W - M - 110, H - 96 - 170, 92, *(st if isinstance(st, (list, tuple)) else ()))
    return p


# ------------------------------------------------------------ ebook / lead magnet
def ebook_cover(spec, pg, n=None):
    p = Page(EW, EH, False, name=pg.get("name", "ebook-cover"))
    p.manifest["kind"] = "ebook_cover"
    m = 110
    p.add(f'<rect x="0" y="0" width="{EW}" height="{EH}" fill="{p.c["PAPER"]}"/>')
    p.text(m, 90, pg.get("series", "A FIELD GUIDE"), "mono", 24, p.c["INK"], kind="meta", tracking=4)
    p.text(EW - m, 90, pg.get("edition", ""), "mono", 24, p.c["GRAPHITE"], kind="meta", anchor="ra", tracking=4)
    p.line(m, 134, EW - m, 134, p.c["INK"], 2)
    th = _headline(p, m, 200, pg["title"], EW - 2 * m, pg.get("title_size", 150))
    sh = p.para(m, 200 + th + 50, pg.get("subtitle", ""), EW - 2 * m - 200, "sans_m", 40, p.c["GRAPHITE"],
                kind="body", leading=1.25)
    top = 200 + th + 30 + sh + 70
    # illustration panel
    ph = EH - 260 - top
    p.add(f'<rect x="{m}" y="{top}" width="{EW - 2 * m}" height="{ph}" rx="28" fill="{TINTS["sky"]}" '
          f'fill-opacity="0.5"/>', picture=True)
    ill = pg.get("illustration", ["stack", "magnifier", "signoff"])
    k = len(ill)
    size = min(250, (EW - 2 * m - 300) / k)
    gap = (EW - 2 * m - k * size) / (k + 1)
    for i, ic in enumerate(ill):
        acc = SIGNAL if i == k - 1 else None
        p.place(icon(ic, INK, LIGHT, acc), m + gap + i * (size + gap), top + (ph - size) / 2, size, size, (64, 64),
                signal=bool(acc))
        if i < k - 1:
            ax = m + gap + i * (size + gap) + size
            scenes._arrow(p, ax + 10, top + ph / 2, ax + gap - 10, top + ph / 2, INK, 5)
    p.line(m, EH - 170, EW - m, EH - 170, p.c["INK"], 2)
    p.text(m, EH - 140, pg.get("author", AUTHOR), "mono", 26, p.c["INK"], kind="meta", tracking=4)
    p.text(EW - m, EH - 140, pg.get("tag", ""), "mono", 26, p.c["GRAPHITE"], kind="meta", anchor="ra", tracking=4)
    return p


def ebook_toc(spec, pg, n=None):
    p = Page(EW, EH, False, name=pg.get("name", "ebook-toc"))
    p.manifest["kind"] = "ebook"
    m = 110
    p.text(m, 90, pg.get("running", "CONTENTS"), "mono", 22, p.c["INK"], kind="meta", tracking=4)
    p.line(m, 130, EW - m, 130, p.c["INK"], 2)
    th = _headline(p, m, 190, pg.get("title", "Inside this guide"), EW - 2 * m, 104)
    y = 190 + th + 60
    rh = (EH - 200 - y) / len(pg["entries"])
    for i, (ic, title, note) in enumerate(pg["entries"]):
        ry = y + i * rh
        p.line(m, ry, EW - m, ry, p.c["HAIR"], 2)
        p.place(icon(ic, INK, scenes.tint(i)), m, ry + (rh - 140) / 2, 140, 140, (64, 64))
        p.para(m + 180, ry + rh / 2 - 46, title, EW - 2 * m - 180, "sans_sb", 40, p.c["INK"], kind="label", leading=1.1)
        p.para(m + 180, ry + rh / 2 + 6, note, EW - 2 * m - 180, "sans", 30, p.c["GRAPHITE"], kind="body", leading=1.3)
    p.line(m, EH - 120, EW - m, EH - 120, p.c["INK"], 2)
    p.text(m, EH - 96, _series(spec, "footer_left", AUTHOR), "mono", 22, p.c["INK"], kind="meta", tracking=4)
    return p


def ebook_chapter(spec, pg, n=None):
    p = Page(EW, EH, False, name=pg.get("name", "ebook-chapter"))
    p.manifest["kind"] = "ebook"
    m = 110
    p.text(m, 90, pg.get("part", ""), "mono", 22, p.c["INK"], kind="meta", tracking=4, upper=True)
    p.text(EW - m, 90, pg.get("running", ""), "mono", 22, p.c["GRAPHITE"], kind="meta", anchor="ra", tracking=4, upper=True)
    p.line(m, 130, EW - m, 130, p.c["INK"], 2)
    # chapter opener: icon + title
    p.place(icon(pg["icon"], INK, scenes.tint(pg.get("tint", 0))), m, 180, 220, 220, (64, 64))
    th = _headline(p, m + 260, 200, pg["title"], EW - 2 * m - 260, 88)
    y = max(430, 200 + th + 40)
    body_w = EW - 2 * m
    for para_text in pg.get("paragraphs", []):
        y += p.para(m, y, para_text, body_w, "sans", 31, p.c["INK"], kind="body", leading=1.5) + 28
    if pg.get("callout"):
        co = pg["callout"]
        ch = p.measure_para(co["text"], body_w - 260, "sans_m", 32, 1.35) + 100
        p.rect(m, y + 10, body_w, ch, fill=LIGHT, stroke=p.c["INK"], sw=2, r=16)
        p.place(icon(co.get("icon", "checklist"), INK, TINTS["clay"]), m + 36, y + 10 + (ch - 150) / 2, 150, 150, (64, 64))
        p.text(m + 220, y + 44, co.get("label", "TRY THIS"), "mono", 22, p.c["GRAPHITE"], kind="meta", tracking=3)
        p.para(m + 220, y + 84, co["text"], body_w - 260, "sans_m", 32, p.c["INK"], kind="body", leading=1.35)
        y += ch + 50
    if pg.get("pull_quote"):
        qh = p.measure_para(pg["pull_quote"], body_w - 40, "display_i", 56, 1.08)
        p.add(f'<rect x="{m}" y="{y + 6}" width="8" height="{qh}" fill="{SIGNAL}"/>', signal=True)
        p.para(m + 40, y, pg["pull_quote"], body_w - 40, "display_i", 56, p.c["INK"], kind="body", leading=1.08)
    p.line(m, EH - 120, EW - m, EH - 120, p.c["INK"], 2)
    p.text(m, EH - 96, _series(spec, "footer_left", AUTHOR), "mono", 22, p.c["INK"], kind="meta", tracking=4)
    if _series(spec, "footer_right"):  # progress dots, not page numbers
        p.text(EW - m, EH - 96, _series(spec, "footer_right"), "mono", 22, p.c["GRAPHITE"], kind="meta",
               anchor="ra", tracking=4, upper=True)
    return p


LAYOUTS = {"metaphor": metaphor, "steps": steps, "flow": flow, "cover": cover, "point": point,
           "scene": scene_page, "summary": summary, "close": close, "ebook_cover": ebook_cover,
           "ebook_toc": ebook_toc, "ebook_chapter": ebook_chapter}
