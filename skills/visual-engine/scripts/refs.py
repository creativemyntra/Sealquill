"""The owner's design references: pictures, links, logos and font files.

Setup asks each owner for references (images, links or both) for their theme,
fonts, logo and the look they like. They are kept in the state folder:

  <state>/brand/refs.json     the list, one entry per reference
  <state>/brand/refs/         the stored files, named <id><extension>
  <state>/brand/fonts/        copies of the owner's own font files, under their
                              own names, so brand.json can name them

Every reference carries an owner tag, which decides how it may be used:
  own          the owner made it or holds the rights (their posts, their logo,
               fonts they licensed). It may be reused exactly.
  third-party  someone else's work. It is a style reference only: the look is
               learned and layouts are adapted, never copied. A third-party
               reference can't be a logo, a font file or an asset placed in a visual.

LinkedIn pages can't be read by a fetch, so a LinkedIn link is marked as
needing a screenshot, which the owner adds with `attach`.

Standard library only. Files are recognised by their first bytes, not their
name; anything else is refused.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import urllib.parse

KINDS = ("theme", "font", "logo", "look", "layout", "asset")
OWNERS = ("own", "third-party")
IMAGE_TYPES = ("png", "jpg", "webp", "gif", "svg")
FONT_TYPES = ("ttf", "otf", "woff", "woff2")
ALLOWED = {
    "font": FONT_TYPES,
    "logo": ("png", "jpg", "webp", "svg"),
    "theme": IMAGE_TYPES + ("pdf",),
    "look": IMAGE_TYPES + ("pdf", "mp4"),
    "layout": IMAGE_TYPES + ("pdf",),
    "asset": IMAGE_TYPES + ("mp4",),
}
OWN_ONLY = ("logo", "font", "asset")
EXT = {"png": ".png", "jpg": ".jpg", "webp": ".webp", "gif": ".gif", "svg": ".svg", "pdf": ".pdf",
       "mp4": ".mp4", "ttf": ".ttf", "otf": ".otf", "woff": ".woff", "woff2": ".woff2"}
MAX_BYTES = 20 * 1024 * 1024
NOTE_MAX = 300
SCREENSHOT_HOSTS = ("linkedin.com", "lnkd.in")


class RefError(SystemExit):
    """A reference problem the owner can fix; the message says what."""


def state_dir() -> pathlib.Path:
    env = os.environ.get("LINKEDIN_STATE_DIR")
    return pathlib.Path(env).expanduser() if env else pathlib.Path.cwd() / "linkedin-state"


def paths(root: pathlib.Path | None = None) -> dict:
    root = root or state_dir()
    base = root / "brand"
    return {"base": base, "manifest": base / "refs.json", "files": base / "refs", "fonts": base / "fonts"}


def sniff(head: bytes) -> str:
    """The file type from its first bytes, or '' when it isn't one we take."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head[4:8] == b"ftyp":
        return "mp4"
    if head[:4] in (b"\x00\x01\x00\x00", b"true"):
        return "ttf"
    if head[:4] == b"OTTO":
        return "otf"
    if head[:4] == b"wOFF":
        return "woff"
    if head[:4] == b"wOF2":
        return "woff2"
    text = head.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if (text.startswith(b"<?xml") or text.startswith(b"<svg") or text.startswith(b"<!--")) and b"<svg" in text:
        return "svg"
    return ""


