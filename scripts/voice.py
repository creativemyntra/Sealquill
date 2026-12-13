#!/usr/bin/env python3
"""Voiceover for slide videos: the approved post text, read by the voice picked at setup.

The script is never written by an agent. It is the item's `## Voiceover`
section when there is one (each line must be words from `## Post`), else the
post itself. Lines with a link and hashtag lines are left out because they read
badly aloud. The video's timing, captions (the same words, burned in and written
as an SRT file) and sound track are put together by the visual engine's motion.py.

Voices (`/setup narration`):

    kokoro  Kokoro-82M, a free voice that runs on the owner's computer (the
            default). It needs a one-time install of about 350 MB:
            `setup_wizard.py narration --install` makes a private Python
            environment with kokoro-onnx and downloads the model files, each
            checked against a pinned SHA-256.
    api     a text-to-speech API the owner holds a key for (OpenAI-compatible
            /audio/speech endpoint; base URL, model, voice and the name of the
            environment variable that holds the key are set at setup). It may
            cost money, so every video needs the owner's typed
            `approve voice <REQ-ID>` for its exact lines, and scheduled runs never
            use it.

    voice.py status [--json]             the chosen voice, whether it is ready, what is approved
    voice.py script --item ID [--json]   the lines that would be read, and about how long they take
    voice.py voices                      the Kokoro voices (needs the install)
    voice.py request --item ID           api voice: ask for one voiced video; prints the line the
                                         owner types: approve voice <REQ-ID>
    voice.py install                     same as setup_wizard.py narration --install

Files (state folder): models/kokoro/ (environment and model files),
voice/requests/<REQ>.json, voice/usage.jsonl. The approval itself is in
approvals.jsonl, written only by the approval hook from the owner's message.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import wave
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

TOOLS = ("kokoro", "api")
ID_RE = re.compile(r"^vo-[0-9a-f]{10}$")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
WORKER = pathlib.Path(__file__).resolve().parent / "tts_kokoro.py"
KOKORO_PIN = "kokoro-onnx==0.6.1"
_REL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
MODEL_FILES = {
    "kokoro-v1.0.int8.onnx": (_REL + "kokoro-v1.0.int8.onnx",
                              "ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c"),
    "voices-v1.0.bin": (_REL + "voices-v1.0.bin",
                        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
}
INSTALL_HINT = ("The free voice needs a one-time install of about 350 MB: "
                "setup_wizard.py narration --install")
WORDS_PER_SECOND = 2.6
BULLET = re.compile(r"^\s*(?:[•→\-*–]+|\d+[.)])\s*")
URL = re.compile(r"https?://|www\.", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")


class VoiceError(Exception):
    pass


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- settings
def settings(root: pathlib.Path) -> dict:
    n = wf_state.load_profile(root).get("narration") or {}
    base = json.loads(json.dumps(wf_state.PROFILE_DEFAULTS["narration"]))
    for k, v in n.items():
        if isinstance(base.get(k), dict) and isinstance(v, dict):
            base[k].update(v)
        else:
            base[k] = v
    if base.get("tool") not in TOOLS:
        base["tool"] = "kokoro"
    return base


def kokoro_dir(root: pathlib.Path, st: dict) -> pathlib.Path:
    return pathlib.Path(st["model_dir"]).expanduser() if st.get("model_dir") else root / "models" / "kokoro"


def kokoro_python(root: pathlib.Path, st: dict) -> pathlib.Path:
    if st.get("python"):
        return pathlib.Path(st["python"]).expanduser()
    venv = kokoro_dir(root, st) / "venv"
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ready(root: pathlib.Path, st: Optional[dict] = None) -> tuple:
    """(ok, detail) for the chosen voice. Never downloads or installs anything."""
    st = st or settings(root)
    if st["tool"] == "api":
        api = st["api"]
        missing = [k for k in ("base_url", "model", "voice") if not api.get(k)]
        if missing:
            return False, "api voice: set " + ", ".join(missing) + " with /setup narration"
        if not os.environ.get(api.get("key_env") or ""):
            return False, f"api voice: the environment variable {api.get('key_env')} holding the key is not set"
        return True, f"api voice {api['model']} / {api['voice']} (each video needs approve voice <REQ-ID>)"
    folder = kokoro_dir(root, st)
    missing = [n for n in MODEL_FILES if not (folder / n).is_file()]
    py = kokoro_python(root, st)
    if missing or not py.exists():
        return False, "free voice not installed yet. " + INSTALL_HINT
    return True, f"free voice (Kokoro), voice {st['voice']}"


# ---------------------------------------------------------------- the script
def clean(line: str) -> str:
    line = line.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    line = BULLET.sub("", line)
    return re.sub(r"\s+", " ", line).strip()


def sentences(text: str) -> list:
    """Speakable sentences from post text: no links, no hashtag lines, bullets dropped."""
    out = []
    for raw in text.splitlines():
        line = clean(raw)
        if not line or URL.search(line):
            continue
        if all(tok.startswith("#") for tok in line.split()):
            continue
        out += [s.strip() for s in SENTENCE_END.split(line) if s.strip()]
    return out


def lines_problem(lines: list, post: str) -> str:
    """Why these narration lines aren't words from the post, or ''."""
    if not lines:
        return "there is nothing to read"
    body = " ".join(clean(ln) for ln in post.splitlines() if clean(ln))
    for ln in lines:
        if clean(ln) not in body:
            return f"this line is not in the post: {ln[:80]}"
        if URL.search(ln):
            return f"links aren't read aloud: {ln[:80]}"
    return ""


