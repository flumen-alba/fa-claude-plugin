# Live headless run where the phase review adds a step

A record of a real run of `plan.md` (next to this file) with
`skills/run-plan/headless.py`: real `claude -p` sessions, a throwaway git
repository outside this one, no terminal input. The phase review found the
planted cross-step flaw and proposed a fix step, so the run paused with a
`phase-review` question (exit 3). After the answer was written into the pause
file and the script was started again, the step was added at the end of the
phase as S3, built and committed, and the run ended with exit 0 and a clean
tree.

- Date: 2026-12-24
- Machine: Windows 11, Git Bash, Python 3.12, Claude Code 2.1.358
- Plugin: fa-cycle 0.2.6, loaded from this repository's working tree (the
  `flumen-alba` marketplace is a directory source pointing at this checkout;
  a probe session listed `fa-cycle:phase-reviewer` and `fa-cycle:explorer`,
  which the stale 0.2.0 cache doesn't have)
- Sessions: 5 (S1, S2, the phase 1 review up to the pause; the phase 1
  review again, S3), each one to a few minutes

## What is planted

S1 (`linecount.py`) and S2 (`longest.py`) are two commands that read their
input by the same rules, stated once in the plan's intro. Each step's
`Files:` names only its own command, so the S2 developer copies the reading
helper rather than editing S1's file. Under the phase heading, a goal that no
step carries out: the reading rules must live in one place by the end of the
phase. The step brief (`brief.py`) holds the plan's header and intro, not
text under a phase heading, so the developers don't get the goal handed to
them. The step reviewers may still read it in the plan (the S2 reviewer's
note cites it), and the phase reviewer reads the phase.

A first attempt had no phase goal, only the duplicated helper. The S2
reviewer recorded the copy as a Minor finding, and the phase reviewer, which
doesn't repeat a Minor finding a step's notes record, passed the phase with
`1 findings, added none` (the duplicated test harness, Minor). Two identical,
correct copies are Minor by the rubric's effect rule. With the phase goal,
the same copy leaves a stated goal of the plan unmet, which the phase
reviewer grades Important.

## Commands

`$FA` is this repository's checkout, `$RUN` an empty folder outside it.

Setup (the repository is created on the plan's branch, so the guard never
sees `main`; one commit, so preflight finds a clean tree):

```
cd "$RUN"
git init -q -b feat/line-tools
mkdir -p docs/plans
cp "$FA/plugins/fa-cycle/samples/headless-review/plan.md" docs/plans/0001-line-tools.md
printf '__pycache__/\n*.pyc\n' > .gitignore
git add -A
git commit -qm "chore: sample plan"
```

First run (stops at the pause):

```
python3 "$FA/plugins/fa-cycle/skills/run-plan/headless.py" docs/plans/0001-line-tools.md --timeout 2400
```

```
SESSION: S1 (session 1/2)
FINISHED: S1
SESSION: S2 (session 1/2)
FINISHED: S2
SESSION: phase 1 review (session 1/2)
PAUSED: answer the questions in docs/plans/0001-line-tools.pause.md, then run this script again
```

Exit code 3. Both steps were `[x]` and committed; no step was left `[~]`, and
the plan had no review line yet. The S2 commit had set `Status: Done`.

Answer, written into the file (no terminal prompt), and the second run:

```
sed -i 's/^- Answer:$/- Answer: A/' docs/plans/0001-line-tools.pause.md
python3 "$FA/plugins/fa-cycle/skills/run-plan/headless.py" docs/plans/0001-line-tools.md --timeout 2400
```

```
SESSION: phase 1 review (session 1/2)
FINISHED: phase 1 review
SESSION: S3 (session 1/2)
FINISHED: S3
DONE: no step is ready
```

Exit code 0. (On macOS, `sed -i ''` in place of `sed -i`.) The second
review session didn't review again: it logged the answer, added S3, wrote
the review line and committed. After S3 the phase was not reviewed a second
time (one fix wave).

## The pause file

`docs/plans/0001-line-tools.pause.md` as the review session wrote it, with
the answer filled in. The script had added `/docs/plans/0001-line-tools.pause.md`
to `.git/info/exclude`; the second run's review session deleted the file
after logging the answer.

