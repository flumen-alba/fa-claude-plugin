"""Tests for depmap.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/map-dependencies"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import depmap  # noqa: E402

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
        for file in ("/etc/passwd", "C:\\x\\a.ts", "c:/x/a.ts", "\\\\host\\share\\a.ts"):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file is an absolute path: {file!r}")

    def test_file_with_parent_part(self):
        for file in ("../a.ts", "src/../../a.ts", "src\\..\\a.ts", "src/.."):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file has a '..' part: {file!r}")

    def test_dots_inside_a_file_name_are_fine(self):
        self.assertEqual(depmap.validate_facts(facts(produces=[entry(file="src/[...slug]/a..b.ts")])),
                         [])

    def test_file_not_a_path(self):
        for file in ("", None):
            with self.subTest(file=file):
                self.check_entry(entry(file=file), f"file is not a path: {file!r}")

    def test_bad_repo_name(self):
        for repo in ("../x", "", ".git", "-x", "a/b", "a\\b", "a b", "x\n", None):
            with self.subTest(repo=repo):
                self.assertEqual(depmap.validate_facts(facts(repo=repo)),
                                 [f"bad repo name: {repo!r}"])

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


if __name__ == "__main__":
    unittest.main()
