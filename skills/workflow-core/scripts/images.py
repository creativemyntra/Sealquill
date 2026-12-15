#!/usr/bin/env python3
"""Pictures from the image tool the owner picked at setup, with approval, cache and provenance.

Words, icons, charts and layout are always drawn by the visual engine. This
script only gets the picture that sits behind them, from the tool chosen in
`/setup images`:

    none    no image tool: the engine's code scenes are the pictures (free)
    canva   the owner's connected Canva (its generate tool)
    figma   the owner's connected Figma (its generate tool)
    api     an image API the owner holds a key for (OpenAI-compatible
            /images/generations endpoint; base URL, model and the name of the
            environment variable that holds the key are set at setup)

Any tool other than `none` may cost money, so every generation needs the
owner's typed approval first:

    images.py status [--json]                   the chosen tool and what is approved and left
    images.py prompt --subject TEXT             the brand-styled prompt for one picture
    images.py request --item ID --subject TEXT [--subject TEXT ...]
                                                ask for pictures (one per subject); prints the
                                                line the owner types: approve images <REQ-ID>
    images.py generate --request REQ [--subject-index N]
                                                api tool: make one approved picture (cached)
    images.py add --request REQ --file PATH     keep a picture a connector tool made for an
                                                approved request (checked, cached, logged)
    images.py list [--json]                     pictures kept, with their provenance

Files (in the state folder): images/requests/<REQ>.json, images/usage.jsonl,
images/provenance.jsonl, images/cache/. The approval itself is in
approvals.jsonl, written only by the approval hook from the owner's message.
Scheduled runs never ask for or make pictures (they use code scenes).
"""
from __future__ import annotations

import argparse
import base64
import datetime as _dt
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

TOOLS = ("none", "canva", "figma", "api")
MAX_PER_REQUEST = 6
ID_RE = re.compile(r"^img-[0-9a-f]{10}$")
NO_WORDS = ("no words, letters, numbers, logos, signatures or watermarks anywhere in the picture; "
            "leave calm empty space for a headline that is added later")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")


# ---------------------------------------------------------------- paths and settings
def folder(root: pathlib.Path) -> pathlib.Path:
    return root / "images"


def settings(root: pathlib.Path) -> dict:
    images = wf_state.load_profile(root).get("images") or {}
    api = {**wf_state.PROFILE_DEFAULTS["images"]["api"], **(images.get("api") or {})}
    tool = images.get("tool") if images.get("tool") in TOOLS else "none"
    return {"tool": tool, "cost_note": images.get("cost_note", ""), "api": api}


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def read_jsonl(path: pathlib.Path) -> list:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def append_jsonl(path: pathlib.Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": now(), **record}, sort_keys=True) + "\n")


def request_sha(req: dict) -> str:
    core = {k: req.get(k) for k in ("id", "item", "tool", "prompts", "count", "model")}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode("utf-8")).hexdigest()


def request_path(root: pathlib.Path, req_id: str) -> pathlib.Path:
    return folder(root) / "requests" / f"{req_id}.json"


def load_request(root: pathlib.Path, req_id: str) -> Optional[dict]:
    if not ID_RE.match(req_id or ""):
        return None
    path = request_path(root, req_id)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def requests(root: pathlib.Path) -> list:
    out = []
    for path in sorted((folder(root) / "requests").glob("img-*.json")):
        req = load_request(root, path.stem)
        if req:
            out.append(req)
    return sorted(out, key=lambda r: r.get("made", ""))


# ---------------------------------------------------------------- approval and counts
def approval(root: pathlib.Path, req: dict) -> Optional[dict]:
    """The owner's active approval of this exact request, or None."""
    rec = wf_state.active_approval(root, f"images-{req['id']}")
    if not rec or rec.get("kind") != "images" or rec.get("post_sha") != request_sha(req):
        return None
    return rec


def used(root: pathlib.Path, req_id: str) -> int:
    return sum(1 for r in read_jsonl(folder(root) / "usage.jsonl") if r.get("request") == req_id)


def kept(root: pathlib.Path, req_id: str) -> int:
    return sum(1 for r in read_jsonl(folder(root) / "provenance.jsonl") if r.get("request") == req_id)


def remaining(root: pathlib.Path, req: dict) -> int:
    if not approval(root, req):
        return 0
    return max(0, int(req.get("count", 0)) - used(root, req["id"]))


