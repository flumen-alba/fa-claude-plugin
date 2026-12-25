"""Tests for cleanup.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "cleanup.py")
sys.path.insert(0, HERE)
from cleanup import items, state, status  # noqa: E402

PLAN = """# Plan

- Status: In progress
- Verify: `true`

## Phase 1 — Core

{review}### [{m1}] S1. One

- Accept when: one.
- Notes:
  - refiner: READY 2026-12-24
  - minor: a.py:3 — a name could be clearer
  - concern: only run on Windows

### [{m2}] S2. Two

- Accept when: two.
- Notes:
  - minor: b.py:9 — a copied helper
{tail}"""

REVIEW = """- Phase review: 2026-12-24 aaa..bbb — 2 findings, added none
  - c.py:1 a small thing — minor
  - d.py:2 a bigger thing — rejected

"""


def plan(m1="x", m2="x", review=REVIEW, tail=""):
    return PLAN.format(m1=m1, m2=m2, review=review, tail=tail)


class ItemsTest(unittest.TestCase):
    def test_notes_and_review_minors_in_file_order(self):
        self.assertEqual(items(plan().splitlines()), [
            ("Phase 1", "minor", "c.py:1 a small thing"),
            ("S1", "minor", "a.py:3 — a name could be clearer"),
            ("S1", "concern", "only run on Windows"),
            ("S2", "minor", "b.py:9 — a copied helper"),
        ])

    def test_rejected_review_finding_is_not_open(self):
        texts = [t for _, _, t in items(plan().splitlines())]
        self.assertNotIn("d.py:2 a bigger thing", texts)


class StateTest(unittest.TestCase):
    def test_due_when_all_finished(self):
        self.assertEqual(state(plan())[1], "due")

    def test_not_yet_with_a_step_to_do(self):
        self.assertEqual(state(plan(m2=" "))[1], "not yet")

    def test_not_yet_with_a_step_in_progress(self):
        self.assertEqual(state(plan(m2="~"))[1], "not yet")

    def test_not_yet_while_phase_review_due(self):
        self.assertEqual(state(plan(review=""))[1], "not yet")

    def test_skipped_step_does_not_hold_it_back(self):
        self.assertEqual(state(plan(m1="!", m2=" "))[1], "due")

    def test_done_once_cleanup_line_exists(self):
        tail = "\n## Cleanup\n\n- Cleanup: 2026-12-24 — 4 open, fixing none\n"
        self.assertEqual(state(plan(tail=tail))[1], "done")

    def test_none_without_open_items(self):
        text = "\n".join(l for l in plan().splitlines() if "minor" not in l and "concern" not in l)
        self.assertEqual(state(text)[1], "none")

    def test_status_lines(self):
        rows = status(plan())
        self.assertEqual(rows[0], "ITEM 1: Phase 1 minor: c.py:1 a small thing")
        self.assertEqual(rows[-1], "CLEANUP: due")


class CliTest(unittest.TestCase):
    def test_status_and_bad_usage(self):
        d = tempfile.mkdtemp(prefix="fa-cleanup-")
        path = os.path.join(d, "plan.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(plan())
        r = subprocess.run([sys.executable, SCRIPT, path, "status"], capture_output=True)
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.decode("utf-8").rstrip().endswith("CLEANUP: due"))
        r = subprocess.run([sys.executable, SCRIPT, path], capture_output=True)
        self.assertEqual(r.returncode, 2)
        os.remove(path)
        os.rmdir(d)


if __name__ == "__main__":
    unittest.main()
