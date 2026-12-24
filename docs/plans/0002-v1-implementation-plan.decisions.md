# Decisions — 0002 — v1 implementation plan: plan-driven develop/review loop

## Phase 2 — add the review's three proposed fix steps

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; run-plan §10 asks the user)
- Basis: none
- Source: phase review
- Options: add S24 (gate finds real plan), S25 (block commit without decisions file), S26 (phase diff own plan only); add some; add none
- Choice: add all three as S24, S25, S26
- By: user
- Cost if wrong: three small extra steps
- Date: 2026-12-23

## Phase 1 — add the review's two proposed fix steps

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; run-plan §10 asks the user)
- Basis: none
- Source: phase review
- Options: add S27 (tripwire unit tests), S28 (README uninstall command); add one; add none
- Choice: add both as S27, S28
- By: user
- Cost if wrong: two small extra steps
- Date: 2026-12-23

## S27 — scratch plan has two Costly paths globs

- Class: C2
- Rule: rule 3 (test layout only)
- Basis: spec: "a file matching the plan's `Costly paths:` `src/api/**` gives `costly-path`"
- Source: assumption
- Options: `src/api/**` and `schema/*.json`; only `src/api/**`
- Choice: two globs, to also test comma splitting
- By: auto
- Cost if wrong: one test fixture line
- Date: 2026-12-23

## S27 — test the `costly_globs` and `match` helpers directly too

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/test_commits.py:11
- Source: assumption
- Options: subprocess and helper tests; subprocess tests only
- Choice: both
- By: auto
- Cost if wrong: a few extra tests
- Date: 2026-12-23

## S27 — remove scratch repos with addCleanup

- Class: C2
- Rule: rule 3 (test layout only)
- Basis: convention
- Source: assumption
- Options: `addCleanup(shutil.rmtree, ...)`; leave temp dirs as test_commits.py does
- Choice: addCleanup
- By: auto
- Cost if wrong: none
- Date: 2026-12-23

## S27 — developer skipped the eval run and the version bump

- Class: C2
- Rule: rule 2
- Basis: spec: "Files: plugins/fa-cycle/skills/run-plan/test_tripwires.py, plugins/fa-cycle/skills/run-plan/tripwires.py"
- Source: assumption
- Options: leave both to the orchestrator; developer runs evals and bumps plugin.json
- Choice: orchestrator runs the full verify and bumps the version at commit (plan rule: every step bumps `version`)
- By: auto
- Cost if wrong: none
- Date: 2026-12-23

## S28 — developer left the plugin version bump to the orchestrator

- Class: C2
- Rule: rule 3 (not visible; step only)
- Basis: code: commit c31d35c (S27 did not bump it either)
- Source: assumption
- Options: no bump in this step; bump the patch version
- Choice: no bump in this step (deferred as a minor finding on S27)
- By: auto
- Cost if wrong: none
- Date: 2026-12-23

## S24 — skip `.git` paths rather than follow the brief's `Plan:` line

- Class: C2
- Rule: rule 2
- Basis: spec: "Make `find_plan` skip files inside the git dir (or follow the brief's `Plan:` line)"
- Source: assumption
- Options: skip paths with a `.git` component; parse the brief's `Plan:` line; both
- Choice: skip paths with a `.git` component
- By: auto
- Cost if wrong: one helper
- Date: 2026-12-23

## S24 — a prompt naming only a brief gives no plan

