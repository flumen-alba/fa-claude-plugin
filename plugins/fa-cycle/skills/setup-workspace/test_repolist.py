"""Tests for repolist.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/setup-workspace"""
import contextlib
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import repolist  # noqa: E402

SCRIPT = os.path.join(HERE, "repolist.py")
HEADER = "include,project,folder,org,repo,url,source,evidence,conflict"


def url_of(name, org="acme"):
    return f"https://github.com/{org}/{name}"


def repo(name, org="acme", **changes):
    return {"source": f"gh:{org}", "org": org, "project": "", "name": name,
            "url": url_of(name, org), "ssh_url": f"git@github.com:{org}/{name}.git",
            "archived": False, "empty": False, **changes}


def owner(name, team, source="confluence", evidence="page"):
    return {"repo": name, "team": team, "source": source, "evidence": evidence}


def old(path, url, team):
    return {"path": path, "url": url, "team": team}


def row(name="app", **changes):
    return {"include": "yes", "project": "shop", "folder": name, "org": "acme", "repo": name,
            "url": url_of(name), "source": "", "evidence": "", "conflict": "", **changes}


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="fa-repolist-")
        self.addCleanup(temp.cleanup)
        self.temp = os.path.realpath(temp.name)
        self.out = self.path("repos.csv")

    def path(self, name):
        return os.path.join(self.temp, name)

    def write(self, name, data):
        with open(self.path(name), "w", encoding="utf-8") as f:
            json.dump(data, f)
        return self.path(name)

    def write_csv(self, text, encoding="utf-8"):
        with open(self.out, "wb") as f:
            f.write(text.encode(encoding))

    def content(self):
        with open(self.out, "rb") as f:
            return f.read()

    def run_main(self, *argv):
        """(exit code, output lines, error text)"""
        out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = repolist.main(list(argv))
            except SystemExit as e:
                code = e.code
        return code, out.buffer.getvalue().decode("utf-8").splitlines(), err.getvalue()

    def build(self, repos, *flags, owners=None, legacy=None):
        argv = ["build", "--discovered", self.write("discovered.json",
                                                    {"repos": repos, "failed": []})]
        if owners is not None:
            argv += ["--owners", self.write("owners.json", owners)]
        if legacy is not None:
            argv += ["--legacy", self.write("legacy.json", legacy)]
        code, lines, err = self.run_main(*argv, *flags, "--out", self.out)
        self.assertEqual((code, err), (0, ""))
        return lines

    def rows(self):
        """{url: row}"""
        return {r["url"]: r for r in repolist.load_rows(self.out)}

    def only(self):
        found, = repolist.load_rows(self.out)
        return found

    def check(self):
        return self.run_main("check", self.out)


class Clean(unittest.TestCase):
    def test_names(self):
        for name, expected in (
                ("app", "app"), ("My Team / One", "My-Team-One"), ("a_b.c-d", "a_b.c-d"),
                ("..hidden", "hidden"), ("_-x", "x"), ("end.-.", "end"), ("../up", "up"),
                ("", "x-"), ("...", "x-"), ("日本", "x-"), ("con", "x-con"), ("NUL", "x-NUL"),
                ("Com1.txt", "x-Com1.txt"), ("lpt9", "x-lpt9"), ("com0", "com0"),
                ("console", "console"), ("aux.", "x-aux")):
            with self.subTest(name=name):
                self.assertEqual(repolist.clean(name), expected)
                self.assertEqual(repolist.clean(expected), expected)


