"""Tests for headless.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan

The integration tests run the script against a fake `claude` on PATH: a
Python script that logs its arguments and does what a JSON list of actions
says (mark steps, commit, leave partial work, write or remove the pause file).
"""
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "headless.py")
sys.path.insert(0, HERE)
from headless import (ALLOWED_TOOLS, ANSWERED, PAUSED, block_text, claude_command,  # noqa: E402
                      ensure_excluded, finished, next_target, pause_state,
                      stash_name, stop_session)

PLAN = """# Plan

- Status: In progress
- Verify: `true`

## Phase 1 — Core

### [{m1}] S1. One

- Accept when: one.

### [{m2}] S2. Two

- Accept when: two.

### [{m3}] S3. Three

- Depends on: none
- Accept when: three.
"""

FAKE = r'''
import json, os, re, subprocess, sys
script, log = os.environ["FAKE_CLAUDE_SCRIPT"], os.environ["FAKE_CLAUDE_LOG"]
with open(script, encoding="utf-8") as f:
    actions = json.load(f)
act = actions.pop(0) if actions else {}
with open(script, "w", encoding="utf-8") as f:
    json.dump(actions, f)
plan = re.search(r"run-plan (\S+) --one-step", sys.argv[2]).group(1)
pause = plan[:-3] + ".pause.md"
seen = open(pause, encoding="utf-8").read() if os.path.exists(pause) else None
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "pause": seen}) + "\n")
if act.get("child"):
    # A child that outlives this process unless its whole tree is stopped;
    # it gets no pipes, so it can't keep the test's capture_output open.
    null = subprocess.DEVNULL
    kid = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                           stdin=null, stdout=null, stderr=null)
    with open(act["child"], "w") as f:
        f.write(str(kid.pid))
if act.get("sleep"):
    import time
    time.sleep(act["sleep"])
if act.get("mark"):
    text = open(plan, encoding="utf-8").read()
    for sid, m in act["mark"].items():
        text = re.sub(r"^### \[.\] %s\." % sid, "### [%s] %s." % (m, sid), text, flags=re.M)
    open(plan, "w", encoding="utf-8", newline="\n").write(text)
if act.get("review"):
    text = open(plan, encoding="utf-8").read()
    text = text.replace("## Phase 1 — Core\n", "## Phase 1 — Core\n\n- Phase review: fake\n", 1)
    open(plan, "w", encoding="utf-8", newline="\n").write(text)
if act.get("dirty"):
    open(act["dirty"], "w").write("partial work\n")
if act.get("remove_pause") and os.path.exists(pause):
    os.remove(pause)
if act.get("pause"):
    open(pause, "w", encoding="utf-8").write(act["pause"])
if act.get("commit"):
    subprocess.run(["git", "add", "-A"], check=True)
    subprocess.run(["git", "commit", "-qm", act["commit"]], check=True)
sys.exit(act.get("exit", 0))
'''

QUESTION = """# Questions for plan.md

## Q1. S1: which format?

- Step: S1
- Class: C1
- Question: Store dates as text or numbers?
- Options:
  - A: text — readable
  - B: numbers — compact
- Recommendation: A — readable
- Answer:{answer}
"""

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def plan(m1=" ", m2=" ", m3=" "):
    return PLAN.format(m1=m1, m2=m2, m3=m3)


def alive(pid):
    """Whether process `pid` still runs. os.kill(pid, 0) would stop it on Windows."""
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True, errors="replace").stdout
        return f'"{pid}"' in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def kill_pidfile(pidfile):
    """Test cleanup: stop the fake's child if a failed test left it running."""
    if not os.path.exists(pidfile):
        return
    with open(pidfile) as f:
        pid = int(f.read())
    if not alive(pid):
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    else:
        os.kill(pid, signal.SIGKILL)


