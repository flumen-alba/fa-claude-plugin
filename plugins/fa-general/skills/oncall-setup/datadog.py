"""Datadog queries for the on-call skills, through Datadog's command-line tool `pup`.

Usage:
  python3 datadog.py --data FOLDER check         can Datadog be queried?
  python3 datadog.py --data FOLDER fetch KEY     save what Datadog knows about an alert
  python3 datadog.py --data FOLDER fetch manual  the same for the monitor link on stdin

FOLDER is the plugin's data folder; it is created when missing. The answers are
saved in `evidence/<key>/` there; a folder older than 7 days is removed by the
next `fetch`. Every call of `pup` is read-only and has no shell.

`check` prints `PUP: ok` or `PUP: <reason>`. `fetch` prints for each query
`FILE: <name> <path>` or `SKIPPED: <name> <reason>`, with the names `monitor`,
`metric`, `logs` and `changes`, or `SKIPPED: all not a Datadog alert`. A line
`LOGIN: ...` says that no query works, and how to log in.
An unknown key prints `NO ALERT: <key>`.

Exit codes: 0 done, 1 a file can't be read or written, 2 bad usage or an unknown
key, 3 `check` can't query Datadog.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

from oncall import (SURROGATE, BadState, UnknownAlert, emit, find_alerts, load_state,
                    monitor_id, read_stdin, write_json)

EVIDENCE_FOLDER = "evidence"
KEEP_EVIDENCE = 7 * 24 * 3600
MANUAL = "manual"  # the key for a link on stdin
PUP_OPTIONS = ("--read-only", "--enable-pii-redaction", "--output", "json")
PUP_TIMEOUT = 60  # seconds
CHECK_QUERY = ("logs", "search", "--query", "status:error", "--from", "1h", "--limit", "1")
LOGIN = ("LOGIN: Datadog can't be queried. If your login has expired, run: "
         "pup auth login --read-only")
BEFORE = 3600  # seconds before the alert that the queries cover
LOG_LIMIT = 50
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MILLISECONDS = re.compile(r"[0-9]{13}")
METRIC_TYPES = ("metric alert", "query alert")
COMPARISON = re.compile(r"(?:[<>]=?|[=!]=)\s*[-+]?[0-9.]+(?:e[-+]?[0-9]+)?$", re.IGNORECASE)
LOG_QUERY = re.compile(r'logs\(\s*"((?:[^"\\]|\\.)*)"', re.DOTALL)
SERVICE_TAG = re.compile(r"service:([A-Za-z0-9_./-]+)")
# Not `kube_service:x`, not an excluded service, and not the start of `service:x*`.
SERVICE_IN_QUERY = re.compile(
    r"(?<![\w.@!-])(?<!NOT )service:([A-Za-z0-9_./-]+)(?![\w./*?-])")


class NoPup(Exception):
    """There is no `pup` that can be used."""


class PupFailed(Exception):
    """A query failed. The text is the reason, on one line."""


def find_pup():
    path = shutil.which("pup")
    # Windows also looks in the current folder, which may be a repo with any content.
    if path is None or not os.path.isabs(path):
        raise NoPup("not installed")
    if path.lower().endswith((".cmd", ".bat")):  # Windows would run it through a shell
        raise NoPup("pup is a .cmd file, install the pup.exe binary")
    return path


def run_pup(pup, *arguments):
    """The output of one query, as bytes; raises PupFailed."""
    try:
        done = subprocess.run([pup, *PUP_OPTIONS, *arguments], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=PUP_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise PupFailed(f"timed out after {PUP_TIMEOUT} seconds") from None
    except (OSError, ValueError) as e:  # ValueError: a null character in an argument
        raise PupFailed(f"can't be started: {e}") from None
    if done.returncode != 0:
        lines = done.stderr.decode("utf-8", "replace").splitlines()
        raise PupFailed(next((line.strip() for line in lines if line.strip()),
                             f"exit code {done.returncode}"))
    return done.stdout


def ask(pup, *arguments):
    """The JSON answer to one query; raises PupFailed."""
    content = run_pup(pup, *arguments)
    try:
        value = json.loads(content.decode("utf-8-sig", "replace"))
        # UTF-8 can't hold half an emoji.
        return json.loads(SURROGATE.sub("\ufffd", json.dumps(value, ensure_ascii=False)))
    except (ValueError, RecursionError):
        raise PupFailed("the answer is not JSON") from None


def can_query(pup):
    try:
        run_pup(pup, *CHECK_QUERY)
    except PupFailed:
        return False
    return True


def option(name, value):
    """An option with its value; a value such as `-status:info` must not look like an option."""
    return [f"{name}={value}"] if value.startswith("-") else [name, value]


def rfc3339(seconds):
    return (EPOCH + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def link_time(url, name):
    """The time in this field of the link, in seconds, or None."""
    value = parse_qs(urlsplit(url).query).get(name, [""])[0]
    return int(value) / 1000 if MILLISECONDS.fullmatch(value) else None


def period(url, first, now):
    """Start and end of the time to look at. `first` is when the alert was first seen."""
    start, end = link_time(url, "from_ts"), link_time(url, "to_ts")
    start = (first if start is None else start) - BEFORE
    end = now if end is None else end
    if start >= end:  # the times in the link make no sense
        start, end = first - BEFORE, now
    return rfc3339(start), rfc3339(end)


def monitor_fields(answer):
    """Type, query and tags of the monitor, which may be wrapped in `data`."""
    if isinstance(answer, dict) and "query" not in answer and "data" in answer:
        answer = answer["data"]
    if not isinstance(answer, dict):
        answer = {}
    kind, query, tags = (answer.get(k) for k in ("type", "query", "tags"))
    return (kind if isinstance(kind, str) else "", query if isinstance(query, str) else "",
            [tag for tag in tags if isinstance(tag, str)] if isinstance(tags, list) else [])


def metric_query(query):
    """`avg(last_5m):avg:cpu{*} > 90` without the time window and the comparison."""
    _, window, rest = query.partition("):")
    return COMPARISON.sub("", (rest if window else query).strip()).strip()


def log_query(query):
    """The search in `logs("...")`, or empty."""
    m = LOG_QUERY.search(query)
    return re.sub(r'\\(["\\])', r"\1", m.group(1)) if m else ""


def service_of(query, tags):
    """The service in the tags, else in the query, else empty."""
    m = next(filter(None, map(SERVICE_TAG.fullmatch, tags)), None)
    m = m or SERVICE_IN_QUERY.search(query)
    return m.group(1) if m else ""


def plan_queries(answer, start, end):
    """For each query after the monitor: name, arguments or None, and why there are none."""
    kind, query, tags = monitor_fields(answer)
    service = service_of(query, tags)
    times = ["--from", start, "--to", end]

    metric = metric_query(query) if kind in METRIC_TYPES else ""
    yield ("metric", metric and ["metrics", "query", *option("--query", metric), *times],
           "the monitor has no query" if kind in METRIC_TYPES
           else f"a monitor of type {kind or 'unknown'} has no metric")

    if kind == "log alert":
        logs, reason = log_query(query), "the monitor has no log query"
    else:
        logs, reason = service and f"service:{service} status:error", "no service"
    yield ("logs", logs and ["logs", "search", *option("--query", logs), *times,
                             "--limit", str(LOG_LIMIT)], reason)

    yield ("changes", service and ["change-stories", "list", *option("--service", service),
                                   *times], "no service")


def clean_evidence(data, key, now):
    """Remove old folders and the earlier answers for this alert."""
    root = os.path.join(data, EVIDENCE_FOLDER)
    os.makedirs(root, exist_ok=True)
    with os.scandir(root) as entries:
        old = [e.path for e in entries if e.is_dir(follow_symlinks=False)
               and now - e.stat(follow_symlinks=False).st_mtime > KEEP_EVIDENCE]
    for path in old:
        shutil.rmtree(path, ignore_errors=True)  # the next `fetch` tries again
    folder = os.path.abspath(os.path.join(root, key))
    if os.path.lexists(folder):  # an error here counts: old answers would look new
        shutil.rmtree(folder)
    return folder


def cmd_check(args, stdin, now):
    try:
        run_pup(find_pup(), *CHECK_QUERY)
    except (NoPup, PupFailed) as e:
        emit(f"PUP: {e}")
        if isinstance(e, PupFailed):
            emit(LOGIN)
        return 3
    emit("PUP: ok")
    return 0


def cmd_fetch(args, stdin, now):
    if args.key == MANUAL:
        url, first = read_stdin(stdin).decode("utf-8-sig", "replace").strip(), now
    else:
        entry, = find_alerts(load_state(args.data), [args.key])
        url, first = entry["monitor_url"], float(entry["first_ts"])
    folder = clean_evidence(args.data, args.key, now)
    source, _, number = monitor_id(url).partition(":")
    if source != "datadog":
        emit("SKIPPED: all not a Datadog alert")
        return 0

    def save(name, answer):
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name + ".json")
        write_json(path, answer)
        emit(f"FILE: {name} {path}")

    try:
        pup = find_pup()
    except NoPup as e:
        for name in ("monitor", "metric", "logs", "changes"):
            emit(f"SKIPPED: {name} pup: {e}")
        return 0
    try:
        monitor = ask(pup, "monitors", "get", number)
    except PupFailed as e:
        if not can_query(pup):
            emit(LOGIN)
        emit(f"SKIPPED: monitor pup: {e}")
        for name in ("metric", "logs", "changes"):  # they need its query and service
            emit(f"SKIPPED: {name} the monitor could not be read")
        return 0
    save("monitor", monitor)
    for name, arguments, reason in plan_queries(monitor, *period(url, first, now)):
        if not arguments:
            emit(f"SKIPPED: {name} {reason}")
            continue
        try:
            answer = ask(pup, *arguments)
        except PupFailed as e:
            emit(f"SKIPPED: {name} pup: {e}")
        else:
            save(name, answer)
    return 0


def parser():
    p = argparse.ArgumentParser(description="Datadog queries for the on-call skills.")
    p.add_argument("--data", required=True, metavar="FOLDER", help="the plugin's data folder")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="can Datadog be queried?").set_defaults(run=cmd_check)
    fetch = sub.add_parser("fetch", help="save what Datadog knows about an alert")
    fetch.add_argument("key", metavar="KEY",
                       help=f"the alert, or `{MANUAL}` for the monitor link on stdin")
    fetch.set_defaults(run=cmd_fetch)
    return p


def main(argv, stdin=None, now=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # not when a test captures the output
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    args = parser().parse_args(argv)
    try:
        os.makedirs(args.data, exist_ok=True)
        return args.run(args, sys.stdin if stdin is None else stdin,
                        time.time() if now is None else now)
    except UnknownAlert as e:
        for key in e.keys:
            emit(f"NO ALERT: {key}")
        return 2
    except (OSError, BadState) as e:
        emit(f"ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
