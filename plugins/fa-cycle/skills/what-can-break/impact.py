"""What one change can break in other repos: where to look.

The dependency map comes from the map-dependencies skill. It says where to look,
never that something is safe.

Usage:
    impact.py touched --map <folder> --name <repo> --diff <file>
                                 list the surfaces that a diff of repo <repo> touches
    impact.py uses --map <folder> --name <repo> --repo <name>=<path>...
                   --surface <kind>:<name>...
                                 search the other repos for the names of the surfaces
    impact.py report --out <file>
                                 write one report from the agents' results on stdin

<file> is the output of git diff, or another unified diff. touched prints:
    SURFACE: <kind> <name> (<reason>)    one line per surface, or "SURFACE: none"
    MAP AGE: <days> days                 since the oldest scan in the map

The reason is "name" if a changed line has the surface's name, or "file" if only
a file that the map lists for the surface in this repo changed. A repo that is not
in the map can match only by name; a warning on stderr says so.

uses searches the tracked files in the working tree of each --repo, except the
changed repo <repo>. A surface doesn't have to be in the map. It prints:
    USE: <repo> <kind> <name> <file>:<line> (mapped|new)
                                 "new" if the map does not list that file for the surface;
                                 for each repo and surface, new ones come first
    USE: <repo> <kind> <name> ... and <n> more
                                 after 20 lines for one repo and surface
    GONE: <repo> <kind> <name> <file>
                                 the map lists the file, but no listed file has the name
    NOT CHECKED: <repo> <reason>
                                 "-" as the repo if a name is too short to search for
    MAP AGE: <days> days

NOT CHECKED means unknown, never safe. The repo can have USE lines too, if only
a part of it was searched. That is so if it has git submodules, or files marked
skip-worktree, as in a sparse checkout: git grep skips both. Such a repo gets no
GONE lines. A repo that was searched also gets a NOT CHECKED line for each surface
that the map lists for it in an entry without a file, such as a name built at run
time, if the name was not found there.

report reads the IMPACT: and DATA CHECKS: blocks of one or more impact-analyst
agents, and the NOT CHECKED: lines of uses. It writes a Markdown report to <file>,
creating its folder if needed, and prints it too:
    RESULT: <n> breaks, <n> not checked, <n> safe
    ## Breaks, ## Not checked, ## Safe, ## Data checks
                                 one "- " line per item, "- none" if there are none

A result that it can't read is listed under "Not checked", never dropped: any line
in an IMPACT: block, and elsewhere a line that starts with a verdict. Empty stdin
means that no other repo was found using the surfaces.

Exit code: 0 on success, 2 on bad usage, an unreadable diff, a missing or invalid
map, a report that can't be written, or text on stdin without any result. A repo
that can't be searched is not an error, and neither is a break in the report.
"""
import argparse
import codecs
import datetime
import itertools
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
from depmap import (CONTROL, KINDS, _head, emit, find_git, load_map,  # noqa: E402
                    mentions, parse_repos, search_text, surface_key)

HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
# <file> NUL <line> NUL <text>, as git grep -z prints it; a file name can have a line break.
MATCH = re.compile(rb"([^\0]+)\0(\d+)\0([^\n]*)\n?")

MIN_SEARCH = 4  # characters; a shorter text matches nearly everywhere
MAX_USES = 20  # lines printed per repo and surface

# {verdict: (key in the result of parse_impact, number of fields with the verdict)}
VERDICTS = {"BREAKS": ("breaks", 7), "NOT CHECKED": ("not_checked", 4), "SAFE": ("safe", 5)}
# A line that is meant as a result, also if it is not in a known form.
RESULT = re.compile(r"- (?:{0})\b|(?:{0})\s*\|".format("|".join(VERDICTS)))


def _paths(shown):
    """The paths that a file name in a diff header can stand for."""
    path = shown.split("\t")[0]  # git and diff can put a tab, and diff a date, after the name
    if len(path) > 1 and path[0] == path[-1] == '"':
        # Git writes special characters as C escapes, and non-ASCII ones as octal bytes.
        path = (path[1:-1].encode("utf-8").decode("unicode_escape")
                .encode("latin-1").decode("utf-8", "replace"))
    # The prefix is a/ and b/ by default, but git's settings can change or drop it.
    return {path, path[2:]} if re.match(r"[a-z]/", path) else {path}


