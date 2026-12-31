"""Tests for oncall.py. Run: python3 -m unittest discover -s plugins/fa-general/skills/oncall-setup"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "oncall.py")
sys.path.insert(0, HERE)
import oncall  # noqa: E402
from oncall import (BadConfig, NoConfig, NoProgram, find_program, iso_time,  # noqa: E402
                    load_config, load_state, locked, main, monitor_id, parse_title, write_json)

REAL_REPLACE, REAL_RENAME = os.replace, os.rename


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
            "slack_url": "https://example.slack.com",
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
            "slack_url": (5, "", "example", "http://example.slack.com", "https://slack.com",
                          "https://app.slack.com", "https://example.slack.com/archives/C1",
                          "https://example.slack.com.example.org", "https://example.slack.com\n"),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.assert_refused(json.dumps(dict(self.config, **{key: value})), key + ": ")

    def test_slack_url(self):
        for url in (None, "https://example.slack.com", "https://example.slack.com/",
                    "https://a-b.enterprise.slack.com", "https://example.slack-gov.com"):
            with self.subTest(url=url):
                code, out = self.save(slack_url=url)
                self.assertEqual(code, 0, out)
                self.assertEqual(load_config(self.data)["slack_url"], url)
        del self.config["slack_url"]  # settings of an earlier version
        self.assertEqual(self.save()[0], 0)
        self.assertEqual(load_config(self.data), self.config)

    def test_missing_and_unknown_keys(self):
        self.save()
        for key in set(self.config) - {"slack_url"}:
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

    def test_schedule_with_other_spaces(self):
        self.assertEqual(self.save(schedule=" */5  7-18 * * * ")[0], 0)
        for schedule in ("*/5\u00a07-18 * * *", "*/5 7-18 * * *\u00a0", "*/5 7-18\u2009* * *"):
            with self.subTest(schedule=schedule):
                self.assert_refused(json.dumps(dict(self.config, schedule=schedule)),
                                    "schedule: must have only plain spaces")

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

    def test_write_while_the_file_is_read(self):
        """Windows refuses to replace a file that another process has open."""
        self.save()
        replace = mock.Mock(side_effect=[PermissionError("in use"), PermissionError("in use"),
                                         mock.DEFAULT], wraps=REAL_REPLACE)
        with mock.patch("oncall.os.replace", replace):
            code, out = self.save(repos=[])
        self.assertEqual(code, 0, out)
        self.assertEqual(load_config(self.data)["repos"], [])
        self.assertEqual(os.listdir(self.data), ["oncall.json"])


NOW = 1767000000.0
DAY = 24 * 3600
GRAFANA = "https://grafana.example/alerting/grafana/%s/view?orgId=1"
DATADOG = "https://datadog.example/monitors/%s?event_id=%s&from_ts=1767000000000"

ANALYSIS = {"cause": "été", "confidence": "medium", "evidence": ["log line"],
            "impact": "slow pages", "next_steps": ["restart"], "not_checked": []}


class ShiftTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = tmp.name
        self.file = os.path.join(self.data, "oncall-state.json")
        self.lock = os.path.join(self.data, "oncall.lock")
        self.configure("C1", "C2")

    def configure(self, *channels, **more):
        write_json(os.path.join(self.data, "oncall.json"), {
            "version": 1,
            "alert_channels": [{"id": c, "name": c} for c in channels],
            "dm_user": {"id": "U1", "name": "Ann"},
            "handoff_channel": None,
            "schedule": "*/5 7-18 * * *",
            "alert_sources": ["grafana"],
            "repos": [],
            **more,
        })

    def run_main(self, *args, stdin="", now=NOW):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--data", self.data] + list(args), stdin=io.StringIO(stdin), now=now)
        return code, out.getvalue()

    def start(self, now=NOW):
        code, out = self.run_main("start", now=now)
        self.assertEqual(code, 0, out)
        return out

    def message(self, after, text, url="", **changes):
        """A message `after` seconds after NOW."""
        return dict({"channel": "C1", "ts": f"{NOW + after:.6f}", "text": text,
                     "link": f"https://slack.example/{after}", "monitor_url": url,
                     "alert": True}, **changes)

    def ingest(self, *messages, now=NOW):
        """The printed lines, each without its key."""
        code, out = self.run_main("ingest", stdin=json.dumps(messages), now=now)
        self.assertEqual(code, 0, out)
        return [re.sub(r"^(\w+:) [0-9a-f]{10} ", r"\1 ", line) for line in out.splitlines()]

    def alerts(self):
        return list(load_state(self.data)["alerts"].values())

    def alert(self):
        entry, = self.alerts()
        return entry

    def change_alert(self, **changes):
        """Stand in for the commands that investigate an alert."""
        state = load_state(self.data)
        entry, = state["alerts"].values()
        entry.update(changes)
        write_json(self.file, state)

    def content(self):
        with open(self.file, "rb") as f:
            return f.read()

    def cursors(self):
        code, out = self.run_main("cursors")
        self.assertEqual(code, 0, out)
        return out.splitlines()

    # Shift

    def test_start_continue_stop(self):
        self.assertRegex(self.start(), r"^SHIFT: started 20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d\n$")
        self.assertEqual(self.cursors(), ["CURSOR: C1 1767000000.000000",
                                          "CURSOR: C2 1767000000.000000"])
        started = self.start(now=NOW + 60)
        self.assertTrue(started.startswith("SHIFT: continued "), started)
        self.assertEqual(self.cursors()[0], "CURSOR: C1 1767000000.000000")
        self.assertEqual(load_state(self.data)["shift"], {"started": NOW, "stopped": None})
        for after in (70, 80):  # stopping twice keeps the first time
            self.assertEqual(self.run_main("stop", now=NOW + after), (0, "SHIFT: stopped\n"))
            self.assertEqual(load_state(self.data)["shift"],
                             {"started": NOW, "stopped": NOW + 70})
        self.assertTrue(self.start(now=NOW + 90).startswith("SHIFT: started "))
        self.assertEqual(self.cursors(), ["CURSOR: C1 1767000090.000000",
                                          "CURSOR: C2 1767000090.000000"])

    def test_channel_added_during_a_shift(self):
        self.start()
        self.configure("C1", "C3")
        self.assertEqual(self.cursors()[1], "CURSOR: C3 1767000000.000000")
        self.start(now=NOW + 60)
        self.assertEqual(self.cursors(), ["CURSOR: C1 1767000000.000000",
                                          "CURSOR: C3 1767000060.000000"])

    def test_channel_added_without_start_misses_nothing(self):
        self.start()
        self.configure("C1", "C3")
        self.assertEqual(self.ingest(self.message(-1, "old", channel="C3"),
                                     self.message(1, "fresh", channel="C3")), ["NEW: fresh"])

    def test_new_shift_removes_old_resolved_alerts(self):
        self.start()
        self.ingest(self.message(1, "[FIRING:1] old"), self.message(2, "[RESOLVED] old"),
                    self.message(3, "[FIRING:1] open"),
                    self.message(DAY, "[FIRING:1] recent"), self.message(DAY + 1, "[RESOLVED] recent"))
        self.start(now=NOW + 7 * DAY + 60)
        self.assertEqual(len(self.alerts()), 3)  # not while a shift is active
        self.run_main("stop")
        self.start(now=NOW + 7 * DAY + 60)
        self.assertEqual([a["title"] for a in self.alerts()], ["open", "recent"])

    def test_no_shift(self):
        for command in ("cursors", "ingest"):
            self.assertEqual(self.run_main(command, stdin="[]"), (3, "NO SHIFT\n"))
        self.start()
        self.run_main("stop")
        for command in ("cursors", "ingest"):
            self.assertEqual(self.run_main(command, stdin="[]"), (3, "NO SHIFT\n"))

    def test_no_config(self):
        os.remove(os.path.join(self.data, "oncall.json"))
        for command in ("start", "cursors", "ingest"):
            self.assertEqual(self.run_main(command, stdin="[]"), (3, "NO CONFIG\n"))

    # Messages

    def test_new_alert(self):
        self.start()
        text = "\n[FIRING:1] High CPU (web-1 prod)\nCPU is above 90 %"
        message = self.message(1, text, GRAFANA % "r1")
        code, out = self.run_main("ingest", stdin="\ufeff" + json.dumps([message]))
        self.assertEqual(code, 0, out)
        entry = self.alert()
        self.assertRegex(entry["key"], r"^[0-9a-f]{10}$")
        self.assertEqual(out, f"NEW: {entry['key']} High CPU\n")
        self.assertEqual(entry, {
            "key": entry["key"], "title": "High CPU", "text": text, "channel": "C1",
            "link": message["link"], "monitor_url": message["monitor_url"],
            "first_ts": message["ts"], "fired_ts": message["ts"], "last_ts": message["ts"],
            "count": 1, "state": "pending",
            "resolved": False, "claimed_at": None, "investigated_at": None, "analysis": None})
        self.assertEqual(list(load_state(self.data)["alerts"]), [entry["key"]])

    def test_builds_a_missing_link(self):
        built = "https://example.slack.com/archives/C1/p1767000001000200"
        ts = "1767000001.000200"
        for url, changes, link in (
                ("https://example.slack.com", {"ts": ts}, built),
                ("https://example.slack.com/", {"ts": ts}, built),
                ("https://example.slack.com", {"ts": ts, "link": " "}, built),
                ("https://example.slack.com", {"ts": ts, "link": "https://x.example/1"},
                 "https://x.example/1"),
                ("https://example.slack.com", {"ts": "1767000001"}, ""),
                (None, {"ts": ts}, "")):
            with self.subTest(url=url, changes=changes):
                self.configure("C1", slack_url=url)
                if os.path.exists(self.file):
                    os.remove(self.file)
                self.start()
                self.ingest(self.message(1, "Slow", **dict({"link": ""}, **changes)))
                self.assertEqual(self.alert()["link"], link)

    def test_a_repeat_gets_a_link_of_its_own(self):
        self.configure("C1", slack_url="https://example.slack.com")
        self.start()
        self.ingest(self.message(1, "Slow", link=""), self.message(2, "Slow", link=""))
        self.assertEqual(self.alert()["link"],
                         "https://example.slack.com/archives/C1/p1767000002000000")

    def test_key_is_the_documented_hash(self):
        self.start()
        self.ingest(self.message(1, "Triggered: Slow  Checkout", DATADOG % (42, 1)))
        # printf 'datadog:42\nslow checkout' | sha1sum
        self.assertEqual(self.alert()["key"], "d33a57463a")

    def test_same_message_twice(self):
        self.start()
        message = self.message(1, "Slow")
        self.assertEqual(self.ingest(message, message), ["NEW: Slow"])
        self.assertEqual(self.ingest(message), [])
        self.assertEqual(self.alert()["count"], 1)

    def test_alert_without_text(self):
        self.start()
        messages = [self.message(1, "", GRAFANA % "r1"), self.message(2, " \n\t", GRAFANA % "r2"),
                    self.message(3, "Slow"), self.message(4, "\n", GRAFANA % "r1")]
        self.assertEqual(self.ingest(*messages),
                         ["NEW: (no text)", "NEW: (no text)", "NEW: Slow", "REPEAT: (no text)"])
        self.assertEqual([(a["title"], a["text"], a["count"]) for a in self.alerts()],
                         [("(no text)", "\n", 2), ("(no text)", " \n\t", 1), ("Slow", "Slow", 1)])
        self.assertEqual(self.cursors()[0], "CURSOR: C1 1767000004.000000")
        self.assertEqual(self.ingest(*messages), [])

    def test_repeat_keeps_the_latest_text(self):
        self.start()
        self.ingest(self.message(1, "[FIRING:1] Slow (a)", GRAFANA % "r1"))
        self.change_alert(state="notified", claimed_at=NOW, investigated_at=NOW)
        latest = self.message(2, "[FIRING:2] Slow (b)\nmore", GRAFANA % "r1" + "&x=2")
        self.assertEqual(self.ingest(latest), ["REPEAT: Slow"])
        entry = self.alert()
        for key in ("text", "link", "monitor_url"):
            self.assertEqual(entry[key], latest[key])
        self.assertEqual((entry["count"], entry["state"], entry["first_ts"], entry["last_ts"]),
                         (2, "notified", "1767000001.000000", "1767000002.000000"))

    def test_resolved_keeps_the_state(self):
        self.start()
        self.assertEqual(self.ingest(self.message(1, "[RESOLVED] Slow")), [])
        self.assertEqual(self.alerts(), [])
        self.ingest(self.message(2, "[FIRING:1] Slow"))
        self.assertEqual(self.ingest(self.message(3, "[RESOLVED] Slow")), ["RESOLVED: Slow"])
        entry = self.alert()
        self.assertEqual((entry["resolved"], entry["state"], entry["count"], entry["text"],
                          entry["last_ts"]),
                         (True, "pending", 1, "[FIRING:1] Slow", "1767000003.000000"))
        self.assertEqual(self.ingest(self.message(4, "[RESOLVED] Slow")), [])
        self.assertEqual(self.alert(), entry)

    def test_firing_again_before_it_was_investigated(self):
        for state in ("pending", "investigating"):
            with self.subTest(state=state):
                self.start()
                self.ingest(self.message(1, "[FIRING:1] Slow"), self.message(2, "[RESOLVED] Slow"))
                self.change_alert(state=state, claimed_at=5.0)
                self.assertEqual(self.ingest(self.message(3, "[FIRING:1] Slow")), ["REPEAT: Slow"])
                entry = self.alert()
                self.assertEqual((entry["resolved"], entry["state"], entry["count"],
                                  entry["claimed_at"]), (False, state, 2, 5.0))
                os.remove(self.file)

    def test_time_of_the_firing_that_opened_the_alert(self):
        self.start()
        fired = []
        for after, text in enumerate(("[FIRING:1] Slow", "[FIRING:1] Slow", "[RESOLVED] Slow",
                                      "[FIRING:1] Slow", "[FIRING:1] Slow"), 1):
            self.ingest(self.message(after, text))
            fired.append(self.alert()["fired_ts"])
        first, again = "1767000001.000000", "1767000004.000000"
        self.assertEqual(fired, [first, first, first, again, again])
        self.assertEqual(self.alert()["first_ts"], first)

    def test_state_file_without_the_time_of_the_firing(self):
        self.start()
        self.ingest(self.message(1, "[FIRING:1] Slow"))
        state = load_state(self.data)
        entry, = state["alerts"].values()
        del entry["fired_ts"]
        write_json(self.file, state)
        self.assertEqual(self.run_main("claim")[0], 0)
        self.assertEqual(self.ingest(self.message(2, "[FIRING:1] Slow")), ["REPEAT: Slow"])
        self.assertNotIn("fired_ts", self.alert())
        self.ingest(self.message(3, "[RESOLVED] Slow"), self.message(4, "[FIRING:1] Slow"))
        self.assertEqual(self.alert()["fired_ts"], "1767000004.000000")

    def test_firing_again_after_it_was_investigated(self):
        analysis = {"cause": "x"}
        for state, investigated, word, new_state in (
                ("notified", NOW - DAY + 1, "REFIRED", "analyzed"),
                ("analyzed", NOW - DAY + 1, "REFIRED", "analyzed"),
                ("notified", NOW - DAY, "NEW", "pending"),
                ("listed", None, "NEW", "pending")):
            with self.subTest(state=state, investigated=investigated):
                self.start()
                self.ingest(self.message(1, "[FIRING:1] Slow"), self.message(2, "[RESOLVED] Slow"))
                self.change_alert(state=state, claimed_at=5.0, investigated_at=investigated,
                                  analysis=analysis)
                self.assertEqual(self.ingest(self.message(3, "[FIRING:1] Slow")), [word + ": Slow"])
                entry = self.alert()
                self.assertEqual((entry["resolved"], entry["state"], entry["count"]),
                                 (False, new_state, 2))
                kept = (5.0, investigated, analysis) if word == "REFIRED" else (None, None, None)
                self.assertEqual((entry["claimed_at"], entry["investigated_at"],
                                  entry["analysis"]), kept)
                os.remove(self.file)

    def test_messages_in_any_order(self):
        self.start()
        self.assertEqual(self.ingest(self.message(9, "[RESOLVED] Slow"),
                                     self.message(1, "[FIRING:1] Slow")),
                         ["NEW: Slow", "RESOLVED: Slow"])
        self.assertTrue(self.alert()["resolved"])

    def test_ts_is_compared_as_a_number(self):
        self.start(now=999999999.0)
        self.assertEqual(self.ingest(self.message(0, "b", ts="1000000000.0"), self.message(0, "a", ts="999999999.5")),
                         ["NEW: a", "NEW: b"])
        # As floats these two are the same.
        self.ingest(self.message(0, "c", ts="1767000000.000000001"))
        self.assertEqual(self.ingest(self.message(0, "d", ts="1767000000.000000002")), ["NEW: d"])

    def test_cursor_moves_past_messages_that_are_not_alerts(self):
        self.start()
        self.assertEqual(self.ingest(self.message(5, "hello", alert=False),
                                     self.message(3, "", alert=False)), [])
        self.assertEqual(self.alerts(), [])
        self.assertEqual(self.cursors(), ["CURSOR: C1 1767000005.000000",
                                          "CURSOR: C2 1767000000.000000"])
        self.assertEqual(self.ingest(self.message(4, "late"),
                                     self.message(4, "other channel", channel="C2")),
                         ["NEW: other channel"])

    # Recognising the same alert

    def keys(self, *alerts):
        """The keys of (text, monitor url) pairs, taken in one after the other."""
        write_json(self.file, {"shift": None, "cursors": {}, "alerts": {}})
        self.start()
        found = []
        for after, (text, url) in enumerate(alerts, 1):
            code, out = self.run_main("ingest", stdin=json.dumps([self.message(after, text, url)]))
            self.assertEqual(code, 0, out)
            found.append(out.split()[1])
        return found

    def test_group_changes_share_one_key(self):
        url = GRAFANA % "r1"
        keys = self.keys(("[FIRING:1] High  CPU (web-1 prod)", url),
                         ("[FIRING:2, RESOLVED:1] high CPU (prod)", url),
                         ("[RESOLVED] High CPU", url))
        self.assertEqual(len(set(keys)), 1)
        self.assertTrue(self.alert()["resolved"])

    def test_datadog_pairs(self):
        for word in ("Resolved", "Recovered"):
            with self.subTest(word=word):
                keys = self.keys(("Triggered: Slow checkout", DATADOG % (42, 1)),
                                 (word + ": Slow checkout", DATADOG % (42, 2)))
                self.assertEqual(len(set(keys)), 1)
                self.assertTrue(self.alert()["resolved"])

    def test_different_alerts_have_different_keys(self):
        for alerts in (
                (("[FIRING:1] Slow", GRAFANA % "r1"), ("[FIRING:1] Slow", GRAFANA % "r2")),
                (("Triggered: Slow on a", DATADOG % (42, 1)), ("Triggered: Slow on b", DATADOG % (42, 1))),
                (("[FIRING:1] Errors (prod)", GRAFANA % "r1"),
                 ("[FIRING:1] Errors (staging)", GRAFANA % "r2")),
                (("High CPU (prod)", ""), ("High CPU (staging)", ""))):
            with self.subTest(alerts=alerts):
                self.assertEqual(len(set(self.keys(*alerts))), 2)

    def test_parse_title(self):
        for line, expected in {
            "[FIRING:1] High CPU (db) (prod (eu))": ("firing", "High CPU (db)"),
            "[FIRING:1] (prod)": ("firing", "(prod)"),
            "[firing:2, resolved:1] a": ("firing", "a"),
            "[Resolved] a (b)": ("resolved", "a"),
            "[RESOLVED:3]": ("resolved", ""),
            "[FIRING:1] a b)": ("firing", "a b)"),
            "[FIRING:1] a (b) c": ("firing", "a (b) c"),
            "[FIRINGS] a (b)": ("firing", "[FIRINGS] a (b)"),
            "[URGENT] a (b)": ("firing", "[URGENT] a (b)"),
            "Triggered: a (b)": ("firing", "a (b)"),
            "re-triggered: a": ("firing", "a"),
            "Warn: a": ("firing", "a"),
            "No data: a": ("firing", "a"),
            "RESOLVED: a (b)": ("resolved", "a (b)"),
            "Recovered: a": ("resolved", "a"),
            "Resolved a": ("firing", "Resolved a"),
            "  Disk full: Resolved: a ": ("firing", "Disk full: Resolved: a"),
        }.items():
            with self.subTest(line=line):
                self.assertEqual(parse_title(line), expected)

    def test_monitor_id(self):
        for url, expected in {
            GRAFANA % "ab-1_x": "grafana:ab-1_x",
            "https://example.com/sub/alerting/grafana/r1/view": "grafana:r1",
            DATADOG % (42, 1): "datadog:42",
            "https://example.com/monitors/42/edit": "datadog:42",
            "https://example.com/monitors/42x": "",
            "https://example.com/alerting/grafana/r1/edit": "",
            "https://example.com/?next=/monitors/42": "",
            "http://[broken/monitors/42": "",
            "": "",
        }.items():
            with self.subTest(url=url):
                self.assertEqual(monitor_id(url), expected)

    # Bad input

    def test_bad_input_changes_nothing(self):
        self.start()
        before = self.content()
        good = self.message(1, "Slow")
        cases = [("", "not JSON"), ("{}", "must be a JSON list"), ("[" * 200000, "not JSON"),
                 ("[5]", "item 1 must be an object")]
        cases += [(json.dumps([good, {k: v for k, v in good.items() if k != key}]),
                   f"item 2 {key} is missing") for key in good]
        cases += [(json.dumps([good, dict(good, **{key: value})]), f"item 2 {key} ")
                  for key, value in (
                      ("ts", 1767000001.5), ("ts", "soon"), ("ts", "NaN"), ("ts", "-1"), ("ts", ""),
                      ("ts", "1e9"), ("ts", "1767000001000"), ("ts", "1767000001.5\n"),
                      ("channel", "C9"), ("channel", ["C1"]), ("text", None),
                      ("link", None), ("monitor_url", 5), ("alert", "true"))]
        for text, problem in cases:
            with self.subTest(text=text[-150:]):
                code, out = self.run_main("ingest", stdin=text)
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("INGEST: " + problem), out)
                self.assertEqual(out.count("\n"), 1, out)
                self.assertEqual(self.content(), before)
        self.assertFalse(os.path.exists(self.lock))

    def test_text_that_could_forge_a_line_or_break_the_file(self):
        self.start()
        code, out = self.run_main("ingest", stdin=json.dumps([
            self.message(1, "a\x1bNEW: b\ud83d\nNEW: c", "https://x/\ud800")]))
        self.assertEqual((code, out), (0, f"NEW: {self.alert()['key']} a NEW: b\ufffd\n"))
        self.assertEqual(self.alert()["text"], "a\x1bNEW: b\ufffd\nNEW: c")

    def test_damaged_state_file(self):
        for content in (b"{", b"\xff", b"[]", b"{}", b'{"shift": null, "cursors": [], "alerts": {}}'):
            with open(self.file, "wb") as f:
                f.write(content)
            for command in ("start", "stop", "cursors", "ingest", "claim", "listed k", "show k",
                            "record k", "unsent", "sent k", "failure", "status", "log"):
                with self.subTest(content=content, command=command):
                    code, out = self.run_main(*command.split(), stdin="[]")
                    self.assertEqual(code, 1, out)
                    self.assertTrue(out.startswith("ERROR: oncall-state.json: "), out)
            self.assertEqual(self.content(), content)

    def test_failed_write_prints_no_alert(self):
        self.start()
        message = self.message(1, "Slow")
        with mock.patch("oncall.os.replace", side_effect=PermissionError("in use")):
            self.assertEqual(self.run_main("ingest", stdin=json.dumps([message])),
                             (1, "ERROR: in use\n"))
        self.assertEqual(self.ingest(message), ["NEW: Slow"])

    # Claims and findings

    def fire(self, *titles):
        """Take in one new alert per title; their keys."""
        self.start()
        before = set(load_state(self.data)["alerts"])
        self.ingest(*(self.message(i, title) for i, title in enumerate(titles, 1)))
        return [a["key"] for a in self.alerts() if a["key"] not in before]

    def run_json(self, *args, now=NOW):
        code, out = self.run_main(*args, now=now)
        self.assertEqual(code, 0, out)
        return json.loads(out)

    def titles(self, *args, now=NOW):
        return [entry["title"] for entry in self.run_json(*args, now=now)]

    def record(self, key, now=NOW, **changes):
        self.assertEqual(self.run_main("record", key, stdin=json.dumps(dict(ANALYSIS, **changes)),
                                       now=now), (0, f"RECORDED: {key}\n"))

    def test_claim_is_given_out_again_after_20_minutes(self):
        self.fire("Slow")
        entry, = self.run_json("claim")
        self.assertEqual((entry["state"], entry["claimed_at"]), ("investigating", NOW))
        self.assertEqual(entry, self.alert())
        self.assertEqual(self.run_json("claim", now=NOW + 19 * 60), [])
        again, = self.run_json("claim", now=NOW + 20 * 60)
        self.assertEqual((again["key"], again["claimed_at"]), (entry["key"], NOW + 20 * 60))
        self.assertEqual(self.run_json("claim", now=NOW + 39 * 60), [])

    def test_repeats_are_claimed_once(self):
        self.start()
        message = self.message(1, "[FIRING:1] Slow")
        self.ingest(message)
        self.assertEqual(self.titles("claim"), ["Slow"])
        self.ingest(message, self.message(2, "[FIRING:1] Slow"))
        self.assertEqual(self.titles("claim"), [])

    def test_from_claim_to_sent(self):
        key, = self.fire("Slow")
        self.assertEqual(self.titles("claim"), ["Slow"])
        self.assertEqual(self.run_json("unsent"), [])
        self.run_main("stop")  # an investigation may end after the shift
        self.record(key, now=NOW + 60)
        entry, = self.run_json("unsent")
        self.assertEqual((entry["state"], entry["investigated_at"], entry["analysis"]),
                         ("analyzed", NOW + 60, ANALYSIS))
        before = self.content()
        shown = self.run_json("show", key)
        self.assertEqual({k: shown[k] for k in entry}, entry)
        self.assertEqual(self.content(), before)
        self.assertEqual(self.run_json("claim", now=NOW + DAY), [])
        self.assertEqual(self.run_main("sent", key, key), (0, f"SENT: {key}\n"))
        self.assertEqual(self.alert()["state"], "notified")
        self.assertEqual(self.run_json("unsent"), [])
        self.assertEqual(self.run_json("claim", now=NOW + DAY), [])

    def test_show_gives_utc_times_that_are_not_stored(self):
        self.start()
        self.ingest(self.message(1.9, "Slow"), self.message(3600, "Slow"))
        key = self.alert()["key"]
        shown = self.run_json("show", key)
        self.assertEqual((shown["first_seen"], shown["last_seen"]),
                         ("2025-12-29T09:20:01Z", "2025-12-29T10:20:00Z"))
        self.record(key)
        for entry in self.run_json("unsent") + self.alerts():
            self.assertFalse({"first_seen", "last_seen"} & set(entry), entry)

    def test_sent_changes_only_alerts_with_findings(self):
        slow, down = self.fire("Slow", "Down")
        self.assertEqual(self.run_main("sent", slow), (0, ""))
        self.assertEqual(self.run_json("show", slow)["state"], "pending")
        self.record(down)
        self.assertEqual(self.run_main("sent", slow, down), (0, f"SENT: {down}\n"))
        self.assertEqual(self.titles("claim"), ["Slow"])

    def test_claim_gives_the_oldest_up_to_the_limit(self):
        self.start()
        self.ingest(self.message(5, "c"), self.message(1, "b", channel="C2"))
        self.ingest(self.message(0, "a", channel="C2", ts="1767000002"), self.message(6, "d"))
        self.assertEqual(self.titles("claim", "--limit", "1"), ["b"])
        self.assertEqual(self.titles("claim", "--limit", "2"), ["a", "c"])
        self.assertEqual(self.titles("claim"), ["d"])
        for limit in ("0", "-1", "x"):
            with self.subTest(limit=limit), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as caught:
                self.run_main("claim", "--limit", limit)
            self.assertEqual(caught.exception.code, 2)

    def test_claim_of_four_and_five(self):
        self.fire(*"abcd")
        self.assertEqual(self.titles("claim"), list("abcd"))
        os.remove(self.file)
        self.fire(*"abcde")
        self.assertEqual(self.titles("claim"), list("abcd"))
        self.assertEqual(self.titles("claim"), ["e"])

    def test_storm(self):
        for listed in (False, True):
            with self.subTest(listed=listed):
                keys = self.fire(*"abcdef")
                found = self.run_json("claim")
                self.assertEqual(found["storm"], [{"key": keys[4], "title": "e"},
                                                  {"key": keys[5], "title": "f"}])
                self.assertEqual([a["title"] for a in found["alerts"]], list("abcd"))
                self.assertEqual({a["state"] for a in found["alerts"]}, {"investigating"})
                if listed:  # the first alert is being investigated, so it isn't listed
                    self.assertEqual(self.run_main("listed", keys[0], *keys[4:]),
                                     (0, f"LISTED: {keys[4]}\nLISTED: {keys[5]}\n"))
                    self.assertEqual(self.run_json("show", keys[0])["state"], "investigating")
                self.assertEqual(self.titles("claim"), [] if listed else ["e", "f"])
                os.remove(self.file)

    def test_abandoned_claims_do_not_make_a_storm(self):
        self.fire(*"abcdef")
        self.run_json("claim", "--limit", "1")
        self.assertEqual(self.titles("claim", now=NOW + 20 * 60), list("abcd"))

    def test_unknown_key(self):
        key, = self.fire("Slow")
        before = self.content()
        for command in ("listed", "show", "record", "sent"):
            with self.subTest(command=command):
                self.assertEqual(self.run_main(command, "nope", stdin=json.dumps(ANALYSIS)),
                                 (2, "NO ALERT: nope\n"))
        for command in ("listed", "sent"):
            with self.subTest(command=command):
                self.assertEqual(self.run_main(command, key, "x\nSENT: y", "z"),
                                 (2, "NO ALERT: x SENT: y\nNO ALERT: z\n"))
        self.assertEqual(self.content(), before)

    def test_bad_findings_change_nothing(self):
        key, = self.fire("Slow")
        self.run_json("claim")
        before = self.content()
        cases = [("", "input: not JSON"), ("[]", "input: must be a JSON object"),
                 ("[" * 200000, "input: not JSON")]
        cases += [(json.dumps({k: v for k, v in ANALYSIS.items() if k != field}),
                   f"{field}: is missing") for field in ANALYSIS]
        cases += [(json.dumps(dict(ANALYSIS, **{field: value})), f"{field}: must be ")
                  for field, value in (
                      ("confidence", "certain"), ("confidence", "High"), ("confidence", None),
                      ("confidence", ["high"]), ("cause", None), ("impact", ["x"]),
                      ("evidence", "x"), ("next_steps", [1]), ("not_checked", None))]
        for text, problem in cases:
            with self.subTest(text=text[-150:]):
                code, out = self.run_main("record", key, stdin=text)
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("RECORD: " + problem), out)
                self.assertEqual(out.count("\n"), 1, out)
                self.assertEqual(self.content(), before)
        code, out = self.run_main("record", key, stdin='{"confidence": 1}')
        self.assertEqual((code, out.count("\n")), (2, len(ANALYSIS)))

    def test_findings_with_a_mark_extra_fields_and_half_an_emoji(self):
        key, = self.fire("Slow")
        text = json.dumps(dict(ANALYSIS, cause="a\ud83d", evidence=["\ud800"], more=1))
        self.assertEqual(self.run_main("record", key, stdin="\ufeff" + text)[0], 0)
        self.assertEqual(self.alert()["analysis"],
                         dict(ANALYSIS, cause="a\ufffd", evidence=["\ufffd"]))

    # Failures, status and log

    def test_failure(self):
        def failure(minutes):
            code, out = self.run_main("failure", stdin="no \ud83d access", now=NOW + minutes * 60)
            self.assertEqual(code, 0, out)
            return out.strip()

        self.assertEqual([failure(m) for m in (0, 5, 59, 60, 65)],
                         ["NOTIFY", "QUIET", "QUIET", "NOTIFY", "QUIET"])
        self.assertEqual(load_state(self.data)["failed_at"], NOW + 3600)
        self.start()
        self.assertEqual(self.run_main("ingest", stdin="{}")[0], 2)
        self.assertEqual(failure(66), "QUIET")
        self.ingest()
        self.assertEqual([failure(67), failure(68)], ["NOTIFY", "QUIET"])

    def test_failure_of_a_dm(self):
        def failure(minutes, *args):
            code, out = self.run_main("failure", *args, stdin="no access", now=NOW + minutes * 60)
            self.assertEqual(code, 0, out)
            return out.strip()

        self.start()
        self.assertNotIn("dm_failed_at", load_state(self.data))  # like a file of an older version
        self.assertEqual([failure(0), failure(1, "--dm"), failure(2), failure(3, "--dm")],
                         ["NOTIFY", "NOTIFY", "QUIET", "QUIET"])
        self.ingest()  # resets only the limit without --dm
        self.assertEqual([failure(4, "--dm"), failure(5)], ["QUIET", "NOTIFY"])
        self.assertEqual([failure(60, "--dm"), failure(61, "--dm")], ["QUIET", "NOTIFY"])

    def test_a_dm_that_worked_resets_only_its_own_limit(self):
        self.start()
        found, waiting = self.fire("found", "waiting")
        for command, key in (("sent", found), ("listed", waiting)):
            with self.subTest(command=command):
                if command == "sent":
                    self.assertEqual(self.run_main(command, key), (0, ""))  # no findings yet
                    self.record(key)
                for args in ((), ("--dm",)):
                    self.run_main("failure", *args)
                other = waiting if command == "sent" else found
                self.assertEqual(self.run_main(command, other), (0, ""))  # marks nothing
                self.assertEqual(self.run_main("failure", "--dm"), (0, "QUIET\n"))
                self.assertEqual(self.run_main(command, key), (0, f"{command.upper()}: {key}\n"))
                self.assertEqual(self.run_main("failure"), (0, "QUIET\n"))
                self.assertEqual(self.run_main("failure", "--dm"), (0, "NOTIFY\n"))

    def test_status(self):
        self.assertEqual(self.run_main("status"), (0, "NO SHIFT\nopen: 0\n"))
        self.fire(*"abc")
        self.ingest(self.message(9, "Resolved: b"))
        self.run_json("claim", "--limit", "1")
        code, out = self.run_main("status")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"^SHIFT: active since 20\S+\npending: 2\ninvestigating: 1\nopen: 2\n$")
        self.run_main("stop")
        self.assertRegex(self.run_main("status")[1], r"^SHIFT: stopped 20\S+\npending: 2\n")

    def test_log(self):
        keys = self.fire("Slow", "Down", "Odd")
        self.ingest(self.message(4, "Slow"), self.message(5, "Resolved: Down"))
        self.record(keys[0], cause="full disk\n## Resolved", next_steps=["free space", "add disk"])
        self.record(keys[1], cause="", impact="", next_steps=[])

        def times(first, last):
            return f"- First: {iso_time(NOW + first)}\n- Last: {iso_time(NOW + last)}\n"

        rest = f"""