def record_use(root: pathlib.Path, req_id: str, how: str) -> None:
    append_jsonl(folder(root) / "usage.jsonl", {"request": req_id, "how": how})


def approve(root: pathlib.Path, req_id: str, session: str) -> str:
    """Called by the approval hook when the owner types `approve images <REQ-ID>`."""
    req = load_request(root, req_id)
    if not req:
        return f"NOT recorded: no picture request {req_id}."
    tool = settings(root)["tool"]
    if req.get("tool") != tool:
        return (f"NOT recorded: {req_id} was made for {req.get('tool')}, but the image tool is now "
                f"{tool}. Ask for the pictures again.")
    if wf_state.scheduled_run():
        return "NOT recorded: scheduled runs don't make pictures."
    wf_state.append_approval(root, {"action": "approve", "kind": "images", "id": f"images-{req_id}",
                                    "post_sha": request_sha(req), "count": req["count"], "tool": tool,
                                    "session": session})
    cost = f" Cost note: {req['cost_note']}." if req.get("cost_note") else ""
    return (f"Recorded {wf_state.owner_name(root)}'s approval of {req_id}: up to {req['count']} "
            f"picture(s) with {tool} for {req['item']}.{cost}")


# ---------------------------------------------------------------- prompt
def brand_style(root: pathlib.Path) -> dict:
    """Colours and picture style from the owner's brand (or the default preset)."""
    engine = wf_state.engine_dir()
    sys.path.insert(0, str(engine))
    try:
        import brand as brand_mod  # noqa: E402
        b = brand_mod.load(root / "brand.json") if (root / "brand.json").is_file() else brand_mod.load()
    except (Exception, SystemExit):  # noqa: BLE001 - a broken brand must not stop a prompt; the renderer reports it
        return {"colors": {}, "image_style": "", "look": ""}
    return {"colors": b.get("colors", {}), "image_style": b.get("image_style", ""), "look": b.get("look", "")}


def build_prompt(root: pathlib.Path, subject: str) -> str:
    subject = " ".join(subject.split())
    if not subject:
        raise SystemExit("Give the picture's subject.")
    s = brand_style(root)
    c = s["colors"]
    palette = ", ".join(f"{k} {c[k]}" for k in ("background", "accent", "surface", "line") if c.get(k))
    parts = [f"A picture for a LinkedIn post, portrait 4:5. Subject: {subject}."]
    if s["image_style"]:
        parts.append(f"Style: {s['image_style']}.")
    if s["look"]:
        parts.append(f"Overall look: {s['look']}.")
    if palette:
        parts.append(f"Keep to this palette: {palette}.")
    parts.append(f"Simple composition with one clear focal point; {NO_WORDS}.")
    return " ".join(parts)


# ---------------------------------------------------------------- commands
def refuse_scheduled() -> None:
    if wf_state.scheduled_run():
        raise SystemExit("Scheduled runs don't ask for or make pictures: use the engine's code scenes. "
                         "Pictures are made in a live session after the owner's approval.")


def cmd_status(root, args) -> int:
    st = settings(root)
    rows = []
    for req in requests(root):
        ok = bool(approval(root, req))
        rows.append({"id": req["id"], "item": req["item"], "tool": req["tool"], "count": req["count"],
                     "approved": ok, "left": remaining(root, req) if ok else 0,
                     "kept": kept(root, req["id"])})
    if args.json:
        print(json.dumps({"tool": st["tool"], "cost_note": st["cost_note"], "requests": rows}, indent=2))
        return 0
    print(f"Image tool: {st['tool']}" + (f" ({st['cost_note']})" if st["cost_note"] else ""))
    if st["tool"] == "none":
        print("Pictures are the visual engine's code scenes. Nothing is paid for.")
    for r in rows:
        state = f"approved, {r['left']} left" if r["approved"] else "waiting for approval"
        print(f"  {r['id']}  {r['item']}  {r['tool']}  {state}  kept {r['kept']}")
    return 0


def cmd_prompt(root, args) -> int:
    print(build_prompt(root, args.subject))
    return 0


