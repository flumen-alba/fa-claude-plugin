"""Decide whether a plan step may take, and keep, the light path.

Usage (run from the repo root):
  python3 light.py <plan.md> S<n> start   may the step start on the light path?
  python3 light.py <plan.md> S<n> diff    may it stay there, given its uncommitted changes?

start prints `PATH: light` and exits 0, or prints one `PATH: full: <reason>`
line per reason and exits 1. A step gets the full path when it has no
`- Size: light` bullet, names no path in backticks under `Files:`, lists a path
that a tripwire or security path rule flags, or has a `light: left` or
`blocked` line in its notes.

diff prints `LIGHT: stay` and exits 0, or prints one `LIGHT: leave: <rule>:
<path>` line per hit and exits 1. Hits are those of tripwires.py and
security_scope.py, plus `unlisted-file` for a changed file that is neither
under the step's `Files:` nor in a folder listed there with a trailing `/`. The
plan and its own decisions file are ignored.

Exit 2, with a message on stderr: bad usage, an unknown step, an unreadable
plan, or a failed git call.
"""
import posixpath
import re
import subprocess
import sys

import paths  # same folder
import security_scope  # same folder
import tripwires  # same folder
from brief import sections  # same folder
from phase import side_files  # same folder

LIGHT = re.compile(r"^- Size:\s*light\s*$")
# A notes line that rules the light path out, with or without a date before it.
LEFT = re.compile(r"^\s*(?:- )?(?:Notes:\s*)?(?:\d{4}-\d\d-\d\d:?\s+)?(light: left\b.*|blocked\b.*)", re.I)


def step_lines(plan_text, sid):
    """The lines of the step's section, or None if the plan has no such step."""
    lines = plan_text.splitlines()
    secs, _ = sections(lines)
    if sid not in secs:
        return None
    start, end = secs[sid]
    return lines[start:end]


def bullet(lines, key):
    """The `- <key>:` bullet's line and everything under it, up to the next top-level bullet."""
    out, inside = [], False
    for line in lines:
        if line.startswith("- "):
            inside = line.startswith(f"- {key}:")
        if inside:
            out.append(line)
    return out


def listed(lines):
    """The paths in backticks under `Files:`, normalised; a folder keeps its trailing `/`."""
    out = []
    for raw in re.findall(r"`([^`]+)`", "\n".join(bullet(lines, "Files"))):
        raw = raw.strip().replace("\\", "/")
        if raw:
            path = posixpath.normpath(raw) + ("/" if raw.endswith("/") else "")
            if path not in out:
                out.append(path)
    return out


def start_reasons(plan_text, sid):
    """Why the step must take the full path; empty when it may be light."""
    lines = step_lines(plan_text, sid)
    if lines is None:
        return [f"{sid} is not in the plan"]
    reasons = []
    if not any(LIGHT.match(line) for line in lines):
        reasons.append("no `- Size: light` bullet")
    files = listed(lines)
    if not files:
        reasons.append("no path in backticks under `Files:`")
    costly = tripwires.costly_globs(plan_text)
    extra = security_scope.security_globs(plan_text)
    for path in files:
        rules = (tripwires.path_rule(path, costly), security_scope.path_rule(path, extra))
        reasons += [f"{rule}: {path}" for rule in dict.fromkeys(rules) if rule]
    for line in bullet(lines, "Notes"):
        m = LEFT.match(line)
        if m:
            reasons.append(f"notes say `{m.group(1).strip()}`")
    return reasons


def leave_hits(plan, plan_text, sid):
    """[(rule, path)] for everything in the uncommitted changes that ends the light path."""
    own = {paths.rel(p) for p in side_files(plan)}
    files = [f for f in tripwires.changed_files(renames=False) if f not in own]
    allowed = listed(step_lines(plan_text, sid))
    folders = tuple(p for p in allowed if p.endswith("/"))
    hits = tripwires.hits(plan, files)
    for rule, where, _ in security_scope.scan(plan, renames=False):
        # hits on added lines say `path:line`, path hits only the path
        hits.append((rule, where.rsplit(":", 1)[0] if rule in ("secret", "sink") else where))
    hits += [("unlisted-file", f) for f in files if f not in allowed and not f.startswith(folders)]
    return list(dict.fromkeys(hits))


def main(argv):
    args = argv[1:]
    if len(args) != 3 or not re.fullmatch(r"S\d+", args[1]) or args[2] not in ("start", "diff"):
        print("usage: light.py <plan file> S<n> start|diff", file=sys.stderr)
        return 2
    plan, sid, mode = args
    try:
        with open(plan, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        print(f"LIGHT: cannot read {plan}: {getattr(e, 'strerror', None) or e}", file=sys.stderr)
        return 2
    if step_lines(text, sid) is None:
        print(f"LIGHT: {sid} is not in {plan}", file=sys.stderr)
        return 2
    if mode == "start":
        out, ok = [f"PATH: full: {r}" for r in start_reasons(text, sid)], "PATH: light"
    else:
        try:
            hits = leave_hits(plan, text, sid)
        except subprocess.CalledProcessError as e:
            print(f"LIGHT: git failed: {(e.stderr or '').strip()}", file=sys.stderr)
            return 2
        out, ok = [f"LIGHT: leave: {rule}: {path}" for rule, path in hits], "LIGHT: stay"
    sys.stdout.buffer.write(("\n".join(out or [ok]) + "\n").encode("utf-8"))
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
