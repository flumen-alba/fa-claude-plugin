"""Tests for redate.py. Run: python3 -m unittest discover -s plugins/fa-general/skills/redate"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "redate.py")
sys.path.insert(0, HERE)
from redate import Refused, parse_time, show, spread_times  # noqa: E402


def clock(times):
    return [f"{t:%d %H:%M}" for t in times]


class TimeTest(unittest.TestCase):
    def test_pacific_offset_follows_daylight_time(self):
        for text, offset in (("2026-01-15 10:00", "-0800"), ("2026-07-15 10:00", "-0700"),
                             ("2026-03-08 01:59", "-0800"), ("2026-03-08 03:00", "-0700"),
                             ("2026-11-01 01:59", "-0700"), ("2026-11-01 02:00", "-0800")):
            self.assertEqual(f"{parse_time(text):%z}", offset, text)

    def test_skipped_hour_and_old_years_are_refused(self):
        for text in ("2026-03-08 02:30", "2001-05-05 10:00"):
            with self.assertRaises(Refused):
                parse_time(text)

    def test_explicit_offset_is_kept(self):
        for text in ("2026-01-15T10:00+02:00", "2026-01-15 10:00:00 +0200"):
            self.assertEqual(show(parse_time(text)), "Thu 2026-01-15 10:00:00 +0200")
        self.assertEqual(f"{parse_time('2026-01-15T10:00Z'):%z}", "+0000")

    def spread(self, count, start, end=None, every=30, any_hour=False):
        return spread_times(count, parse_time(start), end and parse_time(end), every, any_hour)

    def test_even_spread_hits_both_ends(self):
        self.assertEqual(clock(self.spread(3, "2026-12-01 09:00", "2026-12-01 17:00")),
                         ["01 09:00", "01 13:00", "01 17:00"])

    def test_spread_skips_the_night(self):
        self.assertEqual(clock(self.spread(5, "2026-12-01 20:00", "2026-12-02 08:00")),
                         ["01 20:00", "01 21:00", "01 22:00", "02 07:00", "02 08:00"])
        self.assertEqual(clock(self.spread(3, "2026-12-01 21:30", every=45)),
                         ["01 21:30", "02 06:15", "02 07:00"])

    def test_spread_over_a_clock_change(self):
        t = self.spread(2, "2026-03-07 09:00", "2026-03-08 09:00")
        self.assertEqual([f"{x:%z}" for x in t], ["-0800", "-0700"])
        t = self.spread(3, "2026-03-07 21:00", every=120)
        self.assertEqual([show(x) for x in t[1:]],
                         ["Sun 2026-03-08 07:00:00 -0700", "Sun 2026-03-08 09:00:00 -0700"])

    def test_no_room(self):
        with self.assertRaises(Refused):
            self.spread(3, "2026-12-02 09:00", "2026-12-01 09:00")
        with self.assertRaises(Refused):
            self.spread(3, "2026-12-01 09:00:00", "2026-12-01 09:00:01")


class RepoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = tmp.name
        self.git("init", "-q", "-b", "main")
        for k, v in (("user.name", "Me"), ("user.email", "me@example.com"),
                     ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            self.git("config", k, v)
        for i in range(1, 5):
            self.commit(f"c{i}", f"2026-06-0{i}T10:00:00-0700")

    def git(self, *args, env=None, data=None):
        r = subprocess.run(("git",) + args, cwd=self.repo, capture_output=True, input=data,
                           env=dict(os.environ, **(env or {})))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode("utf-8").strip()

    def write(self, name, text):
        with open(os.path.join(self.repo, name), "w", encoding="utf-8") as f:
            f.write(text)

    def commit(self, name, date):
        self.write(name, name)
        self.git("add", name)
        self.git("commit", "-q", "-m", f"{name} é\n\nBody of {name}", env={
            "GIT_AUTHOR_NAME": "Ann", "GIT_AUTHOR_EMAIL": "ann@example.com",
            "GIT_AUTHOR_DATE": "2026-05-01T08:00:00-0700", "GIT_COMMITTER_DATE": date})

    def run_script(self, *args, code=0):
        r = subprocess.run((sys.executable, SCRIPT) + args, cwd=self.repo, capture_output=True)
        text = (r.stdout + r.stderr).decode("utf-8")
        self.assertEqual(r.returncode, code, text)
        return text

    def dates(self, rev="HEAD"):
        """(author, committer) of each commit, oldest first."""
        log = self.git("log", "--reverse", "--topo-order", "--format=%ad|%cd",
                       "--date=format:%m-%d %H:%M %z", rev)
        return [tuple(x.split("|")) for x in log.split("\n")]

    def rest(self, rev="HEAD"):
        """Everything about the commits that must not change."""
        return self.git("log", "--reverse", "--topo-order", "--format=%T|%an|%ae|%cn|%ce|%B", rev)

    # commit

    def test_commit(self):
        self.write("new", "x")
        self.git("add", "new")
        self.run_script("commit", "--at", "2026-06-05 14:30", "--", "-q", "-m", "new one")
        self.assertEqual(self.dates()[-1], ("06-05 14:30 -0700",) * 2)
        self.assertEqual(self.git("log", "-1", "--format=%s|%an"), "new one|Me")

    def test_commit_refusals(self):
        self.write("new", "x")
        self.git("add", "new")
        head = self.git("rev-parse", "HEAD")
        for at, check in (("2026-06-05 23:00", "hours"), ("2026-06-01 12:00", "order"),
                          ("2999-01-01 12:00", "future")):
            text = self.run_script("commit", "--at", at, "--", "-m", "x", code=1)
            self.assertIn(f"REFUSED: {check}:", text)
        self.run_script("commit", "--at", "2026-06-05 12:00", "--", "--amend", code=1)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.run_script("commit", "--at", "2026-06-05 23:00", "--allow", "hours", "--", "-m", "x")

    def test_commit_reports_a_reused_date(self):
        self.write("new", "x")
        self.git("add", "new")
        text = self.run_script("commit", "--at", "2026-06-05 12:00", "--", "-C", "HEAD", code=1)
        self.assertIn("FAILED:", text)

    def test_first_commit_of_a_repo(self):
        self.git("checkout", "-q", "--orphan", "fresh")
        self.run_script("commit", "--at", "2026-01-05 12:00", "--", "-m", "first")
        self.assertEqual(self.dates(), [("01-05 12:00 -0800",) * 2])

    # amend

    def test_amend_last_changes_only_the_dates(self):
        self.write("c1", "dirty")
        self.write("staged", "s")
        self.git("add", "staged")
        status, before = self.git("status", "--porcelain"), self.rest()
        self.run_script("amend", "--at", "2026-06-04 18:00")
        self.assertEqual(self.dates()[-1], ("06-04 18:00 -0700",) * 2)
        self.assertEqual(self.rest(), before)
        self.assertEqual(self.git("status", "--porcelain"), status)
        self.git("fsck", "--strict")

    def test_amend_middle_keeps_later_dates(self):
        before, rest = self.dates(), self.rest()
        self.run_script("amend", "HEAD~2", "--at", "2026-06-02 12:00")
        before[1] = ("06-02 12:00 -0700",) * 2
        self.assertEqual(self.dates(), before)
        self.assertEqual(self.rest(), rest)

    def test_amend_past_a_neighbour_is_refused(self):
        head = self.git("rev-parse", "HEAD")
        for at in ("2026-06-01 09:00", "2026-06-03 12:00"):
            self.assertIn("REFUSED: order:", self.run_script("amend", "HEAD~2", "--at", at, code=1))
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_dry_run_and_undo(self):
        head = self.git("rev-parse", "HEAD")
        self.run_script("amend", "--at", "2026-06-04 18:00", "--dry-run")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        text = self.run_script("amend", "--at", "2026-06-04 18:00")
        undo = [x for x in text.splitlines() if x.startswith("UNDO: git ")][0]
        self.git(*undo[len("UNDO: git "):].split())
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_other_branch_and_detached_head(self):
        self.git("branch", "other")
        main = self.git("rev-parse", "main")
        self.run_script("amend", "--branch", "other", "--at", "2026-06-04 18:00")
        self.assertEqual(self.dates("other")[-1], ("06-04 18:00 -0700",) * 2)
        self.git("checkout", "-q", "--detach")
        self.run_script("amend", "--at", "2026-06-04 19:00")
        self.assertEqual(self.dates()[-1], ("06-04 19:00 -0700",) * 2)
        self.assertEqual(self.git("rev-parse", "main"), main)

    def test_pushed_commits_need_a_yes(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD~1")
        self.run_script("amend", "--at", "2026-06-04 18:00")
        args = ("amend", "HEAD~1", "--at", "2026-06-03 18:00")
        self.assertIn("REFUSED: pushed:", self.run_script(*args, code=1))
        self.assertIn("force-with-lease", self.run_script(*args, "--allow", "pushed"))

    def test_signature_is_dropped(self):
        body = self.git("cat-file", "commit", "HEAD")
        head, _, message = body.partition("\n\n")
        signed = f"{head}\ngpgsig -----BEGIN-----\n \n abc\n -----END-----\n\n{message}\n"
        sha = self.git("hash-object", "-t", "commit", "-w", "--stdin", data=signed.encode("utf-8"))
        self.git("update-ref", "HEAD", sha)
        rest = self.rest()
        text = self.run_script("amend", "--at", "2026-06-04 18:00")
        self.assertIn("1 commit(s) lost their signature", text)
        self.assertNotIn("gpgsig", self.git("cat-file", "commit", "HEAD"))
        self.assertEqual(self.rest(), rest)

    def test_refused_during_a_merge(self):
        self.write(os.path.join(".git", "MERGE_HEAD"), self.git("rev-parse", "HEAD") + "\n")
        self.assertIn("MERGE_HEAD", self.run_script("amend", "--at", "2026-06-04 18:00", code=1))

    # spread

    def test_spread_start_to_end(self):
        rest = self.rest()
        self.run_script("spread", "HEAD~3..HEAD", "--start", "2026-06-10 09:00",
                        "--end", "2026-06-10 17:00")
        self.assertEqual(self.dates()[1:], [("06-10 09:00 -0700",) * 2, ("06-10 13:00 -0700",) * 2,
                                            ("06-10 17:00 -0700",) * 2])
        self.assertEqual(self.dates()[0][1], "06-01 10:00 -0700")
        self.assertEqual(self.rest(), rest)

    def test_spread_every_and_all(self):
        self.run_script("spread", "all", "--start", "2026-01-10 21:30", "--every", "60")
        self.assertEqual([c for _, c in self.dates()], [
            "01-10 21:30 -0800", "01-11 06:30 -0800", "01-11 07:30 -0800", "01-11 08:30 -0800"])

    def test_spread_exact_times(self):
        at = ("--at", "2026-06-10 09:00", "--at", "2026-06-10 11:17")
        self.run_script("spread", "HEAD~2..HEAD", *at)
        self.assertEqual([c for _, c in self.dates()[2:]], ["06-10 09:00 -0700", "06-10 11:17 -0700"])
        self.run_script("spread", "HEAD~3..HEAD", *at, code=1)
        back = ("--at", "2026-06-10 11:00", "--at", "2026-06-10 09:00")
        self.assertIn("REFUSED: order:", self.run_script("spread", "HEAD~2..HEAD", *back, code=1))

    def test_spread_before_the_base_is_refused(self):
        text = self.run_script("spread", "HEAD~2..HEAD", "--start", "2026-06-01 09:00", code=1)
        self.assertIn("REFUSED: order:", text)

    def test_spread_with_a_merge(self):
        self.git("checkout", "-q", "-b", "side", "HEAD~1")
        self.commit("s1", "2026-06-04T11:00:00-0700")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "side")
        rest = self.rest()
        self.run_script("spread", "main~2..main", "--start", "2026-06-10 09:00")
        self.assertEqual([c for _, c in self.dates()[-3:]], [
            "06-10 09:00 -0700", "06-10 09:30 -0700", "06-10 10:00 -0700"])
        self.assertEqual(self.rest(), rest)

    def test_spread_bad_input(self):
        self.run_script("spread", "HEAD", "--start", "2026-06-10 09:00", code=1)
        self.run_script("spread", "HEAD~2..HEAD", code=2)
        self.run_script("spread", "HEAD~2..HEAD", "--start", "2026-06-10 09:00",
                        "--end", "2026-06-10 10:00", "--every", "5", code=2)
        self.run_script("amend", "--at", "yesterday", code=2)


if __name__ == "__main__":
    unittest.main()
