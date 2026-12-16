"""The hook launchers (hooks/run.sh, hooks/run.ps1) on a machine with and without Python.

Every hook in hooks.json is one command that runs in sh (macOS, Linux, Git Bash
on Windows) and in PowerShell (Windows without Git Bash). These tests run the
real commands from hooks.json:

  - in sh, with Python, with only the Windows Store "python3" shortcut plus a
    real "python", and with no Python at all;
  - in PowerShell (Windows PowerShell 5.1 and PowerShell 7) when it is on the
    machine, which it is on the Windows CI runner.

With no Python the safety guards must still block what they guard, and the
other hooks must exit 0 so a fresh machine never shows a hook error.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
HOOKS = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
WINDOWS = os.name == "nt"


def command(event: str, script: str) -> str:
    for group in HOOKS[event]:
        for hook in group["hooks"]:
            if f"run.sh\" {script}" in hook["command"]:
                return hook["command"]
    raise KeyError(f"{event} {script}")


# (event, script, hook input, expected) with expected one of allow / deny / notice
NO_PYTHON_CASES = [
    ("PreToolUse", "guard_publish.py", {"tool_name": "mcp__Publora__list_posts"}, "allow"),
    ("PreToolUse", "guard_publish.py", {"tool_name": "mcp__Publora__create_post", "tool_input": {}}, "deny"),
    ("PreToolUse", "guard_publish.py", {"tool_name": "mcp__Publora__linkedin_create_comment"}, "deny"),
    ("PreToolUse", "guard_publish.py", {"tool_name": "Bash", "tool_input": {"command": "ls"}}, "allow"),
    ("PreToolUse", "guard_publish.py",
     {"tool_name": "Bash", "tool_input": {"command": "curl https://API.Publora.com/x"}}, "deny"),
    ("PreToolUse", "guard_publish.py",
     {"tool_name": "PowerShell", "tool_input": {"command": "py schedule_post.py"}}, "deny"),
    ("PreToolUse", "guard_ledger.py",
     {"tool_name": "Write", "tool_input": {"file_path": "C:\\p\\linkedin-state\\approvals.jsonl"}}, "deny"),
    ("PreToolUse", "guard_ledger.py",
     {"tool_name": "Bash", "tool_input": {"command": "echo x > linkedin-state/profile.json"}}, "deny"),
    ("PreToolUse", "guard_ledger.py", {"tool_name": "Write", "tool_input": {"file_path": "/p/notes.md"}}, "allow"),
    ("PreToolUse", "guard_publish.py", {"tool_name": "mcp__claude_ai_Publora__create_post", "tool_input": {}}, "deny"),
    ("PreToolUse", "guard_publish.py", {"tool_name": "mcp__claude_ai_Publora__list_posts"}, "allow"),
    ("PreToolUse", "guard_publish.py",
     {"tool_name": "mcp__claude_ai_apify__harvestapi--linkedin-profile-posts", "tool_input": {}}, "allow"),
    ("PreToolUse", "guard_publish.py", {"tool_name": "mcp__linkedin__create_post", "tool_input": {}}, "deny"),
    ("PreToolUse", "guard_scraper.py",
     {"tool_name": "mcp__claude_ai_apify__harvestapi--linkedin-profile-posts", "tool_input": {}}, "deny"),
    ("PreToolUse", "guard_images.py", {"tool_name": "mcp__Canva__generate-image"}, "deny"),
    ("PreToolUse", "guard_images.py", {"tool_name": "Bash", "tool_input": {"command": "ls"}}, "allow"),
    ("PreToolUse", "guard_scraper.py",
     {"tool_name": "mcp__apify__call-actor", "tool_input": {"actor": "harvestapi/LinkedIn-profile-posts"}}, "deny"),
    ("PreToolUse", "guard_scraper.py", {"tool_name": "mcp__apify__search-actors", "tool_input": {"q": "linkedin"}},
     "allow"),
    ("PreToolUse", "guard_chrome.py", {"tool_name": "mcp__claude-in-chrome__navigate"}, "allow"),
    ("PostToolUse", "lint_hook.py", {"tool_name": "Write", "tool_input": {"file_path": "/p/a.md"}}, "allow"),
    ("UserPromptSubmit", "record_approval.py", {"prompt": "approve W1"}, "allow"),
    ("SessionStart", "state_cli.py", {}, "notice"),
    ("SessionStart", "memory_cli.py", {}, "allow"),
    ("Stop", "memory_cli.py", {}, "allow"),
    ("Stop", "usage_cli.py", {}, "allow"),
    ("SubagentStop", "usage_cli.py", {}, "allow"),
]


def verdict(proc: subprocess.CompletedProcess) -> str:
    if proc.returncode != 0:
        return f"exit {proc.returncode}: {proc.stderr.strip()[:200]}"
    out = proc.stdout.strip()
    if not out:
        return "allow"
    try:
        data = json.loads(out.splitlines()[-1])
    except ValueError:
        return f"text: {out[:200]}"
    if data.get("hookSpecificOutput", {}).get("permissionDecision") == "deny":
        return "deny"
    if "systemMessage" in data:
        return "notice"
    return f"json: {out[:200]}"


def find_sh() -> str | None:
    if not WINDOWS:
        return shutil.which("sh")
    for path in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe"):
        if os.path.exists(path):
            return path
    return None


def tool_dir(root: pathlib.Path, with_python: bool, store_stub: bool) -> pathlib.Path:
    """A folder for PATH with the few tools run.sh needs, and maybe Python."""
    bin_dir = root / "bin"
    bin_dir.mkdir()
    for tool in ("cat", "tr", "dirname"):
        found = shutil.which(tool)
        if found:
            shutil.copy(os.path.realpath(found), bin_dir / tool)
    sh = shutil.which("sh")
    if sh:
        shutil.copy(os.path.realpath(sh), bin_dir / "sh")
    if store_stub:
        stub = bin_dir / "python3"
        stub.write_text("#!/bin/sh\necho 'Python was not found; run without arguments to install from the "
                        "Microsoft Store, or disable this shortcut from Settings.' >&2\nexit 49\n")
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    if with_python:
        name = "python" if store_stub else "python3"
        (bin_dir / name).symlink_to(sys.executable)
    return bin_dir


@unittest.skipIf(WINDOWS, "the sh sandbox below builds a PATH from Unix tools; Windows runs the shell tests")
class ShellLauncherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, cmd: str, payload: dict, bin_dir: pathlib.Path) -> subprocess.CompletedProcess:
        env = {"PATH": str(bin_dir), "CLAUDE_PLUGIN_ROOT": str(PLUGIN), "HOME": str(self.root),
               "LINKEDIN_STATE_DIR": str(self.root / "linkedin-state")}
        sh = str(bin_dir / "sh")
        return subprocess.run([sh, "-c", cmd], input=json.dumps(payload), capture_output=True, text=True,
                              env=env, cwd=self.root, timeout=60)

    def test_no_python_guards_block_and_the_rest_stay_quiet(self):
        bin_dir = tool_dir(self.root, with_python=False, store_stub=True)
        for event, script, payload, want in NO_PYTHON_CASES:
            with self.subTest(script=script, payload=payload):
                got = verdict(self.run_hook(command(event, script), payload, bin_dir))
                self.assertEqual(got, want)

    def test_no_python_chrome_guard_blocks_during_a_results_review(self):
        bin_dir = tool_dir(self.root, with_python=False, store_stub=False)
        (self.root / "linkedin-state" / "reach").mkdir(parents=True)
        (self.root / "linkedin-state" / "reach" / "current.json").write_text("{}")
        proc = self.run_hook(command("PreToolUse", "guard_chrome.py"),
                             {"tool_name": "mcp__claude-in-chrome__navigate"}, bin_dir)
        self.assertEqual(verdict(proc), "deny")

    def test_store_shortcut_is_skipped_for_a_real_python(self):
        bin_dir = tool_dir(self.root, with_python=True, store_stub=True)
        proc = self.run_hook(command("PreToolUse", "guard_publish.py"),
                             {"tool_name": "Bash", "tool_input": {"command": "python3 schedule_post.py"},
                              "cwd": str(self.root)}, bin_dir)
        self.assertEqual(verdict(proc), "deny")
        self.assertIn("[publish guard]", proc.stdout)  # the Python guard ran, not the fallback
        proc = self.run_hook(command("SessionStart", "state_cli.py"), {"cwd": str(self.root)}, bin_dir)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Python was not found", proc.stdout + proc.stderr)
        self.assertNotIn("systemMessage", proc.stdout)

    def test_sealquill_python_overrides_the_search(self):
        bin_dir = tool_dir(self.root, with_python=False, store_stub=True)
        env_cmd = f'SEALQUILL_PYTHON="{sys.executable}"; export SEALQUILL_PYTHON; ' \
                  + command("PreToolUse", "guard_publish.py")
        proc = self.run_hook(env_cmd, {"tool_name": "Bash", "tool_input": {"command": "ls"},
                                       "cwd": str(self.root)}, bin_dir)
        self.assertEqual(verdict(proc), "allow")

    def test_a_crash_shows_one_plain_line(self):
        bin_dir = tool_dir(self.root, with_python=False, store_stub=False)
        fake = bin_dir / "crashpy"
        fake.write_text("#!/bin/sh\ncase \"$1\" in -c) exit 0 ;; esac\n"
                        "echo 'Traceback (most recent call last):' >&2\necho 'ValueError: boom' >&2\nexit 1\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        env_cmd = f'SEALQUILL_PYTHON="{fake}"; TMPDIR="{self.root}"; export SEALQUILL_PYTHON TMPDIR; ' \
                  + command("SessionStart", "state_cli.py")
        proc = self.run_hook(env_cmd, {"cwd": str(self.root)}, bin_dir)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Sealquill skipped its state_cli step", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertIn("ValueError: boom", (self.root / "sealquill-hook-error.txt").read_text())
        # A plain message from a script that exits 2 on purpose still reaches the user as it is.
        fake.write_text("#!/bin/sh\ncase \"$1\" in -c) exit 0 ;; esac\necho 'Type the approval again.' >&2\nexit 2\n")
        proc = self.run_hook(env_cmd, {"cwd": str(self.root)}, bin_dir)
        self.assertEqual((proc.returncode, proc.stderr.strip()), (2, "Type the approval again."))


class HooksFileTest(unittest.TestCase):
    def test_every_hook_runs_through_both_launchers(self):
        for event, groups in HOOKS.items():
            for group in groups:
                for hook in group["hooks"]:
                    cmd = hook["command"]
                    sh_line, ps_line = cmd.split("\n")
                    self.assertTrue(sh_line.startswith("echo `# <#` >/dev/null; sh \"${CLAUDE_PLUGIN_ROOT}/hooks/run.sh\" "))
                    self.assertTrue(sh_line.endswith("; exit $?"))
                    self.assertTrue(ps_line.startswith("#> > $null; & \"${CLAUDE_PLUGIN_ROOT}/hooks/run.ps1\" "))
                    self.assertTrue(ps_line.endswith("; exit $LASTEXITCODE"))
                    sh_args = sh_line.split("run.sh\" ", 1)[1].rsplit("; exit", 1)[0]
                    ps_args = ps_line.split("run.ps1\" ", 1)[1].rsplit("; exit", 1)[0]
                    self.assertEqual(sh_args, ps_args)
                    self.assertNotIn("python3", cmd)
                    matcher = group.get("matcher", "")
                    if "Bash" in matcher.split("|"):
                        self.assertIn("PowerShell", matcher.split("|"))


def powershells() -> list[str]:
    found = []
    for name in ("powershell", "pwsh"):
        path = shutil.which(name)
        if path:
            found.append(path)
    return found


@unittest.skipUnless(WINDOWS, "Windows only: Git Bash and PowerShell as Claude Code runs them there")
class WindowsLauncherTest(unittest.TestCase):
    """Runs the hooks.json commands the way Claude Code does on Windows."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def env(self, no_python: bool) -> dict:
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN), LINKEDIN_STATE_DIR=str(self.root / "linkedin-state"))
        env.pop("SEALQUILL_PYTHON", None)
        if no_python:
            keep = [p for p in env.get("PATH", "").split(os.pathsep)
                    if p and not any(os.path.exists(os.path.join(p, exe)) for exe in ("python.exe", "py.exe", "python3.exe"))]
            # WindowsApps holds the Store shortcuts: keep it so the stub is there, as on a fresh laptop.
            env["PATH"] = os.pathsep.join(keep + [os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps")])
            env["PYLAUNCHER_NO_SEARCH_PATH"] = "1"
        return env

    def run_ps(self, shell: str, cmd: str, payload: dict, no_python: bool) -> subprocess.CompletedProcess:
        ps_cmd = cmd.replace("${CLAUDE_PLUGIN_ROOT}", "${env:CLAUDE_PLUGIN_ROOT}")
        return subprocess.run([shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                              input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8",
                              env=self.env(no_python), cwd=self.root, timeout=120)

    def run_sh(self, cmd: str, payload: dict, no_python: bool) -> subprocess.CompletedProcess:
        sh = find_sh()
        if not sh:
            self.skipTest("Git Bash not installed")
        env = self.env(no_python)
        env["PATH"] = os.pathsep.join([os.path.dirname(sh), r"C:\Program Files\Git\usr\bin", env["PATH"]])
        return subprocess.run([sh, "-c", cmd], input=json.dumps(payload), capture_output=True, text=True,
                              encoding="utf-8", env=env, cwd=self.root, timeout=120)

    def check_all(self, runner, no_python: bool):
        for event, script, payload, want in NO_PYTHON_CASES:
            with self.subTest(event=event, script=script, payload=payload):
                proc = runner(command(event, script), payload, no_python)
                self.assertNotIn("Python was not found", proc.stdout + proc.stderr)
                got = verdict(proc)
                if no_python:
                    self.assertEqual(got, want)
                else:
                    self.assertTrue(got in ("allow", "deny") or got.startswith(("text:", "json:")), got)

    def test_git_bash_with_python(self):
        self.check_all(self.run_sh, no_python=False)

    def test_git_bash_without_python(self):
        self.check_all(self.run_sh, no_python=True)

    def test_powershell_with_and_without_python(self):
        shells = powershells()
        if not shells:
            self.skipTest("no PowerShell")
        for shell in shells:
            with self.subTest(shell=shell):
                self.check_all(lambda c, p, n: self.run_ps(shell, c, p, n), no_python=False)
                self.check_all(lambda c, p, n: self.run_ps(shell, c, p, n), no_python=True)

    def test_powershell_guard_uses_python(self):
        for shell in powershells():
            with self.subTest(shell=shell):
                proc = self.run_ps(shell, command("PreToolUse", "guard_publish.py"),
                                   {"tool_name": "PowerShell", "tool_input": {"command": "py schedule_post.py"},
                                    "cwd": str(self.root)}, no_python=False)
                self.assertEqual(verdict(proc), "deny", proc.stdout + proc.stderr)
                self.assertIn("[publish guard]", proc.stdout)

    def test_powershell_crash_shows_one_plain_line(self):
        shells = powershells()
        if not shells:
            self.skipTest("no PowerShell")
        fake = self.root / "crashpy.cmd"
        fake.write_text('@echo off\r\nif "%~1"=="-c" exit /b 0\r\n'
                        'echo Traceback (most recent call last): 1>&2\r\necho ValueError: boom 1>&2\r\nexit /b 1\r\n')
        for shell in shells:
            with self.subTest(shell=shell):
                cmd = command("SessionStart", "state_cli.py").replace("${CLAUDE_PLUGIN_ROOT}", "${env:CLAUDE_PLUGIN_ROOT}")
                env = dict(self.env(no_python=False), SEALQUILL_PYTHON=str(fake))
                proc = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                       "-Command", cmd], input="{}", capture_output=True, text=True,
                                      encoding="utf-8", env=env, cwd=self.root, timeout=120)
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn("Sealquill skipped its state_cli step", proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
