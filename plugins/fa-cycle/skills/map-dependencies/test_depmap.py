"""Tests for depmap.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/map-dependencies"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import depmap  # noqa: E402

SCRIPT = os.path.join(HERE, "depmap.py")

TODAY = "2026-12-27"
BAD_DATES = ("", "yesterday", "2026-02-30", "2026-13-01", "20261227", "2026-W52-7",
             "2026-1-2", "2026-12-27T10:00", "2026-12-27\n", 20261227, None, [])


def entry(kind="event", name="order.updated", file="src/a.ts", line=3, **extra):
    return dict({"kind": kind, "name": name, "file": file, "line": line}, **extra)


def facts(repo="billing-mfe", produces=(), consumes=()):
    return {"repo": repo, "commit": "abc123", "scanned": "2026-12-20",
            "produces": list(produces), "consumes": list(consumes)}


def without(obj, *keys):
    return {k: v for k, v in obj.items() if k not in keys}


class ValidateFacts(unittest.TestCase):
    def check_entry(self, bad, *expected):
        self.assertEqual(depmap.validate_facts(facts(consumes=[entry(), bad])),
                         [f"consumes[1]: {e}" for e in expected])

    def test_valid(self):
        every_kind = [entry(kind=k) for k in depmap.KINDS]
        optional = entry(source="scan", note="n", not_seen_since="2026-12-01")
        self.assertEqual(depmap.validate_facts(facts(produces=every_kind, consumes=[optional])), [])

    def test_missing_top_level_key(self):
        for key in ("repo", "commit", "scanned", "produces", "consumes"):
            with self.subTest(key=key):
                self.assertEqual(depmap.validate_facts(without(facts(), key)),
                                 [f"missing key: {key}"])

    def test_missing_entry_key(self):
        for key in ("kind", "name", "file", "line"):
            with self.subTest(key=key):
                self.check_entry(without(entry(), key), f"missing key: {key}")

    def test_manual_entry_may_leave_out_only_file_and_line(self):
        manual = without(entry(source="manual"), "file", "line")
        self.assertEqual(depmap.validate_facts(facts(produces=[manual])), [])
        self.check_entry(without(manual, "name"), "missing key: name")
        self.check_entry(dict(manual, line=0), "line is not a positive integer: 0")
        self.check_entry(dict(manual, file="../a"), "file has a '..' part: '../a'")

    def test_unknown_kind(self):
        self.check_entry(entry(kind="queue"), "unknown kind: 'queue'")

    def test_bad_name(self):
        self.check_entry(entry(name=""), "empty name")
        self.check_entry(entry(name="  "), "empty name")
        self.check_entry(entry(name=5), "name is not a string: 5")

    def test_line_not_a_positive_integer(self):
        for line in (0, -1, "3", 1.5, True, None):
            with self.subTest(line=line):
                self.check_entry(entry(line=line), f"line is not a positive integer: {line!r}")

    def test_absolute_file(self):
        for file in ("/etc/passwd", "c:/x/a.ts", "//host/share/a.ts", "/"):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file is an absolute path: {file!r}")
        self.check_entry(entry(file="/src//a.ts"), "file is an absolute path: '/src//a.ts'",
                         "file has an empty part: '/src//a.ts'")
        for file in ("C:\\x\\a.ts", "\\\\host\\share\\a.ts"):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file is an absolute path: {file!r}",
                                 f"file has a backslash instead of '/': {file!r}")

    def test_file_with_parent_part(self):
        for file in ("../a.ts", "src/../../a.ts", "src/.."):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file has a '..' part: {file!r}")
        file = "src\\..\\a.ts"
        self.check_entry(entry(file=file), f"file has a '..' part: {file!r}",
                         f"file has a backslash instead of '/': {file!r}")

    def test_file_not_in_the_one_form(self):
        for source in ("scan", "manual"):
            for file in ("./src/a.ts", "src/./a.ts", "src/."):
                with self.subTest(source=source, file=file):
                    self.check_entry(entry(source=source, file=file),
                                     f"file has a '.' part: {file!r}")
            for file in ("src//a.ts", "src/a.ts/", "src///a.ts"):
                with self.subTest(source=source, file=file):
                    self.check_entry(entry(source=source, file=file),
                                     f"file has an empty part: {file!r}")
            with self.subTest(source=source, file="src\\a.ts"):
                self.check_entry(entry(source=source, file="src\\a.ts"),
                                 "file has a backslash instead of '/': 'src\\\\a.ts'")

    def test_dots_inside_a_file_name_are_fine(self):
        for source in ("scan", "manual"):
            for file in ("src/a.ts", ".github/x.yml", "src/[...slug]/a..b.ts"):
                with self.subTest(source=source, file=file):
                    good = entry(source=source, file=file)
                    self.assertEqual(depmap.validate_facts(facts(produces=[good])), [])

    def test_file_not_a_path(self):
        for file in ("", None):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file is not a path: {file!r}")

    def test_control_character_in_name_or_file(self):
        for char in ("\n", "\r", "\t", "\0", "\x1b", "\x7f", "\x85", "\u2028", "\u2029"):
            for key in ("name", "file"):
                for source in ("scan", "manual"):
                    with self.subTest(char=char, key=key, source=source):
                        value = f"a{char}b"
                        self.check_entry(entry(source=source, **{key: value}),
                                         f"{key} has a control character: {value!r}")

    def test_other_unicode_in_name_and_file_is_fine(self):
        good = entry(name="caf\u00e9 \u6ce8\u6587", file="src/caf\u00e9 b.ts")
        self.assertEqual(depmap.validate_facts(facts(produces=[good])), [])

    def test_bad_repo_name(self):
        for repo in ("../x", "", ".git", "-x", "a/b", "a\\b", "a b", "x\n", None):
            with self.subTest(repo=repo):
                self.assertEqual(depmap.validate_facts(facts(repo=repo)),
                                 [f"bad repo name: {repo!r}"])

    def test_bad_commit(self):
        for commit in ("", "HEAD", "abc", "abc123\n", "--all", None, 1234567):
            with self.subTest(commit=commit):
                self.assertEqual(depmap.validate_facts(dict(facts(), commit=commit)),
                                 [f"commit is not a commit hash: {commit!r}"])

    def test_bad_scanned_date(self):
        for date in BAD_DATES:
            with self.subTest(date=date):
                self.assertEqual(depmap.validate_facts(dict(facts(), scanned=date)),
                                 [f"scanned is not a YYYY-MM-DD date: {date!r}"])

    def test_bad_not_seen_since_date(self):
        for date in BAD_DATES:
            with self.subTest(date=date):
                self.check_entry(entry(not_seen_since=date),
                                 f"not_seen_since is not a YYYY-MM-DD date: {date!r}")

    def test_leap_day_is_a_date(self):
        self.assertEqual(depmap.validate_facts(dict(facts(), scanned="2028-02-29")), [])

    def test_unknown_source(self):
        for source in ("Manual", "manaul", "", None, []):
            with self.subTest(source=source):
                self.check_entry(entry(source=source), f"unknown source: {source!r}")

    def test_one_message_per_problem(self):
        bad = facts(repo="../x", produces=[entry(kind="queue", line=0)])
        self.assertEqual(len(depmap.validate_facts(bad)), 3)

    def test_wrong_shapes_are_reported_not_raised(self):
        self.assertEqual(depmap.validate_facts([]), ["facts is not an object"])
        self.assertEqual(depmap.validate_facts(dict(facts(), produces={})), ["produces is not a list"])
        self.check_entry("order.updated", "entry is not an object")


class SurfaceKey(unittest.TestCase):
    def test_every_parameter_form_gives_the_same_key(self):
        for name in ("GET /orders/:id", "get /orders/{orderId}", "Get /orders/[id]",
                     "GET /orders/${order.id}", "GET /orders/{}"):
            with self.subTest(name=name):
                self.assertEqual(depmap.surface_key("endpoint", name), ("endpoint", "GET /orders/{}"))

    def test_whitespace_around_the_name(self):
        for name in ("GET /orders ", " GET  /orders\u00a0", "GET /orders"):
            with self.subTest(name=name):
                self.assertEqual(depmap.surface_key("endpoint", name), ("endpoint", "GET /orders"))
                self.assertEqual(depmap.search_text("endpoint", name), "/orders")
        self.assertEqual(depmap.surface_key("endpoint", " /orders ")[1], "/orders")

    def test_several_parameters(self):
        self.assertEqual(depmap.surface_key("endpoint", "GET /:tenant/flights/:from-:to/${x}")[1],
                         "GET /{}/flights/{}-{}/{}")

    def test_a_port_or_custom_verb_is_not_a_parameter(self):
        for name in ("GET http://host:8080/orders", "POST /orders/{}:cancel", "POST /orders/me:cancel"):
            with self.subTest(name=name):
                self.assertEqual(depmap.surface_key("endpoint", name)[1], name)

    def test_without_method_or_path(self):
        self.assertEqual(depmap.surface_key("endpoint", "/orders/:id")[1], "/orders/{}")
        self.assertEqual(depmap.surface_key("endpoint", "query orders")[1], "QUERY orders")
        self.assertEqual(depmap.surface_key("endpoint", "orders")[1], "orders")

    def test_other_kinds_are_exact(self):
        for name in ("get /orders/:id", "Order.Updated", "user:{id}"):
            with self.subTest(name=name):
                self.assertEqual(depmap.surface_key("storage-key", name), ("storage-key", name))


class SearchText(unittest.TestCase):
    def test_endpoint(self):
        for name, text in (("GET /orders/:id", "/orders/"),
                           ("GET /orders/{}", "/orders/"),
                           ("/:tenant/orders", "/orders"),
                           ("GET /{}/orders", "/orders"),
                           ("GET /abc/:id/xyz/", "/abc/"),
                           ("GET /orders", "/orders"),
                           ("QUERY orders", "orders")):
            with self.subTest(name=name):
                self.assertEqual(depmap.search_text("endpoint", name), text)

    def test_other_kinds_give_the_name(self):
        self.assertEqual(depmap.search_text("event", "order.updated"), "order.updated")
        self.assertEqual(depmap.search_text("storage-key", "user/{id}"), "user/{id}")


class Mentions(unittest.TestCase):
    def test_found(self):
        for line, text in (("fetch(`/orders/42`)", "/orders/"),
                           ("get('/orders/${id}')", "/orders/"),
                           ("on('order.updated')", "order.updated"),
                           ("order.updated", "order.updated"),
                           ("order.updated_at, order.updated", "order.updated"),
                           ("api/orders", "/orders")):
            with self.subTest(line=line):
                self.assertTrue(depmap.mentions(line, text))

    def test_not_found(self):
        for line, text in (("order.updated_at", "order.updated"),
                           ("order.updated2", "order.updated"),
                           ("reorder.updated", "order.updated"),
                           ("orderXupdated", "order.updated"),
                           ("/orders_old", "/orders"),
                           ("anything", "")):
            with self.subTest(line=line):
                self.assertFalse(depmap.mentions(line, text))


class BuildMap(unittest.TestCase):
    def test_shape(self):
        made, used = entry(), entry(file="b.ts", note="n")
        self.assertEqual(
            depmap.build_map([facts("web", consumes=[used]), facts("api", produces=[made])], TODAY),
            {"generated": TODAY,
             "repos": {"api": {"commit": "abc123", "scanned": "2026-12-20"},
                       "web": {"commit": "abc123", "scanned": "2026-12-20"}},
             "surfaces": [{"kind": "event", "name": "order.updated",
                           "producers": [dict(made, repo="api")],
                           "consumers": [dict(used, repo="web")]}]})

    def test_endpoint_spellings_join(self):
        surfaces = depmap.build_map([
            facts("api", produces=[entry("endpoint", "GET /orders/:id")]),
            facts("web", consumes=[entry("endpoint", "get /orders/{orderId}")])], TODAY)["surfaces"]
        self.assertEqual([(s["name"], len(s["producers"]), len(s["consumers"])) for s in surfaces],
                         [("GET /orders/{}", 1, 1)])

    def test_same_name_of_two_kinds_stays_apart(self):
        surfaces = depmap.build_map([facts("api", produces=[entry("table")]),
                                     facts("web", consumes=[entry("event")])], TODAY)["surfaces"]
        self.assertEqual([(s["kind"], len(s["producers"]), len(s["consumers"])) for s in surfaces],
                         [("event", 0, 1), ("table", 1, 0)])

    def test_sorted_and_independent_of_input_order(self):
        manual = without(entry(source="manual"), "file", "line")
        # The last two tie on repo, file and line.
        entries = [entry(line=10), entry(line=9), entry(file="b.ts", line=1), manual,
                   entry("endpoint", "GET /o/:id"), entry("endpoint", "GET /o/{x}")]
        repos = [facts(r, produces=entries, consumes=entries) for r in ("web", "api")]
        backwards = [facts(r, produces=entries[::-1], consumes=entries[::-1]) for r in ("api", "web")]
        built = depmap.build_map(repos, TODAY)
        self.assertEqual(json.dumps(built), json.dumps(depmap.build_map(backwards, TODAY)))
        self.assertEqual([s["kind"] for s in built["surfaces"]], ["endpoint", "event"])
        order = [(e["repo"], e.get("file"), e.get("line")) for e in built["surfaces"][1]["consumers"]]
        one = [(None, None), ("b.ts", 1), ("src/a.ts", 9), ("src/a.ts", 10)]
        self.assertEqual(order, [(r,) + rest for r in ("api", "web") for rest in one])

    def test_input_is_not_changed(self):
        given = facts(produces=[entry()])
        before = json.dumps(given)
        depmap.build_map([given], TODAY)
        self.assertEqual(json.dumps(given), before)

    def test_no_facts(self):
        self.assertEqual(depmap.build_map([], TODAY), {"generated": TODAY, "repos": {}, "surfaces": []})


class MergeFacts(unittest.TestCase):
    def test_first_scan(self):
        new = facts(produces=[entry()], consumes=[entry("table", "orders")])
        self.assertEqual(depmap.merge_facts(None, new, TODAY), new)

    def test_takes_commit_and_date_of_the_new_scan(self):
        new = dict(facts(), commit="def456", scanned=TODAY)
        self.assertEqual(depmap.merge_facts(facts(), new, TODAY), new)

    def test_entry_disappears_stays_away_and_comes_back(self):
        full, empty = facts(consumes=[entry()]), facts()
        gone = facts(consumes=[entry(not_seen_since="2026-12-01")])
        first = depmap.merge_facts(full, empty, "2026-12-01")
        self.assertEqual(first, gone)
        second = depmap.merge_facts(first, empty, "2026-12-08")
        self.assertEqual(second, gone)
        self.assertEqual(depmap.merge_facts(second, full, "2026-12-15"), full)

    def test_new_scan_can_not_mark_a_found_entry(self):
        new = facts(consumes=[entry(not_seen_since="2026-12-01")])
        self.assertEqual(depmap.merge_facts(None, new, TODAY), facts(consumes=[entry()]))

    def test_manual_entry_is_kept_unchanged(self):
        no_file = without(entry(source="manual", note="by hand"), "file", "line")
        marked = entry("table", "t", source="manual", not_seen_since="2026-12-01")
        old = facts(consumes=[no_file, marked])
        merged = depmap.merge_facts(old, facts(), TODAY)
        self.assertEqual(merged, old)
        self.assertEqual(depmap.merge_facts(merged, old, TODAY), old)  # not doubled

    def test_manual_entry_does_not_hide_a_lost_scan_entry(self):
        manual = entry(source="manual")
        merged = depmap.merge_facts(facts(consumes=[entry(), manual]),
                                    facts(consumes=[manual]), TODAY)
        self.assertCountEqual(merged["consumes"], [entry(not_seen_since=TODAY), manual])

    def test_same_entry_on_another_line_or_spelled_differently(self):
        old = facts(consumes=[entry("endpoint", "GET /orders/:id", line=3)])
        new = facts(consumes=[entry("endpoint", "get /orders/{x}", line=9)])
        self.assertEqual(depmap.merge_facts(old, new, TODAY), new)

    def test_other_side_file_kind_or_name_is_another_entry(self):
        old = facts(consumes=[entry()])
        for new in (facts(produces=[entry()]), facts(consumes=[entry(file="b.ts")]),
                    facts(consumes=[entry("table")]), facts(consumes=[entry(name="x")])):
            with self.subTest(new=new):
                self.assertIn(entry(not_seen_since=TODAY),
                              depmap.merge_facts(old, new, TODAY)["consumes"])

    def test_order_does_not_depend_on_the_scan(self):
        entries = [entry(line=10), entry(line=9), entry(name="a"), entry("endpoint", "GET /o")]
        a = depmap.merge_facts(None, facts(produces=entries), TODAY)
        b = depmap.merge_facts(None, facts(produces=entries[::-1]), TODAY)
        self.assertEqual(json.dumps(a), json.dumps(b))

    def test_input_is_not_changed(self):
        old, new = facts(consumes=[entry()]), facts(produces=[entry(not_seen_since=TODAY)])
        before = json.dumps([old, new])
        depmap.merge_facts(old, new, TODAY)
        self.assertEqual(json.dumps([old, new]), before)


class ParseRepos(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(depmap.parse_repos(["a=C:\\r\\a", "b=/r/x=y z"]),
                         {"a": "C:\\r\\a", "b": "/r/x=y z"})

    def test_invalid(self):
        for values in (["a"], ["a="], ["=p"], ["../x=p"], ["-x=p"], ["a=p", "a=q"]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                depmap.parse_repos(values)


class CommandLine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fa-depmap-")
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)
        self.map = os.path.join(self.dir, "map")
        os.mkdir(self.map)

    def run_script(self, *args, stdin=b"", code=0):
        done = subprocess.run([sys.executable, SCRIPT, *args], input=stdin, capture_output=True)
        self.assertEqual(done.returncode, code, done.stderr)
        self.stderr = done.stderr
        return done.stdout.decode("utf-8").splitlines()

    def merge(self, new, code=0):
        stdin = new if isinstance(new, bytes) else json.dumps(new).encode("utf-8")
        return self.run_script("merge", "--map", self.map, stdin=stdin, code=code)

    def path(self, *parts):
        return os.path.join(self.map, *parts)

    def read(self, *parts):
        with open(self.path(*parts), "rb") as f:
            return f.read()

    def store(self, name, data):
        os.makedirs(self.path("facts"), exist_ok=True)
        with open(self.path("facts", name), "wb") as f:
            f.write(data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))

    def test_merge_lines(self):
        self.assertEqual(self.merge(facts("web", [entry()], [entry("table", "orders", "b.ts")])), [
            "MERGED: web — 2 found, 2 new, 0 not seen",
            "NEW: web produces event order.updated src/a.ts",
            "NEW: web consumes table orders b.ts"])
        rescan = facts("web", [entry()], [entry("flag", "f")])
        self.assertEqual(self.merge(rescan), [
            "MERGED: web — 2 found, 1 new, 1 not seen",
            "NEW: web consumes flag f src/a.ts",
            "NOT SEEN: web consumes table orders b.ts"])
        self.assertEqual(self.merge(rescan), ["MERGED: web — 2 found, 0 new, 0 not seen"])
        self.assertIn("not_seen_since", self.read("facts", "web.json").decode())

    def test_entry_that_comes_back_is_not_new(self):
        self.store("web.json", facts("web", [entry(not_seen_since="2026-12-01")]))
        self.assertEqual(self.merge(facts("web", [entry()])),
                         ["MERGED: web — 1 found, 0 new, 0 not seen"])

    def test_merge_file_format(self):
        new = facts("web", [entry(name="caf\u00e9")])
        self.merge(new)
        expected = json.dumps(new, ensure_ascii=False, indent=2) + "\n"
        self.assertEqual(self.read("facts", "web.json"), expected.encode("utf-8"))
        self.assertEqual(os.listdir(self.path("facts")), ["web.json"])

    def test_name_can_not_forge_a_line(self):
        name = "x\nNOT SEEN: api\u2028y"
        self.assertEqual(self.merge(facts("web", [entry(name=name)]), code=1),
                         [f"FACTS: produces[0]: name has a control character: {name!r}"])
        self.assertEqual(os.listdir(self.map), [])

    def test_path_can_not_forge_a_line(self):
        self.assertEqual(
            self.run_script("stale", "--map", self.map, "--repo", "web=x\nFRESH: web\u2028y"),
            ["MISSING: web x FRESH: web y"])

    def test_invalid_input_writes_nothing(self):
        self.merge(facts("web", [entry()]))
        before = self.read("facts", "web.json")
        lone_surrogate = json.dumps(facts("web", [entry(name="\ud800")])).encode()
        for bad in (b"{", b"", b"\xff", b"[" * 200000, lone_surrogate):
            with self.subTest(bad=bad[:20]):
                lines = self.merge(bad, code=1)
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith("FACTS: invalid JSON: "), lines)
        self.assertEqual(self.merge(facts("web", [entry(kind="q", line=0)]), code=1), [
            "FACTS: produces[0]: unknown kind: 'q'",
            "FACTS: produces[0]: line is not a positive integer: 0"])
        self.assertEqual(self.read("facts", "web.json"), before)
        self.assertEqual(os.listdir(self.path("facts")), ["web.json"])

    def test_backslash_path_is_refused_and_writes_nothing(self):
        self.merge(facts("web", [entry()]))
        before = self.read("facts", "web.json")
        self.assertEqual(self.merge(facts("web", [entry(file="src\\a.ts")]), code=1),
                         ["FACTS: produces[0]: file has a backslash instead of '/': 'src\\\\a.ts'"])
        self.assertEqual(self.read("facts", "web.json"), before)
        self.assertEqual(os.listdir(self.path("facts")), ["web.json"])

    def test_deep_nesting_is_refused_without_a_traceback(self):
        new = json.dumps(facts("web", [entry(note="DEEP")]))
        # How much nesting is too much depends on the Python version.
        for depth in (900, 990, 2000, 5000, 20000, 200000):
            with self.subTest(depth=depth):
                deep = new.replace('"DEEP"', "[" * depth + "]" * depth).encode()
                done = subprocess.run([sys.executable, SCRIPT, "merge", "--map", self.map],
                                      input=deep, capture_output=True)
                self.assertEqual(done.stderr, b"")
                start = b"FACTS: " if done.returncode else b"MERGED: "
                self.assertTrue(done.stdout.startswith(start), done.stdout[:200])
                self.assertEqual(os.path.exists(self.path("facts", "web.json")),
                                 done.returncode == 0)
                if done.returncode == 0:
                    os.remove(self.path("facts", "web.json"))

    def test_merge_accepts_a_byte_order_mark(self):
        new = facts("web", [entry()])
        self.assertEqual(self.merge(b"\xef\xbb\xbf" + json.dumps(new).encode()), [
            "MERGED: web \u2014 1 found, 1 new, 0 not seen",
            "NEW: web produces event order.updated src/a.ts"])
        self.assertEqual(json.loads(self.read("facts", "web.json")), new)
        self.assertTrue(self.read("facts", "web.json").startswith(b"{"))

    def test_new_manual_entry_without_a_file(self):
        manual = without(entry(source="manual"), "file", "line")
        self.assertEqual(self.merge(facts("web", consumes=[manual])), [
            "MERGED: web \u2014 1 found, 1 new, 0 not seen",
            "NEW: web consumes event order.updated -"])

    def test_map_folder_that_does_not_exist(self):
        web, _ = self.make_repo("web")
        os.rmdir(self.map)
        self.assertEqual(self.run_script("stale", "--map", self.map, "--repo", f"web={web}"),
                         ["STALE: web never scanned"])
        self.assertFalse(os.path.exists(self.map))
        self.merge(facts("web"))
        self.assertEqual(os.listdir(self.path("facts")), ["web.json"])

    def test_repo_name_can_not_leave_the_map_folder(self):
        self.assertEqual(self.merge(facts("../x"), code=1), ["FACTS: bad repo name: '../x'"])
        self.assertEqual((os.listdir(self.dir), os.listdir(self.map)), (["map"], []))

    def test_merge_does_not_overwrite_a_broken_facts_file(self):
        self.store("web.json", b"{broken")
        lines = self.merge(facts("web"), code=1)
        self.assertTrue(lines[0].startswith("FACTS: facts/web.json: invalid JSON: "), lines)
        self.assertEqual(self.read("facts", "web.json"), b"{broken")

    def test_build(self):
        self.merge(facts("web", [entry()], [entry("table", "own")]))
        self.merge(facts("web2", [entry("flag", "f")], [entry("flag", "f")]))
        self.merge(facts("api", consumes=[entry()]))
        self.assertEqual(self.run_script("build", "--map", self.map),
                         ["MAP: 3 repos, 3 surfaces, 1 shared"])
        joined = depmap.load_map(self.map)
        self.assertEqual(list(joined["repos"]), ["api", "web", "web2"])
        datetime.date.fromisoformat(joined["generated"])
        self.assertTrue(self.read("dependency-map.json").endswith(b"\n}\n"))
        self.assertNotIn(b"\r", self.read("dependency-map.json"))

    def test_build_with_an_invalid_facts_file_writes_nothing(self):
        self.store("api.json", dict(facts("api"), scanned="x"))
        self.store("web.json", facts("other"))
        self.assertEqual(self.run_script("build", "--map", self.map, code=1), [
            "FACTS: facts/api.json: scanned is not a YYYY-MM-DD date: 'x'",
            "FACTS: facts/web.json: repo is 'other', not the name of the file"])
        self.assertFalse(os.path.exists(self.path("dependency-map.json")))

    def test_build_names_the_facts_file_that_is_nested_too_deeply(self):
        self.store("api.json", facts("api", [entry()]))
        refused = 0
        for field in ("note", "kind"):
            new = json.dumps(facts("web", [entry(**{field: "DEEP"})]))
            # How much nesting is too much depends on the Python version.
            for depth in (900, 990, 2000, 5000, 200000):
                with self.subTest(field=field, depth=depth):
                    self.store("web.json",
                               new.replace('"DEEP"', "[" * depth + "]" * depth).encode())
                    done = subprocess.run([sys.executable, SCRIPT, "build", "--map", self.map],
                                          capture_output=True)
                    self.assertEqual(done.stderr, b"")
                    lines = done.stdout.splitlines()
                    self.assertEqual(len(lines), 1)
                    if done.returncode:
                        refused += b"nested too deeply" in lines[0]
                        self.assertTrue(lines[0].startswith(b"FACTS: facts/web.json: "),
                                        lines[0][:200])
        self.assertGreater(refused, 0)

    def test_build_without_a_facts_folder(self):
        self.assertEqual(self.run_script("build", "--map", self.map, code=2), [])
        self.assertIn(b"no facts folder", self.stderr)

    def test_load_map_problems(self):
        with self.assertRaises(FileNotFoundError):
            depmap.load_map(self.map)
        for bad in (b"{", b"[]", b"{}", b'{"repos": {}, "surfaces": {}}'):
            with self.subTest(bad=bad):
                with open(self.path("dependency-map.json"), "wb") as f:
                    f.write(bad)
                with self.assertRaises(ValueError):
                    depmap.load_map(self.map)

    def test_bad_usage(self):
        for args in ([], ["scan"], ["merge"], ["build", "--map"], ["build", "--map", "m", "x"],
                     ["stale", "--map", "m"], ["stale", "--map", "m", "--repo", "a"],
                     ["stale", "--map", "m", "--repo", "../x=p"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args, code=2), [])
                self.assertIn(b"usage: ", self.stderr)

    def git(self, *args, cwd):
        return subprocess.run(["git", *args], cwd=cwd, check=True,
                              capture_output=True).stdout.decode().strip()

    def make_repo(self, name):
        """A repo with one commit; returns (path, commit)."""
        path = os.path.join(self.dir, name)
        os.mkdir(path)
        self.git("init", "-q", "-b", "main", cwd=path)
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"),
                           ("commit.gpgsign", "false")):
            self.git("config", key, value, cwd=path)
        return path, self.commit(path)

    def commit(self, path, message="first"):
        self.git("commit", "-q", "--allow-empty", "-m", message, cwd=path)
        return self.git("rev-parse", "HEAD", cwd=path)

    def test_stale(self):
        never, _ = self.make_repo("never")
        fresh, fresh_sha = self.make_repo("fresh repo")
        short, short_sha = self.make_repo("short")
        moved, old_sha = self.make_repo("moved")
        new_sha = self.commit(moved, "second")
        for name, sha in (("fresh", fresh_sha), ("short", short_sha[:8]), ("moved", old_sha)):
            self.merge(dict(facts(name), commit=sha))
        inside = os.path.join(fresh, "sub")
        os.mkdir(inside)
        absent = os.path.join(self.dir, "absent")
        self.assertEqual(self.run_script(
            "stale", "--map", self.map, "--repo", f"never={never}", f"fresh={fresh}",
            "--repo", f"short={short}", "--repo", f"moved={moved}",
            "--repo", f"absent={absent}", "--repo", f"plain={self.map}", "--repo", f"in={inside}"), [
            "STALE: never never scanned",
            "FRESH: fresh",
            "FRESH: short",
            f"STALE: moved {old_sha} -> {new_sha}",
            f"MISSING: absent {absent}",
            f"MISSING: plain {self.map}",
            f"MISSING: in {inside}"])

    def test_git_in_the_current_folder_is_not_run(self):
        web, _ = self.make_repo("web")
        here = os.path.join(self.dir, "here")
        os.mkdir(here)
        if os.name == "nt":  # any program that is not git
            shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "where.exe"),
                        os.path.join(here, "git.exe"))
        else:
            with open(os.path.join(here, "git"), "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nexit 1\n")
            os.chmod(os.path.join(here, "git"), 0o755)
        env = dict(os.environ, PATH=os.pathsep.join([".", "", os.environ["PATH"]]))
        done = subprocess.run([sys.executable, SCRIPT, "stale", "--map", self.map,
                               "--repo", f"web={web}"], cwd=here, env=env, capture_output=True)
        self.assertEqual((done.stdout.decode().splitlines(), done.stderr),
                         (["STALE: web never scanned"], b""))

    def test_find_git(self):
        self.assertTrue(os.path.isabs(depmap.find_git()))
        for path in ("", ".", self.dir):
            with self.subTest(path=path), mock.patch.dict(os.environ, PATH=path), \
                    self.assertRaises(FileNotFoundError):
                depmap.find_git()

    def test_stale_with_a_repo_without_commits(self):
        path = os.path.join(self.dir, "empty")
        os.mkdir(path)
        self.git("init", "-q", "-b", "main", cwd=path)
        self.assertEqual(self.run_script("stale", "--map", self.map, "--repo", f"empty={path}"),
                         [f"MISSING: empty {path}"])

    def test_stale_with_an_invalid_facts_file(self):
        path, _ = self.make_repo("web")
        self.store("web.json", b"{")
        lines = self.run_script("stale", "--map", self.map, "--repo", f"web={path}", code=1)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("FACTS: facts/web.json: invalid JSON"), lines)


if __name__ == "__main__":
    unittest.main()