```
# Paused — 0001 — Line tools

Write your answer after each `- Answer:` (a letter, or free text), then run the plan again.

## Q1. Phase 1 review: add a step that moves the reading rules into a shared module?

- Step: none
- Class: phase-review
- Question: Should the plan get a new step S3, "Move the reading rules into a shared module", to fix the finding of the phase 1 review?
- Context:
  - The review of phase 1 (range 1bbd6ca907e3..f1bce606b9ec, steps S1 S2) ended with VERDICT: FIX, one finding and one proposed step.
  - Finding 1 [Important] longest.py:5 — S2's `_read_lines` is an exact copy of S1's at linecount.py:5, and the `OSError` handling is copied too (longest.py:16, linecount.py:16). The Phase 1 goal that the reading rules "live in one place" is therefore unmet, and the next plan's `#` change would not reach both commands at once — move the reading rules, including the error message, into one shared module that both commands import, with its own unit tests.
  - Proposed step title: Move the reading rules into a shared module
  - Fixes: 1
  - Files: `linereader.py`, `test_linereader.py`, `linecount.py`, `longest.py`
  - Accept when: `linereader.py` has `read_lines(file: str) -> list[str] | None`, which returns the kept lines by the plan's reading rules, or on `OSError` prints `error: cannot read <file>` to stderr and returns `None`; `linecount.main` and `longest.main` both call it and return 1 when it returns `None`, and an empty list is still a success (`linecount` prints `0`, `longest` prints nothing, both return 0); neither command file contains `open(`, `splitlines`, `rstrip`, `except OSError` or the `cannot read` text; `test_linereader.py` checks the returned lines for a file with a BOM, CRLF line endings, trailing spaces, a line of only spaces and an empty line, `[]` for an empty file, and `None` plus the stderr line for a missing file; `test_linecount.py` and `test_longest.py` pass unchanged; `python3 -m unittest discover -q` passes.
- Options:
  - A: Add the step as S3 at the end of phase 1 — meets the phase goal before the next plan starts; costs one more step.
  - B: Reject it and keep the two copies — no more work now; the phase goal stays unmet and the next plan must change both files.
- Recommendation: A — the plan names the single location as the outcome of this phase, and the next plan depends on it.
- Answer: A
```

The answer as logged in `docs/plans/0001-line-tools.decisions.md`:

```
## Phase 1 — Add S3 to move the reading rules into a shared module

- Class: C1
- Rule: 1 (project structure: moves code across modules)
- Basis: spec: "By the end of this phase the reading rules above live in one place"
- Source: phase review
- Options: add the step as S3 at the end of phase 1; reject it and keep the two copies
- Choice: add the step as S3
- By: user
- Cost if wrong: inline one helper back into two commands and delete the shared module
- Date: 2026-12-24
```

The other decisions were C2, taken without a question: S2 copied the helper
(its `Files:` lists only `longest.py` and its test), S2 measures length with
`len`, S3 uses `import linereader`.

## Final plan

```
- Status: Done
## Phase 1 — Line tools
- Phase review: 2026-12-24 1bbd6ca907e3..f1bce606b9ec — 1 findings, added S3
  - [Important] longest.py:5 — S2's `_read_lines` is an exact copy of S1's at linecount.py:5, ... — added S3
### [x] S1. Count lines
### [x] S2. Longest line
### [x] S3. Move the reading rules into a shared module
```

S3 as the review session added it (its `Accept when:` is the proposed one,
quoted in the pause file above), with the notes of its run:

```
### [x] S3. Move the reading rules into a shared module

- Value: phase 1 review: [Important] longest.py:5 — S2's `_read_lines` is an exact copy of S1's ...
- Add `linereader.py` with `read_lines(file)`, holding the plan's reading rules and the `error: cannot read <file>` message, with its own unit tests. Make `linecount.py` and `longest.py` import it, and remove their own copies.
- Depends on: none
- Files: `linereader.py`, `test_linereader.py`, `linecount.py`, `longest.py`
- Accept when: ...
- Notes:
  - from phase 1 review 2026-12-24
  - refiner: READY 2026-12-24
  - security: skipped
  - done 2026-12-24: 0 rounds, 1 decisions (asked 0, auto 1)
```

The review commit set `Status:` back from `Done` to `In progress` (with S3
`[ ]` under it); the S3 commit set it to `Done` again.

## Commits

`git log --format='%h %s%n%b' 1bbd6ca..feat/line-tools`, newest first:

```
46e6f8b refactor(linereader): Move the reading rules into a shared module (S3)
Rounds: 0
Decisions: asked 0, auto 1
Security: skipped

b406277 docs(plan): phase 1 review

f1bce60 feat(longest): Longest line (S2)
Rounds: 0
Decisions: asked 0, auto 2
Security: skipped

bbb3730 feat(linecount): Count lines (S1)
Rounds: 0
Decisions: asked 0, auto 0
Security: skipped
```

One commit per step, each with its code, tests, plan and decisions file; the
review commit holds only the plan and decisions files. S3's commit adds
`linereader.py` and `test_linereader.py` and shrinks both commands. No stash,
no blocked step; `git status` is clean at the end, and
`python3 -m unittest discover -q` passes on the final tree.

## What the run showed

- The `phase-review` pause works live: the review session wrote the pause
  file with `Class: phase-review`, left no step `[~]` and no review line, and
  `headless.py` exited 3.
- On the rerun, `headless.py` picked the phase review again (the pause names
  no step), and that session added the approved step at the end of the
  phase with the next free number, wrote the review line with `added S3`, and
  set `Status:` back to `In progress`. The next session built S3 like any
  other step.
- A duplicated helper alone doesn't make a phase review propose a step: the
  step reviewer already records it as Minor, and the phase reviewer doesn't
  repeat it. The phase review adds steps for a cross-step problem with a real
  effect, here a phase goal no step met.
