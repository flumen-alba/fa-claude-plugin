"""Tests for report.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-report"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "report.py")

HEAD = """# 0009 — Sample

- Status: {status}
- Verify: `true`

## Phase 1 — Core

{review}"""

S1 = """### [{m}] S1. Parse a line

- Accept when: one.
{notes}
"""
S2 = """### [{m}] S2. Load a file

- Accept when: two.
{notes}
"""
S3 = """### [ ] S3. Report

- Depends on: S2
- Accept when: three.

## Phase 2 — More

### [ ] S4. Docs

- Depends on: S1
- Accept when: four.
"""

S1_NOTES = """- Notes:
  - refiner: READY 2026-12-22
  - round 1/3: verify failed, empty line
  - minor: `parse_line` docstring says int, means non-negative int
  - concern: the spec allows a trailing comma, the tests don't
  - done 2026-12-22: 1 round; decisions: asked 1, auto 1"""
S2_NOTES = """- Notes:
  - round 1/3: review FIX, line number off by one
  - round 2/3: review FIX, still off by one
  - round 3/3: fresh developer
  - blocked 2026-12-22: 3 rounds, line numbers still 0-based
  - stash: "fa-cycle: blocked S2\""""

OLD_ENTRY = """## S0 — old decision

- Class: C2
- Choice: kept
- By: auto
"""
AUTO_ENTRY = """## S1 — strip the name before lower-casing

- Class: C2
- Rule: 2
- Basis: spec: "The name is trimmed"
- Source: assumption
- Options: strip then lower; lower only
- Choice: strip then lower
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-22
"""
ASKED_ENTRY = """## S1 — negative quantity raises ValueError

- Class: C3
- Rule: 4
- Basis: none
- Source: developer question
- Options: raise; clamp to 0
- Choice: raise
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-22
"""
UNCOMMITTED_ENTRY = """## S4 — README heading level

- Class: C2
- Rule: 3
- Basis: none
- Choice: level 2
- By: auto
- Cost if wrong: edit one line
"""


def plan(m1=" ", m2=" ", n1="", n2="", status="In progress", review=""):
    return HEAD.format(status=status, review=review) + S1.format(m=m1, notes=n1) + "\n" + \
        S2.format(m=m2, notes=n2) + "\n" + S3


def git(cwd, *args, env=None):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          cwd=cwd, check=True, capture_output=True, text=True,
                          env=env).stdout