def cmd_request(root, args) -> int:
    refuse_scheduled()
    st = settings(root)
    if st["tool"] == "none":
        raise SystemExit("No image tool is set up, so pictures come from the engine's code scenes. "
                         "The owner can pick one with /setup images.")
    subjects = [s for s in args.subject if s.strip()]
    if not subjects or len(subjects) > MAX_PER_REQUEST:
        raise SystemExit(f"Ask for between one and {MAX_PER_REQUEST} pictures in one request.")
    if st["tool"] == "api" and not (st["api"].get("base_url") and st["api"].get("model")):
        raise SystemExit("The API image tool needs a base URL and model: run /setup images again.")
    prompts = [build_prompt(root, s) for s in subjects]
    made = now()
    req_id = "img-" + hashlib.sha256(f"{args.item}|{st['tool']}|{made}|{prompts}".encode("utf-8")).hexdigest()[:10]
    req = {"id": req_id, "item": args.item, "tool": st["tool"], "count": len(prompts), "prompts": prompts,
           "cost_note": st["cost_note"], "made": made}
    if st["tool"] == "api":
        req["model"] = st["api"]["model"]
    req["sha"] = request_sha(req)
    path = request_path(root, req_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(req, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Picture request {req_id} for {args.item}: {len(prompts)} picture(s) with {st['tool']}.")
    if st["cost_note"]:
        print(f"Cost note from setup: {st['cost_note']}")
    else:
        print("This tool may charge for each picture; check its pricing.")
    for i, p in enumerate(prompts, 1):
        print(f"  {i}. {p}")
    print(f"Nothing is made until the owner types: approve images {req_id}")
    return 0


def need_pillow() -> None:
    """Pictures are checked and converted with Pillow; stop before anything is counted or made."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        raise SystemExit("Pillow is needed to check pictures: run python3 -m pip install pillow, then try again.")


def is_image(raw: bytes) -> bool:
    if not raw.startswith(MAGIC) or (raw.startswith(b"RIFF") and raw[8:12] != b"WEBP"):
        return False
    try:
        from PIL import Image
        Image.open(io.BytesIO(raw)).verify()
    except Exception:  # noqa: BLE001 - any decode problem means it isn't a usable picture
        return False
    return True


def to_png(raw: bytes) -> bytes:
    from PIL import Image
    img = Image.open(io.BytesIO(raw))
    img.load()
    out = io.BytesIO()
    img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB").save(out, "PNG", optimize=True)
    return out.getvalue()


def keep(root: pathlib.Path, req: dict, raw: bytes, source: str, prompt: str, extra: dict) -> dict:
    png = to_png(raw)
    digest = hashlib.sha256(png).hexdigest()
    cache = folder(root) / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"{digest[:16]}.png"
    path.write_bytes(png)
    prov = {"source": source, "tool": req["tool"], "request": req["id"], "item": req["item"],
            "prompt_sha": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16], **extra}
    append_jsonl(folder(root) / "provenance.jsonl", {"file": str(path), "sha256": digest, "prompt": prompt, **prov})
    return {"file": str(path), "provenance": prov}


def safe_url(base: str) -> str:
    u = urllib.parse.urlparse(base)
    if u.scheme == "https" or (u.scheme == "http" and u.hostname in LOCAL_HOSTS):
        return base.rstrip("/")
    raise SystemExit("The image API base URL must start with https://.")


def call_api(api: dict, prompt: str) -> bytes:
    key = os.environ.get(api.get("key_env") or "", "")
    if not key:
        raise SystemExit(f"The API key isn't set: put it in the {api.get('key_env')} environment variable. "
                         "The key is never saved by the plugin.")
    body = {"model": api["model"], "prompt": prompt, "n": 1, "response_format": "b64_json"}
    if api.get("size"):
        body["size"] = api["size"]
    req = urllib.request.Request(safe_url(api["base_url"]) + "/images/generations",
                                 data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"The image API refused the call ({exc.code}). Nothing was kept.")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise SystemExit(f"The image API couldn't be reached or answered oddly ({exc}). Nothing was kept.")
    item = (data.get("data") or [{}])[0]
    if item.get("b64_json"):
        return base64.b64decode(item["b64_json"])
    if item.get("url"):
        with urllib.request.urlopen(safe_url(item["url"]), timeout=180) as resp:
            return resp.read()
    raise SystemExit("The image API answered without a picture. Nothing was kept.")


def cache_key(api: dict, prompt: str) -> str:
    return hashlib.sha256(json.dumps([api.get("base_url"), api.get("model"), api.get("size"), prompt])
                          .encode("utf-8")).hexdigest()


def cmd_generate(root, args) -> int:
    refuse_scheduled()
    need_pillow()
    req = load_request(root, args.request)
    if not req:
        raise SystemExit(f"No picture request {args.request}.")
    st = settings(root)
    if req["tool"] != "api" or st["tool"] != "api":
        raise SystemExit("generate is for the API image tool. For Canva or Figma, call the connector's "
                         "generate tool (the guard counts it) and keep the result with add.")
    if not approval(root, req):
        raise SystemExit(f"Not approved. Nothing is made until the owner types: approve images {req['id']}")
    if req.get("model") != st["api"]["model"]:
        raise SystemExit(f"{req['id']} was approved for model {req.get('model')}, but setup now names "
                         f"{st['api']['model']}. Ask for the pictures again.")
    idx = args.subject_index - 1
    if not 0 <= idx < len(req["prompts"]):
        raise SystemExit(f"{req['id']} has {len(req['prompts'])} picture(s).")
    prompt = req["prompts"][idx]
    key = cache_key(st["api"], prompt)
    index_path = folder(root) / "cache" / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.is_file() else {}
    hit = index.get(key)
    if hit and pathlib.Path(hit["file"]).is_file():
        print(json.dumps({"file": hit["file"], "provenance": {**hit["provenance"], "cached": True}}))
        return 0
    if remaining(root, req) < 1:
        raise SystemExit(f"All approved pictures for {req['id']} are used. Ask for more with request.")
    if not os.environ.get(st["api"].get("key_env") or ""):
        raise SystemExit(f"The API key isn't set: put it in the {st['api'].get('key_env')} environment "
                         "variable. The key is never saved by the plugin.")
    safe_url(st["api"]["base_url"])
    # Counted before the call: a call that fails after reaching the API may still be charged.
    record_use(root, req["id"], "api")
    raw = call_api(st["api"], prompt)
    if not is_image(raw):
        raise SystemExit("The image API's answer isn't a PNG, JPEG or WebP picture. Nothing was kept.")
    out = keep(root, req, raw, "image api", prompt, {"model": st["api"]["model"]})
    index[key] = out
    index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out))
    return 0


def cmd_add(root, args) -> int:
    refuse_scheduled()
    need_pillow()
    req = load_request(root, args.request)
    if not req:
        raise SystemExit(f"No picture request {args.request}.")
    if req["tool"] not in ("canva", "figma"):
        raise SystemExit("add keeps pictures made by Canva or Figma. The API tool keeps its own with generate.")
    if not approval(root, req):
        raise SystemExit(f"Not approved. Nothing is kept until the owner types: approve images {req['id']}")
    if kept(root, req["id"]) >= used(root, req["id"]):
        raise SystemExit(f"No counted {req['tool']} generation is waiting to be kept for {req['id']}. "
                         "Generate with the connector first (the guard counts it).")
    path = pathlib.Path(args.file).expanduser()
    if not path.is_file():
        raise SystemExit(f"No file at {path}.")
    raw = path.read_bytes()
    if not is_image(raw):
        raise SystemExit(f"{path.name} isn't a PNG, JPEG or WebP picture.")
    idx = min(kept(root, req["id"]), len(req["prompts"]) - 1)
    print(json.dumps(keep(root, req, raw, f"{req['tool']} connector", req["prompts"][idx],
                          {"original_name": path.name})))
    return 0


def cmd_list(root, args) -> int:
    rows = read_jsonl(folder(root) / "provenance.jsonl")
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print("No pictures kept yet.")
    for r in rows:
        print(f"{pathlib.Path(r['file']).name}  {r['source']}  {r['request']}  {r['item']}")
    return 0


def main(argv) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    pr = sub.add_parser("prompt")
    pr.add_argument("--subject", required=True)
    rq = sub.add_parser("request")
    rq.add_argument("--item", required=True)
    rq.add_argument("--subject", action="append", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--request", required=True)
    g.add_argument("--subject-index", type=int, default=1)
    a = sub.add_parser("add")
    a.add_argument("--request", required=True)
    a.add_argument("--file", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    root = wf_state.state_dir()
    return {"status": cmd_status, "prompt": cmd_prompt, "request": cmd_request, "generate": cmd_generate,
            "add": cmd_add, "list": cmd_list}[args.cmd](root, args)


if __name__ == "__main__":
    import tools_env  # noqa: E402  (run on the state folder's private Python if this one lacks the picture libraries)
    tools_env.reexec_if_needed()
    sys.exit(main(sys.argv[1:]))
