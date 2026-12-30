"""Tests for oncall.py. Run: python3 -m unittest discover -s plugins/fa-general/skills/oncall-setup"""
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
SCRIPT = os.path.join(HERE, "oncall.py")
sys.path.insert(0, HERE)
from oncall import BadConfig, NoConfig, load_config, main, write_json  # noqa: E402


class ConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = os.path.join(tmp.name, "new", "data")
        self.file = os.path.join(self.data, "oncall.json")
        self.repo = os.path.join(tmp.name, "repo")
        os.mkdir(self.repo)
        self.config = {
            "version": 1,
            "alert_channels": [{"id": "C1", "name": "alarmes-été-警报"}],
            "dm_user": {"id": "U1", "name": "Ann"},
            "handoff_channel": {"id": "C2", "name": "handoff"},
            "schedule": "*/5 7-18 * * *",
            "alert_sources": ["grafana", "datadog"],
            "repos": [self.repo],
        }

    def run_main(self, *args, stdin=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--data", self.data] + list(args), stdin=io.StringIO(stdin))
        return code, out.getvalue()

    def save(self, **changes):
        return self.run_main("config", "set", stdin=json.dumps(dict(self.config, **changes)))

    def content(self):
        with open(self.file, "rb") as f:
            return f.read()

    def assert_refused(self, text, *starts):
        """`config set` refuses the text with exactly these problems and changes nothing."""
        before = self.content()
        code, out = self.run_main("config", "set", stdin=text)
        self.assertEqual(code, 2, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), len(starts), out)
        for line, start in zip(lines, starts):
            self.assertTrue(line.startswith(f"CONFIG: {start}"), out)
        self.assertEqual(self.content(), before)
        self.assertEqual(os.listdir(self.data), ["oncall.json"])

    def test_set_and_show_as_a_process(self):
        # An ASCII locale stands in for Windows, where the default isn't UTF-8 either.
        env = dict(os.environ, PYTHONIOENCODING="ascii", PYTHONUTF8="0")

        def run(*args, data=b""):
            r = subprocess.run((sys.executable, SCRIPT, "--data", self.data) + args,
                               input=data, capture_output=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout.decode("utf-8")

        text = json.dumps(self.config, ensure_ascii=False).encode("utf-8")
        self.assertEqual(run("config", "set", data=text).strip(), f"SAVED: {self.file}")
        shown = run("config", "show")
        self.assertEqual(json.loads(shown), self.config)
        self.assertIn('\n  "version": 1', shown.replace("\r\n", "\n"))
        self.assertIn("alarmes-été-警报", shown)

    def test_byte_order_mark_is_accepted(self):
        code, out = self.run_main("config", "set", stdin="\ufeff" + json.dumps(self.config))
        self.assertEqual(code, 0, out)
        self.assertEqual(load_config(self.data), self.config)

    def test_optional_values(self):
        code, out = self.save(handoff_channel=None, repos=[], alert_sources=["datadog"])
        self.assertEqual(code, 0, out)
        config = load_config(self.data)
        self.assertIsNone(config["handoff_channel"])
        self.assertEqual(config["repos"], [])

    def test_repo_deleted_later(self):
        self.save()
        os.rmdir(self.repo)
        code, out = self.run_main("config", "show")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out), self.config)

    def test_bad_values(self):
        self.save()
        entry = {"id": "C1", "name": "a"}
        for key, values in {
            "version": (2, "1", True, 1.0, None),
            "alert_channels": ([], entry, ["C1"], [{"id": "C1"}], [dict(entry, id="")],
                               [dict(entry, more=1)], [dict(entry, name="a\nb")]),
            "dm_user": (None, "U1", dict(entry, name=" "), dict(entry, id=5),
                        dict(entry, name="\ud800")),
            "handoff_channel": ("C1", {}, dict(entry, id=None)),
            "schedule": (5, "", "* * * *\n*"),
            "alert_sources": ([], "grafana", ["pagerduty"], [["grafana"]],
                              ["grafana", "grafana"]),
            "repos": (None, self.repo, [5], ["relative/path"],
                      [os.path.join(self.repo, "gone")], [SCRIPT]),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.assert_refused(json.dumps(dict(self.config, **{key: value})), key + ": ")

    def test_missing_and_unknown_keys(self):
        self.save()
        for key in self.config:
            with self.subTest(key=key):
                rest = {k: v for k, v in self.config.items() if k != key}
                self.assert_refused(json.dumps(rest), f"{key}: is missing")
        self.assert_refused(json.dumps(dict(self.config, extra=1)), "extra: unknown key")
        self.assert_refused(json.dumps(dict(self.config, **{"a\nSAVED: b": 1})), "a SAVED: b: unknown")

    def test_every_problem_is_listed(self):
        self.save()
        self.assert_refused(json.dumps(dict(self.config, version=2, schedule="60 24 * * *")),
                            "version: ", "schedule: minute", "schedule: hour")

    def test_missing_folder_is_listed_with_the_other_problems(self):
        self.save()
        gone = os.path.join(self.repo, "gone")
        config = dict(self.config, schedule="* * * *", repos=["relative", self.repo, gone], extra=1)
        self.assert_refused(json.dumps(config), "schedule: must have 5 fields",
                            "repos: item 1 must be an absolute path",
                            f"repos: no such folder: {gone}", "extra: unknown key")

    def test_input_that_is_not_a_json_object(self):
        self.save()
        for text in ("", "{", "version: 1", "[" * 200000):
            with self.subTest(text=text[:10]):
                self.assert_refused(text, "input: not JSON")
        self.assert_refused("[]", "input: must be a JSON object")

    def test_schedules(self):
        for schedule in ("*/5 7-18 * * *", "*/10 7-18 * * 1-5", "0,30 8 * * *",
                         "0-59/15 0,12-23 1-31 1-12 0-7"):
            with self.subTest(schedule=schedule):
                code, out = self.save(schedule=schedule)
                self.assertEqual(code, 0, out)
        for schedule in ("* * * *", "* * * * * *", "*/0 * * * *", "60 * * * *", "* 18-7 * * *",
                         "* * * * MON", "* 24 * * *", "* * 0 * *", "* * * 13 *", "* * * * 8",
                         "5/10 * * * *", "1, * * * *", "-1 * * * *", "*-5 * * * *", "٣ * * * *"):
            with self.subTest(schedule=schedule):
                self.assert_refused(json.dumps(dict(self.config, schedule=schedule)), "schedule: ")

    def test_no_config(self):
        self.assertEqual(self.run_main("config", "show"), (3, "NO CONFIG\n"))
        with self.assertRaises(NoConfig):
            load_config(self.data)

    def test_show_a_file_that_is_not_valid(self):
        self.save()
        write_json(self.file, dict(self.config, version=2))
        self.assertEqual(self.run_main("config", "show"),
                         (2, "CONFIG: version: must be the number 1\n"))
        with open(self.file, "wb") as f:
            f.write(b'{"version": "\xff')
        code, out = self.run_main("config", "show")
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("CONFIG: oncall.json: not JSON"), out)
        with self.assertRaises(BadConfig):
            load_config(self.data)

    def test_failed_write_keeps_the_old_file(self):
        self.save()
        before = self.content()
        with mock.patch("oncall.os.replace", side_effect=PermissionError("in use")):
            code, out = self.save(repos=[])
        self.assertEqual((code, out), (1, "ERROR: in use\n"))
        self.assertEqual(self.content(), before)
        self.assertEqual(os.listdir(self.data), ["oncall.json"])


if __name__ == "__main__":
    unittest.main()
