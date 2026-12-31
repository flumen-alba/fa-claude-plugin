"""Settings, shift and alerts of the on-call skills.

Usage:
  python3 oncall.py --data FOLDER config set    save the JSON object on stdin
  python3 oncall.py --data FOLDER config show   print the saved settings
  python3 oncall.py --data FOLDER start         start a shift, or go on with the active one
  python3 oncall.py --data FOLDER stop          end the shift, keep the alerts
  python3 oncall.py --data FOLDER cursors       print how far each channel was read
  python3 oncall.py --data FOLDER ingest        take in the Slack messages on stdin
  python3 oncall.py --data FOLDER claim [--limit N]  give out alerts to investigate
  python3 oncall.py --data FOLDER listed KEY...      the user has the titles of these alerts
  python3 oncall.py --data FOLDER show KEY           print one alert
  python3 oncall.py --data FOLDER record KEY         save the findings on stdin
  python3 oncall.py --data FOLDER unsent             print the alerts with findings to send
  python3 oncall.py --data FOLDER sent KEY...        the user has the findings of these alerts
  python3 oncall.py --data FOLDER failure [--dm]     a check failed, for the reason on stdin
  python3 oncall.py --data FOLDER status             print the shift and the number of alerts
  python3 oncall.py --data FOLDER log                print the shift log as Markdown
  python3 oncall.py --data FOLDER commits [--hours N]  print the recent commits of the repos

FOLDER is the plugin's data folder; it is created when missing. The settings
are in `oncall.json` there, the shift and the alerts in `oncall-state.json`.
Stdin and output are UTF-8 on every platform.

`config set` prints `SAVED: <path>`. Each problem with the settings is one line
`CONFIG: <key>: <what is wrong>`, and nothing is saved. Without settings,
`config show` prints `NO CONFIG`. `slack_url`, the address of the Slack workspace,
is the only setting that may be missing.

`start` prints `SHIFT: started <time>` or `SHIFT: continued <time>`, `stop`
prints `SHIFT: stopped`, and `cursors` prints `CURSOR: <channel id> <ts>` per
channel. `ingest` reads a JSON list of objects with `channel`, `ts`, `text`,
`link`, `monitor_url` and `alert`, and prints one line per alert that changed:
`NEW:`, `REPEAT:`, `REFIRED:` or `RESOLVED:`, then `<key> <title>`. Each problem
with its input is one line `INGEST: <what is wrong>`, and nothing is saved. An
empty `link` is built from `slack_url`, if that is set.
Without an active shift, `cursors` and `ingest` print `NO SHIFT`. When another
command holds the lock for too long, a command prints `LOCKED`.

`claim` prints a JSON list of the oldest alerts that wait for an investigation,
or whose investigation began 20 minutes ago or more and left no findings. When
more than 5 alerts wait, it prints `{"storm": [...], "alerts": [...]}`, where
`storm` has the key and title of each alert that still waits. `listed` prints
`LISTED: <key>` for each alert that was waiting, so nobody investigates it unasked.
`show` prints the stored alert as JSON, and with it `first_seen` and `last_seen`:
`first_ts` and `last_ts` as times in UTC, which are not stored.

`record` reads a JSON object with `cause`, `confidence`, `evidence`, `impact`,
`next_steps` and `not_checked`, and prints `RECORDED: <key>`. Each problem with
it is one line `RECORD: <field>: <what is wrong>`, and nothing is saved. `sent`
prints `SENT: <key>` for each alert that had findings to send, and leaves the
others as they are. An unknown key prints `NO ALERT: <key>`, and nothing is saved.

`failure` prints `NOTIFY` when the user must hear about it, at most once in 60
minutes until an `ingest` succeeds, otherwise `QUIET`. `failure --dm` is for a DM
that can't be sent. It has a limit of its own, which holds until `sent` or `listed`
marks an alert. `log` is about the active shift or the last one, and prints
`NO SHIFT` when there was none.

`commits` prints `REPO: <path>` for each repo in the settings, then its latest
commits of the last 24 hours (or N) on all branches, without stashes, at most 20,
as `<short hash> <time> <subject>`, or `none`. A repo that git can't read is one
line `SKIPPED: <path> <reason>`.

Exit codes: 0 done, 1 a file can't be read or written, 2 bad settings, input or
usage, or an unknown key, 3 no settings or no shift, 4 locked.
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlsplit

CONFIG_FILE = "oncall.json"
STATE_FILE = "oncall-state.json"
LOCK_FOLDER = "oncall.lock"
LOCK_WAIT = 5  # seconds to wait for another command
LOCK_STALE = 30  # seconds after which a lock was left behind by a crash
RETRY_FOR = 1  # seconds in which a refused change of a file or folder is tried again
REFIRED_WITHIN = 24 * 3600  # seconds in which the findings of an alert still hold
KEEP_RESOLVED = 7 * 24 * 3600
CLAIM_EXPIRES = 20 * 60  # seconds after which an investigation was left behind by a crash
CLAIM_LIMIT = 4
STORM_OVER = 5  # more waiting alerts than this are a storm
NOTIFY_AGAIN = 60 * 60  # seconds between two messages about failing checks
COMMIT_HOURS = 24
COMMIT_LIMIT = 20  # commits per repo
GIT_TIMEOUT = 60  # seconds
PROGRAM_ENDINGS = (".exe", ".cmd", ".bat") if os.name == "nt" else ("",)
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
# All commands of this script; test_skills.py checks the skills against them.
COMMANDS = ("config set", "config show", "start", "stop", "cursors", "ingest", "claim",
            "listed", "show", "record", "unsent", "sent", "failure", "status", "log",
            "commits")
STATES = ("pending", "investigating", "analyzed", "listed", "notified")
CONFIDENCES = ("high", "medium", "low")
NO_TEXT = "(no text)"  # the title of an alert without any text
ALERT_SOURCES = ("grafana", "datadog")  # the tools the skills can query
CRON_FIELDS = (("minute", 0, 59), ("hour", 0, 23), ("day of month", 1, 31),
               ("month", 1, 12), ("day of week", 0, 7))
CRON_ITEM = re.compile(r"(?:(\*)|([0-9]{1,4})(?:-([0-9]{1,4}))?)(?:/([0-9]{1,4}))?")
# Control characters, line separators and lone surrogates, which UTF-8 can't hold.
UNSAFE = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")
SURROGATE = re.compile("[\ud800-\udfff]")
# Seconds since 1970. The limit on digits refuses milliseconds, which would move
# a cursor so far ahead that every later alert is skipped.
SLACK_TS = re.compile(r"[0-9]{1,10}(?:\.[0-9]{1,9})?")
LINK_TS = re.compile(r"[0-9]{10}\.[0-9]{6}")  # only the exact time stamp gives a link that works
SLACK_URL = re.compile(r"https://(?!app\.)[a-z0-9-]+(?:\.[a-z0-9-]+)*\.slack(?:-gov)?\.com/?")
GRAFANA_PREFIX = re.compile(r"\[(FIRING|RESOLVED)\b[^\]]*\]", re.IGNORECASE)
DATADOG_PREFIX = re.compile(
    r"(?:(?:re-)?triggered|warn|no data|(resolved|recovered)):", re.IGNORECASE)
MONITOR_PATHS = (("grafana", re.compile(r"/alerting/grafana/([^/]+)/view(?:/|$)")),
                 ("datadog", re.compile(r"/monitors/([0-9]+)(?:/|$)")))


class NoConfig(Exception):
    """There is no settings file yet."""


class Invalid(Exception):
    """Something is not valid. Carries one text per problem."""

    def __init__(self, *problems):
        super().__init__("\n".join(problems))
        self.problems = problems


class BadConfig(Invalid):
    """The settings are not valid. Each problem is `<key>: <what is wrong>`."""


class BadState(Exception):
    """The state file is damaged."""


class BadInput(Invalid):
    """The messages for `ingest` are not valid."""


class BadRecord(Invalid):
    """The findings are not valid. Each problem is `<field>: <what is wrong>`."""


class UnknownAlert(Exception):
    """There are no alerts with these keys."""

    def __init__(self, *keys):
        super().__init__("\n".join(keys))
        self.keys = keys


class NoShift(Exception):
    """No shift is active, or none was ever started."""


class Locked(Exception):
    """Another command holds the lock."""


class NoProgram(Exception):
    """There is no such program that can be used. The text is the reason."""


class ProgramFailed(Exception):
    """A program failed. The text is the reason, on one line."""


def emit(line):
    """Print one line; a line break in a value must not forge another one."""
    print(UNSAFE.sub(" ", line))


def patiently(change, *paths, errors=PermissionError):
    """Call `change` with the paths; on these errors try again for a moment.

    Windows refuses to replace or remove what another process is looking at.
    """
    deadline = time.monotonic() + RETRY_FOR
    while True:
        try:
            return change(*paths)
        except errors:
            if time.monotonic() >= deadline:
                raise
        time.sleep(0.02)


def print_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def write_json(path, value):
    """Replace the file in one move, so a crash never leaves half a file."""
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    folder, name = os.path.split(os.path.abspath(path))
    handle, tmp = tempfile.mkstemp(prefix=name + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        patiently(os.replace, tmp, path)
    except BaseException:
        os.remove(tmp)
        raise


# Each check returns what is wrong with the value, one text per problem.

def _check_text(value):
    if not isinstance(value, str) or not value.strip():
        return ["must be a non-empty text"]
    if UNSAFE.search(value):
        return ["must not contain control characters"]
    return []


def _check_version(value):
    return [] if type(value) is int and value == 1 else ["must be the number 1"]


def _check_entry(value):
    if not isinstance(value, dict) or set(value) != {"id", "name"}:
        return ['must be an object with exactly "id" and "name"']
    return [f"{k} {problem}" for k in ("id", "name") for problem in _check_text(value[k])]


def _check_channels(value):
    if not isinstance(value, list) or not value:
        return ["must be a non-empty list of channels"]
    return [f"item {i} {problem}" for i, entry in enumerate(value, 1)
            for problem in _check_entry(entry)]


def _check_handoff(value):
    return [] if value is None else _check_entry(value)


def _check_cron_item(item, name, low, high):
    m = CRON_ITEM.fullmatch(item)
    if not m:
        return [f"{name}: {item!r} is not `*`, a number or a range"]
    star, first, last, step = m.groups()
    if step and not star and not last:
        return [f"{name}: {item!r} has a step, which needs `*` or a range"]
    if step and int(step) < 1:
        return [f"{name}: the step in {item!r} must be at least 1"]
    if star:
        return []
    if any(not low <= int(n) <= high for n in (first, last or first)):
        return [f"{name}: {item!r} is outside {low}-{high}"]
    if last and int(first) > int(last):
        return [f"{name}: the range {item!r} runs backwards"]
    return []


def _check_schedule(value):
    problems = _check_text(value)
    if problems:
        return problems
    if re.search(r"[^\S ]", value):  # such as a no-break space, which cron doesn't split at
        return ["must have only plain spaces between the fields"]
    fields = value.split()
    if len(fields) != len(CRON_FIELDS):
        return [f"must have 5 fields, not {len(fields)}"]
    return [problem for field, limits in zip(fields, CRON_FIELDS)
            for item in field.split(",") for problem in _check_cron_item(item, *limits)]


def _check_sources(value):
    if not isinstance(value, list) or not value:
        return ["must be a non-empty list of: " + ", ".join(ALERT_SOURCES)]
    problems = [f"unknown source {json.dumps(x)}; known: {', '.join(ALERT_SOURCES)}"
                for x in value if x not in ALERT_SOURCES]
    return problems + [f"{x} is listed more than once"
                       for x in ALERT_SOURCES if value.count(x) > 1]


def _check_repos(value):
    if not isinstance(value, list):
        return ["must be a list of folders"]
    problems = []
    for i, path in enumerate(value, 1):
        wrong = _check_text(path)
        if not wrong and not os.path.isabs(path):
            wrong = [f"must be an absolute path: {path}"]
        problems += [f"item {i} {problem}" for problem in wrong]
    return problems


def _check_new_repos(value):
    """Like _check_repos, and the folders must exist."""
    problems = _check_repos(value)
    if isinstance(value, list):
        problems += [f"no such folder: {path}" for path in value
                     if not _check_repos([path]) and not os.path.isdir(path)]
    return problems


def _check_slack_url(value):
    if value is None or isinstance(value, str) and SLACK_URL.fullmatch(value):
        return []
    return ["must be null or the address of the workspace alone, such as "
            "https://example.slack.com (not app.slack.com)"]


CONFIG_KEYS = {
    "version": _check_version,
    "alert_channels": _check_channels,
    "dm_user": _check_entry,
    "handoff_channel": _check_handoff,
    "schedule": _check_schedule,
    "alert_sources": _check_sources,
    "repos": _check_repos,
    "slack_url": _check_slack_url,
}
OPTIONAL_KEYS = ("slack_url",)  # settings saved by an earlier version don't have it


def parse_config(data, source, checks=CONFIG_KEYS):
    """The valid settings in `data` (bytes); BadConfig otherwise. `source` names the input."""
    try:
        config = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError) as e:
        raise BadConfig(f"{source}: not JSON: {e}") from None
    if not isinstance(config, dict):
        raise BadConfig(f"{source}: must be a JSON object")
    problems = []
    for key, check in checks.items():
        if key in config:
            found = check(config[key])
        else:
            found = [] if key in OPTIONAL_KEYS else ["is missing"]
        problems += [f"{key}: {problem}" for problem in found]
    problems += [f"{key}: unknown key" for key in config if key not in checks]
    if problems:
        raise BadConfig(*problems)
    return config


def load_config(data):
    """The settings saved in the data folder; raises NoConfig or BadConfig.

    A folder in `repos` may be gone by now: only `config set` checks that.
    """
    try:
        with open(os.path.join(data, CONFIG_FILE), "rb") as f:
            content = f.read()
    except FileNotFoundError:
        raise NoConfig() from None
    return parse_config(content, CONFIG_FILE)


def read_stdin(stdin):
    """All of stdin as bytes. `stdin` may be a text or a byte stream."""
    content = getattr(stdin, "buffer", stdin).read()
    return content.encode("utf-8", "surrogatepass") if isinstance(content, str) else content


def cmd_config_set(args, stdin, now):
    config = parse_config(read_stdin(stdin), "input", dict(CONFIG_KEYS, repos=_check_new_repos))
    path = os.path.abspath(os.path.join(args.data, CONFIG_FILE))
    write_json(path, config)
    emit(f"SAVED: {path}")
    return 0


def cmd_config_show(args, stdin, now):
    print_json(load_config(args.data))
    return 0


def load_state(data):
    """The shift, the cursors and the alerts; empty ones when nothing was saved yet."""
    try:
        with open(os.path.join(data, STATE_FILE), "rb") as f:
            content = f.read()
    except FileNotFoundError:
        return {"shift": None, "cursors": {}, "alerts": {}}
    try:
        state = json.loads(content.decode("utf-8"))
    except (ValueError, RecursionError) as e:
        raise BadState(f"{STATE_FILE}: not JSON: {e}") from None
    if (not isinstance(state, dict) or not isinstance(state.get("shift", 0), (dict, type(None)))
            or not all(isinstance(state.get(k), dict) for k in ("cursors", "alerts"))):
        raise BadState(f"{STATE_FILE}: must have a shift, cursors and alerts")
    return state


def save_state(data, state):
    write_json(os.path.join(data, STATE_FILE), state)


# The lock is a folder, and in it a folder with the name of its owner, a unique
# text. To take over a lock that a crash left behind, a command first renames it.

def _in_use(lock):
    """Whether this lock has an owner and is not too old."""
    try:
        return time.time() - os.stat(lock).st_mtime <= LOCK_STALE and bool(os.listdir(lock))
    except FileNotFoundError:
        return False
    except PermissionError:  # Windows, while the folder is being deleted
        return True


def _renamed_locks(lock):
    folder, name = os.path.split(lock)
    return [os.path.join(folder, x) for x in os.listdir(folder) if x.startswith(name + ".")]


def _acquire(lock, owner):
    """Create the lock; raises FileExistsError when another command has it."""
    os.mkdir(lock)
    try:
        os.mkdir(os.path.join(lock, owner))
        # A lock in use may have been renamed by `_take_over`, which puts it back.
        if os.listdir(lock) != [owner] or any(map(_in_use, _renamed_locks(lock))):
            raise FileExistsError(lock)
    except OSError:
        _release(lock, owner)
        raise


def _release(lock, owner):
    """Remove the lock if it is still the owner's, whatever its name is now."""
    with contextlib.suppress(OSError):  # the work is done; the lock goes stale
        for folder in (lock, *_renamed_locks(lock)):
            if os.path.isdir(os.path.join(folder, owner)):
                patiently(os.rmdir, os.path.join(folder, owner))
                # Windows may still see the owner's folder in it for a moment.
                patiently(os.rmdir, folder, errors=OSError)
                break


