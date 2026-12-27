"""Run a plan with nobody watching: one fresh `claude -p` session per step (S20).

Usage (from the repo root): python3 headless.py <plan.md> [--timeout <seconds>]

Each session runs `/fa-cycle:run-plan <plan> --one-step`, which does one step
(or one phase review, or the cleanup) and stops. Instead of asking the user, run-plan writes
each question to the pause file `<plan-name>.pause.md` next to the plan; the
script then stops. Answer every question in that file (fill in its
`- Answer:` lines) and run the script again: the next session reads the
answers and resumes the step.

The script picks the next piece of work the way run-plan does (a `[~]` step,
else a finished phase that needs its review, else the first ready step, else
the plan's cleanup when `cleanup.py` says it is due) and loops until nothing
is ready. A session that ends without finishing its step
(a crash, a timeout or no progress) counts against that step; after 2 such
sessions the script marks the step `[!]`, commits the plan and decisions files
as `chore(plan): block S<n>`, puts the step's code aside with
`git stash push -u -m "fa-cycle: <plan-name> blocked S<n>"`, and goes on with
the steps that don't depend on it. The 3 fix rounds stay inside run-plan.

The pause file is added to `.git/info/exclude`, so git status, `git add -A`
and `git stash -u` never see it.

`claude` gets an explicit allowed-tools list (ALLOWED_TOOLS) and no
permission-bypass flag; the plugin's guard hooks stay on.

Exit codes: 0 no step ready, 3 paused for an answer, 1 a session or git
failed in a way the script can't recover from, 2 bad usage or no `claude`.
"""
import datetime
import os
import re
import shutil
import signal
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from shared import git, take  # noqa: E402
from brief import depends, sections  # noqa: E402
from cleanup import CLEANUP_LINE  # noqa: E402
from cleanup import state as cleanup_state  # noqa: E402
from commits import check_message  # noqa: E402
from phase import markers, phase_states, phases, side_files, skipped  # noqa: E402

SESSION_CAP = 2
PAUSED, ANSWERED = "pending", "answered"
# The tools run-plan and its agents use. AskUserQuestion is left out on
# purpose: in one-step mode questions go to the pause file.
ALLOWED_TOOLS = ("Read", "Edit", "Write", "Glob", "Grep", "Bash", "Agent",
                 "SendMessage", "ListAgents", "TaskStop", "Skill", "TodoWrite")
NOTE_DROP = re.compile(r"^\s+- (in flight:|last developer:|reviewed:)")


def emit(line):
    sys.stdout.buffer.write((line + "\n").encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def pause_path(plan):
    return side_files(plan)[1][:-len(".decisions.md")] + ".pause.md"


def pause_state(path):
    """None (no pause file), PAUSED (a question has no answer yet) or ANSWERED."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    questions = len(re.findall(r"^## Q\d+\.", text, re.M))
    answers = re.findall(r"^- Answer:(.*)$", text, re.M)
    if questions and len(answers) == questions and all(a.strip() for a in answers):
        return ANSWERED
    return PAUSED


def pause_step(path):
    """The first step a pause file's questions name, or None."""
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"^- Step:\s*(S\d+)\b", f.read(), re.M)
    except OSError:
        return None
    return m.group(1) if m else None


def next_target(text):
    """("step", S<n>), ("review", <phase>), ("cleanup", "plan") or None, in run-plan's order (2)."""
    lines = text.splitlines()
    secs, _ = sections(lines)
    marks = markers(lines)
    order = sorted(secs, key=lambda s: secs[s][0])
    for sid in order:
        if marks.get(sid) == "~":
            return ("step", sid)
    review = phase_states(text)[1]  # the same rule as `phase.py status` (2.0)
    if review:
        return ("review", review)
    skip = skipped(lines, secs, marks)
    for sid in order:
        if marks.get(sid) == " " and sid not in skip and all(
                marks.get(d) == "x" for d in depends(lines, secs, sid)):
            return ("step", sid)
    if cleanup_state(text)[1] == "due":  # run-plan 2.4: nothing ready, cleanup due
        return ("cleanup", "plan")
    return None


