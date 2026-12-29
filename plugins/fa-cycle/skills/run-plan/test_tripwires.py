"""Tests for tripwires.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "tripwires.py")
sys.path.insert(0, HERE)
from tripwires import costly_globs, match  # noqa: E402

PLAN = "# Plan\n\n- Status: In progress\n- Costly paths: `src/api/**`, `schema/*.json`\n\n### [ ] S1. One\n"


def sh(repo, *args):
    return subprocess.run(args, cwd=repo, check=True, capture_output=True, text=True).stdout


def write(repo, path, text="x\n"):
    full = os.path.join(repo, *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", newline="\n") as f:
        f.write(text)


class GlobTest(unittest.TestCase):
    def test_costly_globs_parsed_and_unquoted(self):
        self.assertEqual(costly_globs(PLAN), ["src/api/**", "schema/*.json"])

    def test_no_costly_paths_line(self):
        self.assertEqual(costly_globs("# Plan\n\n- Status: Done\n"), [])

    def test_costly_paths_must_be_a_header_bullet(self):
        self.assertEqual(costly_globs("text - Costly paths: `a/**`\n"), [])

    def test_double_star_matches_any_depth(self):
        self.assertTrue(match("src/api/x.py", "src/api/**"))
        self.assertTrue(match("src/api/v1/deep/x.py", "src/api/**"))
        self.assertFalse(match("src/apix/x.py", "src/api/**"))
        self.assertTrue(match("a/b/c.proto", "**/*.proto"))


class TripwireTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="fa-tripwires-")
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        sh(self.repo, "git", "init", "-q")
        sh(self.repo, "git", "config", "user.email", "t@example.com")
        sh(self.repo, "git", "config", "user.name", "t")
        write(self.repo, "plan.md", PLAN)
        write(self.repo, "package.json", "{}\n")
        write(self.repo, "README.md", "readme\n")
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-q", "-m", "init")

    def run_tripwires(self):
        r = subprocess.run([sys.executable, SCRIPT, "plan.md"], cwd=self.repo,
                           capture_output=True, text=True)
        return r.returncode, r.stdout

    def assert_hit(self, path, rule):
        write(self.repo, path)
        code, out = self.run_tripwires()
        self.assertEqual(code, 1, out)
        self.assertEqual(out.strip().splitlines(), [f"TRIPWIRE: {rule}: {path}"])

    def test_clean_tree(self):
        code, out = self.run_tripwires()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), "TRIPWIRES: none")

    def test_untracked_lockfile_is_dependency(self):
        self.assert_hit("package-lock.json", "dependency")

    def test_modified_tracked_manifest_is_dependency(self):
        self.assert_hit("package.json", "dependency")

    def test_manifest_glob_in_subdir_is_dependency(self):
        self.assert_hit("src/App/App.csproj", "dependency")

    def test_migration_is_schema(self):
        self.assert_hit("db/migrations/0001.sql", "schema")

    def test_any_sql_is_schema(self):
        self.assert_hit("queries/report.sql", "schema")

    def test_costly_path(self):
        self.assert_hit("src/api/x.py", "costly-path")

    def test_costly_path_deep(self):
        self.assert_hit("src/api/v1/users.py", "costly-path")

    def test_second_costly_glob(self):
        self.assert_hit("schema/user.json", "costly-path")

    def test_verify_skill_is_verify_commands(self):
        self.assert_hit(".claude/skills/verify/SKILL.md", "verify-commands")

    def test_plan_and_decisions_log_are_ignored(self):
        write(self.repo, "plan.md", PLAN + "- Notes:\n  - a note\n")
        write(self.repo, "plan.decisions.md", "# Decisions\n")
        code, out = self.run_tripwires()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), "TRIPWIRES: none")

    def test_other_plans_decisions_file_is_checked(self):
        self.assert_hit("src/api/other.decisions.md", "costly-path")

    def test_only_own_decisions_file_is_ignored(self):
        write(self.repo, "plan.decisions.md", "# Decisions\n")
        self.assert_hit("src/api/plan.decisions.md", "costly-path")

    def test_ordinary_change_gives_no_hit(self):
        write(self.repo, "README.md", "changed\n")
        write(self.repo, "src/lib/util.py")
        code, out = self.run_tripwires()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.strip(), "TRIPWIRES: none")

    def test_gitignored_file_is_not_a_hit(self):
        write(self.repo, ".gitignore", "*.lock\n")
        sh(self.repo, "git", "add", ".gitignore")
        sh(self.repo, "git", "commit", "-q", "-m", "ignore")
        write(self.repo, "yarn.lock")
        code, out = self.run_tripwires()
        self.assertEqual(code, 0, out)

    def test_several_hits_all_listed(self):
        write(self.repo, "package-lock.json")
        write(self.repo, "db/migrations/0001.sql")
        write(self.repo, "src/api/x.py")
        write(self.repo, ".claude/skills/verify/SKILL.md")
        code, out = self.run_tripwires()
        self.assertEqual(code, 1, out)
        self.assertEqual(sorted(out.strip().splitlines()), sorted([
            "TRIPWIRE: dependency: package-lock.json",
            "TRIPWIRE: schema: db/migrations/0001.sql",
            "TRIPWIRE: costly-path: src/api/x.py",
            "TRIPWIRE: verify-commands: .claude/skills/verify/SKILL.md",
        ]))

    def test_plan_without_costly_paths(self):
        write(self.repo, "other.md", "# Plan\n\n- Status: In progress\n")
        sh(self.repo, "git", "add", "other.md")
        sh(self.repo, "git", "commit", "-q", "-m", "other plan")
        write(self.repo, "src/api/x.py")
        r = subprocess.run([sys.executable, SCRIPT, "other.md"], cwd=self.repo,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.strip(), "TRIPWIRES: none")

    def run_utf8(self):
        """The script's lines as UTF-8, with a stdout that could not print every name by default."""
        r = subprocess.run([sys.executable, SCRIPT, "plan.md"], cwd=self.repo, capture_output=True,
                           env=dict(os.environ, PYTHONIOENCODING="ascii"))
        return r.returncode, r.stdout.decode("utf-8").splitlines()

    def test_unusual_file_names_are_read_whole(self):
        for path in ("src/api/\u00e9\u4e2d.py", "src/api/my notes.py", "my notes/\u00e9 x.sql"):
            rule = "schema" if path.endswith(".sql") else "costly-path"
            for state in ("new", "modified"):
                with self.subTest(path=path, state=state):
                    write(self.repo, path, state + "\n")
                    self.assertEqual(self.run_utf8(), (1, [f"TRIPWIRE: {rule}: {path}"]))
                    sh(self.repo, "git", "add", "-A")
                    sh(self.repo, "git", "commit", "-q", "-m", state)

    def test_piece_of_a_name_with_a_space_is_no_hit(self):
        write(self.repo, "docs/my package.json")
        self.assertEqual(self.run_utf8(), (0, ["TRIPWIRES: none"]))


if __name__ == "__main__":
    unittest.main()