def _take_over(lock):
    """Remove a lock that is too old.

    Since its age was read, another command may have done the same and created its
    own lock. So look at the age again after the rename, which only one command can
    do, and put a lock in use back. `_acquire` lets nobody in while it is renamed.
    """
    renamed = f"{lock}.{uuid.uuid4().hex}"
    os.rename(lock, renamed)
    while _in_use(renamed):
        try:
            os.rename(renamed, lock)
            return
        except OSError:  # a command that is about to give up has created the folder
            time.sleep(0.01)
    shutil.rmtree(renamed, ignore_errors=True)


@contextlib.contextmanager
def locked(data):
    """Hold the lock while the state is read, changed and saved; raises Locked.

    Don't wait for input inside: a lock that is held for long is taken over.
    """
    lock = os.path.join(data, LOCK_FOLDER)
    owner = uuid.uuid4().hex
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            _acquire(lock, owner)
            break
        except (FileExistsError, FileNotFoundError, PermissionError) as e:
            # Windows refuses access for a moment while the folder is being deleted.
            error = e
        with contextlib.suppress(FileNotFoundError, PermissionError):  # just released
            if time.time() - os.stat(lock).st_mtime > LOCK_STALE:
                _take_over(lock)
                continue
        if time.monotonic() >= deadline:
            if isinstance(error, PermissionError):
                raise error
            raise Locked()
        time.sleep(0.05)
    try:
        yield
    finally:
        _release(lock, owner)


