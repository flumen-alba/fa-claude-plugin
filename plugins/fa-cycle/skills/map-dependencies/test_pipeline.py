"""Tests for locate.py and depmap.py together, run in the order SKILL.md gives.
Run: python3 -m unittest discover -s plugins/fa-cycle/skills/map-dependencies"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout.decode().strip()


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fa-pipeline-")
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(os.path.realpath(tmp.name), "work space")
        os.mkdir(self.root)
        with open(os.path.join(self.root, ".fa-workspace"), "w", encoding="utf-8"):
            pass
        self.make_repo("platform", "orders-api")
        self.make_repo("product-A", "billing-mfe")

    def make_repo(self, project, name):
        path = os.path.join(self.root, "repos", project, name)
        os.makedirs(path)
        git("-C", path, "init", "-q", "-b", "main")
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                           ("commit.gpgsign", "false")):
            git("-C", path, "config", key, value)
        # The message differs per repo, so that the two commits have different hashes.
        git("-C", path, "commit", "-q", "--allow-empty", "-m", name)

    def run_script(self, script, *args, stdin=b""):
        done = subprocess.run([sys.executable, os.path.join(HERE, script), *args],
                              input=stdin, capture_output=True, cwd=self.root)
        self.assertEqual(done.returncode, 0, (done.stdout, done.stderr))
        return done.stdout.decode("utf-8").splitlines()

    def test_locate_stale_merge_build_stale(self):
        located = [line.partition(": ") for line in self.run_script("locate.py")]
        maps = [value for key, _, value in located if key == "MAP"]
        repos = [value for key, _, value in located if key == "REPO"]
        self.assertEqual((len(maps), len(repos)), (1, 2), located)
        map_dir = maps[0]
        self.assertIn(" ", map_dir)
        stale = ("depmap.py", "stale", "--map", map_dir, "--repo", *repos)

        self.assertEqual(self.run_script(*stale), ["STALE: billing-mfe never scanned",
                                                   "STALE: orders-api never scanned"])

        surface = {"kind": "event", "name": "order.updated", "file": "src/a.ts", "line": 3}
        for repo in repos:
            name, _, path = repo.partition("=")
            side = "produces" if name == "orders-api" else "consumes"
            facts = {"repo": name, "commit": git("-C", path, "rev-parse", "HEAD"),
                     "scanned": datetime.date.today().isoformat(),
                     "produces": [], "consumes": [], side: [surface]}
            merged = self.run_script("depmap.py", "merge", "--map", map_dir,
                                     stdin=json.dumps(facts).encode("utf-8"))
            self.assertEqual(merged[0], f"MERGED: {name} — 1 found, 1 new, 0 not seen")

        self.assertEqual(self.run_script("depmap.py", "build", "--map", map_dir),
                         ["MAP: 2 repos, 1 surfaces, 1 shared"])
        self.assertTrue(os.path.isfile(os.path.join(map_dir, "dependency-map.json")))

        self.assertEqual(self.run_script(*stale), ["FRESH: billing-mfe", "FRESH: orders-api"])


if __name__ == "__main__":
    unittest.main()
