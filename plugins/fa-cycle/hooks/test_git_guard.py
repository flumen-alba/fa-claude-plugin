"""Tests for git_guard.py. Run: python3 -m unittest discover -s plugins/fa-cycle/hooks"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import git_guard  # noqa: E402


def make_repo(branch):
    d = tempfile.mkdtemp(prefix="fa-guard-")
    subprocess.run(["git", "init", "-q", "-b", branch, d], check=True)
    return d


class Refused(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    def assertRefused(self, command, repo=None):
        self.assertIsNotNone(git_guard.check(command, repo or self.repo), command)

    def test_push_forms(self):
        for c in ["git push", "git push origin feat/x", "git push --force", "git push -f origin HEAD",
                  "git -C . push", "GIT_TRACE=1 git push", "git status && git push",
                  "echo hi; git push", "bash -c 'git push origin x'", "/usr/bin/git push",
                  "git.exe push", "git -c core.x=1 push"]:
            self.assertRefused(c)

    def test_destructive(self):
        for c in ["git reset --hard", "git reset --hard HEAD~1", "git clean -fd", "git clean -f",
                  "git checkout -f main", "git checkout -- src/a.py", "git checkout HEAD -- .",
                  "git switch --discard-changes x", "git restore src/a.py",
                  "git restore --staged --worktree a", "git branch -D old", "git rebase main",
                  "git stash drop", "git stash clear", "git commit --amend -m x",
                  "git update-ref -d refs/heads/x", "git reflog expire --all"]:
            self.assertRefused(c)

    def test_commit_on_main(self):
        main = make_repo("main")
        self.assertRefused("git commit -m x", main)
        self.assertRefused("git merge feat/x", main)
        self.assertRefused(f'git -C "{main}" commit -m x', self.repo)


class Allowed(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    def assertAllowed(self, command):
        self.assertIsNone(git_guard.check(command, self.repo), command)

    def test_run_plan_commands(self):
        for c in ["git status --porcelain", "git branch --show-current", "git add -N .",
                  "git diff -- . ':!plan.md'", "git add -A", 'git commit -m "feat(x): y (S1)"',
                  'git commit -m "chore(plan): block S2" -- plan.md plan.decisions.md',
                  'git stash push -u -m "fa-cycle: blocked S2"', "git switch -c feat/y",
                  "git checkout -b feat/y", "git restore --staged a.py", "git log --oneline -5",
                  'idx="$(git rev-parse --git-path fa-review-index)"; GIT_INDEX_FILE="$idx" git read-tree --empty '
                  '&& GIT_INDEX_FILE="$idx" git add -A && GIT_INDEX_FILE="$idx" git write-tree',
                  "python -m pytest -q", "echo 'git push is not run here'", "grep -r 'git push' docs",
                  "git branch -d merged", "git stash list"]:
            self.assertAllowed(c)


class HookProtocol(unittest.TestCase):
    def run_hook(self, payload):
        p = subprocess.run([sys.executable, os.path.join(HERE, "git_guard.py")],
                           input=json.dumps(payload), capture_output=True, text=True)
        return p.returncode, p.stderr

    def test_refuses_with_exit_2(self):
        code, err = self.run_hook({"tool_name": "Bash", "tool_input": {"command": "git push"},
                                   "cwd": make_repo("feat/x")})
        self.assertEqual(code, 2)
        self.assertIn("git push is refused", err)

    def test_allows_with_exit_0(self):
        code, err = self.run_hook({"tool_name": "Bash", "tool_input": {"command": "git status"}})
        self.assertEqual((code, err), (0, ""))

    def test_other_tools_and_bad_input_pass(self):
        self.assertEqual(self.run_hook({"tool_name": "Read", "tool_input": {}})[0], 0)
        p = subprocess.run([sys.executable, os.path.join(HERE, "git_guard.py")],
                           input="not json", capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
