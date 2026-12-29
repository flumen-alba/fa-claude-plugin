"""Tests for light.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "light.py")
sys.path.insert(0, HERE)
from light import listed, start_reasons  # noqa: E402

FILES = "- Files: `README.md`, `docs/`, `src/tool.py`"
HEADER = "# Plan\n\n- Status: In progress\n- Costly paths: `lib/public/**`\n- Security paths: `src/parse/**`\n\n"


def plan(*bullets, size="- Size: light", files=FILES):
    body = [b for b in (size, "- Do it.", files, "- Accept when: done", *bullets) if b]
    return HEADER + "### [~] S1. One\n\n" + "\n".join(body) + "\n\n### [ ] S2. Two\n\n- Do more.\n"


def sh(repo, *args):
    return subprocess.run(args, cwd=repo, check=True, capture_output=True, text=True).stdout


def write(repo, path, text="x\n"):
    full = os.path.join(repo, *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


class StartTest(unittest.TestCase):
    def test_marked_step_is_light(self):
        self.assertEqual(start_reasons(plan(), "S1"), [])

    def test_no_mark(self):
        for size in ("", "- Size: small", "- Size: lighter", "  - Size: light"):
            with self.subTest(size=size):
                self.assertEqual(start_reasons(plan(size=size), "S1"), ["no `- Size: light` bullet"])

    def test_mark_of_another_step_does_not_count(self):
        self.assertIn("no `- Size: light` bullet", start_reasons(plan(), "S2"))

    def test_no_files(self):
        for files in ("", "- Files: README.md", "- Files:"):
            with self.subTest(files=files):
                self.assertEqual(start_reasons(plan(files=files), "S1"), ["no path in backticks under `Files:`"])

    def test_flagged_paths(self):
        for path, rule in (("package.json", "dependency"), ("db/migrations/1.py", "schema"),
                           (".claude/skills/verify/SKILL.md", "verify-commands"),
                           ("lib/public/x.py", "costly-path"), ("lib/public/", "costly-path"),
                           ("src/parse/x.py", "security-path"), ("src/auth/x.py", "auth-code"),
                           ("./docs/../package.json", "dependency")):
            with self.subTest(path=path):
                shown = "package.json" if ".." in path else path
                self.assertEqual(start_reasons(plan(files=f"- Files: `README.md`, `{path}`"), "S1"),
                                 [f"{rule}: {shown}"])

    def test_files_in_sub_bullets_are_checked(self):
        files = "- Files:\n  - `README.md`\n\n  - `package.json`"
        self.assertEqual(start_reasons(plan(files=files), "S1"), ["dependency: package.json"])

    def test_notes_that_rule_it_out(self):
        for note in ("light: left 2026-12-29: sink", "blocked 2026-12-29: unclear", "2026-12-29 blocked: tests"):
            with self.subTest(note=note):
                reasons = start_reasons(plan("- Notes:", "  - refiner: READY", f"  - {note}"), "S1")
                self.assertEqual(len(reasons), 1, reasons)
                self.assertIn("notes say", reasons[0])

    def test_other_notes_do_not(self):
        notes = ("- Notes:", "  - light: on 2026-12-29", "  - minor: a blocked call is not logged")
        self.assertEqual(start_reasons(plan(*notes), "S1"), [])

    def test_every_reason_is_given(self):
        text = plan("- Notes:", "  - blocked 2026-12-29: x", size="", files="- Files: `go.mod`")
        self.assertEqual(len(start_reasons(text, "S1")), 3)

    def test_unknown_step_is_never_light(self):
        self.assertTrue(start_reasons(plan(), "S9"))

    def test_listed_normalises(self):
        self.assertEqual(listed(["- Files: `./a.md`, `docs\\x.md`, `docs/`", "- Run: `b.md`"]),
                         ["a.md", "docs/x.md", "docs/"])


class ScriptTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="fa-light-")
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        sh(self.repo, "git", "init", "-q")
        sh(self.repo, "git", "config", "user.email", "t@example.com")
        sh(self.repo, "git", "config", "user.name", "t")
        sh(self.repo, "git", "config", "core.autocrlf", "false")
        write(self.repo, "plan.md", plan())
        write(self.repo, "README.md", "readme\n")
        write(self.repo, "src/tool.py", "x = 1\n")
        self.commit()

    def commit(self):
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-q", "-m", "c")

    def run_light(self, *args):
        r = subprocess.run([sys.executable, SCRIPT, *args], cwd=self.repo, capture_output=True,
                           text=True, encoding="utf-8")
        return r.returncode, r.stdout.splitlines(), r.stderr

    def assert_leaves(self, *lines):
        code, out, err = self.run_light("plan.md", "S1", "diff")
        self.assertEqual((code, out), (1, [f"LIGHT: leave: {x}" for x in lines]), err)

    def assert_stays(self):
        self.assertEqual(self.run_light("plan.md", "S1", "diff")[:2], (0, ["LIGHT: stay"]))

    def test_start_light(self):
        self.assertEqual(self.run_light("plan.md", "S1", "start"), (0, ["PATH: light"], ""))

    def test_start_full_without_the_mark(self):
        self.assertEqual(self.run_light("plan.md", "S2", "start")[:2], (1, [
            "PATH: full: no `- Size: light` bullet", "PATH: full: no path in backticks under `Files:`"]))

    def test_docs_only_diff_stays(self):
        write(self.repo, "README.md", "call subprocess.run here\n")
        write(self.repo, "docs/deep/guide.md")
        write(self.repo, "plan.md", plan("- Notes:", "  - light: on"))
        write(self.repo, "plan.decisions.md")
        self.assert_stays()

    def test_small_code_change_stays(self):
        write(self.repo, "src/tool.py", "x = 2\n")
        self.assert_stays()

    def test_names_with_spaces_and_accents_stay(self):
        write(self.repo, "docs/my guide.md")
        write(self.repo, "docs/gu\u00eda.md")
        self.assert_stays()

    def test_subprocess_call_leaves_once(self):
        write(self.repo, "src/tool.py", "import subprocess\nsubprocess.run(['ls'])\n")
        self.assert_leaves("sink: src/tool.py")

    def test_sink_in_a_file_with_an_unusual_name_leaves(self):
        write(self.repo, "plan.md", plan(files="- Files: `src/`"))
        self.commit()
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
        for path in ("src/\u00e9.py", "src/\u03b1\u4e2d.py", "src/my tool.py"):
            for encoding in (None, "cp1252", "ascii"):
                with self.subTest(path=path, encoding=encoding):
                    write(self.repo, path, "import subprocess\n")
                    r = subprocess.run([sys.executable, SCRIPT, "plan.md", "S1", "diff"], cwd=self.repo,
                                       env=dict(env, PYTHONIOENCODING=encoding) if encoding else env,
                                       capture_output=True)
                    self.assertEqual((r.returncode, r.stdout.decode("utf-8")),
                                     (1, f"LIGHT: leave: sink: {path}\n"), r.stderr)
                    os.remove(os.path.join(self.repo, *path.split("/")))

    def test_path_hit_on_a_name_with_a_space_leaves(self):
        write(self.repo, "docs/my notes/auth.md")
        self.assert_leaves("auth-code: docs/my notes/auth.md")

    def test_renamed_security_path_counts_under_its_old_name(self):
        write(self.repo, "src/parse/x.md", "one\ntwo\nthree\n")
        self.commit()
        os.makedirs(os.path.join(self.repo, "docs"))
        sh(self.repo, "git", "mv", "src/parse/x.md", "docs/x.md")
        self.assert_leaves("security-path: src/parse/x.md", "unlisted-file: src/parse/x.md")

    def test_secret_in_docs_leaves(self):
        write(self.repo, "README.md", 'password = "hunter2-prod"\n')
        self.assert_leaves("secret: README.md")

    def test_tripwire_rules_leave(self):
        for path, rule in (("docs/package.json", "dependency"), ("docs/schema.sql", "schema")):
            with self.subTest(path=path):
                write(self.repo, path)
                self.assert_leaves(f"{rule}: {path}")
                os.remove(os.path.join(self.repo, *path.split("/")))

    def test_verify_commands_leave(self):
        write(self.repo, ".claude/skills/verify/SKILL.md")
        self.assert_leaves("verify-commands: .claude/skills/verify/SKILL.md",
                           "unlisted-file: .claude/skills/verify/SKILL.md")

    def test_costly_path_leaves(self):
        write(self.repo, "lib/public/x.py")
        self.assert_leaves("costly-path: lib/public/x.py", "unlisted-file: lib/public/x.py")

    def test_security_path_rules_leave(self):
        write(self.repo, "docs/auth.md")
        write(self.repo, "src/parse/x.py")
        self.assert_leaves("auth-code: docs/auth.md", "security-path: src/parse/x.py",
                           "unlisted-file: src/parse/x.py")

    def test_unlisted_file_leaves(self):
        write(self.repo, "src/tool.py.bak")
        write(self.repo, "docs2/x.md")
        self.assert_leaves("unlisted-file: docs2/x.md", "unlisted-file: src/tool.py.bak")

    def test_deleted_and_renamed_files_count(self):
        write(self.repo, "lib/public/x.md", "one\ntwo\nthree\n")
        self.commit()
        os.makedirs(os.path.join(self.repo, "docs"))
        sh(self.repo, "git", "mv", "lib/public/x.md", "docs/x.md")
        self.assert_leaves("costly-path: lib/public/x.md", "unlisted-file: lib/public/x.md")

    def test_exit_2(self):
        for args in ((), ("plan.md", "S1"), ("plan.md", "S1", "stop"), ("plan.md", "1", "start"),
                     ("plan.md", "S9", "start"), ("plan.md", "S9", "diff"), ("none.md", "S1", "start")):
            with self.subTest(args=args):
                code, out, err = self.run_light(*args)
                self.assertEqual((code, out), (2, []))
                self.assertTrue(err.strip())
                self.assertNotIn("Traceback", err)

    def test_unreadable_bytes_and_failed_git_exit_2(self):
        with open(os.path.join(self.repo, "bad.md"), "wb") as f:
            f.write(b"\xff\xfe")
        bare = tempfile.mkdtemp(prefix="fa-light-")
        self.addCleanup(shutil.rmtree, bare, ignore_errors=True)
        sh(bare, "git", "init", "-q")  # no HEAD to compare with
        write(bare, "plan.md", plan())
        for repo, args in ((self.repo, ("bad.md", "S1", "start")), (bare, ("plan.md", "S1", "diff"))):
            with self.subTest(args=args):
                r = subprocess.run([sys.executable, SCRIPT, *args], cwd=repo, capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout), (2, ""))
                self.assertTrue(r.stderr.startswith("LIGHT: "), r.stderr)


if __name__ == "__main__":
    unittest.main()
