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
