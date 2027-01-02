"""Add, or find again, the git worktrees of one ticket.

Usage:
    worktree.py <ticket> [<repo> | <team>/<repo>]... [--branch <name>]

Run inside the workspace (see locate.py). The clones are <root>/repos/<team>/<repo>,
the worktrees <root>/worktrees/<ticket>/<repo>. Without repos, it takes those that
have a worktree for the ticket. For each repo it runs "git fetch origin", then:
  - the worktree exists: changes nothing
  - a branch has the ticket's key in its name: adds a worktree for it, tracking the
    remote branch if there is no local one
  - otherwise, with --branch: creates that branch from the remote's default branch

With --branch, only that branch is used: an existing one, or else a new one.
Nothing is forced, moved or deleted, and the clones' own checkouts stay as they are.

Prints one line per repo; <n> uncommitted counts files, untracked ones too:
    READY: <repo> | <branch> | <path> | new or continued | <n> uncommitted | <n> ahead, <n> behind <default>
    NEEDS BRANCH: <repo>                 run again with --branch
    CHOOSE BRANCH: <repo> <branch>...    several match; run again with --branch
    FAILED: <repo> <reason>
and also:
    NOTE: <repo> <text>
    NO WORKTREES: <ticket>               no repos given, and the ticket has none

Exit code: 0 if every repo is READY, 1 if not, 2 on bad usage or no workspace.
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
sys.path.insert(0, os.path.join(HERE, "..", "setup-workspace"))
from depmap import emit  # noqa: E402
from legacy import ANY_USER_INFO, REPO_VARIABLES  # noqa: E402
from locate import MARKER, find_root  # noqa: E402

TICKET = re.compile(r"[A-Z][A-Z0-9_]+-[1-9][0-9]*")
HEADS, REMOTE = "refs/heads/", "refs/remotes/origin/"


class Failed(Exception):
    """This repo can't be done; the text is the reason."""