def active_shift(state):
    """The shift that is going on, or None."""
    shift = state["shift"]
    return shift if shift and shift["stopped"] is None else None


def cursor_of(state, channel):
    """The `ts` up to which a channel was read.

    A channel that was added to the settings since `start` is read from the
    start of the shift, so that none of its alerts is missed.
    """
    return state["cursors"].get(channel) or slack_ts(state["shift"]["started"])


def slack_ts(seconds):
    return f"{seconds:.6f}"


def iso_time(seconds):
    """Local time with its UTC offset."""
    return datetime.fromtimestamp(seconds).astimezone().isoformat(timespec="seconds")


def utc_time(seconds):
    # Unlike `fromtimestamp`, this takes a time before 1970 on Windows too.
    return (EPOCH + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _without_last_parentheses(title):
    """The title without the parentheses it ends with, unless nothing would be left."""
    depth = 0
    for i in range(len(title) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(title[i], 0)
        if depth == 0:
            return title[:i].rstrip() or title
    return title  # they don't match


def grafana_title(line):
    """`[FIRING:1] <title> (<labels>)`; None when the line has another form.

    The labels change when alerts join or leave the group, so they are left out.
    """
    m = GRAFANA_PREFIX.match(line)
    if not m:
        return None
    title = line[m.end():].strip()
    if title.endswith(")"):
        title = _without_last_parentheses(title)
    return m.group(1).lower(), title


def datadog_title(line):
    """`Triggered: <title>`; None when the line has another form."""
    m = DATADOG_PREFIX.match(line)
    return m and ("resolved" if m.group(1) else "firing", line[m.end():].strip())


def parse_title(line):
    """The status, `firing` or `resolved`, and the title in the first line of an alert."""
    line = line.strip()
    return grafana_title(line) or datadog_title(line) or ("firing", line)


def monitor_id(url):
    """`grafana:<rule id>` or `datadog:<monitor id>` from a link to a monitor, else empty."""
    try:
        path = urlsplit(url).path
    except ValueError:
        return ""
    for source, pattern in MONITOR_PATHS:
        m = pattern.search(path)
        if m:
            return f"{source}:{m.group(1)}"
    return ""


def alert_key(url, title):
    text = monitor_id(url) + "\n" + " ".join(title.lower().split())
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def slack_link(url, channel, ts):
    """The link to a Slack message, or empty if the workspace or the exact time is unknown."""
    if not url or not LINK_TS.fullmatch(ts):
        return ""
    return f"{url.rstrip('/')}/archives/{channel}/p{ts.replace('.', '')}"


def first_line(text):
    """The first line that is not empty, or `(no text)`, so that no alert is lost."""
    return next((line.strip() for line in text.splitlines() if line.strip()), NO_TEXT)


def _check_message(item, channels):
    """What is wrong with one message, one text per problem."""
    if not isinstance(item, dict):
        return ["must be an object"]
    fields = ("channel", "ts", "text", "link", "monitor_url", "alert")
    missing = [f"{k} is missing" for k in fields if k not in item]
    if missing:
        return missing
    problems = [f"{k} must be a text" for k in ("text", "link", "monitor_url")
                if not isinstance(item[k], str)]
    if item["channel"] not in channels:
        problems.append(f"channel {json.dumps(item['channel'])} is not in the settings")
    if not isinstance(item["ts"], str) or not SLACK_TS.fullmatch(item["ts"]):
        problems.append(f"ts {json.dumps(item['ts'])} must be a Slack time stamp as a text, "
                        'such as "1767000000.000200"')
    if not isinstance(item["alert"], bool):
        problems.append("alert must be true or false")
    return problems


def parse_messages(data, channels):
    """The messages in `data` (bytes), oldest first; BadInput otherwise."""
    try:
        items = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError) as e:
        raise BadInput(f"not JSON: {e}") from None
    if not isinstance(items, list):
        raise BadInput("must be a JSON list")
    problems = [f"item {i} {problem}" for i, item in enumerate(items, 1)
                for problem in _check_message(item, channels)]
    if problems:
        raise BadInput(*problems)
    for item in items:
        for k in ("text", "link", "monitor_url"):  # UTF-8 can't hold half an emoji
            item[k] = SURROGATE.sub("\ufffd", item[k])
    return sorted(items, key=lambda item: Decimal(item["ts"]))


def take_alert(alerts, item, now):
    """Update the alerts with one message; the line to print, or None."""
    status, title = parse_title(first_line(item["text"]))
    key = alert_key(item["monitor_url"], title)
    entry = alerts.get(key)
    if status == "resolved":
        if entry is None or entry["resolved"]:
            return None
        entry.update(resolved=True, last_ts=item["ts"])
        return f"RESOLVED: {key} {entry['title']}"
    latest = {k: item[k] for k in ("text", "link", "monitor_url")}
    if entry is None:
        alerts[key] = dict(latest, key=key, title=title, channel=item["channel"],
                           first_ts=item["ts"], fired_ts=item["ts"], last_ts=item["ts"],
                           count=1, state="pending", resolved=False, claimed_at=None,
                           investigated_at=None, analysis=None)
        return f"NEW: {key} {title}"
    was_resolved = entry["resolved"]
    entry.update(latest, last_ts=item["ts"], count=entry["count"] + 1, resolved=False)
    if was_resolved:  # state files of earlier versions don't have this field
        entry["fired_ts"] = item["ts"]
    word = "REPEAT"
    if was_resolved and entry["state"] not in ("pending", "investigating"):
        investigated = entry["investigated_at"]
        if investigated is not None and now - investigated < REFIRED_WITHIN:
            entry["state"] = "analyzed"
            word = "REFIRED"
        else:
            entry.update(state="pending", claimed_at=None, investigated_at=None, analysis=None)
            word = "NEW"
    return f"{word}: {key} {entry['title']}"


def channel_ids(data):
    return [channel["id"] for channel in load_config(data)["alert_channels"]]


def cmd_start(args, stdin, now):
    channels = channel_ids(args.data)
    with locked(args.data):
        state = load_state(args.data)
        shift = active_shift(state)
        word = "continued" if shift else "started"
        if not shift:
            shift = state["shift"] = {"started": now, "stopped": None}
            state["cursors"] = {}
            state["alerts"] = {
                key: entry for key, entry in state["alerts"].items()
                if not entry["resolved"] or now - float(entry["last_ts"]) <= KEEP_RESOLVED}
        for channel in channels:
            state["cursors"].setdefault(channel, slack_ts(now))
        save_state(args.data, state)
    emit(f"SHIFT: {word} {iso_time(shift['started'])}")
    return 0


def cmd_stop(args, stdin, now):
    with locked(args.data):
        state = load_state(args.data)
        shift = active_shift(state)
        if shift:
            shift["stopped"] = now
            save_state(args.data, state)
    emit("SHIFT: stopped")
    return 0


def cmd_cursors(args, stdin, now):
    channels = channel_ids(args.data)
    state = load_state(args.data)
    if not active_shift(state):
        raise NoShift()
    for channel in channels:
        emit(f"CURSOR: {channel} {cursor_of(state, channel)}")
    return 0


def cmd_ingest(args, stdin, now):
    config = load_config(args.data)
    channels = [channel["id"] for channel in config["alert_channels"]]
    content = read_stdin(stdin)
    lines = []
    with locked(args.data):
        state = load_state(args.data)
        if not active_shift(state):
            raise NoShift()
        for item in parse_messages(content, channels):
            channel = item["channel"]
            if Decimal(item["ts"]) <= Decimal(cursor_of(state, channel)):
                continue
            state["cursors"][channel] = item["ts"]
            if item["alert"]:
                item["link"] = item["link"].strip() or slack_link(
                    config.get("slack_url"), channel, item["ts"])
                lines.append(take_alert(state["alerts"], item, now))
        state.pop("failed_at", None)
        save_state(args.data, state)
    for line in filter(None, lines):
        emit(line)
    return 0


def find_alerts(state, keys):
    """The entries with these keys, each once; UnknownAlert when one doesn't exist."""
    keys = list(dict.fromkeys(keys))
    unknown = [key for key in keys if key not in state["alerts"]]
    if unknown:
        raise UnknownAlert(*unknown)
    return [state["alerts"][key] for key in keys]


def oldest_first(entries):
    return sorted(entries, key=lambda entry: Decimal(entry["first_ts"]))


def cmd_claim(args, stdin, now):
    with locked(args.data):
        state = load_state(args.data)
        waiting = oldest_first(
            entry for entry in state["alerts"].values()
            if entry["state"] == "pending" or (entry["state"] == "investigating"
                                               and now - entry["claimed_at"] >= CLAIM_EXPIRES))
        pending = [entry for entry in waiting if entry["state"] == "pending"]
        claimed = waiting[:args.limit]
        for entry in claimed:
            entry.update(state="investigating", claimed_at=now)
        if claimed:
            save_state(args.data, state)
    if len(pending) > STORM_OVER:
        others = [{"key": entry["key"], "title": entry["title"]}
                  for entry in pending if entry["state"] == "pending"]
        print_json({"storm": others, "alerts": claimed})
    else:
        print_json(claimed)
    return 0


def cmd_listed(args, stdin, now):
    with locked(args.data):
        state = load_state(args.data)
        entries = [entry for entry in find_alerts(state, args.keys) if entry["state"] == "pending"]
        for entry in entries:
            entry["state"] = "listed"
        if entries:  # a DM worked
            state.pop("dm_failed_at", None)
        save_state(args.data, state)
    for entry in entries:
        emit(f"LISTED: {entry['key']}")
    return 0


def cmd_show(args, stdin, now):
    entry, = find_alerts(load_state(args.data), [args.key])
    print_json(dict(entry, first_seen=utc_time(float(entry["first_ts"])),
                    last_seen=utc_time(float(entry["last_ts"]))))
    return 0


def _check_string(value):
    return [] if isinstance(value, str) else ["must be a text"]


def _check_strings(value):
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return []
    return ["must be a list of texts"]


def _check_confidence(value):
    return [] if value in CONFIDENCES else ["must be one of: " + ", ".join(CONFIDENCES)]


ANALYSIS_KEYS = {
    "cause": _check_string,
    "confidence": _check_confidence,
    "evidence": _check_strings,
    "impact": _check_string,
    "next_steps": _check_strings,
    "not_checked": _check_strings,
}


def parse_analysis(data):
    """The findings in `data` (bytes), without unknown fields; BadRecord otherwise."""
    try:
        found = json.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError) as e:
        raise BadRecord(f"input: not JSON: {e}") from None
    if not isinstance(found, dict):
        raise BadRecord("input: must be a JSON object")
    problems = [f"{key}: {problem}" for key, check in ANALYSIS_KEYS.items()
                for problem in (check(found[key]) if key in found else ["is missing"])]
    if problems:
        raise BadRecord(*problems)

    def clean(value):  # UTF-8 can't hold half an emoji
        if isinstance(value, list):
            return [clean(x) for x in value]
        return SURROGATE.sub("\ufffd", value)
    return {key: clean(found[key]) for key in ANALYSIS_KEYS}


