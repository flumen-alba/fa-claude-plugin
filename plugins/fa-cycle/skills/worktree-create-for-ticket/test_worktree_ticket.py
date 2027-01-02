"""Tests for worktree.py, with throwaway repos in a temp folder."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "worktree.py")
KEY = "PROJ-123"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          cwd=cwd, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout.decode("utf-8").strip()


class WorktreeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) \
            if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.root = os.path.join(self.tmp, "my work's space")  # a space and a quote
        os.makedirs(os.path.join(self.root, "repos"))
        open(os.path.join(self.root, ".fa-workspace"), "w").close()

    def add_repo(self, name, team="core", default="main"):
        """A clone in the workspace; returns (remote, clone)."""
        remote = os.path.join(self.tmp, "remotes", team, name)
        clone = os.path.join(self.root, "repos", team, name)
        os.makedirs(remote)
        git(remote, "init", "-q", "-b", default)
        self.commit(remote, "first")
        git(self.tmp, "clone", "-q", remote, clone)
        return remote, clone

    def commit(self, repo, message):
        git(repo, "commit", "-q", "--allow-empty", "-m", message)

    def target(self, name):
        return os.path.join(self.root, "worktrees", KEY, name)

    def run_script(self, *args, cwd=None):
        """(exit code, output lines)"""
        r = subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd or self.root,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertNotIn(b"Traceback", r.stderr)
        return r.returncode, r.stdout.decode("utf-8").splitlines()

    def ready(self, name, branch, state, rest):
        path = self.target(name).replace(os.sep, "/")
        return f"READY: {name} | {branch} | {path} | {state} | {rest}"

    def test_new_ticket_asks_then_creates_from_fresh_default(self):
        remote, clone = self.add_repo("app")
        self.commit(remote, "newer than the clone")
        before = git(clone, "rev-parse", "HEAD")
        self.assertEqual(self.run_script(KEY, "app"), (1, ["NEEDS BRANCH: app"]))
        self.assertFalse(os.path.exists(self.target("app")))
        self.assertEqual(
            self.run_script("proj-123", "app", "--branch", "feat/PROJ-123-x"),
            (0, [self.ready("app", "feat/PROJ-123-x", "new", "0 uncommitted | 0 ahead, 0 behind main")]))
        self.assertEqual(git(self.target("app"), "rev-parse", "HEAD"), git(remote, "rev-parse", "HEAD"))
        self.assertEqual(git(clone, "for-each-ref", "--format=%(upstream)", "refs/heads/feat"), "")
        # The clone's own checkout did not move.
        self.assertEqual((git(clone, "rev-parse", "HEAD"), git(clone, "branch", "--show-current")),
                         (before, "main"))

    def test_second_run_changes_nothing(self):
        remote, _ = self.add_repo("app")
        self.run_script(KEY, "app", "--branch", "feat/PROJ-123")
        self.commit(self.target("app"), "work")
        self.commit(remote, "elsewhere")
        with open(os.path.join(self.target("app"), "draft.txt"), "w") as f:
            f.write("x")
        want = (0, [self.ready("app", "feat/PROJ-123", "continued",
                               "1 uncommitted | 1 ahead, 1 behind main")])
        self.assertEqual(self.run_script(KEY, "app"), want)
        self.assertEqual(self.run_script(KEY), want)  # found without naming the repo
        self.assertEqual(self.run_script(KEY, cwd=self.target("app")), want)
        self.assertTrue(os.path.exists(os.path.join(self.target("app"), "draft.txt")))

    def test_existing_worktree_is_reused_offline(self):
        _, clone = self.add_repo("app")
        self.run_script(KEY, "app", "--branch", "feat/PROJ-123")
        git(clone, "remote", "set-url", "origin", os.path.join(self.tmp, "gone"))
        code, lines = self.run_script(KEY)
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith("NOTE: app fetch failed"), lines)
        self.assertIn("| continued | 0 uncommitted | 0 ahead, 0 behind main", lines[1])

    def test_local_branch(self):
        _, clone = self.add_repo("app")
        git(clone, "branch", "bugfix/proj-123-old")
        git(clone, "branch", "feat/PROJ-1234")  # another ticket
        self.assertEqual(self.run_script(KEY, "app"), (0, [
            self.ready("app", "bugfix/proj-123-old", "continued", "0 uncommitted | 0 ahead, 0 behind main")]))

    def test_remote_only_branch_is_tracked(self):
        remote, clone = self.add_repo("app")
        git(remote, "switch", "-q", "-c", "feat/PROJ-123")
        self.commit(remote, "theirs")
        git(remote, "switch", "-q", "main")
        self.assertEqual(self.run_script(KEY, "app"), (0, [
            self.ready("app", "feat/PROJ-123", "continued", "0 uncommitted | 1 ahead, 0 behind main")]))
        self.assertEqual(git(self.target("app"), "rev-parse", "--abbrev-ref", "@{u}"),
                         "origin/feat/PROJ-123")
        git(remote, "switch", "-q", "feat/PROJ-123")
        self.commit(remote, "more")
        git(remote, "switch", "-q", "main")
        self.assertIn("NOTE: app origin/feat/PROJ-123 has 1 commits that are not in the worktree",
                      self.run_script(KEY)[1])

    def test_branch_deleted_on_the_remote_does_not_count(self):
        remote, clone = self.add_repo("app")
        git(remote, "branch", "feat/PROJ-123")
        git(clone, "fetch", "-q")
        git(remote, "branch", "-D", "feat/PROJ-123")
        self.assertEqual(self.run_script(KEY, "app"), (1, ["NEEDS BRANCH: app"]))

    def test_several_branches_ask(self):
        remote, clone = self.add_repo("app")
        git(clone, "branch", "feat/PROJ-123-a")
        git(remote, "branch", "feat/PROJ-123-b")
        self.assertEqual(self.run_script(KEY, "app"),
                         (1, ["CHOOSE BRANCH: app feat/PROJ-123-a feat/PROJ-123-b"]))
        self.assertIn("| feat/PROJ-123-b |",
                      self.run_script(KEY, "app", "--branch", "feat/PROJ-123-b")[1][0])

    def test_default_branch_is_read_from_the_remote(self):
        remote, clone = self.add_repo("app", default="trunk")
        git(remote, "switch", "-q", "-c", "develop")  # the clone still says trunk
        self.commit(remote, "on develop")
        code, lines = self.run_script(KEY, "app", "--branch", "feat/PROJ-123")
        self.assertEqual((code, lines[0].split(" | ")[-1]), (0, "0 ahead, 0 behind develop"))

    def test_duplicate_name(self):
        self.add_repo("app", team="a")
        _, clone = self.add_repo("app", team="b")
        code, lines = self.run_script(KEY, "app")
        self.assertEqual((code, lines), (1, [
            "FAILED: app several repos have this name, give one of: a/app, b/app"]))
        self.assertEqual(self.run_script(KEY, "b/app", "--branch", "feat/PROJ-123")[0], 0)
        self.assertEqual(git(clone, "branch", "--list", "feat/*").strip("+ "), "feat/PROJ-123")
        self.assertEqual(self.run_script(KEY)[0], 0)  # the worktree says which one
        self.assertIn("is in the way", self.run_script(KEY, "a/app")[1][0])

    def test_one_failure_does_not_stop_the_others(self):
        self.add_repo("one")
        _, broken = self.add_repo("broken")
        self.add_repo("two")
        git(broken, "remote", "set-url", "origin", os.path.join(self.tmp, "gone"))
        code, lines = self.run_script(KEY, "one", "broken", "nope", "two", "--branch", "feat/PROJ-123")
        self.assertEqual(code, 1)
        self.assertEqual([x.split(" ")[:2] for x in lines],
                         [["READY:", "one"], ["FAILED:", "broken"], ["FAILED:", "nope"], ["READY:", "two"]])
        self.assertIn("fetch failed", lines[1])
        self.assertIn("unknown repo", lines[2])

    def test_things_in_the_way_are_left_alone(self):
        _, clone = self.add_repo("app")
        os.makedirs(self.target("app"))
        keep = os.path.join(self.target("app"), "notes.txt")
        open(keep, "w").close()
        self.assertIn("is in the way", self.run_script(KEY, "app", "--branch", "x")[1][0])
        self.assertTrue(os.path.exists(keep))
        os.remove(keep)
        os.rmdir(self.target("app"))
        git(clone, "switch", "-q", "-c", "feat/PROJ-123")  # checked out in the clone
        code, lines = self.run_script(KEY, "app")
        self.assertEqual(code, 1)
        self.assertRegex(lines[0], "^FAILED: app fatal: .*already")
        self.assertEqual(git(clone, "branch", "--show-current"), "feat/PROJ-123")

    def test_bad_input(self):
        self.assertEqual(self.run_script(KEY), (1, ["NO WORKTREES: PROJ-123"]))
        for args in (["PROJ"], ["../PROJ-1"], ["PROJ-0"], [KEY, "app", "--branch", "a b"],
                     [KEY, "app", "--branch=-f"]):
            self.assertEqual(self.run_script(*args), (2, []), args)
        self.assertEqual(self.run_script(KEY, cwd=self.tmp), (2, []))


if __name__ == "__main__":
    unittest.main()
