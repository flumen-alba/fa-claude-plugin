"""Create the workspace folders and clone the approved repos.

Usage:
    scaffold.py <root> [--legacy <folder>] [--jobs <1-16>] [--dry-run]

Reads <root>/repos.csv, the file of repolist.py. Creates what is missing of
knowledge-base/ (a git repo of its own), repos/, worktrees/ and .fa-workspace,
and clones each repo with include "yes" into repos/<project>/<folder>. It is
safe to run again: what is there already is never changed, moved or deleted. A
clone is made in <root>/.fa-setup/partial/ and moved to its place when it is
complete; only the script's own unfinished clone there is deleted.

--legacy is the older workspace, which must not overlap with the new one.
--jobs is the number of clones at the same time, 4 by default.
--dry-run creates nothing.

Prints one line per repo; targets and old paths are relative to the root:
    CLONED: <target>
    WOULD CLONE: <target> <url>     with --dry-run
    EXISTS: <target>                a clone of the repo is there already
    BLOCKED: <target> <reason>      something else is there
    MOVED: <old path> <target>      the clone is in another folder; move it yourself
    FAILED: <target> <error>

Then, from locate.py, and the totals:
    SKIPPED: <path> <reason>
    WORKSPACE: <problem>
    DONE: <n> cloned, <n> existing, <n> blocked, <n> moved, <n> failed
    DONE: dry run, <n> to clone, <n> existing, <n> blocked, <n> moved

Exit code: 0, 1 when a repo is blocked, moved or failed or the workspace can't
be used, 2 on bad usage or when refused: "LIST: row <n>: <problem>" lines for
the list, or a "WORKSPACE: <problem>" line for the root.
"""
import argparse
import collections
import concurrent.futures
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
from depmap import emit  # noqa: E402
from discover import SourceFailed, find_program, repo_key, strip_user  # noqa: E402
from legacy import (ANY_USER_INFO, REPO_VARIABLES, GitFailed, find_repos, run_git,  # noqa: E402
                    shown)
from locate import MARKER, WorkspaceError, find_root, locate  # noqa: E402
from repolist import load_rows, problems  # noqa: E402

CLONE_TIMEOUT = 3600  # seconds
MAX_JOBS = 16
TRIES = 5  # a virus scanner on Windows can hold new files for a moment
LIST = "repos.csv"
PARTIAL = os.path.join(".fa-setup", "partial")
FOLDERS = tuple(os.path.join("knowledge-base", name)
                for name in ("docs", "plans", "incidents", "dependency-map")) + (
                    "repos", "worktrees")

# path is the full path, target the one to print.
Repo = collections.namedtuple("Repo", "path target url key")


class CloneFailed(Exception):
    """A repo could not be cloned; the text is the reason."""


# --- the root ---

def _above(folder):
    """The stat of the folder and of every folder above it."""
    folder = os.path.realpath(folder)
    found = [os.stat(folder)]
    while os.path.dirname(folder) != folder:
        folder = os.path.dirname(folder)
        found.append(os.stat(folder))
    return found


def refusal(root, legacy):
    """Why the root can't be used, or None. The root is a real path."""
    parent = os.path.dirname(root)
    outer = find_root(parent) if parent != root else None
    if outer:
        return f"{shown(root)} is inside another workspace: {shown(outer)}"
    if legacy is None:
        return None
    above_root, above_legacy = _above(root), _above(legacy)
    if any(os.path.samestat(above_legacy[0], folder) for folder in above_root):
        return f"{shown(root)} is the legacy folder or inside it: {shown(legacy)}"
    if any(os.path.samestat(above_root[0], folder) for folder in above_legacy):
        return f"{shown(root)} contains the legacy folder: {shown(legacy)}"
    return None


def create_folders(git, root):
    """Create what is missing; OSError or CloneFailed if that is not possible."""
    for name in FOLDERS:
        os.makedirs(os.path.join(root, name), exist_ok=True)
    knowledge = os.path.join(root, "knowledge-base")
    if not os.path.lexists(os.path.join(knowledge, ".git")):
        Runner().run([git, "init", "--quiet", "--", knowledge])
    marker = os.path.join(root, MARKER)
    if not os.path.isfile(marker):
        with open(marker, "xb"):
            pass


# --- git programs that can take long ---

def _error_line(text, code):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    line = next((line for line in lines if line.startswith(("fatal:", "error:"))),
                lines[-1] if lines else f"exit code {code}")
    return ANY_USER_INFO.sub("://", line)


