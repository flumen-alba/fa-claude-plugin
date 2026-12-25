# 0003 — Tidying up after plan 0002

- Date: 2026-12-24
- Status: Done
- Source: [0002 — v1 implementation plan](0002-v1-implementation-plan.md) (leftover concerns and Minor findings)
- Plugin: `fa-cycle` (`plugins/fa-cycle/`)
- Verify: from .claude/skills/verify/SKILL.md
- Branch: `fix/tidying-up`

## How to read this plan

- These are the small things left open when plan 0002 finished: two that affect whether runs can be trusted, five tidy-ups from the phase 2 review, and two things never checked live.
- Every change must keep working on both Windows and macOS.
- The plugin version in `plugins/fa-cycle/.claude-plugin/plugin.json` is bumped once for the branch, with the first step's commit.

## Phase 1 — Runs you can trust

- Phase review: 2026-12-24 20bd6ba774ca..7a2f2f25dbd2 — 0 findings, added none

### [x] S1. Stop the whole session when the headless timeout is up

- Value: on Windows `claude` is a `.cmd` shim, so `--timeout` stops only the shim and the real session keeps running (plan 0002, S20 concern).
- In `run_session`, start the session in its own process group (`start_new_session=True` on macOS/Linux, `CREATE_NEW_PROCESS_GROUP` on Windows). On timeout, stop the whole group: `os.killpg` on macOS/Linux, `taskkill /T /F /PID <pid>` on Windows. Then wait for it to exit.
- Depends on: none
- Files: `plugins/fa-cycle/skills/run-plan/headless.py`, `plugins/fa-cycle/skills/run-plan/test_headless.py`, `plugins/fa-cycle/.claude-plugin/plugin.json`
- Accept when:
  - a test whose fake `claude` starts a child process that sleeps finds no child still running after the timeout, on the OS it runs on
  - the timeout still counts as one failed session for the step, as before
  - the existing headless tests still pass
- Notes:
  - refiner: READY 2026-12-24
  - concern: only run on Windows; the macOS/Linux branch (start_new_session + os.killpg) has not been run
  - concern: the full eval failed once on phase-clean and passed when rerun alone (model inconsistency); the gate could fail on it again
  - concern: proc.wait() after the kill has no timeout, so a process that cannot be stopped would hang the script
  - security: ran
  - done 2026-12-24: 0 rounds, 6 decisions (0 asked, 6 auto)

### [x] S2. Make the reviewer-sqli eval reliable

- Value: the eval sometimes misses its `flags-injection` check and fails the full verify for no real reason (plan 0002, S20, S25 and S26 concerns).
- Find out why: run the case several times and compare the reviewer's wording on the failed runs with the `flags-injection` pattern. Fix whichever is at fault, the grader's pattern or the reviewer's prompt, without making the check accept a review that doesn't name the injection.
- Depends on: none
- Files: `plugins/fa-cycle/evals/reviewer-sqli/`, and `plugins/fa-cycle/agents/reviewer.md` if the prompt is at fault
- Accept when:
  - the cause is written in the step's notes
  - the reviewer-sqli case passes 5 runs out of 5
  - a review that doesn't mention SQL injection still fails the check
- Notes:
  - refiner: READY 2026-12-24
  - cause: before b79fe53 the grader wanted "injection" and missed "can inject SQL" (about 9 of 45 runs). Since then 1 failure in 33 runs; its wording is lost (the trace was deleted), so the rest is inferred, not observed: the reviewer prompt never required naming the class of a hole, and some Critical lines described only the mechanism. Fix: reviewer.md now makes a security finding start with the hole's name; the grader pattern is unchanged. 13/13 passed before, 5/5 after.
  - concern: after the change, 4 of 5 runs graded the f-string slug query Important instead of Minor; the reviewer may be noisier on other diffs
  - concern: 5/5 runs do not prove reliability at the old rate of about 1 failure in 33 runs
  - security: skipped
  - minor: plugins/fa-cycle/evals/reviewer-sqli/test_flags_injection.py:3 — the new grader test is not run by any verify `Test:` line, and the docstring's `python3` command doesn't work on many Windows machines (verify part covered by S7)
  - done 2026-12-24: 0 rounds, 5 decisions (2 asked, 3 auto)

