"""Glance test for rendered pages.

Automated checks (per page, from the manifest the layouts write):
  picture     at least one scene or large icon on every LinkedIn page
  headline    10 words or fewer (single, explainer, carousel cover); 9 or fewer on carousel inner pages, 14 on the closing question
  words       words a reader must read (headline + body + labels; header/footer excluded):
              single 35, explainer 60, carousel page 40, ebook cover 25 (ebook inner pages exempt)
  size        no text under 20 px on a 1080 canvas; body copy 28 px or more
  contrast    4.5:1 for text under 40 px, 3:1 for larger text (WCAG AA)
  accent      the brand's accent colour used on at most one element
  content     every text on the asset, header, footer and stamp included, goes through the
              same rule check as the post (lint_content.py): the owner's blocked names and
              AI-phrasing list always, and dates, quantities and the em dash only when the
              owner has switched those rules on in profile.json

The human half of the test is in the SKILL.md files: look at the 360 px thumbnail and say
the one idea in a sentence. qa.py writes that thumbnail and a contact sheet for it.
"""
import json
import os
import pathlib
import sys

from PIL import Image

PLUGIN_SCRIPTS = pathlib.Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(PLUGIN_SCRIPTS))
import lint_content  # noqa: E402

LIMITS = {"single": (10, 35), "explainer": (12, 60), "carousel": (10, 40), "ebook_cover": (12, 25), "ebook": (14, 10_000)}


def content_rules(state_root=None):
    """(rules, denylist) for the owner: the same word lists and switches as the post check."""
    root = pathlib.Path(state_root) if state_root else None
    rules = lint_content.load_rules(root)
    denylist, _ = lint_content.load_denylist(root or lint_content.wf_state.state_dir())
    return rules, denylist


def content_issues(text, rules, denylist, allow=()):
    """Rule findings for one text on a visual, as readable strings."""
    findings = lint_content.lint_text(text, "visual", rules, denylist, list(allow))
    return [f"{f['rule']} '{f['match']}'" for f in findings if f["severity"] == "error"]


def check(manifest, rules, denylist=(), allow=()):
    kind = manifest.get("kind") or "single"
    head_max, words_max = LIMITS.get(kind, (10, 40))
    issues = []
    texts = manifest["texts"]
    reading = [t for t in texts if t["kind"] != "meta"]
    words = sum(t["words"] for t in reading)
    heads = [t for t in texts if t["kind"] == "headline"]
    if kind == "carousel" and manifest["name"].startswith("close"):
        head_max = 14  # the closing question is the post's own question
    elif kind == "carousel" and not manifest["name"].startswith("cover"):
        head_max = 9
    for h in heads:
        if h["words"] > head_max:
            issues.append(f"headline has {h['words']} words (max {head_max}): {h['text'][:60]}")
    if words > words_max:
        issues.append(f"{words} words to read (max {words_max}); cut copy or split the page")
    if kind != "ebook" and manifest["pictures"] < 1:
        issues.append("no picture: add a scene or a large icon")
    for t in texts:
        if t["size"] < 20:
            issues.append(f"text {t['size']} px is too small: {t['text'][:40]}")
        if t["kind"] == "body" and t["size"] < 28:
            issues.append(f"body text {t['size']} px under 28 px: {t['text'][:40]}")
        need = 3.0 if t["size"] >= 40 else 4.5
        if t["contrast"] < need:
            issues.append(f"contrast {t['contrast']}:1 under {need}:1 for '{t['text'][:30]}'")
    for t in texts:
        for hit in content_issues(t["text"], rules, list(denylist), allow):
            issues.append(f"content rule: {hit} in '{t['text'][:40]}'")
    if manifest["signal_uses"] > 1:
        issues.append(f"accent colour used on {manifest['signal_uses']} elements (max 1)")
    return {"page": manifest["name"], "kind": kind, "words": words, "pictures": manifest["pictures"],
            "signal_uses": manifest["signal_uses"], "pass": not issues, "issues": issues}


def thumbnail(img, width=360):
    h = int(img.height * width / img.width)
    return img.resize((width, h), Image.LANCZOS)


def contact_sheet(images, out, width=360, cols=3, pad=24, bg="#E9E4D8"):
    thumbs = [thumbnail(i, width) for i in images]
    rows = (len(thumbs) + cols - 1) // cols
    th = max(t.height for t in thumbs)
    sheet = Image.new("RGB", (cols * width + (cols + 1) * pad, rows * th + (rows + 1) * pad), bg)
    for i, t in enumerate(thumbs):
        sheet.paste(t, (pad + (i % cols) * (width + pad), pad + (i // cols) * (th + pad)))
    sheet.save(out)
    return out


def report(results, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    ok = all(r["pass"] for r in results)
    for r in results:
        mark = "PASS" if r["pass"] else "FAIL"
        print(f"{mark}  {r['page']:<18} words={r['words']:<3} pictures={r['pictures']} signal={r['signal_uses']}")
        for i in r["issues"]:
            print(f"      - {i}")
    return ok


if __name__ == "__main__":
    # qa.py <manifest.json>: re-print a saved report
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    sys.exit(0 if report(data, os.devnull) else 1)
