"""Tests for security_scope.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "security_scope.py")
sys.path.insert(0, HERE)
import security_scope  # noqa: E402

SLUG = 'import re\n\n\ndef slugify(text):\n    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")\n'
PLAN = "# Plan\n\n- Status: In progress\n- Verify: `exit 0`\n{extra}\n### [~] S1. Thing\n"


def sh(repo, *args):
    return subprocess.run(args, cwd=repo, check=True, capture_output=True, text=True).stdout


def write(repo, name, text):
    path = os.path.join(repo, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as f:
        f.write(text)


def make_repo(extra=""):
    d = tempfile.mkdtemp(prefix="fa-sec-")
    sh(d, "git", "init", "-q")
    sh(d, "git", "config", "user.email", "t@example.invalid")
    sh(d, "git", "config", "user.name", "t")
    sh(d, "git", "config", "core.autocrlf", "false")
    write(d, "plan.md", PLAN.format(extra=extra))
    write(d, "slug.py", SLUG)
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", "init")
    return d


def run(repo, *args):
    p = subprocess.run([sys.executable, SCRIPT, "plan.md", *args], cwd=repo, capture_output=True, text=True)
    return p.returncode, p.stdout


def snapshot(repo):
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(repo, ".git", "snap-index"))
    for cmd in (["git", "read-tree", "--empty"], ["git", "add", "-A"]):
        subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)
    return subprocess.run(["git", "write-tree"], cwd=repo, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


class SecurityScope(unittest.TestCase):
    def test_unrelated_step_skips(self):
        d = make_repo()
        write(d, "slug.py", SLUG + '\n\ndef unslug(slug):\n    return slug.replace("-", " ")\n')
        write(d, "test_slug.py", "import unittest\nfrom slug import unslug\n\n\nclass T(unittest.TestCase):\n"
              "    def test_it(self):\n        self.assertEqual(unslug('a-b'), 'a b')\n")
        write(d, "plan.md", PLAN.format(extra="") + "- token = 'abcdefghij' in the plan is ignored\n")
        code, out = run(d)
        self.assertEqual((code, out.strip()), (0, "SECURITY: skip"))

    def test_hardcoded_secret_in_new_file(self):
        d = make_repo()
        write(d, "client.py", 'import requests\n\nAPI_KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e"\n')
        code, out = run(d)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: secret: client.py:3", out)

    def test_secret_in_modified_file_reports_its_line(self):
        d = make_repo()
        write(d, "slug.py", SLUG + '\nDB_PASSWORD = "hunter2-prod"\n')
        code, out = run(d)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: secret: slug.py:7", out)

    def test_secret_patterns(self):
        for line in ['aws = "AKIAABCDEFGHIJKLMNOP"', "-----BEGIN RSA PRIVATE KEY-----",
                     'url = "postgres://admin:s3cret@db/prod"', "token: 'ghp_abcdefghijklmnopqrstuvwxyz0123'",
                     '"client_secret": "a8f7e6d5c4"']:
            with self.subTest(line=line):
                self.assertTrue(any(rx.search(line) for rx in security_scope.SECRET_RULES))
        for line in ['password = os.environ["DB_PASSWORD"]', 'token = get_token()', 'key = "short"']:
            with self.subTest(line=line):
                self.assertFalse(any(rx.search(line) for rx in security_scope.SECRET_RULES))

    def test_sinks_in_code_but_not_in_docs(self):
        d = make_repo()
        write(d, "users.py", 'def find(conn, n):\n    return conn.execute(f"SELECT * FROM users WHERE n=\'{n}\'")\n')
        write(d, "notes.md", "We call subprocess and eval( here.\n")
        code, out = run(d)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: sink: users.py:2", out)
        self.assertNotIn("notes.md", out)

    def test_risky_paths(self):
        d = make_repo()
        write(d, "app/auth/session.py", "x = 1\n")
        write(d, "requirements.txt", "requests==2.32.0\n")
        write(d, ".github/workflows/ci.yml", "on: push\n")
        code, out = run(d)
        self.assertEqual(code, 1)
        for want in ("auth-code: app/auth/session.py", "dependency: requirements.txt",
                     "deploy-config: .github/workflows/ci.yml"):
            self.assertIn("SECURITY: " + want, out)

    def test_plan_security_paths(self):
        d = make_repo(extra="- Security paths: `billing/**`\n")
        write(d, "billing/invoice.py", "x = 1\n")
        code, out = run(d)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: security-path: billing/invoice.py", out)

    def test_own_decisions_file_is_ignored(self):
        d = make_repo()
        write(d, "plan.decisions.md", '# Decisions\n\nAPI_KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e"\n')
        self.assertEqual(run(d), (0, "SECURITY: skip\n"))

    def test_other_plans_decisions_file_is_checked(self):
        d = make_repo(extra="- Security paths: `billing/**`\n")
        write(d, "other.decisions.md", '# Decisions\n\nAPI_KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e"\n')
        write(d, "billing/plan.decisions.md", "# Decisions\n")
        code, out = run(d)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: secret: other.decisions.md:3", out)
        self.assertIn("SECURITY: security-path: billing/plan.decisions.md", out)

    def test_decisions_files_in_fix_diff(self):
        d = make_repo()
        old = snapshot(d)
        write(d, "plan.decisions.md", 'KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e"\n')
        write(d, "other.decisions.md", 'KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e"\n')
        new = snapshot(d)
        code, out = run(d, old, new)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: secret: other.decisions.md:1", out)
        self.assertNotIn("plan.decisions.md", out)

    def test_fix_diff_between_trees(self):
        d = make_repo()
        write(d, "client.py", 'KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e"\n')
        old = snapshot(d)
        write(d, "client.py", 'import os\n\nKEY = os.environ["KEY"]\n')
        new = snapshot(d)
        self.assertEqual(run(d, old, new), (0, "SECURITY: skip\n"))
        write(d, "client.py", 'import os\n\nKEY = os.environ["KEY"]\nOTHER = "sk-live-0000aaaa1111bbbb2222"\n')
        newer = snapshot(d)
        code, out = run(d, new, newer)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: secret: client.py:4", out)

    def test_hits_are_capped(self):
        d = make_repo()
        write(d, "big.py", "".join(f'k{i} = "sk-live-{i:024d}"\n' for i in range(30)))
        code, out = run(d)
        self.assertEqual(code, 1)
        self.assertIn("SECURITY: ... and 10 more", out)


class UnusualNames(unittest.TestCase):
    NAMES = ("src/\u00e9\u4e2d.py", "my notes/a.py", "my notes/\u00e9 b.py")

    def run_utf8(self, repo, *args):
        p = subprocess.run([sys.executable, SCRIPT, "plan.md", *args], cwd=repo, capture_output=True,
                           env=dict(os.environ, PYTHONIOENCODING="ascii"))
        return p.returncode, p.stdout.decode("utf-8").splitlines()

    def test_new_and_modified_files(self):
        d = make_repo()
        for name in self.NAMES:
            with self.subTest(name=name):
                write(d, name, "import subprocess\n")
                self.assertEqual(self.run_utf8(d), (1, [f"SECURITY: sink: {name}:1 import subprocess"]))
                sh(d, "git", "add", "-N", ".")  # as run-plan does before a full review
                self.assertEqual(self.run_utf8(d), (1, [f"SECURITY: sink: {name}:1 import subprocess"]))
                write(d, name, "x = 1\n")
                sh(d, "git", "add", "-A")
                sh(d, "git", "commit", "-qm", "add")
                write(d, name, "x = 1\neval(x)\n")
                self.assertEqual(self.run_utf8(d), (1, [f"SECURITY: sink: {name}:2 eval(x)"]))
                sh(d, "git", "commit", "-qam", "modify")

    def test_between_two_trees(self):
        d = make_repo()
        for name in self.NAMES:
            with self.subTest(name=name):
                old = snapshot(d)
                write(d, name, "import subprocess\n")
                new = snapshot(d)
                self.assertEqual(self.run_utf8(d, old, new),
                                 (1, [f"SECURITY: sink: {name}:1 import subprocess"]))
                write(d, name, "import subprocess\neval(x)\n")
                self.assertEqual(self.run_utf8(d, new, snapshot(d)), (1, [f"SECURITY: sink: {name}:2 eval(x)"]))

    def test_path_rules_and_doc_files(self):
        d = make_repo()
        write(d, "my notes/auth.py", "x = 1\n")
        write(d, "docs/gu\u00eda.md", "call eval(x)\n")  # sinks don't count in docs
        sh(d, "git", "add", "-N", ".")
        self.assertEqual(self.run_utf8(d), (1, ["SECURITY: auth-code: my notes/auth.py"]))

    def test_diff_name(self):
        for text, name in (("b/a.py", "b/a.py"), ("b/a b.py\t", "b/a b.py"), ("/dev/null", "/dev/null"),
                           ('"b/\\303\\251 x.py"', "b/\u00e9 x.py"), ('"b/a\\"\\\\\\t.py"', 'b/a"\\\t.py'),
                           ('"b/\u00e9\\".py"', 'b/\u00e9".py')):
            with self.subTest(text=text):
                self.assertEqual(security_scope.diff_name(text), name)


if __name__ == "__main__":
    unittest.main()
