"""Original spot-icon set for the visual engine (drawn for this repo, no third-party art).

Style: ink line drawing (round caps, 3 unit stroke on a 64 grid) sitting on a soft tint blob,
like the spot illustrations in an editorial report. Every icon names one concrete object,
so it reads in under a second. Deliberately absent: lightbulbs, rockets, gears, targets,
robots, brains, circuit boards (see the anti-generic list).

icon(name, ink, tint, accent) returns SVG markup in a 64 x 64 viewBox.
"""

from engine import SURFACE as LIGHT, INK as _INK, TINTS as _TINTS  # noqa: E402


def _s(ink, w=3):
    return f'fill="none" stroke="{ink}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"'


def _doc(ink, x=14, y=8, w=32, h=44, fold=9, fill=LIGHT):
    return (f'<path d="M{x} {y}h{w - fold}l{fold} {fold}v{h - fold}H{x}z" fill="{fill}" stroke="{ink}" '
            f'stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="M{x + w - fold} {y}v{fold}h{fold}" {_s(ink)}/>')


def _lines(ink, x, y, n, w, gap=7):
    return "".join(f'<path d="M{x} {y + i * gap}h{w - (8 if i == n - 1 else 0)}" {_s(ink, 2.6)}/>' for i in range(n))


def _blob(tint, cx=36, cy=34, r=24):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{tint}"/>'


def source(ink, tint, accent):
    return (_blob(tint) + _doc(ink) + _lines(ink, 20, 24, 3, 18) +
            f'<circle cx="46" cy="46" r="11" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M42 49l8-8M41.5 44.5l-1 1a3.2 3.2 0 0 0 4.5 4.5l1-1M50.5 47.5l1-1a3.2 3.2 0 0 0-4.5-4.5l-1 1" {_s(ink, 2.4)}/>')


def assumption(ink, tint, accent):
    return (_blob(tint) +
            '<g transform="rotate(-6 32 32)">'
            f'<rect x="13" y="13" width="38" height="38" rx="2" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M13 21h38" {_s(ink, 2)}/>'
            f'<path d="M26.5 29.5a5.5 5.5 0 1 1 7.8 5c-1.6.8-2.3 1.8-2.3 3.5v1" {_s(ink)}/>'
            f'<circle cx="32" cy="44.5" r="1.9" fill="{ink}"/></g>')


def missing(ink, tint, accent):
    return (_blob(tint) +
            f'<rect x="10" y="12" width="19" height="19" rx="2" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<rect x="35" y="12" width="19" height="19" rx="2" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<rect x="10" y="37" width="19" height="19" rx="2" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<rect x="35" y="37" width="19" height="19" rx="2" fill="none" stroke="{accent or ink}" '
            f'stroke-width="3" stroke-dasharray="4 4"/>')


def risk(ink, tint, accent):
    return (_blob(tint) +
            f'<path d="M32 7l20 8v15c0 13-8.5 22-20 27C20.5 52 12 43 12 30V15z" fill="{LIGHT}" stroke="{ink}" '
            f'stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="M32 20v14" {_s(accent or ink, 3.6)}/><circle cx="32" cy="42" r="2.4" fill="{accent or ink}"/>')


def signoff(ink, tint, accent):
    return (_blob(tint, 30, 36) +
            f'<path d="M8 46c5-9 8-12 10-7s2 9 6 3 5-11 8-6 1 8 5 6 4-5 7-3" {_s(accent or ink, 3)}/>'
            f'<path d="M8 54h46" {_s(ink, 2.4)}/>'
            f'<g transform="rotate(40 46 22)"><rect x="42" y="2" width="9" height="30" rx="2" fill="{LIGHT}" '
            f'stroke="{ink}" stroke-width="3"/><path d="M42 32l4.5 8 4.5-8" fill="{LIGHT}" stroke="{ink}" '
            f'stroke-width="3" stroke-linejoin="round"/><path d="M42 9h9" {_s(ink, 2.4)}/></g>')


def magnifier(ink, tint, accent):
    return (_blob(tint, 30, 30, 22) +
            f'<circle cx="27" cy="27" r="15" fill="{LIGHT}" stroke="{ink}" stroke-width="3.2"/>'
            f'<path d="M38 38l15 15" {_s(ink, 6)}/>' + _lines(ink, 20, 23, 2, 14))


def ai_output(ink, tint, accent):
    star = "M0-11C1 -3 3-1 11 0C3 1 1 3 0 11C-1 3-3 1-11 0C-3-1-1-3 0-11z"
    return (_blob(tint) + _doc(ink, 12, 12, 32, 44) + _lines(ink, 18, 29, 3, 18) +
            f'<path transform="translate(48 15)" d="{star}" fill="{accent or ink}"/>'
            f'<path transform="translate(56 30) scale(.45)" d="{star}" fill="{ink}"/>')


def person(ink, tint, accent):
    return (_blob(tint) + f'<circle cx="32" cy="22" r="9" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M15 54c0-10 7.6-17 17-17s17 7 17 17z" fill="{LIGHT}" stroke="{ink}" stroke-width="3" '
            f'stroke-linejoin="round"/>')


def team(ink, tint, accent):
    one = lambda cx, cy, s: (f'<circle cx="{cx}" cy="{cy}" r="{6 * s}" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
                             f'<path d="M{cx - 11 * s} {cy + 22 * s}c0-7 5-12 {11 * s}-12s{11 * s} 5 {11 * s} 12z" '
                             f'fill="{LIGHT}" stroke="{ink}" stroke-width="3" stroke-linejoin="round"/>')
    return _blob(tint) + one(17, 24, .85) + one(47, 24, .85) + one(32, 30, 1)


