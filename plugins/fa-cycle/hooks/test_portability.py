"""Checks that fa-cycle keeps working on macOS, Linux and Windows (see the
README's "Platform support"). Run: python3 -m unittest discover -s plugins/fa-cycle/hooks"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PLUGIN))
PY_SH = os.path.join(HERE, "py.sh")
LAUNCH = 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh" '
# A bare `python` command (python and then a flag, a script or a quoted path):
# macOS has only python3 (and python.org Windows installs only python, so hooks
# go through py.sh instead). Text that only names `python` is fine.
BARE_PYTHON = re.compile(r"(^|[^\w./-])python +(-|\"|'|<|[\w./${}-]+\.py\b)", re.M)


def hook_commands():
    """(where, command) for every hook command in hooks.json and skill frontmatter."""
    with open(os.path.join(HERE, "hooks.json"), encoding="utf-8") as f:
        for event, groups in json.load(f)["hooks"].items():
            for group in groups:
                for hook in group["hooks"]:
                    yield f"hooks.json {event}", hook["command"]
    skills = os.path.join(PLUGIN, "skills")
    for name in sorted(os.listdir(skills)):
        path = os.path.join(skills, name, "SKILL.md")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            front = f.read().split("\n---", 1)[0]
        for m in re.finditer(r"^\s*command:\s*'(.*)'\s*$", front, re.M):
            yield f"{name}/SKILL.md", m.group(1)


def text_files():
    """The plugin's docs, prompts and scripts, plus the repo README (not py.sh, which picks the Python)."""
    for root, dirs, files in os.walk(PLUGIN):
        dirs[:] = [d for d in dirs if d not in {"results", "__pycache__"}]
        for name in files:
            if name.endswith((".md", ".sh", ".yaml", ".json")) and name != "py.sh":
                yield os.path.join(root, name)
    readme = os.path.join(REPO, "README.md")
    if os.path.isfile(readme):
        yield readme


class HookCommands(unittest.TestCase):
    def test_every_hook_starts_python_through_py_sh(self):
        found = list(hook_commands())
        self.assertGreaterEqual(len(found), 3)
        for where, cmd in found:
            self.assertTrue(cmd.startswith(LAUNCH), f"{where}: {cmd}")

    def test_guard_starts_for_every_shell(self):
        # zsh is the macOS default shell; `zsh -c "git push"` must reach the guard.
        with open(os.path.join(HERE, "hooks.json"), encoding="utf-8") as f:
            pre = json.load(f)["hooks"]["PreToolUse"]
        filters = {h.get("if") for g in pre for h in g["hooks"]}
        for word in ("git", "bash", "sh", "zsh"):
            self.assertIn(f"Bash({word} *)", filters)


class Docs(unittest.TestCase):
    def test_no_bare_python_command(self):
        bad = []
        for path in text_files():
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if BARE_PYTHON.search(line):
                        bad.append(f"{os.path.relpath(path, REPO)}:{n}: {line.strip()[:100]}")
        self.assertEqual(bad, [], "use python3 (see README, Platform support)")

    def test_shell_scripts_are_executable_in_git(self):
        try:
            out = subprocess.run(["git", "-C", REPO, "ls-files", "-s", "--", "*.sh"],
                                 capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not a git checkout")
        rows = [line.split(None, 3) for line in out.splitlines()]
        self.assertTrue(rows)
        bad = [row[3] for row in rows if row[0] != "100755"]
        self.assertEqual(bad, [], "run: git update-index --chmod=+x <file>")


@unittest.skipUnless(shutil.which("sh"), "no sh on PATH")
class PySh(unittest.TestCase):
    def script(self, body):
        d = tempfile.mkdtemp(prefix="fa-pysh-")
        path = os.path.join(d, "s.py")
        with open(path, "w") as f:
            f.write(body)
        return path

    def test_passes_stdin_stdout_and_exit_code(self):
        s = self.script("import sys\nprint(sys.stdin.read().upper())\nsys.exit(int(sys.argv[1]))\n")
        p = subprocess.run(["sh", PY_SH, s, "2"], input="hi", capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout.strip()), (2, "HI"), p.stderr)

    def test_no_python_says_so(self):
        bare = os.path.dirname(shutil.which("sh"))
        if any(shutil.which(py, path=bare) for py in ("python", "python3")):
            self.skipTest("sh's folder also holds a Python")
        env = dict(os.environ, PATH=bare)
        for args, code in ((["x.py"], 1), (["--fail-closed", "x.py"], 2)):
            p = subprocess.run([shutil.which("sh"), PY_SH, *args], env=env,
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, code, p.stderr)
            self.assertIn("neither python3 nor python", p.stderr)


if __name__ == "__main__":
    unittest.main()