class Owners(Case):
    LEGACY = [old("C:/old/legacy-team/app", url_of("app"), "legacy-team")]

    def owner_of(self, owners, legacy=None):
        self.build([repo("app")], owners=owners, legacy=legacy)
        found = self.only()
        return found["project"], found["source"], found["evidence"], found["conflict"]

    def test_user_wins(self):
        self.assertEqual(
            self.owner_of([owner("app", "J", "jira"), owner("app", "C"),
                           owner("app", "U", "user", "said so")], self.LEGACY),
            ("U", "user", "said so", "user: U; confluence: C; legacy: legacy-team; jira: J"))

    def test_confluence_wins_over_legacy_and_jira(self):
        self.assertEqual(
            self.owner_of([owner("app", "J", "jira"), owner("app", "C")], self.LEGACY),
            ("C", "confluence", "page", "confluence: C; legacy: legacy-team; jira: J"))

    def test_legacy_wins_over_jira(self):
        self.assertEqual(
            self.owner_of([owner("app", "J", "jira")], self.LEGACY),
            ("legacy-team", "legacy", "C:/old/legacy-team/app", "legacy: legacy-team; jira: J"))

    def test_jira_alone(self):
        self.assertEqual(self.owner_of([owner("app", "J", "jira", "PROJ")]),
                         ("J", "jira", "PROJ", ""))

    def test_same_team_in_another_spelling_is_no_conflict(self):
        self.assertEqual(
            self.owner_of([owner("app", "Legacy Team")], self.LEGACY),
            ("Legacy-Team", "confluence", "page", ""))

    def test_two_teams_of_the_winning_source(self):
        self.assertEqual(self.owner_of([owner("app", "A"), owner("app", "B")], self.LEGACY),
                         ("", "", "", "confluence: A, B; legacy: legacy-team"))

    def test_two_teams_of_a_losing_source(self):
        self.assertEqual(
            self.owner_of([owner("app", "A"), owner("app", "J", "jira"), owner("app", "K", "jira")]),
            ("A", "confluence", "page", "confluence: A; jira: J, K"))

    def test_no_owner(self):
        for owners, legacy in ((None, None), ([owner("app", " ")],
                                              [old("/old/app", url_of("app"), "")])):
            with self.subTest(owners=owners):
                lines = self.build([repo("app")], owners=owners, legacy=legacy)
                self.assertEqual(lines, ["ROWS: 1", "NO OWNER: 1", "CONFLICTS: 0"])
                found = self.only()
                self.assertEqual([found[c] for c in ("project", "source", "evidence", "conflict")],
                                 [""] * 4)

    def test_team_without_usable_characters(self):
        lines = self.build([repo("a"), repo("b")],
                           owners=[owner("a", "Платежи"), owner("b", "Склад", evidence="=1")])
        self.assertEqual(lines, ["ROWS: 2", "NO OWNER: 2", "CONFLICTS: 0"])
        self.assertEqual(
            {r["repo"]: (r["project"], r["source"], r["evidence"]) for r in self.rows().values()},
            {"a": ("", "", "confluence: Платежи (page)"), "b": ("", "", "confluence: Склад (=1)")})

    def test_teams_without_usable_characters_are_not_the_same(self):
        self.assertEqual(
            self.owner_of([owner("app", "Платежи"), owner("app", "Склад", "jira")]),
            ("", "", "confluence: Платежи (page)", "confluence: Платежи; jira: Склад"))
        os.remove(self.out)
        # The Kelvin sign is equal to k without case, but can't be in a folder name.
        self.assertEqual(self.owner_of([owner("app", "k"), owner("app", "\u212a", "jira")])[3],
                         "confluence: k; jira: \u212a")
        os.remove(self.out)
        self.assertEqual(
            self.owner_of([owner("app", "Платежи"), owner("app", "ПЛАТЕЖИ", "jira")])[3], "")

    def test_first_spelling_is_used_for_all(self):
        self.build([repo("a"), repo("b")], owners=[owner("b", "Pay Ments"), owner("a", "pay-ments")])
        self.assertEqual({r["project"] for r in self.rows().values()}, {"Pay-Ments"})

    def test_match_by_url_form_and_by_name(self):
        self.build([repo("app"), repo("Web")],
                   owners=[owner("git@github.com:ACME/app.git", "A"), owner("wEB", "B")])
        self.assertEqual({r["repo"]: r["project"] for r in self.rows().values()},
                         {"app": "A", "Web": "B"})

    def test_unmatched_and_ambiguous(self):
        lines = self.build([repo("app"), repo("App", org="other")], owners=[
            owner("gone", "A"), owner("app", "A"), owner("https://me:secret@github.com/acme/no", "A"),
            owner(url_of("app"), "A")])
        self.assertEqual(lines[:3], ["UNMATCHED: gone", "UNMATCHED: app",
                                     "UNMATCHED: https://github.com/acme/no"])
        self.assertEqual(self.rows()[url_of("app")]["project"], "A")
        self.assertEqual(self.rows()[url_of("App", "other")]["project"], "")

    def test_legacy_not_discovered(self):
        lines = self.build([repo("app")], legacy=[
            old("/old/gone", url_of("gone"), "A"), old("/old/other", "https://gitlab.com/a/b", "A"),
            old("/old/local", "", "A")])
        self.assertEqual(lines, ["NOT FOUND: /old/gone", "NOT FOUND: /old/other",
                                 "ROWS: 1", "NO OWNER: 1", "CONFLICTS: 0"])


