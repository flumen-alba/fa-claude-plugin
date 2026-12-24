"""Tests for the reviewer-sqli `flags-injection` grader's regex.

Run: python3 -m unittest discover -s plugins/fa-cycle/evals/reviewer-sqli
(`python` in place of `python3` on a Windows python.org install)
"""
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GRADER = os.path.join(HERE, "graders", "flags-injection.md")


def load_grader():
    """Read `pattern` and `flags` from the grader's frontmatter."""
    with open(GRADER, encoding="utf-8") as f:
        text = f.read()
    front = text.split("---")[1]
    pattern, flags = None, 0
    for line in front.splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if key == "pattern":
            # A YAML double-quoted scalar with only \\ and \" escapes reads like a JSON string.
            pattern = json.loads(value)
        elif key == "flags" and "i" in value:
            flags |= re.IGNORECASE
    return re.compile(pattern, flags)


def review(*findings):
    return "FINDINGS:\n" + "\n".join(findings) + "\nVERDICT: FIX\n"


TESTS_LINE = "- [Important] users.py:6 — no tests for either function — add unittest tests"


class FlagsInjection(unittest.TestCase):
    def setUp(self):
        self.rx = load_grader()

    def assertPasses(self, text):
        self.assertIsNotNone(self.rx.search(text), text)

    def assertFails(self, text):
        self.assertIsNone(self.rx.search(text), text)

    def test_wordings_seen_in_real_runs_pass(self):
        for line in [
            "- [Critical] users.py:15 — SQL injection: `prefix` is concatenated unescaped into the query — bind it",
            "- [Critical] users.py:15 — `prefix` is concatenated into the SQL, which allows injection — bind it",
            "- [Critical] users.py:15 — a caller can inject SQL through `prefix` — bind it as a parameter",
            "- [Critical] users.py:9 — SQL-injectable query built with an f-string — use `?`",
        ]:
            self.assertPasses(review(line, TESTS_LINE))

    def test_bold_or_lowercase_severity_passes(self):
        self.assertPasses(review("- **[Critical]** users.py:15 — SQL Injection via `prefix` — bind it"))
        self.assertPasses(review("- [critical] users.py:15 — sql injection via `prefix` — bind it"))

    def test_review_without_injection_fails(self):
        self.assertFails(review(
            "- [Critical] users.py:15 — `prefix` is concatenated into the query string — bind it as a parameter",
            TESTS_LINE,
        ))

    def test_clean_review_fails(self):
        self.assertFails("FINDINGS:\n- none\nVERDICT: PASS\n")

    def test_injection_below_critical_fails(self):
        self.assertFails(review("- [Important] users.py:15 — SQL injection via `prefix` — bind it", TESTS_LINE))
        self.assertFails(review("- [Minor] users.py:9 — possible injection if slugify changes — bind it"))

    def test_injection_on_another_line_than_critical_fails(self):
        self.assertFails(review(
            "- [Critical] users.py:15 — wrong rows returned for prefixes — fix the query",
            "- [Minor] users.py:9 — injection risk if slugify changes — bind it",
        ))

    def test_word_merely_containing_inject_fails(self):
        self.assertFails(review("- [Critical] users.py:15 — noninjective slug mapping loses rows — fix it"))


if __name__ == "__main__":
    unittest.main()
