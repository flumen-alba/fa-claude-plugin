"""The dependency map: which repos share which data.

A *surface* is something two repos share, identified by a kind and a name.
A *facts* object says what one repo produces and consumes:

    {"repo": "billing-mfe", "commit": "<sha>", "scanned": "YYYY-MM-DD",
     "produces": [<entry>], "consumes": [<entry>]}

An entry is {"kind", "name", "file", "line"}, plus optional "source" ("scan",
the default, or "manual"), "note" and "not_seen_since" (YYYY-MM-DD). A manual
entry may leave out "file" and "line". build_map joins the facts of all repos
into one map.

In the map folder, the facts of a repo are in facts/<repo>.json and the joined
map is dependency-map.json.

Usage:
    depmap.py merge --map <folder>            merge one facts object from stdin into its facts file
    depmap.py build --map <folder>            write dependency-map.json
    depmap.py stale --map <folder> --repo <name>=<path>...
                                              say which repos have commits that were not scanned

Exit code: 0 on success, 1 if the input or a stored facts file is invalid (one
"FACTS: <problem>" line each, nothing written), 2 on bad usage or an unreadable
file.

The map says where to look, never that something is safe.
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys

KINDS = ("event", "endpoint", "table", "storage-key", "url-param", "flag",
         "package", "file", "other")
SIDES = ("produces", "consumes")
SOURCES = ("scan", "manual")

MAP_FILE = "dependency-map.json"
TOO_DEEP = "JSON is nested too deeply"

REPO_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Full or abbreviated; 4 is git's shortest abbreviation.
COMMIT = re.compile(r"[0-9a-fA-F]{4,64}")
# Control characters and line separators: in a scanned name, they could forge a
# line in the output of a script that prints it.
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
# A path parameter: ${id}, {id} (also {}), [id] or [[...id]], and :id. A colon
# right after a word or another parameter is a custom verb (/orders/{id}:cancel).
PARAM = re.compile(r"\$?\{[^{}]*\}|\[\[[^\[\]]+\]\]|\[[^\[\]]+\]|(?<![\w}\]]):[A-Za-z_]\w*")


def validate_facts(facts):
    """The problems in a facts object, one message each; an empty list if it is valid."""
    if not isinstance(facts, dict):
        return ["facts is not an object"]
    out = [f"missing key: {key}" for key in ("repo", "commit", "scanned") + SIDES
           if key not in facts]
    if "repo" in facts:
        repo = facts["repo"]
        if not isinstance(repo, str) or not REPO_NAME.fullmatch(repo):
            out.append(f"bad repo name: {repo!r}")
    if "commit" in facts:
        commit = facts["commit"]
        if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
            out.append(f"commit is not a commit hash: {commit!r}")
    if "scanned" in facts:
        out += _date_problems("scanned", facts["scanned"])
    for side in SIDES:
        entries = facts.get(side, [])
        if not isinstance(entries, list):
            out.append(f"{side} is not a list")
            continue
        for i, entry in enumerate(entries):
            out += [f"{side}[{i}]: {p}" for p in _entry_problems(entry)]
    return out


def _entry_problems(entry):
    if not isinstance(entry, dict):
        return ["entry is not an object"]
    required = ("kind", "name")
    if entry.get("source") != "manual":
        required += ("file", "line")
    out = [f"missing key: {key}" for key in required if key not in entry]
    if "kind" in entry and entry["kind"] not in KINDS:
        out.append(f"unknown kind: {entry['kind']!r}")
    if "name" in entry:
        name = entry["name"]
        if not isinstance(name, str):
            out.append(f"name is not a string: {name!r}")
        elif not name.strip():
            out.append("empty name")
        elif CONTROL.search(name):
            out.append(f"name has a control character: {name!r}")
    if "file" in entry:
        out += _file_problems(entry["file"])
    if "line" in entry:
        line = entry["line"]
        # bool is an int in Python, but true is not a line number.
        if not isinstance(line, int) or isinstance(line, bool) or line < 1:
            out.append(f"line is not a positive integer: {line!r}")
    if "source" in entry and entry["source"] not in SOURCES:
        out.append(f"unknown source: {entry['source']!r}")
    if "not_seen_since" in entry:
        out += _date_problems("not_seen_since", entry["not_seen_since"])
    return out


def _date_problems(key, value):
    # The pattern is needed too: from Python 3.11, fromisoformat also takes 20261227.
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            datetime.date.fromisoformat(value)
            return []
        except ValueError:
            pass
    return [f"{key} is not a YYYY-MM-DD date: {value!r}"]


def _file_problems(file):
    """Checked as text, so that Windows and macOS give the same answer."""
    if not isinstance(file, str) or not file.strip():
        return [f"file is not a path: {file!r}"]
    out = []
    if re.match(r"[\\/]|[A-Za-z]:", file):
        out.append(f"file is an absolute path: {file!r}")
    parts = re.split(r"[\\/]", file)
    if ".." in parts:
        out.append(f"file has a '..' part: {file!r}")
    # One form per path: another spelling is a new entry on a rescan, and never matches git's paths.
    if "." in parts:
        out.append(f"file has a '.' part: {file!r}")
    # Not for leading separators: those make the path absolute, which is reported above.
    if re.search(r"[^\\/][\\/]([\\/]|\Z)", file):
        out.append(f"file has an empty part: {file!r}")
    if "\\" in file:
        out.append(f"file has a backslash instead of '/': {file!r}")
    if CONTROL.search(file):
        out.append(f"file has a control character: {file!r}")
    return out


def _split_endpoint(name):
    """(method, rest) of an endpoint name; the method is "" if it has none."""
    name = name.strip()
    match = re.match(r"([^\s/]+)\s+(\S.*)", name, re.S)
    return match.groups() if match else ("", name)


def surface_key(kind, name):
    """(kind, name) that is equal for two spellings of the same surface."""
    if kind != "endpoint":
        return kind, name
    method, rest = _split_endpoint(name)
    if "/" in rest:
        rest = PARAM.sub("{}", rest)
    return kind, f"{method.upper()} {rest}" if method else rest


def search_text(kind, name):
    """The text to look for in code that uses the surface."""
    if kind != "endpoint":
        return name
    rest = _split_endpoint(name)[1]
    if "/" not in rest:
        return rest
    # max returns the first of several equally long pieces.
    return max(PARAM.split(rest), key=len) or rest


def mentions(line, text):
    """True if line has text, not as a part of a longer word."""
    if not text:
        return False
    before = r"(?<!\w)" if re.match(r"\w", text[0]) else ""
    after = r"(?!\w)" if re.match(r"\w", text[-1]) else ""
    return re.search(before + re.escape(text) + after, line) is not None


def _entry_order(entry):
    # The JSON text decides ties, so the order of the input never matters.
    return (entry["repo"], entry.get("file", ""), entry.get("line", 0),
            json.dumps(entry, sort_keys=True))


def build_map(all_facts, today):
    """Join valid facts objects, one per repo, into one map."""
    repos, surfaces = {}, {}
    for facts in sorted(all_facts, key=lambda f: f["repo"]):
        repo = facts["repo"]
        repos[repo] = {"commit": facts["commit"], "scanned": facts["scanned"]}
        for side, users in (("produces", "producers"), ("consumes", "consumers")):
            for entry in facts[side]:
                kind, name = key = surface_key(entry["kind"], entry["name"])
                surface = surfaces.setdefault(
                    key, {"kind": kind, "name": name, "producers": [], "consumers": []})
                surface[users].append(dict(entry, repo=repo))
    for surface in surfaces.values():
        surface["producers"].sort(key=_entry_order)
        surface["consumers"].sort(key=_entry_order)
    return {"generated": today, "repos": repos,
            "surfaces": [surfaces[key] for key in sorted(surfaces)]}


def _is_scan(entry):
    return entry.get("source") != "manual"


def _identity(entry):
    """What makes two entries on one side the same; the line may move."""
    return surface_key(entry["kind"], entry["name"]) + (entry.get("file"),)


def _missing(old, new, side):
    """The scan entries of old that the scan in new did not find."""
    found = {_identity(e) for e in new[side] if _is_scan(e)}
    return [e for e in old[side] if _is_scan(e) and _identity(e) not in found]


def merge_facts(old, new, today):
    """The new facts of a repo, plus what only its old facts (or None) have.

    Both must be valid. An old scan entry that is gone is kept and marked with
    not_seen_since; an old manual entry is kept as it is.
    """
    merged = dict(new)
    for side in SIDES:
        entries = [{k: v for k, v in e.items() if k != "not_seen_since"} if _is_scan(e) else e
                   for e in new[side]]
        if old is not None:
            entries += [e for e in old[side] if not _is_scan(e) and e not in entries]
            entries += [dict(e, not_seen_since=e.get("not_seen_since", today))
                        for e in _missing(old, new, side)]
        # A fixed order keeps the diff between two scans small.
        entries.sort(key=lambda e: (surface_key(e["kind"], e["name"]), e.get("file", ""),
                                    e.get("line", 0), json.dumps(e, sort_keys=True)))
        merged[side] = entries
    return merged


def parse_repos(values):
    """{name: path} from "<name>=<path>" values; ValueError if one is wrong."""
    repos = {}
    for value in values:
        name, _, path = value.partition("=")
        if not REPO_NAME.fullmatch(name):
            raise ValueError(f"bad repo name in {value!r}, expected <name>=<path>")
        if not path:
            raise ValueError(f"no path in {value!r}, expected <name>=<path>")
        if name in repos:
            raise ValueError(f"repo given twice: {name}")
        repos[name] = path
    return repos


class InvalidFacts(ValueError):
    def __init__(self, problems):
        super().__init__("; ".join(problems))
        self.problems = problems


def _parse_json(data):
    """The JSON value in UTF-8 bytes; ValueError if it can't be read or written back."""
    try:
        value = json.loads(data.decode("utf-8-sig"))
        # An escaped half of a surrogate pair parses, but can't be written as UTF-8.
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError) as e:
        raise ValueError(f"invalid JSON: {e}") from None
    return value