def gate(ink, tint, accent):
    return (_blob(tint, 32, 36) +
            f'<rect x="8" y="22" width="7" height="34" rx="1.5" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<rect x="49" y="22" width="7" height="34" rx="1.5" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<rect x="12" y="31" width="40" height="8" rx="1.5" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M20 31l-6 8M30 31l-6 8M40 31l-6 8M50 31l-6 8" {_s(accent or ink, 2.6)}/>'
            f'<path d="M4 56h56" {_s(ink, 2.4)}/>')


def client(ink, tint, accent):
    return (_blob(tint) +
            f'<path d="M14 56V18l18-8 18 8v38" fill="{LIGHT}" stroke="{ink}" stroke-width="3" stroke-linejoin="round"/>'
            + "".join(f'<rect x="{x}" y="{y}" width="6" height="6" fill="{ink}"/>'
                      for x in (21, 29, 37) for y in (24, 34)) +
            f'<rect x="28" y="44" width="8" height="12" fill="none" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M8 56h48" {_s(ink, 2.4)}/>')


def leader(ink, tint, accent):
    """A decision maker at a table: person + document."""
    return (_blob(tint) + f'<circle cx="24" cy="20" r="8" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M9 50c0-9 6.7-15 15-15s15 6 15 15" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M6 50h52" {_s(ink, 3)}/>' + _doc(ink, 36, 26, 20, 22, 6))


def checklist(ink, tint, accent):
    return (_blob(tint) +
            f'<rect x="14" y="10" width="36" height="46" rx="3" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<rect x="24" y="6" width="16" height="8" rx="2" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            + "".join(f'<path d="M20 {y}l3 3 5-6" {_s(accent if i == 0 and accent else ink, 2.6)}/>'
                      f'<path d="M32 {y + 1}h12" {_s(ink, 2.6)}/>' for i, y in enumerate((24, 34, 44))))


def stack(ink, tint, accent):
    return (_blob(tint) + _doc(ink, 22, 6, 28, 36, 7) + _doc(ink, 17, 13, 28, 36, 7) + _doc(ink, 12, 20, 28, 36, 7)
            + _lines(ink, 17, 36, 2, 16))


def chat(ink, tint, accent):
    return (_blob(tint) +
            f'<path d="M10 14h44v28H30l-10 9v-9H10z" fill="{LIGHT}" stroke="{ink}" stroke-width="3" stroke-linejoin="round"/>'
            + _lines(ink, 18, 24, 2, 26, 8))


def clock(ink, tint, accent):
    return (_blob(tint) + f'<circle cx="32" cy="32" r="21" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M32 19v13l9 6" {_s(accent or ink, 3)}/>')


def lock(ink, tint, accent):
    return (_blob(tint) + f'<path d="M22 28v-7a10 10 0 0 1 20 0v7" {_s(ink, 3)}/>'
            f'<rect x="15" y="28" width="34" height="27" rx="3" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<circle cx="32" cy="40" r="3" fill="{ink}"/><path d="M32 42v6" {_s(ink, 3)}/>')


def eye(ink, tint, accent):
    return (_blob(tint) + f'<path d="M6 32c7-11 16-16 26-16s19 5 26 16c-7 11-16 16-26 16S13 43 6 32z" fill="{LIGHT}" '
            f'stroke="{ink}" stroke-width="3" stroke-linejoin="round"/>'
            f'<circle cx="32" cy="32" r="8" fill="{ink}"/><circle cx="35" cy="29" r="2.4" fill="{LIGHT}"/>')


def flag(ink, tint, accent):
    return (_blob(tint) + f'<path d="M16 58V8" {_s(ink, 3.2)}/>'
            f'<path d="M16 10h32l-7 10 7 10H16z" fill="{accent or LIGHT}" stroke="{ink}" stroke-width="3" '
            f'stroke-linejoin="round"/>')


def handoff(ink, tint, accent):
    """A document passing from one tray to the next."""
    return (_blob(tint) + f'<path d="M4 46h22v9H4zM38 46h22v9H38z" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M15 40C15 22 27 14 40 16" {_s(ink, 2.6)}/><path d="M43 40V30" {_s(ink, 2.6)}/>'
            f'<path d="M38 35l5 6 5-6" {_s(ink, 2.6)}/>' + _doc(ink, 34, 6, 18, 22, 6))


def code(ink, tint, accent):
    return (_blob(tint) + f'<rect x="8" y="12" width="48" height="38" rx="3" fill="{LIGHT}" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M8 20h48" {_s(ink, 2.4)}/><path d="M22 29l-6 6 6 6M42 29l6 6-6 6M35 27l-6 16" {_s(ink, 2.8)}/>')


def report(ink, tint, accent):
    return (_blob(tint) + _doc(ink) + f'<path d="M20 44V36M26 44V30M32 44V33M38 44V26" {_s(ink, 3.4)}/>'
            + _lines(ink, 20, 18, 1, 14))


ICONS = {f.__name__: f for f in (source, assumption, missing, risk, signoff, magnifier, ai_output, person, team,
                                 gate, client, leader, checklist, stack, chat, clock, lock, eye, flag, handoff,
                                 code, report)}


def icon(name, ink=None, tint=None, accent=None):
    ink = ink or _INK
    tint = tint or _TINTS["sand"]
    if name not in ICONS:
        raise SystemExit(f"Unknown icon '{name}'. Known: {', '.join(sorted(ICONS))}")
    return ICONS[name](ink, tint, accent)
