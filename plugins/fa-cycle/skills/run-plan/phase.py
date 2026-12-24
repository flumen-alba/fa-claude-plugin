"""Find finished plan phases and collect the diff a phase review needs.

Usage: python phase.py <plan file> status
       python phase.py <plan file> diff <phase number> [--out <file>]

status prints one line per phase (`## Phase <n> — <name>`):
    PHASE <n>: <name> — <done>/<steps> done, finished | open, reviewed | not reviewed
and then `REVIEW: <n>` for the first phase that is finished, has at least one
done step and has no review line yet, or `REVIEW: none`. A phase is finished
when each of its steps is `[x]`, `[!]`, or `[ ]` but skipped because it depends,
directly or not, on a `[!]` step. A phase is reviewed when a line starting with
`- Phase review:` sits between its heading and its first step.

diff finds the phase's commits among those that touch the plan file, by their
subjects (`... (S<n>)` step commits and `chore(plan): block S<n>` commits for
the phase's steps), so another plan's S<n> commits are never picked up. It
diffs the parent
of the oldest one against the newest one, leaving out the plan and its
decisions file. It writes the diff to `<git dir>/fa-cycle/phase-<n>.diff` (or
--out) and prints:
    RANGE: <base>..<head>
    STEPS: S<a> S<b> ...      (steps with a commit in the range)
    STAT: <git diff --shortstat>
    DIFF: <path>

Exit 0 on success, 2 on bad usage, an unreadable plan, an unknown phase, or a
phase with no commits.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brief import STEP, depends, sections  # noqa: E402

PHASE = re.compile(r"^## Phase (\d+)\b\s*(?:[—–-]+\s*)?(.*)$")
MARKER = re.compile(r"^### \[(.)\] (S\d+)\.")
REVIEW_LINE = "- Phase review:"


def git(*args):
    return subprocess.run(("git",) + args, check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def phases(lines):
    """[(number, name, heading index, [step IDs], reviewed)] in file order."""
    out = []
    for i, line in enumerate(lines):
        m = PHASE.match(line)
        if m:
            out.append([m.group(1), m.group(2).strip(), i, [], False])
        elif out and line.startswith("## "):
            out.append(None)  # a non-phase section ends the phase
        elif out and out[-1] is not None:
            s = STEP.match(line)
            if s:
                out[-1][3].append(s.group(1))
            elif line.startswith(REVIEW_LINE) and not out[-1][3]:
                out[-1][4] = True
    return [tuple(p) for p in out if p is not None]


def markers(lines):
    return {m.group(2): m.group(1) for m in map(MARKER.match, lines) if m}


def skipped(lines, secs, marks):
    """Step IDs that are `[ ]` and depend, directly or not, on a `[!]` step."""
    memo = {}

    def bad(sid, seen=()):
        if sid in memo:
            return memo[sid]
        if sid in seen:
            return False
        memo[sid] = marks.get(sid) == "!" or any(
            bad(d, seen + (sid,)) for d in depends(lines, secs, sid))
        return memo[sid]

    return {s for s, m in marks.items() if m == " " and bad(s)}


def status(text):
    lines = text.splitlines()
    secs, _ = sections(lines)
    marks = markers(lines)
    skip = skipped(lines, secs, marks)
    rows, review = [], None
    for num, name, _, steps, reviewed in phases(lines):
        done = sum(marks[s] == "x" for s in steps)
        finished = bool(steps) and all(marks[s] in "x!" or s in skip for s in steps)
        rows.append(f"PHASE {num}: {name} — {done}/{len(steps)} done, "
                    f"{'finished' if finished else 'open'}, "
                    f"{'reviewed' if reviewed else 'not reviewed'}")
        if review is None and finished and done and not reviewed:
            review = num
    rows.append(f"REVIEW: {review or 'none'}")
    return rows


def phase_steps(text, num):
    for n, _, _, steps, _ in phases(text.splitlines()):
        if n == num:
            return steps
    return None


def commits_for(plan, steps):
    """[(sha, step)] newest first, for step and block commits of these steps.

    Only commits that touch the plan file count: every step and block commit
    changes it, and another plan's commits with the same S<n> do not.
    """
    wanted = set(steps)
    out = []
    path = os.path.relpath(plan).replace(os.sep, "/")
    for row in git("log", "--no-merges", "--format=%H %s", "--", path).splitlines():
        sha, _, subject = row.partition(" ")
        m = re.search(r" \((S\d+)\)$", subject) or re.match(r"^chore\(plan\): block (S\d+)$", subject)
        if m and m.group(1) in wanted:
            out.append((sha, m.group(1)))
    return out


def side_files(plan):
    base = plan[:-3] if plan.endswith(".md") else plan
    return [plan, base + ".decisions.md"]


def diff(plan, num, out=None):
    with open(plan, encoding="utf-8") as f:
        steps = phase_steps(f.read(), num)
    if steps is None:
        return 2, [f"ERROR: no phase {num} in {plan}"]
    found = commits_for(plan, steps)
    if not found:
        return 2, [f"ERROR: no commits for phase {num} ({' '.join(steps) or 'no steps'})"]
    head, oldest = found[0][0], found[-1][0]
    parents = git("rev-list", "--parents", "-n", "1", oldest).split()
    base = parents[1] if len(parents) > 1 else git("hash-object", "-t", "tree", os.devnull).strip()
    # Excludes are relative to the current directory, as the plan path is; git
    # resolves them (comparing absolute paths breaks on Windows short names).
    spec = ["--", ":(top)"] + [":(exclude)" + os.path.relpath(p).replace(os.sep, "/")
                               for p in side_files(plan)]
    text = git("diff", base, head, *spec)
    stat = git("diff", "--shortstat", base, head, *spec).strip() or "no changes"
    if out is None:
        out = git("rev-parse", "--git-path", f"fa-cycle/phase-{num}.diff").strip()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    in_range = sorted({s for _, s in found}, key=lambda s: int(s[1:]))
    return 0, [f"RANGE: {base[:12]}..{head[:12]}", f"STEPS: {' '.join(in_range)}",
               f"STAT: {stat}", f"DIFF: {out}"]


def emit(line):
    sys.stdout.buffer.write((line + "\n").encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def main(argv):
    if len(argv) < 3 or argv[2] not in ("status", "diff"):
        emit(__doc__.strip().split("\n\n")[1])
        return 2
    plan, cmd = argv[1], argv[2]
    try:
        with open(plan, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        emit(f"ERROR: cannot read {plan}: {e}")
        return 2
    if cmd == "status":
        for row in status(text):
            emit(row)
        return 0
    rest = argv[3:]
    out = None
    if "--out" in rest:
        i = rest.index("--out")
        if i + 1 >= len(rest):
            emit("ERROR: --out needs a file")
            return 2
        out = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
    if len(rest) != 1 or not rest[0].isdigit():
        emit("ERROR: diff needs one phase number")
        return 2
    code, rows = diff(plan, rest[0], out)
    for row in rows:
        emit(row)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
