#!/usr/bin/env python3
"""The software the drawing scripts need, and a private Python for it.

Sealquill's workflow, rule checks and hooks run on plain Python 3.9+. Only the
drawing scripts need Pillow plus a drawing library: CairoSVG (which needs the
system Cairo library) or resvg (a self-contained package that needs nothing
else). Motion and slide videos need ffmpeg.

`/setup install` checks all of these in one pass. On the owner's single yes
(`/setup install --yes`) it makes a private Python inside the state folder
(<state>/tools/venv), installs Pillow, CairoSVG and resvg there (nothing goes
into the system Python), and installs ffmpeg where it can do so for this user
without admin rights: winget on Windows, Homebrew on macOS. On Linux, ffmpeg
needs sudo, so it prints the line for the owner to run. The drawing scripts call
reexec_if_needed() first: when the running Python can't draw and the private
one can, they run again on it. Hooks and scheduled runs never install anything.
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

REEXEC_FLAG = "SEALQUILL_TOOLS_PY"


def pip_libs(version=None) -> list:
    """What the private Python gets. resvg's package needs Python 3.10 or newer. tzdata is the time zone
    database, which Python on Windows doesn't ship; the calendar reads it from here."""
    version = version or sys.version_info
    return ["pillow", "cairosvg", "tzdata"] + (["resvg-py"] if tuple(version[:2]) >= (3, 10) else [])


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


def cairo_library() -> str:
    """The system Cairo library CairoSVG loads, or ''."""
    return ctypes.util.find_library("cairo") or ctypes.util.find_library("cairo-2") \
        or ctypes.util.find_library("libcairo-2") or ""


def missing_here() -> list:
    """What the running Python lacks to draw: 'pillow' and/or 'renderer' (CairoSVG with
    the Cairo library, or resvg)."""
    gone = []
    if importlib.util.find_spec("PIL") is None:
        gone.append("pillow")
    resvg = importlib.util.find_spec("resvg_py") is not None
    cairo = importlib.util.find_spec("cairosvg") is not None and bool(cairo_library())
    if not (resvg or cairo):
        gone.append("renderer")
    return gone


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


def ffmpeg_path(name: str = "ffmpeg") -> Optional[str]:
    """ffmpeg (or ffprobe) on PATH, or where /setup install puts it when this window's
    PATH doesn't know yet: winget's links folder on Windows, Homebrew's bin on macOS."""
    found = shutil.which(name)
    if found:
        return found
    spots = []
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            spots.append(pathlib.Path(local) / "Microsoft" / "WinGet" / "Links" / f"{name}.exe")
            spots.extend(sorted((pathlib.Path(local) / "Microsoft" / "WinGet" / "Packages")
                                .glob(f"Gyan.FFmpeg*/*/bin/{name}.exe"), reverse=True))
    elif sys.platform == "darwin":
        spots += [pathlib.Path("/opt/homebrew/bin") / name, pathlib.Path("/usr/local/bin") / name]
    for spot in spots:
        if spot.is_file():
            return str(spot)
    return None


def brew_path() -> Optional[str]:
    found = shutil.which("brew")
    if found:
        return found
    for spot in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew"):
        if os.path.isfile(spot):
            return spot
    return None


def winget_path() -> Optional[str]:
    found = shutil.which("winget")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA", "")
    spot = pathlib.Path(local) / "Microsoft" / "WindowsApps" / "winget.exe" if local else None
    return str(spot) if spot and spot.exists() else None


def ffmpeg_installer(kind: str = "") -> Optional[list]:
    """The command /setup install --yes runs for ffmpeg on this computer, or None when it
    needs admin rights (Linux) or no package manager is there."""
    kind = kind or system_kind()
    if kind == "windows" and winget_path():
        return [winget_path(), "install", "--id", "Gyan.FFmpeg", "-e", "--scope", "user", "--silent",
                "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"]
    if kind == "mac" and brew_path():
        return [brew_path(), "install", "ffmpeg"]
    return None


