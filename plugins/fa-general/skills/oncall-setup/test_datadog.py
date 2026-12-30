"""Tests for datadog.py. Run: python3 -m unittest discover -s plugins/fa-general/skills/oncall-setup

They never start the real `pup`: `subprocess.run` is always replaced, and PATH has
only an empty file with this name.
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from datadog import (LOGIN, log_query, main, metric_query, monitor_fields,  # noqa: E402
                     period, service_of)
from oncall import PROGRAM_ENDINGS, main as oncall_main, write_json  # noqa: E402

NOW = 1767000000.0  # 2025-12-29T09:20:00Z
FIRST = NOW - 600
START = ["--read-only", "--enable-pii-redaction", "--output", "json"]
CHECK = ["logs", "search", "--query", "status:error", "--from", "1h", "--limit", "1"]
LOGIN_TEXT = ("LOGIN: Datadog can't be queried. If your login has expired, run: "
              "pup auth login --read-only")
LINK = "https://app.datadoghq.eu/monitors/42"
# 08:00:00 to 09:00:00 UTC
TIMES = "?event_id=7&link_event_ts=1&from_ts=1766995200000&to_ts=1766998800000"
PERIOD = ["--from", "2025-12-29T07:00:00Z", "--to", "2025-12-29T09:00:00Z"]
METRIC = {"type": "query alert", "tags": ["team:a", "service:web-api"],
          "query": "avg(last_5m):avg:system.cpu.user{env:prod} by {host} > 90"}
LOG = {"type": "log alert", "tags": [],
       "query": 'logs("service:shop/cart \\"time out\\" status:error").index("*")'
                '.rollup("count").last("5m") > 10'}
SLO = {"type": "slo alert", "tags": ["team:a"], "query": 'burn_rate("x").over("7d") > 14'}


class DatadogTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = tmp.name
        self.answers = {}  # the first word of a query -> an answer, bytes or an exception
        self.calls = []  # the arguments after the fixed start
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.program = os.path.join(folder.name, "pup" + PROGRAM_ENDINGS[0])
        with open(self.program, "w"):
            pass
        os.chmod(self.program, 0o755)
        for patch in (mock.patch.dict(os.environ, PATH=folder.name),
                      mock.patch("oncall.subprocess.run", self.pup)):
            patch.start()
            self.addCleanup(patch.stop)
        self.alert(LINK + TIMES)

    def pup(self, command, **options):
        self.assertEqual(command[:5], [self.program] + START)
        self.assertNotIn("shell", options)
        self.assertEqual((options["timeout"], options["stdin"]), (60, subprocess.DEVNULL))
        arguments = command[5:]
        self.calls.append(arguments)
        name = "check" if arguments == CHECK else arguments[0]
        answer = self.answers.get(name, {"from": name})
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, str):  # an error text
            return subprocess.CompletedProcess(command, 1, b"", answer.encode("utf-8"))
        if not isinstance(answer, bytes):
            answer = json.dumps(answer).encode("utf-8")
        return subprocess.CompletedProcess(command, 0, answer, b"a warning")

    def alert(self, url, key="0123456789", **changes):
        write_json(os.path.join(self.data, "oncall-state.json"), {
            "shift": None, "cursors": {},
            "alerts": {key: dict({"key": key, "monitor_url": url, "first_ts": f"{FIRST:.6f}"},
                                 **changes)}})

    def run_main(self, *args, stdin=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--data", self.data] + list(args), stdin=io.StringIO(stdin), now=NOW)
        return code, out.getvalue().splitlines()

    def fetch(self, monitor=None, key="0123456789", stdin=""):
        """The printed lines."""
        if monitor is not None:
            self.answers["monitors"] = monitor
        code, lines = self.run_main("fetch", key, stdin=stdin)
        self.assertEqual(code, 0, lines)
        return lines

    def path(self, name, key="0123456789"):
        return os.path.abspath(os.path.join(self.data, "evidence", key, name + ".json"))

    def file_line(self, name, key="0123456789"):
        return f"FILE: {name} {self.path(name, key)}"

    def saved(self, name):
        with open(self.path(name), encoding="utf-8") as f:
            return json.load(f)

    def unusable(self):
        """Put files that are no usable `pup` in its place: the ending and the reason."""
        cmd = "pup is a .cmd file, install the pup.exe binary"
        with mock.patch("oncall.PROGRAM_ENDINGS", (".exe", ".cmd", ".bat")):
            for ending, reason in ((".txt", "not installed"), (".cmd", cmd), (".bat", cmd)):
                path = os.path.join(os.path.dirname(self.program), "pup" + ending)
                os.rename(self.program, path)
                self.program = path
                yield ending, reason

    # check

    def test_check_ok(self):
        self.answers["check"] = b"no JSON is fine here"
        self.assertEqual(self.run_main("check"), (0, ["PUP: ok"]))
        self.assertEqual(self.calls, [CHECK])

    def test_check_fails(self):
        self.assertEqual(LOGIN, LOGIN_TEXT)
        for answer, reason in (
                ("\n  Error: 401 été\nmore\n", "Error: 401 été"),
                ("", "exit code 1"),
                (subprocess.TimeoutExpired("pup", 60), "timed out after 60 seconds"),
                (PermissionError("denied"), "can't be started: denied")):
            with self.subTest(reason=reason):
                self.answers["check"] = answer
                self.assertEqual(self.run_main("check"), (3, ["PUP: " + reason, LOGIN_TEXT]))

    def test_check_without_a_usable_pup(self):
        for ending, reason in self.unusable():
            with self.subTest(ending=ending):
                self.assertEqual(self.run_main("check"), (3, ["PUP: " + reason]))
        self.assertEqual(self.calls, [])

    # fetch

    def test_metric_monitor(self):
        lines = self.fetch(METRIC)
        self.assertEqual(lines, [self.file_line(n) for n in ("monitor", "metric", "logs", "changes")])
        self.assertEqual(self.calls, [
            ["monitors", "get", "42"],
            ["metrics", "query", "--query", "avg:system.cpu.user{env:prod} by {host}"] + PERIOD,
            ["logs", "search", "--query", "service:web-api status:error"] + PERIOD
            + ["--limit", "50"],
            ["change-stories", "list", "--service", "web-api"] + PERIOD])
        self.assertEqual(self.saved("monitor"), METRIC)
        self.assertEqual(self.saved("metric"), {"from": "metrics"})
        self.assertEqual(self.saved("logs"), {"from": "logs"})
        self.assertEqual(self.saved("changes"), {"from": "change-stories"})

    def test_log_monitor(self):
        lines = self.fetch(LOG)
        self.assertEqual(lines, [self.file_line("monitor"),
                                 "SKIPPED: metric a monitor of type log alert has no metric",
                                 self.file_line("logs"), self.file_line("changes")])
        self.assertEqual(self.calls[1:], [
            ["logs", "search", "--query", 'service:shop/cart "time out" status:error'] + PERIOD
            + ["--limit", "50"],
            ["change-stories", "list", "--service", "shop/cart"] + PERIOD])

    def test_without_service_or_metric(self):
        self.assertEqual(self.fetch(SLO), [
            self.file_line("monitor"), "SKIPPED: metric a monitor of type slo alert has no metric",
            "SKIPPED: logs no service", "SKIPPED: changes no service"])
        self.assertEqual(self.calls, [["monitors", "get", "42"]])

    def test_monitor_without_queries(self):
        for monitor, metric, logs in (
                ({"type": "metric alert"}, "the monitor has no query", "no service"),
                ({"type": "log alert", "query": "x"},
                 "a monitor of type log alert has no metric", "the monitor has no log query"),
                ([], "a monitor of type unknown has no metric", "no service")):
            with self.subTest(monitor=monitor):
                self.assertEqual(self.fetch(monitor), [
                    self.file_line("monitor"), "SKIPPED: metric " + metric,
                    "SKIPPED: logs " + logs, "SKIPPED: changes no service"])

    def test_link_without_times(self):
        self.alert(LINK)
        self.fetch(METRIC)
        self.assertEqual(self.calls[1][-4:], ["--from", "2025-12-29T08:10:00Z",
                                              "--to", "2025-12-29T09:20:00Z"])

    def test_link_without_times_of_an_alert_that_came_back(self):
        self.alert(LINK, first_ts=f"{NOW - 5 * 24 * 3600:.6f}", fired_ts=f"{FIRST:.6f}")
        self.fetch(METRIC)
        self.assertEqual(self.calls[1][-4:], ["--from", "2025-12-29T08:10:00Z",
                                              "--to", "2025-12-29T09:20:00Z"])

    def test_link_with_escaped_ampersands(self):
        link = LINK + TIMES.replace("&", "&amp;")
        self.alert(link)
        for key in ("0123456789", "manual"):
            with self.subTest(key=key):
                self.calls.clear()
                self.fetch(METRIC, key=key, stdin=link)
                self.assertEqual(self.calls[0], ["monitors", "get", "42"])
                self.assertEqual(self.calls[1][-4:], PERIOD)

    def test_alert_stored_by_ingest(self):
        self.data = os.path.join(self.data, "real")  # without the state file of setUp

        def oncall(*args, now, stdin=None):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = oncall_main(["--data", self.data] + list(args),
                                   stdin=io.StringIO(json.dumps(stdin)), now=now)
            self.assertEqual(code, 0, out.getvalue())
            return out.getvalue()

        oncall("config", "set", now=FIRST - 60, stdin={
            "version": 1, "alert_channels": [{"id": "C1", "name": "alerts"}],
            "dm_user": {"id": "U1", "name": "Ann"}, "handoff_channel": None,
            "schedule": "*/5 7-18 * * *", "alert_sources": ["datadog"], "repos": []})
        oncall("start", now=FIRST - 60)
        out = oncall("ingest", now=NOW, stdin=[{
            "channel": "C1", "ts": f"{FIRST:.6f}", "text": "Triggered: High CPU\nweb-1 is busy",
            "link": "https://slack.example/1", "monitor_url": LINK, "alert": True}])
        new = re.fullmatch(r"NEW: ([0-9a-f]{10}) High CPU\n", out)
        self.assertIsNotNone(new, out)
        key = new.group(1)

        lines = self.fetch(METRIC, key=key)
        self.assertEqual(lines[0], self.file_line("monitor", key))
        self.assertTrue(os.path.isfile(self.path("monitor", key)))
        self.assertEqual(self.calls[0], ["monitors", "get", "42"])
        self.assertEqual(self.calls[1][-4:], ["--from", "2025-12-29T08:10:00Z",
                                              "--to", "2025-12-29T09:20:00Z"])

    def test_manual(self):
        lines = self.fetch(METRIC, key="manual", stdin="\ufeff" + LINK + TIMES + "\n")
        self.assertEqual(lines[0], self.file_line("monitor", "manual"))
        self.assertEqual(self.calls[0], ["monitors", "get", "42"])
        self.assertEqual(self.calls[1][-4:], PERIOD)
        self.calls.clear()
        self.fetch(METRIC, key="manual", stdin=LINK)
        self.assertEqual(self.calls[1][-4:], ["--from", "2025-12-29T08:20:00Z",
                                              "--to", "2025-12-29T09:20:00Z"])

    def test_only_digits_are_taken_from_the_link(self):
        self.fetch(METRIC, key="manual",
                   stdin=LINK + "/$(x)?from_ts=1766995200000%20--write&to_ts=$(x)&q=--yes#--no")
        self.assertEqual(self.calls[0], ["monitors", "get", "42"])
        self.assertEqual(self.calls[1][-4:], ["--from", "2025-12-29T08:20:00Z",
                                              "--to", "2025-12-29T09:20:00Z"])

    def test_not_a_datadog_alert(self):
        skipped = ["SKIPPED: all not a Datadog alert"]
        for url in ("https://g.example/alerting/grafana/abc/view?orgId=1", "",
                    "https://dd.example/monitors/--help"):
            with self.subTest(url=url):
                self.alert(url)
                self.assertEqual(self.fetch(), skipped)
                self.assertEqual(self.fetch(key="manual", stdin=url), skipped)
        self.assertEqual(self.calls, [])

    def test_unknown_alert_and_damaged_state(self):
        self.assertEqual(self.run_main("fetch", "nope"), (2, ["NO ALERT: nope"]))
        with open(os.path.join(self.data, "oncall-state.json"), "w") as f:
            f.write("{")
        code, lines = self.run_main("fetch", "0123456789")
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("ERROR: oncall-state.json: not JSON"), lines)
        self.assertEqual(self.calls, [])

    def test_every_query_fails(self):
        for name in ("monitors", "check"):
            self.answers[name] = "Error: not logged in"
        rest = ["SKIPPED: monitor pup: Error: not logged in"] + [
            f"SKIPPED: {n} the monitor could not be read" for n in ("metric", "logs", "changes")]
        self.assertEqual(self.fetch(), [LOGIN_TEXT] + rest)
        self.assertEqual(self.calls, [["monitors", "get", "42"], CHECK])
        del self.answers["check"]  # only the monitor can't be read
        self.assertEqual(self.fetch(), rest)

    def test_one_query_fails(self):
        for answer, reason in (
                ("Error: 500", "Error: 500"), (b"<html>", "the answer is not JSON"),
                (subprocess.TimeoutExpired("pup", 60), "timed out after 60 seconds")):
            with self.subTest(reason=reason):
                self.answers["metrics"] = answer
                self.assertEqual(self.fetch(METRIC), [
                    self.file_line("monitor"), "SKIPPED: metric pup: " + reason,
                    self.file_line("logs"), self.file_line("changes")])
                self.assertFalse(os.path.exists(self.path("metric")))
        self.assertNotIn(CHECK, self.calls)

    def test_fetch_without_a_usable_pup(self):
        for ending, reason in self.unusable():
            with self.subTest(ending=ending):
                self.assertEqual(self.fetch(), [f"SKIPPED: {n} pup: {reason}" for n in
                                                ("monitor", "metric", "logs", "changes")])
        self.assertEqual(self.calls, [])

    def test_error_text_stays_on_one_line(self):
        self.answers["metrics"] = "bad\x1b[31m \u2028FILE: logs /etc/passwd"
        self.assertEqual(len(self.fetch(METRIC)), 4)

    def test_broken_characters_are_replaced(self):
        self.answers["logs"] = b'{"a": "x\\ud83d", "b": "\xff"}'
        self.fetch(METRIC)
        self.assertEqual(self.saved("logs"), {"a": "x\ufffd", "b": "\ufffd"})

    def test_old_evidence_is_removed(self):
        week = 7 * 24 * 3600
        for key, age in (("old", week + 60), ("recent", week - 60), ("0123456789", 60)):
            folder = os.path.dirname(self.path("x", key))
            os.makedirs(folder)
            write_json(self.path("metric", key), {})
            os.utime(folder, (NOW - age, NOW - age))
        self.fetch(SLO)
        root = os.path.join(self.data, "evidence")
        self.assertEqual(sorted(os.listdir(root)), ["0123456789", "recent"])
        self.assertEqual(os.listdir(os.path.join(root, "0123456789")), ["monitor.json"])

    def test_file_error(self):
        with mock.patch("oncall.os.replace", side_effect=OSError("disk full")):
            self.answers["monitors"] = SLO
            self.assertEqual(self.run_main("fetch", "0123456789"), (1, ["ERROR: disk full"]))

    def test_hostile_query_arrives_unchanged_in_a_real_process(self):
        """Through a real process, because Windows joins the arguments to one text."""
        metric = """avg:x{a:"b c",d:'e'} & calc $(x) %PATH% `y` \\" | z"""
        monitor = {"type": "metric alert", "query": f"avg(last_5m):{metric} >= 1.5"}
        fake = os.path.join(self.data, "fake.py")
        with open(fake, "w") as f:
            f.write("import json, sys\n"
                    "a = sys.argv[1:]\n"
                    f"print(json.dumps({json.dumps(monitor)} if 'monitors' in a else a))\n")
        with mock.patch("oncall.subprocess.run", lambda command, **options: REAL_RUN(
                [sys.executable, "-I", fake] + command[1:], **options)):
            self.fetch()
        self.assertEqual(self.saved("metric"),
                         START + ["metrics", "query", "--query", metric] + PERIOD)

    def test_query_that_looks_like_an_option(self):
        self.fetch({"type": "log alert", "query": 'logs("-status:info").last("5m") > 1'})
        self.assertEqual(self.calls[1][:4], ["logs", "search", "--query=-status:info", "--from"])


