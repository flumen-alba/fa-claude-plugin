"""Tests for legacy.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/setup-workspace

They use real git repos in a temporary folder, never the network.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import legacy  # noqa: E402

SCRIPT = os.path.join(HERE, "legacy.py")
ORIGIN = "https://github.com/acme/app"


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def write(*parts, text="x\n"):
    with open(os.path.join(*parts), "w", encoding="utf-8") as f:
        f.write(text)


def snapshot(folder):
    """{path: (size, modification time)} of all files and folders."""
    found = {}
    for parent, folders, files in os.walk(folder):
        for name in folders + files:
            path = os.path.join(parent, name)
            info = os.lstat(path)
            found[path] = (info.st_size, info.st_mtime_ns)
    return found


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="fa-legacy-")
        self.addCleanup(temp.cleanup)
        self.temp = os.path.realpath(temp.name)
        self.root = os.path.join(self.temp, "old")
        os.mkdir(self.root)
        self.out = os.path.join(self.temp, "legacy.json")

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def shown(self, *parts):
        return self.path(*parts).replace(os.sep, "/")

    def new_repo(self, *parts, origin=ORIGIN):
        """A repo without a commit."""
        path = self.path(*parts)
        os.makedirs(path)
        git(path, "init", "-q", "-b", "main")
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                           ("commit.gpgsign", "false")):
            git(path, "config", key, value)
        if origin:
            git(path, "remote", "add", "origin", origin)
        return path

    def repo(self, *parts, origin=ORIGIN):
        """A repo with one commit, which is on the remote if there is one."""
        path = self.new_repo(*parts, origin=origin)
        write(path, "a.txt")
        git(path, "add", "a.txt")
        git(path, "commit", "-q", "-m", "first")
        if origin:
            git(path, "update-ref", "refs/remotes/origin/main", "HEAD")
        return path

    def fake_repo(self, *parts):
        """Enough to be found; git fails on it."""
        os.makedirs(self.path(*parts, ".git"))

    def run_main(self, *argv):
        """(exit code, output lines, error output)"""
        out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = legacy.main(list(argv) or [self.root, "--out", self.out])
            except SystemExit as e:
                code = e.code
        return code, out.buffer.getvalue().decode("utf-8").splitlines(), err.getvalue()

    def written(self):
        with open(self.out, encoding="utf-8") as f:
            return json.load(f)

    def found(self):
        return [os.path.relpath(p, self.root).replace(os.sep, "/")
                for p in legacy.find_repos(self.root)[0]]


class Repos(Case):
    def test_teams_and_clean_repos(self):
        self.repo("repos", "red", "one")
        self.repo("blue", "two")
        self.repo("three")
        self.repo("Repos2", "REPOS", "four")
        code, lines, err = self.run_main()
        self.assertEqual((code, lines, err), (0, ["LEGACY: 4 repos"], ""))
        entries = self.written()
        self.assertEqual({e["path"]: e["team"] for e in entries}, {
            self.shown("repos", "red", "one"): "red", self.shown("blue", "two"): "blue",
            self.shown("three"): "", self.shown("Repos2", "REPOS", "four"): ""})
        self.assertEqual(entries[-1].keys(), {"path", "url", "team", "uncommitted", "unpushed",
                                              "stashes", "problem"})
        for e in entries:
            self.assertEqual((e["url"], e["uncommitted"], e["unpushed"], e["stashes"],
                              e["problem"]), (ORIGIN, 0, 0, 0, ""))

    def test_each_kind_of_work_and_nothing_is_changed(self):
        write(self.repo("t", "untracked"), "new.txt")
        ahead = self.repo("t", "ahead")
        git(ahead, "commit", "-q", "--allow-empty", "-m", "second")
        detached = self.repo("t", "detached")
        git(detached, "checkout", "-q", "--detach")
        git(detached, "commit", "-q", "--allow-empty", "-m", "loose")
        stash = self.repo("t", "stash")
        write(stash, "a.txt", text="changed\n")
        git(stash, "stash")
        self.repo("t", "local", origin=None)
        self.new_repo("t", "unborn")
        # Git would refresh the index of this one if it were allowed to.
        os.utime(os.path.join(self.repo("t", "touched"), "a.txt"), (10 ** 9, 10 ** 9))

        before = snapshot(self.root)
        code, lines, err = self.run_main()
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual((code, err), (0, ""))

        def work(name, *numbers):
            return "WORK: {} uncommitted={} unpushed={} stashes={}".format(
                self.shown("t", name), *numbers)
        self.assertEqual(lines, [
            "LEGACY: 7 repos", work("ahead", 0, 1, 0), work("detached", 0, 1, 0),
            "LOCAL ONLY: " + self.shown("t", "local"), work("stash", 0, 0, 1),
            work("untracked", 1, 0, 0)])
        local = next(e for e in self.written() if e["path"].endswith("/local"))
        self.assertEqual((local["url"], local["unpushed"], local["problem"]), ("", 1, ""))

    def test_branch_commits_count_when_head_has_none(self):
        repo = self.repo("app")
        git(repo, "commit", "-q", "--allow-empty", "-m", "second")
        git(repo, "symbolic-ref", "HEAD", "refs/heads/other")
        self.run_main()
        self.assertEqual(self.written()[0]["unpushed"], 1)

    def test_new_files_count_even_if_the_settings_hide_them(self):
        repo = self.repo("app")
        git(repo, "config", "status.showUntrackedFiles", "no")
        write(repo, "new.txt")
        self.assertEqual(self.run_main()[1], [
            "LEGACY: 1 repos", f"WORK: {self.shown('app')} uncommitted=1 unpushed=0 stashes=0"])

    def test_the_legacy_folder_is_a_repo_with_repos_inside(self):
        git(self.root, "init", "-q")
        git(self.root, "remote", "add", "origin", ORIGIN)
        write(self.root, ".gitignore", text="*\n")
        self.repo("red", "one")
        self.fake_repo("red", "one", "inner")
        code, lines, _ = self.run_main()
        self.assertEqual((code, lines), (0, ["LEGACY: 2 repos"]))
        self.assertEqual([(e["path"], e["team"]) for e in self.written()], [
            (self.shown().rstrip("/"), ""), (self.shown("red", "one"), "red")])

    def test_no_password_is_written(self):
        secret = "https://user:secret@github.com/acme/app"
        self.repo("clean", origin=secret)
        write(self.repo("work", origin=secret), "new.txt")
        self.new_repo("ssh", origin="ssh://git:secret@example.invalid/acme/app")
        self.new_repo("ssh-at", origin="ssh://me@corp.invalid:secret@example.invalid/app")
        self.new_repo("ssh-port", origin="ssh://git:secret@example.invalid:22/app")
        code, lines, err = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual([e["url"] for e in self.written()], [
            ORIGIN, "ssh://git@example.invalid/acme/app",
            "ssh://me@corp.invalid@example.invalid/app", "ssh://git@example.invalid:22/app",
            ORIGIN])
        with open(self.out, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("secret", "\n".join(lines) + err + text)
        self.assertNotIn("user", text)

    def test_url_without_a_password_stays_as_it_is(self):
        urls = ["ssh://git@host.invalid:22/app", "ssh://git@[::1]:22/app",
                "ssh://host.invalid:22/a@b", "git@github.com:acme/app.git"]
        for number, url in enumerate(urls):
            self.new_repo(str(number), origin=url)
        self.run_main()
        self.assertEqual([e["url"] for e in self.written()], urls)

    def test_broken_repo_does_not_answer_for_an_outer_one(self):
        git(self.temp, "init", "-q")
        git(self.temp, "remote", "add", "origin", ORIGIN)
        self.fake_repo("a")
        self.repo("b")
        code, lines, _ = self.run_main()
        self.assertEqual((code, len(lines), lines[0]), (0, 2, "LEGACY: 2 repos"))
        self.assertTrue(lines[1].startswith(f"PROBLEM: {self.shown('a')} fatal: not a git"))
        broken, good = self.written()
        self.assertEqual(lines[1], f"PROBLEM: {broken['path']} {broken['problem']}")
        self.assertEqual([broken[k] for k in ("url", *legacy.NUMBERS)], ["", None, None, None])
        self.assertEqual((good["problem"], good["unpushed"]), ("", 0))

    def test_git_variables_of_a_hook_are_ignored(self):
        other = self.repo("other")
        self.repo("none", origin=None)
        with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(other, ".git")}):
            self.run_main()
        self.assertEqual([e["url"] for e in self.written()], ["", ORIGIN])

    def test_only_the_allowed_git_calls_run(self):
        repo = self.repo("app")
        run, calls = subprocess.run, []

        def spy(command, **options):
            calls.append((command[1:], options["timeout"]))
            return run(command, **options)
        with mock.patch.object(legacy.subprocess, "run", spy):
            self.run_main()
        prefix = ["--no-optional-locks", "-c", "core.fsmonitor=false", "-C", repo]
        self.assertEqual(calls, [(prefix + c.split(), 60) for c in (
            "remote get-url origin", "status --porcelain --untracked-files=normal",
            "rev-parse --verify --quiet HEAD", "log HEAD --branches --not --remotes --format=%H",
            "stash list")])

    def test_timeout_is_a_problem_of_one_repo(self):
        self.repo("a")
        self.repo("b")
        run = subprocess.run

        def slow(command, **options):
            if "status" in command and command[5].endswith("a"):
                raise subprocess.TimeoutExpired(command, options["timeout"])
            return run(command, **options)
        with mock.patch.object(legacy.subprocess, "run", slow):
            code, lines, _ = self.run_main()
        self.assertEqual((code, lines), (0, [
            "LEGACY: 2 repos", f"PROBLEM: {self.shown('a')} timed out after 60 seconds"]))
        slow_one, good = self.written()
        self.assertEqual([slow_one[n] for n in legacy.NUMBERS], [None] * 3)
        self.assertEqual(good["uncommitted"], 0)

    def test_password_in_an_error_is_removed(self):
        def failing(command, stderr, **_):
            stderr.write(b"\nfatal: unable to access 'https://user:secret@x.invalid/a'\nmore\n")
            return subprocess.CompletedProcess(command, 128)
        with mock.patch.object(legacy.subprocess, "run", failing), \
                self.assertRaises(legacy.GitFailed) as caught:
            legacy.run_git("git", self.root, "status")
        self.assertEqual(str(caught.exception), "fatal: unable to access 'https://x.invalid/a'")


class Search(Case):
    def test_depth_nesting_and_node_modules(self):
        self.fake_repo("1", "2", "3", "level4")
        self.fake_repo("1", "2", "3", "4", "level5")
        self.fake_repo("app")
        self.fake_repo("app", "inner")
        self.fake_repo("node_modules", "dep")
        os.mkdir(self.path("worktree"))
        write(self.path("worktree"), ".git", text="gitdir: elsewhere\n")
        self.assertEqual(self.found(), ["1/2/3/level4", "app", "worktree"])

    def test_depth_is_the_same_if_the_folder_itself_is_a_repo(self):
        self.fake_repo()
        self.fake_repo("1", "2", "3", "level4")
        self.fake_repo("1", "2", "3", "4", "level5")
        self.fake_repo("app", "inner")
        self.fake_repo("app")
        self.fake_repo("node_modules", "dep")
        self.assertEqual(self.found(), [".", "1/2/3/level4", "app"])

    def test_links_are_not_followed(self):
        target = os.path.join(self.temp, "target")
        os.makedirs(os.path.join(target, "app", ".git"))
        try:
            os.symlink(target, self.path("link"), target_is_directory=True)
        except OSError:
            self.skipTest("no right to create symlinks")
        self.assertEqual(self.found(), [])

    @unittest.skipUnless(os.name == "nt", "junctions are only on Windows")
    def test_junctions_are_not_followed(self):
        target = os.path.join(self.temp, "target")
        os.makedirs(os.path.join(target, "app", ".git"))
        subprocess.run(["cmd", "/c", "mklink", "/J", self.path("link"), target], check=True,
                       capture_output=True)
        self.assertTrue(os.path.isdir(self.path("link", "app", ".git")))
        self.assertEqual(self.found(), [])

    def test_unreadable_folder_is_a_problem(self):
        self.repo("good", "app")
        os.mkdir(self.path("locked"))
        scandir = os.scandir

        def deny(path):
            if str(path).endswith("locked"):
                raise PermissionError(13, "Permission denied")
            return scandir(path)
        with mock.patch.object(legacy.os, "scandir", deny):
            code, lines, err = self.run_main()
        self.assertEqual((code, lines, err), (0, [
            "LEGACY: 1 repos",
            f"PROBLEM: {self.shown('locked')} can't be read: Permission denied"], ""))
        self.assertEqual([e["path"] for e in self.written()], [self.shown("good", "app")])

    def test_unreadable_folder_at_the_deepest_level(self):
        deepest = self.path("1", "2", "3", "4")
        os.makedirs(deepest)
        real = os.stat

        def deny(path, *args, **options):
            if path == os.path.join(deepest, ".git"):
                raise PermissionError(13, "Permission denied")
            return real(path, *args, **options)
        with mock.patch.object(legacy.os, "stat", deny):
            self.assertEqual(legacy.find_repos(self.root),
                             ([], [(deepest, "can't be read: Permission denied")]))


class Usage(Case):
    def test_bad_usage(self):
        os.mkdir(self.path("sub"))
        for argv in ((self.root,), ("--out", self.out),
                     (self.path("missing"), "--out", self.out), ("", "--out", self.out),
                     (self.root, "--out", os.path.join(self.temp, "missing", "x.json")),
                     (self.root, "--out", self.temp),
                     (self.root, "--out", ""),
                     (self.root, "--out", self.path("x.json")),
                     (self.root, "--out", self.path("sub", "x.json")),
                     (self.root, "--out", os.path.join(self.temp, "y", "..", "old", "x.json"))):
            with self.subTest(argv=argv):
                code, lines, _ = self.run_main(*argv)
                self.assertEqual((code, lines), (2, []))
        self.assertEqual(os.listdir(self.temp), ["old"])
        self.assertEqual(os.listdir(self.root), ["sub"])

    def test_sibling_with_the_same_prefix_is_not_inside(self):
        os.mkdir(self.root + "er")
        out = os.path.join(self.root + "er", "x.json")
        self.assertEqual(self.run_main(self.root, "--out", out)[:2], (0, ["LEGACY: 0 repos"]))

    def test_no_git(self):
        with mock.patch("shutil.which", lambda name: None):
            code, _, err = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("git not found", err)

    def test_failed_write(self):
        with mock.patch.object(legacy, "write_json", side_effect=OSError("locked")):
            code, lines, err = self.run_main()
        self.assertEqual((code, lines), (2, []))
        self.assertIn("locked", err)

    def test_script_starts(self):
        self.repo("red", "one", origin=None)
        done = subprocess.run([sys.executable, SCRIPT, self.root, "--out", self.out],
                              capture_output=True)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        self.assertEqual(done.stdout.decode("utf-8").splitlines(),
                         ["LEGACY: 1 repos", "LOCAL ONLY: " + self.shown("red", "one")])


if __name__ == "__main__":
    unittest.main()
