"""Tests for locate.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/map-dependencies"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import locate  # noqa: E402

SCRIPT = os.path.join(HERE, "locate.py")


def refuse(where, name, refused):
    """Patch where.<name> to raise PermissionError for one path (chmod can't on Windows)."""
    real = getattr(where, name, open)

    def fake(path, *args, **kwargs):
        if path == refused:
            raise PermissionError(13, "refused", path)
        return real(path, *args, **kwargs)
    return mock.patch.object(where, name, fake, create=True)


class Workspace(unittest.TestCase):
    """The tree of the README section "Workspace layout"."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fa-locate-")
        self.addCleanup(tmp.cleanup)
        self.base = os.path.realpath(tmp.name)
        self.root = os.path.join(self.base, "work space")
        for folder in ("docs", "plans", "incidents"):
            os.makedirs(self.path("knowledge-base", folder))
        self.write(".fa-workspace")
        self.repo("platform", "repoA")
        self.repo("platform", "repoB")
        self.repo("product-A", "repoC")
        self.map = self.shown("knowledge-base", "dependency-map")
        self.repos = {"repoA": self.shown("repos", "platform", "repoA"),
                      "repoB": self.shown("repos", "platform", "repoB"),
                      "repoC": self.shown("repos", "product-A", "repoC")}

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def shown(self, *parts):
        return self.path(*parts).replace(os.sep, "/")

    def write(self, *parts, text=""):
        with open(self.path(*parts), "w", encoding="utf-8") as f:
            f.write(text)

    def folder(self, *parts):
        os.makedirs(self.path(*parts))
        return self.path(*parts)

    def repo(self, project, name):
        self.folder("repos", project, name, ".git")
        return self.path("repos", project, name)

    def git_file(self, name, git_dir):
        """A folder in platform/ whose .git is a file."""
        self.folder("repos", "platform", name)
        self.write("repos", "platform", name, ".git", text=f"gitdir: {git_dir}\n")


class FindRoot(Workspace):
    def test_nearest_marker(self):
        self.assertEqual(locate.find_root(self.root), self.root)
        inner = self.folder("knowledge-base", "docs", "inner")
        self.assertEqual(locate.find_root(inner), self.root)
        self.write("knowledge-base", "docs", ".fa-workspace", text="ignored")
        self.assertEqual(locate.find_root(inner), self.path("knowledge-base", "docs"))

    def test_none(self):
        self.assertIsNone(locate.find_root(self.base))

    def test_a_folder_is_not_a_marker(self):
        inner = self.folder("knowledge-base", ".fa-workspace")
        self.assertEqual(locate.find_root(inner), self.root)


class Locate(Workspace):
    def test_same_answer_from_everywhere(self):
        inside = self.folder("repos", "product-A", "repoC", "src", "deep")
        for cwd, name in ((self.root, None), (self.path("knowledge-base", "docs"), None),
                          (inside, "repoC"), (self.path("repos", "product-A"), None),
                          (self.path("repos", "product-A", "repoC"), "repoC")):
            with self.subTest(cwd=cwd):
                self.assertEqual(locate.locate(cwd), (self.map, self.repos, name, []))
        self.assertFalse(os.path.exists(self.map))

    def test_name_prefix_is_not_containment(self):
        path = self.repo("platform", "repoA-ui")
        self.assertEqual(locate.locate(path)[2], "repoA-ui")

    def test_git_repos_at_other_depths(self):
        for parts in ((), ("knowledge-base",), ("repos", "product-A"),
                      ("repos", "platform", "repoA", "nested")):
            self.folder(*parts, ".git")
        _, repos, _, skipped = locate.locate(self.path("repos", "product-A"))
        self.assertEqual(repos, self.repos)
        self.assertEqual(skipped, [(self.shown("repos", "product-A", ".git"), "bad repo name")])

    def test_skipped(self):
        self.folder("repos", "platform", "notes")
        self.folder("repos", "platform", "-x", ".git")
        self.folder("repos", "platform", "my repo", ".git")
        self.write("repos", "platform", "README.md")
        self.write("repos", "README.md")
        _, repos, _, skipped = locate.locate(self.root)
        self.assertEqual(repos, self.repos)
        self.assertEqual(skipped, [(self.shown("repos", "platform", "-x"), "bad repo name"),
                                   (self.shown("repos", "platform", "my repo"), "bad repo name"),
                                   (self.shown("repos", "platform", "notes"), "no .git")])

    def test_git_file(self):
        self.git_file("sub", "../../../.git/modules/sub")
        self.git_file("not-worktrees", "/src/my-worktrees/.git/modules/x")
        self.git_file("tree", "C:/src/repoA/.git/worktrees/tree")
        self.git_file("tree-win", "C:\\src\\repoA\\.git\\worktrees\\tree")
        _, repos, name, skipped = locate.locate(self.path("repos", "platform", "tree"))
        self.assertEqual(sorted(repos), ["not-worktrees", "repoA", "repoB", "repoC", "sub"])
        self.assertIsNone(name)
        self.assertEqual(skipped, [(self.shown("repos", "platform", "tree"), "worktree"),
                                   (self.shown("repos", "platform", "tree-win"), "worktree")])

    def test_worktrees_higher_up_in_the_git_dir(self):
        self.git_file("sub", "D:/worktrees/app/.git/modules/sub")
        self.git_file("sub-win", "D:\\worktrees\\app\\.git\\modules\\sub")
        self.git_file("separate", "/worktrees/git-dirs/separate")
        self.git_file("tree", "../../../.git/worktrees/tree/")
        _, repos, _, skipped = locate.locate(self.root)
        self.assertEqual(sorted(repos), ["repoA", "repoB", "repoC", "separate", "sub", "sub-win"])
        self.assertEqual(skipped, [(self.shown("repos", "platform", "tree"), "worktree")])

    def test_git_dir_directly_in_a_folder_called_worktrees(self):
        self.git_file("app", self.folder("worktrees", "app"))
        self.git_file("near", "../../../worktrees/app")
        self.folder("worktrees", "tree")
        self.write("worktrees", "tree", "commondir", text="../..\n")
        self.git_file("tree", "../../../worktrees/tree")
        _, repos, _, skipped = locate.locate(self.root)
        self.assertEqual(sorted(repos), ["app", "near", "repoA", "repoB", "repoC"])
        self.assertEqual(skipped, [(self.shown("repos", "platform", "tree"), "worktree")])

    def test_cwd_in_other_case(self):
        cwd = self.path("repos", "PRODUCT-a", "repoc")
        if not os.path.isdir(cwd):
            self.skipTest("the file system is case-sensitive")
        # As on macOS, where these two leave the case as it is; on Windows they don't.
        with mock.patch.multiple(locate.os.path, realpath=os.path.abspath, normcase=str):
            self.assertEqual(locate.locate(cwd)[2], "repoC")

    def test_unreadable_project_folder(self):
        with refuse(os, "scandir", self.path("repos", "platform")):
            _, repos, _, skipped = locate.locate(self.root)
        self.assertEqual(repos, {"repoC": self.repos["repoC"]})
        self.assertEqual(skipped, [(self.shown("repos", "platform"), "unreadable")])

    def test_unreadable_git_file(self):
        self.git_file("sub", "../../../.git/modules/sub")
        git = self.path("repos", "platform", "sub", ".git")
        # stat fails when the repo folder is closed, open when only the file is.
        for where, name in ((os, "stat"), (locate, "open")):
            with self.subTest(name=name), refuse(where, name, git):
                _, repos, _, skipped = locate.locate(self.root)
                self.assertEqual(repos, self.repos)
                self.assertEqual(skipped, [(self.shown("repos", "platform", "sub"),
                                            "unreadable")])

    def test_entry_that_cannot_be_checked_counts_as_a_folder(self):
        entry = mock.Mock()
        entry.is_dir.side_effect = PermissionError("refused")
        self.assertTrue(locate._is_folder(entry))

    def test_errors(self):
        with self.assertRaisesRegex(locate.WorkspaceError, "no .fa-workspace"):
            locate.locate(self.base)
        self.folder("empty")
        self.write("empty", ".fa-workspace")
        with self.assertRaisesRegex(locate.WorkspaceError, "no repos/"):
            locate.locate(self.path("empty"))

    def test_same_name_in_other_case(self):
        self.repo("product-A", "REPOA")
        with self.assertRaisesRegex(locate.WorkspaceError, "repoA and .*REPOA"):
            locate.locate(self.root)

    def test_other_name_of_the_same_folder(self):
        link = os.path.join(self.base, "link")
        try:
            os.symlink(self.root, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("can't create symlinks here")
        cwd = os.path.join(link, "repos", "platform", "repoA")
        self.assertEqual(locate.locate(cwd), (self.map, self.repos, "repoA", []))


class CommandLine(Workspace):
    def run_script(self, *args, code=0, cwd=None):
        done = subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd or self.root,
                              capture_output=True)
        self.assertEqual(done.returncode, code, done.stderr)
        self.stderr = done.stderr
        return done.stdout.decode("utf-8").splitlines()

    def test_output(self):
        self.folder("repos", "platform", "notes")
        expected = [f"MAP: {self.map}"]
        expected += [f"REPO: {name}={path}" for name, path in self.repos.items()]
        skipped = f"SKIPPED: {self.shown('repos', 'platform', 'notes')} no .git"
        self.assertEqual(self.run_script(), expected + ["NAME: none", skipped])
        inside = self.path("repos", "product-A", "repoC")
        for args, cwd in (((), inside), (("--cwd", inside), None)):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args, cwd=cwd),
                                 expected + ["NAME: repoC", skipped])

    def test_sorted_by_name_across_projects(self):
        self.repo("zoo", "alpha")
        names = [line.split("=")[0] for line in self.run_script() if line.startswith("REPO: ")]
        self.assertEqual(names, ["REPO: alpha", "REPO: repoA", "REPO: repoB", "REPO: repoC"])

    def test_no_marker(self):
        line, = self.run_script("--cwd", self.base, code=2)
        self.assertTrue(line.startswith("WORKSPACE: "))
        for text in (".fa-workspace", "--map", "--repo"):
            self.assertIn(text, line)

    def test_no_repos_folder(self):
        self.folder("empty")
        self.write("empty", ".fa-workspace")
        line, = self.run_script("--cwd", self.path("empty"), code=2)
        self.assertEqual(line, f"WORKSPACE: no repos/ folder in {self.shown('empty')}")

    def run_main(self):
        """main() in this process, for tests that patch; returns (code, stdout lines, stderr)."""
        out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = locate.main(["--cwd", self.root])
        return code, out.buffer.getvalue().decode("utf-8").splitlines(), err.getvalue()

    def test_unreadable_project_folder(self):
        with refuse(os, "scandir", self.path("repos", "platform")):
            code, lines, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(lines, [f"MAP: {self.map}", f"REPO: repoC={self.repos['repoC']}",
                                 "NAME: none",
                                 f"SKIPPED: {self.shown('repos', 'platform')} unreadable"])

    def test_unreadable_repos_folder(self):
        with refuse(os, "scandir", self.path("repos")):
            code, lines, err = self.run_main()
        self.assertEqual((code, lines), (2, []))
        self.assertIn("refused", err)

    def test_duplicate_name(self):
        self.repo("product-A", "repoA")
        line, = self.run_script(code=2)
        self.assertTrue(line.startswith("WORKSPACE: "))
        self.assertIn(self.repos["repoA"], line)
        self.assertIn(self.shown("repos", "product-A", "repoA"), line)

    def test_bad_usage(self):
        for args in (["x"], ["--cwd"], ["--cwd", self.path("absent")]):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args, code=2), [])
                self.assertIn(b"usage: ", self.stderr)

    @unittest.skipIf(os.name == "nt", "Windows has no line breaks in folder names")
    def test_a_folder_name_cannot_forge_a_line(self):
        self.folder("repos", "platform", "x\nREPO: evil=")
        lines = self.run_script()
        self.assertEqual([x for x in lines if x.startswith("REPO: evil")], [])
        self.assertIn("x REPO: evil= bad repo name", lines[-1])

    def git(self, *args, cwd):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    def test_real_worktree(self):
        main = self.folder("repos", "real", "app")
        self.git("init", "-q", "-b", "main", cwd=main)
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                           ("commit.gpgsign", "false")):
            self.git("config", key, value, cwd=main)
        self.git("commit", "-q", "--allow-empty", "-m", "first", cwd=main)
        tree = self.path("repos", "platform", "repoA-PROJ-123")
        self.git("worktree", "add", "-q", "-b", "PROJ-123", tree, cwd=main)
        self.assertTrue(os.path.isfile(os.path.join(tree, ".git")))
        lines = self.run_script("--cwd", tree)
        self.assertIn(f"REPO: app={self.shown('repos', 'real', 'app')}", lines)
        self.assertNotIn("REPO: repoA-PROJ-123", "\n".join(lines))
        self.assertEqual(lines[-2:], ["NAME: none", "SKIPPED: " + self.shown(
            "repos", "platform", "repoA-PROJ-123") + " worktree"])


if __name__ == "__main__":
    unittest.main()