def _parse_diff(diff_text):
    """(changed files, text of the added and removed lines); ValueError if it is not a diff."""
    files, changed = set(), []
    old = new = 0  # lines left in the hunk; without them, a removed "-- x" looks like a header
    # Not splitlines: it also splits at characters that are inside a line for git.
    for line in diff_text.split("\n"):
        line = line[:-1] if line.endswith("\r") else line
        if old > 0 or new > 0:
            if line.startswith("\\"):  # "\ No newline at end of file"
                continue
            if line[:1] in ("+", "-"):
                changed.append(line[1:])
            old -= not line.startswith("+")
            new -= not line.startswith("-")
        elif hunk := HUNK.match(line):
            old, new = (int(count or 1) for count in hunk.groups())
        elif line.startswith("diff --git "):
            # The only line with the name of an empty, binary or mode-only change. Its
            # two names have the same length then; a rename has lines of its own.
            names = line[len("diff --git "):]
            half = len(names) // 2
            if names[half:half + 1] == " ":
                files |= _paths(names[:half]) | _paths(names[half + 1:])
        elif line.startswith(("diff --cc ", "diff --combined ")):
            raise ValueError("a combined diff of a merge is not supported")
        elif header := re.match(r"(?:---|\+\+\+|rename from|rename to|copy from|copy to) (.+)", line):
            files |= _paths(header[1])
    if diff_text.strip() and not files:
        raise ValueError("not a unified diff")
    return files, "\n".join(changed)


def touched_surfaces(dep_map, repo, diff_text):
    """The surfaces that a diff of repo touches, in the order of the map.

    Each is {"kind", "name", "reason"}. ValueError if diff_text is not a diff.
    """
    files, changed = _parse_diff(diff_text)
    out = []
    for surface in dep_map["surfaces"]:
        kind, name = surface["kind"], surface["name"]
        # One search in all lines is much faster than one per line, and a name has no line break.
        if mentions(changed, search_text(kind, name)):
            reason = "name"
        elif any(e["repo"] == repo and e.get("file") in files
                 for e in surface["producers"] + surface["consumers"]):
            reason = "file"
        else:
            continue
        out.append({"kind": kind, "name": name, "reason": reason})
    return out


def _unsearched(path):
    """Why git grep would silently skip tracked files in the git repo at path, or None.

    Raises OSError if git can't be started.
    """
    done = subprocess.run([find_git(), "-C", path, "ls-files", "-t", "-s", "-z"],
                          capture_output=True)
    error = done.stderr.decode("utf-8", "replace").strip()
    if done.returncode or error:
        return f"git ls-files failed: {error or f'exit code {done.returncode}'}"
    # An entry is "<tag> <mode> <hash> <stage>\t<file>".
    entries, reasons = done.stdout.split(b"\0"), []
    # A sparse checkout sets this mark, but a user can too, on a file that is on disk.
    if any(entry.startswith(b"S ") for entry in entries):
        reasons.append("some tracked files are marked skip-worktree, as in a sparse checkout")
    if any(entry[2:].startswith(b"160000 ") for entry in entries):
        reasons.append("the files in its git submodules were not searched")
    return "; ".join(reasons) or None


def _grep(path, text):
    """([(file, line)], problem) for the lines in the git repo at path that mention text.

    problem is None if everything was searched. Raises OSError or ValueError if
    git can't be started.
    """
    # The --no- options undo user settings that would change the output.
    done = subprocess.run([find_git(), "-C", path, "grep", "-n", "-I", "-F", "-z",
                           "--no-color", "--no-column", "--no-recurse-submodules", "-e", text],
                          capture_output=True)
    error = done.stderr.decode("utf-8", "replace").strip()
    if done.returncode not in (0, 1):  # 1 is no match
        return [], f"git grep failed: {error or f'exit code {done.returncode}'}"
    found = [(file.decode("utf-8", "replace"), int(line))
             for file, line, content in MATCH.findall(done.stdout)
             if mentions(content.decode("utf-8", "replace"), text)]
    # For a file that it can't read, git prints an error but still exits with 0 or 1.
    return found, f"git grep could not search everything: {error}" if error else None