def cmd_record(args, stdin, now):
    content = read_stdin(stdin)
    with locked(args.data):
        state = load_state(args.data)
        entry, = find_alerts(state, [args.key])
        entry.update(analysis=parse_analysis(content), state="analyzed", investigated_at=now)
        save_state(args.data, state)
    emit(f"RECORDED: {args.key}")
    return 0


def cmd_unsent(args, stdin, now):
    alerts = load_state(args.data)["alerts"].values()
    print_json(oldest_first(entry for entry in alerts if entry["state"] == "analyzed"))
    return 0


def cmd_sent(args, stdin, now):
    with locked(args.data):
        state = load_state(args.data)
        # An alert that is still waiting must not be marked as sent.
        entries = [entry for entry in find_alerts(state, args.keys) if entry["state"] == "analyzed"]
        for entry in entries:
            entry["state"] = "notified"
        if entries:  # a DM worked
            state.pop("dm_failed_at", None)
        save_state(args.data, state)
    for entry in entries:
        emit(f"SENT: {entry['key']}")
    return 0


def cmd_failure(args, stdin, now):
    read_stdin(stdin)  # the caller tells the user the reason; only the time is kept
    field = "dm_failed_at" if args.dm else "failed_at"
    with locked(args.data):
        state = load_state(args.data)
        failed_at = state.get(field)
        notify = failed_at is None or now - failed_at >= NOTIFY_AGAIN
        if notify:
            state[field] = now
            save_state(args.data, state)
    emit("NOTIFY" if notify else "QUIET")
    return 0


