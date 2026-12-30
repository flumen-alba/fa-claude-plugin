"""Settings of the on-call skills.

Usage:
  python3 oncall.py --data FOLDER config set    save the JSON object on stdin
  python3 oncall.py --data FOLDER config show   print the saved settings

FOLDER is the plugin's data folder; it is created when missing. The settings
are in `oncall.json` there. Stdin and output are UTF-8 on every platform.

`config set` prints `SAVED: <path>`. Each problem with the settings is one line
`CONFIG: <key>: <what is wrong>`, and nothing is saved. Without settings,
`config show` prints `NO CONFIG`.

Exit codes: 0 done, 1 a file can't be read or written, 2 bad settings or bad
usage, 3 no settings yet.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import time

CONFIG_FILE = "oncall.json"
ALERT_SOURCES = ("grafana", "datadog")  # the tools the skills can query
CRON_FIELDS = (("minute", 0, 59), ("hour", 0, 23), ("day of month", 1, 31),
               ("month", 1, 12), ("day of week", 0, 7))
CRON_ITEM = re.compile(r"(?:(\*)|([0-9]{1,4})(?:-([0-9]{1,4}))?)(?:/([0-9]{1,4}))?")
# Control characters, line separators and lone surrogates, which UTF-8 can't hold.
UNSAFE = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")


class NoConfig(Exception):
    """There is no settings file yet."""


class BadConfig(Exception):
    """The settings are not valid. Carries one `<key>: <what is wrong>` per problem."""

    def __init__(self, *problems):
        super().__init__("\n".join(problems))
        self.problems = problems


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


def parser():
    p = argparse.ArgumentParser(description="Settings of the on-call skills.")
    p.add_argument("--data", required=True, metavar="FOLDER", help="the plugin's data folder")
    sub = p.add_subparsers(dest="command", required=True)
    config = sub.add_parser("config", help="save or show the settings")
    actions = config.add_subparsers(dest="action", required=True)
    actions.add_parser("set", help="save the JSON object on stdin").set_defaults(run=cmd_config_set)
    actions.add_parser("show", help="print the settings").set_defaults(run=cmd_config_show)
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
    except OSError as e:
        emit(f"ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