def _mapped_files(dep_map):
    """{(surface key, repo): the files that the map lists for them}

    None is one of the files if an entry has no file.
    """
    out = {}
    for surface in dep_map["surfaces"]:
        key = surface_key(surface["kind"], surface["name"])
        for entry in surface["producers"] + surface["consumers"]:
            out.setdefault((key, entry["repo"]), set()).add(entry.get("file") or None)
    return out


def _search_repo(repo, path, searches, mapped):
    """The items of find_uses for one repo; searches is [(kind, name)]."""
    if not os.path.isdir(path):
        return [_not_checked(repo, f"no such folder: {path}")]
    try:
        if _head(path) is None:
            return [_not_checked(repo, f"not the root of a git repo with commits: {path}")]
        unsearched = _unsearched(path)
    except OSError as e:
        return [_not_checked(repo, f"git could not be run: {e}")]
    out, problem = [], None
    for kind, name in searches:
        try:
            found, failure = _grep(path, search_text(kind, name))
        except (OSError, ValueError) as e:
            found, failure = [], f"git could not be run: {e}"
        problem = problem or failure
        files = mapped.get((surface_key(kind, name), repo), set())
        out += [{"status": "mapped" if file in files else "new", "repo": repo, "kind": kind,
                 "name": name, "file": file, "line": line} for file, line in found]
        # The name may be in a part that was not searched.
        if not unsearched and not failure and files.isdisjoint(file for file, _ in found):
            out += [{"status": "gone", "repo": repo, "kind": kind, "name": name, "file": file}
                    for file in sorted(files - {None})]
        if None in files and not found:
            result = "the search did not complete" if failure else "the name was not found"
            out.append(_not_checked(repo, f"the map lists it for {kind} {name} without a file, "
                                          f"and {result}"))
    if unsearched or problem:
        out.append(_not_checked(repo, "; ".join(filter(None, (unsearched, problem)))))
    return out


def _not_checked(repo, reason):
    return {"status": "not-checked", "repo": repo, "reason": reason}


def find_uses(dep_map, repo, repos, surfaces):
    """Where the repos other than repo use the surfaces, a list of (kind, name).

    repos is {name: path}. Each item has a "status":
        "mapped" or "new"    {"status", "repo", "kind", "name", "file", "line"}
        "gone"               the same without "line"
        "not-checked"        {"status", "repo", "reason"}; repo is None for a short name

    A repo that was searched only in part has uses and a "not-checked" item. If that is
    because git grep skips some of its files, it has no "gone" items. A searched repo
    also has a "not-checked" item for each surface that the map lists for it without a
    file, if the search found no use of it.
    """
    out, searches = [], {}
    for kind, name in surfaces:
        if len(search_text(kind, name)) >= MIN_SEARCH:
            # Two spellings of one surface are searched once.
            searches.setdefault(surface_key(kind, name), (kind, name))
        else:
            item = _not_checked(None, f"name too short to search: {kind} {name}")
            if item not in out:
                out.append(item)
    mapped = _mapped_files(dep_map)
    for other, path in repos.items():
        if other != repo:
            out += _search_repo(other, path, list(searches.values()), mapped)
    out += [_not_checked(other, "in the map, but no --repo was given for it")
            for other in dep_map["repos"] if other != repo and other not in repos]
    return out


def _oldest_scan(dep_map):
    """The oldest scan date; ValueError if the map has none or its content is wrong."""
    # load_map checks only the outer shape.
    if not dep_map["repos"]:
        raise ValueError("invalid map: it has no repos")
    try:
        for surface in dep_map["surfaces"]:
            texts = [surface["kind"], surface["name"]]
            for entry in surface["producers"] + surface["consumers"]:
                texts += [entry["repo"], entry.get("file", "")]
            if not all(isinstance(text, str) for text in texts):
                raise TypeError("a value is not a string")
        return min(datetime.date.fromisoformat(r["scanned"]) for r in dep_map["repos"].values())
    except (AttributeError, KeyError, TypeError, ValueError) as e:
        raise ValueError(f"invalid map: {type(e).__name__}: {e}") from None


