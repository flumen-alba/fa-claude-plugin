"""Tests for the four scripts together, run in the order SKILL.md gives.
Run: python3 -m unittest discover -s plugins/fa-cycle/skills/setup-workspace

The name is not test_pipeline.py: map-dependencies, which the scripts put first in
sys.path, has a file with that name, and unittest would load that one.

Each script reads the file that the one before it wrote. az and gh are replaced, and
the git settings put a temporary folder in place of the URLs, so nothing uses the network.
"""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import discover  # noqa: E402
import legacy  # noqa: E402
import repolist  # noqa: E402
import scaffold  # noqa: E402
from locate import locate  # noqa: E402
from test_discover import BIN, FakeServices, ado_repo, gh_repo, project  # noqa: E402
from test_scaffold import Case, git  # noqa: E402

ADO_BASE = "https://dev.azure.com/contoso/P/_git/"


class Pipeline(Case):
    def setUp(self):
        super().setUp()  # has the settings for the GitHub owner acme
        git(self.temp, "config", "--file", self.config, "--add",
            f"url.{self.remotes.replace(os.sep, '/')}/.insteadOf", ADO_BASE)
        # If a URL is not replaced, git fails instead of using the network.
        protocol = mock.patch.dict(os.environ, {"GIT_ALLOW_PROTOCOL": "file"})
        protocol.start()
        self.addCleanup(protocol.stop)

        self.services = FakeServices(
            {"contoso": [(project(1, "P"), [ado_repo("contoso", "orders"),
                                            ado_repo("contoso", "orders-old", isDisabled=True)])]},
            {"acme": [gh_repo("acme", "web"), gh_repo("acme", "web-old", isArchived=True)]})
        # The archived repos can be cloned too, so only the list keeps them out.
        for name in ("orders", "orders-old", "web", "web-old"):
            self.remote(name)
        # Other URL forms than the discovered ones, which are https.
        self.old = os.path.join(self.temp, "old")
        self.legacy_repo("repos", "Team Red", "orders",
                         origin="git@ssh.dev.azure.com:v3/contoso/P/orders")
        self.legacy_repo("blue", "web", origin="git@github.com:acme/web.git")
        self.legacy_repo("blue", "web-old", origin="git@github.com:acme/web-old.git")

        self.discovered = self.path(".fa-setup", "discovered.json")
        self.legacy = self.path(".fa-setup", "legacy.json")
        self.list = self.path("repos.csv")
        os.mkdir(self.path(".fa-setup"))

    def legacy_repo(self, *parts, origin):
        """A repo with one commit, which is on the remote."""
        path = os.path.join(self.old, *parts)
        os.makedirs(path)
        git(path, "init", "-q")
        git(path, "remote", "add", "origin", origin)
        git(path, "commit", "-q", "--allow-empty", "-m", "first")
        git(path, "update-ref", "refs/remotes/origin/main", "HEAD")

    def run_script(self, script, *argv):
        """The output lines; the script must succeed."""
        out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = script.main(list(argv))
            except SystemExit as e:
                code = e.code
        lines = out.buffer.getvalue().decode("utf-8").splitlines()
        self.assertEqual((code, err.getvalue()), (0, ""), lines)
        return lines

    def run_all(self):
        """Runs all the scripts; the sorted output lines of scaffold.py."""
        # Only here: the other scripts look up the real git.
        with mock.patch.object(discover, "run_program", self.services), \
                mock.patch.object(discover.shutil, "which", lambda name: os.path.join(BIN, name)):
            lines = self.run_script(discover, "--out", self.discovered, "--ado", "contoso",
                                    "--gh", "acme")
        self.assertEqual(lines, ["SOURCE: ado:contoso 2 repos", "SOURCE: gh:acme 2 repos"])
        self.assertEqual(self.run_script(legacy, self.old, "--out", self.legacy),
                         ["LEGACY: 3 repos"])
        self.assertEqual(self.run_script(repolist, "build", "--discovered", self.discovered,
                                         "--legacy", self.legacy, "--out", self.list),
                         ["ROWS: 4", "NO OWNER: 0", "CONFLICTS: 0"])
        self.assertEqual(self.run_script(repolist, "check", self.list),
                         ["OK: 2 repos in 2 projects, 2 left out"])
        return sorted(self.run_script(scaffold, self.root, "--legacy", self.old))

    def read_list(self):
        with open(self.list, "rb") as f:
            return f.read()

    def test_new_workspace(self):
        self.assertEqual(self.run_all(), [
            "CLONED: repos/Team-Red/orders", "CLONED: repos/blue/web",
            "DONE: 2 cloned, 0 existing, 0 blocked, 0 moved, 0 failed"])
        rows = {row["repo"]: (row["include"], row["project"], row["source"])
                for row in repolist.load_rows(self.list)}
        self.assertEqual(rows, {"orders": ("yes", "Team-Red", "legacy"),
                                "web": ("yes", "blue", "legacy"),
                                "orders-old": ("no", "", ""),
                                "web-old": ("no", "blue", "legacy")})

        repos, _, skipped = locate(self.root)[1:]
        self.assertEqual((sorted(repos), skipped), (["orders", "web"], []))
        for team, name in (("Team-Red", "orders"), ("blue", "web")):
            clone = self.path("repos", team, name)
            self.assertTrue(os.path.samefile(repos[name], clone))
            with open(os.path.join(clone, "a.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), name + "\n")

    def test_second_run_changes_nothing(self):
        self.run_all()
        before = self.read_list()
        self.assertEqual(self.run_all(), [
            "DONE: 0 cloned, 2 existing, 0 blocked, 0 moved, 0 failed",
            "EXISTS: repos/Team-Red/orders", "EXISTS: repos/blue/web"])
        self.assertEqual(self.read_list(), before)


if __name__ == "__main__":
    unittest.main()