def finished(text, target):
    kind, ident = target
    lines = text.splitlines()
    if kind == "review":
        return any(n == ident and reviewed for n, _, _, _, reviewed in phases(lines))
    if kind == "cleanup":
        return any(line.startswith(CLEANUP_LINE) for line in lines)
    # A step is finished when it is [x] or [!], or gone (an approved split replaced it).
    return markers(lines).get(ident, "x") in ("x", "!")


def claude_command(claude, plan_rel):
    return [claude, "-p", f"/fa-cycle:run-plan {plan_rel} --one-step",
            "--allowedTools", ",".join(ALLOWED_TOOLS)]


STOP_WAIT = 10  # seconds to wait for a stopped session to exit


def stop_session(proc, wait=STOP_WAIT):
    """Stop the session and every process it started, then wait for it to exit.

    On Windows `claude` is a `.cmd` shim, so stopping only `proc` would leave
    the real session running; the whole process tree goes instead. The wait
    has a limit: if the session still hasn't exited, `proc` itself is killed
    once more and, if even that doesn't end it, the run goes on with a warning
    instead of hanging.
    """
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proc.wait(timeout=wait)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        proc.kill()
        proc.wait(timeout=wait)
    except (OSError, subprocess.TimeoutExpired):
        print(f"headless: session {proc.pid} did not exit after being stopped; "
              "going on without it", file=sys.stderr)


def run_session(cmd, root, timeout):
    """The session's exit code, or None if it timed out. Its output passes through.

    The session runs in its own process group, so a timeout (or Ctrl+C, which
    no longer reaches the group) stops all of it.
    """
    if os.name == "nt":
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        group = {"start_new_session": True}
    proc = subprocess.Popen(cmd, cwd=root, **group)
    try:
        return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_session(proc)
        return None
    except BaseException:
        stop_session(proc)
        raise


