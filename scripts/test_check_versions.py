"""Tests for check_versions.py. Run: python3 -m unittest discover -s scripts"""
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_versions.py")


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   cwd=cwd, check=True, capture_output=True)


def write(cwd, rel, text):
    path = os.path.join(cwd, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def manifest(version):
    return '{"name": "p", "version": "%s"}\n' % version


class CheckVersions(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="fa-ver-")
        git(self.d, "init", "-q", "-b", "main")
        write(self.d, "plugins/p/.claude-plugin/plugin.json", manifest("0.1.9"))
        write(self.d, "plugins/p/a.py", "a = 1\n")
        git(self.d, "add", "-A")
        git(self.d, "commit", "-qm", "init")
        git(self.d, "checkout", "-qb", "feat")

    def run_check(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], cwd=self.d,
                              capture_output=True, text=True, encoding="utf-8")

    def test_unchanged_plugin_passes(self):
        r = self.run_check()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("unchanged", r.stdout)

    def test_change_without_bump_fails(self):
        write(self.d, "plugins/p/a.py", "a = 2\n")
        r = self.run_check()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAIL: plugins/p", r.stdout)

    def test_new_untracked_file_counts(self):
        write(self.d, "plugins/p/b.py", "b = 1\n")
        self.assertEqual(self.run_check().returncode, 1)

    def test_bump_passes_and_compares_numbers(self):
        write(self.d, "plugins/p/a.py", "a = 2\n")
        write(self.d, "plugins/p/.claude-plugin/plugin.json", manifest("0.1.10"))
        r = self.run_check()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("0.1.9 -> 0.1.10", r.stdout)

    def test_eval_results_are_ignored(self):
        write(self.d, "plugins/p/evals/results/run.json", "{}\n")
        self.assertEqual(self.run_check().returncode, 0)

    def test_no_base_skips(self):
        r = self.run_check("--base", "nope")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("SKIP", r.stdout)


if __name__ == "__main__":
    unittest.main()
