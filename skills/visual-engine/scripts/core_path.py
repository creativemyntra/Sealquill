"""Find the workflow-core skill folder (shared scripts and settings) from the visual engine.

In Claude Code and Cowork it sits beside this skill (skills/workflow-core). In chat on
claude.ai each loaded skill's folder is copied into the sandbox, so the search also looks
near this folder. LINKEDIN_CORE_DIR overrides the search.
"""
from __future__ import annotations

import os
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
MARKER = "scripts/wf_state.py"


def core_dir() -> pathlib.Path:
    env = os.environ.get("LINKEDIN_CORE_DIR")
    if env:
        return pathlib.Path(env).expanduser()
    sibling = HERE.parent.parent / "workflow-core"
    if (sibling / MARKER).is_file():
        return sibling
    for base in list(HERE.parents)[:4]:
        for hit in sorted(base.glob(f"*/workflow-core/{MARKER}")) + sorted(base.glob(f"*/*/workflow-core/{MARKER}")):
            return hit.parent.parent
    return sibling


def scripts_dir() -> pathlib.Path:
    return core_dir() / "scripts"


def config_dir() -> pathlib.Path:
    return core_dir() / "config"
