"""Motion loops: turn a finished still into a short MP4 loop that animates its elements.

How it works: the still and its backdrop (the same page with no elements) are compared,
and the rows where they differ become the page's elements, in reading order, top to
bottom. The loop opens on the finished still (so the first frame doubles as the poster),
clears the elements back to the backdrop, brings them in one after another in the
brand's pace, and holds the finished still until the end, so the last frame meets the
first and the loop has no jump. The running header and footer stay in place throughout.

Frames are drawn with Pillow and piped to ffmpeg (H.264, yuv420p, no audio). ffmpeg is
called, never bundled: without it there is no video and the still is used on its own.
Every limit comes from config/video_limits.json, and ffprobe checks the finished file
against it.

Slide videos (carousels): the video opens on the finished cover (the first frame is the
thumbnail), then each page arrives with a swipe, its elements come in the same way as in
a loop, it holds long enough to read, and the video ends on the closing page (or on the
cover again when there is no closing page). A thin marker along the bottom edge shows
how far through the video the viewer is. The length is fitted to the slides-range in
config/video_limits.json.

Usage:
  python3 -I motion.py check <file.mp4> [--loop | --slides]   check any video against the limits
  python3 -I motion.py limits                                 print the limits in use
Loops and slide videos are made by render.py (--motion), which has the stills and backdrops.
"""
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
LIMITS_FILE = HERE.parents[2] / "config" / "video_limits.json"

# Pace: how far apart elements start, how long each takes to arrive, how far it rises,
# and the easing. Calm is slow and soft, lively is quick with a small settle.
PACES = {
    "calm": {"stagger": 0.42, "enter": 0.95, "rise": 18, "ease": "cubic", "clear": 0.7, "open": 1.4,
             "slide": 5.2},
    "steady": {"stagger": 0.28, "enter": 0.7, "rise": 26, "ease": "cubic", "clear": 0.55, "open": 1.1,
               "slide": 4.5},
    "lively": {"stagger": 0.17, "enter": 0.5, "rise": 34, "ease": "back", "clear": 0.4, "open": 0.8,
               "slide": 3.8},
}
FURNITURE = 140     # px from the top and bottom edge: header and footer bands stay put
MERGE_GAP = 14      # rows closer than this belong to one element
MAX_BEATS = 9       # more bands than this are merged, so each beat stays readable
DIFF_FLOOR = 2      # a pixel counts as part of an element when it differs by more than this
CRF_STEPS = (20, 14, 8, 2)  # a mostly still loop can come out under LinkedIn's minimum size


class MotionError(Exception):
    """A loop can't be made (no ffmpeg, a bad setting, or ffmpeg failed)."""


def limits(path=None):
    data = json.loads(pathlib.Path(path or LIMITS_FILE).read_text(encoding="utf-8"))
    return data


def ffmpeg_path():
    return shutil.which("ffmpeg")


def ffprobe_path():
    return shutil.which("ffprobe")


INSTALL_HINT = ("Install ffmpeg to get motion loops (macOS: brew install ffmpeg; Debian or Ubuntu: "
                "sudo apt install ffmpeg; Windows: winget install ffmpeg). Still images work without it.")


# ---------------------------------------------------------------- timeline
def ease(t, kind="cubic"):
    t = min(1.0, max(0.0, t))
    if kind == "back":
        c = 1.4
        u = t - 1
        return 1 + (c + 1) * u ** 3 + c * u ** 2
    return 1 - (1 - t) ** 3