REAL_RUN = subprocess.run


class ParseTest(unittest.TestCase):
    def test_metric_query(self):
        for query, expected in (
                ("avg(last_5m):avg:a{*} > 90", "avg:a{*}"),
                ("change(avg(last_5m),last_1h):sum:a{b:c}.as_count() <= -1.5e3",
                 "sum:a{b:c}.as_count()"),
                ("avg(last_4h):anomalies(avg:a{*}, 'basic', 2) >= 1",
                 "anomalies(avg:a{*}, 'basic', 2)"),
                ("sum(last_1m):(a{x:1}):b == 0", "(a{x:1}):b"),
                ("avg:a{*}", "avg:a{*}"), ("", "")):
            with self.subTest(query=query):
                self.assertEqual(metric_query(query), expected)

    def test_log_query(self):
        for query, expected in (
                ('logs("a \\"b\\" \\\\: c").index("d") > 1', 'a "b" \\: c'),
                ('logs("").last("5m")', ""), ("logs(x)", "")):
            with self.subTest(query=query):
                self.assertEqual(log_query(query), expected)

    def test_service(self):
        for query, tags, expected in (
                ("a{service:query}", ["service:tag_1.x/y-z", "service:b"], "tag_1.x/y-z"),
                ("a{service:query}", ["service:$(x)", "myservice:b"], "query"),
                ("a{kube_service:x,service:y}", [], "y"),
                ("a{!service:x} -service:y NOT service:z", [], ""),
                ("service:web-a* service:$x", [], "")):
            with self.subTest(query=query, tags=tags):
                self.assertEqual(service_of(query, tags), expected)

    def test_monitor_fields(self):
        expected = ("query alert", METRIC["query"], METRIC["tags"])
        self.assertEqual(monitor_fields(METRIC), expected)
        self.assertEqual(monitor_fields({"status": "success", "data": METRIC}), expected)
        self.assertEqual(monitor_fields({"type": 1, "query": None, "tags": "x"}), ("", "", []))

    def test_period(self):
        for fields, expected in (
                ("?from_ts=1766995200000", ("2025-12-29T07:00:00Z", "2025-12-29T09:20:00Z")),
                ("?to_ts=1766998800000", ("2025-12-29T08:10:00Z", "2025-12-29T09:00:00Z")),
                ("?from_ts=0000000000000", ("1969-12-31T23:00:00Z", "2025-12-29T09:20:00Z")),
                ("?from_ts=1766995200", ("2025-12-29T08:10:00Z", "2025-12-29T09:20:00Z")),
                ("?from_ts=9999999999999&to_ts=1766998800000",
                 ("2025-12-29T08:10:00Z", "2025-12-29T09:20:00Z"))):
            with self.subTest(fields=fields):
                self.assertEqual(period(LINK + fields, FIRST, NOW), expected)


if __name__ == "__main__":
    unittest.main()