def git(folder, *args):
    """The output; Failed with git's error if the call fails."""
    env = {k: v for k, v in os.environ.items() if k not in REPO_VARIABLES}
    # The ceiling stops git from answering for a repo above the folder. The others
    # make a missing login fail, where a prompt would hang.
    env.update(GIT_CEILING_DIRECTORIES=os.path.dirname(folder), GIT_TERMINAL_PROMPT="0",
               GCM_INTERACTIVE="never", LC_ALL="C", LANGUAGE="C")
    r = subprocess.run(["git", "-C", folder, *args], stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if r.returncode != 0:
        lines = [x.strip() for x in r.stderr.decode("utf-8", "replace").splitlines() if x.strip()]
        errors = [x for x in lines if x.startswith(("fatal:", "error:"))] or lines[-1:]
        raise Failed(ANY_USER_INFO.sub("://", " ".join(errors) or f"git exit code {r.returncode}"))
    return r.stdout.decode("utf-8", "replace").strip()


def has_ref(clone, ref):
    try:
        git(clone, "rev-parse", "--verify", "--quiet", ref)
        return True
    except Failed:
        return False


def is_worktree_of(target, clone):
    """True if target is a working tree that shares the clone's git folder."""
    try:
        return os.path.samefile(*(os.path.join(f, git(f, "rev-parse", "--git-common-dir"))
                                  for f in (target, clone)))
    except (Failed, OSError):
        return False


def find_clones(root):
    """[(team, repo, path)] of every clone in the workspace."""
    found, top = [], os.path.join(root, "repos")
    for team in sorted(os.listdir(top)):
        folder = os.path.join(top, team)
        for repo in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
            if os.path.exists(os.path.join(folder, repo, ".git")):
                found.append((team, repo, os.path.join(folder, repo)))
    return found


def pick_clone(clones, name, ticket_dir):
    """(repo, path) of the one clone that is meant; Failed if that isn't clear."""
    wanted = name.replace("\\", "/").strip("/").casefold()
    hits = [(team, repo, path) for team, repo, path in clones
            if wanted in (repo.casefold(), f"{team}/{repo}".casefold())]
    if len(hits) > 1:  # the ticket's worktree may already say which one
        hits = [h for h in hits if is_worktree_of(os.path.join(ticket_dir, h[1]), h[2])] or hits
    if not hits:
        raise Failed("unknown repo: no such clone in repos/")
    if len(hits) > 1:
        raise Failed("several repos have this name, give one of: "
                     + ", ".join(f"{team}/{repo}" for team, repo, _ in hits))
    return hits[0][1:]


def read_remote(clone):
    """(default branch or None, {branches}), as the remote has them now.

    The clone's own refs can't tell: origin/HEAD may be missing or old, and
    branches that were deleted on the remote stay in refs/remotes.
    """
    default, branches = None, set()
    for line in git(clone, "ls-remote", "--symref", "origin", "HEAD", HEADS + "*").splitlines():
        value, _, ref = line.partition("\t")
        if ref == "HEAD" and value.startswith("ref: " + HEADS):
            default = value[len("ref: " + HEADS):]
        elif ref.startswith(HEADS):
            branches.add(ref[len(HEADS):])
    return default, branches


def saved_default(clone):
    """The default branch as the clone remembers it, or None."""
    try:
        return git(clone, "symbolic-ref", REMOTE + "HEAD")[len(REMOTE):]
    except Failed:
        return None


def add_worktree(clone, target, branch, ticket, default, remote):
    """Adds the worktree and returns "new" or "continued", or returns None after
    printing what the user has to decide."""
    local = set(git(clone, "for-each-ref", "--format=%(refname)", HEADS).splitlines())
    local = {ref[len(HEADS):] for ref in local}
    if branch is None:
        key = re.compile(rf"(?<![A-Za-z0-9]){re.escape(ticket)}(?![0-9])", re.I)
        matches = sorted(b for b in local | remote if key.search(b))
        if len(matches) != 1:
            name = os.path.basename(clone)
            emit(f"CHOOSE BRANCH: {name} {' '.join(matches)}" if matches
                 else f"NEEDS BRANCH: {name}")
            return None
        branch = matches[0]
    if branch in local:
        git(clone, "worktree", "add", target, branch)
        return "continued"
    if branch in remote:
        git(clone, "worktree", "add", "--track", "-b", branch, target, f"origin/{branch}")
        return "continued"
    if default is None:
        raise Failed("the remote has no default branch")
    git(clone, "worktree", "add", "--no-track", "-b", branch, target, f"origin/{default}")
    return "new"


def report(name, target, state, default):
    branch = git(target, "branch", "--show-current")
    changes = len(git(target, "status", "--porcelain").splitlines())
    distance = "unknown ahead/behind"
    if default and has_ref(target, REMOTE + default):
        behind, ahead = git(target, "rev-list", "--left-right", "--count",
                            f"{REMOTE}{default}...HEAD").split()
        distance = f"{ahead} ahead, {behind} behind {default}"
    emit(f"READY: {name} | {branch or '(no branch)'} | {target.replace(os.sep, '/')} | {state} | "
         f"{changes} uncommitted | {distance}")
    if branch and branch != default and has_ref(target, REMOTE + branch):
        missing = git(target, "rev-list", "--count", f"HEAD..{REMOTE}{branch}")
        if missing != "0":
            emit(f"NOTE: {name} origin/{branch} has {missing} commits that are not in the worktree")


def prepare(clones, name, ticket_dir, branch):
    """True if the repo's worktree is ready; Failed if it can't be."""
    repo, clone = pick_clone(clones, name, ticket_dir)
    target = os.path.join(ticket_dir, repo)
    exists = os.path.lexists(target)
    if exists and not is_worktree_of(target, clone):
        raise Failed(f"{target.replace(os.sep, '/')} is in the way: it is not a worktree of "
                     + clone.replace(os.sep, "/"))
    try:
        git(clone, "fetch", "origin")
        default, remote = read_remote(clone)
    except Failed as e:
        if not exists:
            raise Failed(f"fetch failed: {e}") from None
        emit(f"NOTE: {repo} fetch failed, so the numbers may be old: {e}")
        default, remote = saved_default(clone), set()
    state = "continued" if exists else add_worktree(
        clone, target, branch, os.path.basename(ticket_dir), default, remote)
    if state:
        report(repo, target, state, default)
    return state is not None


def main(argv):
    ap = argparse.ArgumentParser(prog="worktree.py", allow_abbrev=False)
    ap.add_argument("ticket")
    ap.add_argument("repos", nargs="*", metavar="repo")
    ap.add_argument("--branch")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    ticket = args.ticket.upper()
    if not TICKET.fullmatch(ticket):
        ap.error(f"not a ticket key like PROJ-123: {args.ticket}")
    root = find_root(os.getcwd())
    if root is None or not os.path.isdir(os.path.join(root, "repos")):
        ap.error(f"no workspace here: no folder at or above this one has {MARKER} and repos/")
    if args.branch is not None:
        try:
            git(root, "check-ref-format", HEADS + args.branch)
        except Failed:
            ap.error(f"not a valid branch name: {args.branch}")
        if args.branch.startswith("-"):
            ap.error(f"not a valid branch name: {args.branch}")
    ticket_dir = os.path.join(root, "worktrees", ticket)
    names = args.repos
    if not names and os.path.isdir(ticket_dir):
        names = sorted(n for n in os.listdir(ticket_dir)
                       if os.path.exists(os.path.join(ticket_dir, n, ".git")))
    if not names:
        emit(f"NO WORKTREES: {ticket}")
        return 1
    clones, ok = find_clones(root), True
    for name in dict.fromkeys(names):
        try:
            ok = prepare(clones, name, ticket_dir, args.branch) and ok
        except (Failed, OSError) as e:
            emit(f"FAILED: {name} {e}")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
