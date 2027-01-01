"""List the git repos of an older workspace, and the work that exists only there.

Nothing in the older workspace is changed, apart from caches that a repo's own
filters, such as Git LFS, may write. Git can start programs that a repo's own
config names (a clean filter, or gpg.program with log.showSignature), so use
this only on a workspace you trust.

Usage:
    legacy.py <folder> --out <file>

Looks for repos in the folder and up to 4 levels below it. It doesn't look
inside a repo, except when the older workspace is itself one, doesn't follow
symlinks and skips node_modules. The file is JSON:

    [{"path", "url", "team", "uncommitted", "unpushed", "stashes", "problem"}]

"url" is "" without an origin. "team" is the name of the parent folder, or ""
if that is the older workspace itself or a folder named "repos", and for the
older workspace itself. New files count as uncommitted even if the git settings
hide them. If a git call failed, "problem" says why and the three numbers are
null.

Prints the number of repos, then one line for each repo that needs attention,
the first of these that fits:
    LEGACY: <n> repos
    PROBLEM: <path> <problem>
    LOCAL ONLY: <path>
    WORK: <path> uncommitted=<n> unpushed=<n> stashes=<n>

A folder that can't be read also gets a PROBLEM line, after those of the repos.
It is not in the file or in the number of repos.

Exit code: 0, or 2 on bad usage, a folder that doesn't exist, no git, or an
--out file that can't be written or is inside the older workspace.
"""
import argparse
import os
import re
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
from depmap import emit  # noqa: E402
from discover import SourceFailed, find_program, strip_user, write_json  # noqa: E402

TIMEOUT = 60  # seconds, per git call
MAX_DEPTH = 4
NUMBERS = ("uncommitted", "unpushed", "stashes")
COMMIT = re.compile(rb"[0-9a-f]{40,64}")
# strip_user handles http(s) only. In other forms, such as ssh://, the user is
# part of the address, but a password is not. A user name can have an @ in it.
PASSWORD = re.compile(r"^(\s*[a-z][a-z0-9+.-]*://[^/:]*):[^/]*@", re.IGNORECASE)
ANY_USER_INFO = re.compile(r"://[^/\s]*@")
# Set when a git hook starts us; they would point every call at another repo.
REPO_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                  "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                  "GIT_NAMESPACE", "GIT_PREFIX")


class GitFailed(Exception):
    """A git call failed; the text is the first line of its error."""

    def __init__(self, reason, code=None):
        super().__init__(reason)
        self.code = code


def shown(path):
    return path.replace(os.sep, "/")


def _is_link(entry):
    if entry.is_symlink():
        return True
    # A junction on Windows; os.path.isjunction needs Python 3.12. Other reparse
    # points, such as OneDrive folders, are normal folders to us.
    tag = getattr(entry.stat(follow_symlinks=False), "st_reparse_tag", 0)
    return tag != 0 and tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)


def _is_repo(folder):
    """OSError if the folder can't be looked into."""
    try:
        os.stat(os.path.join(folder, ".git"))
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def find_repos(folder, depth=0):
    """(the paths of the repos, [(path, reason)] of the folders that can't be read)

    Only the first folder is searched if it is a repo itself.
    """
    repos, unreadable = [], []
    try:
        if _is_repo(folder):
            repos.append(folder)
            if depth > 0:
                return repos, unreadable
        if depth == MAX_DEPTH:
            return repos, unreadable
        with os.scandir(folder) as entries:
            below = sorted(e.path for e in entries if e.name != "node_modules"
                           and e.is_dir(follow_symlinks=False) and not _is_link(e))
    except OSError as e:
        unreadable.append((folder, f"can't be read: {e.strerror or e}"))
        return repos, unreadable
    for path in below:
        more_repos, more_unreadable = find_repos(path, depth + 1)
        repos += more_repos
        unreadable += more_unreadable
    return repos, unreadable


def _git_env(repo):
    env = {k: v for k, v in os.environ.items() if k not in REPO_VARIABLES}
    # Without the ceiling, git answers for an outer repo when .git is broken.
    # A lazy fetch would write to a partial clone.
    env.update(GIT_CEILING_DIRECTORIES=shown(os.path.dirname(repo)), GIT_NO_LAZY_FETCH="1",
               LC_ALL="C", LANGUAGE="C")
    return env


