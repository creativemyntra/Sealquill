#!/usr/bin/env python3
"""The software the drawing scripts need, and a private Python for it.

Sealquill's workflow, rule checks and hooks run on plain Python 3.9+. Only the
drawing scripts need two Python libraries (CairoSVG and Pillow), CairoSVG needs
the system Cairo library, and motion and slide videos need ffmpeg.

`/setup install` checks all of these in one pass and prints the exact line for
this computer for anything missing. On the owner's yes it makes a private Python
environment inside the state folder (<state>/tools/venv) and installs CairoSVG
and Pillow there, so nothing is installed into the system Python. The drawing
scripts call reexec_if_needed() first: when the libraries are missing from the
Python that started them and the private one has them, they run again on it.
Hooks never use it. Cairo and ffmpeg stay the owner's step: they are system
software, so the check prints the line and checks again after they run it.
"""
from __future__ import annotations

import ctypes.util
import importlib.util
import os
import pathlib
import platform
import shutil
import subprocess
import sys
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_state  # noqa: E402

LIBS = ("cairosvg", "pillow")
IMPORT_NAMES = {"cairosvg": "cairosvg", "pillow": "PIL"}
REEXEC_FLAG = "SEALQUILL_TOOLS_PY"


def venv_dir(root: pathlib.Path) -> pathlib.Path:
    return root / "tools" / "venv"


def venv_python(root: pathlib.Path) -> Optional[pathlib.Path]:
    """The private Python in the state folder, if it exists."""
    base = venv_dir(root)
    for rel in ("bin/python3", "bin/python", "Scripts/python.exe"):
        path = base / rel
        if path.is_file():
            return path
    return None


def missing_here() -> list:
    """Picture libraries the running Python lacks (pip names)."""
    return [lib for lib in LIBS if importlib.util.find_spec(IMPORT_NAMES[lib]) is None]


def reexec_if_needed() -> None:
    """Run the current script again on the private Python when this one lacks the
    picture libraries and that one exists. Does nothing in a re-run, so it can't loop."""
    if os.environ.get(REEXEC_FLAG) or not missing_here():
        return
    try:
        root = wf_state.state_dir()
        py = venv_python(root)
    except Exception:  # noqa: BLE001 (no state folder yet: carry on and let the import fail as before)
        return
    # A venv's python is often a link to the system one, so compare the environments, not the files.
    if not py or pathlib.Path(sys.prefix).resolve() == venv_dir(root).resolve():
        return
    os.environ[REEXEC_FLAG] = str(py)
    argv = [str(py), os.path.abspath(sys.argv[0])] + sys.argv[1:]
    if os.name == "nt":
        sys.exit(subprocess.call(argv))
    os.execv(str(py), argv)


# ---------------------------------------------------------------- the check

def system_kind() -> str:
    """mac, apt (Debian/Ubuntu), dnf (Fedora), windows, or other."""
    if sys.platform == "darwin":
        return "mac"
    if os.name == "nt":
        return "windows"
    if shutil.which("apt-get"):
        return "apt"
    if shutil.which("dnf"):
        return "dnf"
    return "other"


# Lines the owner runs themselves. Only well-known package names.
SYSTEM_LINES = {
    "cairo": {"mac": "brew install cairo", "apt": "sudo apt install libcairo2",
              "dnf": "sudo dnf install cairo",
              "windows": "install the GTK runtime for Windows, which includes Cairo, then open a new terminal",
              "other": "install the Cairo library with your system's package manager"},
    "ffmpeg": {"mac": "brew install ffmpeg", "apt": "sudo apt install ffmpeg", "dnf": "sudo dnf install ffmpeg",
               "windows": "winget install ffmpeg", "other": "install ffmpeg with your system's package manager"},
    "venv": {"apt": "sudo apt install python3-venv", "dnf": "sudo dnf install python3",
             "mac": "install Python 3 from python.org or with `brew install python`",
             "windows": "install Python 3 from python.org (tick 'Add python.exe to PATH')",
             "other": "install a Python 3 that includes the venv module"},
}