def _parse_item(line):
    """(key, item) for one line of an IMPACT: block, or None if it is not in a known form."""
    if not line.startswith("- "):
        return None
    verdict = line[2:].split("|")[0].strip()
    if verdict not in VERDICTS:
        return None
    key, count = VERDICTS[verdict]
    # A "|" too many, such as one in quoted code, stays in the last field.
    fields = [field.strip() for field in line[2:].split("|", count - 1)]
    if len(fields) < count or not all(fields):
        return None
    kind, _, name = fields[2].partition(" ")
    return key, {"repo": fields[1], "kind": kind, "name": name.strip() or "-", "line": line}


def parse_impact(text):
    """The results of the impact-analyst agents and the NOT CHECKED: lines of uses in text.

    {"breaks", "not_checked", "safe": [{"repo", "kind", "name", "line"}], "data_checks": [text]},
    each without duplicates. A result in no known form is in "not_checked". ValueError if
    there is text, but no IMPACT: block and no NOT CHECKED: line.
    """
    out = {"breaks": [], "not_checked": [], "safe": [], "data_checks": []}

    def add(key, item):
        if item not in out[key]:
            out[key].append(item)

    def not_checked(repo, reason):
        add("not_checked", {"repo": repo, "kind": "-", "name": "-",
                            "line": f"- NOT CHECKED | {repo} | - | {reason}"})

    block, seen = None, False
    empty = False  # the current IMPACT: block has no line yet
    # Not splitlines: it also splits at characters that emit replaces.
    for line in [*text.split("\n"), "DATA CHECKS:"]:  # the last one ends an open block
        line = CONTROL.sub(" ", line).strip()
        if line in ("IMPACT:", "DATA CHECKS:"):
            if empty:  # an agent without a result must not look like one without breaks
                not_checked("-", "unreadable result: IMPACT:")
            block, empty = line, line == "IMPACT:"
            seen = seen or empty
        elif line.startswith("NOT CHECKED:"):
            seen = True
            repo, _, reason = line[len("NOT CHECKED:"):].strip().partition(" ")
            if reason:
                not_checked(repo, reason)
            else:
                not_checked("-", f"unreadable result: {line}")
        elif not line or line.startswith("```"):
            continue
        elif parsed := _parse_item(line):  # also outside a block, so that no break is lost
            add(*parsed)
            empty = False
        elif block == "IMPACT:" or RESULT.match(line):
            not_checked("-", f"unreadable result: {line}")
            empty = False
        elif block and line.startswith("- ") and line != "- none":
            add("data_checks", line[2:].strip())
    if text.strip() and not seen:
        raise ValueError("no IMPACT: block and no NOT CHECKED: line on stdin")
    return out


def _decode(data):
    # In Windows PowerShell, "git diff > file" writes UTF-16.
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    return data.decode("utf-16" if utf16 else "utf-8-sig", "replace")


def _read_diff(path):
    with open(path, "rb") as f:
        return _decode(f.read())


def _load(map_dir):
    """(the map, its MAP AGE line)"""
    dep_map = load_map(map_dir)
    age = datetime.date.today() - _oldest_scan(dep_map)
    return dep_map, f"MAP AGE: {age.days} days"


def _touched(map_dir, repo, diff_path):
    dep_map, age_line = _load(map_dir)
    try:
        surfaces = touched_surfaces(dep_map, repo, _read_diff(diff_path))
    except ValueError as e:
        raise ValueError(f"{diff_path}: {e}") from None
    if repo not in dep_map["repos"]:
        shown = CONTROL.sub(" ", repo)  # a line break in it must not forge a line
        print(f"impact.py: warning: repo {shown} is not in the map, so only names could be matched",
              file=sys.stderr)
    for s in surfaces:
        emit(f"SURFACE: {s['kind']} {s['name']} ({s['reason']})")
    if not surfaces:
        emit("SURFACE: none")
    emit(age_line)


