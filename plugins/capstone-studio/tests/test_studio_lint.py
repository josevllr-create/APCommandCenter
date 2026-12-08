"""Tests for studio_lint. Run: python3 -m unittest discover -s plugins/capstone-studio/tests"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import studio_lint as sl  # noqa: E402

TODAY = dt.date(2026, 12, 8)


def rules_hit(text, settings=None, rules=None):
    settings = settings or sl.load_settings()
    return [f.rule for f in sl.check_text(text, "t.md", settings, set(rules or sl.ALL_RULES), today=TODAY)]


class Rules(unittest.TestCase):
    def setUp(self):
        os.environ["CAPSTONE_STUDIO_PRIVATE"] = "/nonexistent/private.json"

    def test_clean_text_passes(self):
        self.assertEqual(rules_hit("The Individual Written Argument is due Friday, April 30, 2027."), [])

    def test_dashes(self):
        self.assertEqual(rules_hit("one — two – three"), ["dash", "dash"])

    def test_hyphen_is_fine(self):
        self.assertEqual(rules_hit("end-of-course exam, 4,000-5,000 words"), [])

    def test_curly_quotes(self):
        self.assertEqual(rules_hit("“quoted” and it’s"), ["quotes"] * 3)

    def test_emoji(self):
        self.assertEqual(rules_hit("Great work \U0001F389"), ["emoji"])

    def test_abbreviations(self):
        self.assertEqual(rules_hit("Submit the IRR and the IWA, e.g. by Friday."), ["abbrev"] * 3)

    def test_abbreviation_inside_word_ignored(self):
        self.assertEqual(rules_hit("A PODCAST, a stirring speech, a new/old idea"), [])

    def test_code_is_skipped(self):
        self.assertEqual(rules_hit("Run `IRR — x`\n```\nIWA —\n```\n"), [])

    def test_off_on_range(self):
        text = "studio-lint: off\nquote — IRR\nstudio-lint: on\nIWA"
        self.assertEqual(rules_hit(text), ["abbrev"])

    def test_file_level_disable(self):
        self.assertEqual(rules_hit("studio-lint-disable: abbrev\nIRR and IWA"), [])

    def test_forbidden_term_with_allowed_context(self):
        settings = sl.load_settings()
        settings["forbidden_terms"] = [{"term": "Zed", "allowed_in": ["janezed@school.org"], "reason": "private surname"}]
        self.assertEqual(rules_hit("Write to janezed@school.org", settings), [])
        self.assertEqual(rules_hit("Jane Zed teaches", settings), ["forbidden"])

    def test_weekday_with_year(self):
        self.assertEqual(rules_hit("Tuesday, December 8, 2026"), [])
        self.assertEqual(rules_hit("Monday, December 8, 2026"), ["weekday"])

    def test_weekday_without_year_uses_school_year(self):
        # April 30, 2027 is a Friday; school year 2026-27 because today is December 2026
        self.assertEqual(rules_hit("Fri, Apr 30"), [])
        self.assertEqual(rules_hit("Thursday Apr. 30th"), ["weekday"])

    def test_iso_weekday(self):
        self.assertEqual(rules_hit("Monday 2027-05-10"), [])
        self.assertEqual(rules_hit("Tuesday 2027-05-10"), ["weekday"])

    def test_impossible_date(self):
        self.assertEqual(rules_hit("Monday, February 30, 2027"), ["weekday"])


class Titles(unittest.TestCase):
    def test_good_title(self):
        self.assertEqual(sl.check_title("Unit 3 Exit Tickets - 2026-12-08 - Smith J", sl.load_settings()), [])

    def test_bad_shape(self):
        self.assertTrue(sl.check_title("Exit tickets final v2", sl.load_settings()))

    def test_banned_prefix_and_author(self):
        settings = sl.load_settings()
        settings["title_author_tag"] = "Smith J"
        probs = sl.check_title("Claude notes - 2026-12-08 - Jones K", settings)
        self.assertEqual(len(probs), 2)


class Hook(unittest.TestCase):
    def run_hook(self, path):
        event = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(path)}})
        env = dict(os.environ, CAPSTONE_STUDIO_PRIVATE="/nonexistent/private.json")
        out = subprocess.run([sys.executable, str(SCRIPTS / "lint_hook.py")], input=event,
                             capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 0)
        return out.stdout.strip()

    def test_hook_blocks_with_findings(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "plan.md")
            f.write_text("Due Friday — bring the IRR")
            result = json.loads(self.run_hook(f))
            self.assertEqual(result["decision"], "block")
            self.assertIn("[dash]", result["reason"])
            self.assertIn("[abbrev]", result["reason"])

    def test_hook_silent_when_clean_or_code(self):
        with tempfile.TemporaryDirectory() as d:
            clean = Path(d, "plan.md")
            clean.write_text("Due Friday, April 30, 2027.")
            code = Path(d, "x.py")
            code.write_text("x = '—'")
            self.assertEqual(self.run_hook(clean), "")
            self.assertEqual(self.run_hook(code), "")


if __name__ == "__main__":
    unittest.main()