def cmd_status(args, stdin, now):
    state = load_state(args.data)
    shift = state["shift"]
    if not shift:
        emit("NO SHIFT")
    elif active_shift(state):
        emit(f"SHIFT: active since {iso_time(shift['started'])}")
    else:
        emit(f"SHIFT: stopped {iso_time(shift['stopped'])}")
    alerts = state["alerts"].values()
    for name in STATES:
        count = sum(entry["state"] == name for entry in alerts)
        if count:
            emit(f"{name}: {count}")
    emit(f"open: {sum(not entry['resolved'] for entry in alerts)}")
    return 0


def log_entry(entry):
    """The Markdown lines about one alert."""
    lines = ["", f"### {entry['title'] or '(no title)'}", "",
             f"- Count: {entry['count']}",
             f"- First: {iso_time(float(entry['first_ts']))}",
             f"- Last: {iso_time(float(entry['last_ts']))}",
             f"- Link: {entry['link'] or 'none'}"]
    found = entry["analysis"]
    if not found:
        return lines + ["- Cause: not investigated"]
    lines += [f"- Cause: {found['cause'] or 'none'}",
              f"- Confidence: {found['confidence']}",
              f"- Impact: {found['impact'] or 'none'}"]
    if not found["next_steps"]:
        return lines + ["- Next steps: none"]
    return lines + ["- Next steps:"] + [f"  - {step}" for step in found["next_steps"]]


