"""P1 of the publishing plan: a day, time and time zone for every item, calendar.md,
the optional calendar.ics, a ready-to-post pack for every approved post, and the
owner's typed `posted <ID>` / `scheduled <ID>` lines."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import unittest

import test_workflow as tw
from test_workflow import CLEAN_COMMENT, CLEAN_POST, SCRIPTS, WEEK, run

sys.path.insert(0, str(SCRIPTS))
import post_calendar  # noqa: E402


class CalendarPackTest(tw.WorkflowTest):

    def cal(self, *args):
        return run("post_calendar.py", *args, env=self.env)

    def set_profile(self, **workflow):
        path = self.root / "profile.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["owner_name"] = "Sample Owner"
        data["timezone"] = workflow.pop("timezone", "Asia/Kolkata")
        data["workflow"].update(workflow)
        path.write_text(json.dumps(data), encoding="utf-8")

    def meta(self, item):
        import wf_state
        return wf_state.read_item(self.item_path(item))[0]

    def approved(self, **workflow):
        if workflow is not None:
            self.set_profile(**({"days": ["Tue", "Wed", "Thu"], "times": ["08:30"]} | workflow))
        item = self.to_reviewed()
        note = self.prompt(f"approve {item}")
        self.assertIn("Recorded the owner's approval", note.replace("Sample Owner's", "the owner's"))
        return item, note

    # ---------------------------------------------------------- AC-1
    def test_plan_approval_gives_items_the_setups_days_and_times(self):
        self.set_profile(days=["Tue", "Wed", "Thu"], times=["08:30"])
        first, second = self.new_item(), self.new_item(slot="pillar")
        self.write_plan()
        note = self.prompt(f"approve plan {WEEK}")
        self.assertIn("Given the setup's days and times", note)
        self.assertEqual(self.meta(first)["at"], "2030-01-08T08:30:00+05:30")
        self.assertEqual(self.meta(second)["at"], "2030-01-09T08:30:00+05:30")
        self.assertEqual(self.meta(first)["tz"], "Asia/Kolkata")
        calendar = (self.root / "calendar.md").read_text(encoding="utf-8")
        self.assertIn(f"| Tue 2030-01-08 | 08:30 | {first} |", calendar)
        self.assertIn(f"| Wed 2030-01-09 | 08:30 | {second} |", calendar)

    def test_no_time_zone_leaves_items_undated_and_says_how(self):
        item = self.new_item()
        self.write_plan()
        note = self.prompt(f"approve plan {WEEK}")
        self.assertIn(f"No day and time yet for {item}", note)
        self.assertIn("No day yet", (self.root / "calendar.md").read_text(encoding="utf-8"))
        out = self.cal("slot", item, "--date", "2030-01-08", "--time", "16:00")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no time zone", out.stderr)
        self.assertEqual(self.cal("slot", item, "--date", "2030-01-08", "--time", "16:00",
                                  "--tz", "Not/AZone").returncode, 2)
        self.assertEqual(self.cal("slot", item, "--date", "2030-01-08", "--time", "25:00",
                                  "--tz", "UTC").returncode, 2)
        out = self.cal("slot", item, "--date", "2030-01-08", "--time", "16:00", "--tz", "+05:30")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.meta(item)["at"], "2030-01-08T16:00:00+05:30")

    def test_a_time_near_midnight_shows_in_the_owners_zone(self):
        self.set_profile(timezone="America/New_York")
        item = self.new_item()
        self.assertEqual(self.cal("slot", item, "--date", "2030-01-08", "--time", "23:30",
                                  "--tz", "Asia/Kolkata").returncode, 0)
        calendar = (self.root / "calendar.md").read_text(encoding="utf-8")
        # 23:30 in India is 13:00 the same day in New York (winter).
        self.assertIn(f"| Tue 2030-01-08 | 13:00 | {item} |", calendar)

    # ---------------------------------------------------------- AC-2
    def test_approval_writes_a_pack_with_the_exact_text(self):
        item = self.new_item()
        visuals = self.root / "weeks" / WEEK / "visuals"
        visuals.mkdir(parents=True)
        (visuals / f"{item}-p01.png").write_bytes(b"\x89PNG sample")
        self.set_profile(days=["Tue", "Wed", "Thu"], times=["08:30"])
        self.write_plan()
        self.prompt(f"approve plan {WEEK}")
        path = self.fill(item)
        text = path.read_text(encoding="utf-8").replace("## Alt text\n", "## Alt text\n\nA checklist card.\n", 1)
        path.write_text(text, encoding="utf-8")
        self.assertEqual(self.cli("set-status", item, "drafted").returncode, 0)
        self.assertEqual(self.cli("write-review", item, "--verdict", "pass").returncode, 0)
        self.assertEqual(self.cli("set-status", item, "reviewed").returncode, 0)
        note = self.prompt(f"approve {item}")
        self.assertIn(f"Pack ready: packs/2030-01-08-{item}/", note)
        pack = self.root / "packs" / f"2030-01-08-{item}"
        self.assertEqual((pack / "post.txt").read_text(encoding="utf-8").strip(), CLEAN_POST.strip())
        self.assertEqual((pack / "first-comment.txt").read_text(encoding="utf-8").strip(), CLEAN_COMMENT)
        self.assertEqual((pack / "visual.png").read_bytes(), b"\x89PNG sample")
        self.assertEqual((pack / "alt-text.txt").read_text(encoding="utf-8").strip(), "A checklist card.")
        card = (pack / "card.md").read_text(encoding="utf-8")
        self.assertIn("Tue 08 Jan 2030, 08:30 Asia/Kolkata", card)
        self.assertIn("Status: approved", card)
        self.assertIn("Posting checklist", card)
        self.assertIn(f"posted {item}", card)
        # The dates stay out of the public text.
        self.assertNotIn("2030", (pack / "post.txt").read_text(encoding="utf-8"))

    def test_no_pack_for_text_edited_after_approval_or_unapproved_items(self):
        item, _ = self.approved()
        path = self.item_path(item)
        path.write_text(path.read_text(encoding="utf-8").replace("drift.", "drift a lot."), encoding="utf-8")
        out = self.cal("pack", item)
        self.assertEqual(out.returncode, 3)
        self.assertIn("no approval matching its current text", out.stderr)
        other = self.new_item()
        self.assertEqual(self.cal("pack", other).returncode, 3)

    def test_moving_a_post_after_approval_moves_its_pack(self):
        item, _ = self.approved()
        self.assertTrue((self.root / "packs" / f"2030-01-08-{item}").is_dir())
        out = self.cal("slot", item, "--date", "2030-01-10", "--time", "15:00")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertFalse((self.root / "packs" / f"2030-01-08-{item}").exists())
        card = (self.root / "packs" / f"2030-01-10-{item}" / "card.md").read_text(encoding="utf-8")
        self.assertIn("Thu 10 Jan 2030, 15:00", card)
        self.assertEqual(self.meta(item)["status"], "approved")

    # ---------------------------------------------------------- AC-5
    def test_typed_posted_and_scheduled_lines_update_the_calendar(self):
        item, _ = self.approved()
        self.assertIn("scheduled in LinkedIn", self.prompt(f"scheduled {item}"))
        meta = self.meta(item)
        self.assertEqual((meta["status"], meta["hand_scheduled"], meta["route"]),
                         ("manual", "yes", "LinkedIn scheduler"))
        self.assertIn("| LinkedIn scheduler | scheduled |", (self.root / "calendar.md").read_text(encoding="utf-8"))
        self.assertIn("posted", self.prompt(f"posted {item}."))
        self.assertEqual(self.meta(item)["status"], "published")
        self.assertIn("| posted |", (self.root / "calendar.md").read_text(encoding="utf-8"))
        self.assertIn("Status: posted", next((self.root / "packs").glob(f"*-{item}")).joinpath("card.md")
                      .read_text(encoding="utf-8"))

    def test_marks_need_approved_text_and_ignore_ordinary_words(self):
        item = self.new_item()
        self.assertIn("NOT recorded", self.prompt(f"posted {item}"))
        self.assertEqual(self.prompt("scheduled tomorrow morning"), "")
        out = self.cal("mark", item, "posted")
        self.assertEqual(out.returncode, 3)

    # ---------------------------------------------------------- missed, next days, ics
    def test_a_past_slot_that_never_went_out_is_missed(self):
        item, _ = self.approved()
        self.assertEqual(self.cal("slot", item, "--date", "2020-01-07", "--time", "08:30").returncode, 0)
        self.assertIn("| missed |", (self.root / "calendar.md").read_text(encoding="utf-8"))
        lines = "\n".join(post_calendar.next_days(self.root, 7))
        self.assertIn("Missed", lines)
        self.assertIn(item, lines)

    def test_next_days_lists_upcoming_posts_and_the_summary_shows_them(self):
        item, _ = self.approved()
        at_now = dt.datetime(2030, 1, 7, 9, 0, tzinfo=dt.timezone.utc)
        lines = "\n".join(post_calendar.next_days(self.root, 7, at_now))
        self.assertIn("Tue 08 Jan 08:30", lines)
        self.assertIn(item, lines)
        self.assertIn("Next 7 days", self.cli("summary").stdout)

    def test_ics_is_optional_and_has_a_reminder(self):
        item, _ = self.approved()
        self.assertFalse((self.root / "calendar.ics").exists())
        out = self.cal("ics", "on", "--reminder", "45")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("nothing is added for you", out.stdout)
        ics = (self.root / "calendar.ics").read_text(encoding="utf-8")
        self.assertIn(f"UID:{item}@sealquill", ics)
        self.assertIn("DTSTART:20300108T030000Z", ics)
        self.assertIn("TRIGGER:-PT45M", ics)
        self.assertEqual(self.cal("ics", "off").returncode, 0)

    def test_pack_card_for_publora_route_points_back_to_the_pack(self):
        item, _ = self.approved(publish_channel="publora")
        profile = json.loads((self.root / "profile.json").read_text(encoding="utf-8"))
        profile["connectors"]["scheduler"] = "publora"
        (self.root / "profile.json").write_text(json.dumps(profile), encoding="utf-8")
        self.assertEqual(self.cal("pack", item).returncode, 0)
        card = next((self.root / "packs").glob(f"*-{item}")).joinpath("card.md").read_text(encoding="utf-8")
        self.assertIn("Route: Publora", card)
        self.assertIn("post this pack by hand", card)


# Run only this file's tests here; the inherited ones run in test_workflow.py.
for _name in [n for n in dir(tw.WorkflowTest) if n.startswith("test_")]:
    if _name not in CalendarPackTest.__dict__:
        setattr(CalendarPackTest, _name, None)


if __name__ == "__main__":
    unittest.main()
