"""Tests for brief.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "brief.py")
sys.path.insert(0, HERE)
import brief  # noqa: E402

PLAN = """# 0007 — CSV export

- Status: In progress
- Verify: `npm test`

Intro: export records as CSV.

## Constraints

- K1. No new dependencies.

## Phase 1 — Export

### [x] S1. Row serializer

- Add `toCsvRow(record)`.
- Interfaces:
  - Produces: `toCsvRow(record): string`
- Accept when: quoting is tested.
- Notes:
  - 2026-12-20 done.

### [ ] S2. Export endpoint

- Add `GET /api/export.csv`.
- Accept when: it streams.

### [ ] S3. README section

- Depends on: S1, S2
- Document the CSV format.
- Accept when: the README has an "Export" section.

## Phase 2 — Later

### [ ] S4. Independent

- Depends on: none
- Accept when: done.
"""


class BuildTest(unittest.TestCase):
    def test_header_step_and_context(self):
        b = brief.build(PLAN, "S2", "docs/plan.md")
        self.assertTrue(b.startswith("# Brief: [ ] S2. Export endpoint\n"))
        self.assertIn("Plan: `docs/plan.md`", b)
        self.assertIn("- Verify: `npm test`", b)
        self.assertIn("- K1. No new dependencies.", b)
        self.assertIn("- Accept when: it streams.", b)
        self.assertTrue(b.endswith("## Context\n\n(explorer pending)\n"))
        # Other steps' bodies stay out.
        self.assertNotIn("Document the CSV format", b)
        self.assertNotIn("Phase 1", b)

    def test_default_dependency_is_step_above(self):
        b = brief.build(PLAN, "S2", "p.md")
        self.assertIn("## Steps this one depends on\n\n[x] S1. Row serializer\n- Interfaces:\n"
                      "  - Produces: `toCsvRow(record): string`", b)
        self.assertNotIn("2026-12-20 done", b)

    def test_explicit_dependencies(self):
        b = brief.build(PLAN, "S3", "p.md")
        self.assertIn("[x] S1. Row serializer\n- Interfaces:", b)
        self.assertIn("[ ] S2. Export endpoint\n- (no Interfaces: line)", b)

    def test_no_dependencies(self):
        self.assertNotIn("depends on", brief.build(PLAN, "S1", "p.md"))
        b = brief.build(PLAN, "S4", "p.md")
        self.assertNotIn("depends on", b)
        self.assertIn("- Accept when: done.", b)
        self.assertNotIn("Phase 2", b)

    def test_unknown_step(self):
        self.assertIsNone(brief.build(PLAN, "S9", "p.md"))


class CliTest(unittest.TestCase):
    def run_cli(self, *args, cwd=None):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True,
                              encoding="utf-8", cwd=cwd)

    def test_default_path_in_git_dir(self):
        d = tempfile.mkdtemp(prefix="fa-brief-")
        subprocess.run(["git", "init", "-q"], cwd=d, check=True)
        with open(os.path.join(d, "plan.md"), "w", encoding="utf-8") as f:
            f.write(PLAN)
        r = self.run_cli("plan.md", "S2", cwd=d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "BRIEF: .git/fa-cycle/S2-brief.md\n")
        with open(os.path.join(d, ".git", "fa-cycle", "S2-brief.md"), encoding="utf-8") as f:
            self.assertIn("Export endpoint", f.read())
        st = subprocess.run(["git", "status", "--porcelain"], cwd=d, capture_output=True, text=True)
        self.assertEqual(st.stdout, "?? plan.md\n")

    def test_out_and_errors(self):
        d = tempfile.mkdtemp(prefix="fa-brief-")
        plan = os.path.join(d, "plan.md")
        with open(plan, "w", encoding="utf-8") as f:
            f.write(PLAN)
        out = os.path.join(d, "sub", "b.md")
        self.assertEqual(self.run_cli(plan, "S1", "--out", out).returncode, 0)
        self.assertTrue(os.path.isfile(out))
        self.assertEqual(self.run_cli(plan, "S9", "--out", out).returncode, 2)
        self.assertEqual(self.run_cli(plan, "one").returncode, 2)
        self.assertEqual(self.run_cli(plan, "S1", "--out").returncode, 2)
        self.assertEqual(self.run_cli(os.path.join(d, "none.md"), "S1").returncode, 2)

    def test_context_from_stdin_fills_once(self):
        d = tempfile.mkdtemp(prefix="fa-brief-")
        plan = os.path.join(d, "plan.md")
        with open(plan, "w", encoding="utf-8") as f:
            f.write(PLAN)
        out = os.path.join(d, "b.md")
        self.run_cli(plan, "S2", "--out", out)
        block = "CONTEXT:\nFILES:\n- app/export.py — change — the endpoint\nTEST COMMAND: pytest\n"
        r = subprocess.run([sys.executable, SCRIPT, plan, "S2", "--context", "-", "--out", out],
                           input=block.encode("utf-8"), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn(brief.PENDING, text)
        self.assertIn("## Context\n\nCONTEXT:\nFILES:\n- app/export.py — change", text)
        self.assertTrue(text.endswith("TEST COMMAND: pytest\n"))
        self.assertIn("Export endpoint", text)
        # A second fill finds no pending line and refuses.
        again = subprocess.run([sys.executable, SCRIPT, plan, "S2", "--context", "-", "--out", out],
                               input=block.encode("utf-8"), capture_output=True)
        self.assertEqual(again.returncode, 2)

    def test_context_without_block_and_missing_brief(self):
        d = tempfile.mkdtemp(prefix="fa-brief-")
        plan = os.path.join(d, "plan.md")
        with open(plan, "w", encoding="utf-8") as f:
            f.write(PLAN)
        out = os.path.join(d, "b.md")
        ctx = os.path.join(d, "ctx.txt")
        with open(ctx, "w", encoding="utf-8") as f:
            f.write("The explorer ran out of turns.\n")
        self.assertEqual(self.run_cli(plan, "S1", "--context", ctx, "--out", out).returncode, 2)
        self.run_cli(plan, "S1", "--out", out)
        self.assertEqual(self.run_cli(plan, "S1", "--context", ctx, "--out", out).returncode, 0)
        with open(out, encoding="utf-8") as f:
            self.assertIn("## Context\n\n" + brief.NO_CONTEXT + "\n", f.read())
        self.assertEqual(self.run_cli(plan, "S1", "--context").returncode, 2)

    def test_fill(self):
        b = brief.build(PLAN, "S1", "p.md")
        self.assertIsNone(brief.fill("no pending here\n", "CONTEXT:\n"))
        self.assertTrue(brief.fill(b, "").rstrip().endswith(brief.NO_CONTEXT))
        self.assertIn("\nCONTEXT:\nPITFALLS:\n- none\n", brief.fill(b, "\n\nCONTEXT:\nPITFALLS:\n- none\n\n"))


if __name__ == "__main__":
    unittest.main()