def load(root: pathlib.Path | None = None) -> dict:
    p = paths(root)["manifest"]
    if not p.is_file():
        return {"version": 1, "refs": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise RefError(f"{p} isn't valid JSON: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("refs"), list):
        raise RefError(f"{p} must hold an object with a 'refs' list.")
    return data


def save(data: dict, root: pathlib.Path | None = None) -> None:
    p = paths(root)
    p["base"].mkdir(parents=True, exist_ok=True)
    tmp = p["manifest"].with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(p["manifest"])


def find(data: dict, ref_id: str) -> dict | None:
    return next((r for r in data["refs"] if r.get("id") == ref_id), None)


def _today() -> str:
    return datetime.date.today().isoformat()


def _check_tags(kind: str, owner: str, note: str) -> None:
    if kind not in KINDS:
        raise RefError(f"Kind must be one of: {', '.join(KINDS)}.")
    if owner not in OWNERS:
        raise RefError("Owner must be 'own' (you made it or hold the rights) or 'third-party'.")
    if owner == "third-party" and kind in OWN_ONLY:
        raise RefError(f"A third-party reference can't be a {kind}: someone else's {kind} can't be placed in "
                       "your visuals. Add it as kind 'look' or 'layout' to learn its style, or mark it 'own' "
                       "only if you made it or hold the rights.")
    if len(note) > NOTE_MAX:
        raise RefError(f"Keep the note under {NOTE_MAX} characters.")


def _safe_font_name(name: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]", "-", pathlib.Path(name).name).strip(".-")
    return stem or "font"


def add_file(src: str, kind: str, owner: str, note: str = "", root: pathlib.Path | None = None) -> dict:
    _check_tags(kind, owner, note)
    path = pathlib.Path(src).expanduser()
    if not path.is_file():
        raise RefError(f"No file at {path}.")
    size = path.stat().st_size
    if size == 0:
        raise RefError(f"{path.name} is empty.")
    if size > MAX_BYTES:
        raise RefError(f"{path.name} is over the {MAX_BYTES // (1024 * 1024)} MB limit for a reference.")
    with path.open("rb") as fh:
        ftype = sniff(fh.read(1024))
    if not ftype:
        raise RefError(f"{path.name} isn't a file type references take (images, PDF, MP4 or font files).")
    if ftype not in ALLOWED[kind]:
        raise RefError(f"A {kind} reference must be {', '.join(ALLOWED[kind])}; {path.name} is {ftype}.")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    data = load(root)
    for r in data["refs"]:
        if r.get("sha256") == digest:
            raise RefError(f"That file is already reference {r['id']}.")
    p = paths(root)
    p["files"].mkdir(parents=True, exist_ok=True)
    ref_id = "ref-" + digest[:10]
    stored = ref_id + EXT[ftype]
    shutil.copyfile(path, p["files"] / stored)
    ref = {"id": ref_id, "kind": kind, "owner": owner, "source": "file", "original_name": path.name,
           "file": stored, "type": ftype, "sha256": digest, "bytes": size, "added": _today(), "note": note,
           "status": "ready"}
    if kind == "font":
        p["fonts"].mkdir(parents=True, exist_ok=True)
        name = _safe_font_name(path.name)
        target = p["fonts"] / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            (p["files"] / stored).unlink()
            raise RefError(f"A different font file named {name} is already in {p['fonts']}. Rename one of them.")
        shutil.copyfile(path, target)
        ref["font_file"] = name
    data["refs"].append(ref)
    save(data, root)
    return ref


def needs_screenshot(url: str) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in SCREENSHOT_HOSTS)


def add_url(url: str, kind: str, owner: str, note: str = "", root: pathlib.Path | None = None) -> dict:
    _check_tags(kind, owner, note)
    parts = urllib.parse.urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise RefError("A link must start with http:// or https:// and name a site.")
    if parts.username or parts.password:
        raise RefError("Leave sign-in details out of the link.")
    if kind in ("font", "logo", "asset"):
        raise RefError(f"A {kind} must be a file you add, not a link.")
    clean = urllib.parse.urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, parts.query, ""))
    data = load(root)
    for r in data["refs"]:
        if r.get("url") == clean:
            raise RefError(f"That link is already reference {r['id']}.")
    ref_id = "ref-" + hashlib.sha256(clean.encode("utf-8")).hexdigest()[:10]
    shot = needs_screenshot(clean)
    ref = {"id": ref_id, "kind": kind, "owner": owner, "source": "link", "url": clean, "added": _today(),
           "note": note, "status": "needs-screenshot" if shot else "to-read"}
    data["refs"].append(ref)
    save(data, root)
    return ref


