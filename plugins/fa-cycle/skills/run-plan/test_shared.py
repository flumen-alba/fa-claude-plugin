"""Tests for shared.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shared  # noqa: E402


class Patterns(unittest.TestCase):
    def test_step_commit(self):
        self.assertEqual(shared.STEP_COMMIT.search("fix(x): Do it (S12)")[1], "S12")
        self.assertIsNone(shared.STEP_COMMIT.search("fix(x): Do it (S12) later"))

    def test_block_commit(self):
        self.assertEqual(shared.BLOCK_COMMIT.match("chore(plan): block S3")[1], "S3")
        self.assertIsNone(shared.BLOCK_COMMIT.match("chore(plan): block S3 now"))

    def test_phase_commit(self):
        self.assertEqual(shared.PHASE_COMMIT.match("docs(plan): phase 2 review")[1], "2")
        self.assertIsNone(shared.PHASE_COMMIT.match("docs(plan): phase two review"))


class Take(unittest.TestCase):
    def test_absent(self):
        args = ["a"]
        self.assertEqual(shared.take(args, "--out"), (None, True))
        self.assertEqual(args, ["a"])

    def test_present_is_removed(self):
        args = ["a", "--out", "f", "b"]
        self.assertEqual(shared.take(args, "--out"), ("f", True))
        self.assertEqual(args, ["a", "b"])

    def test_missing_value(self):
        args = ["a", "--out"]
        self.assertEqual(shared.take(args, "--out"), (None, False))


class Git(unittest.TestCase):
    def setUp(self):
        self.repo = os.path.realpath(tempfile.mkdtemp(prefix="fa-shared-"))
        subprocess.run(["git", "init", "-q", self.repo], check=True)

    def test_cwd_and_check(self):
        top = shared.git("rev-parse", "--show-toplevel", cwd=self.repo).strip()
        self.assertEqual(os.path.normcase(os.path.realpath(top)), os.path.normcase(self.repo))
        with self.assertRaises(subprocess.CalledProcessError):
            shared.git("rev-parse", "--verify", "nope^{commit}", cwd=self.repo)
        self.assertEqual(shared.git("rev-parse", "--verify", "-q", "nope", cwd=self.repo, check=False), "")

    def test_try_git_returns_none_on_failure(self):
        self.assertIsNone(shared.try_git("rev-parse", "--verify", "nope^{commit}", cwd=self.repo))
        self.assertIsNotNone(shared.try_git("rev-parse", "--git-dir", cwd=self.repo))


if __name__ == "__main__":
    unittest.main()