def plan(beats, seconds, fps, pace="steady"):
    """The loop's timeline: when each beat starts and how long the parts last.

    Returns a dict with frames, the open hold, the clear, each beat's start and the
    entrance length, all in frames. Entrances squeeze to fit when there are many beats."""
    if pace not in PACES:
        raise MotionError(f"pace must be one of {', '.join(PACES)}")
    p = PACES[pace]
    frames = int(round(seconds * fps))
    open_f = int(round(p["open"] * fps))
    clear_f = max(1, int(round(p["clear"] * fps)))
    enter_f = max(2, int(round(p["enter"] * fps)))
    stagger_f = max(1, int(round(p["stagger"] * fps)))
    start = open_f + clear_f + int(round(0.15 * fps))
    # the finished still must hold for at least 35% of the loop
    room = int(frames * 0.65) - start - enter_f
    if beats > 1 and stagger_f * (beats - 1) > room:
        stagger_f = max(1, room // (beats - 1))
    starts = [start + i * stagger_f for i in range(beats)]
    done = (starts[-1] if starts else start) + enter_f
    if done > frames - 1:
        raise MotionError(f"{beats} elements don't fit in {seconds} seconds; use a longer loop")
    return {"frames": frames, "open": open_f, "clear": clear_f, "starts": starts, "enter": enter_f,
            "settled": done, "ease": p["ease"], "rise": p["rise"]}


# ---------------------------------------------------------------- elements
def bands(full, base, furniture=FURNITURE):
    """Rows of the still that hold elements, as (top, bottom) pairs, top to bottom.

    Bands inside the top or bottom furniture margin are returned separately; they stay
    on screen for the whole loop."""
    from PIL import Image, ImageChops
    diff = ImageChops.difference(full.convert("RGB"), base.convert("RGB")).convert("L")
    mask = diff.point(lambda v: 255 if v > DIFF_FLOOR else 0)
    rows = mask.resize((1, mask.height), Image.BOX).getdata()
    h = mask.height
    found, top = [], None
    for y, v in enumerate(rows):
        if v and top is None:
            top = y
        elif not v and top is not None:
            found.append([top, y])
            top = None
    if top is not None:
        found.append([top, h])
    merged = []
    for b in found:
        if merged and b[0] - merged[-1][1] < MERGE_GAP:
            merged[-1][1] = b[1]
        else:
            merged.append(b)
    fixed = [b for b in merged if b[1] <= furniture or b[0] >= h - furniture]
    moving = [b for b in merged if b not in fixed]
    while len(moving) > MAX_BEATS:
        gaps = [moving[i + 1][0] - moving[i][1] for i in range(len(moving) - 1)]
        i = gaps.index(min(gaps))
        moving[i:i + 2] = [[moving[i][0], moving[i + 1][1]]]
    return [tuple(b) for b in moving], [tuple(b) for b in fixed], mask


COL_GAP = 28        # columns further apart than this inside one band arrive one after the other
MAX_COLS = 4
COL_DELAY = 0.08    # seconds between columns of one band
TALL = 260          # a band taller than this is a picture: it is wiped in from the top, not lifted
SOFT = 90           # px of soft edge on a wipe


def columns(mask, top, bot, w):
    """Horizontal pieces of one band, left to right, as (x0, x1) pairs."""
    from PIL import Image
    cols = mask.crop((0, top, w, bot)).resize((w, 1), Image.BOX).getdata()
    found, left = [], None
    for x, v in enumerate(cols):
        if v and left is None:
            left = x
        elif not v and left is not None:
            found.append([left, x])
            left = None
    if left is not None:
        found.append([left, w])
    merged = []
    for c in found:
        if merged and c[0] - merged[-1][1] < COL_GAP:
            merged[-1][1] = c[1]
        else:
            merged.append(c)
    while len(merged) > MAX_COLS:
        gaps = [merged[i + 1][0] - merged[i][1] for i in range(len(merged) - 1)]
        i = gaps.index(min(gaps))
        merged[i:i + 2] = [[merged[i][0], merged[i + 1][1]]]
    return [tuple(c) for c in merged] or [(0, w)]


class Scene:
    """One page's elements and how they arrive: shared by loops and slide videos.

    rest is the backdrop with the header and footer on it; draw(i) is the page i frames
    after the first entrance starts (the finished still once every element has arrived)."""

    def __init__(self, full, base, fps, pace="steady", stagger=None):
        from PIL import ImageFilter
        if pace not in PACES:
            raise MotionError(f"pace must be one of {', '.join(PACES)}")
        self.full = full.convert("RGB")
        self.base = base.convert("RGB")
        if self.full.size != self.base.size:
            raise MotionError("the still and its backdrop are different sizes")
        self.moving, self.fixed, mask = bands(self.full, self.base)
        self.mask = mask.filter(ImageFilter.MaxFilter(3))
        w = self.full.width
        self.rest = self.base.copy()
        for top, bot in self.fixed:
            self._paste(self.rest, (0, top, w, bot), 0, 1.0)
        p = PACES[pace]
        self.fps, self.pace = fps, pace
        self.enter = max(2, int(round(p["enter"] * fps)))
        self.rise, self.ease = p["rise"], p["ease"]
        stagger = max(1, int(round(p["stagger"] * fps))) if stagger is None else stagger
        self.place([i * stagger for i in range(len(self.moving))])

    def place(self, starts):
        """Set when each band starts (in frames); columns of one band follow each other."""
        w = self.full.width
        delay = max(1, int(round(COL_DELAY * self.fps)))
        self.pieces = []
        for (top, bot), s in zip(self.moving, starts):
            kind = "wipe" if bot - top > TALL else "rise"
            for j, (x0, x1) in enumerate(columns(self.mask, top, bot, w)):
                self.pieces.append({"box": (x0, top, x1, bot), "start": s + j * delay, "kind": kind})
        self.settled = (max(p["start"] for p in self.pieces) + self.enter) if self.pieces else 0

    def _paste(self, canvas, box, dy, alpha, reveal=None):
        x0, top, x1, bot = box
        crop = self.full.crop(box)
        m = self.mask.crop(box)
        if reveal is not None:
            m = _multiply(m, _wipe(x1 - x0, bot - top, reveal))
        if alpha < 1.0:
            m = m.point(lambda v: int(v * alpha))
        canvas.paste(crop, (x0, top + int(round(dy))), m)

    def draw(self, i):
        if i >= self.settled:
            return self.full
        if i < 0:
            return self.rest
        canvas = self.rest.copy()
        for piece in self.pieces:
            s = piece["start"]
            if i < s:
                continue
            p = (i - s) / self.enter
            if p >= 1:
                self._paste(canvas, piece["box"], 0, 1.0)
                continue
            e = ease(p, self.ease)
            alpha = min(1.0, ease(p * 1.4, "cubic"))
            if piece["kind"] == "wipe":
                self._paste(canvas, piece["box"], (1 - e) * self.rise * 0.5, alpha, reveal=ease(p, "cubic"))
            else:
                self._paste(canvas, piece["box"], (1 - e) * self.rise, alpha)
        return canvas


class Loop:
    """Draws the frames of one loop from a still and its backdrop."""

    def __init__(self, full, base, seconds, fps, pace="steady"):
        self.scene = Scene(full, base, fps, pace)
        self.full, self.rest = self.scene.full, self.scene.rest
        self.moving, self.fixed = self.scene.moving, self.scene.fixed
        self.t = plan(len(self.moving), seconds, fps, pace)
        self.seconds, self.fps, self.pace = seconds, fps, pace
        self.scene.place(self.t["starts"])
        if self.scene.pieces:
            self.t["settled"] = self.scene.settled
        if self.t["settled"] > self.t["frames"] - 1:
            raise MotionError(f"{len(self.moving)} elements don't fit in {seconds} seconds; use a longer loop")

    def frame(self, i):
        t = self.t
        from PIL import Image
        if i < t["open"] or i >= t["settled"]:
            return self.full
        if i < t["open"] + t["clear"]:
            k = ease((i - t["open"] + 1) / t["clear"], "cubic")
            return Image.blend(self.full, self.rest, k)
        return self.scene.draw(i)

    def frames(self):
        last_id, last = None, None
        for i in range(self.t["frames"]):
            img = self.frame(i)
            if img is not last_id:
                last_id, last = img, img.tobytes()
            yield last

    def write(self, out, crf=CRF_STEPS[0]):
        encode(self.frames(), self.full.size, self.fps, out, crf)


def encode(frames, size, fps, out, crf=CRF_STEPS[0]):
    """Pipe rgb24 frames (bytes) to ffmpeg: H.264, yuv420p, no sound, fast start."""
    ff = ffmpeg_path()
    if not ff:
        raise MotionError("ffmpeg is not installed. " + INSTALL_HINT)
    w, h = size
    cmd = [ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium",
           "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for data in frames:
            proc.stdin.write(data)
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    proc.stderr.close()
    if proc.wait() != 0:
        raise MotionError("ffmpeg could not make the video: " + (err.strip()[-400:] or "no message"))


# ---------------------------------------------------------------- slide videos
SWIPE = 0.5          # seconds for one page to push the last one out
END_HOLD = 1.6       # extra seconds the end slide stays up
MARKER_H = 6         # px: the progress marker along the bottom edge
MARKER_GAP = 8       # px between the marker's segments


def slide_plan(n, pace="steady", seconds=None, lim=None):
    """How long each slide stays up, fitted to the slides range.

    n counts the slides in the video, the end slide included. Returns a dict with the
    per-slide seconds, the swipe and the end hold, and the total."""
    if pace not in PACES:
        raise MotionError(f"pace must be one of {', '.join(PACES)}")
    if n < 2:
        raise MotionError("a slide video needs at least two slides")
    rng = (lim or limits())["slides"]
    lo, hi = rng["min_seconds"], rng["max_seconds"]
    total = PACES[pace]["slide"] * n + END_HOLD if seconds is None else float(seconds)
    if seconds is not None and not (lo <= total <= hi):
        raise MotionError(f"a slide video runs {lo} to {hi} seconds")
    total = min(hi, max(lo, total))
    each = (total - END_HOLD) / n
    floor = PACES[pace]["enter"] + SWIPE + 1.2
    if each < floor:
        raise MotionError(f"{n} slides don't fit in {hi} seconds at the {pace} pace; "
                          "cut slides or choose a quicker pace")
    return {"slides": n, "each": round(each, 3), "swipe": SWIPE, "end_hold": END_HOLD,
            "seconds": round(each * n + END_HOLD, 3)}


class SlideVideo:
    """Draws a slide video from each page's still and backdrop.

    pages: list of (still, backdrop, marker) where marker is {"fill": colour, "track": colour}
    for the progress marker on that page. The last page is the end slide."""

    def __init__(self, pages, fps, pace="steady", seconds=None, margin=88, lim=None):
        from PIL import Image  # noqa: F401  (fail early without Pillow)
        self.fps, self.pace, self.margin = fps, pace, margin
        self.t = slide_plan(len(pages), pace, seconds, lim)
        self.scenes = [Scene(full, base, fps, pace) for full, base, _ in pages]
        self.markers = [m for _, _, m in pages]
        sizes = {sc.full.size for sc in self.scenes}
        if len(sizes) != 1:
            raise MotionError("every page of a slide video must be the same size")
        self.size = sizes.pop()
        self.each = int(round(self.t["each"] * fps))
        self.swipe = max(2, int(round(self.t["swipe"] * fps)))
        self.lead = int(round(0.2 * fps))   # a beat on the empty page before its elements come in
        for sc in self.scenes:
            if self.swipe + self.lead + sc.settled > self.each - int(round(1.0 * fps)):
                # squeeze the entrances so the finished page still holds for a second
                room = max(2, self.each - self.swipe - self.lead - int(round(1.0 * fps)) - sc.enter)
                k = max(1, len(sc.moving) - 1)
                sc.place([min(i * room // k, room) for i in range(len(sc.moving))])
        self.frames_total = self.each * len(pages) + int(round(self.t["end_hold"] * fps))
        self.t["frames"] = self.frames_total
        self.t["seconds"] = round(self.frames_total / fps, 3)

    def _page(self, k, i):
        """Slide k, i frames after its swipe began."""
        if k == 0:
            return self.scenes[0].full   # the video opens on the finished cover: it is the thumbnail
        return self.scenes[k].draw(i - self.swipe - self.lead)

    def frame(self, n):
        from PIL import Image
        k = min(len(self.scenes) - 1, n // self.each)
        i = n - k * self.each
        cur = self._page(k, i)
        if k > 0 and i < self.swipe:
            e = ease((i + 1) / self.swipe, "cubic")
            w, h = self.size
            dx = int(round(w * e))
            canvas = Image.new("RGB", self.size)
            canvas.paste(self.scenes[k - 1].full, (-dx, 0))
            canvas.paste(self.scenes[k].rest, (w - dx, 0))
            cur = canvas
        else:
            cur = cur.copy()
        self._marker(cur, k, n)
        return cur

    def _marker(self, img, k, n):
        """Segments along the bottom edge, one per slide, filling as the video plays."""
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        w, h = self.size
        segs = len(self.scenes)
        x0, x1 = self.margin, w - self.margin
        seg_w = (x1 - x0 - MARKER_GAP * (segs - 1)) / segs
        y1 = h - 20
        y0 = y1 - MARKER_H
        colours = self.markers[k]
        for s in range(segs):
            sx = x0 + s * (seg_w + MARKER_GAP)
            d.rectangle([round(sx), y0, round(sx + seg_w), y1], fill=colours["track"])
            if s < k:
                fill = 1.0
            elif s == k:
                fill = min(1.0, (n - k * self.each + 1) / self.each) if s < segs - 1 else 1.0
            else:
                fill = 0.0
            if fill > 0:
                d.rectangle([round(sx), y0, round(sx + seg_w * fill), y1], fill=colours["fill"])

    def frames(self):
        for n in range(self.frames_total):
            yield self.frame(n).tobytes()

    def write(self, out, crf=CRF_STEPS[0]):
        encode(self.frames(), self.size, self.fps, out, crf)


def make_slides(pages, out, pace="steady", seconds=None, fps=None, margin=88, limits_data=None):
    """Write a slide video to out (an .mp4 path) and return its check result."""
    lim = limits_data or limits()
    fps = fps or lim["slides"]["fps"]
    lin = lim["linkedin"]
    if not (lin["min_fps"] <= fps <= lin["max_fps"]):
        raise MotionError(f"frame rate must be {lin['min_fps']} to {lin['max_fps']}")
    video = SlideVideo(pages, fps, pace, seconds, margin, lim)
    for crf in CRF_STEPS:
        video.write(out, crf)
        if os.path.getsize(out) >= lin["min_bytes"]:
            break
    result = check(probe(out), lim, kind="slides")
    result.update({"pace": pace, "slides": len(pages), "each_seconds": video.t["each"], "crf": crf})
    return result


def make(full, base, out, pace="steady", seconds=None, fps=None, limits_data=None):
    """Write the loop to out (an .mp4 path) and return its check result."""
    lim = limits_data or limits()
    loop_lim = lim["loop"]
    seconds = loop_lim["default_seconds"] if seconds is None else seconds
    fps = fps or loop_lim["fps"]
    if not (loop_lim["min_seconds"] <= seconds <= loop_lim["max_seconds"]):
        raise MotionError(f"a loop runs {loop_lim['min_seconds']} to {loop_lim['max_seconds']} seconds")
    lin = lim["linkedin"]
    if not (lin["min_fps"] <= fps <= lin["max_fps"]):
        raise MotionError(f"frame rate must be {lin['min_fps']} to {lin['max_fps']}")
    loop = Loop(full, base, seconds, fps, pace)
    for crf in CRF_STEPS:
        loop.write(out, crf)
        if os.path.getsize(out) >= lin["min_bytes"]:
            break
    result = check(probe(out), lim, loop=True)
    result.update({"pace": pace, "beats": len(loop.moving), "fixed": len(loop.fixed), "crf": crf})
    return result


def _wipe(w, h, k):
    """A mask that shows the top k (0..1) of a w x h box, with a soft lower edge."""
    from PIL import Image
    edge = -SOFT + k * (h + SOFT)
    col = bytes(255 if y <= edge else max(0, int(255 * (1 - (y - edge) / SOFT))) for y in range(h))
    return Image.frombytes("L", (1, h), col).resize((w, h), Image.NEAREST)


def _multiply(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


# ---------------------------------------------------------------- video check
def probe(path):
    """The facts the check needs, read by ffprobe."""
    fp = ffprobe_path()
    if not fp:
        raise MotionError("ffprobe (part of ffmpeg) is not installed. " + INSTALL_HINT)
    out = subprocess.run([fp, "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,avg_frame_rate,pix_fmt:format=duration,size",
                          "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if out.returncode != 0:
        raise MotionError(f"ffprobe can't read {path}: {out.stderr.strip()[-300:]}")
    data = json.loads(out.stdout or "{}")
    video = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
    v = video[0] if video else {}
    num, _, den = str(v.get("avg_frame_rate", "0/1")).partition("/")
    try:
        fps = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    fmt = data.get("format", {})
    return {"file": os.path.basename(str(path)), "codec": v.get("codec_name", ""),
            "pix_fmt": v.get("pix_fmt", ""), "width": int(v.get("width") or 0), "height": int(v.get("height") or 0),
            "fps": round(fps, 3), "seconds": round(float(fmt.get("duration") or 0), 3),
            "bytes": int(fmt.get("size") or 0),
            "audio": any(s.get("codec_type") == "audio" for s in data.get("streams", []))}


def check(facts, lim=None, loop=False, kind=None):
    """Compare probed facts with the limits. Returns {pass, issues, facts}.

    kind "loop" or "slides" also holds the length to that range (loop=True means "loop")."""
    lim = lim or limits()
    kind = kind or ("loop" if loop else None)
    lin = lim["linkedin"]
    issues = []
    if facts["codec"] not in lin["codecs"]:
        issues.append(f"codec {facts['codec'] or 'none'}; use {', '.join(lin['codecs'])}")
    if facts["pix_fmt"] not in lin["pix_fmts"]:
        issues.append(f"pixel format {facts['pix_fmt'] or 'none'}; use {', '.join(lin['pix_fmts'])}")
    rng = lim[kind] if kind else lin
    lo, hi = rng["min_seconds"], rng["max_seconds"]
    if not (lo - 0.05 <= facts["seconds"] <= hi + 0.05):
        issues.append(f"runs {facts['seconds']} seconds; allowed {lo} to {hi}")
    if not (lin["min_fps"] <= facts["fps"] <= lin["max_fps"]):
        issues.append(f"{facts['fps']} frames a second; allowed {lin['min_fps']} to {lin['max_fps']}")
    if not (lin["min_bytes"] <= facts["bytes"] <= lin["max_bytes"]):
        issues.append(f"{facts['bytes']} bytes; allowed {lin['min_bytes']} to {lin['max_bytes']}")
    if facts["width"] and facts["height"]:
        ratio = facts["width"] / facts["height"]
        if not (lin["min_ratio"] - 1e-3 <= ratio <= lin["max_ratio"] + 1e-3):
            issues.append(f"shape {facts['width']}x{facts['height']} is outside LinkedIn's range")
        if facts["width"] % 2 or facts["height"] % 2:
            issues.append("width and height must be even")
    else:
        issues.append("no video stream")
    return {"pass": not issues, "issues": issues, "facts": facts}


def main(argv):
    if not argv or argv[0] not in ("check", "limits"):
        raise SystemExit(__doc__)
    if argv[0] == "limits":
        print(json.dumps(limits(), indent=2))
        return 0
    if len(argv) < 2:
        raise SystemExit("usage: motion.py check <file.mp4> [--loop | --slides]")
    try:
        kind = "loop" if "--loop" in argv else "slides" if "--slides" in argv else None
        result = check(probe(argv[1]), kind=kind)
    except MotionError as exc:
        print(f"Check stopped: {exc}", file=sys.stderr)
        return 2
    print(("PASS" if result["pass"] else "FAIL") + f"  {result['facts']['file']}  "
          f"{result['facts']['width']}x{result['facts']['height']} {result['facts']['seconds']}s "
          f"{result['facts']['fps']}fps {result['facts']['bytes']} bytes")
    for i in result["issues"]:
        print(f"      - {i}")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