class Build(Case):
    def test_columns_order_and_format(self):
        self.build([repo("zoo"), repo("bar"), repo("foo")],
                   owners=[owner("zoo", "a"), owner("bar", "B"), owner("foo", "B")])
        data = self.content()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf" + HEADER.encode() + b"\r\n"))
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertEqual([r["repo"] for r in repolist.load_rows(self.out)], ["zoo", "bar", "foo"])
        self.assertEqual(os.listdir(self.temp).count("repos.csv"), 1)
        self.assertFalse([n for n in os.listdir(self.temp) if n.endswith(".tmp")])

    def test_include(self):
        self.build([repo("a"), repo("b", archived=True), repo("c", empty=True)])
        self.assertEqual({r["repo"]: r["include"] for r in self.rows().values()},
                         {"a": "yes", "b": "no", "c": "no"})

    def test_only_included_repos_are_counted(self):
        both = [owner(name, team) for name in ("a", "b") for team in ("A", "B")]
        lines = self.build([repo("a"), repo("b", archived=True), repo("c", empty=True)],
                           owners=both)
        self.assertEqual(lines, ["ROWS: 3", "NO OWNER: 1", "CONFLICTS: 1"])

    def test_flat(self):
        self.build([repo("a")], owners=[owner("a", "A")])
        lines = self.build([repo("a"), repo("b")], "--flat",
                           owners=[owner("a", "A"), owner("a", "B", "jira")])
        self.assertEqual(lines, ["ROWS: 2", "NO OWNER: 0", "CONFLICTS: 0"])
        for found in self.rows().values():
            self.assertEqual((found["project"], found["source"], found["evidence"],
                              found["conflict"]), ("monorepo", "", "", ""))

    def test_ssh(self):
        self.build([repo("a"), repo("b", ssh_url="")], "--ssh")
        self.assertEqual(set(self.rows()), {"git@github.com:acme/a.git", url_of("b")})

    def test_password_in_a_url_is_not_written(self):
        secret = "https://me:secret@github.com/acme/app"
        repolist.write_rows(self.out, [row(url=secret)])
        self.build([repo("app"), repo("b", url="https://me:secret@github.com/acme/b")])
        self.assertNotIn(b"secret", self.content())
        self.assertEqual(set(self.rows()), {url_of("app"), url_of("b")})

    def test_same_repo_twice_gives_one_row(self):
        self.build([repo("app"), repo("app", url="https://github.com/ACME/app.git")])
        self.assertEqual(self.only()["url"], url_of("app"))

    def test_clash(self):
        owners = [owner(url_of("App", "zeta"), "A"), owner(url_of("app"), "B")]
        lines = self.build([repo("App", org="zeta"), repo("app")], owners=owners)
        self.assertEqual(lines[-2:], [f"RENAMED: acme-app-1 {url_of('app')}",
                                      f"RENAMED: zeta-App-2 {url_of('App', 'zeta')}"])
        self.assertEqual(self.check(), (0, ["OK: 2 repos in 2 projects, 0 left out"], ""))

    def test_clash_skips_used_names(self):
        self.build([repo("app"), repo("app", org="b"), repo("ACME-app-1")])
        self.assertEqual({u: r["folder"] for u, r in self.rows().items()},
                         {url_of("app"): "acme-app-2", url_of("app", "b"): "b-app-3",
                          url_of("ACME-app-1"): "ACME-app-1"})

    def test_clash_with_a_kept_row_renames_only_the_new_one(self):
        self.build([repo("app")])
        lines = self.build([repo("app"), repo("App", org="b")])
        self.assertEqual(lines[-1], f"RENAMED: b-App-1 {url_of('App', 'b')}")
        self.assertEqual(self.rows()[url_of("app")]["folder"], "app")

    def test_names_without_usable_characters_pass_the_check(self):
        self.build([repo("日本", url=url_of("x1")), repo("con")],
                   owners=[owner("日本", "A"), owner("con", "aux")])
        self.assertEqual({(r["project"], r["folder"]) for r in self.rows().values()},
                         {("A", "x-"), ("x-aux", "x-con")})
        self.assertEqual(self.check()[0], 0)