def _kill(process):
    """Stop the process and its children, which would go on writing to the clone."""
    if os.name == "nt":
        taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32",
                                "taskkill.exe")
        try:
            subprocess.run([taskkill, "/T", "/F", "/PID", str(process.pid)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        except OSError:
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    process.kill()


class Runner:
    """Runs git without input, and can stop all of its running calls."""

    def __init__(self):
        self._lock = threading.Lock()
        self._running = set()
        self._stopped = False

    def run(self, command):
        """CloneFailed if the command fails."""
        env = {k: v for k, v in os.environ.items() if k not in REPO_VARIABLES}
        # No login window may open; saved logins still work. With an empty GIT_ASKPASS,
        # git also ignores core.askPass and SSH_ASKPASS; the last one is for ssh itself.
        env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GIT_ASKPASS="",
                   SSH_ASKPASS_REQUIRE="never", LC_ALL="C", LANGUAGE="C")
        # A file, not a pipe: a child that outlives the time limit would keep a pipe open.
        with tempfile.TemporaryFile() as err:
            with self._lock:
                if self._stopped:
                    raise CloneFailed("stopped")
                try:
                    # Its own session, so that all its children can be stopped, and
                    # ssh has no terminal to ask on.
                    process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                               stdout=subprocess.DEVNULL, stderr=err, env=env,
                                               start_new_session=True)
                except OSError as e:
                    raise CloneFailed(f"git can't be started: {e.strerror or e}") from None
                self._running.add(process)
            try:
                code = process.wait(timeout=CLONE_TIMEOUT)
            except subprocess.TimeoutExpired:
                raise CloneFailed(f"timed out after {CLONE_TIMEOUT} seconds") from None
            finally:
                if process.poll() is None:
                    _kill(process)
                    process.wait()
                with self._lock:
                    self._running.discard(process)
            if code != 0:
                err.seek(0)
                raise CloneFailed(_error_line(err.read().decode("utf-8", "replace"), code))

    def stop(self):
        with self._lock:
            self._stopped = True
            running = list(self._running)
        for process in running:
            _kill(process)


# --- clone ---

def _long(path):
    """The path in the form that has no length limit on Windows."""
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    return "\\\\?\\UNC" + path[1:] if path.startswith("\\\\") else "\\\\?\\" + path


def _make_writable(function, path, _):
    """Windows doesn't delete read-only files, and git makes its object files read-only."""
    if os.name != "nt":
        raise  # the error that rmtree is handling
    os.chmod(path, stat.S_IWRITE)
    function(path)


def remove_tree(folder):
    """Remove the folder if possible; if not, it stays and later runs ignore it."""
    handler = "onexc" if sys.version_info >= (3, 12) else "onerror"
    for wait in range(TRIES):
        time.sleep(wait / 5)
        try:
            shutil.rmtree(_long(folder), **{handler: _make_writable})
            return
        except FileNotFoundError:
            if not os.path.lexists(folder):
                return
        except OSError:
            pass


