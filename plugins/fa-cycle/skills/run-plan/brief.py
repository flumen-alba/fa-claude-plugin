"""Write the brief a developer gets for one plan step, in place of the whole plan.

Usage: python3 brief.py <plan file> S<n> [--out <file>]
       python3 brief.py <plan file> S<n> --context <file | -> [--out <file>]

The brief holds the plan's header and intro (everything before the first phase or
step), the step's own section, and the `Interfaces:` bullets of the steps it
depends on, so the developer learns its neighbours' names without reading them.
It ends with a `## Context` section holding the line `(explorer pending)`, which
the second form replaces with the explorer agent's block, read from a file or from
stdin (`-`). Input with no `CONTEXT:` line writes `(no explorer context)` instead.
The script does the write because Claude Code refuses Edit calls on files in `.git`.

Default output: `<git dir>/fa-cycle/S<n>-brief.md`, inside `.git`, so it is never
committed. Prints `BRIEF: <path>`. Exit 0 on success, 2 on bad usage, an unknown
step, an unreadable plan, or (with --context) a brief that is missing or already
filled.
"""
import os
import re
import subprocess
import sys

STEP = re.compile(r"^### \[.\] (S\d+)\.")
PHASE = re.compile(r"^## Phase\b")
SECTION_END = re.compile(r"^#{1,3} ")
PENDING = "(explorer pending)"
NO_CONTEXT = "(no explorer context)"


def sections(lines):
    """{step ID: (start, end)} line ranges of each step section, and the index where steps begin."""
    out, first, cur = {}, len(lines), None
    for i, line in enumerate(lines):
        m = STEP.match(line)
        if PHASE.match(line) or m:
            first = min(first, i)
        if cur is not None and SECTION_END.match(line):
            out[cur] = (out[cur][0], i)
            cur = None
        if m:
            cur = m.group(1)
            out[cur] = (i, len(lines))
    return out, first


def depends(lines, secs, sid):
    start, end = secs[sid]
    for line in lines[start + 1:end]:
        if line.startswith("- Depends on:"):
            return [d for d in re.findall(r"S\d+", line) if d != sid and d in secs]
    order = sorted(secs, key=lambda s: secs[s][0])
    i = order.index(sid)
    return [order[i - 1]] if i else []


def interfaces(lines, start, end):
    """The step's `- Interfaces:` bullet and its sub-bullets, or []."""
    out, inside = [], False
    for line in lines[start + 1:end]:
        if line.startswith("- Interfaces:"):
            inside = True
            out.append(line)
        elif inside and line.startswith((" ", "\t")) and line.strip():
            out.append(line)
        elif inside:
            break
    return out


def build(text, sid, plan_path):
    lines = text.splitlines()
    secs, first = sections(lines)
    if sid not in secs:
        return None
    start, end = secs[sid]
    head = "\n".join(lines[:first]).strip()
    step = "\n".join(lines[start:end]).strip()
    parts = [
        f"# Brief: {lines[start][4:].strip()}",
        f"Plan: `{plan_path}` (read-only for you; this brief is all of it you need)",
        "## Plan header\n\n" + head,
        "## Your step\n\n" + step,
    ]
    deps = []
    for d in depends(lines, secs, sid):
        ds, de = secs[d]
        iface = interfaces(lines, ds, de)
        deps.append(lines[ds][4:].strip() + ("\n" + "\n".join(iface) if iface else "\n- (no Interfaces: line)"))
    if deps:
        parts.append("## Steps this one depends on\n\n" + "\n\n".join(deps))
    parts.append("## Context\n\n" + PENDING)
    return "\n\n".join(parts) + "\n"


def fill(brief, context):
    """The brief with its pending line replaced by the explorer's block, or None if it has no pending line."""
    lines = brief.splitlines()
    if PENDING not in lines:
        return None
    ctx = context.strip("\n")
    if not re.search(r"^CONTEXT:", ctx, re.M):
        ctx = NO_CONTEXT
    i = lines.index(PENDING)
    return "\n".join(lines[:i] + ctx.splitlines() + lines[i + 1:]) + "\n"


def take(args, flag):
    """Remove `flag value` from args; return (value, ok)."""
    if flag not in args:
        return None, True
    i = args.index(flag)
    if i + 1 >= len(args):
        return None, False
    value = args[i + 1]
    del args[i:i + 2]
    return value, True


def write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    sys.stdout.buffer.write(f"BRIEF: {path}\n".encode("utf-8"))


def default_out(sid):
    r = subprocess.run(["git", "rev-parse", "--git-path", f"fa-cycle/{sid}-brief.md"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def main(argv):
    args = argv[1:]
    out, ok1 = take(args, "--out")
    ctx_src, ok2 = take(args, "--context")
    if not (ok1 and ok2) or len(args) != 2 or not re.fullmatch(r"S\d+", args[1]):
        print("usage: brief.py <plan file> S<n> [--context <file | ->] [--out <file>]", file=sys.stderr)
        return 2
    plan, sid = args
    if ctx_src is not None:
        return add_context(sid, ctx_src, out)
    try:
        with open(plan, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print(f"BRIEF: cannot read {plan}: {e.strerror}", file=sys.stderr)
        return 2
    brief = build(text, sid, plan)
    if brief is None:
        print(f"BRIEF: {sid} is not in {plan}", file=sys.stderr)
        return 2
    out = out or default_out(sid)
    if not out:
        print("BRIEF: not in a git repo; pass --out", file=sys.stderr)
        return 2
    write(out, brief)
    return 0


def add_context(sid, src, out):
    out = out or default_out(sid)
    if not out:
        print("BRIEF: not in a git repo; pass --out", file=sys.stderr)
        return 2
    try:
        if src == "-":
            context = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        else:
            with open(src, encoding="utf-8", errors="replace") as f:
                context = f.read()
        with open(out, encoding="utf-8") as f:
            brief = f.read()
    except OSError as e:
        print(f"BRIEF: cannot read {e.filename}: {e.strerror}", file=sys.stderr)
        return 2
    filled = fill(brief, context)
    if filled is None:
        print(f"BRIEF: {out} has no '{PENDING}' line (already filled?)", file=sys.stderr)
        return 2
    write(out, filled)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