def attach(ref_id: str, src: str, root: pathlib.Path | None = None) -> dict:
    """Add a screenshot to a link reference (needed for LinkedIn links)."""
    data = load(root)
    ref = find(data, ref_id)
    if ref is None:
        raise RefError(f"No reference {ref_id}. See `refs list`.")
    if ref.get("source") != "link":
        raise RefError(f"{ref_id} is a file already; screenshots go on link references.")
    path = pathlib.Path(src).expanduser()
    if not path.is_file() or path.stat().st_size == 0:
        raise RefError(f"No screenshot at {path}.")
    if path.stat().st_size > MAX_BYTES:
        raise RefError(f"{path.name} is over the {MAX_BYTES // (1024 * 1024)} MB limit.")
    with path.open("rb") as fh:
        ftype = sniff(fh.read(1024))
    if ftype not in ("png", "jpg", "webp"):
        raise RefError("A screenshot must be a PNG, JPG or WebP picture.")
    p = paths(root)
    p["files"].mkdir(parents=True, exist_ok=True)
    stored = ref_id + "-shot" + EXT[ftype]
    shutil.copyfile(path, p["files"] / stored)
    ref.update(screenshot=stored, screenshot_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
               status="ready")
    save(data, root)
    return ref


def remove(ref_id: str, root: pathlib.Path | None = None) -> dict:
    data = load(root)
    ref = find(data, ref_id)
    if ref is None:
        raise RefError(f"No reference {ref_id}. See `refs list`.")
    p = paths(root)
    for key in ("file", "screenshot"):
        if ref.get(key):
            (p["files"] / ref[key]).unlink(missing_ok=True)
    if ref.get("font_file") and not any(r is not ref and r.get("font_file") == ref["font_file"] for r in data["refs"]):
        (p["fonts"] / ref["font_file"]).unlink(missing_ok=True)
    data["refs"] = [r for r in data["refs"] if r is not ref]
    save(data, root)
    return ref


def problems(root: pathlib.Path | None = None) -> tuple[list[str], list[str]]:
    """(broken, todo): files missing or changed, and links still waiting on a screenshot."""
    data = load(root)
    p = paths(root)
    broken, todo = [], []
    for r in data["refs"]:
        rid = r.get("id", "?")
        if r.get("kind") not in KINDS or r.get("owner") not in OWNERS:
            broken.append(f"{rid} has an unknown kind or owner tag")
            continue
        if r["owner"] == "third-party" and r["kind"] in OWN_ONLY:
            broken.append(f"{rid} is third-party but tagged {r['kind']}")
        for key, sha_key in (("file", "sha256"), ("screenshot", "screenshot_sha256")):
            if not r.get(key):
                continue
            f = p["files"] / r[key]
            if not f.is_file():
                broken.append(f"{rid}: {r[key]} is missing from {p['files']}")
            elif hashlib.sha256(f.read_bytes()).hexdigest() != r.get(sha_key):
                broken.append(f"{rid}: {r[key]} has changed since it was added")
        if r.get("source") == "link" and r.get("status") == "needs-screenshot":
            todo.append(f"{rid} ({r.get('url')}) needs a screenshot: refs attach --id {rid} --file PICTURE")
    return broken, todo


def usable_logo(ref_id: str, root: pathlib.Path | None = None) -> pathlib.Path:
    """The stored logo file for a reference id, or RefError saying why it can't be the logo."""
    ref = find(load(root), ref_id)
    if ref is None:
        raise RefError(f"No reference {ref_id}. Add the logo first: refs add --file LOGO --kind logo --owner own.")
    if ref.get("kind") != "logo" or ref.get("owner") != "own" or ref.get("source") != "file":
        raise RefError(f"{ref_id} can't be the logo: it must be a file of kind 'logo' tagged 'own'.")
    path = paths(root)["files"] / ref["file"]
    if not path.is_file():
        raise RefError(f"The logo file for {ref_id} is missing from {path.parent}.")
    return path
