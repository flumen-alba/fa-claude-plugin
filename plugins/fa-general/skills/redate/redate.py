"""Commit with a chosen date, or change the dates of existing commits.

AuthorDate and CommitDate are always set to the same time.

Usage:
  python3 redate.py now
  python3 redate.py commit --at TIME [--allow CHECK]... -- <git commit arguments>
  python3 redate.py amend [COMMIT] --at TIME [--branch NAME] [--allow CHECK]... [--dry-run]
  python3 redate.py spread RANGE (--start TIME [--end TIME | --every MINUTES] | --at TIME...)
                                 [--branch NAME] [--allow CHECK]... [--dry-run]

TIME is `YYYY-MM-DD HH:MM[:SS]` in Pacific Time, or with an offset (`+02:00`, `Z`)
for another zone. RANGE is `<base>..<tip>` (base not included) or `all`.

`spread` puts the commits, oldest first, evenly from --start to --end, or
--every MINUTES apart (30 by default), using only the hours 06:00-22:00. With
--at given once per commit it uses exactly those times.

Checks, each switched off with --allow CHECK:
  hours   the time is outside 06:00-22:00
  order   a commit would be dated before its parent
  future  the time is in the future
  pushed  a commit to rewrite is already on a remote

`amend` and `spread` copy the commit objects and change only the dates and
parent links, so files, messages, names, the index and the working tree stay as
they are. Later commits on the branch get new hashes and keep their dates.
Nothing is ever pushed.

Exit codes: 0 done, 1 refused or failed (nothing rewritten), 2 bad usage.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import namedtuple
from datetime import datetime, timedelta, timezone

OPEN, CLOSE = 6 * 3600, 22 * 3600  # the working day, in seconds after midnight
CHECKS = ("hours", "order", "future", "pushed")
Commit = namedtuple("Commit", "parents author committer subject")


class Refused(Exception):
    """Nothing was changed. Carries one message per problem."""

    def __init__(self, *problems):
        super().__init__("\n".join(problems))
        self.problems = problems


def git(*args, data=None, check=True):
    # Replace refs would make us copy the replacement instead of the real commit.
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")
    r = subprocess.run(("git",) + args, input=data, capture_output=True, env=env)
    if check and r.returncode != 0:
        raise Refused(r.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return r


def out(*args, **kw):
    return git(*args, **kw).stdout.decode("utf-8", "replace").strip()


# --- Time. Pacific rules are written out here because Windows Python has no
# time zone database, and zoneinfo is missing before Python 3.9.

def dst_bounds(year):
    """Local clock times at which US daylight time starts and ends."""
    if year < 2007:
        raise Refused(f"{year}: Pacific Time rules are built in from 2007 on; "
                      "give the time with an offset, e.g. -08:00")

    def sunday(month, nth):
        first = datetime(year, month, 1, 2)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (nth - 1))
    return sunday(3, 2), sunday(11, 1)


def pacific(naive):
    """A Pacific clock time with its offset. A repeated hour means the first one."""
    start, end = dst_bounds(naive.year)
    if start <= naive < start + timedelta(hours=1):
        raise Refused(f"{naive:%Y-%m-%d %H:%M} does not exist in Pacific Time: "
                      "the clocks skip from 02:00 to 03:00")
    return naive.replace(tzinfo=timezone(timedelta(hours=-7 if start <= naive < end else -8)))


def pacific_now():
    utc = datetime.now(timezone.utc).replace(microsecond=0)
    start, end = dst_bounds(utc.year)
    naive = utc.replace(tzinfo=None)
    dst = start + timedelta(hours=8) <= naive < end + timedelta(hours=7)
    return utc.astimezone(timezone(timedelta(hours=-7 if dst else -8)))


def parse_time(text):
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(:\d\d)?\s*(Z|[+-]\d\d:?\d\d)?", text.strip())
    if not m:
        raise argparse.ArgumentTypeError(f"`{text}` is not YYYY-MM-DD HH:MM[:SS] [offset]")
    day, clock, seconds, offset = m.groups()
    try:
        naive = datetime.fromisoformat(f"{day}T{clock}{seconds or ':00'}")
        if not offset:
            return pacific(naive)
        return naive.replace(tzinfo=datetime.strptime(offset, "%z").tzinfo)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"`{text}`: {e}")


def show(t):
    return f"{t:%a %Y-%m-%d %H:%M:%S %z}"


def raw(t):
    return f"{int(t.timestamp())} {t:%z}"


def spread_times(count, start, end, every, any_hour):
    """count times from start on, counting only working hours unless any_hour."""
    opens, closes = (0, 86400) if any_hour else (OPEN, CLOSE)
    length = closes - opens
    midnight = start.replace(hour=0, minute=0, second=0, tzinfo=None)

    def position(t):
        """Working seconds between the first day's opening and t."""
        into = t.replace(tzinfo=None) - midnight
        return into.days * length + into.seconds - opens

    def at(pos):
        day, rest = divmod(pos, length)
        if rest == 0 and day > 0 and not any_hour:
            day, rest = day - 1, length  # closing time, not the next opening
        naive = midnight + timedelta(days=day, seconds=opens + rest)
        return pacific(naive) if zone is None else naive.replace(tzinfo=zone)

    first = position(start)
    if end is None:
        offsets = [every * 60 * i for i in range(count)]
    else:
        total = position(end) - first
        offsets = [total * i // max(count - 1, 1) for i in range(count)]
    # A start that matches Pacific Time follows Pacific's clock changes.
    try:
        zone = None if pacific(start.replace(tzinfo=None)) == start else start.tzinfo
    except Refused:
        zone = start.tzinfo
    if end is not None:
        same = pacific(end.replace(tzinfo=None)) == end if zone is None else end.tzinfo == zone
        if not same:
            raise Refused("--start and --end are in different time zones")
    times = [start] + [at(first + o) for o in offsets[1:]]
    if end is not None and count > 1:
        times[-1] = end
    if any(b <= a for a, b in zip(times, times[1:])):
        raise Refused(f"there is no room for {count} commits in order from {show(start)}"
                      + (f" to {show(end)}" if end else ""))
    return times


def time_problems(times, allow):
    found = []
    now = pacific_now()
    for t in times:
        seconds = t.hour * 3600 + t.minute * 60 + t.second
        if "hours" not in allow and not OPEN <= seconds <= CLOSE:
            found.append(f"hours: {show(t)} is outside 06:00-22:00")
        if "future" not in allow and t > now:
            found.append(f"future: {show(t)} is in the future (now {show(now)})")
    return found


# --- Rewriting

def from_raw(text):
    seconds, offset = text.split()
    zone = datetime.strptime(offset, "%z").tzinfo
    return datetime.fromtimestamp(int(seconds), timezone.utc).astimezone(zone)


def history(tip):
    """Every commit reachable from tip, parents before children."""
    commits = {}
    log = out("log", "--topo-order", "--reverse", "--date=raw", "--no-show-signature",
              "--format=%H%x00%P%x00%ad%x00%cd%x00%s", tip)
    for line in log.split("\n"):
        sha, parents, author, committer, subject = line.split("\0", 4)
        commits[sha] = Commit(parents.split(), author, committer, subject)
    return commits


def copy_commit(sha, parents, when):
    """Write a copy of the commit with mapped parents and, if given, a new date."""
    head, sep, message = git("cat-file", "commit", sha).stdout.partition(b"\n\n")
    lines, skipping, signed, dated = [], False, False, 0
    for line in head.split(b"\n"):
        if skipping and line.startswith(b" "):
            continue
        skipping = line.startswith((b"gpgsig ", b"gpgsig-sha256 "))
        if skipping:  # a signature covers the old content, so it can't be kept
            signed = True
            continue
        if line.startswith(b"parent "):
            old = line[7:].decode()
            line = b"parent " + parents.get(old, old).encode()
        elif when and line.startswith((b"author ", b"committer ")):
            line, n = re.subn(rb"> -?\d+ [+-]\d+$", b"> " + raw(when).encode(), line)
            dated += n
        lines.append(line)
    if when and dated != 2:
        raise Refused(f"{sha[:9]} has author or committer lines this script can't read")
    data = b"\n".join(lines) + sep + message
    new = git("hash-object", "-t", "commit", "-w", "--stdin", data=data).stdout.decode().strip()
    return new, signed


def target(branch):
    """The ref to move and the commit it is on."""
    if branch:
        ref = "refs/heads/" + branch
        if git("show-ref", "--verify", "--quiet", ref, check=False).returncode:
            raise Refused(f"there is no local branch `{branch}`")
    else:
        ref = out("symbolic-ref", "-q", "HEAD", check=False) or "HEAD"
    return ref, out("rev-parse", "--verify", ref + "^{commit}")


def check_no_operation():
    for name in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        if os.path.exists(out("rev-parse", "--git-path", name)):
            raise Refused(f"git is in the middle of an operation ({name}); finish or abort it first")


def redate(ref, tip, commits, dates, allow, dry_run):
    """Give each commit in dates (sha -> time) its time and move ref to the result."""
    rewritten = []
    touched = set()
    for sha, c in commits.items():
        if sha in dates or touched.intersection(c.parents):
            touched.add(sha)
            rewritten.append(sha)

    problems = time_problems(dates.values(), allow)

    def when(sha):
        return dates.get(sha) or from_raw(commits[sha].committer)
    if "order" not in allow:
        for sha in rewritten:
            for p in commits[sha].parents:
                if p in commits and (sha in dates or p in dates) and when(sha) < when(p):
                    problems.append(f"order: {sha[:9]} ({show(when(sha))}) would be dated before "
                                    f"its parent {p[:9]} ({show(when(p))})")
    first = [s for s in rewritten if not touched.intersection(commits[s].parents)]
    holders = set()
    for sha in first:
        holders.update(out("for-each-ref", "--format=%(refname)", "--contains", sha).split())
    holders.discard(ref)
    remotes = sorted(r for r in holders if r.startswith("refs/remotes/"))
    if remotes and "pushed" not in allow:
        problems.append("pushed: commits to rewrite are already on " + ", ".join(remotes))

    print(f"{'Would change' if dry_run or problems else 'Changing'} {len(dates)} commit(s) on {ref}:")
    for sha in rewritten:
        if sha in dates:
            c = commits[sha]
            print(f"  {sha[:9]}  {c.subject}")
            print(f"    author {show(from_raw(c.author))}, commit {show(from_raw(c.committer))}")
            print(f"    -> both {show(dates[sha])}")
    if len(rewritten) > len(dates):
        print(f"{len(rewritten) - len(dates)} later commit(s) keep their dates but get new hashes.")
    if problems:
        raise Refused(*problems)
    if dry_run:
        print("DRY RUN: nothing changed")
        return

    new, unsigned = {}, 0
    for sha in rewritten:
        new[sha], signed = copy_commit(sha, new, dates.get(sha))
        unsigned += signed
    if new[tip] == tip:
        print("OK: the commits already have these dates")
        return
    git("update-ref", "--no-deref", "-m", "redate: change commit dates", ref, new[tip], tip)
    print(f"OK: {ref} moved from {tip[:9]} to {new[tip][:9]}")
    print(f"UNDO: git update-ref {ref} {tip} {new[tip]}")
    if unsigned:
        print(f"NOTE: {unsigned} commit(s) lost their signature, which can't survive a rewrite")
    local = sorted(r for r in holders if not r.startswith("refs/remotes/"))
    if local:
        print("NOTE: these refs still have the old commits: " + ", ".join(local))
    if remotes:
        print("NOTE: the remote still has the old commits (" + ", ".join(remotes)
              + "); replacing them takes `git push --force-with-lease`")


# --- Commands

def cmd_commit(args, extra):
    for a in extra:
        if a.split("=")[0] in ("--amend", "--date"):
            raise Refused(f"{a} can't be used here; use `amend`, or --at for the time")
    problems = time_problems([args.at], args.allow)
    if git("rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0:
        parent = from_raw(out("log", "-1", "--no-show-signature", "--date=raw", "--format=%cd"))
        if "order" not in args.allow and args.at < parent:
            problems.append(f"order: {show(args.at)} is before the last commit ({show(parent)})")
    if problems:
        raise Refused(*problems)
    date = "@" + raw(args.at)
    env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    if subprocess.run(["git", "commit"] + extra, env=env).returncode:
        raise Refused("git commit failed")
    sha, author, committer = out("log", "-1", "--no-show-signature", "--date=raw",
                                 "--format=%h%x00%ad%x00%cd").split("\0")
    if not author == committer == raw(args.at):  # -C and -c, for one, bring their own date
        print(f"FAILED: {sha} was made, but with author date {show(from_raw(author))} "
              f"and commit date {show(from_raw(committer))}")
        return 1
    print(f"OK: {sha} has both dates {show(args.at)}")
    return 0


def cmd_amend(args, _):
    check_no_operation()
    ref, tip = target(args.branch)
    commits = history(tip)
    sha = out("rev-parse", "--verify", (args.commit or tip) + "^{commit}")
    if sha not in commits:
        raise Refused(f"{sha[:9]} is not on {ref}")
    redate(ref, tip, commits, {sha: args.at}, args.allow, args.dry_run)
    return 0


def cmd_spread(args, _):
    check_no_operation()
    ref, tip = target(args.branch)
    commits = history(tip)
    if args.range == "all":
        chosen = list(commits)
    elif ".." in args.range:
        listed = set(out("rev-list", args.range, "--").split())
        stray = listed.difference(commits)
        if stray:
            raise Refused(f"{len(stray)} commit(s) of {args.range} are not on {ref}")
        chosen = [s for s in commits if s in listed]
    else:
        raise Refused(f"`{args.range}` is not a range; use <base>..<tip> or all")
    if not chosen:
        raise Refused(f"{args.range} has no commits")
    if args.at:
        times = args.at
        if len(times) != len(chosen):
            raise Refused(f"{args.range} has {len(chosen)} commits but --at was given {len(times)} times")
    else:
        # Check the ends first: the spread itself only makes sense inside working hours.
        bad = time_problems([t for t in (args.start, args.end) if t], args.allow)
        if bad:
            raise Refused(*bad)
        times = spread_times(len(chosen), args.start, args.end, args.every or 30,
                             "hours" in args.allow)
    redate(ref, tip, commits, dict(zip(chosen, times)), args.allow, args.dry_run)
    return 0


def cmd_now(_args, _):
    print(show(pacific_now()))
    return 0


def positive(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def parser():
    p = argparse.ArgumentParser(description="Set AuthorDate and CommitDate of commits.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("now").set_defaults(run=cmd_now)
    allow = dict(action="append", choices=CHECKS, default=[], help="switch a check off")

    c = sub.add_parser("commit", help="new commit; git commit arguments go after --")
    c.add_argument("--at", type=parse_time, required=True)
    c.add_argument("--allow", **allow)
    c.set_defaults(run=cmd_commit)

    a = sub.add_parser("amend", help="change the dates of one commit (default: the last)")
    a.add_argument("commit", nargs="?")
    a.add_argument("--at", type=parse_time, required=True)
    a.set_defaults(run=cmd_amend)

    s = sub.add_parser("spread", help="change the dates of a range of commits")
    s.add_argument("range")
    s.add_argument("--start", type=parse_time)
    s.add_argument("--end", type=parse_time)
    s.add_argument("--every", type=positive, metavar="MINUTES")
    s.add_argument("--at", type=parse_time, action="append")
    s.set_defaults(run=cmd_spread)
    for x in (a, s):
        x.add_argument("--branch", help="local branch to rewrite (default: the current one)")
        x.add_argument("--allow", **allow)
        x.add_argument("--dry-run", action="store_true")
    return p


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    extra = []
    if "--" in argv:
        cut = argv.index("--")
        argv, extra = argv[:cut], argv[cut + 1:]
    p = parser()
    try:
        args = p.parse_args(argv)
        if extra and args.command != "commit":
            p.error("only `commit` takes arguments after --")
        if args.command == "spread":
            if bool(args.at) == bool(args.start):
                p.error("spread needs --start, or --at once per commit")
            if (args.end and args.every) or (args.at and (args.end or args.every)):
                p.error("use only one of --end, --every and --at")
        return args.run(args, extra)
    except Refused as e:
        for problem in e.problems:
            print(f"REFUSED: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
