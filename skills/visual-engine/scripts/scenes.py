"""Illustrated scenes: one picture that carries the whole idea of a post.

Each scene draws into a box on a Page (x, y, w, h) and adds its own labels with real
brand fonts. Scenes are drawn for this repo; no third-party art.

  road       AI output travels a winding road through checkpoints to the client (process, checklist)
  inspect    a magnifier over a document finds the one line that is wrong (risk, hidden flaw)
  compare    two short lanes side by side: as is vs better (before / after, myth / fact)
  filter     many outputs pour in, a filter lets one checked item through (prioritise, review gate)
  strip      a compact left-to-right chain of icons with arrows (cover pages, summaries)
"""
from engine import INK, GRAPHITE, SIGNAL, TINTS, PAPER, stamp
from icons import icon, LIGHT

TINT_ORDER = ["clay", "sky", "sage", "sand", "stone"]


def tint(i):
    return TINTS[TINT_ORDER[i % len(TINT_ORDER)]]


def _arrow(p, x1, y1, x2, y2, color=INK, sw=3):
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2 - 14 * math.cos(a), y2 - 14 * math.sin(a)
    l = (hx + 8 * math.cos(a + math.pi / 2), hy + 8 * math.sin(a + math.pi / 2))
    r = (hx + 8 * math.cos(a - math.pi / 2), hy + 8 * math.sin(a - math.pi / 2))
    p.add(f'<path d="M{x1} {y1}L{x2} {y2}M{l[0]:.1f} {l[1]:.1f}L{x2} {y2}L{r[0]:.1f} {r[1]:.1f}" fill="none" '
          f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>')


def road(p, x, y, w, h, steps, start=("report", "DRAFT"), end=("person", "READER"),
         stamp_text=None, label_size=27):
    """steps: list of (icon, label) up to 6. Rows of 2 checkpoints, serpentine."""
    n = len(steps)
    rows = 3 if n > 4 else 2
    ys0, ys1 = y + 80, y + h - 170
    row_gap = (ys1 - ys0) / (rows - 1)
    ys = [ys0 + i * row_gap for i in range(rows)]
    turn = row_gap / 2
    left, right = x + turn + 24, x + w - turn - 24
    # road path
    d = f"M{left} {ys[0]}"
    for i in range(rows - 1):
        if i % 2 == 0:
            d += f" L{right} {ys[i]} A{turn} {turn} 0 0 1 {right} {ys[i + 1]}"
        else:
            d += f" L{left} {ys[i]} A{turn} {turn} 0 0 0 {left} {ys[i + 1]}"
    last_dir_right = (rows - 1) % 2 == 0
    chevrons = []
    for i in range(rows - 1):
        ax = right + turn if i % 2 == 0 else left - turn
        ay = (ys[i] + ys[i + 1]) / 2
        chevrons.append(f'<path d="M{ax - 12} {ay - 7}L{ax} {ay + 7}L{ax + 12} {ay - 7}" fill="none" '
                        f'stroke="{INK}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    end_x = right if last_dir_right else left
    d += f" L{end_x} {ys[-1]}"
    p.add(f'<path d="{d}" fill="none" stroke="{TINTS["sand"]}" stroke-width="46" stroke-linecap="round" '
          f'stroke-linejoin="round"/>'
          f'<path d="{d}" fill="none" stroke="{LIGHT}" stroke-width="3" stroke-dasharray="16 14" '
          f'stroke-linecap="round"/>' + "".join(chevrons), picture=True)
    # checkpoint positions: spread along rows (first row starts after the start icon, last row ends before the end icon)
    slots = []
    per_row = [0] * rows
    for i in range(n):
        per_row[min(i * rows // n, rows - 1)] += 1
    idx = 0
    for r in range(rows):
        k = per_row[r]
        lo = left + (110 if r == 0 else 40)
        hi = right - (170 if r == rows - 1 else 40)
        xs = [lo + (hi - lo) * (j + 0.5) / k for j in range(k)] if k else []
        if r % 2 == 1:
            xs = xs[::-1]
        if r == rows - 1 and not last_dir_right:
            pass
        for cx in xs:
            slots.append((cx, ys[r]))
            idx += 1
    if rows == 3 and not last_dir_right:
        pass
    R = 60
    for i, ((ic, label), (cx, cy)) in enumerate(zip(steps, slots)):
        p.add(f'<circle cx="{cx}" cy="{cy}" r="{R + 6}" fill="{p.bg}"/>'
              f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="{LIGHT}" stroke="{INK}" stroke-width="3"/>')
        p.place(icon(ic, INK, tint(i)), cx - 44, cy - 44, 88, 88, (64, 64))
        lw = p.measure_para(label, 230, "sans_sb", label_size, 1.15)
        p.para(cx - 115, cy + R + 14, label, 230, "sans_sb", label_size, INK, kind="label", leading=1.15,
               align="center")
    # start and end
    sic, slab = start
    sx, sy = left - 20, ys[0]
    p.add(f'<circle cx="{sx}" cy="{sy}" r="78" fill="{p.bg}"/>')
    p.place(icon(sic, INK, TINTS["clay"], SIGNAL if False else None), sx - 72, sy - 76, 144, 144, (64, 64))
    p.text(sx, sy + 76, slab, "mono", 20, GRAPHITE, kind="meta", anchor="ma", tracking=3)
    eic, elab = end
    ex, ey = end_x + (40 if last_dir_right else -40), ys[-1]
    p.add(f'<circle cx="{ex}" cy="{ey}" r="80" fill="{p.bg}"/>')
    p.place(icon(eic, INK, TINTS["sky"]), ex - 74, ey - 82, 148, 148, (64, 64))
    p.text(ex, ey + 74, elab, "mono", 20, GRAPHITE, kind="meta", anchor="ma", tracking=3)
    if stamp_text is not False:
        stamp(p, ex - (170 if last_dir_right else -170), ey, 64, *(stamp_text or (None, None)))
    return slots


def inspect(p, x, y, w, h, flaw_label="The line that is wrong", lines=7):
    """A document with one highlighted line under a magnifier."""
    dw, dh = min(w * 0.62, 560), h * 0.92
    dx, dy = x + 20, y + (h - dh) / 2
    p.add(f'<circle cx="{dx + dw * 0.55}" cy="{dy + dh * 0.5}" r="{dh * 0.5}" fill="{TINTS["clay"]}"/>', picture=True)
    p.add(f'<path d="M{dx} {dy}h{dw - 70}l70 70v{dh - 70}H{dx}z" fill="{LIGHT}" stroke="{INK}" stroke-width="4" '
          f'stroke-linejoin="round"/><path d="M{dx + dw - 70} {dy}v70h70" fill="none" stroke="{INK}" stroke-width="4" '
          f'stroke-linejoin="round"/>')
    gap = (dh - 160) / lines
    bad = lines // 2
    for i in range(lines):
        ly = dy + 110 + i * gap
        lw = dw - 110 - (60 if i % 3 == 2 else 0)
        col = SIGNAL if i == bad else INK
        sw = 9 if i == bad else 7
        p.add(f'<path d="M{dx + 55} {ly}h{lw}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" '
              f'opacity="{1 if i == bad else 0.85}"/>', signal=(i == bad))
    # magnifier over the bad line
    by = dy + 110 + bad * gap
    mx, my, mr = dx + dw * 0.62, by, 120
    p.add(f'<circle cx="{mx}" cy="{my}" r="{mr}" fill="{LIGHT}" fill-opacity="0.55" stroke="{INK}" stroke-width="10"/>'
          f'<path d="M{mx + mr * 0.72} {my + mr * 0.72}l{mr * 0.8} {mr * 0.8}" stroke="{INK}" stroke-width="26" '
          f'stroke-linecap="round"/>')
    # annotation leader
    ax = mx + mr + 30
    p.add(f'<path d="M{mx + mr - 4} {my - 30}C{ax} {my - 120} {ax + 40} {my - 150} {ax + 70} {my - 150}" fill="none" '
          f'stroke="{GRAPHITE}" stroke-width="2.5" stroke-dasharray="6 6"/>')
    p.para(ax + 80, my - 190, flaw_label, x + w - ax - 80, "sans_sb", 28, INK, kind="label", leading=1.2)


def compare(p, x, y, w, h, left, right, left_title="AS IS", right_title="BETTER"):
    """left/right: list of icon names forming a lane each. The right lane ends with the stamp."""
    colw = (w - 40) / 2
    for k, (chain, title) in enumerate(((left, left_title), (right, right_title))):
        cx0 = x + k * (colw + 40)
        p.add(f'<rect x="{cx0}" y="{y}" width="{colw}" height="{h}" rx="18" fill="{TINTS["stone"] if k == 0 else TINTS["sage"]}" '
              f'fill-opacity="0.55"/>', picture=True)
        p.text(cx0 + 32, y + 28, title, "mono", 22, INK, kind="meta", tracking=3)
        step = (h - 120) / len(chain)
        for i, (ic, label) in enumerate(chain):
            cy = y + 90 + i * step
            p.place(icon(ic, INK, tint(i + k)), cx0 + 24, cy, 140, 140, (64, 64))
            p.para(cx0 + 180, cy + 34, label, colw - 200, "sans_m", 30, INK, kind="label", leading=1.2)
            if i < len(chain) - 1:
                _arrow(p, cx0 + 94, cy + 150, cx0 + 94, cy + step - 8, GRAPHITE, 3)


def filter_scene(p, x, y, w, h, top_label="Everything AI produces", bottom_label="What reaches a decision"):
    """Many outputs pour into a filter; one signed item comes out. Scales to fit the box."""
    s = min(1.0, h / 800, w / 720)
    cx = x + w / 2
    y0 = y + (h - 800 * s) / 2
    p.add(f'<circle cx="{cx}" cy="{y0 + 400 * s}" r="{330 * s}" fill="{TINTS["sky"]}" fill-opacity="0.7"/>',
          picture=True)
    p.text(cx, y0, top_label, "sans_sb", 30, INK, kind="label", anchor="ma")
    sz = 120 * s
    for i, (dx, dy, rot) in enumerate(((-230, 40, -14), (-120, 6, -6), (0, -8, 3), (120, 8, 9), (230, 42, 15))):
        ix, iy = cx + dx * s - sz / 2, y0 + (70 + dy) * s
        p.add(f'<g transform="rotate({rot} {ix + sz / 2} {iy + sz / 2})"><svg x="{ix}" y="{iy}" width="{sz}" '
              f'height="{sz}" viewBox="0 0 64 64">{icon("ai_output", INK, tint(i))}</svg></g>')
    fy = y0 + 250 * s
    def X(v):
        return cx + v * s
    def Y(v):
        return fy + v * s
    p.add(f'<path d="M{X(-270)} {Y(0)}H{X(270)}L{X(58)} {Y(200)}V{Y(280)}H{X(-58)}V{Y(200)}Z" '
          f'fill="{LIGHT}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>')
    p.add(f'<path d="M{X(-205)} {Y(45)}H{X(205)}M{X(-140)} {Y(105)}H{X(140)}" stroke="{GRAPHITE}" '
          f'stroke-width="3" stroke-dasharray="10 10"/>')
    _arrow(p, cx, Y(292), cx, Y(330), INK, 4)
    p.place(icon("signoff", INK, TINTS["clay"], SIGNAL), cx - 90 * s, Y(335), 180 * s, 180 * s, (64, 64), signal=True)
    p.text(cx, Y(518), bottom_label, "sans_sb", 30, INK, kind="label", anchor="ma")


def strip(p, x, y, w, items, size=150, label_size=24, accent_last=False):
    """items: list of (icon, label). Left-to-right chain with arrows."""
    n = len(items)
    gap = (w - n * size) / max(n - 1, 1)
    for i, (ic, label) in enumerate(items):
        ix = x + i * (size + gap)
        acc = SIGNAL if (accent_last and i == n - 1) else None
        p.place(icon(ic, INK, tint(i), acc), ix, y, size, size, (64, 64), signal=bool(acc))
        if label:
            p.text(ix + size / 2, y + size + 12, label, "mono", label_size, GRAPHITE, kind="meta", anchor="ma",
                   tracking=2)
        if i < n - 1:
            _arrow(p, ix + size + 10, y + size / 2, ix + size + gap - 10, y + size / 2, INK, 4)


SCENES = {"road": road, "inspect": inspect, "compare": compare, "filter": filter_scene, "strip": strip}