- Class: C2
- Rule: rule 2 (the spec's "skip files inside the git dir" rules out using the brief as a fallback)
- Basis: spec: "Make `find_plan` skip files inside the git dir"
- Source: assumption
- Options: None (gate falls back or lets the stop through); accept the brief as a fallback plan
- Choice: None
- By: auto
- Cost if wrong: the gate skips a check that run-plan's own Verify still runs
- Date: 2026-12-23

## S24 — developer left the plugin version bump alone

- Class: C2
- Rule: rule 3 (not visible; step only)
- Basis: code: commits c31d35c and c3d807c (S27, S28 did not bump it)
- Source: assumption
- Options: no bump; bump to 0.2.1
- Choice: no bump (deferred as a minor finding on S27)
- By: auto
- Cost if wrong: none
- Date: 2026-12-23

## S25 — blocked commit reuses the §7 Done message file

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:126
- Source: assumption
- Options: `git rev-parse --git-path fa-cycle-commit-msg`; a separate file name; a temp file
- Choice: the same message file as §7 Done
- By: auto
- Cost if wrong: one sentence
- Date: 2026-12-23

## S25 — docs say the blocked message is the subject alone

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/commits.py:164-185
- Source: assumption
- Options: subject only, no body or trailers; "no trailers" as before
- Choice: subject only, no body or trailers
- By: auto
- Cost if wrong: one sentence
- Date: 2026-12-23

## S25 — developer left the plugin version bump alone

- Class: C2
- Rule: rule 3 (not visible; step only)
- Basis: code: S24, S27 and S28 did not bump plugin.json either
- Source: assumption
- Options: no bump; bump to 0.2.1
- Choice: no bump (deferred as a minor finding on S27)
- By: auto
- Cost if wrong: none
- Date: 2026-12-23

## S25 — explicit `git add` of the plan and decisions files before the block commit

- Class: C2
- Rule: rule 3 (orchestrator procedure; no output a user sees changes)
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:127 (round 1 review finding)
- Source: reviewer
- Options: `git add -- <plan> <decisions>` then the pathspec commit; `git add -N`; a narrow add and a commit without a pathspec
- Choice: `git add -- <plan> <decisions>` then the pathspec commit
- By: auto
- Cost if wrong: one sentence
- Date: 2026-12-23

## S26 — commits_for takes the plan path as a new first argument

- Class: C2
- Rule: rule 2
- Basis: code: phase.py diff() is the only caller
- Source: assumption
- Options: `commits_for(plan, steps)`; a pathspec list; filter inside `diff()`
- Choice: plan path as first argument
- By: auto
- Cost if wrong: a few lines in phase.py or its test
- Date: 2026-12-23

## S26 — plan pathspec made relative to cwd with os.path.relpath

- Class: C2
- Rule: rule 2
- Basis: code: phase.py existing excludes do the same
- Source: assumption
- Options: relative via `os.path.relpath`; the path as given; an absolute path
- Choice: relative via `os.path.relpath`
- By: auto
- Cost if wrong: a few lines in phase.py or its test
- Date: 2026-12-23

## S26 — second plan's commits come after the first plan's in the test, not interleaved

- Class: C2
- Rule: rule 2
- Basis: spec: RANGE covers only the second plan's commits (a range is contiguous)
- Source: assumption
- Options: second plan's commits after the first's; interleaved
- Choice: after the first plan's commits
- By: auto
- Cost if wrong: a few lines in phase.py or its test
- Date: 2026-12-23

## S26 — test helper commit() gets a plan_name='plan' parameter

- Class: C2
- Rule: rule 2
- Basis: none
- Source: assumption
- Options: `plan_name` parameter; a separate helper
- Choice: `plan_name="plan"` parameter
- By: auto
- Cost if wrong: a few lines in phase.py or its test
- Date: 2026-12-23

## S20 — design of the headless outer loop (refiner UNCLEAR questions)

- Class: C1
- Rule: rule 1
- Basis: none
- Source: refiner
- Options: `claude -p` or Agent SDK; pause file, Slack or both; headless mode in run-plan, outside control or a new orchestrator; allowed-tools list, sandboxed bypass or user flags
- Choice: `claude -p` from a stdlib Python script; pause file only; headless one-step mode in run-plan; allowed-tools list plus the guard hooks; 2 sessions per step cap, then `[!]` and go on; every asking stop pauses; fake-`claude` tests plus a recorded live 5-step run; inside `plugins/fa-cycle/`
- By: user
- Cost if wrong: rework of the S20 script and run-plan's headless mode
- Date: 2026-12-23

## S20 — refiner SPLIT into S20 (headless loop) and S29 (live run)

- Class: C1
- Rule: rule 1
- Basis: none
- Source: refiner
- Options: apply the split; run S20 as it is; block S20
- Choice: apply the split
- By: user
- Cost if wrong: one extra step and commit
- Date: 2026-12-24

## S20 — pause file kept out of git via .git/info/exclude

- Class: C1
- Rule: rule 1
- Basis: none
- Source: assumption
- Options: .git/info/exclude; add it to every skip list; delete it before each commit
- Choice: .git/info/exclude
- By: user
- Cost if wrong: a line in the user's .git/info/exclude; switching means changes in four scripts
- Date: 2026-12-24

## S20 — allowed tools include plain Bash

- Class: C1
- Rule: rule 1
- Basis: none
- Source: assumption
- Options: plain `Bash` with the guard hooks; Bash limited to patterns
- Choice: plain `Bash`, guard hooks as the limit
- By: user
- Cost if wrong: unattended sessions can run any shell command the guards allow
- Date: 2026-12-24

## S20 — a failed session is one whose target is not [x]/[!] and left no open pause; count kept in memory

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: count every session; store the count in the notes
- Choice: target not finished and no open pause, or nonzero exit or timeout
- By: auto
- Cost if wrong: a few lines in headless.py
- Date: 2026-12-24

## S20 — a phase review that fails twice stops the script with exit 1

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: stop; skip the review; write a skipped review line
- Choice: stop with exit 1
- By: auto
- Cost if wrong: a few lines in headless.py
- Date: 2026-12-24

## S20 — one-step mode does one step or one phase review per session and skips the reload stop

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: review plus a step in one session
- Choice: one target per session
- By: auto
- Cost if wrong: a few lines in SKILL.md
- Date: 2026-12-24

## S20 — exit codes 0/3/1/2 and an optional --timeout with no default

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: other codes; a default timeout
- Choice: 0 none ready, 3 paused, 1 failure, 2 usage
- By: auto
- Cost if wrong: a few lines in headless.py
- Date: 2026-12-24

## S20 — pause file format: one `## Q<k>.` section per question with an `- Answer:` line

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: YAML/JSON; a single answer block
- Choice: Markdown sections
- By: auto
- Cost if wrong: format change in headless.py and SKILL.md
- Date: 2026-12-24

## S20 — run-plan deletes the pause file after applying the answers

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: the script deletes it
- Choice: run-plan deletes it
- By: auto
- Cost if wrong: a few lines
- Date: 2026-12-24

## S20 — the script refuses to commit a block on main/master

- Class: C2
- Rule: rule 2
- Basis: spec
- Source: assumption
- Options: commit anyway
- Choice: refuse
- By: auto
- Cost if wrong: a few lines in headless.py
- Date: 2026-12-24

## S29 — sample is a stdlib word counter; the planted C1 is the stored file format

- Class: C2
- Rule: rule 2
- Basis: spec ("one planted C1 decision"); code: plugins/fa-cycle/skills/decision-policy/SKILL.md:16
- Source: assumption
- Options: a Costly paths tripwire; a new dependency
- Choice: JSON or CSV file format, asked through DECISION_NEEDED
- By: auto
- Cost if wrong: rewrite the sample plan and rerun it
- Date: 2026-12-24

## S29 — sample plan has no phase heading

- Class: C2
- Rule: rule 3
- Basis: none (inside the sample, avoids a phase-review session)
- Source: assumption
- Options: one phase
- Choice: no phase
- By: auto
- Cost if wrong: one heading in the sample plan
- Date: 2026-12-24

## S29 — sample plan's Verify is `python3 -m unittest discover -q`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/hooks/test_portability.py:22
- Source: assumption
- Options: a py.sh-style picker
- Choice: python3 -m unittest
- By: auto
- Cost if wrong: one line in the sample plan
- Date: 2026-12-24

## S29 — the sample run's pause answered with B (CSV)

- Class: C2
- Rule: rule 3
- Basis: none (the answer only shapes the recorded run)
- Source: assumption
- Options: A (JSON, the recommendation)
- Choice: B (CSV)
- By: auto
- Cost if wrong: rerun the sample
- Date: 2026-12-24

## S29 — run report's Review rounds shows `- none` when no step finished

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-report/report.py:44 (NONE, used by every empty section)
- Source: assumption
- Options: drop the line; "no step finished" text
- Choice: `- none`
- By: auto
- Cost if wrong: one line in report.py and its test
- Date: 2026-12-24

## S29 — run-plan sets `Status: Done` with the last step's `[x]`, inside its commit

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption (caught after the fact)
- Options: set it in 9 and leave it uncommitted; commit it separately in 9
- Choice: set it in 7, so the last step commit carries it
- By: user
- Cost if wrong: one sentence in run-plan SKILL.md
- Date: 2026-12-24

## S29 — RUN.md uses `$FA` and `$RUN` placeholders for local paths

- Class: C2
- Rule: rule 3
- Basis: convention (keeps local paths out of a committed file)
- Source: assumption
- Options: literal paths
- Choice: placeholders
- By: auto
- Cost if wrong: edit RUN.md
- Date: 2026-12-24
