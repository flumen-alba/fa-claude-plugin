"""Settings, shift and alerts of the on-call skills.

Usage:
  python3 oncall.py --data FOLDER config set    save the JSON object on stdin
  python3 oncall.py --data FOLDER config show   print the saved settings
  python3 oncall.py --data FOLDER start         start a shift, or go on with the active one
  python3 oncall.py --data FOLDER stop          end the shift, keep the alerts
  python3 oncall.py --data FOLDER cursors       print how far each channel was read
  python3 oncall.py --data FOLDER ingest        take in the Slack messages on stdin

FOLDER is the plugin's data folder; it is created when missing. The settings
are in `oncall.json` there, the shift and the alerts in `oncall-state.json`.
Stdin and output are UTF-8 on every platform.

`config set` prints `SAVED: <path>`. Each problem with the settings is one line
`CONFIG: <key>: <what is wrong>`, and nothing is saved. Without settings,
`config show` prints `NO CONFIG`.

`start` prints `SHIFT: started <time>` or `SHIFT: continued <time>`, `stop`
prints `SHIFT: stopped`, and `cursors` prints `CURSOR: <channel id> <ts>` per
channel. `ingest` reads a JSON list of objects with `channel`, `ts`, `text`,
`link`, `monitor_url` and `alert`, and prints one line per alert that changed:
`NEW:`, `REPEAT:`, `REFIRED:` or `RESOLVED:`, then `<key> <title>`. Each problem
with its input is one line `INGEST: <what is wrong>`, and nothing is saved.
Without an active shift, `cursors` and `ingest` print `NO SHIFT`. When another
command holds the lock for too long, a command prints `LOCKED`.

Exit codes: 0 done, 1 a file can't be read or written, 2 bad settings, input or
usage, 3 no settings or no active shift, 4 locked.
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime
from decimal import Decimal
from urllib.parse import urlsplit

CONFIG_FILE = "oncall.json"
STATE_FILE = "oncall-state.json"
LOCK_FOLDER = "oncall.lock"
LOCK_WAIT = 5  # seconds to wait for another command
LOCK_STALE = 30  # seconds after which a lock was left behind by a crash
REFIRED_WITHIN = 24 * 3600  # seconds in which the findings of an alert still hold
KEEP_RESOLVED = 7 * 24 * 3600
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
GRAFANA_PREFIX = re.compile(r"\[(FIRING|RESOLVED)\b[^\]]*\]", re.IGNORECASE)
DATADOG_PREFIX = re.compile(
    r"(?:(?:re-)?triggered|warn|no data|(resolved|recovered)):", re.IGNORECASE)
MONITOR_PATHS = (("grafana", re.compile(r"/alerting/grafana/([^/]+)/view(?:/|$)")),
                 ("datadog", re.compile(r"/monitors/([0-9]+)(?:/|$)")))


class NoConfig(Exception):
    """There is no settings file yet."""


class BadConfig(Exception):
    """The settings are not valid. Carries one `<key>: <what is wrong>` per problem."""

    def __init__(self, *problems):
        super().__init__("\n".join(problems))
        self.problems = problems


class BadState(Exception):
    """The state file is damaged."""


class BadInput(Exception):
    """The messages for `ingest` are not valid. Carries one text per problem."""

    def __init__(self, *problems):
        super().__init__("\n".join(problems))
        self.problems = problems


class NoShift(Exception):
    """No shift is active."""


class Locked(Exception):
    """Another command holds the lock."""


def emit(line):
    """Print one line; a line break in a value must not forge another one."""
    print(UNSAFE.sub(" ", line))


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
        os.replace(tmp, path)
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


CONFIG_KEYS = {
    "version": _check_version,
    "alert_channels": _check_channels,
    "dm_user": _check_entry,
    "handoff_channel": _check_handoff,
    "schedule": _check_schedule,
    "alert_sources": _check_sources,
    "repos": _check_repos,
}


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
        found = check(config[key]) if key in config else ["is missing"]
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
    print(json.dumps(load_config(args.data), ensure_ascii=False, indent=2))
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


@contextlib.contextmanager
def locked(data):
    """Hold the lock while the state is read, changed and saved; raises Locked.

    Don't wait for input inside: a lock that is held for long is taken over.
    """
    lock = os.path.join(data, LOCK_FOLDER)
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            os.mkdir(lock)
            break
        except (FileExistsError, PermissionError) as e:
            # Windows refuses access for a moment while the folder is being deleted.
            error = e
        with contextlib.suppress(FileNotFoundError, PermissionError):  # just released
            if time.time() - os.stat(lock).st_mtime > LOCK_STALE:
                os.rmdir(lock)
                continue
        if time.monotonic() >= deadline:
            if isinstance(error, FileExistsError):
                raise Locked()
            raise error
        time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):  # the work is done; the lock goes stale
            os.rmdir(lock)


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
                           first_ts=item["ts"], last_ts=item["ts"], count=1, state="pending",
                           resolved=False, claimed_at=None, investigated_at=None, analysis=None)
        return f"NEW: {key} {title}"
    was_resolved = entry["resolved"]
    entry.update(latest, last_ts=item["ts"], count=entry["count"] + 1, resolved=False)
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
    channels = channel_ids(args.data)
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
                lines.append(take_alert(state["alerts"], item, now))
        save_state(args.data, state)
    for line in filter(None, lines):
        emit(line)
    return 0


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