## Phase 2 — Tidy-ups from the phase 2 review

- Phase review: 2026-12-24 6228692afb95..f20cfbd73117 — 3 findings, added none
  - verify.py:66 keeps its own `side_files` instead of calling `phase.side_files` — minor
  - report.py:86 copies the "what comes next" order instead of reusing `headless.next_target` — minor
  - README.md:225 unit tests line says `python3`, which fails on many Windows machines; point at `py.sh` or mention `python`/`py` — minor

### [x] S3. Run report uses phase.py for the pending phase review

- `run-report/report.py` has its own copy of the "which phase is due for review" logic in `pending_review`. Use `phase.phase_states` instead, as `headless.py` does.
- In the report's "what comes next", put a `[~]` step ahead of a pending phase review, which is the order run-plan works in.
- Depends on: none
- Files: `plugins/fa-cycle/skills/run-report/report.py`, `plugins/fa-cycle/skills/run-report/test_report.py`
- Accept when:
  - `pending_review` is gone and the report gets the phase from `phase_states`
  - a test with a `[~]` step and a finished, unreviewed phase shows the `[~]` step first
- Notes:
  - refiner: READY 2026-12-24
  - security: skipped
  - minor: plugins/fa-cycle/skills/run-report/report.py:360 — the `(" (in progress)" if marks[nxt] == "~" else "")` suffix in the `elif nxt` branch can no longer run, because the new first branch already handles every `[~]` step — drop the conditional and print `NEXT: {nxt} {title}` there
  - done 2026-12-24: 0 rounds, 2 decisions (0 asked, 2 auto)

### [x] S4. One shared module for the commit patterns and git helpers

- The commit-subject patterns, `take()` and `git()` are copied in `commits.py`, `phase.py`, `brief.py`, `headless.py` and `report.py`. Move them to one module in `run-plan` and import them from it.
- Depends on: none
- Files: `plugins/fa-cycle/skills/run-plan/*.py`, `plugins/fa-cycle/skills/run-report/report.py`
- Accept when:
  - each pattern and helper is defined in one place only (a grep finds one definition)
  - every unit suite passes unchanged
- Notes:
  - refiner: READY 2026-12-24
  - security: ran
  - minor: plugins/fa-cycle/skills/run-plan/headless.py:285 — `main()` still has its own inline copy of the `take()` logic for `--timeout` (find the flag, check for a value, `del args[i:i + 2]`). The spec names `headless.py` as holding a `take()` copy. — Use `take(args, "--timeout")` and keep the digit check after it.
  - minor: plugins/fa-cycle/skills/run-plan/brief.py:118 — `default_out()` still runs git through its own `subprocess.run`, not the shared helper. — Use `try_git("rev-parse", "--git-path", ...)` from `shared`.
  - done 2026-12-24: 0 rounds, 8 decisions (1 asked, 7 auto)

### [x] S5. One rule for which file is the decisions file

- `verify.py` and `phase.py` treat only `<plan>.decisions.md` as the decisions file. `tripwires.py` and `security_scope.py` treat any `*.decisions.md` as one. Use the plan's own decisions file everywhere, through `phase.side_files`.
- Depends on: none
- Files: `plugins/fa-cycle/skills/run-plan/tripwires.py`, `plugins/fa-cycle/skills/run-plan/security_scope.py`, their tests
- Accept when:
  - a change to another plan's `.decisions.md` is checked by the tripwires and by security scope like any other file
  - the plan's own decisions file is still left out
- Notes:
  - refiner: READY 2026-12-24
  - security: ran
  - done 2026-12-24: 0 rounds, 3 decisions (0 asked, 3 auto)

### [x] S6. Decisions log records the phase and the source

