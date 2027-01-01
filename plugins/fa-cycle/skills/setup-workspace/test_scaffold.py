"""Tests for scaffold.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/setup-workspace

They clone real git repos from a temporary folder, which the git settings put in
place of https://github.com/acme/, never the network.
"""
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import repolist  # noqa: E402
import scaffold  # noqa: E402
from helpers_for_tests import git, run_captured, snapshot, write  # noqa: E402
from locate import locate  # noqa: E402

SCRIPT = os.path.join(HERE, "scaffold.py")
BASE = "https://github.com/acme/"


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="fa-scaffold-")
        self.addCleanup(temp.cleanup)
        self.temp = os.path.realpath(temp.name)
        self.root = os.path.join(self.temp, "new")
        self.remotes = os.path.join(self.temp, "remotes")
        os.mkdir(self.root)
        os.mkdir(self.remotes)
        self.config = os.path.join(self.temp, "gitconfig")
        env = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": self.config,
                                           "GIT_CONFIG_NOSYSTEM": "1"})
        env.start()
        self.addCleanup(env.stop)
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                           ("commit.gpgsign", "false"), ("init.defaultBranch", "main")):
            self.set_config(key, value)
        self.set_config(f"url.{self.remotes.replace(os.sep, '/')}/.insteadOf", BASE)

    def set_config(self, key, value):
        git(self.temp, "config", "--file", self.config, key, value)

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def remote(self, name):
        path = os.path.join(self.remotes, name)
        os.mkdir(path)
        git(path, "init", "-q")
        write(path, "a.txt", text=name + "\n")
        git(path, "add", "a.txt")
        git(path, "commit", "-q", "-m", "first")
        return path

    def write_list(self, *repos):
        """Each repo is "<project>/<folder>" or (that, url or repo name, include)."""
        rows = []
        for repo in repos:
            target, url, include = repo if isinstance(repo, tuple) else (repo, None, "yes")
            project, folder = target.split("/")
            url = url or folder
            rows.append(dict(dict.fromkeys(repolist.COLUMNS, ""), include=include, project=project,
                             folder=folder, url=url if ":" in url else BASE + url))
        repolist.write_rows(self.path("repos.csv"), rows)

    def run_main(self, *options, root=None):
        """(exit code, output lines, error output)"""
        return run_captured(scaffold.main, [root or self.root, *options])

    def assert_run(self, code, lines, *options):
        """Runs it and compares; the repo lines can come in any order."""
        result = self.run_main(*options)
        self.assertEqual((result[0], sorted(result[1]), result[2]), (code, sorted(lines), ""))
        if any(line.startswith("DONE:") for line in lines):
            self.assertTrue(result[1][-1].startswith("DONE:"), result[1])

    def assert_no_partial(self):
        self.assertEqual(os.listdir(self.path(".fa-setup", "partial")), [])

    def two_projects(self):
        for name in ("one", "two", "three"):
            self.remote(name)
        self.write_list("red/one", "red/two", "blue/three", ("blue/four", None, "no"))