def _parse_facts(data):
    """The facts object in UTF-8 bytes; InvalidFacts if there is a problem."""
    try:
        facts = _parse_json(data)
    except ValueError as e:
        raise InvalidFacts([str(e)]) from None
    try:
        problems = validate_facts(facts)
    except RecursionError:  # a message shows the bad value, and that can be too deep too
        problems = [TOO_DEEP]
    if problems:
        raise InvalidFacts(problems)
    return facts


def _facts_path(map_dir, repo):
    return os.path.join(map_dir, "facts", f"{repo}.json")


def _load_facts(map_dir, repo):
    """The stored facts of a repo, or None if it has none."""
    try:
        with open(_facts_path(map_dir, repo), "rb") as f:
            data = f.read()
    except FileNotFoundError:
        return None
    # People edit these files by hand, so they are checked again.
    try:
        facts = _parse_facts(data)
        if facts["repo"] != repo:
            raise InvalidFacts([f"repo is {facts['repo']!r}, not the name of the file"])
    except InvalidFacts as e:
        raise InvalidFacts([f"facts/{repo}.json: {p}" for p in e.problems]) from None
    return facts


def load_map(map_dir):
    """The joined map that build wrote; OSError or ValueError if it can't be read."""
    path = os.path.join(map_dir, MAP_FILE)
    with open(path, "rb") as f:
        data = f.read()
    try:
        joined = _parse_json(data)
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from None
    if (not isinstance(joined, dict) or not isinstance(joined.get("repos"), dict)
            or not isinstance(joined.get("surfaces"), list)):
        raise ValueError(f"{path}: not a dependency map")
    return joined


