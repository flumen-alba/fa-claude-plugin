"""Project verify commands for run-plan (O5, K4, K10).

Usage (from the repo root):
  python3 verify.py <plan.md> show    print where the commands come from, and the commands
  python3 verify.py <plan.md> check   run the test and lint commands
  python3 verify.py <plan.md> fix     run the format commands on the step's changes

Where the commands come from: the project's `.claude/skills/verify/SKILL.md`
(lines "- Test: `cmd`", "- Lint: `cmd`", "- Format: `cmd`") if it exists,
else the plan header's "- Verify: `cmd`" line as the only test command.

`{files}` in a command is replaced by the step's changed files (quoted, the
plan and decisions files left out); a command with `{files}` is skipped when
there are none. Commands run through bash from the repo root.

`fix` keeps formatting inside the step: it saves the plan and decisions files
first and puts them back afterwards, and it reverts tracked files that were
clean before and that the formatter changed. Those files had no uncommitted
work (run-plan's preflight makes sure every uncommitted change is the step's),
so reverting them loses nothing.

Exit codes: 0 pass, 1 a command failed, 2 no commands found or bad usage.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys

import paths  # same folder: on sys.path when run or imported by the hooks

SKILL = os.path.join(".claude", "skills", "verify", "SKILL.md")
LINE = re.compile(r"^- (Test|Lint|Format):\s*`([^`]+)`", re.MULTILINE)
PLAN_VERIFY = re.compile(r"^- Verify:\s*`([^`]+)`", re.MULTILINE)
TAIL = 60


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def repo_root(start):
    out = git(start, "rev-parse", "--show-toplevel").strip()
    return out or os.path.abspath(start)


def commands(root, plan):
    """(source, {"Test": [...], "Lint": [...], "Format": [...]}); empty dict if none."""
    skill = os.path.join(root, SKILL)
    if os.path.isfile(skill):
        with open(skill, encoding="utf-8") as f:
            text = f.read()
        found = {}
        for kind, cmd in LINE.findall(text):
            found.setdefault(kind, []).append(cmd.strip())
        return SKILL.replace("\\", "/"), found
    if plan:
        try:
            with open(plan, encoding="utf-8") as f:
                m = PLAN_VERIFY.search(f.read(8000))
        except OSError:
            m = None
        if m:
            return "plan Verify:", {"Test": [m.group(1).strip()]}
    return None, {}


def side_files(plan):
    """The plan and its decisions file, which commands must leave alone."""
    if not plan:
        return []
    base = plan[:-3] if plan.endswith(".md") else plan
    return [os.path.abspath(plan), os.path.abspath(base + ".decisions.md")]


def changed(root):
    """Uncommitted changes: (tracked modified/added, untracked), relative paths."""
    tracked = set(git(root, "diff", "--name-only", "--diff-filter=d", "HEAD").split("\n"))
    untracked = set(git(root, "ls-files", "--others", "--exclude-standard").split("\n"))
    return {p for p in tracked if p}, {p for p in untracked if p}


def step_files(root, plan):
    tracked, untracked = changed(root)
    skip = {paths.key(p) for p in side_files(plan)}
    return sorted(p for p in tracked | untracked
                  if paths.key(os.path.join(root, p)) not in skip)


def expand(cmd, files):
    if "{files}" not in cmd:
        return cmd
    if not files:
        return None
    return cmd.replace("{files}", " ".join(shlex.quote(f) for f in files))


def run(cmd, root, timeout=None):
    bash = shutil.which("bash") or "bash"
    try:
        p = subprocess.run([bash, "-c", cmd], cwd=root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, f"timed out after {timeout} s"
    lines = (p.stdout + p.stderr).splitlines()
    return p.returncode, "\n".join(lines[-TAIL:])


def check(root, plan, timeout=None):
    """(exit code, report text). Runs Test then Lint commands; stops at the first failure."""
    source, cmds = commands(root, plan)
    if not cmds.get("Test") and not cmds.get("Lint"):
        return 2, "VERIFY: no commands (no .claude/skills/verify/SKILL.md with Test: or Lint:, and no plan Verify: line)"
    out = [f"VERIFY: {source}"]
    files = step_files(root, plan)
    for kind in ("Test", "Lint"):
        for raw in cmds.get(kind, []):
            cmd = expand(raw, files)
            if cmd is None:
                out.append(f"- {kind.lower()} `{raw}` → SKIPPED (no changed files)")
                continue
            code, tail = run(cmd, root, timeout)
            if code:
                out += [f"- {kind.lower()} `{cmd}` → FAIL (exit {code})", tail, "RESULT: FAIL"]
                return 1, "\n".join(out)
            out.append(f"- {kind.lower()} `{cmd}` → PASS")
    out.append("RESULT: PASS")
    return 0, "\n".join(out)


def fix(root, plan, timeout=None):
    """(exit code, report text). Runs Format commands, keeping their changes inside the step."""
    source, cmds = commands(root, plan)
    out = [f"VERIFY: {source or 'none'}"]
    if not cmds.get("Format"):
        out.append("FORMAT: none configured")
        return 0, "\n".join(out)
    saved = {}
    for p in side_files(plan):
        if os.path.isfile(p):
            with open(p, "rb") as f:
                saved[p] = f.read()
    before_tracked, _ = changed(root)
    files = step_files(root, plan)
    code = 0
    for raw in cmds["Format"]:
        cmd = expand(raw, files)
        if cmd is None:
            out.append(f"- format `{raw}` → SKIPPED (no changed files)")
            continue
        rc, tail = run(cmd, root, timeout)
        if rc:
            out += [f"- format `{cmd}` → FAIL (exit {rc})", tail]
            code = 1
            break
        out.append(f"- format `{cmd}` → PASS")
    for p, data in saved.items():
        with open(p, "rb") as f:
            if f.read() != data:
                with open(p, "wb") as w:
                    w.write(data)
                out.append(f"KEPT: {os.path.relpath(p, root)} (the formatter changed it; put back)")
    after_tracked, _ = changed(root)
    outside = sorted(after_tracked - before_tracked)
    if outside:
        git(root, "checkout", "--", *outside)
        out.append("REVERTED (outside the step, clean before): " + ", ".join(outside))
    out.append("RESULT: " + ("FAIL" if code else "PASS"))
    return code, "\n".join(out)


def main(argv):
    if len(argv) != 3 or argv[2] not in {"show", "check", "fix"}:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    plan = os.path.abspath(argv[1])
    root = repo_root(os.getcwd())
    if argv[2] == "show":
        source, cmds = commands(root, plan)
        if not cmds:
            print("VERIFY: none")
            return 2
        print(f"VERIFY: {source}")
        for kind in ("Test", "Lint", "Format"):
            for cmd in cmds.get(kind, []):
                print(f"- {kind}: `{cmd}`")
        return 0
    code, text = (check if argv[2] == "check" else fix)(root, plan)
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
