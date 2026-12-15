#!/usr/bin/env python3
"""Check LinkedIn content against the owner's content rules.

Usage:
    lint_content.py ITEM.md [--json]          lint the public sections of an item file
    lint_content.py --text "post text" [--json]
    echo "post text" | lint_content.py - [--json]

Exit codes: 0 clean (warnings allowed), 1 rule errors, 2 usage error.

Rules (word lists in config/rules.json; switches in <state>/profile.json):
  error  any digit, month, weekday, relative date, quantity word, %, currency
  error  a name from the local denylist (always on)
  error  banned AI-signature phrases, em dash, "replaces the team" claims
  error  over the LinkedIn length limits
  warn   hashtags outside the profile's range, denylist file missing

Source rule (item files only, on for every owner, no switch):
  error  unsourced-claim: a public sentence that reads as a factual claim (a
         digit, or a phrase in config/rules.json claim_markers) with no
         sourced line in the item's `## Claims`
  error  claim-no-source: a `## Claims` line whose source is missing, is not
         a link listed in `## Sources`, and is not marked `own:`
  warn   claim-not-found: a sourced claim whose words are not in the text
`state_cli.py cut-unsourced ITEM` cuts what these errors name and lists it
under `## Cut claims`, which the review pack shows to the owner.

A `## Claims` line is `- <words as they appear in the text> | <link>`, or
`- <words> | own: <what the owner saw>` for the owner's own experience; the
review pack lists every `own:` claim so the owner confirms it.

An item may list `allow:` words in its frontmatter (semicolon separated) to
pass a specific date or quantity finding, for example a product version. The
allow list never covers denylist names or the em dash, and the reviewer and
the approval pack show every allowed word to the owner.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

RULES_PATH = wf_state.config_dir() / "rules.json"


def load_rules(root: pathlib.Path | None = None) -> dict:
    """Word lists from the plugin, switched by the owner's profile.json."""
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    profile = wf_state.load_profile(root or wf_state.state_dir())
    switches = profile["rules"]
    rules["switches"] = switches
    rules["links_in_body"] = bool((profile.get("reach") or {}).get("links_in_body", False))
    hashtags = switches.get("hashtags")
    if isinstance(hashtags, dict):
        rules["hashtags"] = {**rules["hashtags"], **hashtags}
    extra = switches.get("extra_banned_phrases") or []
    rules["banned_phrases"] = list(rules["banned_phrases"]) + [p for p in extra if isinstance(p, str) and p]
    return rules


def load_denylist(root: pathlib.Path) -> tuple[list[str], bool]:
    """Return (names, found). Reads <state>/denylist.txt and LINKEDIN_DENYLIST."""
    paths = [root / "denylist.txt"]
    extra = os.environ.get("LINKEDIN_DENYLIST")
    if extra:
        paths.append(pathlib.Path(extra).expanduser())
    names, found = [], False
    for path in paths:
        if path.is_file():
            found = True
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    names.append(line)
    return names, found


