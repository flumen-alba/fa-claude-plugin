"""Tests for impact.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/what-can-break"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import impact  # noqa: E402

SCRIPT = os.path.join(HERE, "impact.py")


def surface(kind="event", name="order.updated", producers=(), consumers=()):
    def entries(users):
        return [{"kind": kind, "name": name, "repo": repo, "file": file, "line": 1}
                for repo, file in users]
    return {"kind": kind, "name": name,
            "producers": entries(producers), "consumers": entries(consumers)}


def dep_map(*surfaces, **scanned):
    return {"generated": "2026-12-27", "surfaces": list(surfaces),
            "repos": {repo: {"commit": "abc123", "scanned": date}
                      for repo, date in (scanned or {"api": "2026-12-20"}).items()}}


def diff(*lines, path="src/a.ts"):
    """A diff of one file; lines have their +, - or space."""
    old = sum(not line.startswith("+") for line in lines)
    new = sum(not line.startswith("-") for line in lines)
    return "\n".join([f"diff --git a/{path} b/{path}", "index 1111111..2222222 100644",
                      f"--- a/{path}", f"+++ b/{path}", f"@@ -1,{old} +1,{new} @@ context",
                      *lines, ""])


class TouchedSurfaces(unittest.TestCase):
    def check(self, text, *reasons, found=None, repo="api"):
        """reasons are those of the surface, which is in src/bus.ts of api."""
        found = found or surface(producers=[("api", "src/bus.ts")])
        expected = [{"kind": found["kind"], "name": found["name"], "reason": r} for r in reasons]
        for name, variant in (("lf", text), ("crlf", text.replace("\n", "\r\n"))):
            with self.subTest(name):
                self.assertEqual(impact.touched_surfaces(dep_map(found), repo, variant), expected)

    def test_added_line(self):
        self.check(diff("+emit('order.updated')"), "name")

    def test_removed_line(self):
        self.check(diff("-emit('order.updated')"), "name")

    def test_no_match(self):
        self.check(diff("-a", "+b"))
        self.check("")

    def test_context_and_headers_do_not_count(self):
        self.check(diff(" emit('order.updated')", "+b"))
        self.check(diff("+b").replace("@@ context", "@@ order.updated"))
        self.check(diff("+b", path="order.updated"))

    def test_name_at_line_end(self):
        self.check(diff("+// order.updated"), "name")

    def test_longer_name(self):
        self.check(diff("+x = order.updated_at", "-y = reorder.updated"))

    def test_name_is_not_joined_from_two_lines(self):
        self.check(diff("+order", "+updated"), found=surface(name="order updated"))

    def test_endpoint(self):
        self.check(diff("+get(`/orders/${id}`)"), "name", found=surface("endpoint", "GET /orders/{}"))

    def test_file_only(self):
        self.check(diff("+b", path="src/bus.ts"), "file")
        self.check(diff("+b", path="src/bus.ts"), "file",
                   found=surface(consumers=[("api", "src/bus.ts")]))

    def test_name_wins_over_file(self):
        self.check(diff("+order.updated", path="src/bus.ts"), "name")

    def test_file_of_another_repo(self):
        self.check(diff("+b", path="src/bus.ts"), repo="web")

    def test_other_file_with_the_same_end(self):
        self.check(diff("+b", path="lib/src/bus.ts"))

    def test_manual_entry_without_file(self):
        found = surface(producers=[("api", "x")])
        del found["producers"][0]["file"]
        self.check(diff("+b"), found=found)

    def test_changed_line_that_looks_like_a_header(self):
        self.check(diff("--- order.updated", "+++ order.updated"), "name")
        self.check(diff("--- a/src/bus.ts", "+++ b/src/bus.ts"))
        self.check(diff("-a", "--- @@ -1 +1 @@", "+order.updated"), "name")

    def test_line_after_no_newline_marker(self):
        self.check(diff("-a", "+order.updated").replace("-a\n", "-a\n\\ No newline at end of file\n"),
                   "name")

    def test_line_with_unusual_separators(self):
        self.check(diff("+a\x0cb\u2028c\rorder.updated", "+d"), "name")

    def test_second_hunk_and_file(self):
        self.check(diff("+a") + "@@ -9 +9 @@\n-b\n+order.updated\n", "name")
        self.check(diff("+a") + diff("-b", path="src/bus.ts"), "file")

    def test_header_forms(self):
        git = "diff --git a/src/bus.ts b/src/bus.ts\n"
        for text in (
                git + "deleted file mode 100644\n--- a/src/bus.ts\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\n",
                git + "old mode 100644\nnew mode 100755\n",
                git + "Binary files a/src/bus.ts and b/src/bus.ts differ\n",
                git + "deleted file mode 100644\nindex e69de29..0000000\n",
                "diff --git a/src/bus.ts b/n.ts\nrename from src/bus.ts\nrename to n.ts\n",
                "diff --git a/n.ts b/src/bus.ts\nrename from n.ts\nrename to src/bus.ts\n",
                "diff --git src/bus.ts src/bus.ts\nold mode 100644\n",
                "--- src/bus.ts\t2026-12-27 10:00\n+++ src/bus.ts\t2026-12-28 10:00\n@@ -1 +1 @@\n-a\n+b\n"):
            with self.subTest(text=text):
                self.check(text, "file")

    def test_special_characters_in_a_path(self):
        found = surface(producers=[("api", 'my src/caf\u00e9 "x".ts')])
        for shown in (r'my src/caf\303\251 \"x\".ts', 'my src/caf\u00e9 \\"x\\".ts'):
            with self.subTest(shown=shown):
                self.check(f'diff --git "a/{shown}" "b/{shown}"\nold mode 100644\n', "file", found=found)
                self.check(f'--- /dev/null\n+++ "b/{shown}"\n', "file", found=found)

    def test_not_a_supported_diff(self):
        for text in ("order.updated\n", "\x1b[1mdiff --git a/a b/a\x1b[m\n",
                     "diff --cc a.ts\n@@@ -1,1 -1,1 +1,1 @@@\n++order.updated\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                impact.touched_surfaces(dep_map(surface()), "api", text)


class CommandLine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fa-impact-")
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)
        self.diff = self.write("change.diff", diff("+order.updated"))
        self.store(dep_map(surface()))

    def write(self, name, text, encoding="utf-8"):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(text.encode(encoding))
        return path

    def store(self, value):
        self.write("dependency-map.json", json.dumps(value))

    def run_script(self, *args, code=0):
        done = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True)
        self.assertEqual(done.returncode, code, done.stderr)
        if code:
            self.assertEqual(done.stdout, b"")
            self.assertNotIn(b"Traceback", done.stderr)
            self.assertIn(b"impact.py", done.stderr)
        self.stderr = done.stderr.decode("utf-8").splitlines()
        return done.stdout.decode("utf-8").splitlines()

    def touched(self, code=0, **changed):
        args = dict({"map": self.dir, "name": "api", "diff": self.diff}, **changed)
        return self.run_script("touched", *(x for k, v in args.items() for x in (f"--{k}", v)),
                               code=code)

    def test_lines(self):
        today = datetime.date.today()
        self.store(dep_map(surface("table", "caf\u00e9", [("api", "src/a.ts")]), surface(),
                           surface("flag", "other"),
                           api=str(today - datetime.timedelta(3)),
                           web=str(today - datetime.timedelta(12)), app=str(today)))
        self.assertEqual(self.touched(), [
            "SURFACE: table caf\u00e9 (file)", "SURFACE: event order.updated (name)",
            "MAP AGE: 12 days"])

    def test_no_match(self):
        self.store(dep_map(surface(name="x"), api=str(datetime.date.today())))
        self.assertEqual(self.touched(), ["SURFACE: none", "MAP AGE: 0 days"])

    def test_repo_in_the_map_gives_no_warning(self):
        self.touched()
        self.assertEqual(self.stderr, [])

    def test_repo_that_is_not_in_the_map(self):
        self.store(dep_map(surface(), surface(name="x", producers=[("api", "src/a.ts")]),
                           api=str(datetime.date.today())))
        for name, shown in (("apu", "apu"), ("a\nSURFACE: b\r\u2028c", "a SURFACE: b c")):
            with self.subTest(name=name):
                self.assertEqual(self.touched(name=name),
                                 ["SURFACE: event order.updated (name)", "MAP AGE: 0 days"])
                self.assertEqual(self.stderr, [
                    f"impact.py: warning: repo {shown} is not in the map, "
                    "so only names could be matched"])

    def test_diff_encodings(self):
        for encoding in ("utf-16", "utf-8-sig"):
            with self.subTest(encoding):
                path = self.write("other.diff", diff("+order.updated"), encoding)
                self.assertEqual(self.touched(diff=path)[0], "SURFACE: event order.updated (name)")

    def test_diff_that_is_not_utf8(self):
        path = self.write("other.diff", diff("+\u00e9", "+order.updated"), "latin-1")
        self.assertEqual(self.touched(diff=path)[0], "SURFACE: event order.updated (name)")

    def test_real_git_diff(self):
        def git(*args):
            return subprocess.run(["git", "-C", self.dir, *args], check=True,
                                  capture_output=True).stdout.decode("utf-8")
        git("init", "-q")
        self.write("caf\u00e9 bus.ts", "a\n")
        git("add", "--", "caf\u00e9 bus.ts")
        self.store(dep_map(surface(producers=[("api", "caf\u00e9 bus.ts")])))
        path = self.write("real.diff", git("diff", "--cached", "--no-ext-diff", "--no-color"))
        self.assertEqual(self.touched(diff=path)[0], "SURFACE: event order.updated (file)")

    def test_name_can_not_forge_a_line(self):
        self.store(dep_map(surface(name="x\nSURFACE: none", producers=[("api", "src/a.ts")])))
        self.assertEqual(self.touched()[0], "SURFACE: event x SURFACE: none (file)")

    def test_bad_usage(self):
        self.run_script(code=2)
        self.run_script("touched", "--map", self.dir, "--name", "api", code=2)

    def test_unreadable_diff(self):
        self.touched(diff=os.path.join(self.dir, "missing"), code=2)
        self.touched(diff=self.write("other.diff", "hello\n"), code=2)

    def test_missing_map(self):
        self.touched(map=os.path.join(self.dir, "missing"), code=2)

    def test_invalid_map(self):
        no_date = dep_map()
        del no_date["repos"]["api"]["scanned"]
        bad_file = surface(producers=[("api", ["a"])])
        for bad in ([], no_date, dep_map(api="soon"), dep_map(api=None), dict(dep_map(), repos={}),
                    dict(dep_map(), repos={"api": 1}), dep_map({"kind": "event"}), dep_map("x"),
                    dep_map(surface(name=1)), dep_map(bad_file)):
            with self.subTest(bad=bad):
                self.store(bad)
                self.touched(code=2)


if __name__ == "__main__":
    unittest.main()