def ensure_excluded(root, pause):
    """Add the pause file to .git/info/exclude, once."""
    entry = "/" + paths.rel(pause, root)
    exclude = git("rev-parse", "--git-path", "info/exclude", cwd=root).strip()
    if not os.path.isabs(exclude):
        exclude = os.path.join(root, exclude)
    current = ""
    try:
        with open(exclude, encoding="utf-8") as f:
            current = f.read()
    except OSError:
        pass
    if entry in current.splitlines():
        return
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    with open(exclude, "a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if current and not current.endswith("\n") else "") + entry + "\n")


def stash_name(plan, sid):
    """The name of a blocked step's stash. Worktrees share one stash list, so it names the plan."""
    name = os.path.basename(side_files(plan)[1])[:-len(".decisions.md")]
    return f"fa-cycle: {name} blocked {sid}"


def block_text(text, sid, reason, today, plan):
    """The plan text with sid marked [!] and the blocked notes lines added."""
    lines = text.splitlines()
    secs, _ = sections(lines)
    start, end = secs[sid]
    head = re.sub(r"^### \[.\]", "### [!]", lines[start], count=1)
    body = [line for line in lines[start + 1:end] if not NOTE_DROP.match(line)]
    add = [f"  - blocked {today}: {reason}", f'  - stash: "{stash_name(plan, sid)}"']
    idx = next((i for i, line in enumerate(body) if line.startswith("- Notes:")), None)
    if idx is None:
        last = max((i for i, line in enumerate(body) if line.strip()), default=-1)
        body[last + 1:last + 1] = ["- Notes:"] + add
    else:
        j = idx + 1
        while j < len(body) and body[j].startswith((" ", "\t")) and body[j].strip():
            j += 1
        body[j:j] = add
    out = lines[:start] + [head] + body + lines[end:]
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def block_step(root, plan, sid, reason):
    """Mark sid [!], commit plan and decisions files, stash the step's code. An error text or None."""
    branch = git("branch", "--show-current", cwd=root).strip()
    if branch in ("main", "master"):
        return f"on {branch}; not committing the block of {sid}"
    with open(plan, encoding="utf-8") as f:
        text = f.read()
    message = f"chore(plan): block {sid}"
    problems = check_message(message, blocked=sid)  # the check run-plan 7 makes
    if problems:
        return f"bad block commit message for {sid}: {'; '.join(problems)}"
    with open(plan, "w", encoding="utf-8", newline="") as f:
        f.write(block_text(text, sid, reason, datetime.date.today().isoformat(), plan))
    files = [paths.rel(p, root) for p in side_files(plan) if os.path.isfile(p)]
    try:
        git("add", "--", *files, cwd=root)
        git("commit", "-m", message, "--", *files, cwd=root)
        if git("status", "--porcelain", cwd=root).strip():
            git("stash", "push", "-u", "-m", stash_name(plan, sid), cwd=root)
    except subprocess.CalledProcessError as e:
        return f"git failed while blocking {sid}: {(e.stderr or '').strip()}"
    return None


def label(target):
    if target[0] == "cleanup":
        return "cleanup"
    return target[1] if target[0] == "step" else f"phase {target[1]} review"


def run(plan, timeout=None):
    try:
        root = git("rev-parse", "--show-toplevel", cwd=os.path.dirname(os.path.abspath(plan))).strip()
    except (OSError, subprocess.CalledProcessError):
        emit(f"ERROR: {plan} is not inside a git repository")
        return 2
    claude = shutil.which("claude")
    if not claude:
        emit("ERROR: `claude` is not on PATH")
        return 2
    pause = pause_path(plan)
    ensure_excluded(root, pause)
    cmd = claude_command(claude, paths.rel(plan, root))
    failed = {}
    while True:
        state = pause_state(pause)
        if state == PAUSED:
            emit(f"PAUSED: answer the questions in {pause}, then run this script again")
            return 3
        with open(plan, encoding="utf-8") as f:
            text = f.read()
        target = None
        if state == ANSWERED:
            sid = pause_step(pause)
            if sid and markers(text.splitlines()).get(sid) in (" ", "~"):
                target = ("step", sid)
        target = target or next_target(text)
        if target is None:
            emit("DONE: no step is ready")
            return 0
        tries = failed.get(target, 0)
        emit(f"SESSION: {label(target)} (session {tries + 1}/{SESSION_CAP})")
        code = run_session(cmd, root, timeout)
        if pause_state(pause) == PAUSED:
            emit(f"PAUSED: answer the questions in {pause}, then run this script again")
            return 3
        with open(plan, encoding="utf-8") as f:
            if finished(f.read(), target):
                emit(f"FINISHED: {label(target)}")
                continue
        why = "timed out" if code is None else f"exit {code}" if code else "no progress"
        failed[target] = tries + 1
        emit(f"NO PROGRESS: {label(target)} ({why})")
        if failed[target] < SESSION_CAP:
            continue
        if target[0] in ("review", "cleanup"):
            emit(f"ERROR: {label(target)} did not finish in {SESSION_CAP} sessions")
            return 1
        err = block_step(root, plan, target[1], f"{SESSION_CAP} headless sessions did not finish the step")
        if err:
            emit(f"ERROR: {err}")
            return 1
        emit(f"BLOCKED: {target[1]} after {SESSION_CAP} sessions")


def main(argv):
    args = argv[1:]
    value, ok = take(args, "--timeout")
    if not ok or (value is not None and not value.isdigit()):
        emit("ERROR: --timeout needs a number of seconds")
        return 2
    timeout = int(value) if value is not None else None
    if len(args) != 1:
        emit(__doc__.strip().split("\n\n")[1])
        return 2
    plan = args[0]
    if not os.path.isfile(plan):
        emit(f"ERROR: cannot read {plan}")
        return 2
    return run(plan, timeout)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
