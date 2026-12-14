"""Tests for running the plugin in the Claude apps: Claude Code, Cowork (desktop
and cloud) and chat on claude.ai. Chat runs no hooks, so scheduling is refused
there and the scripts must be findable from a skill folder alone."""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import json

from test_workflow import CORE, PLUGIN, SCRIPTS, WEEK, run

sys.path.insert(0, str(SCRIPTS))
import wf_state  # noqa: E402


class SurfaceTest(unittest.TestCase):

    def surface(self, **env):
        base = {k: v for k, v in os.environ.items()
                if not k.startswith("CLAUDE") and k not in ("LINKEDIN_SURFACE", "LINKEDIN_RUN_MODE")}
        with mock.patch.dict(os.environ, {**base, **env}, clear=True):
            return wf_state.surface()

    def test_detects_each_surface(self):
        self.assertEqual(self.surface(), "chat")
        self.assertEqual(self.surface(CLAUDECODE="1"), "claude-code")
        self.assertEqual(self.surface(CLAUDE_CODE_ENTRYPOINT="cli"), "claude-code")
        self.assertEqual(self.surface(CLAUDE_CODE_ENTRYPOINT="local_cowork"), "cowork")
        self.assertEqual(self.surface(CLAUDE_CODE_ENTRYPOINT="remote_cowork",
                                      CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE="cloud_default"), "cowork-cloud")
        self.assertEqual(self.surface(CLAUDECODE="1", LINKEDIN_RUN_MODE="scheduled"), "scheduled")

    def test_override_wins(self):
        self.assertEqual(self.surface(CLAUDECODE="1", LINKEDIN_SURFACE="chat"), "chat")
        self.assertEqual(self.surface(LINKEDIN_SURFACE="cowork"), "cowork")

    def test_local_tools_only_on_the_owners_computer(self):
        for name, ok in (("claude-code", True), ("cowork", True), ("cowork-cloud", False),
                         ("chat", False), ("scheduled", False)):
            with mock.patch.dict(os.environ, {"LINKEDIN_SURFACE": name}):
                self.assertEqual(wf_state.local_tools_ok(), ok, name)


class GuardCheckTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "linkedin-state"
        self.env = {**os.environ, "LINKEDIN_STATE_DIR": str(self.root)}
        self.assertEqual(run("state_cli.py", "init", env=self.env).returncode, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        return run("state_cli.py", *args, env=self.env)

    def prompt(self, text):
        out = run("record_approval.py", stdin={"prompt": text, "cwd": self.tmp.name, "session_id": "t"},
                  env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)

    def new_item(self):
        out = self.cli("new-item", "--week", WEEK, "--type", "post", "--slot", "anchor",
                       "--pillar", "general", "--title", "Playbook problem")
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout.strip()

    def test_no_heartbeat_means_no_scheduling(self):
        (self.root / wf_state.HEARTBEAT).unlink(missing_ok=True)
        out = self.cli("guard-check")
        self.assertEqual(out.returncode, 4, out.stdout)
        self.assertIn("Hand the owner", out.stdout)

    def test_session_start_hook_turns_it_on(self):
        out = self.cli("summary", "--hook")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue((self.root / wf_state.HEARTBEAT).is_file())
        self.assertEqual(self.cli("guard-check").returncode, 0)

    def test_approval_hook_turns_it_on(self):
        self.prompt("hello")
        self.assertTrue((self.root / wf_state.HEARTBEAT).is_file())
        self.assertEqual(self.cli("guard-check").returncode, 0)

    def test_chat_never_schedules_even_with_a_heartbeat(self):
        self.cli("summary", "--hook")
        chat = {**self.env, "LINKEDIN_SURFACE": "chat"}
        self.assertEqual(run("state_cli.py", "guard-check", env=chat).returncode, 4)

    def test_old_heartbeat_does_not_count(self):
        self.cli("summary", "--hook")
        hb = self.root / wf_state.HEARTBEAT
        old = time.time() - wf_state.HEARTBEAT_MAX_AGE - 60
        os.utime(hb, (old, old))
        self.assertEqual(self.cli("guard-check").returncode, 4)

    def test_set_status_scheduled_refused_without_guards(self):
        item = self.new_item()
        (self.root / wf_state.HEARTBEAT).unlink(missing_ok=True)
        chat = {**self.env, "LINKEDIN_SURFACE": "chat"}
        out = run("state_cli.py", "set-status", item, "scheduled", "--publora-id", "pg_1", env=chat)
        self.assertEqual(out.returncode, 3)
        self.assertIn("guards are not running", out.stderr)

    def test_plain_summary_does_not_turn_it_on(self):
        (self.root / wf_state.HEARTBEAT).unlink(missing_ok=True)
        self.assertEqual(self.cli("summary").returncode, 0)
        self.assertFalse((self.root / wf_state.HEARTBEAT).exists())


class OffComputerDefaultsTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "linkedin-state"

    def tearDown(self):
        self.tmp.cleanup()

    def env(self, where):
        return {**os.environ, "LINKEDIN_STATE_DIR": str(self.root), "LINKEDIN_SURFACE": where}

    def test_cloud_starts_with_motion_and_voice_off(self):
        env = self.env("cowork-cloud")
        self.assertEqual(run("state_cli.py", "init", env=env).returncode, 0)
        out = run("setup_wizard.py", "status", env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        profile = (self.root / "profile.json").read_text(encoding="utf-8")
        self.assertRegex(profile, r'"motion":\s*\{[^}]*"on":\s*false')

    def test_voice_install_refused_off_computer(self):
        env = self.env("chat")
        run("state_cli.py", "init", env=env)
        out = run("setup_wizard.py", "narration", "--install", env=env)
        self.assertEqual(out.returncode, 2, out.stdout + out.stderr)

    def test_doctor_names_the_surface(self):
        env = self.env("chat")
        run("state_cli.py", "init", env=env)
        out = run("setup_wizard.py", "doctor", env=env)
        self.assertIn("Running in", out.stdout)
        self.assertIn("Publishing here", out.stdout)


class FindScriptsTest(unittest.TestCase):
    """In chat only skill folders are copied, so every script call goes
    through the workflow-core locator, and the engine finds the core from its
    own folder."""

    SCRIPT_CALL = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/(?:scripts|config)/")

    def test_no_old_paths_left(self):
        bad = []
        for path in PLUGIN.rglob("*"):
            if path.suffix in (".md", ".json", ".py") and ".git" not in path.parts \
                    and path.name != "CHANGELOG.md" and "__pycache__" not in path.parts:
                if self.SCRIPT_CALL.search(path.read_text(encoding="utf-8")):
                    bad.append(str(path.relative_to(PLUGIN)))
        self.assertEqual(bad, [])

    def test_skills_and_commands_using_lwc_say_how_to_set_it(self):
        for path in list((PLUGIN / "skills").glob("*/SKILL.md")) + list((PLUGIN / "commands").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            if "$LWC" in text and path.parent.name != "workflow-core":
                self.assertIn("workflow-core", text, path)
            if "$LVE" in text:
                self.assertIn("LVE", text)
                self.assertIn("workflow-core", text, path)

    def test_core_skill_front_matter(self):
        text = (CORE / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nname: workflow-core\n"))
        self.assertIn("guard-check", text)

    def test_no_top_level_bin(self):
        # The Claude apps refuse a plugin with a top-level bin/ folder.
        self.assertFalse((PLUGIN / "bin").exists())

    def test_locator_finds_the_core_from_a_copied_skill_folder(self):
        # Mimic chat: only the two skill folders, somewhere else on disk.
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = pathlib.Path(tmp) / "skills"
            shutil.copytree(CORE, sandbox / "workflow-core",
                            ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(PLUGIN / "skills" / "visual-engine", sandbox / "visual-engine",
                            ignore=shutil.ignore_patterns("__pycache__"))
            code = ("import sys; sys.path.insert(0, sys.argv[1]); import core_path; sys.path.insert(0, str(core_path.scripts_dir())); import wf_state; "
                    "print(core_path.core_dir()); print(wf_state.engine_dir())")
            out = subprocess.run([sys.executable, "-I", "-c", code,
                                  str(sandbox / "visual-engine" / "scripts")],
                                 capture_output=True, text=True, timeout=60,
                                 cwd=str(sandbox / "workflow-core" / "scripts"))
            self.assertEqual(out.returncode, 0, out.stderr)
            lines = out.stdout.split()
            self.assertEqual(pathlib.Path(lines[0]), (sandbox / "workflow-core").resolve())
            self.assertEqual(pathlib.Path(lines[1]), (sandbox / "visual-engine" / "scripts").resolve())

    def test_core_path_honours_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = "import sys; sys.path.insert(0, sys.argv[1]); import core_path; print(core_path.core_dir())"
            env = {**os.environ, "LINKEDIN_CORE_DIR": str(CORE)}
            out = subprocess.run([sys.executable, "-I", "-c", code,
                                  str(PLUGIN / "skills" / "visual-engine" / "scripts")],
                                 capture_output=True, text=True, timeout=60, env=env, cwd=tmp)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(pathlib.Path(out.stdout.strip()), CORE.resolve())


if __name__ == "__main__":
    unittest.main()