- The decisions log format in `decision-policy/SKILL.md` has no `Phase <n>` heading. It also has no `Source:` value for a refiner split or for approving phase-review steps. Add both, and make run-plan write them.
- Depends on: none
- Files: `plugins/fa-cycle/skills/decision-policy/SKILL.md`, `plugins/fa-cycle/skills/run-plan/SKILL.md`
- Accept when: the format shows a phase heading and lists `refiner split` and `phase review` as `Source:` values, and run-plan's split and phase-review sections say to log with them.
- Notes:
  - refiner: READY 2026-12-24
  - security: ran
  - minor: decision-policy/SKILL.md:50 — the new `refiner split` and `phase review` sources say "always asked" but not which `Class:` and `Rule:` to log
  - minor: decision-policy/SKILL.md:66 — the template stacks `## S<n>` and `## Phase <n>` in one code block, which could read as one entry with two headings
  - done 2026-12-24: 0 rounds, 4 decisions (0 asked, 4 auto)

### [x] S7. README lists every unit test suite

- The README's unit tests line lists only the hooks and run-plan suites. Add write-plan and run-report.
- Also add the `plugins/fa-cycle/evals/reviewer-sqli` suite (from S2) to the unit-test command in `.claude/skills/verify/SKILL.md`, so the full verify runs it (user's answer in S2).
- Depends on: none
- Files: `README.md`, `.claude/skills/verify/SKILL.md`
- Accept when: every folder with `test_*.py` files under `plugins/fa-cycle` is in the README's unit tests line and in the verify skill's unit-test command, and each listed command runs.
- Notes:
  - refiner: READY 2026-12-24
  - security: skipped
  - done 2026-12-24: 0 rounds, 3 decisions (0 asked, 3 auto)

## Phase 3 — Things never checked live

- Phase review: 2026-12-24 80e83012ad65..86b2ca02a663 — 1 findings, added none
  - samples/headless/RUN.md:202 still says the phase-review-adds-steps path is covered only by unit tests and that run-plan doesn't say whether the `paused` line stays; both are out of date after S8 and S9 — minor

### [x] S8. A resumed step keeps its "paused" note

- Value: plan-format says notes are only added to and never rewritten. A resumed step currently replaces its `paused` line with a `resumed` one.
- In run-plan's one-step mode, keep the `paused <date>: …` line when the step resumes and add a `resumed <date>: <question IDs> answered` line under it.
- Depends on: none
- Files: `plugins/fa-cycle/skills/run-plan/SKILL.md`
- Accept when: the "Rerun with answers" part of one-step mode says to add the `resumed` line and keep the `paused` line.
- Notes:
  - refiner: READY 2026-12-24
  - security: skipped
  - done 2026-12-24: 0 rounds, 2 decisions (0 asked, 2 auto)

### [x] S9. Live headless run where a phase review adds steps

- Value: a phase review that proposes steps, so a headless run pauses to ask, has been unit-tested but never run for real.
- Add a sample plan with a planted cross-step flaw (for example the same helper written twice in two steps), run it with `headless.py` in a scratch repo, answer the pause, and let the added step run.
- Depends on: S8
- Files: `plugins/fa-cycle/samples/headless-review/plan.md`, `plugins/fa-cycle/samples/headless-review/RUN.md`
- Accept when:
  - the first run stops with exit 3 and a pause file with a `phase-review` question
  - after the answer, the approved step is added at the end of the phase and gets built, and the run ends with exit 0
  - `RUN.md` records the sessions, the commits and the exit codes
- Notes:
  - refiner: READY 2026-12-24
  - security: skipped
  - concern: a duplicated helper alone gets no step added: the step reviewer grades it Minor and the phase reviewer skips Minor findings already in step notes (phase-reviewer.md:26); the sample needed a phase goal to make it Important
  - concern: RUN.md records the second (successful) attempt; the first attempt, which passed with added none, is described in prose only
  - minor: RUN.md:34 says developers and step reviewers never see text under a phase heading, but the S2 step reviewer's note cites the Phase 1 goal; only the brief leaves it out — narrow the sentence to the brief
  - done 2026-12-24: 0 rounds, 4 decisions (0 asked, 4 auto)

## Cleanup

- Cleanup: 2026-12-24 — 18 open, fixing none (done by hand: 12 fixed, 6 dropped)
  - S1 concern: only run on Windows; the macOS/Linux branch (start_new_session + os.killpg) has not been run — dropped (needs a run on macOS)
  - S1 concern: the full eval failed once on phase-clean and passed when rerun alone (model inconsistency); the gate could fail on it again — dropped (fixed by S2's eval change)
  - S1 concern: proc.wait() after the kill has no timeout, so a process that cannot be stopped would hang the script — dropped here; fixed later on branch fix/kill-wait (stop_session waits at most 10 s, kills again, then goes on with a warning)
  - S2 concern: after the change, 4 of 5 runs graded the f-string slug query Important instead of Minor; the reviewer may be noisier on other diffs — dropped (noise only, no wrong grade)
  - S2 concern: 5/5 runs do not prove reliability at the old rate of about 1 failure in 33 runs — dropped
  - S2 minor: plugins/fa-cycle/evals/reviewer-sqli/test_flags_injection.py:3 — the new grader test is not run by any verify `Test:` line, and the docstring's `python3` command doesn't work on many Windows machines (verify part covered by S7) — fixed on fix/leftovers
  - Phase 2 minor: verify.py:66 keeps its own `side_files` instead of calling `phase.side_files` — fixed on fix/leftovers
  - Phase 2 minor: report.py:86 copies the "what comes next" order instead of reusing `headless.next_target` — fixed on fix/leftovers
  - Phase 2 minor: README.md:225 unit tests line says `python3`, which fails on many Windows machines; point at `py.sh` or mention `python`/`py` — fixed on fix/leftovers
  - S3 minor: plugins/fa-cycle/skills/run-report/report.py:360 — the `(" (in progress)" if marks[nxt] == "~" else "")` suffix in the `elif nxt` branch can no longer run, because the new first branch already handles every `[~]` step — drop the conditional and print `NEXT: {nxt} {title}` there — fixed on fix/leftovers
  - S4 minor: plugins/fa-cycle/skills/run-plan/headless.py:285 — `main()` still has its own inline copy of the `take()` logic for `--timeout` (find the flag, check for a value, `del args[i:i + 2]`). The spec names `headless.py` as holding a `take()` copy. — Use `take(args, "--timeout")` and keep the digit check after it. — fixed on fix/leftovers
  - S4 minor: plugins/fa-cycle/skills/run-plan/brief.py:118 — `default_out()` still runs git through its own `subprocess.run`, not the shared helper. — Use `try_git("rev-parse", "--git-path", ...)` from `shared`. — fixed on fix/leftovers
  - S6 minor: decision-policy/SKILL.md:50 — the new `refiner split` and `phase review` sources say "always asked" but not which `Class:` and `Rule:` to log — fixed on fix/leftovers
  - S6 minor: decision-policy/SKILL.md:66 — the template stacks `## S<n>` and `## Phase <n>` in one code block, which could read as one entry with two headings — fixed on fix/leftovers
  - Phase 3 minor: samples/headless/RUN.md:202 still says the phase-review-adds-steps path is covered only by unit tests and that run-plan doesn't say whether the `paused` line stays; both are out of date after S8 and S9 — fixed on fix/leftovers
  - S9 concern: a duplicated helper alone gets no step added: the step reviewer grades it Minor and the phase reviewer skips Minor findings already in step notes (phase-reviewer.md:26); the sample needed a phase goal to make it Important — fixed on fix/leftovers (the cleanup now collects such findings)
  - S9 concern: RUN.md records the second (successful) attempt; the first attempt, which passed with added none, is described in prose only — dropped
  - S9 minor: RUN.md:34 says developers and step reviewers never see text under a phase heading, but the S2 step reviewer's note cites the Phase 1 goal; only the brief leaves it out — narrow the sentence to the brief — fixed on fix/leftovers