class PauseStateTest(unittest.TestCase):
    def write(self, text):
        d = tempfile.mkdtemp(prefix="fa-headless-")
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "plan.pause.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_no_file(self):
        self.assertIsNone(pause_state(os.path.join(tempfile.gettempdir(), "no-such.pause.md")))

    def test_empty_answer_is_paused(self):
        self.assertEqual(pause_state(self.write(QUESTION.format(answer=""))), PAUSED)

    def test_filled_answer_is_answered(self):
        self.assertEqual(pause_state(self.write(QUESTION.format(answer=" A"))), ANSWERED)

    def test_one_of_two_answered_is_paused(self):
        text = QUESTION.format(answer=" A") + "\n" + QUESTION.format(answer="").split("\n", 2)[2]
        self.assertEqual(pause_state(self.write(text)), PAUSED)

    def test_other_level_two_heading_is_ignored(self):
        text = QUESTION.format(answer=" A") + "\n## Notes\n\nsome note\n"
        self.assertEqual(pause_state(self.write(text)), ANSWERED)

    def test_file_without_questions_is_paused(self):
        self.assertEqual(pause_state(self.write("something\n")), PAUSED)


class NextTargetTest(unittest.TestCase):
    def test_first_ready_step(self):
        self.assertEqual(next_target(plan()), ("step", "S1"))

    def test_in_progress_step_first(self):
        self.assertEqual(next_target(plan(m3="~")), ("step", "S3"))

    def test_finished_phase_review_before_next_step(self):
        self.assertEqual(next_target(plan("x", "x", "x")), ("review", "1"))

    def test_reviewed_and_done_is_none(self):
        text = plan("x", "x", "x").replace("## Phase 1 — Core\n", "## Phase 1 — Core\n\n- Phase review: done\n")
        self.assertIsNone(next_target(text))

    def test_cleanup_after_everything_else(self):
        text = plan("x", "x", "x").replace("## Phase 1 — Core\n", "## Phase 1 — Core\n\n- Phase review: done\n")
        text = text.replace("- Accept when: one.\n", "- Accept when: one.\n- Notes:\n  - minor: a small thing\n")
        self.assertEqual(next_target(text), ("cleanup", "plan"))
        self.assertFalse(finished(text, ("cleanup", "plan")))
        text += "\n## Cleanup\n\n- Cleanup: 2026-12-24 — 1 open, fixing none\n"
        self.assertIsNone(next_target(text))
        self.assertTrue(finished(text, ("cleanup", "plan")))

    def test_dependent_of_blocked_step_is_skipped(self):
        self.assertEqual(next_target(plan("!", " ", " ")), ("step", "S3"))

    def test_review_matches_phase_status(self):
        # headless.py and run-plan 2.0 (`phase.py status`) must pick the same phase.
        from phase import status
        for marks in [(" ", " ", " "), ("x", "x", "x"), ("!", " ", "x"), ("x", "!", " "), ("!", " ", " ")]:
            text = plan(*marks)
            review = status(text)[-1].split(": ", 1)[1]
            target = next_target(text)
            self.assertEqual(target[1] if target and target[0] == "review" else "none", review, marks)


class BlockTextTest(unittest.TestCase):
    def test_marks_step_and_adds_notes(self):
        text = plan().replace("- Accept when: one.\n",
                              "- Accept when: one.\n- Notes:\n  - refiner: READY\n"
                              "  - in flight: abc since 10:00\n  - reviewed: 123\n")
        out = block_text(text, "S1", "cap", "2026-12-24", "docs/plan.md")
        self.assertIn("### [!] S1. One", out)
        self.assertIn("  - refiner: READY\n  - blocked 2026-12-24: cap\n"
                      '  - stash: "fa-cycle: plan blocked S1"\n', out)
        self.assertNotIn("in flight", out)
        self.assertNotIn("reviewed: 123", out)
        self.assertIn("### [ ] S2. Two", out)

    def test_adds_notes_bullet_when_missing(self):
        out = block_text(plan(), "S2", "cap", "2026-12-24", "docs/plan.md")
        self.assertIn("- Accept when: two.\n- Notes:\n  - blocked 2026-12-24: cap\n", out)


