"""Tests for run.py of fa-general's evals-connectors. Run: python3 -m unittest discover -s scripts"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "plugins", "fa-general")
SCRIPT = os.path.join(PLUGIN, "evals-connectors", "run.py")
spec = importlib.util.spec_from_file_location("evals_connectors_run", SCRIPT)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

# Stands in for `claude`: notes what it was given, and exits with 7.
FAKE = """
import json, os, sys
copy = sys.argv[4]
files = [os.path.relpath(os.path.join(d, f), copy) for d, _, fs in os.walk(copy) for f in fs]
with open(os.path.join(copy, ".mcp.json"), encoding="utf-8") as f:
    servers = json.load(f)["mcpServers"]
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump({"args": sys.argv[2:], "files": files, "servers": servers}, f)
sys.exit(7)
"""


class Run(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="fa-evc-")
        self.addCleanup(d.cleanup)
        self.temp = os.path.join(d.name, "temp")
        os.mkdir(self.temp)
        self.seen = os.path.join(d.name, "seen.json")
        self.claude = [sys.executable, "-c", FAKE, self.seen]
        patcher = mock.patch.object(tempfile, "tempdir", self.temp)
        patcher.start()
        self.addCleanup(patcher.stop)

    def main(self, *extra):
        self.assertEqual(run.main(list(extra), claude=self.claude), 7)
        self.assertEqual(os.listdir(self.temp), [])
        with open(self.seen, encoding="utf-8") as f:
            return json.load(f)

    def test_runs_a_copy_that_declares_both_servers(self):
        seen = self.main("--case", "x")
        self.assertEqual(seen["args"][:2], ["plugin", "eval"])
        self.assertTrue(os.path.realpath(seen["args"][2]).startswith(os.path.realpath(self.temp)))
        self.assertEqual(seen["args"][-2:], ["--case", "x"])
        self.assertEqual(sorted(seen["servers"]), ["grafana", "slack"])
        self.assertIn(os.path.join(".claude-plugin", "plugin.json"), seen["files"])
        for path in seen["files"]:
            self.assertFalse({"results", "__pycache__"} & set(path.split(os.sep)), path)

    def test_results_stay_when_the_copy_is_deleted(self):
        args = self.main()["args"]
        folder = args[args.index("--output-dir") + 1]
        self.assertEqual(os.path.dirname(folder),
                         os.path.join(os.path.dirname(os.path.realpath(SCRIPT)), "results"))

    def test_keeps_the_callers_output_dir(self):
        for extra in (["--output-dir", "x"], ["--output-dir=x"]):
            args = self.main(*extra)["args"]
            self.assertEqual(sum(a.startswith("--output-dir") for a in args), 1)

    def test_sees_every_form_of_a_bash_grant(self):
        for extra in (["--allow-tools", "Bash"], ["--allow-tools=Bash"], ["--allow-tools", "Bash(git:*)"],
                      ["--case", "x", "--allow-tools", "Write", "Bash", "--runs", "2"],
                      ["--allow-tools", "Write,Bash"]):
            self.assertTrue(run.grants_bash(extra), extra)
        for extra in ([], ["--case", "Bash"], ["--allow-tools", "Write"], ["--disallow-tools", "Bash"],
                      ["--allow-tools", "Write", "--case", "Bash"]):
            self.assertFalse(run.grants_bash(extra), extra)

    def test_knows_the_folders_that_the_sandbox_blocks(self):
        for folder in ("/tmp", "/tmp/x", "/var/tmp/x", "/dev/shm"):
            self.assertTrue(run.is_read_only(folder), folder)
        for folder in ("/srv/evaltmp", "/tmpfs", "/home/me/tmp"):
            self.assertFalse(run.is_read_only(folder), folder)

    def test_refuses_bash_where_the_sandbox_blocks_the_temporary_folder(self):
        def main(platform, blocked, *extra):
            errors = io.StringIO()
            with mock.patch.object(run.sys, "platform", platform), \
                    mock.patch.object(run, "is_read_only", lambda folder: blocked), \
                    mock.patch.object(run, "make_copy", lambda folder: folder), \
                    mock.patch.object(run, "run", lambda command: 7), \
                    contextlib.redirect_stderr(errors):
                return run.main(list(extra), claude=self.claude), errors.getvalue()
        bash = ("--allow-tools", "Bash")
        code, errors = main("linux", True, *bash)
        self.assertEqual(code, 1)
        self.assertIn("TMPDIR=/srv/evaltmp", errors)
        self.assertEqual(os.listdir(self.temp), [])
        self.assertEqual(main("linux", True), (7, ""))
        self.assertEqual(main("linux", False, *bash), (7, ""))
        self.assertEqual(main("darwin", True, *bash), (7, ""))

    def test_a_started_server_fails(self):
        server = self.main()["servers"]["slack"]
        with open(os.devnull, "w") as null:
            process = run.subprocess.run([server["command"], *server["args"]], stderr=null)
        self.assertNotEqual(process.returncode, 0)

    def test_deletes_the_copy_when_interrupted(self):
        def interrupted(command):
            self.assertNotEqual(os.listdir(self.temp), [])
            raise KeyboardInterrupt
        with mock.patch.object(run, "run", interrupted), self.assertRaises(KeyboardInterrupt):
            run.main([], claude=self.claude)
        self.assertEqual(os.listdir(self.temp), [])

    def test_ends_the_evals_when_interrupted(self):
        started = []

        class Interrupted(run.subprocess.Popen):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                started.append(self)
                self.waits = 0

            def wait(self, timeout=None):
                self.waits += 1
                if self.waits == 1:
                    raise KeyboardInterrupt
                return super().wait(timeout)
        with mock.patch.object(run.subprocess, "Popen", Interrupted), \
                mock.patch.object(run, "STOP_WAIT", 0.1), self.assertRaises(KeyboardInterrupt):
            run.run([sys.executable, "-c", "import time; time.sleep(60)"])
        self.assertIsNotNone(started[0].returncode)

    def test_the_plugin_itself_declares_no_server(self):
        self.assertFalse(os.path.exists(os.path.join(PLUGIN, ".mcp.json")))
        with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            self.assertNotIn("mcpServers", json.load(f))


if __name__ == "__main__":
    unittest.main()