def cmd_log(args, stdin, now):
    state = load_state(args.data)
    shift = state["shift"]
    if not shift:
        raise NoShift()
    # Compared like the cursors, so that every alert of this shift is in.
    started = Decimal(slack_ts(shift["started"]))
    alerts = oldest_first(state["alerts"].values())
    sections = (("Open", [e for e in alerts if not e["resolved"]]),
                ("Resolved", [e for e in alerts
                              if e["resolved"] and Decimal(e["last_ts"]) > started]))
    end = "still active" if active_shift(state) else f"ended {iso_time(shift['stopped'])}"
    lines = [f"Shift: started {iso_time(shift['started'])}, {end}"]
    for name, entries in sections:
        lines += ["", f"## {name}"]
        for entry in entries:
            lines += log_entry(entry)
        if not entries:
            lines += ["", "none"]
    for line in lines:
        emit(line)
    return 0


def find_program(name, prefix=""):
    """The path of a program; raises NoProgram. `prefix` starts the reason.

    Only the absolute folders in PATH count. `shutil.which` also looks in the current
    folder on Windows, which may be a repo with any content.
    """
    for folder in os.environ.get("PATH", os.defpath).split(os.pathsep):
        for ending in PROGRAM_ENDINGS if os.path.isabs(folder) else ():
            path = os.path.join(folder, name + ending)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                if ending in (".cmd", ".bat"):  # Windows would run it through a shell
                    raise NoProgram(f"{name} is a .cmd file, install the {name}.exe binary")
                return path
    raise NoProgram(prefix + "not installed")