class StashNameTest(unittest.TestCase):
    def test_names_the_plan_and_the_step(self):
        self.assertEqual(stash_name("docs/plans/0005-worktree-runs.md", "S3"),
                         "fa-cycle: 0005-worktree-runs blocked S3")
        self.assertEqual(stash_name("v1.2-export.md", "S10"), "fa-cycle: v1.2-export blocked S10")

    def test_skill_uses_the_same_name(self):
        with open(os.path.join(HERE, "SKILL.md"), encoding="utf-8") as f:
            skill = f.read()
        name = stash_name("docs/<plan-name>.md", "S<n>")
        self.assertEqual(name, "fa-cycle: <plan-name> blocked S<n>")
        self.assertIn(f'`stash: "{name}"`', skill)
        self.assertIn(f'`git stash push -u -m "{name}"`', skill)
        self.assertNotIn("fa-cycle: blocked S<n>", skill)


class CommandTest(unittest.TestCase):
    def test_explicit_allowed_tools_and_no_bypass(self):
        cmd = claude_command("claude", "docs/plan.md")
        self.assertEqual(cmd[:3], ["claude", "-p", "/fa-cycle:run-plan docs/plan.md --one-step"])
        i = cmd.index("--allowedTools")
        tools = cmd[i + 1].split(",")
        self.assertEqual(tools, list(ALLOWED_TOOLS))
        self.assertIn("Bash", tools)
        self.assertNotIn("AskUserQuestion", tools)
        joined = " ".join(cmd)
        for bad in ("--dangerously-skip-permissions", "--allow-dangerously-skip-permissions",
                    "bypassPermissions", "--permission-mode"):
            self.assertNotIn(bad, joined)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          env=dict(os.environ, **GIT_ENV)).stdout


class ExcludeTest(unittest.TestCase):
    def test_entry_on_its_own_line_and_added_once(self):
        d = os.path.realpath(tempfile.mkdtemp(prefix="fa-headless-"))
        self.addCleanup(shutil.rmtree, d, True)
        git(d, "init", "-q")
        exclude = os.path.join(d, ".git", "info", "exclude")
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        with open(exclude, "w", encoding="utf-8", newline="\n") as f:
            f.write("*.log")  # no trailing newline
        pause = os.path.join(d, "docs", "plan.pause.md")
        ensure_excluded(d, pause)
        ensure_excluded(d, pause)
        with open(exclude, encoding="utf-8") as f:
            self.assertEqual(f.read(), "*.log\n/docs/plan.pause.md\n")