def _probe(py: str, code: str) -> tuple:
    try:
        run = subprocess.run([py, "-I", "-c", code], capture_output=True, text=True, encoding="utf-8",
                             timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    lines = (run.stderr or run.stdout).strip().splitlines()
    return run.returncode == 0, (lines[-1] if lines else "")


def picture_python(root: pathlib.Path) -> Optional[str]:
    """The Python that has both picture libraries: this one, else the private one."""
    if not missing_here():
        return sys.executable
    py = venv_python(root)
    if py and _probe(str(py), "import PIL, importlib.util as u; assert u.find_spec('cairosvg')")[0]:
        return str(py)
    return None


def cairo_ok(py: Optional[str]) -> tuple:
    """Can CairoSVG load the Cairo library? Without a Python that has CairoSVG, look for the library."""
    if py:
        ok, detail = _probe(py, "import cairosvg")
        return ok, ("" if ok else detail)
    found = ctypes.util.find_library("cairo") or ctypes.util.find_library("cairo-2") \
        or ctypes.util.find_library("libcairo-2")
    return bool(found), ("" if found else "no library called cairo was found")


def check(root: pathlib.Path, mode: str = "") -> list:
    """Rows of (level, name, detail, line_to_run). Level is PASS, MISSING or OPTIONAL."""
    kind = system_kind()
    rows = []
    py_ok = sys.version_info >= (3, 9)
    rows.append(("PASS" if py_ok else "MISSING", "Python 3.9 or newer", sys.version.split()[0],
                 "" if py_ok else SYSTEM_LINES["venv"][kind]))
    py = picture_python(root)
    where = "" if not py else ("this Python" if py == sys.executable else "the private Python in the state folder")
    rows.append(("PASS" if py else "MISSING", "CairoSVG and Pillow (drawing)", where,
                 "" if py else "/setup install (asks first, then installs them into the state folder)"))
    ok, detail = cairo_ok(py)
    rows.append(("PASS" if ok else "MISSING", "Cairo library (used by CairoSVG)", detail,
                 "" if ok else SYSTEM_LINES["cairo"][kind]))
    ff = shutil.which("ffmpeg")
    level = "PASS" if ff else ("OPTIONAL" if mode != "full" else "MISSING")
    rows.append((level, "ffmpeg (motion loops and slide videos)",
                 ff or ("Lite makes still cards only, so it isn't needed" if mode != "full" else "stills only until it's there"),
                 "" if ff else SYSTEM_LINES["ffmpeg"][kind]))
    profile = wf_state.load_profile(root) if (root / "profile.json").is_file() else {}
    narr = profile.get("narration") or {}
    if narr.get("on") and narr.get("tool") == "kokoro":
        have = bool(narr.get("python")) and pathlib.Path(narr.get("python")).is_file()
        rows.append(("PASS" if have else "MISSING", "Free Kokoro voice (narration is on)", "",
                     "" if have else "/setup narration --install (about 350 MB, asks first)"))
    else:
        rows.append(("OPTIONAL", "Free Kokoro voice", "narration is off", ""))
    return rows


def venv_problem() -> str:
    """Why a private Python can't be made here, or ''."""
    if importlib.util.find_spec("venv") is None or importlib.util.find_spec("ensurepip") is None:
        return "this Python has no working venv module: " + SYSTEM_LINES["venv"][system_kind()]
    return ""


def install(root: pathlib.Path, stream=print) -> tuple:
    """Make <state>/tools/venv and install CairoSVG and Pillow into it. Returns (ok, python path or reason)."""
    problem = venv_problem()
    if problem:
        return False, problem
    target = venv_dir(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not venv_python(root):
        stream(f"Making a private Python in {target} ...")
        run = subprocess.run([sys.executable, "-m", "venv", str(target)], capture_output=True, text=True,
                             encoding="utf-8")
        if run.returncode != 0 or not venv_python(root):
            tail = (run.stderr or run.stdout).strip().splitlines()[-1:] or [""]
            return False, "could not make the private Python: " + tail[0] + \
                ("; " + SYSTEM_LINES["venv"][system_kind()] if "ensurepip" in tail[0] else "")
    py = str(venv_python(root))
    stream("Installing CairoSVG and Pillow into it (from the Python package index) ...")
    run = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", *LIBS],
                         capture_output=True, text=True, encoding="utf-8")
    if run.returncode != 0:
        tail = (run.stderr or run.stdout).strip().splitlines()[-1:] or [""]
        return False, "pip could not install them: " + tail[0]
    return True, py


def platform_note() -> str:
    return f"{platform.system() or sys.platform} ({system_kind()})"
