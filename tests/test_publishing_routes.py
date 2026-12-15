"""P2 of the publishing plan: the Publora pre-flight, the automatic fallback to the
ready-to-post pack, and LinkedIn's own scheduler steps for a computer and the phone app."""
from __future__ import annotations

import json
import sys
import unittest

import test_calendar_packs as tc
import test_workflow as tw
from test_workflow import CLEAN_COMMENT, CLEAN_POST, SCRIPTS, run

sys.path.insert(0, str(SCRIPTS))
import wf_state  # noqa: E402

# The test items sit in January 2030, so a horizon this long covers them.
FAR = "4000"
READY = ["--connected", "yes", "--queue-limit", "3", "--queued", "0", "--horizon-days", FAR]


class PublishingRoutesTest(tw.WorkflowTest):
    # The calendar tests' helpers, without running those tests a second time.
    cal = tc.CalendarPackTest.cal
    set_profile = tc.CalendarPackTest.set_profile
    meta = tc.CalendarPackTest.meta
    approved = tc.CalendarPackTest.approved

    def setUp(self):
        super().setUp()
        self.env["LINKEDIN_SURFACE"] = "claude-code"

    def publora_setup(self):
        path = self.root / "profile.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["connectors"] = {"scheduler": "publora", "scraper": "none"}
        data["workflow"]["publish_channel"] = "publora"
        path.write_text(json.dumps(data), encoding="utf-8")

    def ready_item(self):
        self.publora_setup()
        item, _ = self.approved(publish_channel="publora")
        self.publora_setup()
        wf_state.touch_heartbeat(self.root)
        return item

    def preflight(self, *args):
        out = run("publish_preflight.py", "check", *args, "--json", env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def verdict(self, item, *flags):
        return self.preflight(item, *flags)["items"][0]

    # ---------------------------------------------------------- pre-flight
    def test_everything_confirmed_goes_to_publora(self):
        item = self.ready_item()
        res = self.verdict(item, *READY)
        self.assertEqual(res["route"], "publora", res)
        self.assertEqual(self.meta(item)["status"], "approved")

    def test_missing_answers_go_to_the_pack(self):
        item = self.ready_item()
        cases = {
            (): "connection in Publora wasn't confirmed",
            ("--connected", "no"): "LinkedIn isn't connected",
            ("--connected", "yes"): "horizon wasn't confirmed",
            ("--connected", "yes", "--horizon-days", FAR): "room in Publora's queue wasn't confirmed",
            ("--connected", "yes", "--horizon-days", "7", "--queue-limit", "3", "--queued", "0"):
                "beyond the 7 days ahead",
        }
        for flags, reason in cases.items():
            res = self.verdict(item, *flags)
            self.assertEqual(res["route"], "pack", flags)
            self.assertIn(reason, res["reason"])

    def test_no_guards_means_the_pack(self):
        item = self.ready_item()
        (self.root / wf_state.HEARTBEAT).unlink()
        res = self.verdict(item, *READY)
        self.assertEqual(res["route"], "pack")
        self.assertIn("guards don't run", res["reason"])
        self.env["LINKEDIN_SURFACE"] = "chat"
        wf_state.touch_heartbeat(self.root)
        self.assertEqual(self.verdict(item, *READY)["route"], "pack")

    def test_manual_setup_means_the_pack(self):
        self.set_profile(days=["Tue"], times=["08:30"])
        item = self.to_reviewed()
        self.prompt(f"approve {item}")
        wf_state.touch_heartbeat(self.root)
        res = self.verdict(item, *READY)
        self.assertEqual(res["route"], "pack")
        self.assertIn("setup sends this post by hand", res["reason"])

    def test_full_queue_sends_the_later_post_to_the_pack(self):
        item = self.ready_item()
        res = self.verdict(item, "--connected", "yes", "--queue-limit", "3", "--queued", "3",
                           "--horizon-days", FAR)
        self.assertEqual(res["route"], "pack")
        self.assertIn("queue is full", res["reason"])

    def test_long_comment_and_failed_call_go_to_the_pack(self):
        item = self.ready_item()
        res = self.verdict(item, *READY, "--publora-failed")
        self.assertEqual(res["route"], "pack")
        self.assertIn("call failed", res["reason"])
        path = self.item_path(item)
        meta, body = wf_state.read_item(path)
        import publish_preflight
        sec = wf_state.sections(body)
        self.assertLessEqual(len(sec["post"]), publish_preflight.POST_LIMIT)

    def test_edited_or_unapproved_items_are_skipped(self):
        item = self.ready_item()
        path = self.item_path(item)
        path.write_text(path.read_text(encoding="utf-8").replace("drift.", "drift a lot."), encoding="utf-8")
        res = self.verdict(item, *READY)
        self.assertEqual(res["route"], "skip")
        self.assertIn("changed after approval", res["reason"])
        self.assertEqual(self.verdict("W2030-01-07-99", *READY)["route"], "skip")

    def test_negative_numbers_are_refused(self):
        item = self.ready_item()
        out = run("publish_preflight.py", "check", item, "--queued", "-1", env=self.env)
        self.assertEqual(out.returncode, 2)

    # ---------------------------------------------------------- fallback
    def test_apply_moves_the_item_to_its_pack_with_the_reason(self):
        item = self.ready_item()
        data = self.preflight(item, "--connected", "no", "--apply")
        self.assertTrue(data["applied"])
        meta = self.meta(item)
        self.assertEqual((meta["status"], meta["route"]), ("manual", "by hand"))
        self.assertIn("LinkedIn isn't connected", meta["fallback_reason"])
        card = (self.root / "packs" / f"2030-01-08-{item}" / "card.md").read_text(encoding="utf-8")
        self.assertIn("Why this pack: it was going to Publora, but LinkedIn isn't connected", card)
        self.assertIn("### On a computer", card)
        self.assertIn("### On the phone app", card)
        self.assertIn("clock icon", card)
        calendar = (self.root / "calendar.md").read_text(encoding="utf-8")
        self.assertIn(item, calendar)
        log = (self.root / "approvals.jsonl").read_text(encoding="utf-8")
        self.assertIn(f'"id": "fallback-{item}"', log)
        # The owner's typed line still records it.
        self.assertIn("scheduled in LinkedIn", self.prompt(f"scheduled {item}"))

    def test_a_pack_item_is_never_also_sent_to_publora(self):
        item = self.ready_item()
        self.preflight(item, "--connected", "no", "--apply")
        decision, reason = self.guard("mcp__Publora__create_post",
                                      {"content": CLEAN_POST.strip(), "scheduledTime": "2030-01-08T03:00:00Z",
                                       "firstComment": CLEAN_COMMENT})
        self.assertEqual(decision, "deny")
        self.assertIn("could post it twice", reason)

    def test_apply_is_refused_in_a_scheduled_run(self):
        item = self.ready_item()
        env = {**self.env, "LINKEDIN_RUN_MODE": "scheduled"}
        out = run("publish_preflight.py", "check", item, "--connected", "no", "--apply", env=env)
        self.assertEqual(out.returncode, 3)
        self.assertEqual(self.meta(item)["status"], "approved")

    # ---------------------------------------------------------- cards
    def test_hand_card_has_computer_and_phone_steps(self):
        self.set_profile(days=["Tue"], times=["08:30"])
        item = self.to_reviewed()
        self.prompt(f"approve {item}")
        card = (self.root / "packs" / f"2030-01-08-{item}" / "card.md").read_text(encoding="utf-8")
        for words in ("### On a computer", "Start a post", "View all scheduled posts",
                      "### On the phone app", "tap Next, then Schedule", "### After it goes live",
                      "about three months ahead"):
            self.assertIn(words, card)
        self.assertNotIn("Why this pack", card)

    def test_publora_card_keeps_hand_steps_as_backup(self):
        item = self.ready_item()
        card = (self.root / "packs" / f"2030-01-08-{item}" / "card.md").read_text(encoding="utf-8")
        self.assertIn("Publora has it queued", card)
        self.assertIn("### If you post it yourself instead", card)


# Run only this file's tests here, not the workflow tests it borrows helpers from.
for _name in [n for n in dir(tw.WorkflowTest) if n.startswith("test_")]:
    setattr(PublishingRoutesTest, _name, None)


if __name__ == "__main__":
    unittest.main()