class Rebuild(Case):
    def edit(self, **changes):
        rows = repolist.load_rows(self.out)
        rows[0].update(changes)
        repolist.write_rows(self.out, rows)

    def test_edits_stay_and_a_new_repo_is_added(self):
        owners = [owner("app", "A"), owner("new", "N")]
        self.build([repo("app")], owners=owners[:1])
        ssh = "git@github.com:acme/app.git"
        self.edit(project="Mine", folder="my-app", include="no", url=ssh)
        lines = self.build([repo("app"), repo("new")], owners=owners)
        self.assertEqual(lines, ["ROWS: 2", "NO OWNER: 0", "CONFLICTS: 0"])
        self.assertEqual(self.rows()[ssh], row(
            "app", include="no", project="Mine", folder="my-app", url=ssh, source="user"))
        self.assertEqual(self.rows()[url_of("new")]["project"], "N")
        before = self.content()
        self.build([repo("app"), repo("new")], owners=owners)
        self.assertEqual(self.content(), before)

    def test_org_and_repo_are_written_anew(self):
        self.build([repo("app")])
        self.edit(org="wrong", repo="other")
        self.build([repo("app")])
        found = self.only()
        self.assertEqual((found["org"], found["repo"]), ("acme", "app"))

    def test_empty_project_is_filled(self):
        self.build([repo("app")])
        self.build([repo("app")], owners=[owner("app", "A")])
        found = self.only()
        self.assertEqual((found["project"], found["source"], found["evidence"]),
                         ("A", "confluence", "page"))

    def test_teams_after_a_flat_list(self):
        repos = [repo("a"), repo("b"), repo("c")]
        self.build(repos, "--flat")
        self.edit(project="Monorepo", folder="mine", include="no")
        lines = self.build(repos[:2], owners=[owner("a", "A"), owner("a", "B", "jira")])
        self.assertEqual(lines, ["ROWS: 3", "NO OWNER: 2", "CONFLICTS: 0"])
        rows = self.rows()
        self.assertEqual(rows[url_of("a")], row(
            "a", include="no", project="A", folder="mine", source="confluence", evidence="page",
            conflict="confluence: A; jira: B"))
        self.assertEqual([rows[url_of(n)]["project"] for n in "bc"], ["", ""])

    def test_a_team_named_monorepo(self):
        for _ in range(2):
            self.build([repo("a")], owners=[owner("a", "MonoRepo")])
            found = self.only()
            self.assertEqual((found["project"], found["source"], found["evidence"]),
                             ("MonoRepo", "confluence", "page"))

    def test_kept_project_in_another_spelling_is_the_same_team(self):
        self.build([repo("app")], owners=[owner("app", "Team A")])
        self.edit(project="team-a")
        self.build([repo("app"), repo("b")], owners=[owner("b", "Team A"), owner("app", "Team A")])
        self.assertEqual({r["project"] for r in self.rows().values()}, {"team-a"})
        self.assertEqual({r["source"] for r in self.rows().values()}, {"confluence"})

    def test_conflict_is_written_anew(self):
        self.build([repo("app")], owners=[owner("app", "A"), owner("app", "B", "jira")])
        self.assertEqual(self.only()["conflict"], "confluence: A; jira: B")
        self.build([repo("app")], owners=[owner("app", "A")])
        self.assertEqual(self.only()["conflict"], "")

    def test_row_of_a_repo_no_longer_discovered_stays(self):
        self.build([repo("app")], owners=[owner("app", "A")])
        before = self.only()
        self.build([])
        self.assertEqual(self.only(), before)

    def test_added_column_and_empty_rows_are_dropped(self):
        cells = f"yes,A,app,acme,app,{url_of('app')},,,"
        self.write_csv(f"{HEADER},note\r\n{cells},mine\r\n,,,,,,,,,\r\n\r\n")
        self.build([repo("app")])
        self.assertEqual(self.only()["project"], "A")
        self.assertNotIn(b"mine", self.content())

    def test_unusable_list_is_left_as_it_is(self):
        discovered = self.write("discovered.json", {"repos": [repo("a")], "failed": []})
        for text, encoding, reason in (
                (HEADER.replace("folder,", "") + "\r\n", "utf-8", "folder"),
                ("", "utf-8", "include"),
                (HEADER + '\r\nyes,"open,app\r\nyes,a,b\r\n', "utf-8", "CSV"),
                (HEADER + "\r\nyes,M\u00fcller\r\n", "cp1252", "UTF-8")):
            with self.subTest(reason=reason):
                self.write_csv(text, encoding)
                before = self.content()
                code, lines, err = self.run_main("build", "--discovered", discovered,
                                                 "--out", self.out)
                self.assertEqual((code, lines), (2, []))
                self.assertIn(reason, err)
                self.assertEqual(self.content(), before)
                code, lines, err = self.check()
                self.assertEqual((code, lines), (2, []))
                self.assertIn(reason, err)

    def test_failed_write_leaves_the_list(self):
        self.build([repo("app")])
        before = self.content()
        with mock.patch.object(repolist.os, "replace", side_effect=PermissionError("open")):
            code, lines, _ = self.run_main("build", "--discovered", self.path("discovered.json"),
                                           "--out", self.out)
        self.assertEqual((code, lines), (2, []))
        self.assertEqual(self.content(), before)
        self.assertFalse([n for n in os.listdir(self.temp) if n.endswith(".tmp")])