class Workspace(Case):
    def test_new_workspace(self):
        self.two_projects()
        self.assert_run(0, ["CLONED: repos/red/one", "CLONED: repos/red/two",
                            "CLONED: repos/blue/three",
                            "DONE: 3 cloned, 0 existing, 0 blocked, 0 moved, 0 failed"])
        repos, _, skipped = locate(self.root)[1:]
        self.assertEqual((sorted(repos), skipped), (["one", "three", "two"], []))
        self.assertEqual(read(self.path("repos", "red", "one", "a.txt")), "one\n")
        clone = self.path("repos", "red", "one")
        self.assertEqual(git(clone, "config", "--get", "remote.origin.url"), BASE + "one")
        self.assertEqual(git(clone, "config", "--local", "--get", "core.longpaths"), "true")
        for name in ("docs", "plans", "incidents", "dependency-map"):
            self.assertTrue(os.path.isdir(self.path("knowledge-base", name)))
        self.assertTrue(os.path.isdir(self.path("knowledge-base", ".git")))
        self.assertEqual(git(self.path("knowledge-base"), "remote"), "")
        self.assertEqual(git(self.path("knowledge-base"), "rev-list", "--all"), "")
        self.assertEqual(os.listdir(self.path("worktrees")), [])
        self.assertEqual(read(self.path(".fa-workspace")), "")
        self.assert_no_partial()

    def test_second_run_changes_nothing(self):
        self.two_projects()
        self.run_main()
        write(self.path("repos", "red", "one"), "a.txt", text="my change\n")
        write(self.path(".fa-workspace"), text="mine\n")
        before = snapshot(self.root)
        self.assert_run(0, ["EXISTS: repos/red/one", "EXISTS: repos/red/two",
                            "EXISTS: repos/blue/three",
                            "DONE: 0 cloned, 3 existing, 0 blocked, 0 moved, 0 failed"])
        self.assertEqual(snapshot(self.root), before)

    def test_edited_list_adds_a_repo_and_is_not_changed(self):
        self.two_projects()
        self.run_main()
        self.write_list(("red/one", None, "no"), "red/two", "blue/new")
        self.remote("new")
        content = read(self.path("repos.csv"))
        self.assert_run(0, ["EXISTS: repos/red/two", "CLONED: repos/blue/new",
                            "DONE: 1 cloned, 1 existing, 0 blocked, 0 moved, 0 failed"])
        self.assertEqual(read(self.path("repos.csv")), content)
        self.assertTrue(os.path.isdir(self.path("repos", "red", "one")))

    def test_worktree_of_a_new_clone(self):
        self.two_projects()
        self.run_main()
        before = locate(self.root)
        target = self.path("worktrees", "PROJ-1", "one")
        git(self.path("repos", "red", "one"), "worktree", "add", "-b", "feat/PROJ-1", target)
        self.assertTrue(os.path.isfile(os.path.join(target, "a.txt")))
        self.assertEqual(locate(self.root), before)

    def test_a_git_hook_as_caller(self):
        self.remote("one")
        self.write_list("red/one")
        other = self.remote("other")
        before = snapshot(other)
        with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(other, ".git"),
                                          "GIT_WORK_TREE": other}):
            self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(snapshot(other), before)
        self.assertTrue(os.path.isdir(self.path("knowledge-base", ".git")))

    def test_locate_problems_are_printed(self):
        self.remote("one")
        self.write_list("red/one")
        os.makedirs(self.path("repos", "red", "notes"))
        shown = self.path("repos").replace(os.sep, "/")
        self.assert_run(0, ["CLONED: repos/red/one", f"SKIPPED: {shown}/red/notes no .git",
                            "DONE: 1 cloned, 0 existing, 0 blocked, 0 moved, 0 failed"])
        os.makedirs(self.path("repos", "blue", "one", ".git"))
        code, lines, _ = self.run_main()
        self.assertEqual((code, len(lines)), (1, 3))
        self.assertRegex(lines[1], "^WORKSPACE: two repos have the same name")

    def test_a_file_in_place_of_a_folder(self):
        self.write_list("red/one")
        write(self.path("repos"))
        code, lines, _ = self.run_main()
        self.assertEqual((code, len(lines)), (2, 1))
        self.assertRegex(lines[0], "^WORKSPACE: can't create")
        self.assertEqual(read(self.path("repos")), "x\n")


