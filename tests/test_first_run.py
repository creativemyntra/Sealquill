"""The guided first run: resumable from the state folder, one next step at a time."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "skills" / "workflow-core" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import wf_state  # noqa: E402


class FirstRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "linkedin-state"
        self.env = {**os.environ, "LINKEDIN_STATE_DIR": str(self.root)}
        self.env.pop("LINKEDIN_RUN_MODE", None)

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, name, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPTS / name), *args], capture_output=True,
                              text=True, encoding="utf-8", env=self.env, timeout=120)

    def test_an_empty_folder_starts_with_setup(self):
        out = self.run_script("first_run.py", "next")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("not started", out.stdout)
        self.assertIn("/setup", out.stdout)

    def test_it_resumes_from_what_the_state_folder_shows(self):
        self.run_script("state_cli.py", "init")
        first = self.run_script("first_run.py", "next").stdout
        self.assertIn("Pick Lite or Full", first)
        self.run_script("setup_wizard.py", "mode", "lite")
        self.run_script("setup_wizard.py", "profile", "--owner", "Test Owner")
        out = self.run_script("first_run.py", "next").stdout
        self.assertNotIn("Pick Lite or Full", out)
        self.assertNotIn("Tell Sealquill who you are", out)
        status = self.run_script("first_run.py", "status").stdout
        self.assertIn("[x] Pick Lite or Full (mode)", status)
        self.assertIn("[ ] Make your first week plan (plan)", status)

    def test_session_start_names_the_next_step_until_a_post_is_reviewed(self):
        self.run_script("state_cli.py", "init")
        summary = self.run_script("state_cli.py", "summary", "--hook").stdout
        self.assertIn("first run:", summary)
        self.assertIn("/start", summary)
        week = wf_state.monday_of()
        item = self.root / "weeks" / week / "items" / f"W{week}-01.md"
        item.parent.mkdir(parents=True, exist_ok=True)
        wf_state.write_item(item, {"id": f"W{week}-01", "week": week, "status": "reviewed"}, "## Post\n\nHi\n")
        self.assertEqual(self.run_script("first_run.py", "next", "--hook").stdout, "")
        self.assertNotIn("first run:", self.run_script("state_cli.py", "summary", "--hook").stdout)
        self.assertIn("First run finished", self.run_script("first_run.py", "next").stdout)

    def test_it_never_changes_anything(self):
        self.run_script("state_cli.py", "init")
        before = sorted(p.relative_to(self.root) for p in self.root.rglob("*"))
        self.run_script("first_run.py", "next")
        self.run_script("first_run.py", "status")
        after = sorted(p.relative_to(self.root) for p in self.root.rglob("*"))
        self.assertEqual(before, after)


    # ---------------------------------------------------------------- tips
    def finish_first_run(self):
        self.run_script("state_cli.py", "init")
        week = wf_state.monday_of()
        item = self.root / "weeks" / week / "items" / f"W{week}-01.md"
        item.parent.mkdir(parents=True, exist_ok=True)
        wf_state.write_item(item, {"id": f"W{week}-01", "week": week, "status": "reviewed", "type": "post"},
                            "## Post\n\nHi\n")

    def test_no_tips_during_the_first_run(self):
        self.run_script("state_cli.py", "init")
        self.assertNotIn("tip to share", self.run_script("state_cli.py", "summary", "--hook").stdout)

    def test_one_tip_a_day_about_an_unused_feature_and_off_when_asked(self):
        import tips
        self.finish_first_run()
        first = self.run_script("state_cli.py", "summary", "--hook").stdout
        self.assertIn("tip to share", first)
        self.assertIn("/grill", first)
        again = self.run_script("state_cli.py", "summary", "--hook").stdout
        self.assertNotIn("tip to share", again)
        # a used feature gets no tip; a shown tip waits 30 days
        (self.root / "weeks" / wf_state.monday_of() / "grill").mkdir(parents=True)
        (self.root / "weeks" / wf_state.monday_of() / "grill" / "plan.md").write_text("x", encoding="utf-8")
        import datetime as dt
        tomorrow = dt.date.today() + dt.timedelta(days=1)
        with unittest.mock.patch.dict(os.environ, {"LINKEDIN_STATE_DIR": str(self.root)}):
            got = tips.pick(self.root, tomorrow)
        self.assertIsNotNone(got)
        self.assertNotEqual(got[0], "grill")
        off = self.run_script("setup_wizard.py", "tips", "--off")
        self.assertIn("Tips are off", off.stdout)
        self.assertIsNone(tips.pick(self.root, tomorrow))

    def test_no_tips_in_a_scheduled_run(self):
        import tips
        self.finish_first_run()
        with unittest.mock.patch.dict(os.environ, {"LINKEDIN_RUN_MODE": "scheduled"}):
            self.assertIsNone(tips.pick(self.root))


if __name__ == "__main__":
    unittest.main()
