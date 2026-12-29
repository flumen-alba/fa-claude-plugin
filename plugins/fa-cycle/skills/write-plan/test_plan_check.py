"""Tests for plan_check.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/write-plan"""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "plan_check.py")
sys.path.insert(0, HERE)
import plan_check  # noqa: E402

GOOD = """# 0007 — CSV export

- Status: Not started
- Verify: `npm test`
- Review focus:
  - quoting breaks on embedded newlines — a test with a newline in a field

## Phase 1 — Export

### [ ] S1. Row serializer

- Add `toCsvRow(record)` that quotes commas, quotes and newlines.
- Files: `src/export/csv.ts`, `src/export/csv.test.ts`
- Interfaces:
  - Produces: `toCsvRow(record: Record<string, unknown>): string`
- Run: `npm test -- csv`
- Expected: 4 passing
- Accept when: the tests cover quoting, empty values and unicode.

### [ ] S2. Export endpoint

- Add `GET /api/export.csv` streaming all records.
- Interfaces:
  - Consumes: `toCsvRow`
- Accept when:
  - a 10k-record export streams without loading all rows in memory

### [ ] S3. README section

- Depends on: S1
- Document the CSV format.
- Accept when: the README has an "Export" section with an example row.
- Notes:
  - 2026-12-20 the user said TBD on the wording, fine.
"""


def problems(text, root=None):
    root = root or tempfile.mkdtemp(prefix="fa-plan-")
    return plan_check.check(text, root)[1]


