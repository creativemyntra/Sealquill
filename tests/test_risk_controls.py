"""P4 of the publishing plan: risk controls. Apify calls never carry a LinkedIn login,
LinkedIn actors run only when setup turned the scraper on, and the scraper and Chrome
choices print the LinkedIn terms warning."""
from __future__ import annotations

import json
import sys
import unittest

import test_workflow as tw
from test_workflow import SCRIPTS, run

sys.path.insert(0, str(SCRIPTS))
import wf_state  # noqa: E402

CALL = "mcp__apify__call-actor"
PROFILE_POSTS = "mcp__apify__harvestapi--linkedin-profile-posts"


class RiskControlsTest(tw.WorkflowTest):

    def guard(self, tool, tool_input, cwd=None):
        out = run("guard_scraper.py", stdin={"tool_name": tool, "tool_input": tool_input,
                                             "cwd": cwd or self.tmp.name}, env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        if not out.stdout.strip():
            return "allow", ""
        res = json.loads(out.stdout)["hookSpecificOutput"]
        return res["permissionDecision"], res["permissionDecisionReason"]

    def scraper(self, value):
        out = run("setup_wizard.py", "connectors", "--scheduler", "none", "--scraper", value, env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    # ---------------------------------------------------------- cookies
    def test_a_linkedin_cookie_is_refused_even_with_the_scraper_on(self):
        self.scraper("apify")
        cases = [
            (CALL, {"actor": "someone/linkedin-posts", "input": {"cookie": [{"name": "li_at", "value": "x"}]}}),
            (CALL, {"actor": "someone/linkedin-posts", "input": {"sessionCookie": "abc"}}),
            (PROFILE_POSTS, {"profileUrls": ["https://www.linkedin.com/in/sample"], "li_at": "abc"}),
            (CALL, {"actor": "someone/any-site", "input": {"headers": "Cookie: JSESSIONID=abc"}}),
        ]
        for tool, tool_input in cases:
            decision, reason = self.guard(tool, tool_input)
            self.assertEqual(decision, "deny", tool_input)
            self.assertIn("login cookie", reason)
            self.assertNotIn("abc", reason)

    def test_a_cookie_field_set_to_off_is_not_a_login(self):
        self.scraper("apify")
        decision, _ = self.guard(CALL, {"actor": "someone/linkedin-posts",
                                        "input": {"profileUrls": ["https://www.linkedin.com/in/sample"],
                                                  "useCookies": False}})
        self.assertEqual(decision, "allow")

    # ---------------------------------------------------------- setup switch
    def test_linkedin_actors_run_only_when_setup_turned_the_scraper_on(self):
        tool_input = {"profileUrls": ["https://www.linkedin.com/in/sample"]}
        decision, reason = self.guard(PROFILE_POSTS, tool_input)
        self.assertEqual(decision, "deny")
        self.assertIn("scraper is off", reason)
        self.scraper("apify")
        self.assertEqual(self.guard(PROFILE_POSTS, tool_input)[0], "allow")
        self.scraper("none")
        self.assertEqual(self.guard(CALL, {"actor": "a/linkedin-scraper", "input": {}})[0], "deny")

    def test_reading_and_other_sites_stay_allowed(self):
        for tool, tool_input in [
            ("mcp__apify__fetch-actor-details", {"actor": "someone/linkedin-posts"}),
            ("mcp__apify__search-actors", {"keywords": "linkedin posts"}),
            ("mcp__apify__get-dataset-items", {"datasetId": "abc"}),
            (CALL, {"actor": "apify/website-content-crawler", "input": {"startUrls": ["https://example.com"]}}),
            ("mcp__Publora__list_posts", {}),
        ]:
            self.assertEqual(self.guard(tool, tool_input)[0], "allow", tool)

    def test_no_state_folder_still_refuses_a_linkedin_run(self):
        env = {**self.env, "LINKEDIN_STATE_DIR": str(self.root.parent / "missing")}
        out = run("guard_scraper.py", stdin={"tool_name": PROFILE_POSTS, "tool_input": {"profileUrls": ["x"]}},
                  env=env)
        self.assertEqual(json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_a_broken_hook_input_fails_closed_for_linkedin(self):
        out = run("guard_scraper.py", stdin='{"tool_name": "mcp__apify__linkedin-x", "tool_input": [',
                  env=self.env)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        out = run("guard_scraper.py", stdin='{"tool_name": "mcp__other__x", "tool_input": [', env=self.env)
        self.assertEqual(out.stdout.strip(), "")

    # ---------------------------------------------------------- warnings
    def test_setup_prints_the_terms_warning(self):
        self.assertIn("User Agreement forbids scraping", self.scraper("apify"))
        self.assertIn("LINKEDIN-TERMS.md", self.scraper("apify"))
        self.assertNotIn("User Agreement", self.scraper("none"))
        out = run("setup_wizard.py", "chrome", "--result", "ready", "--analytics", "chrome", env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("pasting your numbers carries none", out.stdout)
        out = run("setup_wizard.py", "chrome", "--result", "skipped", "--analytics", "paste", env=self.env)
        self.assertNotIn("Warning", out.stdout)

    def test_defaults_keep_every_risky_choice_off(self):
        profile = wf_state.load_profile(self.root)
        self.assertEqual(profile["connectors"].get("scraper"), "")
        self.assertEqual(profile["analytics"]["source"], "paste")

    def test_the_hook_is_registered_for_apify(self):
        hooks = json.loads((tw.PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        cmds = [(h["matcher"], c["command"]) for h in hooks["hooks"]["PreToolUse"] for c in h["hooks"]]
        self.assertTrue(any("guard_scraper.py" in c and "pify" in m for m, c in cmds))


# Run only this file's tests here, not the workflow tests it borrows helpers from.
for _name in [n for n in dir(tw.WorkflowTest) if n.startswith("test_")]:
    setattr(RiskControlsTest, _name, None)


if __name__ == "__main__":
    unittest.main()
