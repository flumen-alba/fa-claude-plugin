"""Build and check the list of repos that the user approves before anything is cloned.

Usage:
    repolist.py build --discovered <file> [--legacy <file>] [--owners <file>]
                      [--flat] [--ssh] --out <csv>
    repolist.py check <csv>

"build" writes one row per repo in the file of discover.py. The project is the
team that owns the repo, from the first of these that names one: the user,
Confluence, the legacy workspace, Jira. --legacy is the file of legacy.py;
--owners is a JSON list, where "repo" is a URL or a name and "source" is
"confluence", "jira" or "user":

    [{"repo", "team", "source", "evidence"}]

A team name with no letter or digit that a folder name can have, such as one
fully in Cyrillic, leaves the project empty, and evidence is then
"<source>: <name> (<evidence>)".

--flat puts all repos in the project "monorepo". --ssh takes the SSH URLs.

If --out exists, its rows keep include, project, folder and url, so that the
user's changes stay. An empty project is filled, and without --flat also the
project "monorepo", which an earlier --flat wrote. New repos are added, and no
row is removed.

"build" prints:
    UNMATCHED: <repo>          an owners entry that fits no repo, or several
    NOT FOUND: <path>          a legacy repo that was not discovered
    ROWS: <n>
    NO OWNER: <n>              only repos with include "yes"
    CONFLICTS: <n>             the same
    RENAMED: <folder> <url>    a new repo whose folder name was taken

"check" prints one line per problem, where the header is row 1, or the totals
if there is none:
    LIST: row <n>: <problem>
    OK: <n> repos in <m> projects, <k> left out

Exit code: 0, 1 when "check" found problems, 2 on bad usage or a file that
can't be read or written (--out is then left as it is).
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
from depmap import CONTROL, emit  # noqa: E402
from discover import load_repos, repo_key, strip_user  # noqa: E402

COLUMNS = ("include", "project", "folder", "org", "repo", "url", "source", "evidence",
           "conflict")
OWNER_SOURCES = ("user", "confluence", "legacy", "jira")  # the first that names a team wins
LEGACY_FIELDS = ("path", "url", "team")
OWNER_FIELDS = ("repo", "team", "source", "evidence")
FLAT_PROJECT = "monorepo"
NO_NAME = "x-"
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", re.IGNORECASE)
FORMULA = ("=", "+", "-", "@")
# An Excel that separates by semicolons splits our comma file here, also inside
# quotes, and would run the rest as a formula.
INNER_FORMULA = re.compile(r';(?=[\s"]*[=+\-@])')


def clean(name):
    """The name as a folder name that works on every system."""
    if name == NO_NAME:  # our own result for a name with nothing usable in it
        return name
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name)
    name = re.sub(r"^[^A-Za-z0-9]+", "", name).rstrip(".-")
    return NO_NAME + name if not name or RESERVED.fullmatch(name) else name


def _usable(team):
    """Whether a folder name can be made of the team's name.

    clean gives all names that can't the same result, so they would look like one team.
    """
    return clean(team) != NO_NAME


def _identity(url):
    """Equal for two URLs of one repo, also if the URL has no repo_key."""
    return repo_key(url) or strip_user(url.strip())


# --- the CSV file ---

def _parse(text, delimiter):
    # strict: an open quote would otherwise swallow the rows after it.
    return list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True))


def _read_cell(cell):
    cell = cell.strip()
    return cell[1:] if cell.startswith("'") and cell[1:].startswith(FORMULA) else cell


def _write_cell(cell):
    cell = INNER_FORMULA.sub(",", CONTROL.sub(" ", cell).strip())
    return "'" + cell if cell.startswith(FORMULA) else cell


def load_rows(path):
    """The rows of the list, each {column: text}; ValueError if the file can't be used.

    The row at index i is row i + 2 in a spreadsheet. An empty row there is a row
    with only empty texts here. "yes" and "no" in include are in lower case.
    """
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            text = f.read()
    except OSError as e:
        raise ValueError(f"can't be read: {e.strerror or e}") from None
    except UnicodeDecodeError:
        raise ValueError("not UTF-8; save it as \"CSV UTF-8\"") from None
    first_line = (text.splitlines() or [""])[0]
    # Some Excel versions write semicolons.
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    try:
        table = _parse(text, delimiter)
    except csv.Error as e:
        raise ValueError(f"not a valid CSV file: {e}") from None
    header = [cell.strip() for cell in table[0]] if table else []
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise ValueError(f"missing column: {', '.join(missing)}")
    rows = []
    for cells in table[1:]:
        cells = cells + [""] * (len(header) - len(cells))
        row = {c: _read_cell(cells[header.index(c)]) for c in COLUMNS}
        if row["include"].lower() in ("yes", "no"):
            row["include"] = row["include"].lower()
        rows.append(row)
    return rows


def write_rows(path, rows):
    """Replace the file in one move, so a crash never leaves half a file."""
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\r\n")
    writer.writerow(COLUMNS)
    writer.writerows([_write_cell(row[c]) for c in COLUMNS] for row in rows)
    folder, name = os.path.split(os.path.abspath(path))
    handle, tmp = tempfile.mkstemp(prefix=name + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(text.getvalue().encode("utf-8-sig", "replace"))
        os.replace(tmp, path)
    except BaseException:
        os.remove(tmp)
        raise


# --- check ---

def problems(rows):
    """What the user must correct, each as "row <n>: <problem>"."""
    found, folders, keys = [], {}, {}
    for number, row in enumerate(rows, 2):
        if not any(row.values()):
            continue

        def add(problem):
            found.append(f"row {number}: {problem}")

        include = row["include"].lower()
        if include == "no":
            continue
        if include != "yes":
            add(f"include is {row['include']!r}, not yes or no")
        for column in ("project", "folder"):
            value = row[column]
            if not value:
                add(f"{column} is empty")
            elif column == "project" and not _usable(value):
                add(f"project {value!r} has no letter or digit that a folder name can have")
            elif clean(value) != value:
                add(f"{column} {value!r} is not a safe folder name, use {clean(value)!r}")
        if row["folder"]:
            other = folders.setdefault(row["folder"].casefold(), number)
            if other != number:
                add(f"folder {row['folder']!r} is also in row {other}")
        # The URL is not shown: it may have a password in it.
        key = repo_key(row["url"])
        if key is None:
            add("url is not the URL of an Azure DevOps or GitHub repo")
        else:
            other = keys.setdefault(key, number)
            if other != number:
                add(f"url is the same repo as in row {other}")
    return found


# --- build ---

def _load_list(path, fields):
    """The objects in a JSON file, each with a text in all the fields."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except RecursionError:
        raise ValueError("nested too deeply") from None
    if not isinstance(data, list):
        raise ValueError("not a list")
    for number, entry in enumerate(data, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"entry {number} is not an object")
        for field in fields:
            if not isinstance(entry.get(field), str):
                raise ValueError(f"entry {number} has no text in {field!r}")
    return data