def run_git(git, repo, *args):
    """The output, as bytes; GitFailed if the call fails."""
    command = [git, "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", repo, *args]
    # Files, not pipes: a child that outlives the timeout would keep a pipe open.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            code = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                  timeout=TIMEOUT, env=_git_env(repo)).returncode
        except subprocess.TimeoutExpired:
            raise GitFailed(f"timed out after {TIMEOUT} seconds") from None
        except OSError as e:
            raise GitFailed(f"can't be started: {e}") from None
        if code != 0:
            err.seek(0)
            lines = err.read().decode("utf-8", "replace").splitlines()
            reason = next((line.strip() for line in lines if line.strip()), f"exit code {code}")
            raise GitFailed(ANY_USER_INFO.sub("://", reason), code)
        out.seek(0)
        return out.read()


def read_origin(git, repo):
    """The URL of origin without a password, or "" if there is no origin."""
    try:
        output = run_git(git, repo, "remote", "get-url", "origin")
    except GitFailed as e:
        # Git before 2.30 has no exit code of its own for this.
        if e.code == 2 or "No such remote" in str(e):
            return ""
        raise
    url = strip_user(output.decode("utf-8", "replace").strip())
    return PASSWORD.sub(r"\1@", url)


def has_commit(git, repo):
    try:
        run_git(git, repo, "rev-parse", "--verify", "--quiet", "HEAD")
    except GitFailed as e:
        if e.code == 1:
            return False
        raise
    return True


def count_work(git, repo):
    """The numbers of uncommitted files, commits on no remote, and stashes."""
    # The option is there because status.showUntrackedFiles can hide new files.
    status = run_git(git, repo, "status", "--porcelain", "--untracked-files=normal")
    uncommitted = len(status.splitlines())
    head = ["HEAD"] if has_commit(git, repo) else []
    log = run_git(git, repo, "log", *head, "--branches", "--not", "--remotes", "--format=%H")
    # With log.showSignature, git prints more than the format asks for.
    unpushed = sum(1 for line in log.splitlines() if COMMIT.fullmatch(line))
    stashes = sum(1 for line in run_git(git, repo, "stash", "list").splitlines()
                  if line.startswith(b"stash@{"))
    return uncommitted, unpushed, stashes


def team_of(repo, folder):
    if repo == folder:
        return ""
    parent = os.path.dirname(repo)
    name = os.path.basename(parent)
    return "" if parent == folder or name.casefold() == "repos" else name


def read_repo(git, repo, folder):
    entry = {"path": shown(repo), "url": "", "team": team_of(repo, folder),
             **dict.fromkeys(NUMBERS), "problem": ""}
    try:
        entry["url"] = read_origin(git, repo)
        entry.update(zip(NUMBERS, count_work(git, repo)))
    except GitFailed as e:
        entry["problem"] = str(e)
    return entry


def attention(entry):
    """The line for a repo that needs attention, or None."""
    if entry["problem"]:
        return f"PROBLEM: {entry['path']} {entry['problem']}"
    if not entry["url"]:
        return f"LOCAL ONLY: {entry['path']}"
    if any(entry[n] for n in NUMBERS):
        return f"WORK: {entry['path']} " + " ".join(f"{n}={entry[n]}" for n in NUMBERS)
    return None


def is_inside(path, folder):
    """Whether the path is the folder or below it; asks the file system, not the spelling."""
    path = os.path.realpath(path)
    while not os.path.samefile(path, folder):
        parent = os.path.dirname(path)
        if parent == path:
            return False
        path = parent
    return True


def main(argv):
    ap = argparse.ArgumentParser(prog="legacy.py", allow_abbrev=False)
    ap.add_argument("folder", metavar="<folder>")
    ap.add_argument("--out", required=True, metavar="<file>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    folder = os.path.abspath(args.folder)
    if not args.folder or not os.path.isdir(folder):
        ap.error(f"the folder does not exist: {args.folder}")
    out_folder = os.path.dirname(os.path.abspath(args.out))
    if not os.path.isdir(out_folder):
        ap.error(f"the folder of --out does not exist: {args.out}")
    if not args.out or os.path.isdir(args.out):
        ap.error(f"--out is not a file: {args.out}")
    try:
        if is_inside(out_folder, folder):
            ap.error(f"--out is inside the legacy folder: {args.out}")
        os.listdir(folder)
        git = find_program("git")
    except OSError as e:
        ap.error(f"can't read {args.folder}: {e}")
    except SourceFailed as e:
        ap.error(str(e))

    repos, unreadable = find_repos(folder)
    entries = [read_repo(git, repo, folder) for repo in repos]
    try:
        write_json(args.out, entries)
    except OSError as e:
        ap.error(f"can't write {args.out}: {e}")
    emit(f"LEGACY: {len(entries)} repos")
    for entry in entries:
        line = attention(entry)
        if line:
            emit(line)
    for path, reason in unreadable:
        emit(f"PROBLEM: {shown(path)} {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
