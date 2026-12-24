"""Tests for phase.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "phase.py")
sys.path.insert(0, HERE)
from phase import status  # noqa: E402

PLAN = """# Plan

- Status: In progress
- Verify: `true`

## Phase 1 — Core

{review}### [{m1}] S1. One

- Accept when: one.

### [{m2}] S2. Two

- Accept when: two.

## Phase 2 — More

### [{m3}] S3. Three

- Accept when: three.

### [{m4}] S4. Four

- Depends on: S3
- Accept when: four.

## Notes

- Phase review: not a phase line.
"""


def plan(m1=" ", m2=" ", m3=" ", m4=" ", review=""):
    return PLAN.format(m1=m1, m2=m2, m3=m3, m4=m4, review=review)


class StatusTest(unittest.TestCase):
    def test_open_phases(self):
        rows = status(plan(m1="x"))
        self.assertEqual(rows[0], "PHASE 1: Core — 1/2 done, open, not reviewed")
        self.assertEqual(rows[-1], "REVIEW: none")

    def test_finished_phase_needs_review(self):
        rows = status(plan(m1="x", m2="x"))
        self.assertEqual(rows[0], "PHASE 1: Core — 2/2 done, finished, not reviewed")
        self.assertEqual(rows[1], "PHASE 2: More — 0/2 done, open, not reviewed")
        self.assertEqual(rows[-1], "REVIEW: 1")

    def test_review_line_marks_reviewed(self):
        rows = status(plan(m1="x", m2="x", review="- Phase review: 2026-12-22 a..b — 0 findings, added none\n\n"))
        self.assertEqual(rows[0], "PHASE 1: Core — 2/2 done, finished, reviewed")
        self.assertEqual(rows[-1], "REVIEW: none")

    def test_blocked_and_skipped_count_as_finished(self):
        rows = status(plan(m1="x", m2="x", m3="!", review="- Phase review: x\n\n"))
        self.assertEqual(rows[1], "PHASE 2: More — 0/2 done, finished, not reviewed")
        self.assertEqual(rows[-1], "REVIEW: none")  # nothing done, nothing to review
        rows = status(plan(m1="x", m2="x", m3="x", m4="!", review="- Phase review: x\n\n"))
        self.assertEqual(rows[-1], "REVIEW: 2")

    def test_in_progress_is_open(self):
        self.assertEqual(status(plan(m1="x", m2="~"))[-1], "REVIEW: none")


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout


def run(cwd, *args):
    return subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8")


class DiffTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        git(self.d, "init", "-q")
        self.commit("plan.md", plan(), "docs: plan")
        self.commit("a.py", "a = 1\n", "feat(a): One (S1)", plan_text=plan(m1="x"))
        self.commit("b.py", "b = 2\n", "feat(b): Two (S2)", plan_text=plan(m1="x", m2="x"))
        self.commit("c.py", "c = 3\n", "feat(c): Three (S3)", plan_text=plan(m1="x", m2="x", m3="x"))

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, name, body, msg, plan_text=None, plan_name="plan"):
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as f:
            f.write(body)
        if plan_text:
            with open(os.path.join(self.d, plan_name + ".md"), "w", encoding="utf-8") as f:
                f.write(plan_text)
            with open(os.path.join(self.d, plan_name + ".decisions.md"), "a", encoding="utf-8") as f:
                f.write(msg + "\n")
        git(self.d, "add", "-A")
        git(self.d, "commit", "-qm", msg)

    def test_phase_diff_covers_its_commits_only(self):
        out = os.path.join(self.d, "p1.diff")
        r = run(self.d, "plan.md", "diff", "1", "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("STEPS: S1 S2", r.stdout)
        self.assertIn("2 files changed", r.stdout)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("+a = 1", text)
        self.assertIn("+b = 2", text)
        self.assertNotIn("c.py", text)
        self.assertNotIn("plan.md", text)
        self.assertNotIn("decisions", text)

    def test_second_plan_takes_only_its_own_commits(self):
        # other.md also has S1/S2 in its phase 1; its commits come after plan.md's.
        # It starts as a copy of plan.md, which git --follow reports as status C.
        self.commit("other.md", plan(), "docs: other plan")
        self.commit("x.py", "x = 1\n", "feat(x): One (S1)", plan_text=plan(m1="x"), plan_name="other")
        first = git(self.d, "rev-parse", "HEAD").strip()
        self.commit("y.py", "y = 2\n", "feat(y): Two (S2)", plan_text=plan(m1="x", m2="x"), plan_name="other")
        head = git(self.d, "rev-parse", "HEAD").strip()
        base = git(self.d, "rev-parse", first + "^").strip()
        out = os.path.join(self.d, "o1.diff")
        r = run(self.d, "other.md", "diff", "1", "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"RANGE: {base[:12]}..{head[:12]}", r.stdout)
        self.assertIn("STEPS: S1 S2", r.stdout)
        self.assertIn("2 files changed", r.stdout)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("+x = 1", text)
        self.assertIn("+y = 2", text)
        for name in ("a.py", "b.py", "c.py", "other.md", "other.decisions.md"):
            self.assertNotIn(name, text)
        # The first plan's phase 1 still ends at its own S2 commit.
        r = run(self.d, "plan.md", "diff", "1", "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("STEPS: S1 S2", r.stdout)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("+a = 1", text)
        self.assertNotIn("x.py", text)

    def test_renamed_plan_keeps_its_earlier_commits(self):
        git(self.d, "mv", "plan.md", "renamed.md")
        git(self.d, "mv", "plan.decisions.md", "renamed.decisions.md")
        git(self.d, "commit", "-qm", "docs: rename plan")
        out = os.path.join(self.d, "r1.diff")
        r = run(self.d, "renamed.md", "diff", "1", "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("STEPS: S1 S2", r.stdout)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("+a = 1", text)
        self.assertIn("+b = 2", text)
        for name in ("c.py", "plan.md", "decisions"):
            self.assertNotIn(name, text)

    def test_rename_alone_inside_a_phase_leaves_out_both_names(self):
        # The plan and its decisions file are renamed in commits of their own,
        # between the phase's two step commits.
        git(self.d, "mv", "plan.md", "renamed.md")
        git(self.d, "commit", "-qm", "docs: rename plan")
        git(self.d, "mv", "plan.decisions.md", "renamed.decisions.md")
        git(self.d, "commit", "-qm", "docs: rename decisions")
        self.commit("d.py", "d = 4\n", "feat(d): Four (S4)",
                    plan_text=plan(m1="x", m2="x", m3="x", m4="x"), plan_name="renamed")
        out = os.path.join(self.d, "r2.diff")
        r = run(self.d, "renamed.md", "diff", "2", "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("STEPS: S3 S4", r.stdout)
        self.assertIn("2 files changed", r.stdout)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("+c = 3", text)
        self.assertIn("+d = 4", text)
        for name in ("plan.md", "renamed.md", "decisions"):
            self.assertNotIn(name, text)

    def test_default_out_is_in_git_dir(self):
        r = run(self.d, "plan.md", "diff", "2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("STEPS: S3", r.stdout)
        path = r.stdout.split("DIFF: ", 1)[1].strip()
        self.assertTrue(os.path.isfile(os.path.join(self.d, path)))
        self.assertIn(os.path.join(".git", "fa-cycle", "phase-2.diff"), os.path.normpath(path))

    def test_errors(self):
        self.assertEqual(run(self.d, "plan.md", "diff", "9").returncode, 2)
        self.assertEqual(run(self.d, "plan.md", "diff").returncode, 2)
        self.assertEqual(run(self.d, "missing.md", "status").returncode, 2)
        with open(os.path.join(self.d, "plan.md"), "w", encoding="utf-8") as f:
            f.write(plan() + "\n## Phase 3 — Empty\n\n### [ ] S5. Five\n\n- Accept when: five.\n")
        r = run(self.d, "plan.md", "diff", "3")
        self.assertEqual(r.returncode, 2)
        self.assertIn("no commits", r.stdout)


if __name__ == "__main__":
    unittest.main()
