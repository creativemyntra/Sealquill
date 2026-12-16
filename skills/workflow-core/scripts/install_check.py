#!/usr/bin/env python3
"""Find other installed copies of this plugin, and other hooks that call Python by name.

Sealquill's own hooks never call python3 directly (hooks/run.sh and run.ps1 find
a real Python and skip the Windows Store shortcut). So a "Python was not found"
error on a hook comes from somewhere else, usually one of these:

  - an older copy of this plugin still installed, often under its old name
    linkedin-content-workflow, whose hooks ran "python3 ..." directly;
  - another plugin, or the owner's own settings, with a hook that starts with
    python3 or python.

    install_check.py            print what it found, one line each (exit 0)

Read-only: it only reads Claude Code's plugin list and settings files.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys

OLD_NAMES = ("linkedin-content-workflow",)
THIS_NAME = "sealquill"
# A hook command that runs Python by name (not through a launcher that checks it first).
BARE_PYTHON = re.compile(r"(?:^|[;&|(]\s*|\bexec\s+)(?:python3?|python3?\.exe)\s", re.I)


def claude_dir() -> pathlib.Path:
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return pathlib.Path(env).expanduser() if env else pathlib.Path.home() / ".claude"


def _read_json(path: pathlib.Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def installed(base: pathlib.Path) -> list[tuple[str, str, str]]:
    """(key name@marketplace, version, install path) for every installed plugin entry."""
    plugins = _read_json(base / "plugins" / "installed_plugins.json").get("plugins") or {}
    rows = []
    for key, entries in plugins.items():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries if isinstance(entries, list) else []:
            if isinstance(e, dict):
                rows.append((str(key), str(e.get("version", "")), str(e.get("installPath", ""))))
    return rows


def enabled(base: pathlib.Path, key: str) -> bool:
    flags = _read_json(base / "settings.json").get("enabledPlugins")
    if not isinstance(flags, dict) or key not in flags:
        return True  # not listed: assume on, so nothing is missed
    return bool(flags[key])


def bare_python_hooks(hooks: dict) -> bool:
    for groups in (hooks or {}).values():
        for group in groups if isinstance(groups, list) else []:
            for hook in (group or {}).get("hooks", []) if isinstance(group, dict) else []:
                if isinstance(hook, dict) and BARE_PYTHON.search(str(hook.get("command", ""))):
                    return True
    return False


def this_version(plugin_root: pathlib.Path) -> str:
    return str(_read_json(plugin_root / ".claude-plugin" / "plugin.json").get("version", ""))


def findings(plugin_root: pathlib.Path, base: pathlib.Path | None = None) -> list[str]:
    base = base or claude_dir()
    here = plugin_root.resolve()
    mine = this_version(plugin_root)
    out = []
    for key, version, path in installed(base):
        name = key.split("@")[0]
        if not enabled(base, key):
            continue
        same_folder = False
        try:
            same_folder = bool(path) and pathlib.Path(path).resolve() == here
        except OSError:
            pass
        if name in OLD_NAMES:
            out.append(f"An older copy of this plugin is still installed as {key} ({version or 'unknown version'}). "
                       f"Its hooks run python3 directly, which shows 'Python was not found' on Windows. "
                       f"Remove it: /plugin uninstall {key}")
            continue
        if name == THIS_NAME and not same_folder and version and mine and version != mine:
            out.append(f"Another copy of Sealquill ({version}) is installed besides this one ({mine}). "
                       f"Keep one: /plugin, Installed tab, then update or uninstall {key}")
            continue
        if name not in (THIS_NAME,) + OLD_NAMES and path:
            hooks = _read_json(pathlib.Path(path) / "hooks" / "hooks.json").get("hooks")
            if bare_python_hooks(hooks):
                out.append(f"The plugin {key} has hooks that call python or python3 by name. Where that name "
                           f"is the Windows Store shortcut, they show 'Python was not found'. That isn't "
                           f"Sealquill; turn {key} off in /plugin if it gets in the way")
    if bare_python_hooks(_read_json(base / "settings.json").get("hooks")):
        out.append(f"Your own hooks in {base / 'settings.json'} call python or python3 by name; on Windows "
                   "that can be the Store shortcut ('Python was not found')")
    return out


def main() -> int:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import wf_state  # noqa: E402
    rows = findings(wf_state.plugin_root())
    print("\n".join(rows) if rows else "No other copies of this plugin and no hooks that call Python by name.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