def run_program(command, timeout, prefix=""):
    """The output, as bytes; raises ProgramFailed. `prefix` starts a reason of our own."""
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ProgramFailed(f"{prefix}timed out after {timeout} seconds") from None
    except (OSError, ValueError) as e:  # ValueError: a null character in an argument
        raise ProgramFailed(f"{prefix}can't be started: {e}") from None
    if done.returncode != 0:
        lines = done.stderr.decode("utf-8", "replace").splitlines()
        raise ProgramFailed(next((line.strip() for line in lines if line.strip()),
                                 f"{prefix}exit code {done.returncode}"))
    return done.stdout


def recent_commits(repo, since):
    """One line per commit since this time (seconds), latest first.

    Raises NoProgram or ProgramFailed.
    """
    out = run_program(
        [find_program("git", "git is "), "-C", repo, "log", "--exclude=refs/stash", "--all",
         f"--since={utc_time(since)}", f"--max-count={COMMIT_LIMIT}", "--no-show-signature",
         "--encoding=UTF-8", "--format=%h %cI %s"], GIT_TIMEOUT, "git ")
    return [line for line in out.decode("utf-8", "replace").split("\n") if line]


def cmd_commits(args, stdin, now):
    since = max(int(now) - args.hours * 3600, 0)
    for repo in load_config(args.data)["repos"]:
        try:
            commits = recent_commits(repo, since)
        except (NoProgram, ProgramFailed) as e:
            emit(f"SKIPPED: {repo} {e}")
            continue
        emit(f"REPO: {repo}")
        for line in commits or ["none"]:
            emit(line)
    return 0


