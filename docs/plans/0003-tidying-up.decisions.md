# Decisions — 0003 — Tidying up after plan 0002

## S1 — stop the process group with SIGKILL, no SIGTERM first

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: SIGKILL; SIGTERM then SIGKILL after a grace period; SIGTERM only
- Choice: SIGKILL, to match `taskkill /F` on Windows
- By: auto
- Cost if wrong: edit stop_session and its test
- Date: 2026-12-24

## S1 — Ctrl+C during a session stops the session's whole process tree

- Class: C2
- Rule: rule 2 (code)
- Basis: code: plugins/fa-cycle/skills/run-plan/headless.py:127 (the old `subprocess.run` already killed the session on KeyboardInterrupt; keeping that rules out leaving it orphaned)
- Source: assumption
- Options: stop the group and re-raise; let the interrupt orphan the session
- Choice: stop the group and re-raise
- By: auto
- Cost if wrong: edit run_session's except branch
- Date: 2026-12-24

## S1 — ignore errors while stopping the group, then always wait

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: ignore ProcessLookupError/PermissionError and taskkill's exit code; report a failure to stop
- Choice: ignore, then proc.wait()
- By: auto
- Cost if wrong: edit stop_session
- Date: 2026-12-24

## S1 — taskkill output goes to DEVNULL

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: DEVNULL; capture and print
- Choice: DEVNULL
- By: auto
- Cost if wrong: one argument
- Date: 2026-12-24

## S1 — plugin version 0.2.5 -> 0.2.6

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "The plugin version in `plugins/fa-cycle/.claude-plugin/plugin.json` is bumped once for the branch, with the first step's commit."
- Source: assumption
- Options: 0.2.6 (patch); 0.3.0
- Choice: 0.2.6, a fix branch
- By: auto
- Cost if wrong: edit one line
- Date: 2026-12-24

## S1 — fake claude gets a `child` action; the test uses --timeout 2

- Class: C2
- Rule: rule 3 (test layout)
- Basis: code: plugins/fa-cycle/skills/run-plan/test_headless.py:56-58
- Source: assumption
- Options: new `child` key with --timeout 2; reuse --timeout 1
- Choice: new `child` key, --timeout 2
- By: auto
- Cost if wrong: edit the test
- Date: 2026-12-24

## S2 — fix the reviewer prompt, not the grader pattern