def script(root: pathlib.Path, item_id: str) -> dict:
    """The lines to read for an item: {item, lines, source}. Raises VoiceError."""
    path = wf_state.find_item(root, item_id)
    if not path:
        raise VoiceError(f"no item {item_id}")
    _, body = wf_state.read_item(path)
    sec = wf_state.sections(body)
    post = sec.get("post") or ""
    if not post.strip():
        raise VoiceError(f"{item_id} has no post text to read")
    if (sec.get("voiceover") or "").strip():
        lines = [clean(ln) for ln in sec["voiceover"].splitlines() if clean(ln)]
        source = "voiceover section"
    else:
        lines, source = sentences(post), "post"
    problem = lines_problem(lines, post)
    if problem:
        raise VoiceError(f"{item_id}: {problem}. The voiceover reads only words from the approved post.")
    return {"item": path.stem, "lines": lines, "source": source}


def lines_sha(lines: list) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def estimate_seconds(lines: list) -> float:
    words = sum(len(ln.split()) for ln in lines)
    return round(words / WORDS_PER_SECOND + 0.25 * max(0, len(lines) - 1), 1)


def video_report(root: pathlib.Path, meta: dict) -> dict:
    """The item's video report (<video>.json beside the .mp4), or {}."""
    vpath = wf_state.video_path(root, meta)
    report = vpath.with_suffix(".json") if vpath else None
    if not report or not report.is_file():
        return {}
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"unreadable": report.name}
    return data if isinstance(data, dict) else {"unreadable": report.name}


def video_lines_problem(root: pathlib.Path, meta: dict, body: str) -> str:
    """Why the item's voiced video no longer matches its post, or ''.

    A voiced slide video's report (<video>.json beside the .mp4) lists the lines it reads.
    Each must still be words from the item's current post, so the video never says
    something the approved text doesn't."""
    data = video_report(root, meta)
    if data.get("unreadable"):
        return f"{data['unreadable']} can't be read"
    lines = (data.get("voiceover") or {}).get("lines")
    if not lines:
        return ""
    problem = lines_problem(lines, wf_state.sections(body).get("post") or "")
    return f"its voiceover no longer matches the post ({problem}); render the video again" if problem else ""