def run(cwd, *args):
    return subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8")


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        self.clock = 1_700_000_000
        git(self.d, "init", "-q", "-b", "main")
        self.write("plan.md", plan())
        self.write("plan.decisions.md", "# Decisions — Sample\n\n" + OLD_ENTRY)
        self.commit("docs(plan): sample plan")
        git(self.d, "checkout", "-q", "-b", "feat/sample")
        self.start = git(self.d, "rev-parse", "HEAD").strip()
        self.started = self.clock
        # S1 done in 1 round, 2 decisions.
        self.write("a.py", "a = 1\n")
        self.write("plan.md", plan(m1="x", n1=S1_NOTES))
        self.append("plan.decisions.md", "\n" + AUTO_ENTRY + "\n" + ASKED_ENTRY)
        self.commit("feat(parse): Parse a line (S1)\n\nRounds: 1\nDecisions: asked 1, auto 1\nSecurity: skipped",
                    after=125)
        # S2 blocked after 3 rounds.
        self.write("plan.md", plan(m1="x", n1=S1_NOTES, m2="!", n2=S2_NOTES))
        self.commit("chore(plan): block S2", after=600)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        with open(os.path.join(self.d, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def append(self, name, text):
        with open(os.path.join(self.d, name), "a", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def commit(self, msg, after=60):
        self.clock += after
        env = dict(os.environ, GIT_AUTHOR_DATE=f"@{self.clock} +0000", GIT_COMMITTER_DATE=f"@{self.clock} +0000")
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", msg, env=env)

    def report(self, *extra):
        r = run(self.d, "plan.md", "--since", self.start, *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def section(self, text, name):
        body = text.split(f"## {name}\n", 1)[1]
        return body.split("\n## ", 1)[0]

    def test_every_section_in_order(self):
        text = self.report()
        names = ["Steps done", "Review rounds", "Decisions made automatically", "Questions asked",
                 "Blocked", "Skipped", "Deferred minor findings", "Concerns", "Phase reviews",
                 "Cleanup", "Commits", "Next"]
        at = [text.index(f"\n## {n}\n") for n in names]
        self.assertEqual(at, sorted(at))
        self.assertTrue(text.startswith("# Run report — 0009 — Sample\n"))
        self.assertIn("— 1 done, 1 blocked, 1 skipped, 1 left", text)
        self.assertIn("PLAN STATUS: In progress", text)

    def test_steps_done_row(self):
        sha = git(self.d, "log", "-1", "--format=%h", "--abbrev=7", "HEAD~1").strip()
        row = [l for l in self.section(self.report(), "Steps done").splitlines() if l.startswith("| S1 ")][0]
        self.assertIn(f"| {sha} |", row)
        self.assertIn("| 1 | asked 1, auto 1 | skipped |", row)
        self.assertIn("| n/a |", row)  # no --started: the first step has no time

    def test_started_times_first_step(self):
        row = [l for l in self.report("--started", str(self.started)).splitlines() if l.startswith("| S1 ")][0]
        self.assertTrue(row.endswith("| 2m05s |"), row)

    def test_rounds_of_done_and_blocked_steps(self):
        rounds = self.section(self.report(), "Review rounds")
        self.assertIn("- S1 — round 1/3: verify failed, empty line", rounds)
        self.assertIn("- S2 — round 3/3: fresh developer", rounds)
        self.assertEqual(rounds.count("- S"), 4)

    def test_no_rounds_claim_when_no_step_finished(self):
        # A paused one-step session: no step commit in HEAD..HEAD, so nothing finished.
        r = run(self.d, "plan.md", "--since", git(self.d, "rev-parse", "HEAD").strip())
        self.assertEqual(r.returncode, 0, r.stderr)
        rounds = self.section(r.stdout, "Review rounds")
        self.assertEqual(rounds.strip(), "- none")

    def test_decisions_split_and_old_left_out(self):
        text = self.report()
        auto = self.section(text, "Decisions made automatically")
        asked = self.section(text, "Questions asked")
        self.assertIn('S1 — strip the name before lower-casing — C2, rule 2; basis: spec: "The name is trimmed"', auto)
        self.assertIn("cost if wrong: edit one function and its test", auto)
        self.assertNotIn("old decision", text)
        self.assertIn("S1 — negative quantity raises ValueError (C3, developer question) — "
                      "options: raise; clamp to 0 → raise", asked)

    def test_uncommitted_decision_counts(self):
        self.append("plan.decisions.md", "\n" + UNCOMMITTED_ENTRY)
        self.assertIn("S4 — README heading level", self.section(self.report(), "Decisions made automatically"))

    def test_blocked_skipped_minor_concerns(self):
        text = self.report()
        self.assertIn('- S2 Load a file (this run) — blocked 2026-12-22: 3 rounds, line numbers still 0-based; '
                      'stash: "fa-cycle: blocked S2"', self.section(text, "Blocked"))
        self.assertIn("- S3 Report — depends on S2 (blocked)", self.section(text, "Skipped"))
        self.assertIn("- S1 — `parse_line` docstring says int", self.section(text, "Deferred minor findings"))
        self.assertIn("- S1 — the spec allows a trailing comma", self.section(text, "Concerns"))
        self.assertIn("- none", self.section(text, "Phase reviews"))

    def test_commits_and_next(self):
        text = self.report()
        self.assertIn("COMMIT: 2 checked, 0 bad", text)
        self.assertIn("NEXT: phase 1 review", text)  # S1 done, S2 blocked, S3 skipped: finished
        self.assertIn(f"git log --oneline {self.start[:7]}..feat/sample", text)

    def test_in_progress_step_before_pending_review(self):
        # Phase 1 is finished and unreviewed, but S4 in Phase 2 is [~]: run-plan resumes S4 first.
        self.write("plan.md", plan(m1="x", n1=S1_NOTES, m2="!", n2=S2_NOTES)
                   .replace("### [ ] S4", "### [~] S4"))
        self.commit("chore(plan): start S4")
        text = self.report()
        self.assertIn("NEXT: S4 Docs (in progress)", text)
        self.assertNotIn("NEXT: phase 1 review", text)

    def test_phase_review_and_next(self):
        review = "- Phase review: 2026-12-22 a..b — 1 findings, added none\n  - dup loader — minor\n\n"
        self.write("plan.md", plan(m1="x", n1=S1_NOTES, m2="!", n2=S2_NOTES, review=review))
        self.commit("docs(plan): phase 1 review")
        text = self.report()
        self.assertIn("- Phase 1 — 2026-12-22 a..b — 1 findings, added none", self.section(text, "Phase reviews"))
        self.assertIn("- Phase 1 review — dup loader", self.section(text, "Deferred minor findings"))
        self.assertIn("NEXT: S4 Docs", text)

    def test_nothing_ready(self):
        review = "- Phase review: 2026-12-22 a..b — 0 findings, added none\n\n"
        self.write("plan.md", plan(m1="x", n1=S1_NOTES, m2="!", n2=S2_NOTES, review=review)
                   .replace("### [ ] S4", "### [x] S4")
                   .replace("## Phase 2 — More\n\n", "## Phase 2 — More\n\n- Phase review: x\n\n"))
        self.commit("feat(docs): Docs (S4)\n\nRounds: 0\nDecisions: asked 0, auto 0\nSecurity: skipped")
        text = self.report()
        # S1's notes hold a minor finding and a concern, so the cleanup comes last.
        self.assertIn("NEXT: cleanup of the open findings", text)
        self.assertIn("— 2 done, 1 blocked, 1 skipped, 0 left", text)
        self.assertIn("- none", self.section(text, "Cleanup"))
        self.append("plan.md", "\n## Cleanup\n\n- Cleanup: 2026-12-23 — 2 open, fixing none\n"
                    "  - S1 minor: x — dropped\n")
        self.commit("docs(plan): cleanup")
        text = self.report()
        self.assertIn("NEXT: none ready", text)
        self.assertIn("- Cleanup: 2026-12-23 — 2 open, fixing none\n  - S1 minor: x — dropped",
                      self.section(text, "Cleanup"))

    def test_step_blocked_then_done_counts_once(self):
        # The user answers S2's questions, sets it back to [ ], and the same run finishes it.
        self.write("plan.md", plan(m1="x", n1=S1_NOTES, m2="x", n2=S2_NOTES + "\n  - done 2026-12-22: 0 rounds"))
        self.commit("feat(load): Load a file (S2)\n\nRounds: 0\nDecisions: asked 0, auto 0\nSecurity: skipped")
        text = self.report()
        self.assertIn("— 2 done, 0 blocked, 0 skipped, 2 left", text)
        rounds = self.section(text, "Review rounds")
        self.assertEqual(rounds.count("- S2 — round 3/3: fresh developer"), 1)
        self.assertEqual(rounds.count("- S"), 4)
        self.assertEqual(self.section(text, "Concerns").count("- S1 —"), 1)
        self.assertIn("- none", self.section(text, "Blocked"))

    def test_step_blocked_twice_counts_once(self):
        self.write("plan.md", plan(m1="x", n1=S1_NOTES, m2="!", n2=S2_NOTES + "\n  - blocked 2026-12-23: still 0-based"))
        self.commit("chore(plan): block S2")  # blocked again in the same run
        text = self.report()
        self.assertIn("— 1 done, 1 blocked, 1 skipped, 1 left", text)
        self.assertEqual(self.section(text, "Review rounds").count("- S2 — round 3/3"), 1)

    def test_default_since_is_merge_base(self):
        r = run(self.d, "plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"RUN: plan.md on feat/sample, {self.start[:7]}..", r.stdout)
        self.assertIn("— 1 done, 1 blocked", r.stdout)

    def test_writes_file_in_git_dir(self):
        text = self.report()
        path = text.rstrip().rsplit("REPORT: ", 1)[1]
        self.assertIn(os.path.join(".git", "fa-cycle", "run-report.md"), os.path.normpath(path))
        with open(os.path.join(self.d, path), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("# Run report"))

    def test_bad_usage(self):
        self.assertEqual(run(self.d).returncode, 2)
        self.assertEqual(run(self.d, "plan.md", "--since").returncode, 2)
        self.assertEqual(run(self.d, "plan.md", "--started", "yesterday").returncode, 2)
        self.assertEqual(run(self.d, "plan.md", "--since", "nope").returncode, 2)
        self.assertEqual(run(self.d, "missing.md").returncode, 2)


if __name__ == "__main__":
    unittest.main()