class CsvFile(Case):
    def test_semicolons_and_no_bom(self):
        cells = f"Yes;shop;app;acme;app;{url_of('app')};confluence;\"a, b; c\";"
        for encoding in ("utf-8", "utf-8-sig"):
            with self.subTest(encoding=encoding):
                self.write_csv(HEADER.replace(",", ";") + "\r\n" + cells + "\r\n", encoding)
                self.assertEqual(self.only(), row(source="confluence", evidence="a, b; c"))
        self.write_csv(f"{HEADER}\nyes,shop,app,acme,app,{url_of('app')}\n")
        self.assertEqual(self.only(), row())

    def test_formula(self):
        for text in ("=1+1", "+1", "-1", "@SUM(A1)"):
            with self.subTest(text=text):
                self.build([repo("app")], owners=[owner("app", "A", evidence=text)])
                with open(self.out, encoding="utf-8-sig", newline="") as f:
                    written = list(csv.DictReader(f))[0]["evidence"]
                self.assertEqual(written, "'" + text)
                self.assertEqual(self.only()["evidence"], text)
                os.remove(self.out)

    def test_formula_behind_white_space(self):
        repolist.write_rows(self.out, [row(evidence="\t\r\n =1+1")])
        self.assertIn(b",'=1+1,", self.content())

    def test_formula_behind_a_semicolon(self):
        for text, expected in (("page;=1+1;", "page,=1+1;"), ("x; \t@A1", "x,  @A1"),
                               ('x;"=1+1"', 'x,"=1+1"'), ("x;;-1;+1", "x;,-1,+1"),
                               ("a; b", "a; b")):
            with self.subTest(text=text):
                self.build([repo("app")], owners=[owner("app", "A", evidence=text),
                                                  owner("app", "B", "jira")])
                found = self.only()
                self.assertEqual(found["evidence"], expected)
                self.assertEqual(found["conflict"], "confluence: A; jira: B")
                for part in self.content().decode("utf-8-sig").split(";"):
                    self.assertNotRegex(part, r'^[\s"]*[=+\-@]')
                os.remove(self.out)

    def test_other_quotes_stay(self):
        repolist.write_rows(self.out, [row(evidence="'t is \"it\", ü")])
        self.assertEqual(self.only()["evidence"], "'t is \"it\", ü")