# ---------------------------------------------------------------- audio
def wav_seconds(path: pathlib.Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


# ---------------------------------------------------------------- speaking
def synth(root: pathlib.Path, lines: list, workdir: pathlib.Path, item: str = "") -> list:
    """Speak each line. Returns [(wav_path, seconds)]. Raises VoiceError."""
    st = settings(root)
    ok, detail = ready(root, st)
    if not ok:
        raise VoiceError(detail)
    workdir = pathlib.Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if st["tool"] == "kokoro":
        return _kokoro(root, st, lines, workdir)
    return _api(root, st, lines, workdir, item)


def _kokoro(root, st, lines, workdir) -> list:
    folder = kokoro_dir(root, st)
    cmd = [str(kokoro_python(root, st)), "-I", str(WORKER), "--model", str(folder / "kokoro-v1.0.int8.onnx"),
           "--voices", str(folder / "voices-v1.0.bin"), "--voice", str(st["voice"]),
           "--speed", str(st.get("speed") or 1.0), "--lang", str(st.get("lang") or "en-us"),
           "--out", str(workdir)]
    try:
        res = subprocess.run(cmd, input=json.dumps(lines), capture_output=True, text=True,
                             encoding="utf-8", timeout=900)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VoiceError(f"the free voice could not run: {exc}") from exc
    if res.returncode != 0:
        raise VoiceError("the free voice failed: " + (res.stderr.strip()[-400:] or "no message"))
    try:
        made = json.loads(res.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise VoiceError("the free voice gave no result") from exc
    out = []
    for rec in made:
        path = workdir / pathlib.Path(rec["file"]).name
        if not path.is_file():
            raise VoiceError(f"the free voice did not write {path.name}")
        out.append((path, wav_seconds(path)))
    if len(out) != len(lines):
        raise VoiceError("the free voice spoke a different number of lines")
    return out


def _api(root, st, lines, workdir, item) -> list:
    if wf_state.scheduled_run():
        raise VoiceError("scheduled runs use the free voice only; the api voice waits for the owner")
    req = next((r for r in requests(root) if r.get("item") == item and r.get("lines_sha") == lines_sha(lines)
                and approval(root, r) and not used(root, r["id"])), None)
    if not req:
        waiting = [r["id"] for r in requests(root) if r.get("item") == item and not approval(root, r)]
        hint = f" The owner can type: approve voice {waiting[-1]}" if waiting else \
            f" Ask first: voice.py request --item {item}"
        raise VoiceError("no approved voice request matches these lines, and the api voice may cost money." + hint)
    api = st["api"]
    url = api["base_url"].rstrip("/") + "/audio/speech"
    parts = urllib.parse.urlparse(url)
    if parts.scheme != "https" and parts.hostname not in LOCAL_HOSTS:
        raise VoiceError("the voice API base URL must use https")
    key = os.environ.get(api["key_env"], "")
    _append(root / "voice" / "usage.jsonl", {"request": req["id"], "item": item})   # counted before calling
    out = []
    for i, line in enumerate(lines):
        body = json.dumps({"model": api["model"], "voice": api["voice"], "input": line,
                           "response_format": "wav", "speed": st.get("speed") or 1.0}).encode("utf-8")
        http = urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(http, timeout=120) as resp:
                data = resp.read()
        except urllib.error.HTTPError as exc:
            raise VoiceError(f"the voice API said {exc.code}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise VoiceError(f"the voice API could not be reached: {exc}") from exc
        if not data.startswith(b"RIFF"):
            raise VoiceError("the voice API did not return WAV audio")
        path = workdir / f"{i:03d}.wav"
        path.write_bytes(data)
        out.append((path, wav_seconds(path)))
    return out


# ---------------------------------------------------------------- paid requests
def _append(path: pathlib.Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": now(), **record}, sort_keys=True) + "\n")


def request_sha(req: dict) -> str:
    core = {k: req.get(k) for k in ("id", "item", "lines_sha", "model", "voice")}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode("utf-8")).hexdigest()


def load_request(root: pathlib.Path, req_id: str) -> Optional[dict]:
    if not ID_RE.match(req_id or ""):
        return None
    path = root / "voice" / "requests" / f"{req_id}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except ValueError:
        return None


def requests(root: pathlib.Path) -> list:
    out = [load_request(root, p.stem) for p in sorted((root / "voice" / "requests").glob("vo-*.json"))]
    return sorted((r for r in out if r), key=lambda r: r.get("made", ""))


def approval(root: pathlib.Path, req: dict) -> Optional[dict]:
    rec = wf_state.active_approval(root, f"voice-{req['id']}")
    if not rec or rec.get("kind") != "voice" or rec.get("post_sha") != request_sha(req):
        return None
    return rec


def used(root: pathlib.Path, req_id: str) -> bool:
    path = root / "voice" / "usage.jsonl"
    if not path.is_file():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            if json.loads(line).get("request") == req_id:
                return True
        except ValueError:
            continue
    return False


def make_request(root: pathlib.Path, item_id: str) -> dict:
    st = settings(root)
    if st["tool"] != "api":
        raise VoiceError("the free voice needs no request; requests are for the api voice")
    if wf_state.scheduled_run():
        raise VoiceError("scheduled runs don't ask for the api voice")
    sc = script(root, item_id)
    req = {"id": "vo-" + os.urandom(5).hex(), "item": sc["item"], "tool": "api",
           "model": st["api"]["model"], "voice": st["api"]["voice"], "lines_sha": lines_sha(sc["lines"]),
           "lines": sc["lines"], "chars": sum(len(x) for x in sc["lines"]),
           "cost_note": st.get("cost_note", ""), "made": now()}
    path = root / "voice" / "requests" / f"{req['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(req, indent=2), encoding="utf-8")
    return req


def approve(root: pathlib.Path, req_id: str, session: str) -> str:
    """Called by the approval hook when the owner types `approve voice <REQ-ID>`."""
    req = load_request(root, req_id)
    if not req:
        return f"NOT recorded: no voice request {req_id}."
    st = settings(root)
    if st["tool"] != "api" or req.get("model") != st["api"]["model"] or req.get("voice") != st["api"]["voice"]:
        return f"NOT recorded: {req_id} was made for another voice setting. Ask for the voice again."
    if wf_state.scheduled_run():
        return "NOT recorded: scheduled runs don't use the api voice."
    wf_state.append_approval(root, {"action": "approve", "kind": "voice", "id": f"voice-{req_id}",
                                    "post_sha": request_sha(req), "session": session})
    cost = f" Cost note: {req['cost_note']}." if req.get("cost_note") else ""
    return (f"Recorded {wf_state.owner_name(root)}'s approval of {req_id}: one voiced video for "
            f"{req['item']} ({req['chars']} characters read by {req['model']}).{cost}")


# ---------------------------------------------------------------- install
def install(root: pathlib.Path, log=print) -> None:
    """Make the private environment and download the model files. Run only when the owner asked."""
    st = settings(root)
    folder = kokoro_dir(root, st)
    folder.mkdir(parents=True, exist_ok=True)
    py = kokoro_python(root, st)
    if not py.exists():
        if st.get("python"):
            raise VoiceError(f"the Python set for the voice ({py}) does not exist")
        log(f"Making a private Python environment in {folder / 'venv'} ...")
        subprocess.run([sys.executable, "-m", "venv", str(folder / "venv")], check=True, timeout=600)
    log(f"Installing {KOKORO_PIN} into it ...")
    res = subprocess.run([str(py), "-m", "pip", "install", "--quiet", KOKORO_PIN], capture_output=True,
                         text=True, encoding="utf-8", timeout=1800)
    if res.returncode != 0:
        raise VoiceError("pip could not install the voice: " + res.stderr.strip()[-400:])
    for name, (url, digest) in MODEL_FILES.items():
        dest = folder / name
        if dest.is_file() and wf_state.file_sha(dest) == digest:
            log(f"{name}: already here")
            continue
        log(f"Downloading {name} ...")
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(url, timeout=600) as resp, tmp.open("wb") as fh:
            shutil.copyfileobj(resp, fh)
        if wf_state.file_sha(tmp) != digest:
            tmp.unlink()
            raise VoiceError(f"{name} did not match its pinned SHA-256, so it was deleted")
        tmp.replace(dest)
    ok, detail = ready(root, st)
    if not ok:
        raise VoiceError(detail)
    log("Free voice ready: " + detail)


def list_voices(root: pathlib.Path) -> list:
    st = settings(root)
    folder = kokoro_dir(root, st)
    res = subprocess.run([str(kokoro_python(root, st)), "-I", str(WORKER), "--model",
                          str(folder / "kokoro-v1.0.int8.onnx"), "--voices", str(folder / "voices-v1.0.bin"),
                          "--list"], capture_output=True, text=True, encoding="utf-8", timeout=300)
    if res.returncode != 0:
        raise VoiceError(res.stderr.strip()[-300:] or "could not list voices")
    return json.loads(res.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="voice.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    sc = sub.add_parser("script")
    sc.add_argument("--item", required=True)
    sc.add_argument("--json", action="store_true")
    sub.add_parser("voices")
    rq = sub.add_parser("request")
    rq.add_argument("--item", required=True)
    sub.add_parser("install")
    args = ap.parse_args(argv)
    root = wf_state.state_dir()
    try:
        if args.cmd == "status":
            st = settings(root)
            ok, detail = ready(root, st)
            data = {"on": bool(st.get("on")), "tool": st["tool"], "ready": ok, "detail": detail,
                    "captions": bool(st.get("captions", True)),
                    "requests": [{"id": r["id"], "item": r["item"], "approved": bool(approval(root, r)),
                                  "used": used(root, r["id"])} for r in requests(root)]}
            print(json.dumps(data, indent=2) if args.json else
                  f"Voiceover {'on' if data['on'] else 'off'}: {detail}")
        elif args.cmd == "script":
            data = script(root, args.item)
            data["about_seconds"] = estimate_seconds(data["lines"])
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                print(f"{data['item']}: {len(data['lines'])} line(s) from the {data['source']}, "
                      f"about {data['about_seconds']} seconds read aloud")
                for ln in data["lines"]:
                    print("  " + ln)
        elif args.cmd == "voices":
            print("\n".join(list_voices(root)))
        elif args.cmd == "request":
            req = make_request(root, args.item)
            cost = f" Cost note: {req['cost_note']}." if req["cost_note"] else ""
            print(f"Voice request {req['id']} for {req['item']}: {req['chars']} characters with "
                  f"{req['model']} / {req['voice']}.{cost}\nThe owner approves it by typing: approve voice {req['id']}")
        elif args.cmd == "install":
            install(root)
    except VoiceError as exc:
        print(f"Voice: {exc}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
