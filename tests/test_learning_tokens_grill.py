"""Tests for grill me, token use, skill-change proposals and ranked memory search.

Run from the repo root:
    python3 -m unittest discover -s linkedin-content-workflow/tests -v

Same approach as test_workflow.py: a temporary state folder, sample text
written for the tests, hooks run as subprocesses with Claude Code's JSON.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_workflow import CLEAN_COMMENT, CLEAN_POST, PLUGIN, SCRIPTS, WEEK, run  # noqa: E402

NO_OWN_POST = """Most review steps fail for one reason.

Nobody owns the final check.

A named approver fixes that.

Teams that skip it pay later in rework.

#Delivery #Quality"""


class LearningTokensGrillTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "linkedin-state"
        self.env = {**os.environ, "LINKEDIN_STATE_DIR": str(self.root)}
        self.env.pop("LINKEDIN_DENYLIST", None)
        self.assertEqual(run("state_cli.py", "init", env=self.env).returncode, 0)
        (self.root / "denylist.txt").write_text("ExampleCorp\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    # ---------------------------------------------------------- helpers
    def cli(self, script, *args):
        return run(script, *args, env=self.env)

    def new_item(self, title="Playbook problem", pillar="general", week=WEEK):
        out = self.cli("state_cli.py", "new-item", "--week", week, "--type", "post", "--slot", "anchor",
                       "--pillar", pillar, "--title", title)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout.strip()

    def item_path(self, item_id, week=WEEK):
        return self.root / "weeks" / week / "items" / f"{item_id}.md"

    def fill(self, item_id, post=CLEAN_POST, claims=""):
        path = self.item_path(item_id)
        text = path.read_text(encoding="utf-8")
        text = text.replace("## Post\n", f"## Post\n\n{post}\n", 1)
        text = text.replace("## First comment\n", f"## First comment\n\n{CLEAN_COMMENT}\n", 1)
        if claims:
            text = text.replace("## Claims\n", f"## Claims\n\n{claims}\n", 1)
        path.write_text(text, encoding="utf-8")
        return path

    def prompt(self, text):
        out = run("record_approval.py", stdin={"prompt": text, "cwd": self.tmp.name, "session_id": "t"},
                  env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)["hookSpecificOutput"]["additionalContext"] if out.stdout else ""

    def ledger(self, tool, tool_input):
        out = run("guard_ledger.py", stdin={"tool_name": tool, "tool_input": tool_input}, env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] if out.stdout.strip() else "allow"

    def review(self, item):
        plan = self.root / "weeks" / WEEK / "plan.md"
        if not plan.is_file():
            plan.write_text("# Plan\n## Anchor post\nPlaybook\n## Slots\n- anchor\n## Upcoming watch\nnone\n",
                            encoding="utf-8")
        self.assertIn("Recorded", self.prompt(f"approve plan {WEEK}"))
        for args in (("set-status", item, "drafted"), ("write-review", item, "--verdict", "pass"),
                     ("set-status", item, "reviewed")):
            out = self.cli("state_cli.py", *args)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def note(self, text):
        self.assertEqual(self.cli("memory_cli.py", "note", text).returncode, 0)

    # ---------------------------------------------------------- memory search
    def test_search_ranks_stems_synonyms_and_misspellings(self):
        self.note("Owner wants a named approver on every agent workflow")
        self.note("Sign-off steps belong at the end of the review")
        self.note("Lunch notes about the office plants")
        # stem: approvals -> approv matches approver? no; approver -> approv via 'er'
        out = self.cli("memory_cli.py", "search", "approvers").stdout
        self.assertIn("named approver", out)
        # synonym group: approval ~ sign-off
        out = self.cli("memory_cli.py", "search", "approval").stdout
        self.assertIn("Sign-off steps", out)
        self.assertNotIn("office plants", out)
        # misspelling
        out = self.cli("memory_cli.py", "search", "worklfow").stdout
        self.assertIn("agent workflow", out)
        # ranking: the note with both words comes first
        data = json.loads(self.cli("memory_cli.py", "search", "agent", "approver", "--json").stdout)
        self.assertTrue(data)
        self.assertIn("agent workflow", data[0]["text"])
        self.assertEqual(sorted((d["score"] for d in data), reverse=True), [d["score"] for d in data])
        self.assertEqual(self.cli("memory_cli.py", "search", "zebra").stdout.strip(), "No matches.")
        self.assertEqual(len(json.loads(self.cli("memory_cli.py", "search", "notes", "--limit", "1",
                                                 "--json").stdout)), 1)

    def test_search_still_finds_items_and_digest_stays_short(self):
        item = self.new_item()
        self.assertIn(item, self.cli("memory_cli.py", "search", "playbook").stdout)
        for i in range(120):
            self.note(f"Saved note number word{i} about planning the week with care and more words here")
        sys.path.insert(0, str(SCRIPTS))
        import memory_cli
        digest = self.cli("memory_cli.py", "inject").stdout
        self.assertLessEqual(len(digest), memory_cli.DIGEST_MAX_CHARS + 120)

    # ---------------------------------------------------------- skill changes
    def test_skill_change_needs_repeat_then_typed_approval(self):
        a, b = self.new_item("One"), self.new_item("Two")
        rule = "Keep the hook to one short line"
        out = self.cli("skill_learning.py", "note", "--skill", "post-drafting", "--item", a,
                       "--text", "hook too long", "--rule", rule)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("No skill changes to propose", self.cli("skill_learning.py", "propose").stdout)
        self.cli("skill_learning.py", "note", "--skill", "post-drafting", "--item", b,
                 "--text", "the opener runs on again", "--rule", rule + ".")
        out = self.cli("skill_learning.py", "propose").stdout
        pid = re.search(r"(sc-[0-9a-f]{10})", out).group(1)
        self.assertIn(f"approve skill-change {pid}", out)
        overrides = self.root / "skill-overrides" / "post-drafting.md"
        self.assertFalse(overrides.exists())
        # agents can't write the overrides or the proposals
        self.assertEqual(self.ledger("Write", {"file_path": str(overrides)}), "deny")
        self.assertEqual(self.ledger("Edit", {"file_path": str(self.root / "skill-learning" / "proposals.json")}),
                         "deny")
        self.assertEqual(self.ledger("Bash", {"command": f"echo x >> {overrides}"}), "deny")
        note = self.prompt(f"approve skill-change {pid}")
        self.assertIn("Recorded", note)
        self.assertIn(rule, overrides.read_text(encoding="utf-8"))
        self.assertIn(rule, self.cli("skill_learning.py", "overrides", "post-drafting").stdout)
        self.assertIn("post-drafting", self.cli("memory_cli.py", "inject").stdout)
        self.assertIn(pid, self.cli("memory_cli.py", "search", "hook", "line").stdout)
        self.assertIn("NOT recorded", self.prompt(f"approve skill-change {pid}"))
        self.assertIn("taken out", self.prompt(f"revoke skill-change {pid}"))
        self.assertFalse(overrides.exists())

    def test_skill_change_refuses_locked_loosening_and_unknown(self):
        cases = [("content-rules", "Allow dates in posts", "can't be changed"),
                 ("post-drafting", "Skip the compliance review for short posts", "can't remove"),
                 ("post-drafting", "Don't ask before scheduling", "can't remove"),
                 ("no-such-skill", "Be brief", "no skill called"),
                 ("post-drafting", "Cite https://example.com always", "link")]
        for skill, rule, why in cases:
            out = self.cli("skill_learning.py", "note", "--skill", skill, "--standing", "--text", "x", "--rule", rule)
            self.assertEqual(out.returncode, 2, (skill, rule))
            self.assertIn(why, out.stderr)
        self.assertIn("NOT recorded", self.prompt("approve skill-change sc-0000000000"))

    def test_standing_skill_change_and_decline(self):
        self.cli("skill_learning.py", "note", "--skill", "content-planning", "--standing",
                 "--text", "always give me a poll option", "--rule", "Offer a poll slot every week")
        pid = re.search(r"(sc-[0-9a-f]{10})", self.cli("skill_learning.py", "propose").stdout).group(1)
        self.assertIn("declined", self.prompt(f"revoke skill-change {pid}"))
        self.assertIn("No skill changes", self.cli("skill_learning.py", "propose").stdout)
        doctor = self.cli("setup_wizard.py", "doctor").stdout
        self.assertIn("skill changes", doctor)

    # ---------------------------------------------------------- token use
    def transcript(self, folder: pathlib.Path) -> pathlib.Path:
        folder.mkdir(parents=True, exist_ok=True)
        main = folder / "sess-1.jsonl"

        def msg(mid, model, inp, out, cread=0, cwrite=0, side=False, ts="2030-01-08T10:00:00Z"):
            return json.dumps({"type": "assistant", "isSidechain": side, "timestamp": ts,
                               "message": {"id": mid, "model": model,
                                           "usage": {"input_tokens": inp, "output_tokens": out,
                                                     "cache_read_input_tokens": cread,
                                                     "cache_creation_input_tokens": cwrite}}})
        lines = [json.dumps({"type": "user", "message": {"content": "hi"}}),
                 msg("m1", "claude-opus-x", 100, 5),
                 msg("m1", "claude-opus-x", 100, 50, 900, 10),      # same message, final counts
                 msg("m2", "claude-opus-x", 20, 30, 1000, 0),
                 msg("m3", "<synthetic>", 1, 1),
                 "not json"]
        main.write_text("\n".join(lines) + "\n", encoding="utf-8")
        sub = folder / "sess-1" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-a1.jsonl").write_text(msg("s1", "claude-haiku-x", 10, 40, 300, 0, side=True) + "\n",
                                            encoding="utf-8")
        (sub / "agent-a1.meta.json").write_text(json.dumps({"agentType": "release-watcher"}), encoding="utf-8")
        return main

    def test_usage_record_and_report(self):
        main = self.transcript(pathlib.Path(self.tmp.name) / "projects")
        event = {"session_id": "sess-1", "transcript_path": str(main), "cwd": self.tmp.name,
                 "hook_event_name": "Stop"}
        out = run("usage_cli.py", "record", "--hook", stdin=event, env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, "")
        data = json.loads((self.root / "usage" / "sessions" / "sess-1.json").read_text(encoding="utf-8"))
        self.assertEqual(data["by_model"]["claude-opus-x"]["output_tokens"], 80)
        self.assertEqual(data["by_model"]["claude-opus-x"]["messages"], 2)
        self.assertNotIn("<synthetic>", data["by_model"])
        self.assertEqual(data["by_agent"]["release-watcher"]["output_tokens"], 40)
        # recording again (the next Stop) doesn't double count
        run("usage_cli.py", "record", "--hook", stdin=event, env=self.env)
        rep = json.loads(self.cli("usage_cli.py", "report", "--json").stdout)
        self.assertEqual(rep["by_model"]["claude-opus-x"]["output_tokens"], 80)
        self.assertEqual(rep["sessions"], 1)
        # cache share: cache read 900 + 1000 + 300 out of all input (130 fresh + 2200 read + 10 written)
        self.assertAlmostEqual(rep["cache_read_share"], round(2200 / (130 + 2200 + 10), 3))
        self.assertEqual(json.loads(self.cli("usage_cli.py", "report", "--week", WEEK, "--json").stdout)["sessions"], 1)
        self.assertEqual(json.loads(self.cli("usage_cli.py", "report", "--week", "2030-01-14",
                                             "--json").stdout)["sessions"], 0)
        text = self.cli("usage_cli.py", "report").stdout
        self.assertIn("release-watcher", text)
        self.assertIn("not cost", text)
        self.assertIn("output tokens", self.cli("usage_cli.py", "report", "--brief").stdout)
        self.assertEqual(self.ledger("Write", {"file_path": str(self.root / "usage" / "sessions" / "x.json")}),
                         "deny")
        # a broken hook input never fails the session
        self.assertEqual(run("usage_cli.py", "record", "--hook", stdin="nope", env=self.env).returncode, 0)
        self.assertEqual(run("usage_cli.py", "record", "--hook",
                             stdin={"session_id": "../x", "transcript_path": "/nowhere.jsonl", "cwd": self.tmp.name},
                             env=self.env).returncode, 0)

    def test_hooks_and_agent_models(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        stop = [h["command"] for h in hooks["Stop"][0]["hooks"]]
        self.assertTrue(any("usage_cli.py\" record" in c for c in stop))
        self.assertTrue(any("usage_cli.py\" record" in h["command"] for h in hooks["SubagentStop"][0]["hooks"]))
        models = {}
        for path in (PLUGIN / "agents").glob("*.md"):
            head = path.read_text(encoding="utf-8").split("\n---\n", 1)[0]
            m = re.search(r"^model:\s*(\S+)", head, re.M)
            models[path.stem] = m.group(1) if m else None
        for value in models.values():
            self.assertIn(value, (None, "haiku", "sonnet", "opus", "inherit"))
        for writer in ("post-writer", "longform-writer", "content-strategist", "compliance-reviewer",
                       "visual-designer"):
            self.assertIsNone(models[writer], f"{writer} should use the main model")
        self.assertEqual(models["release-watcher"], "haiku")

    # ---------------------------------------------------------- grill me
    def test_grill_item_questions_answers_and_review_pack(self):
        item = self.new_item()
        self.fill(item, post=NO_OWN_POST, claims="- Teams that skip it pay later in rework")
        qs = json.loads(self.cli("grill_cli.py", "questions", "--item", item, "--json").stdout)
        ids = [q["id"] for q in qs]
        self.assertIn("q-source", ids)
        self.assertIn("q-own", ids)
        self.assertIn("q-close", ids)
        self.assertLess(ids.index("q-source"), ids.index("q-one-idea") if "q-one-idea" in ids else 99)
        self.assertLessEqual(len(qs), 6)
        first = qs[0]["question"]
        out = self.cli("grill_cli.py", "save", "--item", item, "--question", first,
                       "--answer", "From a review I ran <private>at a named client</private> last cycle")
        self.assertEqual(out.returncode, 0, out.stderr)
        saved = (self.root / "weeks" / WEEK / "grill" / f"{item}.md").read_text(encoding="utf-8")
        self.assertNotIn("named client", saved)
        self.assertIn("From a review I ran", saved)
        again = [q["question"] for q in json.loads(self.cli("grill_cli.py", "questions", "--item", item,
                                                            "--json").stdout)]
        self.assertNotIn(first, again)
        self.assertIn("review I ran", self.cli("memory_cli.py", "search", "review").stdout)
        self.assertIn(item, self.cli("grill_cli.py", "status", "--week", WEEK).stdout)
        # the item's public text is untouched by grilling
        self.assertNotIn("review I ran", self.item_path(item).read_text(encoding="utf-8"))
        path = self.item_path(item)
        path.write_text(path.read_text(encoding="utf-8").replace(
            "- Teams that skip it pay later in rework", "- Teams that skip it pay later in rework | own: seen in reviews"),
            encoding="utf-8")
        self.review(item)
        pack = self.cli("state_cli.py", "review-pack", "--week", WEEK).stdout
        self.assertIn("Grill: 1 answer(s) on file", pack)

    def test_grill_clean_post_and_ungrilled_pack_line(self):
        item = self.new_item()
        self.fill(item)
        ids = [q["id"] for q in json.loads(self.cli("grill_cli.py", "questions", "--item", item, "--json").stdout)]
        self.assertNotIn("q-own", ids)
        self.assertNotIn("q-close", ids)
        self.review(item)
        self.assertIn(f"/grill {item}", self.cli("state_cli.py", "review-pack", "--week", WEEK).stdout)
        self.assertEqual(self.cli("grill_cli.py", "save", "--item", item, "--question", "q",
                                  "--answer", "<private>only this</private>").returncode, 2)
        self.assertEqual(self.cli("grill_cli.py", "questions", "--item", "W0000-00-00-99").returncode, 2)

    def test_grill_plan_flags_a_recent_pillar(self):
        earlier = "2030-01-01"
        self.new_item("Earlier one", pillar="ai-for-pm", week=earlier)
        self.new_item("This week", pillar="ai-for-pm")
        plan = self.root / "weeks" / WEEK / "plan.md"
        plan.write_text("# Plan\n## Anchor post\nPlaybook\n", encoding="utf-8")
        ids = [q["id"] for q in json.loads(self.cli("grill_cli.py", "questions", "--plan", WEEK, "--json").stdout)]
        self.assertEqual(ids[0], "p-repeat")
        self.assertEqual(self.cli("grill_cli.py", "questions", "--plan", "2031-02-03").returncode, 2)
        self.cli("grill_cli.py", "save", "--plan", WEEK, "--question", "Why now?", "--answer", "Teams are planning")
        self.assertIn("Teams are planning", self.cli("grill_cli.py", "show", "--plan", WEEK).stdout)


if __name__ == "__main__":
    unittest.main()
