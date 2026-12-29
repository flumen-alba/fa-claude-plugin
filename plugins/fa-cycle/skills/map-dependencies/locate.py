"""Find the workspace: the map folder and the repos.

The workspace root is the nearest folder, going up, that holds a marker file
named .fa-workspace (its content is ignored). The layout under it is fixed:

    <root>/.fa-workspace
    <root>/knowledge-base/dependency-map/    the map folder; may not exist yet
    <root>/repos/<project>/<repo>/           every repo, at exactly this depth

A repo is a folder at that depth that contains .git. A folder there without
.git, with a name that is not a valid repo name, or that is a git worktree (a
second copy of a repo) is skipped with the reason. So is a project folder or a
repo that can't be read. Nothing is created.

Usage:
    locate.py [--cwd <folder>]    start from this folder, not the current one

Prints, with absolute paths and / separators:
    MAP: <path>
    REPO: <name>=<path>           one line per repo, sorted by name
    NAME: <repo> | none           the repo that contains the start folder
    SKIPPED: <path> <reason>      one line per skipped folder

Exit code: 0 on success, 2 on bad usage, a repos/ folder that can't be read, or
a workspace that can't be used (one "WORKSPACE: <problem>" line).
"""
import argparse
import os
import re
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from depmap import REPO_NAME, emit  # noqa: E402

MARKER = ".fa-workspace"
UNREADABLE = "unreadable"


class WorkspaceError(ValueError):
    """There is no workspace, or its layout can't be used."""


def find_root(cwd):
    """The nearest folder, from cwd up, that holds the marker file; None if there is none."""
    folder = os.path.realpath(cwd)
    while not os.path.isfile(os.path.join(folder, MARKER)):
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent
    return folder


def _is_folder(entry):
    try:
        return entry.is_dir()
    except OSError:
        return True  # can't tell: reading it fails too, so it is reported as unreadable


def _folders(path):
    """The names of the folders in path, sorted; OSError if it can't be read."""
    with os.scandir(path) as entries:
        return sorted(e.name for e in entries if _is_folder(e))


def _skip_reason(path):
    """Why the folder is not a repo to list, or None if it is one."""
    if not REPO_NAME.fullmatch(os.path.basename(path)):
        return "bad repo name"
    git = os.path.join(path, ".git")
    try:
        if not stat.S_ISREG(os.stat(git).st_mode):
            return None
        with open(git, encoding="utf-8", errors="replace") as f:
            key, _, git_dir = f.readline().partition(":")
    except FileNotFoundError:
        return "no .git"
    except OSError:
        return UNREADABLE
    if key == "gitdir" and _is_worktree(os.path.join(path, git_dir.strip())):
        return "worktree"
    return None


def _is_worktree(git_dir):
    """True if git_dir, from a .git file, is that of a worktree; a submodule has such a file too."""
    if os.path.isdir(git_dir):
        # Only a worktree's git dir has this file, which points to the main one.
        return os.path.isfile(os.path.join(git_dir, "commondir"))
    # The main clone was moved or deleted. Git keeps a worktree's data in
    # <git dir>/worktrees/<name>; a folder higher up may happen to be called worktrees.
    return re.search(r"[\\/]worktrees[\\/]+[^\\/]+[\\/]*$", git_dir) is not None


def _and_above(folder):
    """The real path of folder, and every folder above it."""
    folder = os.path.realpath(folder)
    out = [folder]
    while os.path.dirname(folder) != folder:
        folder = os.path.dirname(folder)
        out.append(folder)
    return out


def _slashes(path):
    return path.replace(os.sep, "/")


def locate(cwd):
    """(map folder, {repo name: path}, name of the repo that contains cwd or None,
    [(skipped path, reason)]); WorkspaceError if the workspace can't be used."""
    root = find_root(cwd)
    if root is None:
        raise WorkspaceError(f"no {MARKER} file in {_slashes(os.path.realpath(cwd))} or a folder "
                             "above it; create it in the workspace root, or give --map and --repo")
    top = os.path.join(root, "repos")
    if not os.path.isdir(top):
        raise WorkspaceError(f"no repos/ folder in {_slashes(root)}")
    repos, skipped, seen, current = {}, [], {}, None
    above = [os.stat(folder) for folder in _and_above(cwd)]
    for project in _folders(top):
        try:
            names = _folders(os.path.join(top, project))
        except OSError:
            skipped.append((_slashes(os.path.join(top, project)), UNREADABLE))
            continue
        for name in names:
            path = os.path.join(top, project, name)
            shown = _slashes(path)
            reason = _skip_reason(path)
            if reason:
                skipped.append((shown, reason))
                continue
            # Names that differ only in case would share one facts file on
            # Windows and macOS.
            other = seen.setdefault(name.casefold(), shown)
            if other != shown:
                raise WorkspaceError(f"two repos have the same name: {other} and {shown}")
            repos[name] = shown
            # Not compared as text: on macOS, realpath keeps the case that was typed.
            here = os.stat(path)
            if any(os.path.samestat(here, folder) for folder in above):
                current = name
    map_dir = os.path.join(root, "knowledge-base", "dependency-map")
    return _slashes(map_dir), dict(sorted(repos.items())), current, skipped


def main(argv):
    ap = argparse.ArgumentParser(prog="locate.py", allow_abbrev=False)
    ap.add_argument("--cwd", default=os.curdir, metavar="<folder>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    if not os.path.isdir(args.cwd):
        ap.error(f"--cwd is not a folder: {args.cwd}")
    try:
        map_dir, repos, name, skipped = locate(args.cwd)
    except WorkspaceError as e:
        emit(f"WORKSPACE: {e}")
        return 2
    except OSError as e:
        print(f"locate.py: {e}", file=sys.stderr)
        return 2
    emit(f"MAP: {map_dir}")
    for repo, path in repos.items():
        emit(f"REPO: {repo}={path}")
    emit(f"NAME: {name or 'none'}")
    for path, reason in skipped:
        emit(f"SKIPPED: {path} {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
