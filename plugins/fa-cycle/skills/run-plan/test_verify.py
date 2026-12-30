"""Tests for verify.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import shlex
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify  # noqa: E402

# The Python running these tests, for commands run through bash: a Mac has no
# `python`, and a python.org install on Windows has no `python3`.
PY = shlex.quote(sys.executable.replace("\\", "/"))

# A tiny lint and formatter, so the tests need nothing installed.
LINT = ("import sys\nbad=[f for f in sys.argv[1:] if any(l.rstrip('\\n')!=l.rstrip() "
        "for l in open(f))]\nprint('trailing whitespace:', *bad) if bad else None\nsys.exit(1 if bad else 0)\n")
FMT = ("import sys\nfor f in sys.argv[1:]:\n    t=''.join(l.rstrip()+'\\n' for l in open(f))\n"
       "    open(f,'w',newline='\\n').write(t)\n")


def sh(repo, *args):
    subprocess.run(args, cwd=repo, check=True, capture_output=True)


def make_repo(skill=None, plan_verify="exit 0"):
    d = tempfile.mkdtemp(prefix="fa-verify-")
    sh(d, "git", "init", "-q")
    sh(d, "git", "config", "user.email", "t@example.invalid")
    sh(d, "git", "config", "user.name", "t")
    sh(d, "git", "config", "core.autocrlf", "false")
    files = {"lint.py": LINT, "fmt.py": FMT, "clean.py": "x = 1  \n", "plan.md":
             f"# Plan\n\n- Status: In progress\n- Verify: `{plan_verify}`\n\n### [~] S1. Thing   \n"}
    if skill is not None:
        files[os.path.join(".claude", "skills", "verify", "SKILL.md")] = skill
    for name, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
        with open(os.path.join(d, name), "w", newline="\n") as f:
            f.write(text)
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", "init")
    return d


SKILL = """---
name: verify
description: Test, lint and format commands for this project.
---
- Test: `exit 0`
- Lint: `PY lint.py {files}`
- Format: `PY fmt.py {files}`
""".replace("PY ", PY + " ")


def write(repo, name, text):
    with open(os.path.join(repo, name), "w", newline="\n") as f:
        f.write(text)


def read(repo, name):
    with open(os.path.join(repo, name), newline="") as f:
        return f.read()


class Commands(unittest.TestCase):
    def test_project_skill_wins_over_plan(self):
        repo = make_repo(SKILL, plan_verify="exit 1")
        source, cmds = verify.commands(repo, os.path.join(repo, "plan.md"))
        self.assertEqual(source, ".claude/skills/verify/SKILL.md")
        self.assertEqual(cmds["Lint"], [PY + " lint.py {files}"])

    def test_falls_back_to_plan_verify(self):
        repo = make_repo(None, plan_verify="python3 -m pytest -q")
        self.assertEqual(verify.commands(repo, os.path.join(repo, "plan.md")),
                         ("plan Verify:", {"Test": ["python3 -m pytest -q"]}))

    def test_none(self):
        repo = make_repo(None)
        self.assertEqual(verify.commands(repo, None), (None, {}))
        self.assertEqual(verify.check(repo, None)[0], 2)


class Check(unittest.TestCase):
    def test_lint_fails_on_step_file_only(self):
        repo = make_repo(SKILL)
        plan = os.path.join(repo, "plan.md")
        code, report = verify.check(repo, plan)
        self.assertEqual(code, 0, report)  # no changes: lint skipped, clean.py's mistake not ours
        self.assertIn("SKIPPED", report)
        write(repo, "new.py", "y = 2   \n")
        code, report = verify.check(repo, plan)
        self.assertEqual(code, 1)
        self.assertIn("trailing whitespace: new.py", report)
        self.assertNotIn("clean.py", report)

    def test_test_failure_stops_before_lint(self):
        repo = make_repo(SKILL.replace("- Test: `exit 0`", "- Test: `echo boom; exit 4`"))
        write(repo, "new.py", "y = 2\n")
        code, report = verify.check(repo, os.path.join(repo, "plan.md"))
        self.assertEqual(code, 1)
        self.assertIn("exit 4", report)
        self.assertIn("boom", report)
        self.assertNotIn("- lint", report)

    def test_non_ascii_names_reach_lint_and_format(self):
        name = "src/\u00e9.py"
        for state in ("tracked", "untracked"):
            with self.subTest(state):
                repo = make_repo(SKILL)
                plan = os.path.join(repo, "plan.md")
                os.makedirs(os.path.join(repo, "src"))
                if state == "tracked":
                    write(repo, name, "y = 1\n")
                    sh(repo, "git", "add", "-A")
                    sh(repo, "git", "commit", "-qm", "add")
                write(repo, name, "y = 2   \n")
                self.assertEqual(verify.step_files(repo, plan), [name])
                code, report = verify.check(repo, plan)
                self.assertEqual(code, 1)
                self.assertIn("trailing whitespace:", report)  # lint opened the file
                code, report = verify.fix(repo, plan)
                self.assertEqual(code, 0, report)
                self.assertEqual(read(repo, name), "y = 2\n")
                self.assertEqual(verify.check(repo, plan)[0], 0)


class Fix(unittest.TestCase):
    def test_formats_step_files_and_then_check_passes(self):
        repo = make_repo(SKILL)
        plan = os.path.join(repo, "plan.md")
        write(repo, "new.py", "y = 2   \n")
        code, report = verify.fix(repo, plan)
        self.assertEqual(code, 0, report)
        self.assertEqual(read(repo, "new.py"), "y = 2\n")
        self.assertEqual(verify.check(repo, plan)[0], 0)

    def test_keeps_plan_and_reverts_files_outside_step(self):
        # A formatter that touches the whole repo, not only {files}.
        skill = SKILL.replace(PY + " fmt.py {files}", PY + " fmt.py clean.py plan.md new.py")
        repo = make_repo(skill)
        plan = os.path.join(repo, "plan.md")
        write(repo, "plan.md", read(repo, "plan.md") + "- Notes: run   \n")  # step's own note
        plan_before = read(repo, "plan.md")
        write(repo, "new.py", "y = 2   \n")
        code, report = verify.fix(repo, plan)
        self.assertEqual(code, 0, report)
        self.assertEqual(read(repo, "plan.md"), plan_before)
        self.assertEqual(read(repo, "clean.py"), "x = 1  \n")
        self.assertIn("REVERTED (outside the step, clean before): clean.py", report)
        self.assertIn("KEPT: plan.md", report)
        self.assertEqual(read(repo, "new.py"), "y = 2\n")

    def test_no_format_configured(self):
        repo = make_repo(None)
        self.assertEqual(verify.fix(repo, os.path.join(repo, "plan.md")),
                         (0, "VERIFY: plan Verify:\nFORMAT: none configured"))


class Cli(unittest.TestCase):
    def test_show_and_check(self):
        repo = make_repo(SKILL)
        script = os.path.join(HERE, "verify.py")
        p = subprocess.run([sys.executable, script, "plan.md", "show"], cwd=repo,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0)
        self.assertIn("- Format: `" + PY + " fmt.py {files}`", p.stdout)
        write(repo, "new.py", "y = 2   \n")
        p = subprocess.run([sys.executable, script, "plan.md", "check"], cwd=repo,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 1)
        self.assertIn("RESULT: FAIL", p.stdout)
        p = subprocess.run([sys.executable, script, "plan.md"], cwd=repo, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