def _parse_surfaces(values):
    """[(kind, name)] from "<kind>:<name>" values; ValueError if one is wrong."""
    out = []
    for value in values:
        kind, _, name = value.partition(":")
        # A mistyped kind would never match the map, and an endpoint would be searched as plain text.
        if kind not in KINDS:
            raise ValueError(f"unknown kind in {value!r}, expected <kind>:<name>")
        # Git takes each line of a text as a text of its own, so a line break would match nothing.
        if not name.strip() or CONTROL.search(name):
            raise ValueError(f"bad name in {value!r}, expected <kind>:<name>")
        out.append((kind, name))
    return out


def _uses(map_dir, repo, repo_values, surface_values):
    repos, surfaces = parse_repos(repo_values), _parse_surfaces(surface_values)
    dep_map, age_line = _load(map_dir)
    items = find_uses(dep_map, repo, repos, surfaces)
    # The items of one repo and surface are next to each other.
    for (other, kind, name), group in itertools.groupby(
            items, key=lambda i: (i["repo"], i.get("kind"), i.get("name"))):
        lines = []
        # New uses first, so that the limit cuts off those that the map knows.
        for item in sorted(group, key=lambda i: i["status"] == "mapped"):
            if item["status"] == "not-checked":
                emit(f"NOT CHECKED: {other or '-'} {item['reason']}")
            elif item["status"] == "gone":
                emit(f"GONE: {other} {kind} {name} {item['file']}")
            else:
                lines.append(f"USE: {other} {kind} {name} {item['file']}:{item['line']} "
                             f"({item['status']})")
        for line in lines[:MAX_USES]:
            emit(line)
        if len(lines) > MAX_USES:
            emit(f"USE: {other} {kind} {name} ... and {len(lines) - MAX_USES} more")
    emit(age_line)


def _report(out_path):
    text = _decode(sys.stdin.buffer.read())
    found = parse_impact(text)
    lines = [f"RESULT: {len(found['breaks'])} breaks, {len(found['not_checked'])} not checked, "
             f"{len(found['safe'])} safe"]
    if not text.strip():
        lines.append("No other repo was found using this data. "
                     "That does not prove the change is safe.")
    for title, items in (("Breaks", [i["line"] for i in found["breaks"]]),
                         ("Not checked", [i["line"] for i in found["not_checked"]]),
                         ("Safe", [i["line"] for i in found["safe"]]),
                         ("Data checks", [f"- {check}" for check in found["data_checks"]])):
        lines += ["", f"## {title}", "", *(items or ["- none"])]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(("\n".join(lines) + "\n").encode("utf-8", "replace"))
    for line in lines:
        emit(line)


def main(argv):
    ap = argparse.ArgumentParser(prog="impact.py", allow_abbrev=False)
    commands = ap.add_subparsers(dest="command", required=True)
    touched = commands.add_parser("touched", allow_abbrev=False)
    touched.add_argument("--map", required=True, metavar="<folder>")
    touched.add_argument("--name", required=True, metavar="<repo>")
    touched.add_argument("--diff", required=True, metavar="<file>")
    uses = commands.add_parser("uses", allow_abbrev=False)
    uses.add_argument("--map", required=True, metavar="<folder>")
    uses.add_argument("--name", required=True, metavar="<repo>")
    uses.add_argument("--repo", required=True, nargs="+", action="extend",
                      metavar="<name>=<path>")
    uses.add_argument("--surface", required=True, nargs="+", action="extend",
                      metavar="<kind>:<name>")
    report = commands.add_parser("report", allow_abbrev=False)
    report.add_argument("--out", required=True, metavar="<file>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    try:
        if args.command == "uses":
            _uses(args.map, args.name, args.repo, args.surface)
        elif args.command == "report":
            _report(args.out)
        else:
            _touched(args.map, args.name, args.diff)
    except (OSError, ValueError) as e:
        print(f"impact.py: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