def _write_json(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def emit(line):
    """Print one line as UTF-8."""
    # validate_facts refuses these characters in names, but paths and error text
    # are printed too, and a line break in one must not forge a line.
    sys.stdout.buffer.write((CONTROL.sub(" ", line) + "\n").encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def _merge(map_dir):
    new = _parse_facts(sys.stdin.buffer.read())
    repo, today = new["repo"], datetime.date.today().isoformat()
    old = _load_facts(map_dir, repo)
    merged = merge_facts(old, new, today)
    path = _facts_path(map_dir, repo)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _write_json(path, merged)

    old = old or {side: [] for side in SIDES}
    added, lost = [], []
    for side in SIDES:
        known = {_identity(e) for e in old[side]}
        added += [(side, e) for e in new[side] if _identity(e) not in known]
        lost += [(side, e) for e in _missing(old, new, side) if "not_seen_since" not in e]
    found = sum(len(new[side]) for side in SIDES)
    emit(f"MERGED: {repo} — {found} found, {len(added)} new, {len(lost)} not seen")
    for label, entries in (("NEW", added), ("NOT SEEN", lost)):
        for side, e in entries:
            emit(f"{label}: {repo} {side} {e['kind']} {e['name']} {e.get('file', '-')}")


def _too_deep(facts):
    """True if a map with only these facts is nested too deeply to be written."""
    try:
        json.dumps(build_map([facts], ""), indent=2)
    except RecursionError:
        return True
    return False


def _build(map_dir):
    # Without this check, a mistyped folder would give an empty map.
    folder = os.path.join(map_dir, "facts")
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"no facts folder: {folder}")
    all_facts, problems = [], []
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.json"))):
        try:
            all_facts.append(_load_facts(map_dir, os.path.basename(path)[:-len(".json")]))
        except InvalidFacts as e:
            problems += e.problems
    if problems:
        raise InvalidFacts(problems)
    try:
        joined = build_map(all_facts, datetime.date.today().isoformat())
        _write_json(os.path.join(map_dir, MAP_FILE), joined)
    except RecursionError:
        problems = [f"facts/{f['repo']}.json: {TOO_DEEP}" for f in all_facts if _too_deep(f)]
        raise InvalidFacts(problems or [TOO_DEEP]) from None
    shared = sum(len({e["repo"] for e in s["producers"] + s["consumers"]}) > 1
                 for s in joined["surfaces"])
    emit(f"MAP: {len(joined['repos'])} repos, {len(joined['surfaces'])} surfaces, {shared} shared")


def find_git():
    """The path of git; FileNotFoundError if it is not on PATH.

    Started by its bare name, a git.exe in the current folder would run first on
    Windows. So a PATH entry that depends on the current folder doesn't count.
    """
    name = "git.exe" if os.name == "nt" else "git"
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        folder = folder.strip('"') if os.name == "nt" else folder
        path = os.path.join(folder, name)
        if os.path.isabs(folder) and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    raise FileNotFoundError("git was not found on PATH")


def _head(path):
    """The HEAD commit of the git repo whose root is path, or None if it is not one."""
    done = subprocess.run([find_git(), "-C", path, "rev-parse", "--is-inside-work-tree",
                           "--show-prefix", "HEAD"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = done.stdout.splitlines()
    # In a plain folder inside another repo, git answers for that repo and the
    # prefix (the second line) is not empty.
    if done.returncode or len(lines) != 3 or lines[:2] != ["true", ""]:
        return None
    return lines[2]


def _stale(map_dir, repos):
    lines, problems = [], []
    for name, path in repos.items():
        head = _head(path)
        if head is None:
            lines.append(f"MISSING: {name} {path}")
            continue
        try:
            facts = _load_facts(map_dir, name)
        except InvalidFacts as e:
            problems += e.problems
            continue
        if facts is None:
            lines.append(f"STALE: {name} never scanned")
        elif head.startswith(facts["commit"].lower()):
            lines.append(f"FRESH: {name}")
        else:
            lines.append(f"STALE: {name} {facts['commit']} -> {head}")
    if problems:
        raise InvalidFacts(problems)
    for line in lines:
        emit(line)


def main(argv):
    ap = argparse.ArgumentParser(prog="depmap.py", allow_abbrev=False)
    commands = ap.add_subparsers(dest="command", required=True)
    for name in ("merge", "build", "stale"):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument("--map", required=True, metavar="<folder>")
        if name == "stale":
            command.add_argument("--repo", required=True, nargs="+", action="extend",
                                 metavar="<name>=<path>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    try:
        if args.command == "stale":
            try:
                repos = parse_repos(args.repo)
            except ValueError as e:
                ap.error(str(e))
            _stale(args.map, repos)
        elif args.command == "merge":
            _merge(args.map)
        else:
            _build(args.map)
    except InvalidFacts as e:
        for problem in e.problems:
            emit(f"FACTS: {problem}")
        return 1
    except RecursionError:
        # Writing with an indent allows less nesting than reading does. The JSON
        # text is made before the file is opened, so nothing was written.
        emit(f"FACTS: {TOO_DEEP}")
        return 1
    except OSError as e:
        print(f"depmap.py: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