## Open

### Slow

- Count: 2
{times(1, 4)}- Link: https://slack.example/4
- Cause: full disk ## Resolved
- Confidence: medium
- Impact: slow pages
- Next steps:
  - free space
  - add disk

### Odd

- Count: 1
{times(3, 3)}- Link: https://slack.example/3
- Cause: not investigated

## Resolved

### Down

- Count: 1
{times(2, 5)}- Link: https://slack.example/2
- Cause: none
- Confidence: medium
- Impact: none
- Next steps: none
"""
        start = f"Shift: started {iso_time(NOW)}, "
        self.assertEqual(self.run_main("log"), (0, start + "still active\n" + rest))
        self.run_main("stop", now=NOW + 60)
        self.assertEqual(self.run_main("log"),
                         (0, start + f"ended {iso_time(NOW + 60)}\n" + rest))

    def test_log_of_a_new_shift_keeps_only_open_alerts_of_the_last_one(self):
        self.fire("Slow", "Down")
        self.ingest(self.message(3, "Resolved: Down"))
        self.run_main("stop")
        self.start(now=NOW + 60)
        out = self.run_main("log")[1]
        self.assertIn("### Slow\n", out)
        self.assertTrue(out.endswith("\n## Resolved\n\nnone\n"), out)

    def test_log_without_alerts(self):
        self.start()
        self.assertEqual(self.run_main("log"), (0, f"Shift: started {iso_time(NOW)}, still active\n"
                                                   "\n## Open\n\nnone\n\n## Resolved\n\nnone\n"))

    def test_log_without_a_shift(self):
        self.assertFalse(os.path.exists(self.file))
        self.assertEqual(self.run_main("log"), (3, "NO SHIFT\n"))

    # Lock

    def test_held_lock(self):
        self.start()
        before = self.content()
        os.mkdir(self.lock)
        with mock.patch("oncall.LOCK_WAIT", 0.2):
            for command in ("start", "stop", "ingest", "claim", "listed k", "record k", "sent k",
                            "failure"):
                with self.subTest(command=command):
                    self.assertEqual(self.run_main(*command.split(), stdin="[]"), (4, "LOCKED\n"))
        self.assertTrue(os.path.isdir(self.lock))
        self.assertEqual(self.content(), before)

    def test_old_lock_is_taken_over(self):
        os.mkdir(self.lock)
        old = time.time() - 31
        os.utime(self.lock, (old, old))
        with mock.patch("oncall.LOCK_WAIT", 0):
            self.start()
        self.assertFalse(os.path.exists(self.lock))

    def test_lock_that_is_released_in_time(self):
        os.mkdir(self.lock)
        timer = threading.Timer(0.3, os.rmdir, [self.lock])
        timer.start()
        self.addCleanup(timer.join)
        self.start()

    def files(self):
        return sorted(os.listdir(self.data))

    def age(self, folder):
        old = time.time() - 31
        os.utime(folder, (old, old))

    def test_old_lock_of_a_command_that_crashed(self):
        os.makedirs(os.path.join(self.lock, "crashed"))
        self.age(self.lock)
        with mock.patch("oncall.LOCK_WAIT", 0):
            self.start()
        self.assertEqual(self.files(), ["oncall-state.json", "oncall.json"])

    def test_slow_command_ends_while_the_next_one_works(self):
        slow, following = locked(self.data), locked(self.data)
        slow.__enter__()
        self.age(self.lock)
        following.__enter__()
        owner = os.listdir(self.lock)
        slow.__exit__(None, None, None)
        self.assertEqual(os.listdir(self.lock), owner)
        following.__exit__(None, None, None)
        self.assertFalse(os.path.exists(self.lock))

    def test_three_commands_find_the_same_old_lock(self):
        """The second renames the new lock of the first; the third must not get in."""
        os.mkdir(self.lock)
        self.age(self.lock)
        first, events = locked(self.data), []

        def rename(source, target):
            if source == self.lock and not events:  # the second command, just before its rename
                events.append("first")
                first.__enter__()
                self.owner = os.listdir(self.lock)
                REAL_RENAME(source, target)
                with self.assertRaises(oncall.Locked), locked(self.data):
                    self.fail("the third command got the lock too")
                events.append("third")
                return
            REAL_RENAME(source, target)

        with mock.patch("oncall.LOCK_WAIT", 0), mock.patch("oncall.os.rename", rename):
            with self.assertRaises(oncall.Locked), locked(self.data):
                self.fail("the second command got the lock too")
        self.assertEqual(events, ["first", "third"])
        self.assertEqual(os.listdir(self.lock), self.owner)
        first.__exit__(None, None, None)
        self.assertEqual(self.files(), ["oncall.json"])

    def test_lock_is_released_while_it_is_renamed(self):
        with locked(self.data):
            REAL_RENAME(self.lock, self.lock + ".x")
        self.assertEqual(self.files(), ["oncall.json"])

    def test_lock_that_can_not_be_renamed_or_removed_at_once(self):
        """Windows refuses both while another process looks at the folder."""
        os.mkdir(self.lock)
        self.age(self.lock)
        refused = PermissionError("in use")
        with mock.patch("oncall.os.rename", mock.Mock(side_effect=[refused, mock.DEFAULT],
                                                      wraps=os.rename)), \
                mock.patch("oncall.os.rmdir", mock.Mock(
                    side_effect=[refused, mock.DEFAULT, OSError("not empty"), mock.DEFAULT],
                    wraps=os.rmdir)), \
                mock.patch("oncall.shutil.rmtree", side_effect=lambda path, **_: None):
            self.start()
        self.assertFalse(os.path.exists(self.lock))

    def test_threads_never_hold_an_old_lock_together(self):
        inside, most, errors = [], [], []

        def work():
            for _ in range(5):
                try:
                    with locked(self.data):
                        inside.append(1)
                        most.append(len(inside))
                        time.sleep(0.002)
                        inside.pop()
                except Exception as e:
                    errors.append(e)

        os.makedirs(os.path.join(self.lock, "crashed"))
        self.age(self.lock)
        threads = [threading.Thread(target=work) for _ in range(6)]
        with mock.patch("oncall.LOCK_WAIT", 60):
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual((errors, max(most), len(most)), ([], 1, 30))

    def test_no_access_to_the_folder_is_an_error(self):
        with mock.patch("oncall.LOCK_WAIT", 0.1), \
                mock.patch("oncall.os.mkdir", side_effect=PermissionError("denied")):
            self.assertEqual(self.run_main("stop"), (1, "ERROR: denied\n"))

    def test_processes_at_the_same_time_lose_nothing(self):
        # Without `now`, so the shift starts before these messages, in the year 2100.
        run = [sys.executable, SCRIPT, "--data", self.data]
        subprocess.run(run + ["start"], check=True, capture_output=True)
        self.configure(*(f"C{i}" for i in range(6)))
        jobs = [subprocess.Popen(run + ["ingest"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT) for _ in range(6)]
        for i, job in enumerate(jobs):
            message = self.message(0, f"été {i}", channel=f"C{i}", ts="4102444800.000100")
            job.stdin.write(json.dumps([message], ensure_ascii=False).encode("utf-8"))
            job.stdin.close()
        for i, job in enumerate(jobs):
            out = job.stdout.read().decode("utf-8")
            job.stdout.close()
            self.assertEqual(job.wait(), 0, out)
            self.assertIn(f"été {i}", out)
        self.assertEqual(len(self.alerts()), 6)


class CommitsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.data = os.path.join(tmp.name, "data")
        # Git must not find a repo above the test folders, nor read the user's settings.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CEILING_DIRECTORIES=tmp.name, GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull)
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def git(self, repo, *args, **env):
        r = subprocess.run(("git",) + args, cwd=repo, capture_output=True,
                           env=dict(os.environ, **env))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode("utf-8").strip()

    def repo(self, name):
        path = os.path.join(self.folder, name)
        os.mkdir(path)
        self.git(path, "init", "-q", "-b", "main")
        for k, v in (("user.name", "Me"), ("user.email", "me@example.com"),
                     ("commit.gpgsign", "false")):
            self.git(path, "config", k, v)
        return path

    def commit(self, repo, subject, hours_ago):
        """The line that `commits` prints for this new commit."""
        date = f"{int(NOW) - hours_ago * 3600} +0200"
        self.git(repo, "commit", "-q", "--allow-empty", "-m", subject,
                 GIT_AUTHOR_DATE="1700000000 +0000", GIT_COMMITTER_DATE=date)
        return self.git(repo, "log", "-1", "--format=%h %cI") + " " + subject

    def commits(self, *repos, args=()):
        os.makedirs(self.data, exist_ok=True)
        write_json(os.path.join(self.data, "oncall.json"), {
            "version": 1,
            "alert_channels": [{"id": "C1", "name": "alerts"}],
            "dm_user": {"id": "U1", "name": "Ann"},
            "handoff_channel": None,
            "schedule": "*/5 7-18 * * *",
            "alert_sources": ["grafana"],
            "repos": list(repos),
        })
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--data", self.data, "commits", *args], stdin=io.StringIO(), now=NOW)
        self.assertEqual(code, 0, out.getvalue())
        return out.getvalue().splitlines()

    def test_recent_commits_of_all_branches(self):
        repo = self.repo("a & b $(x)")
        self.commit(repo, "old", 25)
        first = self.commit(repo, "fix été", 23)
        self.git(repo, "checkout", "-q", "-b", "other")
        second = self.commit(repo, 'say "hi" & $(x)', 1)
        self.git(repo, "checkout", "-q", "main")
        self.assertRegex(first, r"^[0-9a-f]{7,} 20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d\+02:00 fix été$")
        self.assertEqual(self.commits(repo), [f"REPO: {repo}", second, first])

    def test_only_older_commits(self):
        repo = self.repo("repo")
        line = self.commit(repo, "old", 25)
        self.assertEqual(self.commits(repo), [f"REPO: {repo}", "none"])
        for hours in ("26", "9" * 30):
            with self.subTest(hours=hours):
                self.assertEqual(self.commits(repo, args=("--hours", hours)),
                                 [f"REPO: {repo}", line])

    def test_at_most_20_commits(self):
        repo = self.repo("repo")
        lines = [self.commit(repo, f"c{i}", 22 - i) for i in range(21)]
        self.assertEqual(self.commits(repo), [f"REPO: {repo}"] + lines[:0:-1])

    def test_stashes_are_left_out(self):
        repo = self.repo("repo")
        path = os.path.join(repo, "file")
        for text in ("one", "two"):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            if text == "one":
                self.git(repo, "add", "file")
                line = self.commit(repo, "new", 2)
        date = f"{int(NOW) - 3600} +0000"
        self.git(repo, "stash", GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        self.assertIn("WIP on main", self.git(repo, "log", "--all", "--format=%s"))
        self.assertEqual(self.commits(repo), [f"REPO: {repo}", line])

    def test_repo_without_commits(self):
        repo = self.repo("repo")
        self.assertEqual(self.commits(repo), [f"REPO: {repo}", "none"])

    def test_no_repos(self):
        self.assertEqual(self.commits(), [])

    def test_skipped_folders_do_not_stop_the_others(self):
        plain, gone = (os.path.join(self.folder, name) for name in ("plain", "gone"))
        os.mkdir(plain)
        repo = self.repo("repo")
        line = self.commit(repo, "new", 1)
        out = self.commits(plain, gone, repo)
        self.assertEqual(len(out), 4, out)
        self.assertTrue(out[0].startswith(f"SKIPPED: {plain} fatal: not a git repository"), out)
        self.assertTrue(out[1].startswith(f"SKIPPED: {gone} fatal: "), out)
        self.assertEqual(out[2:], [f"REPO: {repo}", line])

    def test_git_that_can_not_be_used(self):
        repo = self.repo("repo")
        with mock.patch.dict(os.environ, PATH=""):
            self.assertEqual(self.commits(repo), [f"SKIPPED: {repo} git is not installed"])
        with mock.patch("oncall.PROGRAM_ENDINGS", (".exe", ".cmd")), \
                mock.patch.dict(os.environ, PATH=self.folder):
            add_program(self.folder, "git.cmd")
            self.assertEqual(self.commits(repo), [
                f"SKIPPED: {repo} git is a .cmd file, install the git.exe binary"])
        for error, reason in ((OSError("denied"), "git can't be started: denied"),
                              (subprocess.TimeoutExpired("git", 60),
                               "git timed out after 60 seconds")):
            with self.subTest(error=error), \
                    mock.patch("oncall.subprocess.run", side_effect=error):
                self.assertEqual(self.commits(repo), [f"SKIPPED: {repo} {reason}"])

    def test_bad_hours(self):
        for hours in ("0", "-1", "x"):
            with self.subTest(hours=hours), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as e:
                main(["--data", self.data, "commits", "--hours", hours])
            self.assertEqual(e.exception.code, 2)


def add_program(folder, name):
    path = os.path.join(folder, name)
    with open(path, "w"):
        pass
    os.chmod(path, 0o755)
    return path


class ProgramTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.here, self.there = (os.path.join(tmp.name, x) for x in ("here", "there"))
        for folder in (self.here, self.there):
            os.mkdir(folder)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.here)
        self.name = "prog" + oncall.PROGRAM_ENDINGS[0]
        add_program(self.here, self.name)

    def find(self, *folders):
        with mock.patch.dict(os.environ, PATH=os.pathsep.join(folders)):
            return find_program("prog")

    def test_only_absolute_folders_of_path_count(self):
        path = add_program(self.there, self.name)
        self.assertEqual(self.find("", ".", self.there), path)

    def test_program_in_the_current_folder_only(self):
        for folders in ((self.there,), ("", "."), ()):
            with self.subTest(folders=folders), self.assertRaises(NoProgram) as e:
                self.find(*folders)
            self.assertEqual(str(e.exception), "not installed")


if __name__ == "__main__":
    unittest.main()
