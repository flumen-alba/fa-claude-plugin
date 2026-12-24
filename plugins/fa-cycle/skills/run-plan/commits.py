"""Check fa-cycle commit messages (see the commit-conventions skill).

  python3 commits.py message <file> [--step S<n> | --blocked S<n>]
  python3 commits.py range <base>..<head> [--plan <plan file>]

`message` checks one message before it is committed: a step commit with
--step, a blocked-step commit with --blocked, else an other commit. Prints
`COMMIT: ok`, or one `COMMIT: <problem>` line each.

`range` checks every non-merge commit in the range, from the repo root. A
commit is a step commit if its subject ends in `(S<n>)`, a blocked-step commit
if it is `chore(plan): block S<n>`, else an other commit. It also checks that
no step ID is in two step commits and, with --plan, that each step commit
marks its step [x] in the plan. Prints `COMMIT: <sha> <problem>` lines, then
`COMMIT: <n> checked, <n> bad`.

Exit 0 when everything passes, 1 when something fails, 2 on bad usage.
"""
import re
import subprocess
import sys

TYPES = ("feat", "fix", "docs", "test", "refactor", "chore")
SUBJECT = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?: (?P<summary>.+)$")
SCOPE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
STEP_END = re.compile(r" \((S\d+)\)$")
BLOCKED = re.compile(r"^chore\(plan\): block (S\d+)$")
TRAILERS = (
    ("Rounds", re.compile(r"^Rounds: [0-3]$"), "Rounds: <0-3>"),
    ("Decisions", re.compile(r"^Decisions: asked \d+, auto \d+$"), "Decisions: asked <n>, auto <n>"),
    ("Security", re.compile(r"^Security: (ran|skipped)$"), "Security: ran | skipped"),
)
TRAILER_KEY = re.compile(r"^(Rounds|Decisions|Security):")
MAX_SUBJECT = 72


def paragraphs(lines):
    out, cur = [], []
    for line in lines:
        if line.strip():
            cur.append(line)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def check_subject(subject, need_scope):
    problems = []
    if len(subject) > MAX_SUBJECT:
        problems.append(f"subject is {len(subject)} characters, the limit is {MAX_SUBJECT}")
    m = SUBJECT.match(subject)
    if not m:
        return problems + ["subject is not `<type>(<scope>): <summary>`"], ""
    if m["type"] not in TYPES:
        problems.append(f"type `{m['type']}` is not one of {', '.join(TYPES)}")
    scope = m["scope"]
    if scope is None:
        if need_scope:
            problems.append("a step commit needs a scope")
    elif not SCOPE.match(scope):
        problems.append(f"scope `{scope}` is not lowercase a-z, 0-9 and -")
    return problems, m["summary"]


def check_message(text, step=None, blocked=None):
    """Return the problems with one commit message (an empty list if none)."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    if not lines or not lines[0]:
        return ["message is empty or starts with a blank line"]
    subject, rest = lines[0], lines[1:]
    if rest and rest[0]:
        return ["the subject must be followed by a blank line"]
    paras = paragraphs(rest)

    if blocked:
        m = BLOCKED.match(subject)
        if not m:
            return [f"subject must be `chore(plan): block {blocked}`"]
        problems = [] if m[1] == blocked else [f"subject names {m[1]}, the step is {blocked}"]
        if paras:
            problems.append("a blocked-step commit has no body")
        return problems

    problems, summary = check_subject(subject, need_scope=bool(step))
    end = STEP_END.search(subject)
    if not step:
        if end:
            problems.append(f"subject ends with ({end[1]}) but this is not a step commit")
        if any(TRAILER_KEY.match(line) for p in paras for line in p):
            problems.append("only step commits have Rounds/Decisions/Security trailers")
        if summary.endswith("."):
            problems.append("summary ends with a full stop")
        return problems

    if not end:
        problems.append(f"subject must end with ` ({step})`")
    else:
        if end[1] != step:
            problems.append(f"subject names {end[1]}, the step is {step}")
        summary = summary[: -len(end[0])] if summary.endswith(end[0]) else summary
        if not summary.strip():
            problems.append("summary is empty")
        if summary.endswith("."):
            problems.append("summary ends with a full stop")
    trailers = paras[-1] if paras else []
    if len(trailers) != len(TRAILERS):
        problems.append("the last paragraph must be the 3 trailers: " + "; ".join(t[2] for t in TRAILERS))
    else:
        for line, (key, pattern, form) in zip(trailers, TRAILERS):
            if not pattern.match(line):
                problems.append(f"trailer `{line}` should be `{form}`")
    return problems


def git(*args):
    return subprocess.run(("git",) + args, check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def marks_done(sha, plan, step):
    diff = git("show", "--format=", "-U0", sha, "--", plan)
    return re.search(rf"^\+### \[x\] {re.escape(step)}\.", diff, re.M) is not None


def check_range(rev_range, plan=None):
    """Return (commits checked, [(short sha, problem), ...])."""
    shas = git("rev-list", "--reverse", "--no-merges", rev_range).split()
    seen = {}
    results = []
    for sha in shas:
        text = git("log", "-1", "--format=%B", sha)
        subject = text.split("\n", 1)[0].rstrip()
        short = sha[:7]
        end = STEP_END.search(subject)
        blocked = BLOCKED.match(subject)
        if blocked:
            problems = check_message(text, blocked=blocked[1])
        elif end:
            step = end[1]
            problems = check_message(text, step=step)
            if step in seen:
                problems.append(f"{step} is already in step commit {seen[step]}")
            else:
                seen[step] = short
            if plan and not marks_done(sha, plan, step):
                problems.append(f"does not mark {step} [x] in {plan}")
        else:
            problems = check_message(text)
        results.extend((short, p) for p in problems)
    return len(shas), results


def emit(line):
    sys.stdout.buffer.write((line + "\n").encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def main(argv):
    usage = "usage: commits.py message <file> [--step S<n> | --blocked S<n>] | range <base>..<head> [--plan <file>]"
    if len(argv) < 2 or argv[0] not in ("message", "range"):
        print(usage, file=sys.stderr)
        return 2
    cmd, target, opts = argv[0], argv[1], argv[2:]
    if len(opts) not in (0, 2):
        print(usage, file=sys.stderr)
        return 2
    opt = dict([opts]) if opts else {}
    allowed = ("--step", "--blocked") if cmd == "message" else ("--plan",)
    if any(k not in allowed for k in opt):
        print(usage, file=sys.stderr)
        return 2

    if cmd == "message":
        for key in ("--step", "--blocked"):
            if key in opt and not re.fullmatch(r"S\d+", opt[key]):
                print(f"{key} needs a step ID like S3", file=sys.stderr)
                return 2
        with open(target, encoding="utf-8") as f:
            text = f.read()
        problems = check_message(text, step=opt.get("--step"), blocked=opt.get("--blocked"))
        for p in problems:
            emit(f"COMMIT: {p}")
        if not problems:
            emit("COMMIT: ok")
        return 1 if problems else 0

    try:
        count, results = check_range(target, opt.get("--plan"))
    except subprocess.CalledProcessError as e:
        print(f"git failed: {e.stderr.strip()}", file=sys.stderr)
        return 2
    for sha, p in results:
        emit(f"COMMIT: {sha} {p}")
    bad = len({sha for sha, _ in results})
    emit(f"COMMIT: {count} checked, {bad} bad")
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
