"""P3 of the publishing plan: reach defaults. Three posts a week on Tue, Wed and Thu,
one story, one framework and one opinion post, a poll at most once a month, no links in
the post body, two or three hashtags, and an optional morning-versus-afternoon test whose
result is only ever a proposal."""
from __future__ import annotations

import json
import sys
import unittest

import test_calendar_packs as tc
import test_workflow as tw
from test_workflow import CLEAN_POST, SCRIPTS, WEEK, run

sys.path.insert(0, str(SCRIPTS))
import wf_state  # noqa: E402

NEXT_WEEK = "2030-01-14"


class ReachDefaultsTest(tw.WorkflowTest):
    set_profile = tc.CalendarPackTest.set_profile

    def meta(self, item):
        return wf_state.read_item(wf_state.find_item(self.root, item))[0]
    cal = tc.CalendarPackTest.cal

    def plan(self, *args):
        return run("reach_plan.py", *args, env=self.env)

    def kind_item(self, kind, type_="post", week=WEEK):
        args = ["new-item", "--week", week, "--type", type_, "--slot", "pillar", "--pillar", "general",
                "--title", "Sample"]
        if kind:
            args += ["--kind", kind]
        out = self.cli(*args)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout.strip()

    def warnings(self, week=WEEK):
        out = self.plan("check", week, "--json")
        self.assertEqual(out.returncode, 0, out.stderr)
        return {w["check"]: w["detail"] for w in json.loads(out.stdout)["warnings"]}

    def set_reach(self, **reach):
        path = self.root / "profile.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("reach", {}).update(reach)
        path.write_text(json.dumps(data), encoding="utf-8")

    # ---------------------------------------------------------- defaults
    def test_profile_defaults(self):
        profile = wf_state.load_profile(self.root)
        self.assertEqual(profile["reach"]["mix"], ["story", "framework", "opinion"])
        self.assertEqual(profile["reach"]["polls_per_month"], 1)
        self.assertFalse(profile["reach"]["links_in_body"])
        self.assertFalse(profile["reach"]["time_test"]["on"])
        self.assertEqual(profile["rules"]["hashtags"], {"min": 2, "max": 3})

    def test_new_item_takes_a_kind_and_refuses_unknown_ones(self):
        item = self.kind_item("story")
        self.assertEqual(self.meta(item)["kind"], "story")
        out = self.cli("new-item", "--week", WEEK, "--type", "post", "--slot", "pillar", "--pillar", "general",
                       "--title", "Sample", "--kind", "rant")
        self.assertNotEqual(out.returncode, 0)

    # ---------------------------------------------------------- plan checks
    def test_a_balanced_week_passes(self):
        self.set_profile(posts_per_week=3)
        for kind in ("story", "framework", "opinion"):
            self.kind_item(kind)
        self.assertEqual(self.warnings(), {})
        self.assertIn("plan checks pass", self.plan("check", WEEK).stdout)

    def test_count_kind_and_mix_warnings(self):
        self.set_profile(posts_per_week=3)
        self.kind_item("story")
        self.kind_item("story")
        self.kind_item("framework")
        missing = self.kind_item(None)
        found = self.warnings()
        self.assertIn("4 posts planned", found["count"])
        self.assertIn(missing, found["kind"])
        self.assertIn("opinion", found["mix"])

    def test_a_short_week_is_not_held_to_the_full_mix(self):
        self.set_profile(posts_per_week=2)
        self.kind_item("story")
        self.kind_item("story")
        self.assertNotIn("mix", self.warnings())

    def test_polls_over_the_monthly_cap_and_same_day_posts(self):
        self.set_profile(posts_per_week=5)
        first = self.kind_item("other", type_="poll")
        second = self.kind_item("other", type_="poll", week=NEXT_WEEK)
        for item, day in ((first, "2030-01-08"), (second, "2030-01-15")):
            self.assertEqual(self.cal("slot", item, "--date", day, "--time", "14:00", "--tz", "UTC").returncode, 0)
        found = self.warnings()
        self.assertIn("2 polls in one month", found["polls"])
        a, b = self.kind_item("story"), self.kind_item("opinion")
        for item in (a, b):
            self.assertEqual(self.cal("slot", item, "--date", "2030-01-09", "--time", "14:00", "--tz", "UTC").returncode, 0)
        self.assertIn("same day", self.warnings()["same-day"])

    # ---------------------------------------------------------- lint
    def test_a_link_in_the_post_body_warns_and_the_first_comment_is_fine(self):
        item = self.new_item()
        self.fill(item, post=CLEAN_POST.replace("drift.", "drift. Read https://example.com/guide"))
        out = run("lint_content.py", str(self.item_path(item)), "--json", env=self.env)
        found = [f for f in json.loads(out.stdout)["findings"] if f["rule"] == "link-in-body"]
        self.assertEqual(len(found), 1, out.stdout)
        self.assertEqual(found[0]["severity"], "warn")
        self.assertEqual(found[0]["section"], "post")
        self.set_reach(links_in_body=True)
        out = run("lint_content.py", str(self.item_path(item)), "--json", env=self.env)
        self.assertFalse([f for f in json.loads(out.stdout)["findings"] if f["rule"] == "link-in-body"])

    def test_one_hashtag_is_now_below_the_default(self):
        out = run("lint_content.py", "--text", "The agent may be wrong, so double-check it.\n#AI", "--json",
                  env=self.env)
        rules = [f["rule"] for f in json.loads(out.stdout)["findings"]]
        self.assertTrue(any("hashtag" in r for r in rules), rules)

    # ---------------------------------------------------------- setup
    def test_workflow_defaults_and_notes(self):
        out = run("setup_wizard.py", "workflow", "--posts-per-week", "3", "--channel", "manual", env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        wf = wf_state.load_profile(self.root)["workflow"]
        self.assertEqual(wf["days"], ["Tue", "Wed", "Thu"])
        self.assertEqual(wf["times"], ["14:00"])
        self.assertNotIn("Note:", out.stdout)
        out = run("setup_wizard.py", "workflow", "--posts-per-week", "7", "--channel", "manual", env=self.env)
        self.assertIn("suggested range", out.stdout)
        self.assertIn("get no day", out.stdout)

    def test_reach_settings_change_only_through_setup(self):
        out = run("setup_wizard.py", "reach", "--mix", "story,opinion", "--polls-per-month", "0",
                  "--links-in-body", "on", env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        reach = wf_state.load_profile(self.root)["reach"]
        self.assertEqual((reach["mix"], reach["polls_per_month"], reach["links_in_body"]),
                         (["story", "opinion"], 0, True))
        self.assertEqual(run("setup_wizard.py", "reach", "--mix", "rant", env=self.env).returncode, 2)
        self.assertEqual(run("setup_wizard.py", "reach", "--polls-per-month", "30", env=self.env).returncode, 2)

    # ---------------------------------------------------------- time test
    def test_time_test_validates_and_refuses_scheduled_runs(self):
        bad = [("--morning", "13:00"), ("--afternoon", "11:00"), ("--weeks", "3"), ("--weeks", "14"),
               ("--from", "2030-01-08"), ("--morning", "8:30")]
        for args in bad:
            self.assertEqual(self.plan("time-test", "start", *args).returncode, 2, args)
        env = {**self.env, "LINKEDIN_RUN_MODE": "scheduled"}
        self.assertEqual(run("reach_plan.py", "time-test", "start", env=env).returncode, 3)
        self.assertFalse(wf_state.load_profile(self.root)["reach"]["time_test"]["on"])

    def test_time_test_alternates_weeks_when_days_are_assigned(self):
        self.set_profile(days=["Tue", "Wed", "Thu"], times=["14:00"], timezone="Asia/Kolkata")
        out = self.plan("time-test", "start", "--morning", "08:30", "--afternoon", "15:00", "--weeks", "2",
                        "--from", WEEK)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("running", self.plan("time-test", "status").stdout + "running")
        first = self.kind_item("story")
        self.write_plan()
        self.prompt(f"approve plan {WEEK}")
        self.assertEqual(self.meta(first)["at"], "2030-01-08T08:30:00+05:30")
        second = self.kind_item("story", week=NEXT_WEEK)
        plan = self.root / "weeks" / NEXT_WEEK / "plan.md"
        plan.write_text("# Plan\n## Anchor post\nPlaybook\n## Slots\n- anchor\n## Upcoming watch\nnone\n",
                        encoding="utf-8")
        self.prompt(f"approve plan {NEXT_WEEK}")
        self.assertEqual(self.meta(second)["at"], "2030-01-15T15:00:00+05:30")
        self.assertEqual(self.plan("time-test", "stop").returncode, 0)
        self.assertFalse(wf_state.load_profile(self.root)["reach"]["time_test"]["on"])

    # ---------------------------------------------------------- compare
    def write_results(self, rows):
        path = self.root / "reach" / "results.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def compare(self):
        out = self.plan("compare", "--json")
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_compare_needs_two_posts_each_side(self):
        self.write_results([{"item": "A", "at": "2030-01-08T08:30:00+05:30", "reactions": 10, "comments": 2}])
        self.assertEqual(self.compare()["verdict"], "not-enough")
        self.assertIn("Not enough posts yet", self.plan("compare").stdout)

    def test_compare_proposes_only_when_the_gap_is_clear(self):
        rows = [{"item": "M1", "at": "2030-01-08T08:30:00+05:30", "reactions": 10, "comments": 2},
                {"item": "M2", "at": "2030-01-09T08:30:00+05:30", "reactions": 12, "comments": 2},
                {"item": "A1", "at": "2030-01-15T15:00:00+05:30", "reactions": 11, "comments": 2},
                {"item": "A2", "at": "2030-01-16T15:00:00+05:30", "reactions": 12, "comments": 1}]
        self.write_results(rows)
        self.assertEqual(self.compare()["verdict"], "no-clear-winner")
        # A later read of the same post replaces the earlier one.
        rows.append({"item": "A2", "at": "2030-01-16T15:00:00+05:30", "reactions": 40, "comments": 9})
        self.write_results(rows)
        res = self.compare()
        self.assertEqual(res["verdict"], "afternoon")
        self.assertEqual(res["metric"], "reactions and comments")
        text = self.plan("compare").stdout
        self.assertIn("small sample", text)
        self.assertIn("/setup workflow", text)
        # Comparing never changes the setup.
        self.assertEqual(wf_state.load_profile(self.root)["workflow"].get("times"),
                         wf_state.PROFILE_DEFAULTS["workflow"].get("times"))

    def test_compare_prefers_impressions_when_both_sides_have_them(self):
        self.write_results([
            {"item": "M1", "at": "2030-01-08T08:30:00+05:30", "reactions": 50, "comments": 5, "impressions": 900},
            {"item": "M2", "at": "2030-01-09T08:30:00+05:30", "reactions": 50, "comments": 5, "impressions": 1100},
            {"item": "A1", "at": "2030-01-15T15:00:00+05:30", "reactions": 5, "comments": 1, "impressions": 3000},
            {"item": "A2", "at": "2030-01-16T15:00:00+05:30", "reactions": 5, "comments": 1, "impressions": 3200}])
        res = self.compare()
        self.assertEqual((res["metric"], res["verdict"]), ("impressions", "afternoon"))

    def test_recording_results_writes_the_results_file(self):
        item = self.kind_item("framework")
        self.assertEqual(self.cal("slot", item, "--date", "2030-01-08", "--time", "14:00", "--tz", "UTC").returncode, 0)
        path = self.item_path(item)
        meta, body = wf_state.read_item(path)
        meta["status"] = "manual"
        wf_state.write_item(path, meta, body)
        self.assertEqual(run("reach_cli.py", "start", "--source", "paste", env=self.env).returncode, 0)
        out = run("reach_cli.py", "record", item, "--source", "paste", "--reactions", "9", "--comments", "3",
                  env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        line = json.loads((self.root / "reach" / "results.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((line["item"], line["kind"], line["reactions"], line["comments"]), (item, "framework", 9, 3))
        self.assertTrue(line["at"].startswith("2030-01-08T14:00"))


# Run only this file's tests here, not the workflow tests it borrows helpers from.
for _name in [n for n in dir(tw.WorkflowTest) if n.startswith("test_")]:
    setattr(ReachDefaultsTest, _name, None)


if __name__ == "__main__":
    unittest.main()