class HeadlessRunTest(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="fa-headless-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        self.repo = os.path.join(self.d, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q")
        self.bin = os.path.join(self.d, "bin")
        os.makedirs(self.bin)
        fake = os.path.join(self.bin, "fake_claude.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(FAKE)
        if os.name == "nt":
            with open(os.path.join(self.bin, "claude.cmd"), "w") as f:
                f.write(f'@"{sys.executable}" "{fake}" %*\r\n')
        else:
            launcher = os.path.join(self.bin, "claude")
            with open(launcher, "w") as f:
                f.write(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n')
            os.chmod(launcher, os.stat(launcher).st_mode | stat.S_IXUSR)
        self.script = os.path.join(self.d, "actions.json")
        self.log = os.path.join(self.d, "log.jsonl")

    def start(self, text):
        os.makedirs(os.path.join(self.repo, "docs"))
        self.plan = os.path.join(self.repo, "docs", "plan.md")
        with open(self.plan, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "init")
        git(self.repo, "checkout", "-qb", "work")

    def run_script(self, actions, *extra):
        with open(self.script, "w", encoding="utf-8") as f:
            json.dump(actions, f)
        env = dict(os.environ, **GIT_ENV, FAKE_CLAUDE_SCRIPT=self.script, FAKE_CLAUDE_LOG=self.log,
                   PATH=self.bin + os.pathsep + os.environ.get("PATH", ""))
        return subprocess.run([sys.executable, SCRIPT, "docs/plan.md", *extra], cwd=self.repo, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def read_plan(self):
        with open(self.plan, encoding="utf-8") as f:
            return f.read()

    def test_session_cap_blocks_step_and_runs_independent_step(self):
        self.start(plan())
        p = self.run_script([
            {"mark": {"S1": "~"}, "dirty": "partial.txt", "exit": 1},  # crash mid-step
            {},  # no progress
            {"mark": {"S3": "x"}, "commit": "feat: three (S3)"},
            {"review": True, "commit": "docs(plan): phase 1 review"},
        ])
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), 4)
        text = self.read_plan()
        self.assertIn("### [!] S1. One", text)
        self.assertIn("- blocked ", text)
        self.assertIn('- stash: "fa-cycle: plan blocked S1"', text)
        self.assertIn("### [ ] S2. Two", text)  # depends on S1: skipped
        self.assertIn("### [x] S3. Three", text)
        subjects = git(self.repo, "log", "--format=%s").splitlines()
        self.assertEqual(subjects[:3], ["docs(plan): phase 1 review", "feat: three (S3)",
                                        "chore(plan): block S1"])
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertIn("fa-cycle: plan blocked S1", git(self.repo, "stash", "list"))
        self.assertIn("BLOCKED: S1 after 2 sessions", p.stdout)

    def test_pause_then_resume_after_answer(self):
        self.start(plan(m2="x", m3="x").replace("### [x] S2", "### [ ] S2"))
        p = self.run_script([
            {"mark": {"S1": "~"}, "pause": QUESTION.format(answer="")},
            {"remove_pause": True, "mark": {"S1": "x"}, "commit": "feat: one (S1)"},
        ])
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("PAUSED:", p.stdout)
        self.assertEqual(len(self.calls()), 1)
        # The pause file is ignored by git: it never shows up as a change.
        self.assertNotIn("pause", git(self.repo, "status", "--porcelain", "--untracked-files=all"))

        # A rerun with the question still unanswered starts no session.
        p = self.run_script([])
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), 1)

        pause = os.path.join(self.repo, "docs", "plan.pause.md")
        with open(pause, "w", encoding="utf-8") as f:
            f.write(QUESTION.format(answer=" A"))
        p = self.run_script([
            {"remove_pause": True, "mark": {"S1": "x"}, "commit": "feat: one (S1)"},
            {"mark": {"S2": "x"}, "commit": "feat: two (S2)"},
            {},  # phase review never written
        ])
        calls = self.calls()
        self.assertIn("- Answer: A", calls[1]["pause"])  # the resuming session saw the answer
        text = self.read_plan()
        self.assertIn("### [x] S1. One", text)
        self.assertIn("### [x] S2. Two", text)
        self.assertFalse(os.path.exists(pause))
        self.assertNotIn("plan.pause.md", git(self.repo, "log", "--name-only", "--format="))
        # Phase 1 is now finished, so the next session is its review; the fake
        # never writes it, and the script stops after 2 sessions.
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("phase 1 review did not finish", p.stdout)

    def test_resume_targets_the_step_the_pause_file_names(self):
        # S3 is still [ ] (paused before it started, e.g. on a refiner split);
        # S1 would come first without the pause file.
        self.start(plan())
        pause = os.path.join(self.repo, "docs", "plan.pause.md")
        with open(pause, "w", encoding="utf-8") as f:
            f.write(QUESTION.format(answer=" A").replace("S1", "S3"))
        p = self.run_script([
            {"remove_pause": True, "mark": {"S3": "x"}, "commit": "feat: three (S3)"},
            {"mark": {"S1": "x", "S2": "x"}, "commit": "feat: one and two (S2)"},
            {"review": True, "commit": "docs(plan): phase 1 review"},
        ])
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(p.stdout.splitlines()[0], "SESSION: S3 (session 1/2)")
        self.assertIn("- Step: S3", self.calls()[0]["pause"])
        self.assertIn("### [x] S3. Three", self.read_plan())

    def test_timeout_counts_as_failed_session(self):
        self.start(plan())
        p = self.run_script([
            {"sleep": 4}, {"sleep": 4},
            {"mark": {"S3": "x"}, "commit": "feat: three (S3)"},
            {"review": True, "commit": "docs(plan): phase 1 review"},
        ], "--timeout", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(p.stdout.count("NO PROGRESS: S1 (timed out)"), 2, p.stdout)
        self.assertIn("BLOCKED: S1 after 2 sessions", p.stdout)
        self.assertIn("### [!] S1. One", self.read_plan())

    def test_timeout_stops_the_session_children(self):
        self.start(plan())
        pidfile = os.path.join(self.d, "child.pid")
        self.addCleanup(kill_pidfile, pidfile)
        p = self.run_script([
            {"child": pidfile, "sleep": 30},
            {"mark": {"S1": "x", "S2": "x", "S3": "x"}, "commit": "feat: all (S2)"},
            {"review": True, "commit": "docs(plan): phase 1 review"},
        ], "--timeout", "15")  # enough to write child.pid on a busy computer
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(p.stdout.count("NO PROGRESS: S1 (timed out)"), 1, p.stdout)
        self.assertIn("SESSION: S1 (session 2/2)", p.stdout)
        self.assertIn("FINISHED: S1", p.stdout)
        with open(pidfile) as f:
            pid = int(f.read())
        deadline = time.monotonic() + 5
        while alive(pid) and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertFalse(alive(pid), f"child {pid} still runs after the timeout")

    def test_bad_timeout_is_usage_error(self):
        self.start(plan())
        for extra in (("--timeout",), ("--timeout", "soon")):
            p = self.run_script([], *extra)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertIn("--timeout needs a number of seconds", p.stdout)
        self.assertEqual(self.calls(), [])

    def test_no_step_ready(self):
        self.start(plan("!", " ", "x").replace("## Phase 1 — Core\n",
                                               "## Phase 1 — Core\n\n- Phase review: done\n"))
        p = self.run_script([])
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("DONE: no step is ready", p.stdout)
        self.assertEqual(self.calls(), [])

    def test_claude_gets_allowed_tools_and_no_bypass(self):
        self.start(plan("x", "x", " "))
        self.run_script([{"mark": {"S3": "x"}, "commit": "feat: three (S3)"}, {}, {}])
        argv = self.calls()[0]["argv"]
        self.assertEqual(argv[0], "-p")
        self.assertEqual(argv[1], "/fa-cycle:run-plan docs/plan.md --one-step")
        self.assertEqual(argv[argv.index("--allowedTools") + 1], ",".join(ALLOWED_TOOLS))
        self.assertFalse([a for a in argv if "skip-permissions" in a or "bypass" in a.lower()])



class StopSessionTest(unittest.TestCase):
    """stop_session never hangs on a session that won't exit (cleanup of 0003)."""

    class Stuck:
        pid = 999999999  # no such process: the tree kill finds nothing

        def __init__(self, exits_on_kill):
            self.exits_on_kill = exits_on_kill
            self.killed = False
            self.waits = []

        def wait(self, timeout=None):
            self.waits.append(timeout)
            if self.killed and self.exits_on_kill:
                return -9
            raise subprocess.TimeoutExpired("claude", timeout)

        def kill(self):
            self.killed = True

    def test_kills_again_when_the_first_stop_does_not_end_it(self):
        proc = self.Stuck(exits_on_kill=True)
        stop_session(proc, wait=0.01)
        self.assertTrue(proc.killed)
        self.assertEqual(proc.waits, [0.01, 0.01])

    def test_goes_on_with_a_warning_when_nothing_ends_it(self):
        import contextlib
        import io
        proc = self.Stuck(exits_on_kill=False)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            stop_session(proc, wait=0.01)
        self.assertEqual(proc.waits, [0.01, 0.01])
        self.assertIn("did not exit after being stopped", err.getvalue())

    def test_every_wait_has_a_limit(self):
        proc = self.Stuck(exits_on_kill=True)
        stop_session(proc, wait=0.01)
        self.assertNotIn(None, proc.waits)

if __name__ == "__main__":
    unittest.main()