def install_ffmpeg(stream=print) -> tuple:
    """Install ffmpeg for this user on the owner's yes. Returns (ok, path or reason)."""
    have = ffmpeg_path()
    if have:
        return True, have
    cmd = ffmpeg_installer()
    if not cmd:
        return False, "ffmpeg needs your system's package manager here: " + SYSTEM_LINES["ffmpeg"][system_kind()]
    stream("Installing ffmpeg with " + ("winget (for your user only, no admin)" if "winget" in cmd[0].lower()
                                       else "Homebrew") + " ...")
    try:
        run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=1800)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"the installer didn't run: {exc}"
    have = ffmpeg_path()
    if have and ffmpeg_path("ffprobe"):
        return True, have
    tail = (run.stderr or run.stdout).strip().splitlines()[-1:] or [f"exit code {run.returncode}"]
    return False, "ffmpeg didn't install: " + tail[0]


# Lines the owner runs themselves. Only well-known package names.
SYSTEM_LINES = {
    "cairo": {"mac": "brew install cairo", "apt": "sudo apt install libcairo2",
              "dnf": "sudo dnf install cairo",
              "windows": "install the GTK runtime for Windows, which includes Cairo, then open a new terminal",
              "other": "install the Cairo library with your system's package manager"},
    "ffmpeg": {"mac": "brew install ffmpeg", "apt": "sudo apt install ffmpeg", "dnf": "sudo dnf install ffmpeg",
               "windows": "winget install --id Gyan.FFmpeg -e --scope user",
               "other": "install ffmpeg with your system's package manager"},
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


CAN_DRAW = ("import PIL, importlib.util as u\n"
            "try:\n    import resvg_py\nexcept ImportError:\n    import cairosvg")


def picture_python(root: pathlib.Path) -> Optional[str]:
    """The Python that can draw (Pillow plus resvg or a working CairoSVG): this one, else the private one."""
    if not missing_here():
        return sys.executable
    py = venv_python(root)
    if py and _probe(str(py), CAN_DRAW)[0]:
        return str(py)
    return None


def renderer_of(py: Optional[str]) -> str:
    """'cairo', 'resvg' or '' for the Python that draws (CairoSVG first, as the engine does)."""
    if not py:
        return ""
    if _probe(py, "import cairosvg")[0]:
        return "cairo"
    return "resvg" if _probe(py, "import resvg_py")[0] else ""


def cairo_ok(py: Optional[str]) -> tuple:
    """Can CairoSVG load the Cairo library? Without a Python that has CairoSVG, look for the library."""
    if py:
        ok, detail = _probe(py, "import cairosvg")
        return ok, ("" if ok else detail)
    found = cairo_library()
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
    rows.append(("PASS" if py else "MISSING", "Pillow and a drawing library (pictures)", where,
                 "" if py else "/setup install --yes (asks first; installs into the state folder only)"))
    ok, detail = cairo_ok(py)
    if not ok and renderer_of(py) == "resvg":
        rows.append(("OPTIONAL", "Cairo library", "not needed: resvg draws the pictures", ""))
    else:
        rows.append(("PASS" if ok else "MISSING", "Cairo library (used by CairoSVG)", detail,
                     "" if ok else "/setup install --yes (adds resvg, which needs no Cairo)"))
    ff = ffmpeg_path()
    level = "PASS" if ff else ("OPTIONAL" if mode != "full" else "MISSING")
    line = "" if ff else ("/setup install --yes (asks first)" if ffmpeg_installer(kind) else SYSTEM_LINES["ffmpeg"][kind])
    rows.append((level, "ffmpeg (motion loops and slide videos)",
                 ff or ("Lite makes still cards only, so it isn't needed" if mode != "full" else "stills only until it's there"),
                 line))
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
    """Make <state>/tools/venv and install Pillow, CairoSVG and resvg into it. Returns (ok, python path or reason)."""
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
    ver = _probe(py, "import sys; print(sys.version_info[0], sys.version_info[1])")
    libs = pip_libs(tuple(int(x) for x in ver[1].split())) if ver[0] and ver[1] else pip_libs()
    stream("Installing " + ", ".join(libs) + " into it (from the Python package index) ...")
    run = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", *libs],
                         capture_output=True, text=True, encoding="utf-8")
    if run.returncode != 0:
        tail = (run.stderr or run.stdout).strip().splitlines()[-1:] or [""]
        return False, "pip could not install them: " + tail[0]
    return True, py


def platform_note() -> str:
    return f"{platform.system() or sys.platform} ({system_kind()})"
