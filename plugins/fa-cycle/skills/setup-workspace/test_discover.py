"""Tests for discover.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/setup-workspace

No test uses the network, a real az or a real gh.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import discover  # noqa: E402
from helpers_for_tests import run_captured  # noqa: E402

SCRIPT = os.path.join(HERE, "discover.py")
BIN = os.path.abspath(os.path.join(os.sep, "bin"))


def project(number, name=None):
    return {"id": f"00000000-0000-0000-0000-{number:012d}", "name": name or f"P{number}"}


def ado_repo(org, name, **extra):
    return dict({"name": name, "remoteUrl": f"https://{org}@dev.azure.com/{org}/P/_git/{name}",
                 "sshUrl": f"git@ssh.dev.azure.com:v3/{org}/P/{name}",
                 "isDisabled": False, "defaultBranch": "refs/heads/main"}, **extra)


def gh_repo(owner, name, **extra):
    return dict({"name": name, "url": f"https://github.com/{owner}/{name}",
                 "sshUrl": f"git@github.com:{owner}/{name}.git",
                 "isArchived": False, "isEmpty": False}, **extra)


class FakeServices:
    """Stands in for run_program. ado: {org: [(project, repos or an exception)]}."""

    def __init__(self, ado=None, gh=None):
        self.ado, self.gh, self.calls = ado or {}, gh or {}, []

    def __call__(self, command, timeout=None):
        self.calls.append(command)
        program, args = os.path.basename(command[0]), command[1:]

        def option(name):
            return args[args.index(name) + 1]

        if program == "gh":
            result = self.gh[args[2]]
        else:
            projects = self.ado[option("--org").rsplit("/", 1)[1]]
            if isinstance(projects, Exception):
                raise projects
            if args[:3] == ["devops", "project", "list"]:
                # Like some organizations, this ignores --skip.
                start = int(option("--continuation-token")) if "--continuation-token" in args else 0
                end = start + int(option("--top"))
                result = {"continuationToken": str(end) if end < len(projects) else None,
                          "value": [p for p, _ in projects[start:end]]}
            else:
                result = next(r for p, r in projects if p["id"] == option("--project"))
        if isinstance(result, Exception):
            raise result
        return result if isinstance(result, bytes) else json.dumps(result).encode("utf-8")


class Discover(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="fa-discover-")
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.out = os.path.join(folder.name, "repos.json")

    def run_main(self, services, *argv, missing=()):
        """(exit code, output lines, error output)"""
        with mock.patch.object(discover, "run_program", services), \
                mock.patch.object(discover.shutil, "which", lambda name:
                                  None if name in missing else os.path.join(BIN, name)):
            return run_captured(discover.main, ["--out", self.out, *argv])

    def written(self):
        with open(self.out, encoding="utf-8") as f:
            return json.load(f)

    def names(self):
        return [(r["source"], r["name"]) for r in self.written()["repos"]]

    def test_project_pages(self):
        for count, tokens in ((7, [None]), (100, [None]), (101, [None, "100"]),
                              (201, [None, "100", "200"])):
            with self.subTest(count=count):
                projects = [(project(n), [ado_repo("acme", f"r{n}")]) for n in range(count)]
                services = FakeServices({"acme": projects})
                code, lines, _ = self.run_main(services, "--ado", "acme")
                self.assertEqual((code, lines), (0, [f"SOURCE: ado:acme {count} repos"]))
                self.assertEqual(self.names(),
                                 sorted(("ado:acme", f"r{n}") for n in range(count)))
                listing = [c for c in services.calls if "devops" in c]
                self.assertEqual([c[c.index("--continuation-token") + 1]
                                  if "--continuation-token" in c else None
                                  for c in listing], tokens)

    def test_bad_page_tokens(self):
        for token, calls, reason in (
                ("100", 2, "az sent the same page of projects again"),
                ("1&calc", 1, "az printed unexpected data"),
                ("--debug", 1, "az printed unexpected data"),
                (100, 1, "az printed unexpected data")):
            with self.subTest(token=token):
                page = json.dumps({"continuationToken": token, "value": [project(1)]})
                # Ends the test, instead of a hang, if the paging doesn't stop.
                services = mock.Mock(side_effect=[page.encode("utf-8")] * 3)
                code, lines, _ = self.run_main(services, "--ado", "acme")
                self.assertEqual((code, lines), (1, [f"FAILED: ado:acme {reason}"]))
                self.assertEqual(services.call_count, calls)

    def test_commands(self):
        services = FakeServices({"acme": [(project(1), [])]}, {"me": []})
        self.run_main(services, "--ado", "acme", "--gh", "me")
        for call in services.calls[:2]:
            self.assertEqual(call[0], os.path.join(BIN, "az"))
            self.assertEqual(call[call.index("--detect") + 1], "false")
            self.assertIn("--only-show-errors", call)
            self.assertEqual(call[call.index("-o") + 1], "json")
            self.assertEqual(call[call.index("--org") + 1], "https://dev.azure.com/acme")
        self.assertEqual(services.calls[2:], [[
            os.path.join(BIN, "gh"), "repo", "list", "me", "--limit", "10000",
            "--json", "name,url,sshUrl,isArchived,isEmpty"]])

    def test_repo_fields(self):
        services = FakeServices(
            {"acme": [(project(1, "Zahlung für R&D"), [
                ado_repo("acme", "a"),
                ado_repo("acme", "old", isDisabled=True),
                ado_repo("acme", "new", defaultBranch=None)])]},
            {"me": [gh_repo("me", "b"), gh_repo("me", "c", isArchived=True, isEmpty=True)]})
        self.assertEqual(self.run_main(services, "--ado", "acme", "--gh", "me")[0], 0)
        data = self.written()
        self.assertEqual(data["failed"], [])
        self.assertEqual(data["repos"][0], {
            "source": "ado:acme", "org": "acme", "project": "Zahlung für R&D", "name": "a",
            "url": "https://dev.azure.com/acme/P/_git/a",
            "ssh_url": "git@ssh.dev.azure.com:v3/acme/P/a", "archived": False, "empty": False})
        self.assertEqual(data["repos"][3], {
            "source": "gh:me", "org": "me", "project": "", "name": "b",
            "url": "https://github.com/me/b", "ssh_url": "git@github.com:me/b.git",
            "archived": False, "empty": False})
        self.assertEqual([(r["archived"], r["empty"]) for r in data["repos"]],
                         [(False, False), (False, True), (True, False),
                          (False, False), (True, True)])
        with open(self.out, "rb") as f:
            self.assertIn("für".encode("utf-8"), f.read())

    def test_project_name_is_in_no_argument(self):
        services = FakeServices({"acme": [(project(1, "R&D"), [ado_repo("acme", "a")])]})
        self.assertEqual(self.run_main(services, "--ado", "acme")[0], 0)
        self.assertEqual(self.written()["repos"][0]["project"], "R&D")
        self.assertEqual([a for c in services.calls for a in c if "R&D" in a], [])

    def test_project_id_that_is_not_an_id_is_not_passed_on(self):
        services = FakeServices({"acme": [({"id": "1&calc", "name": "P"}, [])]})
        code, lines, _ = self.run_main(services, "--ado", "acme")
        self.assertEqual((code, lines), (1, ["FAILED: ado:acme az printed unexpected data"]))
        self.assertEqual([a for c in services.calls for a in c if "calc" in a], [])

    def test_one_failing_organization_keeps_the_others(self):
        good = [(project(1), [ado_repo("good", "a")])]
        bad = discover.SourceFailed("ERROR: no access")
        code, lines, _ = self.run_main(FakeServices({"bad": bad, "good": good}, {"me": []}),
                                       "--ado", "bad", "good", "--gh", "me")
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["FAILED: ado:bad ERROR: no access", "SOURCE: ado:good 1 repos",
                                 "SOURCE: gh:me 0 repos"])
        self.assertEqual(self.names(), [("ado:good", "a")])
        self.assertEqual(self.written()["failed"],
                         [{"source": "ado:bad", "reason": "ERROR: no access"}])

        fixed = FakeServices({"bad": [(project(2), [ado_repo("bad", "b")])]})
        self.assertEqual(self.run_main(fixed, "--ado", "bad")[0], 0)
        self.assertEqual(self.names(), [("ado:bad", "b"), ("ado:good", "a")])
        self.assertEqual(self.written()["failed"], [])

    def test_one_failing_project_fails_the_organization(self):
        services = FakeServices({"acme": [(project(1), [ado_repo("acme", "a")]),
                                          (project(2), discover.SourceFailed("boom"))]},
                                {"me": [gh_repo("me", "b")]})
        code, lines, _ = self.run_main(services, "--ado", "acme", "--gh", "me")
        self.assertEqual((code, lines), (1, ["FAILED: ado:acme boom", "SOURCE: gh:me 1 repos"]))
        self.assertEqual(self.names(), [("gh:me", "b")])

    def test_rerun_replaces_a_read_source_and_keeps_a_failed_one(self):
        self.run_main(FakeServices({"acme": [(project(1), [ado_repo("acme", "a")])]},
                                   {"me": [gh_repo("me", "old")]}), "--ado", "acme", "--gh", "me")
        code, _, _ = self.run_main(
            FakeServices({"acme": discover.SourceFailed("boom")}, {"ME": [gh_repo("ME", "new")]}),
            "--ado", "acme", "--gh", "ME")
        self.assertEqual(code, 1)
        self.assertEqual(self.names(), [("ado:acme", "a"), ("gh:ME", "new")])

    def test_order_does_not_depend_on_what_was_read(self):
        ado = {"acme": [(project(1, "Two"), [ado_repo("acme", "web"), ado_repo("acme", "Api")]),
                        (project(2, "one"), [ado_repo("acme", "web")])]}
        gh = {"me": [gh_repo("me", "b"), gh_repo("me", "C"), gh_repo("me", "a")]}
        self.run_main(FakeServices(ado, gh), "--gh", "me", "--ado", "acme")
        first = self.written()
        self.assertEqual([(r["source"], r["name"], r["project"]) for r in first["repos"]],
                         [("ado:acme", "Api", "Two"), ("ado:acme", "web", "one"),
                          ("ado:acme", "web", "Two"),
                          ("gh:me", "a", ""), ("gh:me", "b", ""), ("gh:me", "C", "")])
        ado["acme"].reverse()
        for argv in (("--ado", "acme"), ("--gh", "me")):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(FakeServices(ado, gh), *argv)[0], 0)
                self.assertEqual(self.written(), first)

    def test_a_source_given_twice_is_read_once(self):
        code, lines, _ = self.run_main(FakeServices(gh={"me": [gh_repo("me", "a")]}),
                                       "--gh", "me", "ME", "--gh", "me")
        self.assertEqual((code, lines), (0, ["SOURCE: gh:me 1 repos"]))

    def test_missing_program_fails_only_its_sources(self):
        services = FakeServices({"acme": []}, {"me": [gh_repo("me", "a")]})
        code, lines, _ = self.run_main(services, "--ado", "acme", "--gh", "me", missing=["az"])
        self.assertEqual((code, lines),
                         (1, ["FAILED: ado:acme az not found", "SOURCE: gh:me 1 repos"]))
        code, lines, _ = self.run_main(services, "--gh", "me", missing=["gh"])
        self.assertEqual((code, lines), (1, ["FAILED: gh:me gh not found"]))

    def test_program_in_the_current_folder_is_not_used(self):
        with mock.patch.object(discover.shutil, "which", return_value=os.path.join(".", "az.cmd")):
            with self.assertRaisesRegex(discover.SourceFailed, "^az not found$"):
                discover.find_program("az")

    def test_github_limit(self):
        for count, expected in ((9999, 0), (10000, 1)):
            with self.subTest(count=count):
                services = FakeServices(gh={"me": [gh_repo("me", f"r{n}") for n in range(count)]})
                code, lines, _ = self.run_main(services, "--gh", "me")
                self.assertEqual(code, expected)
        self.assertEqual(lines, ["FAILED: gh:me limit reached"])

    def test_unexpected_output_fails_the_source(self):
        for output in (b"", b"{", b"null", b'{"value": []}', b"[1]", b'[{"name": "a"}]',
                       b"[" * 100000):
            with self.subTest(output=output[:20]):
                code, lines, _ = self.run_main(FakeServices(gh={"me": output}), "--gh", "me")
                self.assertEqual(code, 1)
                self.assertRegex(lines[0], "^FAILED: gh:me gh printed ")

    def test_unusable_out_file_is_left_as_it_is(self):
        repo = {"source": "gh:me", "name": "a"}
        for content in (b"", b'{"repos": [', b"[]", b'{"repos": []}', b"\xff\xfe",
                        json.dumps({"repos": [repo], "failed": []}).encode()):
            with self.subTest(content=content):
                with open(self.out, "wb") as f:
                    f.write(content)
                services = FakeServices(gh={"me": []})
                code, lines, err = self.run_main(services, "--gh", "me")
                self.assertEqual((code, lines, services.calls), (2, [], []))
                self.assertIn("repos.json", err)
                with open(self.out, "rb") as f:
                    self.assertEqual(f.read(), content)

    def test_out_that_is_no_file(self):
        os.mkdir(self.out)
        self.assertEqual(self.run_main(FakeServices(gh={"me": []}), "--gh", "me")[0], 2)
        self.out = os.path.join(self.folder, "none", "repos.json")
        self.assertEqual(self.run_main(FakeServices(gh={"me": []}), "--gh", "me")[0], 2)

    def test_out_that_cant_be_written(self):
        self.run_main(FakeServices(gh={"me": [gh_repo("me", "old")]}), "--gh", "me")
        with open(self.out, "rb") as f:
            before = f.read()
        with mock.patch.object(discover.os, "replace", side_effect=OSError("locked")):
            code, lines, err = self.run_main(FakeServices(gh={"me": [gh_repo("me", "new")]}),
                                             "--gh", "me")
        self.assertEqual((code, lines), (2, ["SOURCE: gh:me 1 repos"]))
        self.assertIn(f"can't write {self.out}: locked", err)
        with open(self.out, "rb") as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(os.listdir(self.folder), ["repos.json"])

    def test_bad_usage(self):
        for argv in ((), ("--ado",), ("--ado", "a b"), ("--ado", "a&b"), ("--gh", "a/b"),
                     ("--gh", ""), ("--gh", "me\n"), ("--ado=-x",), ("--ado", "https://x")):
            with self.subTest(argv=argv):
                services = FakeServices()
                self.assertEqual(self.run_main(services, *argv)[0], 2)
                self.assertEqual(services.calls, [])
                self.assertFalse(os.path.exists(self.out))

    def test_script_starts(self):
        done = subprocess.run([sys.executable, SCRIPT, "--out", self.out], capture_output=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"at least one --ado or --gh", done.stderr)


class RunProgram(unittest.TestCase):
    def run_python(self, code, **options):
        return discover.run_program([sys.executable, "-c", code], **options)

    def fails(self, reason, code, **options):
        with self.assertRaises(discover.SourceFailed) as caught:
            self.run_python(code, **options)
        self.assertEqual(str(caught.exception), reason)

    def test_output(self):
        self.assertEqual(self.run_python("import sys; sys.stderr.write('x'); print(1)").strip(),
                         b"1")

    def test_reason_is_the_first_non_empty_error_line(self):
        self.fails("ERROR: one", r"import sys; sys.exit('\n  \n ERROR: one \ntwo')")
        self.fails("exit code 3", "import sys; sys.exit(3)")

    def test_program_that_cant_be_started(self):
        with self.assertRaisesRegex(discover.SourceFailed, "^can't be started: "):
            discover.run_program([os.path.join(HERE, "no-such-program")])

    def test_timeout_also_when_a_child_goes_on(self):
        child = "import time; time.sleep(15)"
        start = time.monotonic()
        self.fails("timed out after 1 seconds",
                   f"import subprocess, sys; subprocess.run([sys.executable, '-c', '{child}'])",
                   timeout=1)
        self.assertLess(time.monotonic() - start, 10)

    def check_child_is_stopped(self, expected, interrupt):
        """interrupt is called with the real wait and the program, once the child runs."""
        folder = tempfile.TemporaryDirectory(prefix="fa-discover-")
        self.addCleanup(folder.cleanup)
        beats = os.path.join(folder.name, "beats")
        child = ("import sys, time\n"
                 "with open(sys.argv[1], 'wb', buffering=0) as f:\n"
                 "    for _ in range(300):\n"
                 "        f.write(b'x')\n"
                 "        time.sleep(0.1)\n")
        program = "import subprocess, sys; subprocess.run([sys.executable, '-c', *sys.argv[1:]])"
        real, waits = subprocess.Popen.wait, []

        def wait(process, timeout=None):
            waits.append(timeout)
            if len(waits) > 1:
                return real(process, timeout)
            deadline = time.monotonic() + 60
            while not (os.path.exists(beats) and os.path.getsize(beats)):
                self.assertLess(time.monotonic(), deadline, "the child did not start")
                time.sleep(0.05)
            return interrupt(real, process, timeout)

        with mock.patch.object(subprocess.Popen, "wait", wait), self.assertRaises(expected):
            discover.run_program([sys.executable, "-c", program, child, beats], timeout=1)
        time.sleep(0.5)
        size = os.path.getsize(beats)
        time.sleep(1)
        self.assertEqual(os.path.getsize(beats), size, "the child still runs")
        self.assertLess(size, 300)  # it did not just end by itself

    def test_timeout_stops_the_child(self):
        self.check_child_is_stopped(discover.SourceFailed,
                                    lambda wait, process, timeout: wait(process, timeout))

    def test_ctrl_c_stops_the_child(self):
        def ctrl_c(*_):
            raise KeyboardInterrupt
        self.check_child_is_stopped(KeyboardInterrupt, ctrl_c)

    def test_time_limit_and_no_shell(self):
        with mock.patch.object(discover.subprocess, "Popen") as popen:
            popen.return_value.wait.return_value = 0
            discover.run_program(["az"])
        self.assertEqual(popen.call_args[0], (["az"],))
        popen.return_value.wait.assert_called_once_with(timeout=300)
        self.assertNotIn("shell", popen.call_args[1])

    def test_output_in_the_code_page_of_the_system(self):
        with mock.patch.object(discover.locale, "getpreferredencoding", return_value="cp1252"):
            self.assertEqual(discover._decode("für".encode("cp1252")), "für")
        self.assertEqual(discover._decode("für".encode("utf-8")), "für")


class WriteJson(unittest.TestCase):
    def test_failure_keeps_the_old_file_and_no_temporary_one(self):
        with tempfile.TemporaryDirectory(prefix="fa-discover-") as folder:
            path = os.path.join(folder, "a.json")
            discover.write_json(path, {"a": "ü"})
            with mock.patch.object(discover.os, "replace", side_effect=OSError("locked")):
                with self.assertRaises(OSError):
                    discover.write_json(path, {})
            self.assertEqual(os.listdir(folder), ["a.json"])
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"a": "ü"})


class Urls(unittest.TestCase):
    def test_strip_user(self):
        for url, expected in (
                ("https://user:secret@dev.azure.com/o/p/_git/r", "https://dev.azure.com/o/p/_git/r"),
                ("https://token@github.com/o/r", "https://github.com/o/r"),
                ("HTTP://u:p@ss@host/r", "HTTP://host/r"),
                ("https://u:p#a?b@host/r", "https://host/r"),
                ("https://github.com/o/r@2", "https://github.com/o/r@2"),
                ("git@github.com:o/r.git", "git@github.com:o/r.git"),
                ("ssh://git@github.com/o/r", "ssh://git@github.com/o/r"),
                ("", "")):
            with self.subTest(url=url):
                self.assertEqual(discover.strip_user(url), expected)

    def check(self, key, *urls):
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(discover.repo_key(url), key)

    def test_ado_forms(self):
        self.check("ado/acme/my shop/web api",
                   "https://dev.azure.com/acme/My%20Shop/_git/Web%20API",
                   "https://dev.azure.com/acme/My Shop/_git/Web API/",
                   "https://acme@dev.azure.com/acme/My%20Shop/_git/Web%20API",
                   "https://user:secret@dev.azure.com/Acme/my%20shop/_git/web%20api",
                   "https://acme.visualstudio.com/My%20Shop/_git/Web%20API",
                   "https://ACME.VisualStudio.com/DefaultCollection/My%20Shop/_git/Web%20API/",
                   "git@ssh.dev.azure.com:v3/acme/My%20Shop/Web%20API",
                   "acme@vs-ssh.visualstudio.com:v3/acme/My%20Shop/Web%20API",
                   "Acme@VS-SSH.visualstudio.com:v3/Acme/My%20Shop/Web%20API/")

    def test_ado_forms_without_project(self):
        self.check("ado/acme/shop/shop",
                   "https://dev.azure.com/acme/_git/Shop",
                   "https://acme@dev.azure.com/acme/_git/Shop/",
                   "https://acme.visualstudio.com/_git/Shop",
                   "https://acme.visualstudio.com/DefaultCollection/_git/Shop",
                   "https://dev.azure.com/acme/Shop/_git/Shop",
                   "git@ssh.dev.azure.com:v3/acme/Shop/Shop")

    def test_ado_keeps_dot_git(self):
        self.check("ado/acme/p/r.git", "https://dev.azure.com/acme/p/_git/r.git")

    def test_github_forms(self):
        self.check("github/acme/web.api",
                   "https://github.com/Acme/Web.API", "https://github.com/acme/web.api.git",
                   "https://github.com/acme/web.api.git/", "https://token@github.com/acme/web.api",
                   "git@github.com:acme/web.api", "git@github.com:acme/web.api.git",
                   "ssh://git@github.com/acme/web.api", "ssh://git@github.com/acme/web.api.git",
                   " https://github.com/acme/web.api\n")

    def test_anything_else(self):
        self.check(None, "", "x", "C:/repos/a", "../a", "https://github.com", "https://github.com/a",
                   "https://github.com/a/b/c", "https://github.com/a/.git", "https://github.com//b",
                   "https://github.com/a/b%2Fc", "https://github.com/a/b?tab=readme",
                   "https://github.com:a/b", "git@github.com/a/b", "ssh://git@github.com:a/b",
                   "https://gitlab.com/a/b", "https://github.com.evil.com/a/b",
                   "https://dev.azure.com/acme", "https://dev.azure.com/acme/p",
                   "https://dev.azure.com/acme/_git", "https://dev.azure.com/acme/p/x/_git/r",
                   "https://dev.azure.com/acme/p/_git/r/x", "https://dev.azure.com/_git/r",
                   "https://visualstudio.com/p/_git/r", "git@ssh.dev.azure.com:v3/acme/r",
                   "git@ssh.dev.azure.com:v3/acme/p/r/x",
                   "vs-ssh.visualstudio.com:v3/acme/p/r",
                   "acme@vs-ssh.visualstudio.com:v3/acme/r")


if __name__ == "__main__":
    unittest.main()