- Class: C3
- Rule: rule 4 (visible: every reviewer security finding now starts with the hole's name; the spec allows either fix)
- Basis: spec: "Fix whichever is at fault, the grader's pattern or the reviewer's prompt, without making the check accept a review that doesn't name the injection."
- Source: assumption
- Options: keep the reviewer.md rule; undo it and widen the grader pattern
- Choice: keep the reviewer.md rule
- By: user
- Cost if wrong: revert a few lines of reviewer.md
- Date: 2026-12-24

## S2 — the new rule sits in reviewer.md, not the review-rubric skill

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "`plugins/fa-cycle/agents/reviewer.md` if the prompt is at fault"
- Source: assumption
- Options: reviewer.md Output section; review-rubric Finding format
- Choice: reviewer.md
- By: auto
- Cost if wrong: move one paragraph
- Date: 2026-12-24

## S2 — grader unit test lives in the case folder

- Class: C2
- Rule: rule 3 (test layout)
- Basis: spec: "Files: `plugins/fa-cycle/evals/reviewer-sqli/`"
- Source: assumption
- Options: evals/reviewer-sqli/test_flags_injection.py; scripts/
- Choice: the case folder
- By: auto
- Cost if wrong: move one file
- Date: 2026-12-24

## S2 — the test reads the grader's pattern with json.loads

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: json.loads of the quoted YAML value; a YAML parser dependency; hardcode the pattern
- Choice: json.loads
- By: auto
- Cost if wrong: edit the test's loader
- Date: 2026-12-24

## S2 — run the new grader test in the full verify, via S7

- Class: C3
- Rule: rule 4 (changes what the verify runs; outside S2's files)
- Basis: none
- Source: concern
- Options: widen S7 to add the suite to .claude/skills/verify/SKILL.md; leave the test out of verify
- Choice: widen S7
- By: user
- Cost if wrong: drop one bullet from S7
- Date: 2026-12-24

## S3 — Next block keeps next_ready and checks for a [~] step first

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: plugins/fa-cycle/skills/run-plan/headless.py:91-108 (same order)
- Source: assumption
- Options: keep next_ready with a [~] check; call headless.next_target; split next_ready in two
- Choice: keep next_ready with a [~] check
- By: auto
- Cost if wrong: swap a few lines for a call to next_target
- Date: 2026-12-24

## S3 — new test commits "chore(plan): start S4"

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/run-report/test_report.py:234-241
- Source: assumption
- Options: commit the marker change; no extra commit
- Choice: commit the marker change
- By: auto
- Cost if wrong: edit one test line
- Date: 2026-12-24

## S4 — shared module is named shared.py

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: name it shared.py; gitutil.py; common.py; git_helpers.py
- Choice: shared.py
- By: auto
- Cost if wrong: rename one file and its imports
- Date: 2026-12-24

## S4 — also remove the git() copies in tripwires.py, security_scope.py and verify.py

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "each pattern and helper is defined in one place only (a grep finds one definition)"
- Source: assumption
- Options: remove them; leave them
- Choice: remove them
- By: auto
- Cost if wrong: restore three small helpers
- Date: 2026-12-24

## S4 — one git() signature: git(*args, cwd=None, check=True)

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: plugins/fa-cycle/skills/run-plan/headless.py:58
- Source: assumption
- Options: cwd keyword; keep root as the first argument; per-module wrappers
- Choice: cwd keyword
- By: auto
- Cost if wrong: change the call sites again
- Date: 2026-12-24

## S4 — tripwires.py now reads git output as UTF-8

- Class: C3
- Rule: rule 4 (visible: TRIPWIRE lines with non-ASCII paths on Windows)
- Basis: code: plugins/fa-cycle/skills/run-plan/commits.py:120
- Source: assumption
- Options: keep UTF-8; add an encoding option to keep the old behaviour
- Choice: keep UTF-8
- By: user
- Cost if wrong: add one encoding argument
- Date: 2026-12-24

## S4 — shared pattern names STEP_COMMIT, BLOCK_COMMIT, PHASE_COMMIT

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: plugins/fa-cycle/skills/run-report/report.py:39
- Source: assumption
- Options: report.py's names; commits.py's names
- Choice: report.py's names
- By: auto
- Cost if wrong: rename three constants
- Date: 2026-12-24

## S4 — try_git moves to shared.py with a cwd keyword

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: move it; keep it in report.py
- Choice: move it
- By: auto
- Cost if wrong: move one function back
- Date: 2026-12-24

## S4 — brief.default_out keeps calling subprocess directly

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: leave it; switch it to try_git
- Choice: leave it
- By: auto
- Cost if wrong: swap one call
- Date: 2026-12-24

## S4 — add test_shared.py for the shared module

- Class: C2
- Rule: rule 3 (convention)
- Basis: convention
- Source: assumption
- Options: add tests; no new tests
- Choice: add tests
- By: auto
- Cost if wrong: delete one test file
- Date: 2026-12-24

## S5 — docstrings say other plans' decisions files are checked

- Class: C2
- Rule: rule 3 (convention)
- Basis: convention
- Source: assumption
- Options: update the docstrings; leave them
- Choice: update the docstrings
- By: auto
- Cost if wrong: edit two docstrings
- Date: 2026-12-24

## S5 — tripwires.py imports side_files the plain way, with no sys.path insert

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: plugins/fa-cycle/skills/run-plan/tripwires.py:17
- Source: assumption
- Options: plain import; add a sys.path.insert
- Choice: plain import
- By: auto
- Cost if wrong: add one line
- Date: 2026-12-24

## S5 — a decisions file with the plan's name in another folder is checked

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Use the plan's own decisions file everywhere, through `phase.side_files`"
- Source: assumption
- Options: check it; skip any file with the plan's decisions-file name
- Choice: check it
- By: auto
- Cost if wrong: compare by name instead of path
- Date: 2026-12-24

## S6 — the format block shows both heading forms, one under the other

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: docs/plans/0002-v1-implementation-plan.decisions.md:3
- Source: assumption
- Options: both headings in one block; a second example block for a phase entry; prose only
- Choice: both headings in one block
- By: auto
- Cost if wrong: edit a few lines of the format block
- Date: 2026-12-24

## S6 — a refiner split is logged under the old step's ID

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: docs/plans/0002-v1-implementation-plan.decisions.md:231
- Source: assumption
- Options: the old step's ID; the first new piece's ID; all the pieces' IDs
- Choice: the old step's ID
- By: auto
- Cost if wrong: edit one sentence
- Date: 2026-12-24

## S6 — "Refiner split" and "Phase review" added to the Sources of decisions list

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: add them to the list; change only the format block
- Choice: add them to the list
- By: auto
- Cost if wrong: remove two list items
- Date: 2026-12-24

## S6 — no Class/Rule guidance for the two new sources

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: no guidance; say split is C1 and phase review is C3
- Choice: no guidance
- By: auto
- Cost if wrong: add one sentence
- Date: 2026-12-24

## S7 — the README names the command once, then lists the five folders

- Class: C2
- Rule: rule 3 (not visible: the wording of a message, which still carries every folder)
- Basis: none
- Source: assumption
- Options: one command pattern plus the folder list; five full commands; a code block
- Choice: one command pattern plus the folder list
- By: auto
- Cost if wrong: rewrite four lines of the README
- Date: 2026-12-24

## S7 — the README keeps `python3`, the verify chain keeps `py.sh`

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: README.md:243-245, .claude/skills/verify/SKILL.md:13
- Source: assumption
- Options: `python3` in the README; the `py.sh` form in the README too
- Choice: `python3` in the README
- By: auto
- Cost if wrong: change one word in the README
- Date: 2026-12-24

## S7 — reviewer-sqli runs after run-report, before `scripts`

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: before `scripts`; at the end of the chain
- Choice: before `scripts`
- By: auto
- Cost if wrong: move one command in the chain
- Date: 2026-12-24

## S8 — the keep-and-add rule goes inside the "resume the paused step" clause

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: S8 Accept when
- Source: assumption
- Options: inside the clause; a separate sentence; a new sub-bullet
- Choice: inside the clause
- By: auto
- Cost if wrong: move one phrase
- Date: 2026-12-24

## S8 — the reason is worded "since notes are only added to"

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: plugins/fa-cycle/skills/plan-format/SKILL.md:54
- Source: assumption
- Options: "since notes are only added to"; no reason; quote plan-format
- Choice: "since notes are only added to"
- By: auto
- Cost if wrong: edit a few words
- Date: 2026-12-24

## S9 — the planted flaw is a duplicated helper plus a phase goal

- Class: C2
- Rule: rule 2 (spec basis)
- Basis: spec: S9 "a planted cross-step flaw (for example the same helper written twice in two steps)"; live first attempt passed with duplication alone
- Source: assumption
- Options: duplicated helper plus phase goal; duplication alone; differing error style
- Choice: duplicated helper plus phase goal
- By: auto
- Cost if wrong: rewrite the sample plan and rerun
- Date: 2026-12-24

## S9 — the sample is a new 2-step line-tools plan

- Class: C2
- Rule: rule 2 (code basis)
- Basis: code: plugins/fa-cycle/samples/headless/plan.md:16-27
- Source: assumption
- Options: new 2-step plan; reuse the word-counter sample
- Choice: new 2-step plan
- By: auto
- Cost if wrong: rewrite the sample plan
- Date: 2026-12-24

## S9 — the scratch repo starts on feat/line-tools

- Class: C2
- Rule: rule 3 (not visible)
- Basis: orchestrator's instruction; guard refuses commits on main
- Source: assumption
- Options: git init -b feat/line-tools; commit on main then switch
- Choice: git init -b feat/line-tools
- By: auto
- Cost if wrong: edit RUN.md setup
- Date: 2026-12-24

## S9 — the pause was answered A (add the step)

- Class: C2
- Rule: rule 2 (spec basis)
- Basis: spec: S9 "answer the pause, and let the added step run"
- Source: assumption
- Options: A add the step; B reject
- Choice: A
- By: auto
- Cost if wrong: rerun the sample
- Date: 2026-12-24