def at_least_one(text):
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def parser():
    p = argparse.ArgumentParser(description="Settings, shift and alerts of the on-call skills.")
    p.add_argument("--data", required=True, metavar="FOLDER", help="the plugin's data folder")
    sub = p.add_subparsers(dest="command", required=True)
    config = sub.add_parser("config", help="save or show the settings")
    actions = config.add_subparsers(dest="action", required=True)
    actions.add_parser("set", help="save the JSON object on stdin").set_defaults(run=cmd_config_set)
    actions.add_parser("show", help="print the settings").set_defaults(run=cmd_config_show)
    sub.add_parser("start", help="start a shift, or go on with the active one"
                   ).set_defaults(run=cmd_start)
    sub.add_parser("stop", help="end the shift, keep the alerts").set_defaults(run=cmd_stop)
    sub.add_parser("cursors", help="print how far each channel was read"
                   ).set_defaults(run=cmd_cursors)
    sub.add_parser("ingest", help="take in the JSON list of messages on stdin"
                   ).set_defaults(run=cmd_ingest)
    claim = sub.add_parser("claim", help="give out the oldest alerts to investigate")
    claim.add_argument("--limit", type=at_least_one, default=CLAIM_LIMIT, metavar="N",
                       help="how many alerts at most (default: %(default)s)")
    claim.set_defaults(run=cmd_claim)
    for name, run, text in (
            ("listed", cmd_listed, "the user has the titles of these alerts"),
            ("sent", cmd_sent, "the user has the findings of these alerts")):
        command = sub.add_parser(name, help=text)
        command.add_argument("keys", nargs="+", metavar="KEY")
        command.set_defaults(run=run)
    for name, run, text in (
            ("show", cmd_show, "print one alert as JSON"),
            ("record", cmd_record, "save the findings, a JSON object on stdin")):
        command = sub.add_parser(name, help=text)
        command.add_argument("key", metavar="KEY")
        command.set_defaults(run=run)
    for name, run, text in (
            ("unsent", cmd_unsent, "print the alerts with findings to send"),
            ("status", cmd_status, "print the shift and the number of alerts"),
            ("log", cmd_log, "print the shift log as Markdown")):
        sub.add_parser(name, help=text).set_defaults(run=run)
    failure = sub.add_parser("failure", help="a check failed, for the reason on stdin")
    failure.add_argument("--dm", action="store_true",
                         help="a DM can't be sent; has a limit of its own")
    failure.set_defaults(run=cmd_failure)
    commits = sub.add_parser("commits", help="print the recent commits of the repos")
    commits.add_argument("--hours", type=at_least_one, default=COMMIT_HOURS, metavar="N",
                         help="how far back to look (default: %(default)s)")
    commits.set_defaults(run=cmd_commits)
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
    except NoConfig:
        emit("NO CONFIG")
        return 3
    except BadConfig as e:
        for problem in e.problems:
            emit(f"CONFIG: {problem}")
        return 2
    except BadInput as e:
        for problem in e.problems:
            emit(f"INGEST: {problem}")
        return 2
    except BadRecord as e:
        for problem in e.problems:
            emit(f"RECORD: {problem}")
        return 2
    except UnknownAlert as e:
        for key in e.keys:
            emit(f"NO ALERT: {key}")
        return 2
    except NoShift:
        emit("NO SHIFT")
        return 3
    except Locked:
        emit("LOCKED")
        return 4
    except (OSError, BadState) as e:
        emit(f"ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