def _move(source, target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    for wait in range(1, TRIES + 1):
        # On macOS, rename would replace an empty folder.
        if os.path.lexists(target):
            raise CloneFailed("something was created there during the clone")
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if wait == TRIES:
                raise
            time.sleep(wait / 5)


def clone(runner, git, root, repo):
    """CloneFailed if it fails; nothing is at the target then."""
    try:
        partial = os.path.join(root, PARTIAL)
        os.makedirs(partial, exist_ok=True)
        # The clone is one level deeper, because only its owner can open a folder of mkdtemp.
        own = tempfile.mkdtemp(prefix="", dir=partial)
        try:
            folder = os.path.join(own, "r")
            runner.run([git, "clone", "-c", "core.longpaths=true", "--", repo.url, folder])
            _move(folder, repo.path)
        finally:
            remove_tree(own)
    except OSError as e:
        raise CloneFailed(f"{e.strerror or e}") from None


def clone_all(git, root, repos, jobs):
    """Clone the repos, print a line for each, and return the number of failed ones."""
    runner, failed = Runner(), 0
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        futures = {pool.submit(clone, runner, git, root, repo): repo for repo in repos}
        try:
            for future in concurrent.futures.as_completed(futures):
                target = futures[future].target
                try:
                    future.result()
                    emit(f"CLONED: {target}")
                except CloneFailed as e:
                    failed += 1
                    emit(f"FAILED: {target} {e}")
        except BaseException:  # such as Ctrl+C: don't wait for the other clones
            for future in futures:
                future.cancel()
            runner.stop()
            raise
    return failed


# --- what is there already ---

def read_key(git, folder):
    """The repo_key of origin, or None; GitFailed if it can't be read."""
    try:
        # "remote get-url" would apply insteadOf.
        url = run_git(git, folder, "config", "--get", "remote.origin.url")
    except GitFailed as e:
        if e.code == 1:
            return None
        raise
    return repo_key(url.decode("utf-8", "replace"))


def blocked_by(git, root, repo):
    """What is at the target: None if nothing, "" if a clone of the repo, else the reason."""
    for folder in (os.path.join(root, "repos"), os.path.dirname(repo.path)):
        if os.path.lexists(folder) and not os.path.isdir(folder):
            return f"{os.path.basename(folder)} is not a folder"
    if not os.path.lexists(repo.path):
        return None
    if not os.path.isdir(repo.path):
        return "not a folder"
    if not os.path.lexists(os.path.join(repo.path, ".git")):
        return "not a git repo"
    try:
        key = read_key(git, repo.path)
    except GitFailed as e:
        return f"git can't read it: {e}"
    return "" if key == repo.key else "another repo, or one without this origin"


def find_clones(git, root, pool):
    """{repo_key: path} of the repos below repos/."""
    top = os.path.join(root, "repos")
    if not os.path.isdir(top):
        return {}
    paths = [path for path in find_repos(top)[0] if path != top]
    # A worktree has a .git file; the clone it belongs to is the one to report.
    paths.sort(key=lambda path: not os.path.isdir(os.path.join(path, ".git")))

    def key_of(path):
        try:
            return read_key(git, path)
        except GitFailed:
            return None

    clones = {}
    for path, key in zip(paths, pool.map(key_of, paths)):
        if key:
            clones.setdefault(key, path)
    return clones


def sort_out(git, root, repos, jobs):
    """Print a line for each repo that is not to be cloned.

    Returns (the repos to clone, the numbers of existing, blocked and moved ones).
    """
    missing, to_clone, existing, blocked, moved = [], [], 0, 0, 0
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        for repo, reason in zip(repos, pool.map(lambda r: blocked_by(git, root, r), repos)):
            if reason is None:
                missing.append(repo)
            elif reason:
                blocked += 1
                emit(f"BLOCKED: {repo.target} {reason}")
            else:
                existing += 1
                emit(f"EXISTS: {repo.target}")
        clones = find_clones(git, root, pool) if missing else {}
    for repo in missing:
        if repo.key in clones:
            moved += 1
            emit(f"MOVED: {shown(os.path.relpath(clones[repo.key], root))} {repo.target}")
        else:
            to_clone.append(repo)
    return to_clone, existing, blocked, moved


def check_workspace(root):
    """Print what locate says about the root; whether it works."""
    try:
        skipped = locate(root)[3]
    except (WorkspaceError, OSError) as e:
        emit(f"WORKSPACE: {e}")
        return False
    for path, reason in skipped:
        emit(f"SKIPPED: {path} {reason}")
    return True


def _repo_of(root, row):
    path = os.path.join(root, "repos", row["project"], row["folder"])
    return Repo(path, f"repos/{row['project']}/{row['folder']}", strip_user(row["url"]),
                repo_key(row["url"]))


def main(argv):
    ap = argparse.ArgumentParser(prog="scaffold.py", allow_abbrev=False)
    ap.add_argument("root", metavar="<root>")
    ap.add_argument("--legacy", metavar="<folder>")
    ap.add_argument("--jobs", type=int, default=4, choices=range(1, MAX_JOBS + 1),
                    metavar=f"<1-{MAX_JOBS}>")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    for folder in (args.root, args.legacy):
        if folder is not None and (not folder or not os.path.isdir(folder)):
            ap.error(f"the folder does not exist: {folder}")
    root = os.path.realpath(args.root)
    try:
        reason = refusal(root, args.legacy)
        if reason:
            emit(f"WORKSPACE: {reason}")
            return 2
        git = find_program("git")
        rows = load_rows(os.path.join(root, LIST))
    except (OSError, SourceFailed) as e:
        ap.error(str(e))
    except ValueError as e:
        ap.error(f"can't use {shown(os.path.join(root, LIST))}: {e}")
    found = problems(rows)
    for problem in found:
        emit(f"LIST: {problem}")
    if found:
        return 2
    repos = [_repo_of(root, row) for row in rows if row["include"] == "yes"]

    if not args.dry_run:
        try:
            create_folders(git, root)
        except (OSError, CloneFailed) as e:
            emit(f"WORKSPACE: can't create the folders: {e}")
            return 2
    to_clone, existing, blocked, moved = sort_out(git, root, repos, args.jobs)
    failed, works = 0, True
    if args.dry_run:
        for repo in to_clone:
            emit(f"WOULD CLONE: {repo.target} {repo.url}")
        if (os.path.isfile(os.path.join(root, MARKER))
                and os.path.isdir(os.path.join(root, "repos"))):
            works = check_workspace(root)
        emit(f"DONE: dry run, {len(to_clone)} to clone, {existing} existing, {blocked} blocked, "
             f"{moved} moved")
    else:
        failed = clone_all(git, root, to_clone, args.jobs)
        works = check_workspace(root)
        emit(f"DONE: {len(to_clone) - failed} cloned, {existing} existing, {blocked} blocked, "
             f"{moved} moved, {failed} failed")
    return 1 if blocked or moved or failed or not works else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