def load_owners(path):
    entries = _load_list(path, OWNER_FIELDS)
    for number, entry in enumerate(entries, 1):
        if entry["source"] not in OWNER_SOURCES or entry["source"] == "legacy":
            raise ValueError(f"entry {number}: source must be confluence, jira or user")
    return entries


class Claims:
    """Which source names which team as the owner of which repo."""

    def __init__(self, projects):
        self._spelling = {}  # one spelling per team, or it would get two folders
        self._teams = {}  # {identity: {source: {team: the first evidence}}}
        for project in projects:
            self._spell(project)

    def _spell(self, team):
        if not _usable(team):  # as it is; the tuple can't be equal to a cleaned name
            team = team.strip()
            return self._spelling.setdefault(("unusable", team.casefold()), team)
        team = clean(team)
        return self._spelling.setdefault(team.casefold(), team)

    def add(self, identity, source, team, evidence):
        if team.strip():
            teams = self._teams.setdefault(identity, {}).setdefault(source, {})
            teams.setdefault(self._spell(team), evidence)

    def owner(self, identity):
        """(project, source, evidence, conflict); without an owner, the first two are ""."""
        named = self._teams.get(identity, {})
        sources = [s for s in OWNER_SOURCES if s in named]
        if not sources:
            return "", "", "", ""
        conflict = ""
        if len({team for s in sources for team in named[s]}) > 1:
            conflict = "; ".join(f"{s}: {', '.join(named[s])}" for s in sources)
        winner = named[sources[0]]
        if len(winner) > 1:
            return "", "", "", conflict
        (team, evidence), = winner.items()
        if not _usable(team):
            return "", "", f"{sources[0]}: {team} ({evidence})", conflict
        return team, sources[0], evidence, conflict


def match_owners(entries, repos):
    """([(identity, entry)], the repos of the entries that match none or several)"""
    by_name = {}
    for identity, repo in repos.items():
        by_name.setdefault(repo["name"].casefold(), []).append(identity)
    matched, unmatched = [], []
    for entry in entries:
        text = entry["repo"].strip()
        key = repo_key(text)
        found = [key] if key in repos else by_name.get(text.casefold(), []) if not key else []
        if len(found) == 1:
            matched.append((found[0], entry))
        else:
            unmatched.append(strip_user(text))
    return matched, unmatched


def name_folders(new, kept):
    """Set the folder of the new rows; the rows that got another name than the repo's."""
    groups = {}
    for row in new:
        row["folder"] = clean(row["repo"])
        groups.setdefault(row["folder"].casefold(), []).append(row)
    used = {row["folder"].casefold() for row in kept}
    clashes = [(name, rows) for name, rows in groups.items() if len(rows) > 1 or name in used]
    used |= groups.keys() - {name for name, _ in clashes}
    renamed = []
    for _, rows in sorted(clashes, key=lambda clash: clash[0]):
        number = 0
        for row in sorted(rows, key=lambda r: (r["url"].casefold(), r["url"])):
            while True:
                number += 1
                folder = clean(f"{row['org']}-{row['repo']}-{number}")
                if folder.casefold() not in used:
                    break
            row["folder"] = folder
            used.add(folder.casefold())
            renamed.append(row)
    return renamed


