"""P5 of the publishing plan: Lite and Full modes, the one-pass software check with a
private Python for the picture libraries, phone-friendly packs and the weekly zip."""
from __future__ import annotations

import json
import os
import sys
import unittest
import zipfile
from unittest import mock

import test_calendar_packs as tc
import test_workflow as tw
from test_workflow import SCRIPTS, WEEK, run

sys.path.insert(0, str(SCRIPTS))
import tools_env  # noqa: E402
import wf_state  # noqa: E402


class AppModesTest(tw.WorkflowTest):

    cal = tc.CalendarPackTest.cal
    set_profile = tc.CalendarPackTest.set_profile
    meta = tc.CalendarPackTest.meta
    approved = tc.CalendarPackTest.approved

    def wizard(self, *args):
        return run("setup_wizard.py", *args, env=self.env)

    def profile(self):
        return wf_state.load_profile(self.root)

    # ---------------------------------------------------------- modes
    def test_mode_starts_unpicked_and_existing_profiles_keep_everything(self):
        p = self.profile()
        self.assertEqual(p["mode"], "")
        self.assertEqual(p["formats"], list(wf_state.FORMATS))
        self.assertTrue(p["learning"]["proposals"])
        out = self.wizard("status")
        self.assertIn("Lite is the default", out.stdout)
        doctor = self.wizard("doctor").stdout
        self.assertIn("mode picked", doctor)

    def test_lite_sets_the_light_preset_and_prints_gate_lines(self):
        self.wizard("connectors", "--scheduler", "publora", "--scraper", "none")
        out = self.wizard("mode", "lite")
        self.assertEqual(out.returncode, 0, out.stderr)
        p = self.profile()
        self.assertEqual(p["mode"], "lite")
        self.assertEqual(p["workflow"]["posts_per_week"], 2)
        self.assertEqual(p["workflow"]["requested_stops"], ["final"])
        self.assertEqual(p["workflow"]["publish_channel"], "manual")
        self.assertEqual(p["formats"], ["post"])
        self.assertFalse(p["motion"]["on"])
        self.assertFalse(p["learning"]["proposals"])
        self.assertEqual(p["research"]["depth"], "free")
        # gates are never flipped by setup: the owner types the line
        self.assertTrue(p["workflow"]["gates"]["plan"])
        self.assertIn("gate plan off", out.stdout)
        self.assertIn("Final approval stays on", out.stdout)

    def test_full_uses_publora_when_connected_and_keeps_a_valid_post_count(self):
        self.wizard("connectors", "--scheduler", "publora", "--scraper", "none")
        self.wizard("mode", "lite")
        out = self.wizard("mode", "full")
        self.assertIn("Switched from Lite to Full", out.stdout)
        p = self.profile()
        self.assertEqual(p["workflow"]["posts_per_week"], 3)
        self.assertEqual(p["workflow"]["requested_stops"], ["plan", "draft", "final"])
        self.assertEqual(p["workflow"]["publish_channel"], "publora")
        self.assertEqual(p["formats"], list(wf_state.FORMATS))
        self.assertTrue(p["learning"]["proposals"])
        self.assertIn("gate draft on", out.stdout)

    def test_full_keeps_motion_off_away_from_the_owners_computer(self):
        env = {**self.env, "LINKEDIN_SURFACE": "cowork-cloud"}
        out = run("setup_wizard.py", "mode", "full", env=env)
        self.assertIn("ffmpeg runs only on your own computer", out.stdout)
        self.assertFalse(self.profile()["motion"]["on"])

    def test_lite_turns_routines_off_and_says_to_pause_them_in_the_app(self):
        self.wizard("routines", "--enable", "weekly-plan")
        out = self.wizard("mode", "lite")
        self.assertEqual(self.profile()["routines"], [])
        self.assertIn("pause or delete it there too", out.stdout)

    def test_lite_plan_check_warns_on_formats_it_leaves_out(self):
        self.wizard("mode", "lite")
        self.new_item(type_="carousel")
        out = run("reach_plan.py", "check", WEEK, "--json", env=self.env)
        checks = {w["check"]: w["detail"] for w in json.loads(out.stdout)["warnings"]}
        self.assertIn("format", checks)
        self.assertIn("/setup mode full", checks["format"])

    def test_lite_keeps_feedback_but_makes_no_proposals(self):
        self.wizard("mode", "lite")
        for script in ("design_learning.py", "skill_learning.py"):
            out = run(script, "propose", env=self.env)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("Lite mode keeps your feedback notes", out.stdout)

    # ---------------------------------------------------------- install
    def test_install_check_lists_every_row_with_a_line_to_run(self):
        self.wizard("mode", "lite")
        out = self.wizard("install")
        self.assertIn("Software check for Lite", out.stdout)
        for row in ("Python 3.9 or newer", "Pillow and a drawing library", "Cairo library", "ffmpeg", "Kokoro"):
            self.assertIn(row, out.stdout)

    def test_install_refuses_in_a_scheduled_run(self):
        env = {**self.env, "LINKEDIN_RUN_MODE": "scheduled"}
        out = run("setup_wizard.py", "install", "--yes", env=env)
        self.assertEqual(out.returncode, 3)
        self.assertIn("owner's yes", out.stderr)

    def test_missing_libraries_point_to_setup_install_and_ask_first(self):
        with mock.patch.object(tools_env, "missing_here", return_value=["renderer", "pillow"]), \
                mock.patch.object(tools_env, "venv_python", return_value=None):
            rows = tools_env.check(self.root, "lite")
        row = next(r for r in rows if r[1].startswith("Pillow"))
        self.assertEqual(row[0], "MISSING")
        self.assertIn("/setup install", row[3])
        ff = next(r for r in rows if r[1].startswith("ffmpeg"))
        self.assertIn(ff[0], ("PASS", "OPTIONAL"))

    def test_resvg_only_where_its_package_runs(self):
        self.assertEqual(tools_env.pip_libs((3, 9)), ["pillow", "cairosvg", "tzdata"])
        self.assertEqual(tools_env.pip_libs((3, 13)), ["pillow", "cairosvg", "tzdata", "resvg-py"])

    def test_ffmpeg_installs_for_the_user_on_windows_and_mac_but_not_with_sudo(self):
        with mock.patch.object(tools_env, "winget_path", return_value="winget.exe"):
            cmd = tools_env.ffmpeg_installer("windows")
        self.assertEqual(cmd[:4], ["winget.exe", "install", "--id", "Gyan.FFmpeg"])
        self.assertIn("--scope", cmd)
        self.assertEqual(cmd[cmd.index("--scope") + 1], "user")
        with mock.patch.object(tools_env, "brew_path", return_value="/opt/homebrew/bin/brew"):
            self.assertEqual(tools_env.ffmpeg_installer("mac"), ["/opt/homebrew/bin/brew", "install", "ffmpeg"])
        with mock.patch.object(tools_env, "winget_path", return_value=None):
            self.assertIsNone(tools_env.ffmpeg_installer("windows"))
        self.assertIsNone(tools_env.ffmpeg_installer("apt"))
        with mock.patch.object(tools_env, "ffmpeg_path", return_value=None), \
                mock.patch.object(tools_env, "system_kind", return_value="apt"), \
                mock.patch.object(tools_env.subprocess, "run") as ran:
            ok, why = tools_env.install_ffmpeg(stream=lambda *_: None)
        ran.assert_not_called()
        self.assertFalse(ok)
        self.assertIn("sudo apt install ffmpeg", why)

    def test_check_offers_the_one_yes_install_for_ffmpeg_where_it_can(self):
        with mock.patch.object(tools_env, "ffmpeg_path", return_value=None), \
                mock.patch.object(tools_env, "system_kind", return_value="windows"), \
                mock.patch.object(tools_env, "winget_path", return_value="winget.exe"):
            rows = tools_env.check(self.root, "full")
        ff = next(r for r in rows if r[1].startswith("ffmpeg"))
        self.assertEqual(ff[0], "MISSING")
        self.assertIn("/setup install --yes", ff[3])
        with mock.patch.object(tools_env, "ffmpeg_path", return_value=None), \
                mock.patch.object(tools_env, "system_kind", return_value="apt"):
            rows = tools_env.check(self.root, "full")
        ff = next(r for r in rows if r[1].startswith("ffmpeg"))
        self.assertEqual(ff[3], "sudo apt install ffmpeg")

    def test_install_yes_adds_ffmpeg_only_when_motion_or_full_wants_it(self):
        import setup_wizard
        args = mock.Mock(yes=True)
        with mock.patch.dict(os.environ, self.env), \
                mock.patch.object(tools_env, "picture_python", return_value=sys.executable), \
                mock.patch.object(tools_env, "install_ffmpeg", return_value=(True, "ffmpeg")) as ff:
            setup_wizard.save(self.root, lambda p: p.update({"mode": "lite", "motion": {"on": False}}))
            setup_wizard.cmd_install(self.root, args)
            ff.assert_not_called()
            setup_wizard.save(self.root, lambda p: p.update({"motion": {"on": True}}))
            setup_wizard.cmd_install(self.root, args)
            ff.assert_called_once()

    def test_engine_draws_with_resvg_when_cairo_is_missing(self):
        import importlib.util
        import types
        if importlib.util.find_spec("PIL") is None:
            self.skipTest("Pillow not installed here; the Windows CI job renders with resvg for real")
        sys.path.insert(0, str(SCRIPTS.parent.parent / "visual-engine" / "scripts"))
        import engine
        fake = types.SimpleNamespace(svg_to_bytes=lambda **kw: b"PNG:" + kw["svg_string"][:4].encode())
        with mock.patch.object(engine, "cairosvg", None), mock.patch.object(engine, "resvg_py", fake):
            self.assertEqual(engine.svg_to_png("<svg/>"), b"PNG:<svg")
        if engine.cairosvg is not None:
            with mock.patch.object(engine, "resvg_py", fake), mock.patch.dict(os.environ, {"SEALQUILL_RENDERER": ""}):
                self.assertTrue(engine.svg_to_png('<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"/>')
                                .startswith(b"\x89PNG"))

    def test_calendar_borrows_time_zone_data_from_the_private_python(self):
        sys.path.insert(0, str(SCRIPTS))
        import post_calendar
        site = self.root / "tools" / "venv" / "Lib" / "site-packages"
        (site / "tzdata").mkdir(parents=True)
        with mock.patch.dict(os.environ, {"LINKEDIN_STATE_DIR": str(self.root)}):
            try:
                self.assertTrue(post_calendar._private_tzdata())
                self.assertIn(str(site), sys.path)
            finally:
                if str(site) in sys.path:
                    sys.path.remove(str(site))
        with self.assertRaisesRegex(ValueError, "unknown time zone"):
            post_calendar.zone("Nowhere/Atlantis")

    def test_system_lines_are_known_commands(self):
        with mock.patch.object(tools_env, "system_kind", return_value="mac"):
            self.assertEqual(tools_env.SYSTEM_LINES["cairo"][tools_env.system_kind()], "brew install cairo")
        self.assertEqual(tools_env.SYSTEM_LINES["ffmpeg"]["apt"], "sudo apt install ffmpeg")

    def test_reexec_runs_the_script_again_on_the_private_python(self):
        venv = self.root / "tools" / "venv" / "bin"
        venv.mkdir(parents=True)
        (venv / "python3").write_text("", encoding="utf-8")
        calls = []
        env = {"LINKEDIN_STATE_DIR": str(self.root)}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(tools_env, "missing_here", return_value=["pillow"]), \
                mock.patch.object(tools_env.os, "execv", side_effect=lambda py, argv: calls.append(argv)), \
                mock.patch.object(tools_env.os, "name", "posix"), \
                mock.patch.object(sys, "argv", ["render.py", "spec.json", "out"]):
            os.environ.pop(tools_env.REEXEC_FLAG, None)
            tools_env.reexec_if_needed()
            self.assertEqual(calls[0][0], str(venv / "python3"))
            self.assertEqual(calls[0][2:], ["spec.json", "out"])
            # a re-run never re-runs again
            tools_env.reexec_if_needed()
            self.assertEqual(len(calls), 1)
            os.environ.pop(tools_env.REEXEC_FLAG, None)

    def test_reexec_does_nothing_when_the_libraries_are_here(self):
        with mock.patch.object(tools_env, "missing_here", return_value=[]), \
                mock.patch.object(tools_env.os, "execv") as execv:
            tools_env.reexec_if_needed()
            execv.assert_not_called()

    def test_drawing_scripts_call_the_reexec(self):
        plugin = SCRIPTS.parent.parent.parent
        for rel in ("skills/visual-engine/scripts/render.py", "skills/visual-engine/scripts/motion.py",
                    "skills/visual-engine/scripts/qa.py", "skills/workflow-core/scripts/images.py",
                    "skills/workflow-core/scripts/brand_kit.py", "skills/workflow-core/scripts/design_profile.py"):
            self.assertIn("tools_env.reexec_if_needed()", (plugin / rel).read_text(encoding="utf-8"), rel)
        for hook in ("guard_publish.py", "guard_scraper.py", "lint_hook.py", "record_approval.py"):
            self.assertNotIn("tools_env", (SCRIPTS / hook).read_text(encoding="utf-8"), hook)

    # ---------------------------------------------------------- phone and zip
    def test_show_lays_out_the_pack_for_a_phone(self):
        item, _ = self.approved()
        out = self.cal("show", item)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Post text (copy it exactly", out.stdout)
        self.assertIn(tw.CLEAN_POST.strip().splitlines()[0], out.stdout)
        self.assertIn("When:", out.stdout)
        missing = self.cal("show", "NOPE-1")
        self.assertEqual(missing.returncode, 2)

    def test_week_zip_holds_the_packs_and_the_calendar(self):
        item, _ = self.approved()
        out = self.cal("week-zip", WEEK)
        self.assertEqual(out.returncode, 0, out.stderr)
        target = self.root / "packs" / f"week-{WEEK}.zip"
        names = zipfile.ZipFile(target).namelist()
        self.assertIn("calendar.md", names)
        self.assertTrue(any(n.endswith(f"{item}/post.txt") for n in names), names)
        self.assertEqual(self.cal("week-zip", "2031-01-06").returncode, 2)


# Run only this file's tests here, not the workflow tests it borrows helpers from.
for _name in [n for n in dir(tw.WorkflowTest) if n.startswith("test_")]:
    setattr(AppModesTest, _name, None)


if __name__ == "__main__":
    unittest.main()
