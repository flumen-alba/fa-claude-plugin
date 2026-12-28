"""What one change can break in other repos: where to look.

The dependency map comes from the map-dependencies skill. It says where to look,
never that something is safe.

Usage:
    impact.py touched --map <folder> --name <repo> --diff <file>
                                 list the surfaces that a diff of repo <repo> touches

<file> is the output of git diff, or another unified diff. touched prints:
    SURFACE: <kind> <name> (<reason>)    one line per surface, or "SURFACE: none"
    MAP AGE: <days> days                 since the oldest scan in the map

The reason is "name" if a changed line has the surface's name, or "file" if only
a file that the map lists for the surface in this repo changed. A repo that is not
in the map can match only by name; a warning on stderr says so.

Exit code: 0 on success, 2 on bad usage, an unreadable diff, or a missing or
invalid map.
"""
import argparse
import codecs
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
from depmap import CONTROL, _emit, load_map, mentions, search_text  # noqa: E402

HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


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
        elif header := re.match(r"(?:---|\+\+\+|rename from|rename to) (.+)", line):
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


def _read_diff(path):
    with open(path, "rb") as f:
        data = f.read()
    # In Windows PowerShell, "git diff > file" writes UTF-16.
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    return data.decode("utf-16" if utf16 else "utf-8-sig", "replace")


def _touched(map_dir, repo, diff_path):
    dep_map = load_map(map_dir)
    age = datetime.date.today() - _oldest_scan(dep_map)
    try:
        surfaces = touched_surfaces(dep_map, repo, _read_diff(diff_path))
    except ValueError as e:
        raise ValueError(f"{diff_path}: {e}") from None
    if repo not in dep_map["repos"]:
        shown = CONTROL.sub(" ", repo)  # a line break in it must not forge a line
        print(f"impact.py: warning: repo {shown} is not in the map, so only names could be matched",
              file=sys.stderr)
    for s in surfaces:
        _emit(f"SURFACE: {s['kind']} {s['name']} ({s['reason']})")
    if not surfaces:
        _emit("SURFACE: none")
    _emit(f"MAP AGE: {age.days} days")


def main(argv):
    ap = argparse.ArgumentParser(prog="impact.py", allow_abbrev=False)
    commands = ap.add_subparsers(dest="command", required=True)
    touched = commands.add_parser("touched", allow_abbrev=False)
    touched.add_argument("--map", required=True, metavar="<folder>")
    touched.add_argument("--name", required=True, metavar="<repo>")
    touched.add_argument("--diff", required=True, metavar="<file>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    try:
        _touched(args.map, args.name, args.diff)
    except (OSError, ValueError) as e:
        print(f"impact.py: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
