"""install_check finds what really shows "Python was not found" on a hook: an older copy
of this plugin, or another plugin or the owner's own hooks calling python3 by name."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN / "skills" / "workflow-core" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import install_check  # noqa: E402

HOOKS_PY = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
                                                                     "command": "python3 -I \"/x/guard.py\""}]}]}}


class InstallCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name) / ".claude"
        (self.base / "plugins").mkdir(parents=True)
        self.version = install_check.this_version(PLUGIN)

    def tearDown(self):
        self.tmp.cleanup()

    def plugin(self, name, version, hooks=None):
        path = pathlib.Path(self.tmp.name) / "cache" / name / version
        (path / "hooks").mkdir(parents=True)
        if hooks:
            (path / "hooks" / "hooks.json").write_text(json.dumps(hooks), encoding="utf-8")
        return {"scope": "user", "installPath": str(path), "version": version}

    def write(self, plugins, settings=None):
        (self.base / "plugins" / "installed_plugins.json").write_text(
            json.dumps({"version": 2, "plugins": plugins}), encoding="utf-8")
        if settings is not None:
            (self.base / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

    def test_clean_install_finds_nothing(self):
        self.write({"sealquill@creativemyntra": [{"installPath": str(PLUGIN), "version": self.version}],
                    "tidy@x": [self.plugin("tidy", "1.0.0", {"hooks": {}})]})
        self.assertEqual(install_check.findings(PLUGIN, self.base), [])

    def test_old_name_and_stale_copy_are_named(self):
        self.write({"linkedin-content-workflow@creativemyntra": [self.plugin("lcw", "0.5.1", HOOKS_PY)],
                    "sealquill@creativemyntra": [self.plugin("sealquill", "0.12.0")]})
        rows = install_check.findings(PLUGIN, self.base)
        self.assertEqual(len(rows), 2, rows)
        self.assertIn("/plugin uninstall linkedin-content-workflow@creativemyntra", rows[0])
        self.assertIn("0.12.0", rows[1])

    def test_other_plugin_and_own_hooks_calling_python_by_name(self):
        self.write({"other@m": [self.plugin("other", "2.0.0", HOOKS_PY)],
                    "off@m": [self.plugin("off", "1.0.0", HOOKS_PY)]},
                   settings={"enabledPlugins": {"off@m": False}, "hooks": HOOKS_PY["hooks"]})
        rows = install_check.findings(PLUGIN, self.base)
        self.assertEqual(len(rows), 2, rows)
        self.assertIn("other@m", rows[0])
        self.assertIn("settings.json", rows[1])

    def test_our_own_hooks_never_call_python_by_name(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertFalse(install_check.bare_python_hooks(hooks))
        self.assertTrue(install_check.bare_python_hooks(HOOKS_PY["hooks"]))

    def test_session_start_names_the_old_copy(self):
        self.write({"linkedin-content-workflow@creativemyntra": [self.plugin("lcw", "0.5.1", HOOKS_PY)]})
        state = pathlib.Path(self.tmp.name) / "linkedin-state"
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.base), "LINKEDIN_STATE_DIR": str(state)}
        subprocess.run([sys.executable, "-I", str(SCRIPTS / "state_cli.py"), "init"], env=env, check=True,
                       capture_output=True)
        out = subprocess.run([sys.executable, "-I", str(SCRIPTS / "state_cli.py"), "summary", "--hook"],
                             env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("/plugin uninstall linkedin-content-workflow@creativemyntra", out.stdout)


if __name__ == "__main__":
    unittest.main()
