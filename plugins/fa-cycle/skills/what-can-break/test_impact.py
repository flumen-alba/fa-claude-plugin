"""Tests for impact.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/what-can-break"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import impact  # noqa: E402

SCRIPT = os.path.join(HERE, "impact.py")
SKIPPED_FILES = "some tracked files are marked skip-worktree, as in a sparse checkout"


def surface(kind="event", name="order.updated", producers=(), consumers=()):
    def entries(users):
        return [{"kind": kind, "name": name, "repo": repo, "file": file, "line": 1}
                for repo, file in users]
    return {"kind": kind, "name": name,
            "producers": entries(producers), "consumers": entries(consumers)}


def without_file(found):
    """The surface with entries as a user writes them for a name that no file has."""
    for entry in found["producers"] + found["consumers"]:
        del entry["file"], entry["line"]
    return found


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
                "diff --git a/src/bus.ts b/n.ts\nsimilarity index 100%\n"
                "copy from src/bus.ts\ncopy to n.ts\n",
                "diff --git a/n.ts b/src/bus.ts\nsimilarity index 100%\n"
                "copy from n.ts\ncopy to src/bus.ts\n",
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


def make_repo(path, files):
    """A git repo with files, {path: text or bytes}, staged but not committed."""
    def git(*args):
        subprocess.run(["git", "-C", path, *args], check=True, capture_output=True)
    os.makedirs(path)
    git("init", "-q")
    for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                       ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
        git("config", key, value)
    git("commit", "-q", "--allow-empty", "-m", "x")
    for name, text in files.items():
        file = os.path.join(path, *name.split("/"))
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(file, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    git("add", "-A")
    return path


def sparse_repo(path):
    """A git repo with order.updated in in/b.ts and in out/a.ts, which is not on disk."""
    make_repo(path, {"in/b.ts": "order.updated", "out/a.ts": "order.updated"})
    for args in (["commit", "-q", "-m", "files"], ["sparse-checkout", "set", "in"]):
        subprocess.run(["git", "-C", path, *args], check=True, capture_output=True)
    assert not os.path.exists(os.path.join(path, "out", "a.ts"))
    return path


class FindUses(unittest.TestCase):
    NAME = ("event", "order.updated")
    NO_FILE = ("not-checked", "web", "the map lists it for event order.updated without a file, "
                                     "and the name was not found")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fa-impact-")
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)

    def repo(self, files, name="web"):
        return make_repo(os.path.join(self.dir, name), files)

    def find(self, joined, *surfaces, **repos):
        """The items as tuples, without the kind and name; the changed repo is api."""
        items = impact.find_uses(joined, "api", repos, list(surfaces or [self.NAME]))
        return [tuple(item[k] for k in ("status", "repo", "file", "line", "reason") if k in item)
                for item in items]

    def test_items(self):
        web = self.repo({"src/a.ts": "x\non('order.updated')\n", "src/b.ts": "order.updated"})
        joined = dep_map(surface(consumers=[("web", "src/a.ts")]))
        self.assertEqual(impact.find_uses(joined, "api", {"web": web}, [self.NAME]), [
            {"status": "mapped", "repo": "web", "kind": "event", "name": "order.updated",
             "file": "src/a.ts", "line": 2},
            {"status": "new", "repo": "web", "kind": "event", "name": "order.updated",
             "file": "src/b.ts", "line": 1}])

    def test_repo_and_surface_that_are_not_in_the_map(self):
        web = self.repo({"a.ts": "order.updated"})
        self.assertEqual(self.find(dep_map(), web=web), [("new", "web", "a.ts", 1)])

    def test_file_listed_for_another_repo_or_surface_is_new(self):
        web = self.repo({"a.ts": "order.updated"})
        joined = dep_map(surface(consumers=[("app", "a.ts")]),
                         surface(name="order.deleted", consumers=[("web", "a.ts")]))
        self.assertEqual(self.find(joined, web=web), [("new", "web", "a.ts", 1)])

    def test_producer_is_mapped_too(self):
        web = self.repo({"a.ts": "order.updated"})
        self.assertEqual(self.find(dep_map(surface(producers=[("web", "a.ts")])), web=web),
                         [("mapped", "web", "a.ts", 1)])

    def test_longer_name_is_not_a_use(self):
        web = self.repo({"a.ts": "order.updated_at reorder.updated orderXupdated"})
        self.assertEqual(self.find(dep_map(), web=web), [])

    def test_gone(self):
        web = self.repo({"a.ts": "x", "other.ts": "order.updated"})
        joined = dep_map(surface(producers=[("web", "deleted.ts")],
                                 consumers=[("web", "a.ts"), ("web", "a.ts")]))
        self.assertEqual(self.find(joined, web=web), [
            ("new", "web", "other.ts", 1), ("gone", "web", "a.ts"), ("gone", "web", "deleted.ts")])

    def test_mapped_file_without_the_name_next_to_one_that_has_it(self):
        web = self.repo({"names.ts": "order.updated", "user.ts": "on(ORDER_UPDATED)"})
        joined = dep_map(surface(consumers=[("web", "names.ts"), ("web", "user.ts")]))
        self.assertEqual(self.find(joined, web=web), [("mapped", "web", "names.ts", 1)])

    def test_manual_entry_without_file(self):
        web = self.repo({"a.ts": "beta"})
        for key in ("producers", "consumers"):
            joined = dep_map(without_file(surface(**{key: [("web", "")]})),
                             without_file(surface("flag", "beta", **{key: [("web", "")]})))
            with self.subTest(key):
                self.assertEqual(self.find(joined, self.NAME, ("flag", "beta"), web=web),
                                 [self.NO_FILE, ("new", "web", "a.ts", 1)])

    def test_manual_entry_without_file_for_another_repo_or_surface(self):
        joined = dep_map(without_file(surface(consumers=[("app", "")])),
                         without_file(surface(name="order.deleted", consumers=[("web", "")])))
        self.assertEqual(self.find(joined, web=self.repo({})), [])

    def test_entries_with_and_without_file(self):
        listed = surface(consumers=[("web", "a.ts")])
        listed["consumers"] += without_file(surface(consumers=[("web", "")]))["consumers"]
        for name, files, expected in (
                ("gone", {}, [("gone", "web", "a.ts"), self.NO_FILE]),
                ("moved", {"b.ts": "order.updated"},
                 [("new", "web", "b.ts", 1), ("gone", "web", "a.ts")]),
                ("used", {"a.ts": "order.updated"}, [("mapped", "web", "a.ts", 1)])):
            with self.subTest(name):
                self.assertEqual(self.find(dep_map(listed), web=self.repo(files, name)), expected)

    def test_manual_entry_without_file_in_a_sparse_checkout(self):
        web = sparse_repo(os.path.join(self.dir, "web"))
        joined = dep_map(without_file(surface("flag", "other", consumers=[("web", "")])))
        self.assertEqual(self.find(joined, ("flag", "other"), web=web), [
            ("not-checked", "web", "the map lists it for flag other without a file, "
                                   "and the name was not found"),
            ("not-checked", "web", SKIPPED_FILES)])

    def test_changed_repo_is_not_searched(self):
        joined = dep_map(surface(producers=[("api", "a.ts")]))
        self.assertEqual(self.find(joined, api=self.repo({"a.ts": "order.updated"})), [])

    def test_spellings_of_an_endpoint(self):
        web = self.repo({"a.ts": "get(`/orders/${id}`)", "b.ts": "get(`/orders/${id}`)"})
        joined = dep_map(surface("endpoint", "GET /orders/{}", consumers=[("web", "a.ts")]))
        found = [("mapped", "web", "a.ts", 1), ("new", "web", "b.ts", 1)]
        self.assertEqual(self.find(joined, ("endpoint", "GET /orders/:id"),
                                   ("endpoint", "get /orders/{orderId}"), web=web), found)

    def test_repo_that_can_not_be_searched(self):
        plain = os.path.join(self.dir, "plain")
        os.mkdir(plain)
        inner = os.path.join(self.repo({"sub/a.ts": "order.updated"}), "sub")
        joined = dep_map(surface(consumers=[("web", "a.ts")]))
        for path, reason in ((os.path.join(self.dir, "missing"), "no such folder: "),
                             (plain, "not the root of a git repo with commits: "),
                             (inner, "not the root of a git repo with commits: ")):
            with self.subTest(path=path):
                self.assertEqual(self.find(joined, self.NAME, ("flag", "other"), web=path),
                                 [("not-checked", "web", reason + path)])

    def test_failed_search(self):
        web = self.repo({"a.ts": "order.updated"})
        with open(os.path.join(web, ".git", "index"), "wb") as f:
            f.write(b"broken")
        items = self.find(dep_map(surface(consumers=[("web", "a.ts")])), self.NAME,
                          ("flag", "other"), web=web)
        self.assertEqual([item[:2] for item in items], [("not-checked", "web")])
        self.assertIn("git grep failed: ", items[0][2])

    def test_failed_search_for_an_entry_without_file(self):
        web = self.repo({"a.ts": "order.updated"})
        with open(os.path.join(web, ".git", "index"), "wb") as f:
            f.write(b"broken")
        listed, failed = self.find(dep_map(without_file(surface(consumers=[("web", "")]))), web=web)
        self.assertEqual(listed, ("not-checked", "web", "the map lists it for event order.updated "
                                  "without a file, and the search did not complete"))
        self.assertIn("git grep failed: ", failed[2])

    def test_file_that_git_could_not_read(self):
        files = subprocess.CompletedProcess([], 0, b"H a.ts\0H b.ts\0", b"")
        done = subprocess.CompletedProcess([], 0, b"b.ts\0" + b"3\0order.updated\n",
                                           b"error: 'a.ts': Permission denied\n")
        joined = dep_map(surface(consumers=[("web", "a.ts")]))
        with mock.patch.object(impact, "_head", return_value="abc123"), \
                mock.patch.object(impact.subprocess, "run", side_effect=[files, done]):
            items = self.find(joined, web=self.dir)
        self.assertEqual(items, [
            ("new", "web", "b.ts", 3),
            ("not-checked", "web", "git grep could not search everything: "
                                   "error: 'a.ts': Permission denied")])

    def test_sparse_checkout(self):
        web = sparse_repo(os.path.join(self.dir, "web"))
        joined = dep_map(surface(consumers=[("web", "out/a.ts")]),
                         surface("flag", "beta", consumers=[("web", "in/b.ts")]))
        self.assertEqual(self.find(joined, self.NAME, ("flag", "beta"), web=web), [
            ("new", "web", "in/b.ts", 1),
            ("not-checked", "web", SKIPPED_FILES)])

    def test_file_marked_skip_worktree_by_hand(self):
        web = self.repo({"a.ts": "order.updated"})
        subprocess.run(["git", "-C", web, "update-index", "--skip-worktree", "a.ts"], check=True)
        self.assertTrue(os.path.exists(os.path.join(web, "a.ts")))
        self.assertEqual(self.find(dep_map(surface(consumers=[("web", "a.ts")])), web=web),
                         [("not-checked", "web", SKIPPED_FILES)])

    def test_submodule(self):
        web = self.repo({"a.ts": "order.updated"})
        subprocess.run(["git", "-C", web, "update-index", "--add", "--cacheinfo",
                        f"160000,{'1' * 40},lib"], check=True)
        reason = "the files in its git submodules were not searched"
        joined = dep_map(surface(consumers=[("web", "lib/b.ts")]))
        self.assertEqual(self.find(joined, web=web),
                         [("new", "web", "a.ts", 1), ("not-checked", "web", reason)])
        subprocess.run(["git", "-C", web, "update-index", "--skip-worktree", "a.ts"], check=True)
        self.assertEqual(self.find(joined, web=web),
                         [("not-checked", "web", f"{SKIPPED_FILES}; {reason}")])

    def test_failed_check_for_a_sparse_checkout(self):
        grep = subprocess.CompletedProcess([], 1, b"", b"")
        joined = dep_map(surface(consumers=[("web", "a.ts")]))
        for code, error, reason in ((128, b"fatal: x\n", "fatal: x"), (1, b"", "exit code 1"),
                                    (0, b"error: x\n", "error: x")):
            files = subprocess.CompletedProcess([], code, b"", error)
            with self.subTest(code=code), \
                    mock.patch.object(impact, "_head", return_value="abc123"), \
                    mock.patch.object(impact.subprocess, "run", side_effect=[files, grep]):
                self.assertEqual(self.find(joined, web=self.dir),
                                 [("not-checked", "web", f"git ls-files failed: {reason}")])

    def test_git_that_can_not_be_run(self):
        with mock.patch.object(impact, "_head", side_effect=FileNotFoundError("git")):
            self.assertEqual(self.find(dep_map(), web=self.dir),
                             [("not-checked", "web", "git could not be run: git")])

    def test_mapped_repo_without_a_path(self):
        joined = dep_map(api="2026-12-20", web="2026-12-20", app="2026-12-20")
        self.assertEqual(self.find(joined, app=self.repo({})), [
            ("not-checked", "web", "in the map, but no --repo was given for it")])

    def test_short_name(self):
        web = self.repo({"a.ts": "abc abcd /a/"})
        self.assertEqual(
            self.find(dep_map(), ("flag", "abc"), ("flag", "abc"), ("endpoint", "GET /a/{}"),
                      ("flag", "abcd"), web=web),
            [("not-checked", None, "name too short to search: flag abc"),
             ("not-checked", None, "name too short to search: endpoint GET /a/{}"),
             ("new", "web", "a.ts", 1)])

    def test_name_that_looks_like_an_option(self):
        web = self.repo({"a.sh": "git grep --open-files-in-pager x"})
        self.assertEqual(self.find(dep_map(), ("other", "--open-files-in-pager"), web=web),
                         [("new", "web", "a.sh", 1)])

    def test_name_is_not_a_pattern(self):
        web = self.repo({"a.ts": "flag.*\\d[x]", "b.ts": "flagged1x"})
        self.assertEqual(self.find(dep_map(), ("flag", "flag.*\\d[x]"), web=web),
                         [("new", "web", "a.ts", 1)])

    def test_unusual_files_and_git_settings(self):
        web = self.repo({"src/caf\u00e9 x.ts": "caf\u00e9.updated\r\n", "b.ts": b"\xe9 caf\xc3\xa9.updated"})
        for key, value in (("color.ui", "always"), ("grep.column", "true"),
                           ("grep.patternType", "perl")):
            subprocess.run(["git", "-C", web, "config", key, value], check=True)
        joined = dep_map(surface(name="caf\u00e9.updated", consumers=[("web", "src/caf\u00e9 x.ts")]))
        self.assertEqual(self.find(joined, ("event", "caf\u00e9.updated"), web=web),
                         [("new", "web", "b.ts", 1), ("mapped", "web", "src/caf\u00e9 x.ts", 1)])


BREAKS = ("- BREAKS | web | event order.updated | src/a.ts:3 in api | src/b.ts:7 in web | "
          "the new value \"held\" throws | deploy web first")
SAFE = "- SAFE | app | event order.updated | src/c.ts:9 | it has a default branch"
UNKNOWN = "- NOT CHECKED | app | table orders | the query is in a library"


class ParseImpact(unittest.TestCase):
    def check(self, *lines, breaks=(), not_checked=(), safe=(), data_checks=()):
        """The expected values are the lines of the items."""
        found = impact.parse_impact("\n".join(lines))
        shown = {key: [item["line"] for item in found[key]]
                 for key in ("breaks", "not_checked", "safe")}
        self.assertEqual(dict(shown, data_checks=found["data_checks"]),
                         {"breaks": list(breaks), "not_checked": list(not_checked),
                          "safe": list(safe), "data_checks": list(data_checks)})
        return found

    def unreadable(self, *lines):
        self.check("IMPACT:", *lines, not_checked=[
            f"- NOT CHECKED | - | - | unreadable result: {line}" for line in lines])

    def test_fields(self):
        found = self.check("IMPACT:", BREAKS, SAFE, "- NOT CHECKED | app | endpoint GET /a/:id | why",
                           breaks=[BREAKS], safe=[SAFE],
                           not_checked=["- NOT CHECKED | app | endpoint GET /a/:id | why"])
        self.assertEqual(found["breaks"], [
            {"repo": "web", "kind": "event", "name": "order.updated", "line": BREAKS}])
        self.assertEqual(found["not_checked"][0]["name"], "GET /a/:id")

    def test_line_of_uses(self):
        found = self.check("NOT CHECKED: lib no such folder: x y", "NOT CHECKED: - name too short",
                           not_checked=["- NOT CHECKED | lib | - | no such folder: x y",
                                        "- NOT CHECKED | - | - | name too short"])
        self.assertEqual([(i["repo"], i["kind"], i["name"]) for i in found["not_checked"]],
                         [("lib", "-", "-"), ("-", "-", "-")])
        self.check("NOT CHECKED: lib",
                   not_checked=["- NOT CHECKED | - | - | unreadable result: NOT CHECKED: lib"])

    def test_missing_field(self):
        for line in (BREAKS, SAFE, UNKNOWN):
            with self.subTest(line=line):
                self.unreadable(line.rpartition(" | ")[0])
                self.unreadable(line.rpartition(" | ")[0] + " |")
        self.unreadable(BREAKS.replace("| web |", "| |"))

    def test_unknown_form(self):
        self.unreadable("- BROKEN | web | event x | a | b | c | d", "- none", "All good.",
                        SAFE[2:])

    def test_block_without_lines(self):
        for lines in (["IMPACT:"], ["IMPACT:", "", "```"], ["IMPACT:", "DATA CHECKS:", "- none"],
                      ["IMPACT:", "IMPACT:"]):
            with self.subTest(lines=lines):
                self.check(*lines,
                           not_checked=["- NOT CHECKED | - | - | unreadable result: IMPACT:"])

    def test_pipe_inside_a_field(self):
        line = BREAKS + " if a || b"
        self.check("IMPACT:", line, breaks=[line])

    def test_text_around_the_blocks(self):
        self.check("- I read the diff", "```", "IMPACT:\r", SAFE + "\r", "DATA CHECKS:\r",
                   "- before: a\r", "```", "", "The next one.", "```", "IMPACT:", BREAKS,
                   "DATA CHECKS:", "- none", "```",
                   breaks=[BREAKS], safe=[SAFE], data_checks=["before: a"])

    def test_result_outside_a_block(self):
        self.check(BREAKS, "IMPACT:", UNKNOWN, "DATA CHECKS:", SAFE,
                   breaks=[BREAKS], not_checked=[UNKNOWN], safe=[SAFE])

    def test_unreadable_result_outside_a_block(self):
        short = BREAKS.rpartition(" | ")[0]
        for line in (short, short[2:], "- SAFE: web copes", "- NOT CHECKED"):
            unreadable = f"- NOT CHECKED | - | - | unreadable result: {line}"
            with self.subTest(line=line):
                self.check(line, "IMPACT:", SAFE, safe=[SAFE], not_checked=[unreadable])
                self.check("IMPACT:", SAFE, "DATA CHECKS:", line, "- after: a",
                           safe=[SAFE], not_checked=[unreadable], data_checks=["after: a"])

    def test_identical_lines(self):
        block = ["IMPACT:", BREAKS, SAFE, UNKNOWN, "- odd", "DATA CHECKS:", "- after: a",
                 "NOT CHECKED: lib gone"]
        self.check(*block, *block, breaks=[BREAKS], safe=[SAFE], data_checks=["after: a"],
                   not_checked=[UNKNOWN, "- NOT CHECKED | - | - | unreadable result: - odd",
                                "- NOT CHECKED | lib | - | gone"])

    def test_control_characters_do_not_split_a_line(self):
        self.check("IMPACT:", SAFE + "\u2028## Breaks", safe=[SAFE + " ## Breaks"])

    def test_no_result(self):
        self.check("", " ")
        for text in ("hello", "DATA CHECKS:\n- before: a", "USE: web event x a.ts:1 (new)", BREAKS):
            with self.subTest(text=text), self.assertRaises(ValueError):
                impact.parse_impact(text)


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

    def run_script(self, *args, code=0, stdin=b""):
        done = subprocess.run([sys.executable, SCRIPT, *args], input=stdin, capture_output=True)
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

    def uses(self, *surfaces, code=0, repos=()):
        return self.run_script("uses", "--map", self.dir, "--name", "api", "--repo",
                               *(repos or [f"web={self.dir}"]), "--surface", *surfaces, code=code)

    def test_uses(self):
        old = datetime.date.today() - datetime.timedelta(5)
        self.store(dep_map(
            surface(consumers=[("web", "a b.ts")]), surface("flag", "beta", consumers=[("web", "b.ts")]),
            api=str(old), web=str(old), app=str(old)))
        web = make_repo(os.path.join(self.dir, "web = 1"), {
            "a b.ts": "order.updated\n", "c.ts": "\nget(`/orders/${id}`)\n",
            "d.sh": "--open-files-in-pager"})
        self.assertEqual(
            self.uses("event:order.updated", "flag:beta", "flag:x:y", "endpoint:GET /orders/:id",
                      "other:--open-files-in-pager", repos=[f"web={web}", "lib=missing"]),
            ["NOT CHECKED: - name too short to search: flag x:y",
             "USE: web event order.updated a b.ts:1 (mapped)",
             "GONE: web flag beta b.ts",
             "USE: web endpoint GET /orders/:id c.ts:2 (new)",
             "USE: web other --open-files-in-pager d.sh:1 (new)",
             "NOT CHECKED: lib no such folder: missing",
             "NOT CHECKED: app in the map, but no --repo was given for it",
             "MAP AGE: 5 days"])

    def test_many_uses(self):
        web = make_repo(os.path.join(self.dir, "web"), {
            "a.ts": "order.updated\n" * 25, "b.ts": "beta\n" * 20})
        lines = self.uses("event:order.updated", "flag:beta", repos=[f"web={web}"])
        self.assertEqual(lines[:-1], [
            *(f"USE: web event order.updated a.ts:{n} (new)" for n in range(1, 21)),
            "USE: web event order.updated ... and 5 more",
            *(f"USE: web flag beta b.ts:{n} (new)" for n in range(1, 21))])

    def test_new_uses_come_before_mapped_ones(self):
        self.store(dep_map(surface(consumers=[("web", "a.ts")])))
        web = make_repo(os.path.join(self.dir, "web"), {
            "a.ts": "order.updated\n" * 21, "b.ts": "order.updated\n", "c.ts": "order.updated\n"})
        self.assertEqual(self.uses("event:order.updated", repos=[f"web={web}"])[:-1], [
            "USE: web event order.updated b.ts:1 (new)",
            "USE: web event order.updated c.ts:1 (new)",
            *(f"USE: web event order.updated a.ts:{n} (mapped)" for n in range(1, 19)),
            "USE: web event order.updated ... and 3 more"])

    def test_uses_in_a_sparse_checkout(self):
        self.store(dep_map(surface(consumers=[("web", "out/a.ts")])))
        web = sparse_repo(os.path.join(self.dir, "web"))
        self.assertEqual(self.uses("event:order.updated", "flag:beta", repos=[f"web={web}"])[:-1], [
            "USE: web event order.updated in/b.ts:1 (new)",
            f"NOT CHECKED: web {SKIPPED_FILES}"])

    def test_uses_bad_usage(self):
        for bad in ("order.updated", "evnt:order.updated", "event:", "event: ", "event:order\nupdated"):
            with self.subTest(bad=bad):
                self.uses(bad, code=2)
        self.uses("event:order.updated", repos=["../x=y"], code=2)
        self.run_script("uses", "--map", self.dir, "--name", "api", "--repo", "web=x", code=2)

    def test_uses_with_an_invalid_map(self):
        self.store(dep_map(api="soon"))
        self.uses("event:order.updated", code=2)

    def report(self, *lines, code=0, encoding="utf-8", out="report.md"):
        """The printed lines, after a check that the file has the same."""
        path = os.path.join(self.dir, out)
        printed = self.run_script("report", "--out", path, code=code,
                                  stdin="\n".join(lines).encode(encoding))
        if code:
            self.assertFalse(os.path.exists(path))
        else:
            with open(path, "rb") as f:
                self.assertEqual(f.read().decode("utf-8").split("\n"), [*printed, ""])
        return printed

    def test_report(self):
        self.assertEqual(
            self.report("IMPACT:", SAFE, UNKNOWN, "DATA CHECKS:", "- before: caf\u00e9",
                        "IMPACT:", BREAKS, BREAKS.rpartition(" | ")[0], "DATA CHECKS:", "- none",
                        "NOT CHECKED: lib no such folder: missing"),
            ["RESULT: 1 breaks, 3 not checked, 1 safe", "",
             "## Breaks", "", BREAKS, "",
             "## Not checked", "", UNKNOWN,
             "- NOT CHECKED | - | - | unreadable result: " + BREAKS.rpartition(" | ")[0],
             "- NOT CHECKED | lib | - | no such folder: missing", "",
             "## Safe", "", SAFE, "",
             "## Data checks", "", "- before: caf\u00e9"])

    def test_report_of_nothing(self):
        for text in ("", " \r\n"):
            with self.subTest(text=text):
                self.assertEqual(self.report(text), [
                    "RESULT: 0 breaks, 0 not checked, 0 safe",
                    "No other repo was found using this data. "
                    "That does not prove the change is safe.",
                    "", "## Breaks", "", "- none", "", "## Not checked", "", "- none",
                    "", "## Safe", "", "- none", "", "## Data checks", "", "- none"])

    def test_report_encodings(self):
        for encoding in ("utf-16", "utf-8-sig"):
            with self.subTest(encoding):
                self.assertEqual(self.report("IMPACT:", BREAKS, encoding=encoding)[0],
                                 "RESULT: 1 breaks, 0 not checked, 0 safe")

    def test_report_of_uses(self):
        self.store(dep_map(surface(), web="2026-12-20"))
        lines = self.uses("event:order.updated", repos=["lib=missing"])
        self.assertIn("- NOT CHECKED | lib | - | no such folder: missing", self.report(*lines))

    def test_report_of_a_manual_entry_without_file(self):
        self.store(dep_map(without_file(surface(consumers=[("web", "")])), web="2026-12-20"))
        web = make_repo(os.path.join(self.dir, "web"), {"a.ts": "on(`order.${action}`)"})
        lines = self.uses("event:order.updated", repos=[f"web={web}"])
        reason = "the map lists it for event order.updated without a file, and the name was not found"
        self.assertEqual(lines[:-1], [f"NOT CHECKED: web {reason}"])
        report = self.report(*lines)
        self.assertEqual(report[0], "RESULT: 0 breaks, 1 not checked, 0 safe")
        start = report.index("## Not checked")
        self.assertEqual(report[start:start + 3],
                         ["## Not checked", "", f"- NOT CHECKED | web | - | {reason}"])

    def test_report_creates_missing_folders(self):
        for _ in range(2):  # the second time, the folder and the file are there
            self.assertEqual(self.report("IMPACT:", SAFE, out=os.path.join("a", "b", "report.md"))[0],
                             "RESULT: 0 breaks, 0 not checked, 1 safe")

    def test_report_failures(self):
        self.report("hello", out=os.path.join("missing", "report.md"), code=2)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "missing")))
        # change.diff is a file, so it can't be a folder of the report.
        self.report("IMPACT:", SAFE, out=os.path.join("change.diff", "report.md"), code=2)
        self.report("IMPACT:", SAFE, out=os.path.join("change.diff", "a", "report.md"), code=2)
        self.run_script("report", code=2)


if __name__ == "__main__":
    unittest.main()