class CheckTest(unittest.TestCase):
    def test_good_plan(self):
        n, p = plan_check.check(GOOD, tempfile.mkdtemp())
        self.assertEqual((n, p), (3, []))

    def test_header(self):
        p = problems(GOOD.replace("- Status: Not started\n", ""))
        self.assertIn("header: no `- Status:` line", p)
        p = problems(GOOD.replace("Not started", "Draft"))
        self.assertTrue(any("Status `Draft`" in x for x in p), p)
        self.assertTrue(problems("no title\n" + GOOD)[0].startswith("line 1:"))

    def test_verify_line_or_skill(self):
        text = GOOD.replace("- Verify: `npm test`\n", "")
        self.assertIn("header: no `- Verify:` line and no .claude/skills/verify/SKILL.md", problems(text))
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, ".claude", "skills", "verify"))
        open(os.path.join(root, ".claude", "skills", "verify", "SKILL.md"), "w").close()
        self.assertEqual(problems(text, root), [])
        pointer = GOOD.replace("`npm test`", "from .claude/skills/verify")
        self.assertEqual(problems(pointer, root), [])
        self.assertTrue(any("no command in backticks" in x for x in problems(pointer)))

    def test_step_headings(self):
        p = problems(GOOD.replace("### [ ] S2.", "### [?] S2."))
        self.assertIn("S2: marker `[?]` is not one of [ ], [~], [x], [!]", p)
        p = problems(GOOD.replace("### [ ] S2.", "### [ ] S1."))
        self.assertIn("S1: the ID is used twice", p)
        p = problems(GOOD.replace("### [ ] S2. Export endpoint", "### [] S2 Export endpoint"))
        self.assertTrue(any(x.startswith("line ") and "bad step heading" in x for x in p), p)

    def test_accept_when(self):
        p = problems(GOOD.replace("- Accept when: the README has an \"Export\" section with an example row.\n", ""))
        self.assertIn("S3: no `Accept when:` line", p)
        p = problems(GOOD.replace("- Accept when:\n  - a 10k-record export streams without loading all rows in memory\n",
                                  "- Accept when:\n"))
        self.assertIn("S2: `Accept when:` is empty", p)

    def test_depends_on(self):
        p = problems(GOOD.replace("- Depends on: S1", "- Depends on: S9"))
        self.assertIn("S3: depends on S9, which is not in the plan", p)
        p = problems(GOOD.replace("- Depends on: S1", "- Depends on: S3"))
        self.assertIn("S3: depends on itself", p)
        p = problems(GOOD.replace("- Depends on: S1", "- Depends on: the first one"))
        self.assertIn("S3: `Depends on:` should list step IDs or say `none`", p)
        self.assertEqual(problems(GOOD.replace("- Depends on: S1", "- Depends on: none")), [])
        cyc = GOOD.replace("### [ ] S1. Row serializer\n", "### [ ] S1. Row serializer\n\n- Depends on: S3\n")
        p = problems(cyc)
        self.assertIn("S1: dependency cycle", p)
        self.assertIn("S3: dependency cycle", p)

    def test_interfaces(self):
        # S3 consumes S2's name but depends only on S1.
        text = GOOD.replace("- Depends on: S1\n", "- Depends on: S1\n- Interfaces:\n  - Consumes: `exportRoute`\n")
        text = text.replace("  - Consumes: `toCsvRow`\n", "  - Consumes: `toCsvRow`\n  - Produces: `exportRoute`\n")
        self.assertIn("S3: consumes `exportRoute` from S2 but does not depend on it", problems(text))
        # Consuming a name no step produces is existing code: fine.
        self.assertEqual(problems(GOOD.replace("Consumes: `toCsvRow`", "Consumes: `db.records`")), [])

    def test_run_expected_pair(self):
        p = problems(GOOD.replace("- Expected: 4 passing\n", ""))
        self.assertIn("S1: `Run:` and `Expected:` go together", p)

    def test_run_plan_cleanup_step_passes(self):
        path = os.path.join(HERE, "..", "run-plan", "SKILL.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        start = text.index("   ### [ ] S<next free number>. Clean up the open findings")
        step = textwrap.dedent(text[start:text.index("   ```", start)]).replace("S<next free number>", "S4")
        self.assertEqual(plan_check.check(GOOD + "\n## Cleanup\n\n" + step)[1], [])

    def test_size_mark(self):
        def sized(size, files="", marker=" "):
            return GOOD.replace(
                "### [ ] S3. README section\n\n- Depends on: S1\n- Document the CSV format.\n",
                f"### [{marker}] S3. README section\n\n- Size: {size}\n- Document the CSV format.\n"
                f"- Depends on: S1\n{files}")

        readme, package = "- Files: `README.md`\n", "- Files: `README.md`, `package.json`\n"
        self.assertEqual(problems(sized("light", readme)), [])
        self.assertEqual(problems(sized("small", readme)),
                         ["S3: `Size: small` is not `Size: light`, the only value"])
        self.assertEqual(problems(sized("light")),
                         ["S3: can't be `Size: light`: no path in backticks under `Files:`"])
        self.assertEqual(problems(sized("light", package)),
                         ["S3: can't be `Size: light`: dependency: package.json"])
        # The plan's own globs count too.
        costly = sized("light", readme).replace("- Review focus:", "- Costly paths: `README.md`\n- Review focus:")
        self.assertEqual(problems(costly), ["S3: can't be `Size: light`: costly-path: README.md"])
        # The path of a step that has started is settled; its value is still checked.
        for marker in "~x!":
            self.assertEqual(problems(sized("light", package, marker)), [])
            self.assertEqual(len(problems(sized("small", package, marker))), 1)

    def test_vague_words(self):
        p = problems(GOOD.replace("Document the CSV format.", "Document the CSV format and handle edge cases."))
        self.assertIn("S3: vague wording `handle edge cases`: say what to check instead", p)
        p = problems(GOOD.replace("quotes commas", "TBD"))
        self.assertTrue(any(x.startswith("S1: vague wording `TBD`") for x in p), p)
        # Quoted, or in notes: not flagged.
        self.assertEqual(problems(GOOD.replace("Document the CSV format.", "Reject a `TBD` line.")), [])


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True,
                              encoding="utf-8")

    def test_exit_codes(self):
        d = tempfile.mkdtemp()
        good, bad = os.path.join(d, "good.md"), os.path.join(d, "bad.md")
        with open(good, "w", encoding="utf-8") as f:
            f.write(GOOD)
        with open(bad, "w", encoding="utf-8") as f:
            f.write(GOOD.replace("- Depends on: S1", "- Depends on: S9"))
        r = self.run_cli(good, "--root", d)
        self.assertEqual((r.returncode, r.stdout), (0, "PLAN: 3 steps, 0 problems\n"))
        r = self.run_cli(bad, "--root", d)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.endswith("PLAN: 3 steps, 1 problems\n"), r.stdout)
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli(os.path.join(d, "missing.md")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