class Clones(Case):
    def test_one_failure_among_several(self):
        self.two_projects()
        self.write_list("red/one", "red/later", "blue/three")
        code, lines, _ = self.run_main("--jobs", "1")
        self.assertEqual(code, 1)
        self.assertEqual([lines[0], lines[2], lines[3]], [
            "CLONED: repos/red/one", "CLONED: repos/blue/three",
            "DONE: 2 cloned, 0 existing, 0 blocked, 0 moved, 1 failed"])
        self.assertRegex(lines[1], "^FAILED: repos/red/later fatal: ")
        self.assertFalse(os.path.lexists(self.path("repos", "red", "later")))
        self.assert_no_partial()
        self.remote("later")
        self.assert_run(0, ["EXISTS: repos/red/one", "EXISTS: repos/blue/three",
                            "CLONED: repos/red/later",
                            "DONE: 1 cloned, 2 existing, 0 blocked, 0 moved, 0 failed"])

    def test_failed_checkout_leaves_nothing(self):
        # Git keeps such a clone, with its read-only object files.
        remote = self.remote("one")
        write(remote, ".gitattributes", text="* filter=bad\n")
        git(remote, "add", ".gitattributes")
        git(remote, "commit", "-q", "-m", "filter")
        self.set_config("filter.bad.smudge", "false")
        self.set_config("filter.bad.required", "true")
        self.write_list("red/one")
        code, lines, _ = self.run_main()
        self.assertEqual(code, 1)
        self.assertRegex(lines[0], "^FAILED: repos/red/one (fatal|error): ")
        self.assertEqual(os.listdir(self.path("repos")), [])
        self.assert_no_partial()

    def test_time_limit_stops_the_clone(self):
        self.set_config("protocol.ext.allow", "always")
        self.set_config("url.ext::sh -c sleep% 20 .insteadOf", BASE + "slow")
        self.write_list("red/slow")
        start = time.monotonic()
        with mock.patch.object(scaffold, "CLONE_TIMEOUT", 1):
            self.assert_run(1, ["FAILED: repos/red/slow timed out after 1 seconds",
                                "DONE: 0 cloned, 0 existing, 0 blocked, 0 moved, 1 failed"])
        self.assertLess(time.monotonic() - start, 15)
        self.assert_no_partial()

    def test_leftovers_of_an_earlier_run_stay(self):
        self.remote("one")
        self.write_list("red/one")
        os.makedirs(self.path(".fa-setup", "partial", "old", "r", ".git"))
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(os.listdir(self.path(".fa-setup", "partial")), ["old"])

    def test_something_appears_at_the_target_during_the_clone(self):
        self.remote("one")
        self.write_list("red/one")
        run = scaffold.Runner.run

        def run_and_create(runner, command):
            run(runner, command)
            if "clone" in command:
                os.makedirs(self.path("repos", "red", "one"))

        with mock.patch.object(scaffold.Runner, "run", run_and_create):
            code, lines, _ = self.run_main()
        self.assertEqual(code, 1)
        self.assertRegex(lines[0], "^FAILED: repos/red/one something was created there")
        self.assertEqual(os.listdir(self.path("repos", "red", "one")), [])
        self.assert_no_partial()

    def test_stopped_runner_starts_nothing(self):
        runner = scaffold.Runner()
        runner.stop()
        with mock.patch.object(subprocess, "Popen") as popen:
            with self.assertRaises(scaffold.CloneFailed):
                runner.run(["git", "version"])
        popen.assert_not_called()

    def test_command_and_environment(self):
        # The list has a password; it reaches neither git nor the output.
        self.write_list(("red/one", "https://user:secret@github.com/acme/one", "yes"))
        calls = []
        popen = subprocess.Popen

        def record(command, **options):
            calls.append((command, options))
            return popen(command, **options)

        with mock.patch.object(scaffold.subprocess, "Popen", side_effect=record):
            _, lines, _ = self.run_main()
        command, options = next(c for c in calls if "clone" in c[0])
        self.assertEqual(command[1:-1], ["clone", "-c", "core.longpaths=true", "--", BASE + "one"])
        self.assertEqual(os.path.dirname(os.path.dirname(command[-1])),
                         self.path(".fa-setup", "partial"))
        self.assertEqual(options["env"]["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(options["env"]["GCM_INTERACTIVE"], "never")
        self.assertEqual(options["env"]["GIT_ASKPASS"], "")
        self.assertEqual(options["env"]["SSH_ASKPASS_REQUIRE"], "never")
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertEqual(scaffold.CLONE_TIMEOUT, 3600)
        self.assertNotIn("secret", "\n".join(lines))
        code, lines, _ = self.run_main("--dry-run")
        self.assertEqual((code, lines[0]), (0, f"WOULD CLONE: repos/red/one {BASE}one"))

    def test_no_login_window(self):
        started = os.path.join(self.temp, "started").replace(os.sep, "/")
        program = os.path.join(self.temp, "askpass").replace(os.sep, "/")
        with open(program, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"#!/bin/sh\necho x >> '{started}'\necho answer\n")
        os.chmod(program, stat.S_IRWXU)
        # Asks for a login in the way a clone does, without the network.
        command = ["git", "-c", "alias.ask=!printf 'protocol=https\\nhost=example.invalid\\n\\n'"
                   " | git credential fill", "ask"]
        clean = {k: v for k, v in os.environ.items() if k not in ("GIT_ASKPASS", "SSH_ASKPASS")}
        clean["GIT_TERMINAL_PROMPT"] = "0"
        both = {"GIT_ASKPASS": program, "SSH_ASKPASS": program}
        for name, extra, config in (("GIT_ASKPASS", {"GIT_ASKPASS": program}, ""),
                                    ("SSH_ASKPASS", {"SSH_ASKPASS": program}, ""),
                                    ("core.askPass", {}, program), ("all", both, program)):
            if config:  # an empty one would make git ignore SSH_ASKPASS
                self.set_config("core.askPass", config)
            with self.subTest(name), mock.patch.dict(os.environ, {**clean, **extra}, clear=True):
                # Without our settings, git starts the program.
                subprocess.run(command, cwd=self.temp, stdin=subprocess.DEVNULL, check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.assertTrue(os.path.exists(started))
                os.remove(started)
                with self.assertRaisesRegex(scaffold.CloneFailed, "could not read Username"):
                    scaffold.Runner().run(command)
                self.assertFalse(os.path.exists(started))
        self.set_config("credential.helper", "!echo username=me; echo password=saved; :")
        with mock.patch.dict(os.environ, both):
            scaffold.Runner().run(command)  # a saved login still works
        self.assertFalse(os.path.exists(started))

    def test_error_line(self):
        for text, expected in (
                ("Cloning into 'x'...\nremote: no\nfatal: a\nerror: b\n", "fatal: a"),
                ("Cloning\nerror: b\nfatal: a\n", "error: b"),
                ("first\nlast\n\n", "last"),
                ("", "exit code 7"),
                ("fatal: no access to 'https://me:secret@github.com/a/b'",
                 "fatal: no access to 'https://github.com/a/b'")):
            self.assertEqual(scaffold._error_line(text, 7), expected)

    def test_remove_tree(self):
        folder = os.path.join(self.temp, "tree")
        deep = os.path.join(folder, *["d" * 60] * 5)  # longer than Windows allows by default
        os.makedirs(scaffold._long(deep))
        path = scaffold._long(os.path.join(deep, "read-only"))
        write(path)
        os.chmod(path, stat.S_IREAD)
        scaffold.remove_tree(folder)
        self.assertFalse(os.path.lexists(folder))
        scaffold.remove_tree(folder)  # no error if it is gone


class AlreadyThere(Case):
    def test_blocked_targets_are_unchanged(self):
        for name in ("file", "empty", "other", "good", "broken"):
            self.remote(name)
        os.makedirs(self.path("repos", "red", "empty"))
        write(self.path("repos", "red", "file"))
        git(self.temp, "clone", "-q", BASE + "good", self.path("repos", "red", "other"))
        os.makedirs(self.path("repos", "red", "broken", ".git"))
        write(self.path("repos", "pink"))
        self.write_list("red/file", "red/empty", "red/other", "red/broken", "pink/sub",
                        "red/good2")
        self.remote("good2")
        before = snapshot(self.path("repos", "red"))
        code, lines, _ = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(lines[:5], [
            "BLOCKED: repos/red/file not a folder", "BLOCKED: repos/red/empty not a git repo",
            "BLOCKED: repos/red/other another repo, or one without this origin",
            lines[3], "BLOCKED: repos/pink/sub pink is not a folder"])
        self.assertRegex(lines[3], "^BLOCKED: repos/red/broken git can't read it: "
                                   "fatal: not a git repository")
        self.assertIn("CLONED: repos/red/good2", lines)
        self.assertEqual(lines[-1], "DONE: 1 cloned, 0 existing, 5 blocked, 0 moved, 0 failed")
        after = snapshot(self.path("repos", "red"))
        self.assertEqual({path: after[path] for path in before}, before)

    def test_other_url_form_is_the_same_repo(self):
        self.remote("one")
        self.write_list("red/one")
        self.run_main()
        self.write_list(("red/one", "git@github.com:Acme/One.git", "yes"))
        self.assert_run(0, ["EXISTS: repos/red/one",
                            "DONE: 0 cloned, 1 existing, 0 blocked, 0 moved, 0 failed"])

    def test_changed_project(self):
        self.remote("one")
        self.write_list("red/one")
        self.run_main()
        # The clone is reported, not its worktree, which sorts before it.
        git(self.path("repos", "red", "one"), "worktree", "add", "-q", "-b", "x",
            self.path("repos", "red", "a-worktree"))
        self.write_list("blue/one")
        code, lines, _ = self.run_main()
        self.assertEqual((code, lines[0], lines[-1]), (
            1, "MOVED: repos/red/one repos/blue/one",
            "DONE: 0 cloned, 0 existing, 0 blocked, 1 moved, 0 failed"))
        self.assertTrue(os.path.isdir(self.path("repos", "red", "one")))
        self.assertFalse(os.path.lexists(self.path("repos", "blue")))

    def test_unreadable_places_are_problems(self):
        self.remote("one")
        self.write_list("red/one")
        git(self.temp, "init", "-q", self.path("repos", "blue", "bad"))
        write(self.path("repos", "blue", "bad", ".git"), "config", text="[bad\n")
        git(self.temp, "init", "-q", self.path("repos", "blue", "no-origin"))
        os.mkdir(self.path("repos", "blue", "locked"))
        scandir = os.scandir

        def deny(path):
            if str(path).endswith("locked"):
                raise PermissionError(13, "Permission denied")
            return scandir(path)

        for options, last in ((("--dry-run",), "DONE: dry run, 1 to clone, 0 existing, 0 blocked, "
                                               "0 moved"),
                              ((), "DONE: 1 cloned, 0 existing, 0 blocked, 0 moved, 0 failed")):
            with self.subTest(options), mock.patch.object(scaffold.os, "scandir", deny):
                code, lines, err = self.run_main(*options)
                self.assertEqual((code, lines[-1], err), (0, last, ""))
                bad, locked = [line for line in lines if line.startswith("PROBLEM:")]
                self.assertRegex(bad, "^PROBLEM: repos/blue/bad fatal: bad config")
                self.assertEqual(locked, "PROBLEM: repos/blue/locked can't be read: "
                                         "Permission denied")

    def assert_one_problem(self, pattern):
        code, lines, err = self.run_main("--dry-run")
        self.assertEqual((code, len(lines), err), (0, 3, ""), lines)
        self.assertRegex(lines[0], pattern)
        self.assertEqual(lines[1:], [
            f"WOULD CLONE: repos/red/one {BASE}one",
            "DONE: dry run, 1 to clone, 0 existing, 0 blocked, 0 moved"])

    def test_broken_git_folder_is_a_problem(self):
        self.write_list("red/one")
        git(self.root, "init", "-q")  # git must not answer for this one
        git(self.root, "remote", "add", "origin", BASE + "one")
        os.makedirs(self.path("repos", "blue", "one", ".git"))
        self.assert_one_problem("^PROBLEM: repos/blue/one fatal: not a git repository")

    def test_repo_of_another_owner_is_a_problem(self):
        self.write_list("red/one")
        git(self.temp, "init", "-q", self.path("repos", "blue", "one"))
        git(self.path("repos", "blue", "one"), "remote", "add", "origin", BASE + "one")
        with mock.patch.dict(os.environ, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}):
            self.assert_one_problem("^PROBLEM: repos/blue/one fatal: .*dubious ownership")

    def test_repo_without_an_origin_is_no_problem(self):
        self.write_list("red/one")
        git(self.temp, "init", "-q", self.path("repos", "blue", "one"))
        self.assertEqual(self.run_main("--dry-run"), (0, [
            f"WOULD CLONE: repos/red/one {BASE}one",
            "DONE: dry run, 1 to clone, 0 existing, 0 blocked, 0 moved"], ""))

    def test_dry_run_in_a_used_root(self):
        self.two_projects()
        self.run_main()
        self.write_list("red/one", "green/two", "blue/new")
        before = snapshot(self.root)
        self.assert_run(1, ["EXISTS: repos/red/one", "MOVED: repos/red/two repos/green/two",
                            f"WOULD CLONE: repos/blue/new {BASE}new",
                            "DONE: dry run, 1 to clone, 1 existing, 0 blocked, 1 moved"],
                        "--dry-run")
        self.assertEqual(snapshot(self.root), before)


class Refused(Case):
    def assert_refused(self, pattern, *options, root=None):
        before = snapshot(self.temp)
        code, lines, _ = self.run_main(*options, root=root)
        self.assertEqual((code, len(lines)), (2, 1), lines)
        self.assertRegex(lines[0], pattern)
        self.assertEqual(snapshot(self.temp), before)

    def test_dry_run_in_a_new_root(self):
        self.two_projects()
        before = snapshot(self.temp)
        self.assert_run(0, [f"WOULD CLONE: repos/red/one {BASE}one",
                            f"WOULD CLONE: repos/red/two {BASE}two",
                            f"WOULD CLONE: repos/blue/three {BASE}three",
                            "DONE: dry run, 3 to clone, 0 existing, 0 blocked, 0 moved"],
                        "--dry-run")
        self.assertEqual(snapshot(self.temp), before)

    def test_root_inside_a_workspace(self):
        self.write_list("red/one")
        write(self.temp, ".fa-workspace")
        self.assert_refused("^WORKSPACE: .* is inside another workspace: ")

    def test_root_and_legacy_folder_overlap(self):
        self.write_list("red/one")
        below = self.path("old", "deep")
        os.makedirs(below)
        self.assert_refused("^WORKSPACE: .* is the legacy folder or inside it: ",
                            "--legacy", self.root)
        self.assert_refused("^WORKSPACE: .* is the legacy folder or inside it: ",
                            "--legacy", self.temp)
        self.assert_refused("^WORKSPACE: .* contains the legacy folder: ", "--legacy", below)
        if os.path.exists(self.root.upper()):  # the file system ignores case
            self.assert_refused("^WORKSPACE: .* is the legacy folder or inside it: ",
                                "--legacy", self.root.upper())

    def test_legacy_folder_next_to_the_root(self):
        self.write_list()
        os.mkdir(self.root + "-old")  # its path starts with that of the root
        self.assert_run(0, ["DONE: 0 cloned, 0 existing, 0 blocked, 0 moved, 0 failed"],
                        "--legacy", self.root + "-old")

    def test_problems_in_the_list(self):
        self.write_list("red/one", ("red/two", "https://example.com/x", "yes"))
        self.assert_refused("^LIST: row 3: url is not")

    def test_bad_usage(self):
        before = snapshot(self.temp)
        for options, message in (
                ((), "can't use .*repos.csv: can't be read"),
                (("--jobs", "0"), "--jobs"), (("--jobs", "17"), "--jobs"),
                (("--legacy", self.path("none")), "does not exist"),
                (("--legacy", ""), "does not exist")):
            code, lines, err = self.run_main(*options)
            self.assertEqual((code, lines), (2, []))
            self.assertRegex(err, message)
        self.assertEqual(self.run_main(root=self.path("none"))[0], 2)
        self.assertEqual(snapshot(self.temp), before)

    def test_as_a_program(self):
        self.remote("one")
        self.write_list("red/one")
        done = subprocess.run([sys.executable, SCRIPT, self.root], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        self.assertEqual(done.stdout.decode("utf-8").splitlines()[0], "CLONED: repos/red/one")


if __name__ == "__main__":
    unittest.main()