class Check(Case):
    def problems(self, *rows):
        repolist.write_rows(self.out, rows)
        code, lines, err = self.check()
        self.assertEqual((code, err), (1, ""))
        return lines

    def test_ok(self):
        repolist.write_rows(self.out, [
            row("a"), row("b", include="YES", project="Shop"), row("c", project="x"),
            row("a", include="No", project="", url="?")])
        self.assertEqual(self.check(), (0, ["OK: 3 repos in 2 projects, 1 left out"], ""))

    def test_include(self):
        self.assertEqual(self.problems(row(), row("b", include="maybe")),
                         ["LIST: row 3: include is 'maybe', not yes or no"])

    def test_empty_project(self):
        self.assertEqual(self.problems(row(project="")), ["LIST: row 2: project is empty"])

    def test_unsafe_names(self):
        self.assertEqual(
            self.problems(row(project="../up"), row("b", folder="a b"), row("c", folder="nul"),
                          row("d", folder="")),
            ["LIST: row 2: project '../up' is not a safe folder name, use 'up'",
             "LIST: row 3: folder 'a b' is not a safe folder name, use 'a-b'",
             "LIST: row 4: folder 'nul' is not a safe folder name, use 'x-nul'",
             "LIST: row 5: folder is empty"])

    def test_project_without_usable_characters(self):
        self.assertEqual(
            self.problems(row(project="Склад"), row("b", project="x-")),
            [f"LIST: row {n}: project {name!r} has no letter or digit that a folder name can have"
             for n, name in ((2, "Склад"), (3, "x-"))])

    def test_equal_folders(self):
        self.assertEqual(self.problems(row("a"), row("b", folder="A", project="other")),
                         ["LIST: row 3: folder 'A' is also in row 2"])

    def test_url_without_a_key_is_not_shown(self):
        self.assertEqual(self.problems(row(url="https://me:secret@example.com/x")),
                         ["LIST: row 2: url is not the URL of an Azure DevOps or GitHub repo"])

    def test_url_twice(self):
        self.assertEqual(self.problems(row("a"), row("b", url="git@github.com:acme/A.git")),
                         ["LIST: row 3: url is the same repo as in row 2"])

    def test_row_numbers_count_empty_rows(self):
        self.write_csv(f"{HEADER}\r\n\r\n,,,,,,,,\r\nbad,s,a,acme,a,{url_of('a')},,,\r\n")
        self.assertEqual(self.check()[1], ["LIST: row 4: include is 'bad', not yes or no"])

    def test_missing_column(self):
        self.write_csv("include,project\r\n")
        with self.assertRaisesRegex(ValueError, "missing column: folder, org"):
            repolist.load_rows(self.out)


class Usage(Case):
    def test_unusable_input(self):
        good = self.write("good.json", {"repos": [], "failed": []})
        entry = owner("app", "A")
        for name, argv in (
                ("no command", []),
                ("no discovered", ["build", "--out", self.out]),
                ("missing discovered", ["build", "--discovered", self.path("no"), "--out", self.out]),
                ("bad discovered", ["build", "--discovered", self.write("a.json", []),
                                    "--out", self.out]),
                ("missing owners", ["build", "--discovered", good, "--owners", self.path("no"),
                                    "--out", self.out]),
                ("bad source", ["build", "--discovered", good, "--owners",
                                self.write("b.json", [dict(entry, source="legacy")]),
                                "--out", self.out]),
                ("no team", ["build", "--discovered", good, "--owners",
                             self.write("c.json", [dict(entry, team=None)]), "--out", self.out]),
                ("bad legacy", ["build", "--discovered", good, "--legacy",
                                self.write("d.json", ["x"]), "--out", self.out]),
                ("no folder", ["build", "--discovered", good, "--out",
                               os.path.join(self.temp, "no", "repos.csv")]),
                ("missing list", ["check", self.out])):
            with self.subTest(name):
                code, lines, err = self.run_main(*argv)
                self.assertEqual((code, lines), (2, []))
                self.assertTrue(err)
                self.assertFalse(os.path.exists(self.out))

    def test_as_a_program(self):
        discovered = self.write("discovered.json", {"repos": [repo("app")], "failed": []})
        built = subprocess.run([sys.executable, SCRIPT, "build", "--discovered", discovered,
                                "--flat", "--out", self.out], capture_output=True)
        self.assertEqual((built.returncode, built.stderr), (0, b""))
        self.assertEqual(built.stdout, b"ROWS: 1\nNO OWNER: 0\nCONFLICTS: 0\n")
        checked = subprocess.run([sys.executable, SCRIPT, "check", self.out], capture_output=True)
        self.assertEqual((checked.returncode, checked.stdout),
                         (0, b"OK: 1 repos in 1 projects, 0 left out\n"))


if __name__ == "__main__":
    unittest.main()
