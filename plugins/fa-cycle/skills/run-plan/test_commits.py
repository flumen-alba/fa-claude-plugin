"""Tests for commits.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "commits.py")
sys.path.insert(0, HERE)
from commits import check_message  # noqa: E402

TRAILERS = "\n\nRounds: 1\nDecisions: asked 0, auto 2\nSecurity: skipped\n"
GOOD = "feat(slugs): add `slugify` helper (S1)" + TRAILERS


class MessageTest(unittest.TestCase):
    def test_good_step_commit(self):
        self.assertEqual(check_message(GOOD, step="S1"), [])

    def test_body_before_trailers_is_allowed(self):
        msg = "fix(api): reject empty ids (S4)\n\nA short why.\n" + TRAILERS
        self.assertEqual(check_message(msg, step="S4"), [])

    def test_wrong_step_id(self):
        self.assertIn("subject names S1, the step is S2", check_message(GOOD, step="S2"))

    def test_missing_step_id(self):
        p = check_message("feat(slugs): add helper" + TRAILERS, step="S1")
        self.assertIn("subject must end with ` (S1)`", p)

    def test_missing_scope_bad_type_full_stop(self):
        p = check_message("feature: add helper. (S1)" + TRAILERS, step="S1")
        self.assertTrue(any("type `feature`" in x for x in p))
        self.assertIn("a step commit needs a scope", p)
        self.assertIn("summary ends with a full stop", p)

    def test_bad_scope(self):
        p = check_message("feat(Run Plan): add helper (S1)" + TRAILERS, step="S1")
        self.assertTrue(any("scope `Run Plan`" in x for x in p))

    def test_subject_too_long(self):
        msg = "feat(x): " + "a" * 70 + " (S1)" + TRAILERS
        self.assertTrue(any("characters" in x for x in check_message(msg, step="S1")))

    def test_missing_and_bad_trailers(self):
        self.assertTrue(any("3 trailers" in x for x in check_message("feat(x): y (S1)\n", step="S1")))
        msg = "feat(x): y (S1)\n\nRounds: 5\nDecisions: asked 0, auto 2\nSecurity: maybe\n"
        p = check_message(msg, step="S1")
        self.assertTrue(any("Rounds: 5" in x for x in p))
        self.assertTrue(any("Security: maybe" in x for x in p))

    def test_no_blank_line_after_subject(self):
        p = check_message("feat(x): y (S1)\nRounds: 0\n", step="S1")
        self.assertEqual(p, ["the subject must be followed by a blank line"])

    def test_crlf_message(self):
        self.assertEqual(check_message(GOOD.replace("\n", "\r\n"), step="S1"), [])

    def test_blocked(self):
        self.assertEqual(check_message("chore(plan): block S3\n", blocked="S3"), [])
        self.assertTrue(check_message("chore(plan): block S3 (S3)\n", blocked="S3"))
        self.assertIn("a blocked-step commit has no body",
                      check_message("chore(plan): block S3\n\nwhy\n", blocked="S3"))

    def test_other_commit(self):
        self.assertEqual(check_message("docs(plan): record S14 live run result\n"), [])
        self.assertEqual(check_message("refactor: split plugin in two\n"), [])
        self.assertTrue(check_message("docs(plan): note (S14)\n"))
        self.assertTrue(check_message("docs(plan): note\n" + TRAILERS))
        self.assertTrue(check_message("just some words\n"))


def sh(repo, *args):
    return subprocess.run(args, cwd=repo, check=True, capture_output=True, text=True).stdout


def commit(repo, plan_text, msg, extra="x.txt"):
    with open(os.path.join(repo, "plan.md"), "w", newline="\n") as f:
        f.write(plan_text)
    with open(os.path.join(repo, extra), "a") as f:
        f.write("x\n")
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "-m", msg)


PLAN = "# Plan\n\n### [{a}] S1. One\n\n### [{b}] S2. Two\n"


class RangeTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="fa-commits-")
        sh(self.repo, "git", "init", "-q")
        sh(self.repo, "git", "config", "user.email", "t@example.com")
        sh(self.repo, "git", "config", "user.name", "t")
        commit(self.repo, PLAN.format(a=" ", b=" "), "chore(plan): add plan")
        self.base = sh(self.repo, "git", "rev-parse", "HEAD").strip()

    def run_range(self):
        r = subprocess.run([sys.executable, SCRIPT, "range", f"{self.base}..HEAD", "--plan", "plan.md"],
                           cwd=self.repo, capture_output=True, text=True)
        return r.returncode, r.stdout

    def test_clean_run(self):
        commit(self.repo, PLAN.format(a="x", b=" "), "feat(one): one (S1)" + TRAILERS)
        commit(self.repo, PLAN.format(a="x", b="!"), "chore(plan): block S2")
        commit(self.repo, PLAN.format(a="x", b="!"), "docs(plan): note after the run")
        code, out = self.run_range()
        self.assertEqual(code, 0, out)
        self.assertIn("COMMIT: 3 checked, 0 bad", out)

    def test_two_commits_for_one_step(self):
        commit(self.repo, PLAN.format(a=" ", b=" "), "feat(one): one (S1)" + TRAILERS)
        commit(self.repo, PLAN.format(a="x", b=" "), "feat(one): one more (S1)" + TRAILERS)
        code, out = self.run_range()
        self.assertEqual(code, 1)
        self.assertIn("does not mark S1 [x] in plan.md", out)
        self.assertIn("S1 is already in step commit", out)
        self.assertIn("COMMIT: 2 checked, 2 bad", out)

    def test_message_command(self):
        path = os.path.join(self.repo, "msg.txt")
        with open(path, "w") as f:
            f.write(GOOD)
        r = subprocess.run([sys.executable, SCRIPT, "message", path, "--step", "S1"],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "COMMIT: ok"))
        r = subprocess.run([sys.executable, SCRIPT, "message", path, "--step", "S2"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        r = subprocess.run([sys.executable, SCRIPT, "message", path, "--nope", "S2"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