def _word(term: str) -> re.Pattern:
    return re.compile(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", re.I)


def _finding(severity, rule, match, section, text, pos):
    line = text.count("\n", 0, pos) + 1
    return {"severity": severity, "rule": rule, "match": match, "section": section, "line": line}


def lint_text(text: str, section: str, rules: dict, denylist: list[str],
              allow: list[str] | None = None) -> list[dict]:
    allow_l = {a.lower() for a in (allow or [])}
    out: list[dict] = []
    on = {k: bool(v) for k, v in rules.get("switches", {}).items() if not isinstance(v, (dict, list))}
    dates, qty = on.get("dates", False), on.get("quantities", False)

    def add(sev, rule, m, overridable=True):
        token = m.group(0)
        if overridable and token.lower().strip() in allow_l:
            return
        out.append(_finding(sev, rule, token, section, text, m.start()))

    # Mask allowed compounds (double-check) before quantity checks.
    masked = text
    for phrase in rules.get("quantity_allow", []):
        masked = re.sub(re.escape(phrase), lambda m: " " * len(m.group(0)), masked, flags=re.I)

    for m in re.finditer(r"\S*\d\S*", text) if (dates or qty) else ():
        add("error", "no-digits", m)
    for month in rules["months"] if dates else ():
        for m in re.finditer(r"(?<![\w-])" + re.escape(month) + r"(?![\w-])", text):
            add("error", "no-months", m)
    ctx = "|".join(rules["may_context_words"])
    for m in re.finditer(r"\b(?:" + ctx + r")\s+(May)\b|\bMay\s+\d", text, re.I) if dates else ():
        if "May" in m.group(0):
            add("error", "no-months", m)
    for day in rules["weekdays"] if dates else ():
        for m in _word(day).finditer(text):
            add("error", "no-weekdays", m)
    for pattern in rules["relative_dates"] if dates else ():
        for m in re.finditer(r"\b" + pattern + r"\b", text, re.I):
            add("error", "no-relative-dates", m)
    for word in rules["quantity_words"] if qty else ():
        for m in _word(word).finditer(masked):
            add("error", "no-quantities", m)
    for phrase in rules["quantity_phrases"] if qty else ():
        for m in _word(phrase).finditer(text):
            add("error", "no-quantities", m)
    for sym in rules["symbols"] if qty else ():
        for m in re.finditer(re.escape(sym), text):
            add("error", "no-quantity-symbols", m)
    for phrase in rules["banned_phrases"] if on.get("banned_phrases", True) else ():
        pat = re.escape(phrase)
        pat = (r"(?<![\w-])" + pat) if phrase[0].isalnum() else pat
        pat = (pat + r"(?![\w-])") if phrase[-1].isalnum() else pat
        for m in re.finditer(pat, text, re.I):
            add("error", "banned-phrase", m)
    for pattern in rules["replace_people_patterns"] if on.get("replace_people", False) else ():
        for m in re.finditer(r"\b" + pattern + r"\b", text, re.I):
            add("error", "no-replacing-people", m, overridable=False)
    for m in re.finditer(rules["em_dash"], text) if on.get("em_dash", False) else ():
        add("error", "no-em-dash", m, overridable=False)
    for name in denylist:
        for m in _word(name).finditer(text):
            add("error", "denylist-name", m, overridable=False)

    limits = rules["length"]
    caps = {"post": limits["post_max_chars"], "first comment": limits["comment_max_chars"],
            "poll question": limits["poll_question_max_chars"]}
    if section in caps and len(text) > caps[section]:
        out.append({"severity": "error", "rule": "too-long", "match": f"{len(text)} chars",
                    "section": section, "line": 1})
    if section == "poll options":
        for i, opt in enumerate(o for o in text.splitlines() if o.strip()):
            opt = opt.lstrip("-* ").strip()
            if len(opt) > limits["poll_option_max_chars"]:
                out.append({"severity": "error", "rule": "poll-option-too-long", "match": opt,
                            "section": section, "line": i + 1})
    if section == "post":
        tags = re.findall(r"(?<!\w)#\w+", text)
        lo, hi = rules["hashtags"]["min"], rules["hashtags"]["max"]
        if not lo <= len(tags) <= hi:
            out.append({"severity": "warn", "rule": "hashtag-count", "match": f"{len(tags)} hashtags",
                        "section": section, "line": 1})
        if not rules.get("links_in_body", True):
            for m in URL.finditer(text):
                out.append({"severity": "warn", "rule": "link-in-body", "match": m.group(0),
                            "section": section, "line": text.count("\n", 0, m.start()) + 1})
    return out


# ---------------------------------------------------------- sources

URL = re.compile(r"https?://[^\s)>\]]+")
HASHTAG = re.compile(r"(?<!\w)#\w+")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
CLAIM_SECTIONS = ("post", "comment", "first comment", "article", "poll question", "visual text", "ebook")


def _norm(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text.strip(" .,;:!?\"'()[]-\u2022*>")


def parse_claims(body: str) -> list[dict]:
    """Lines of `## Claims`: words, the source as written, its kind and link."""
    out = []
    for line in wf_state.sections(body).get("claims", "").splitlines():
        line = line.strip()
        if not line or line[0] not in "-*\u2022":
            continue
        line = line.lstrip("-*\u2022 ").strip()
        words, sep, source = line.rpartition("|")
        if not sep:
            words, source = line, ""
        words, source = words.strip().strip('"\u201c\u201d'), source.strip()
        if not words:
            continue
        link = URL.search(source)
        if source.lower().startswith("own:") and source[4:].strip():
            kind = "own"
        elif link:
            kind = "link"
        else:
            kind = "none"
        out.append({"words": words, "source": source, "kind": kind, "link": link.group(0).rstrip(".,;") if link else ""})
    return out


def source_links(body: str) -> set:
    return {u.rstrip(".,;") for u in URL.findall(wf_state.sections(body).get("sources", ""))}


def split_sentences(line: str) -> list[str]:
    return [s for s in SENTENCE_END.split(line) if s.strip()]


def _bare(line: str) -> str:
    """A line without bullets, links and hashtags: what the claim check reads."""
    line = URL.sub(" ", line)
    line = HASHTAG.sub(" ", line)
    return line.lstrip("-*\u2022> ").strip()


def looks_like_claim(sentence: str, rules: dict, allow: list[str]) -> bool:
    allow_l = {a.lower() for a in allow}
    for token in re.findall(r"\S*\d\S*", sentence):
        if token.strip(".,;:!?()\"'").lower() not in allow_l:
            return True
    return any(re.search(r"(?<![\w-])" + m + r"(?![\w-])", sentence, re.I) for m in rules.get("claim_markers", []))


def _covers(claim: str, sentence: str) -> bool:
    c, s = _norm(claim), _norm(sentence)
    return bool(c) and bool(s) and (c in s or s in c)


def check_sources(body: str, public: dict, rules: dict, allow: list[str]) -> tuple[list[dict], list[dict]]:
    """Findings for the source rule, and the parsed claims (for the review pack)."""
    claims = parse_claims(body)
    listed = source_links(body)
    findings = []
    sourced = []
    for c in claims:
        if c["kind"] == "own" or (c["kind"] == "link" and c["link"] in listed):
            sourced.append(c)
            continue
        why = ("no source" if c["kind"] == "none" else
               f"link {c['link']} is not in ## Sources")
        findings.append({"severity": "error", "rule": "claim-no-source", "match": f"{c['words']} ({why})",
                         "section": "claims", "line": 0, "words": c["words"]})
    for section in CLAIM_SECTIONS:
        text = public.get(section, "")
        for n, line in enumerate(text.splitlines(), 1):
            for sentence in split_sentences(_bare(line)):
                if not looks_like_claim(sentence, rules, allow):
                    continue
                if any(_covers(c["words"], sentence) for c in sourced):
                    continue
                findings.append({"severity": "error", "rule": "unsourced-claim", "match": sentence.strip(),
                                 "section": section, "line": n})
    joined = _norm(" ".join(public.get(s, "") for s in CLAIM_SECTIONS))
    for c in sourced:
        if _norm(c["words"]) not in joined:
            findings.append({"severity": "warn", "rule": "claim-not-found", "match": c["words"],
                             "section": "claims", "line": 0})
    return findings, claims


def lint_item(path: pathlib.Path, root: pathlib.Path | None = None) -> dict:
    meta, body = wf_state.read_item(path)
    root = root or path.resolve().parents[3]
    rules = load_rules(root)
    denylist, found = load_denylist(root)
    allow = [a.strip() for a in meta.get("allow", "").split(";") if a.strip()]
    findings = []
    if not found:
        findings.append({"severity": "warn", "rule": "denylist-missing",
                         "match": str(root / "denylist.txt"), "section": "-", "line": 0})
    public = wf_state.public_text(body)
    if not public:
        findings.append({"severity": "error", "rule": "no-public-text",
                         "match": "no Post / Poll / Article section", "section": "-", "line": 0})
    for section, text in public.items():
        findings += lint_text(text, section, rules, denylist, allow)
    source_findings, claims = check_sources(body, public, rules, allow)
    findings += source_findings
    errors = [f for f in findings if f["severity"] == "error"]
    return {"item": meta.get("id", path.stem), "ok": not errors, "allowed": allow,
            "denylist_found": found, "findings": findings, "claims": claims}


def format_report(report: dict) -> str:
    head = f"{report['item']}: {'PASS' if report['ok'] else 'FAIL'}"
    lines = [head]
    if report.get("allowed"):
        lines.append("  allowed by item: " + ", ".join(report["allowed"]))
    for f in report["findings"]:
        lines.append(f"  {f['severity']:5} {f['rule']:22} [{f['section']} l{f['line']}] {f['match']}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    root = wf_state.state_dir()
    if args[0] == "--text" or args[0] == "-":
        text = args[1] if args[0] == "--text" and len(args) > 1 else sys.stdin.read()
        denylist, found = load_denylist(root)
        findings = lint_text(text, "post", load_rules(root), denylist)
        if not found:
            findings.append({"severity": "warn", "rule": "denylist-missing", "match": str(root / "denylist.txt"),
                             "section": "-", "line": 0})
        report = {"item": "text", "ok": not any(f["severity"] == "error" for f in findings),
                  "allowed": [], "denylist_found": found, "findings": findings}
    else:
        path = pathlib.Path(args[0])
        if not path.is_file():
            print(f"no such file: {path}", file=sys.stderr)
            return 2
        report = lint_item(path)
    print(json.dumps(report, indent=2) if as_json else format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