def build_rows(repos, kept, claims, flat=False, ssh=False):
    """(all rows, the new rows that were renamed)

    repos is {identity: repo}. The kept rows are changed in place.
    """
    new, known = [], set()
    for row in kept:
        identity = _identity(row["url"])
        known.add(identity)
        row["url"] = strip_user(row["url"])
        if identity not in repos:
            continue
        row["org"], row["repo"] = repos[identity]["org"], repos[identity]["name"]
        project, row["source"], row["evidence"], row["conflict"] = claims.owner(identity)
        if not row["project"]:
            row["project"] = project
        elif not project or clean(row["project"]).casefold() != project.casefold():
            row["source"], row["evidence"] = "user", ""
    for identity, repo in repos.items():
        if identity in known:
            continue
        project, source, evidence, conflict = claims.owner(identity)
        new.append({"include": "no" if repo["archived"] or repo["empty"] else "yes",
                    "project": project, "folder": "", "org": repo["org"], "repo": repo["name"],
                    "url": strip_user(ssh and repo["ssh_url"] or repo["url"]),
                    "source": source, "evidence": evidence, "conflict": conflict})
    renamed = name_folders(new, kept)
    rows = kept + new
    if flat:  # no team decides the project, so there is nothing to say about one
        for row in rows:
            row.update(project=FLAT_PROJECT, source="", evidence="", conflict="")
    rows.sort(key=lambda r: (r["project"].casefold(), r["folder"].casefold(), r["url"]))
    return rows, renamed


def _build(ap, args):
    def load(read, path, *more):
        try:
            return read(path, *more)
        except (OSError, ValueError) as e:
            ap.error(f"can't use {path}: {e}")

    if not os.path.isdir(os.path.dirname(os.path.abspath(args.out))):
        ap.error(f"the folder of --out does not exist: {args.out}")
    if not os.path.exists(args.discovered):  # load_repos takes this as an empty list
        ap.error(f"can't use {args.discovered}: it does not exist")
    repos = {}
    for repo in load(load_repos, args.discovered):
        repos.setdefault(_identity(repo["url"]), repo)
    legacy = load(_load_list, args.legacy, LEGACY_FIELDS) if args.legacy else []
    owners = load(load_owners, args.owners) if args.owners else []
    kept = load(load_rows, args.out) if os.path.lexists(args.out) else []
    kept = [row for row in kept if any(row.values())]
    if not args.flat:
        for row in kept:
            if row["project"].casefold() == FLAT_PROJECT:  # from an earlier --flat
                row["project"] = ""

    claims = Claims(row["project"] for row in kept if row["project"])
    matched, unmatched = match_owners(owners, repos)
    for identity, entry in matched:
        claims.add(identity, entry["source"], entry["team"], entry["evidence"])
    not_found = []
    for entry in legacy:
        identity = _identity(entry["url"])
        if identity in repos:
            claims.add(identity, "legacy", entry["team"], entry["path"])
        elif identity:
            not_found.append(entry["path"])

    rows, renamed = build_rows(repos, kept, claims, args.flat, args.ssh)
    try:
        write_rows(args.out, rows)
    except OSError as e:
        ap.error(f"can't write {args.out}: {e}")
    for repo in unmatched:
        emit(f"UNMATCHED: {repo}")
    for path in not_found:
        emit(f"NOT FOUND: {path}")
    emit(f"ROWS: {len(rows)}")
    included = [row for row in rows if row["include"] == "yes"]
    emit(f"NO OWNER: {sum(not row['project'] for row in included)}")
    emit(f"CONFLICTS: {sum(bool(row['conflict']) for row in included)}")
    for row in renamed:
        emit(f"RENAMED: {row['folder']} {row['url']}")
    return 0


def _check(ap, args):
    try:
        rows = load_rows(args.csv)
    except ValueError as e:
        ap.error(f"can't use {args.csv}: {e}")
    found = problems(rows)
    for problem in found:
        emit(f"LIST: {problem}")
    if found:
        return 1
    included = [row for row in rows if row["include"] == "yes"]
    left_out = sum(row["include"] == "no" for row in rows)
    projects = {row["project"].casefold() for row in included}
    emit(f"OK: {len(included)} repos in {len(projects)} projects, {left_out} left out")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog="repolist.py", allow_abbrev=False)
    commands = ap.add_subparsers(dest="command", required=True, metavar="build|check")
    build = commands.add_parser("build", allow_abbrev=False)
    build.add_argument("--discovered", required=True, metavar="<file>")
    build.add_argument("--legacy", metavar="<file>")
    build.add_argument("--owners", metavar="<file>")
    build.add_argument("--flat", action="store_true")
    build.add_argument("--ssh", action="store_true")
    build.add_argument("--out", required=True, metavar="<csv>")
    check = commands.add_parser("check", allow_abbrev=False)
    check.add_argument("csv", metavar="<csv>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    return _build(build, args) if args.command == "build" else _check(check, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
