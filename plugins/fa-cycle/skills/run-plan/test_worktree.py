"""Tests of the run-plan scripts and the verify gate in a real git worktree, where `.git` is a file.

Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "hooks"))
from headless import block_step, ensure_excluded, pause_path, stash_name  # noqa: E402
from shared import git  # noqa: E402
from verify_gate import PLAN_MARK, find_plan  # noqa: E402

PLAN = """# Plan

- Status: In progress
- Verify: `true`

## Phase 1 — Core

### [ ] S1. One

- Accept when: one.

### [ ] S2. Two

- Accept when: two.
"""


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def status(cwd):
    return git("status", "--porcelain", cwd=cwd)


class WorktreeTest(unittest.TestCase):
    def setUp(self):
        # TemporaryDirectory also removes git's read-only files on Windows,
        # and raises if something stays behind.
        tmp = tempfile.TemporaryDirectory(prefix="fa-worktree-")
        self.addCleanup(tmp.cleanup)
        d = os.path.realpath(tmp.name)
        self.main = os.path.join(d, "main")
        self.tree = os.path.join(d, "tree")
        os.makedirs(os.path.join(self.main, "docs"))
        git("init", "-q", "-b", "main", cwd=self.main)
        # In the repo's config, which the worktree shares: block_step runs git itself.
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                           ("core.autocrlf", "false"), ("commit.gpgsign", "false")):
            git("config", key, value, cwd=self.main)
        write(os.path.join(self.main, "docs", "plan.md"), PLAN)
        write(os.path.join(self.main, "app.py"), "app = 0\n")
        git("add", "-A", cwd=self.main)
        git("commit", "-qm", "docs: plan", cwd=self.main)
        git("worktree", "add", "-q", "-b", "feat/x", self.tree, cwd=self.main)
        self.assertTrue(os.path.isfile(os.path.join(self.tree, ".git")))
        self.plan = os.path.join(self.tree, "docs", "plan.md")
        self.git_dir = git("rev-parse", "--absolute-git-dir", cwd=self.tree).strip()
        self.assert_same_path(os.path.dirname(self.git_dir),
                              os.path.join(self.main, ".git", "worktrees"))

    def assert_same_path(self, a, b):
        self.assertEqual(os.path.normcase(os.path.realpath(a)), os.path.normcase(os.path.realpath(b)))

    def run_script(self, name, *args):
        """The path the script prints on its last line (`BRIEF: <path>`, `DIFF: <path>`)."""
        r = subprocess.run([sys.executable, os.path.join(HERE, name), *args], cwd=self.tree,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return os.path.join(self.tree, r.stdout.splitlines()[-1].partition(": ")[2])

    def test_brief_goes_to_the_worktrees_git_folder(self):
        out = self.run_script("brief.py", "docs/plan.md", "S1")
        self.assert_same_path(out, os.path.join(self.git_dir, "fa-cycle", "S1-brief.md"))
        self.assertIn("### [ ] S1. One", read(out))
        self.assertEqual(status(self.tree), "")
        self.assertEqual(status(self.main), "")

    def test_phase_diff_goes_to_the_worktrees_git_folder(self):
        write(os.path.join(self.tree, "one.py"), "one = 1\n")
        write(self.plan, PLAN.replace("[ ] S1.", "[x] S1."))
        git("add", "-A", cwd=self.tree)
        git("commit", "-qm", "feat(one): One (S1)", cwd=self.tree)
        out = self.run_script("phase.py", "docs/plan.md", "diff", "1")
        self.assert_same_path(out, os.path.join(self.git_dir, "fa-cycle", "phase-1.diff"))
        text = read(out)
        self.assertIn("+++ b/one.py", text)
        self.assertIn("+one = 1", text)

    def test_pause_file_is_excluded_through_the_shared_file(self):
        exclude = os.path.join(self.main, ".git", "info", "exclude")
        before = read(exclude) if os.path.exists(exclude) else ""
        pause = pause_path(self.plan)
        write(pause, "## Q1.\n")
        self.assertIn("plan.pause.md", status(self.tree))
        ensure_excluded(self.tree, pause)
        self.assertEqual(read(exclude), before + "/docs/plan.pause.md\n")
        self.assertEqual(status(self.tree), "")

    def test_block_step_leaves_the_main_clone_alone(self):
        old = git("rev-parse", "main", cwd=self.main)
        edited = os.path.join(self.main, "app.py")
        write(edited, "app = 'main clone edit'\n")
        write(os.path.join(self.tree, "app.py"), "app = 'step edit'\n")
        write(os.path.join(self.tree, "new.py"), "new = 1\n")

        self.assertIsNone(block_step(self.tree, self.plan, "S1", "no progress"))

        self.assertEqual(git("log", "--format=%s", "main..feat/x", cwd=self.main),
                         "chore(plan): block S1\n")
        self.assertIn("### [!] S1.", git("show", "feat/x:docs/plan.md", cwd=self.main))
        self.assertEqual(git("rev-parse", "main", cwd=self.main), old)
        self.assertEqual(status(self.tree), "")
        self.assertEqual(git("stash", "list", "--format=%gs", cwd=self.tree),
                         f"On feat/x: {stash_name(self.plan, 'S1')}\n")
        self.assertEqual(status(self.main), " M app.py\n")
        self.assertEqual(read(edited), "app = 'main clone edit'\n")

    def test_verify_gate_finds_the_plan_not_the_brief(self):
        brief = os.path.abspath(self.run_script("brief.py", "docs/plan.md", "S1"))
        self.assertRegex(read(brief), PLAN_MARK)  # only its place tells it from a plan
        found = find_plan(f"Brief: {brief}\nPlan: docs/plan.md\nStep: S1\n", self.tree)
        self.assertIsNotNone(found)
        self.assert_same_path(found, self.plan)


if __name__ == "__main__":
    unittest.main()
