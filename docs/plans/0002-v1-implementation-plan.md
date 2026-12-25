# 0002 — v1 implementation plan: plan-driven develop/review loop

- Date: 2026-12-20
- Status: Done
- Source: [0001 — Agentic metaplan](0001-agentic-metaplan.md)
- Plugin: `fa-cycle` (`plugins/fa-cycle/`)
- Verify: from .claude/skills/verify/SKILL.md (since S13: plugin validation, unit tests, and the evals since S9)
- Branch: one branch per phase. Phase 1 is built on `feat/phase-1-mvp`, and you merge it into `main` through a PR when S7 passes (K9).

## How to read this plan

- Steps are listed in the order they will be built. Each step is one small change that can be released on its own.
- Order rules:
  1. Steps that make a minimum viable product (MVP) come before enhancements.
  2. Within each group, the most valuable steps come first.
  3. Skills, agents and the orchestrator are mixed, not grouped by type.
- Status markers: `[ ]` to do, `[~]` in progress, `[x]` done, `[!]` blocked.
- Every step ends with: `claude plugin validate .` passes, `version` in `plugins/fa-cycle/.claude-plugin/plugin.json` is bumped, this plan's status is updated, and one commit.
- This document follows the format defined in S1 (header, `Verify:` line, step IDs and markers), so later steps can test the loop on this plan. Each step's notes area is added when the loop first writes to it. Bring this header in line with S1 once S1 is done.

## Constraints (from 0001 §1)

- K1. The orchestrator runs in the **main session** as a skill. Subagents cannot start other subagents, so it can never be a subagent.
- K2. Subagents cannot ask the user questions. When a decision is needed, an agent stops and returns a `DECISION_NEEDED` block. The orchestrator decides or asks the user, then resumes the agent.
- K3. Whether a decision is costly to reverse is set by a **fixed list of rules**, not by the model's judgment. The model's confidence is only a tie-breaker. These are always costly to reverse:
  - schema changes
  - public API
  - new dependencies
  - auth and security
  - data migrations
  - structure that spans modules
- K4. A developer's claim that tests pass is not trusted. The orchestrator, or a hook, runs the tests itself before review and before committing.
- K5. The develop → review → fix cycle is capped at 3 rounds. If verify or review still fails after that, the step is marked `[!]` blocked, with the latest findings in its notes, and the run goes on (K13).
- K6. Subagents return short reports in a fixed format. The plan file holds the run's state, so a run can stop and resume.
- K7. The reviewer is independent:
  - It gets the step's spec and the diff in its prompt from the orchestrator. It never sees the developer's reasoning or conversation.
  - It may read the whole repo, but its tools are only Read, Grep and Glob. It has no Bash, so it can't change anything.
- K8. Within one run, fixes after a review or a failed verify go to the **same** developer agent, resumed with its context. After a run stops, that context is lost, so a `[~]` step is handed to a fresh developer along with the current diff (see S6).
- K9. Work happens on a feature branch or a worktree, never directly on `main`.
- K10. Fixed tasks (tests, lint, formatting, commits) are done by scripts or hooks, not agents.
- K11. Hooks must never affect sessions that aren't running `run-plan`. The plugin is installed for the whole user account, and plugin agents can't have their own hooks. So guards are scoped to the `run-plan` skill, and plugin-wide hooks match only `fa:` agents.
- K12. The decision policy does not trust the developer to report every decision. Three checks catch unreported costly decisions:
  - the developer must list its assumptions
  - fixed rules scan the diff for risky changes (tripwires)
  - the reviewer flags any it finds

  A decision caught after the fact is treated as C1: the user is asked. If the user approves, it is logged and the run continues. If the user rejects it, the developer is resumed to undo it.
- K13. Waiting, blocking and dependencies:
  - **Questions wait.** When the user must answer (C1, C3, or a decision caught after the fact), the run pauses until they do. In v1, "unattended" means unattended between questions. Running fully away from the keyboard comes with S20.
  - **A step becomes `[!]` blocked** in three cases, and the reason goes in its notes:
    - the 3-round cap is reached (K5)
    - `plan-refiner` returns `UNCLEAR` (from S11 on)
    - the developer returns `STATUS: BLOCKED`
  - **Dependencies.** A step may declare `Depends on: S2, S3`. A step without that line depends on the step before it. A step is ready when it is `[ ]` and every step it depends on is `[x]`. Steps that depend on a `[!]` step, directly or indirectly, are skipped.
  - **Unblocking.** The user fixes the cause, sets the step back to `[ ]`, and runs `run-plan` again.
- K14. Every step comes with tests:
  - unit tests for new or changed logic
  - integration tests when the step crosses a boundary, such as an API, a database, the file system or another module

  A plan's `Tests:` header line overrides this default (for example `unit + e2e`). Missing tests are an **Important** review finding.
- K15. How findings are handled:
  - **Minor findings never block a step.** They go into the step's notes.
  - **Disputes are decisions.** If the developer disputes a Critical or Important finding, the dispute goes through C1–C3: if the choice is costly, the user is asked; if it is cheap and clear, the orchestrator decides and logs it.

---

## Phase 1 — MVP: one plan, built step by step with review

Goal: `/fa-cycle:run-plan <plan.md>` builds every step of a small plan. Each step is developed, its tests are run, it is reviewed and fixed, and it is committed. Decisions are handled safely.

- Phase review: 2026-12-23 c0b16735a90c..37b1da079e3c — 5 findings, added S27, S28
  - [Important] run-plan/tripwires.py:37 the K12 tripwire script is the only run-plan script with no unit tests; dependency, schema, `Costly paths:`, verify-commands and the plan/decisions ignores are untested — added S27
  - [Important] README.md:51 the Uninstall section says `claude plugin install fa-general@flumen-alba` (from the split commit 89b824f) — added S28
  - [Minor] plan-format/SKILL.md example note `auto-decision (C2, 0.9)` still shows a confidence number, removed in S22 — minor
  - [Minor] run-plan/SKILL.md:77 and decision-policy/SKILL.md:47 say `decisions.md` instead of `<plan-name>.decisions.md` — minor
  - [Minor] run-plan/tripwires.py:43 `costly_globs`/`match` are rebuilt in security_scope.py:122-130, and tripwires' `git()` decodes without `encoding="utf-8"` — minor

### [x] S1. Skill `plan-format`

- Value: every other piece reads or writes the plan, so its format comes first.
- Build `plugins/fa-cycle/skills/plan-format/SKILL.md`. It defines:
  - the header: title, status, a `Verify:` line with the test command (it may chain linting, for example `npm test && npm run lint`), and an optional `Costly paths:` line, and an optional `Tests:` line. `Costly paths:` lists globs for public API or schema files, and the diff tripwires use it (K12). `Tests:` overrides the default kinds of tests (K14).
  - phases
  - step IDs (`S<n>`)
  - status markers
  - for each step: goal, deliverables and acceptance criteria
  - an optional `Depends on:` line for each step. Without it, the step depends on the step before it (K13).
  - a notes area for each step that the orchestrator writes to
  - optional per-step `Files:` (paths to create, modify, test) and `Interfaces:` (`Consumes:` / `Produces:` with exact names or signatures). The developer sees only its own step, so this is how it learns its neighbours' names.
  - a sizing rule: a step is the smallest unit with its own test cycle that a fresh reviewer can gate
  - a self-check for plan authors: no `TBD` or vague lines such as "handle edge cases"
- Include one short example plan.
- Accept when: this document follows the format, and a step can be found and updated by its ID alone.
- Notes:
  - 2026-12-20 from obra/superpowers `writing-plans`: `Files:`, `Interfaces:`, the sizing rule and the self-check come from there. Not taken for the MVP: its `Global Constraints` and `Review Focus` sections, TDD sub-steps inside each task, and a commit step written into each task (here the orchestrator commits, K10).
  - 2026-12-20 done: built `plugins/fa-cycle/skills/plan-format/SKILL.md`; this plan follows it (20 steps, each with `Accept when:`).

### [x] S2. Agent `developer`

- Value: it does the actual work in the loop.
- Build `plugins/fa-cycle/agents/developer.md`:
  - model `opus`; tools: Read, Edit, Write, Grep, Glob, Bash
  - builds exactly one step, including its tests, and runs them. The tests follow K14: the default, or the plan's `Tests:` line.
  - returns one fixed block, either `STATUS: DONE` (files changed, tests run with their results, and an `ASSUMPTIONS:` list of every decision it made without asking, which may be empty; see K12), `STATUS: DECISION_NEEDED` (the question, the options, its recommendation), or `STATUS: BLOCKED` (why it can't go on, such as missing access or a broken environment). See K2, K6 and K13.
  - must not commit, push or edit the plan file
- Accept when: called by hand on a sample step, it builds the step and returns the fixed block.
- Notes:
  - 2026-12-20 done: ran on a sample `slugify` step in a throwaway repo; returned `STATUS: DONE` with 6 passing tests and 3 assumptions (lowest confidence 0.7: non-ASCII letters become hyphens); git state and plan file untouched.

### [x] S3. Agent `reviewer`

- Value: the quality gate. Without it the loop is just "let the agent write code".
- Build `plugins/fa-cycle/agents/reviewer.md`:
  - model `opus`; tools Read, Grep and Glob only, with no Bash (K7)
  - input: the step's spec and the diff, passed in by the orchestrator. It may read the rest of the repo for context (K7).
  - output: findings, each with a severity (Critical, Important or Minor) and `file:line`, then a `VERDICT: PASS | FIX`
  - its checklist covers:
    - correctness against the step's acceptance criteria
    - **basic security**: injection, secrets in code, missing authorization checks, unsafe handling of input
    - **missing tests** under K14, which is an **Important** finding
    - a costly-to-reverse decision the developer didn't report, which is an **Important** finding (K12)
  - S14 later adds a deeper, focused security pass. This checklist stays as the baseline.
- Accept when:
  - it returns `FIX` on a diff with a planted bug, and `PASS` on a clean one
  - it flags a new dependency that the developer added without reporting it
  - it flags a planted SQL injection, and new logic that has no test
- Notes:
  - 2026-12-20 done: 4 fixture diffs on the sample slugify repo. Clean → PASS, no findings. Planted bug (`strip` → `lstrip`) → FIX, Critical. Unreported `unidecode` dependency → FIX, Important (plus missing tests). f-string/concatenated SQL with no tests → FIX, 2 Critical + 1 Important. Fixtures are throwaway; S9 turns them into eval suites.

### [x] S4. Orchestrator `run-plan` (one step)

- Value: the first working loop, from start to finish.
- Build the skill `plugins/fa-cycle/skills/run-plan/SKILL.md`, which runs in the main session (K1). For one step it:
  1. checks the work is on a feature branch, creating one if needed (K9)
  2. picks the first `[ ]` step and marks it `[~]`
  3. calls `developer`
  4. runs the plan's `Verify:` command itself (K4); if it fails, resumes the same developer with the output (K8)
  5. calls `reviewer`, passing it the spec and the output of `git diff`
  6. on `FIX` with Critical or Important findings, resumes the developer (disputes and Minor findings follow K15), at most 3 rounds, then marks the step `[!]` with the latest findings (K5)
  7. marks the step `[x]`, adds notes and commits
- For now a `DECISION_NEEDED` result always goes to the user.
- First, confirm that a finished subagent can be resumed with its context (K8). If it can't, every fix round starts a fresh developer with the diff, the findings and the step's notes.
- Accept when: a test plan with one step ends in one reviewed commit and the step marked `[x]`.
- Notes:
  - 2026-12-20 resume check: a finished developer resumed via SendMessage recalled its regex and test names with no tool use, so K8 holds; the fresh-developer fallback stays in the skill.
  - 2026-12-20 done: `/fa-cycle:run-plan` on a one-step `word_count` plan created `feat/plan` off `main`, verify passed, review PASS, one commit with the step `[x]`. The fix-round and `[!]` paths were not exercised; S7 should plant a failing step. Subagents launched in the background even when asked for foreground; harmless, the orchestrator waits.

### [x] S5. Skill `decision-policy` and the decision log

- Value: carries out C1–C3. The loop can keep running without taking architectural risks.
- Build `plugins/fa-cycle/skills/decision-policy/SKILL.md` with:
  - the rule list that marks a decision as costly to reverse (K3)
  - how to classify a decision as C1, C2 or C3
  - how to ask the user (AskUserQuestion)
  - the format of `decisions.md`, kept next to the plan: decision, options, choice, confidence, rule that applied, step
- Update `run-plan`:
  - C2 decides automatically and logs the decision; C1 and C3 ask the user.
  - After `DONE`, apply the K3 rules to the developer's `ASSUMPTIONS:` list.
  - Before review, run **diff tripwires**. Changes to any of these force a C1 question:
    - dependency manifests and lockfiles
    - schema or migration files
    - files matching `Costly paths:`

    This is a fixed check, not one the model judges (K10).
  - When a decision is caught after the fact, apply K12: ask, then log and continue, or resume the developer to undo it.
- Accept when:
  - a decision about a new dependency is always sent to the user, even when the developer didn't report it
  - a cheap naming decision is made automatically and logged
  - when the user rejects a decision caught after the fact, the developer undoes it before review
- Notes:
  - 2026-12-20 tripwires are `plugins/fa-cycle/skills/run-plan/tripwires.py`; script test flagged a lockfile, a migration and a `Costly paths:` file, and nothing on a clean tree.
  - 2026-12-20 done: run on a `regex`-dependency step. The developer asked first (C1, user chose built-in `re`), so the unreported-dependency path was covered by the script test, not live. A 0.7 underscore assumption went to the user (C3), was rejected, and the same developer undid it before review (1 round). Two cheap assumptions at ≥0.8 were logged as auto. Review PASS, one commit with `plan.decisions.md`.
  - Decisions file is named `<plan>.decisions.md`, not `decisions.md`, so several plans can share a folder.

### [x] S6. Orchestrator `run-plan` (whole plan, resumable)

- Value: long runs across many steps that pause only for your questions.
- Update `run-plan` so it:
  - picks the first **ready** step each time (K13), and stops when no step is ready (O6)
  - on start, resumes any `[~]` step it finds (K6, K8):
    1. starts a **fresh** developer
    2. gives it the step's spec, the current uncommitted diff and the step's notes
    3. tells it to continue the partial work or redo it, and to say which it chose
    4. then runs verify and review as usual, from round 1
  - skips `[!]` steps and every step that depends on them
  - writes a short report at the end (O7). It covers:
    - steps done
    - decisions made automatically
    - questions asked
    - blocked or skipped steps, with the reasons
    - tokens and time for each step
    - how to review and merge the branch
  - leaves the branch local at the end. It never pushes and never opens a PR; you do that yourself (K11 guard).
  - reloads the plugin when a committed step changed files under `plugins/fa-cycle/`, so the next step uses the new agents and skills. `/reload-plugins` is a built-in command, so if `run-plan` can't run it, it pauses and asks you to run it.
- Accept when:
  - stopping in the middle of a run and running again continues from the right step
  - a step that was resumed from a partial diff still ends in one reviewed commit
- Notes:
  - 2026-12-20 done: on a 4-step sample plan, one run resumed a `[~]` step from its uncommitted partial diff. The fresh developer redid the partial work and said so. Verify and review passed, and the step ended in one commit. The run then skipped S3, which depends on the `[!]` S2, built S4, and stopped with no step ready. The final report listed steps, rounds, time, tokens, auto decisions, skipped steps and how to review and merge.
  - Not tried live: stopping in the middle of a step and running again (the resumed `[~]` step was set up by hand), stashing a step that gets blocked during the run, and stopping for a plugin reload. S7 should cover them.
  - Found: Verify leaves cache output such as `__pycache__`, which `git add -A` would commit. Added a Stray-files rule: after Verify, untracked files the developer didn't list are deleted if they are build or cache output, and anything else is asked about as a decision.
  - Tokens come from the Agent tool's usage note, about 15k per developer call and 8k per reviewer call on this plan.
  - in a test plan where S1 is blocked, S2 depends on S1 and S3 doesn't, S3 is built, S2 is skipped, and the report says why

### [x] S7. MVP test run

- Value: shows the MVP works before anything is added.
- Write a sample plan with 3 steps in a throwaway repo and run it to the end.
- Record what failed in this plan, as new steps or as notes on existing steps.
- Accept when:
  - there are 3 reviewed commits, a `decisions.md`, a report, and no steps left unfinished
  - the report records tokens and time for each step, as the **baseline** for S16 and S17
- Notes:
  - 2026-12-20 done: a 3-step inventory plan (parse a line, load a file, text report) in a throwaway repo. 3 reviewed commits, `plan.decisions.md` with 9 entries (1 asked, 8 auto), final report, plan `Status: Done`.
  - Baseline: S1 65 s, ~25k tokens; S2 107 s wall time, ~45k tokens (3 agents: interrupted developer, resumed developer, reviewer); S3 48 s, ~25k tokens. A simple step costs about 25k tokens and 50–65 s, roughly 16k for the developer and 9k for the reviewer.
  - Worked: interrupting during S2 and rerunning picked S2 back up, the fresh developer kept the partial work, and S2 ended in one reviewed commit. A C3 assumption ("+3" accepted) was asked about after the fact. The stray-files rule removed `__pycache__` each time. There were no tripwire hits.
  - Problem 1: Esc stops the orchestrator but not a developer already running in the background, which can finish its edits afterwards. A quick rerun could then have two developers editing the same files. Fix: before resuming a `[~]` step, check that no developer from the earlier run is still running, and wait for it if one is.
  - Problem 2: the C2/C3 split depends on each developer's own confidence. The interrupted developer rated "skip blank lines" 0.7 (ask), and the developer that resumed the step rated it 0.8 (auto). Fix idea: when resuming, treat assumptions an earlier developer would have asked about as C3, and/or define what earns 0.8 in `decision-policy`.
  - Problem 3: the fix loop is still not tested live. No step got a FIX verdict, so fix rounds, the 3-round cap, `[!]` and stashing a step blocked during a run haven't run. These test steps were too easy. Next test run: plant a step whose obvious solution is wrong, or a reviewer-only requirement.
  - Problem 4: the plugin-reload stop is still not tested (no test step changed plugin files).

### [x] S27. Unit tests for the diff tripwires

- Value: phase 1 review: [Important] tripwires.py, the K12 safeguard, is the only run-plan script with no unit tests, so a regression would pass Verify silently
- Add `test_tripwires.py` covering each rule and the ignored files; change `tripwires.py` only if a test exposes a bug.
- Depends on: none
- Files: plugins/fa-cycle/skills/run-plan/test_tripwires.py, plugins/fa-cycle/skills/run-plan/tripwires.py
- Accept when: in a scratch git repo, the tests check that an uncommitted `package-lock.json` gives `TRIPWIRE: dependency`, `db/migrations/0001.sql` gives `schema`, a file matching the plan's `Costly paths:` `src/api/**` gives `costly-path`, and `.claude/skills/verify/SKILL.md` gives `verify-commands`; the plan file and `<plan>.decisions.md` give no hit; a clean tree prints `TRIPWIRES: none` and exits 0, and any hit exits 1; the tests run under `python -m unittest discover -s plugins/fa-cycle/skills/run-plan` and pass
- Notes:
  - from phase 1 review 2026-12-23
  - refiner: READY 2026-12-23
  - security: ran
  - minor: plugins/fa-cycle/.claude-plugin/plugin.json:1 — the plan's every-step rule ("version in plugin.json is bumped") is not done in this diff, and no run-plan script does it automatically — bump the patch version in plugin.json with this step's commit
  - 2026-12-23 done. `test_tripwires.py`: 19 tests (each rule, the plan/decisions ignores, clean tree, gitignored files, several hits, the helpers); `tripwires.py` unchanged. 0 rounds, 4 decisions (0 asked, 4 auto). Polish: no Format commands, tree unchanged since the passing check, so check not rerun.

### [x] S28. Fix the README uninstall command

- Value: phase 1 review: [Important] README's Uninstall section says `claude plugin install fa-general@flumen-alba`, so following it installs the plugin instead of removing it
- Change it to `claude plugin uninstall fa-general@flumen-alba`.
- Depends on: none
- Files: README.md
- Accept when: the Uninstall section has `claude plugin uninstall fa-cycle@flumen-alba` and `claude plugin uninstall fa-general@flumen-alba`, there is no `install` command under "## Uninstall", and `claude plugin validate .` passes
- Notes:
  - from phase 1 review 2026-12-23
  - refiner: READY 2026-12-23
  - security: skipped
  - concern: verify failed once on the `reviewer-sqli` eval (score 0.75, `flags-injection` regex missed); a README-only change cannot affect it, and a rerun of that case passed 3/3, so it was treated as a flaky eval, not a round
  - 2026-12-23 done. README Uninstall: `install` → `uninstall` for fa-general. 0 rounds, 1 decision (0 asked, 1 auto).

---

## Phase 2 — Enhancements, most valuable first

- Phase review: 2026-12-23 37b1da079e3c..b35ea3811643 — 8 findings, added S24, S25, S26
  - [Important] hooks/verify_gate.py:53 `find_plan` takes the step brief (`.git/fa-cycle/S<n>-brief.md`, listed first since S17) as the plan, so the gate's `{files}` lint also gets the plan and decisions files — added S24
  - [Important] run-plan/SKILL.md:127 the block commit always names the decisions file, which may not exist yet; §7 also skips the `commits.py message --blocked` check — added S25
  - [Important] run-plan/phase.py:108 `commits_for` matches `(S<n>)` subjects in all of `git log`, so a second plan's phase diff takes in the first plan's commits — added S26
  - [Minor] run-report/report.py:139 `pending_review` re-implements `phase.py status`, and report.py:356 puts a pending phase review ahead of a `[~]` step — minor
  - [Minor] run-report/report.py:38 commit-subject regexes, `take()` and `git()` are duplicated across commits.py, phase.py, brief.py and report.py — minor
  - [Minor] run-plan/verify.py:68 the decisions file is excluded as `<plan>.decisions.md` (verify.py, phase.py) but as any `*.decisions.md` (tripwires.py, security_scope.py) — minor
  - [Minor] decision-policy/SKILL.md:64 the log format has no `Phase <n>` heading and no `Source:` for refiner splits or phase-review approvals — minor
  - [Minor] README.md:164 the unit tests line lists only the hooks and run-plan suites, not write-plan and run-report — minor

### [x] S8. Compare with obra/superpowers

- Value: the MVP's real pain points now show which of superpowers' ideas are worth taking.
- Read its plan-execution and subagent-driven-development skills, and re-read `writing-plans`, against what went wrong in S7.
- Deliverable: `docs/research/0003-superpowers-notes.md`. No code.
- Accept when: each idea worth taking is recorded as a note on the step it changes, or as a new step.

- Notes: done 2026-12-20, see `docs/research/0003-superpowers-notes.md`. Problems 1–4 from S7 became S21–S23; other ideas are notes on S10, S16, S17, S18, S19.

### [x] S21. Guard against a second developer on resume

- Value: fixes S7 Problem 1. After Esc a background developer keeps writing, so a rerun can start a second one on the same files.
- Before calling the developer, `run-plan` writes the agent ID and start time into the step's notes (`in flight: <id> since <time>`) as soon as it has the ID.
- On resume of a `[~]` step that has an in-flight line: check whether that agent is still running (ListAgents). If it is, wait for it in bounded stretches and use its result. If it has finished, resume it with SendMessage instead of starting a fresh developer. Start a fresh one only if neither works.
- Found in testing (2026-12-20): ListAgents lists a subagent only while it runs. A finished one is not listed, but SendMessage to its ID still resumes it. So "not listed" means "try to resume", not "gone".
- Accept when: Esc during a developer, then an immediate rerun, ends with one developer's work, and no second developer is started while the first is live.
- Notes: done 2026-12-20, tested on a copy of the S7 sample plan. Still running: a rerun found the S4 developer running and waited; one developer, one commit. Finished: a rerun resumed the finished S3 developer by its ID and got its result again. Esc in the main prompt changes little, because agents run in the background and the orchestrator is usually idle; the real risk is any rerun while a developer is live. Follow-up: a rerun during review starts a new reviewer (harmless, wasted work); record the reviewer ID the same way.

### [x] S22. Stable decision classes

- Value: fixes S7 Problem 2. The developers' confidence numbers drift (0.7 vs 0.8 for the same choice), so the C2/C3 split is unstable.
- The developer reports facts for each assumption: what it chose, the alternatives, and what is affected (public API, data, dependencies, files outside the step). It gives no confidence number.
- `decision-policy` classifies from fixed rules on those facts. The orchestrator is the only decider. Every log entry gets `cost if wrong`.
- Add the `DONE_WITH_CONCERNS` and `NEEDS_CONTEXT` developer statuses (from superpowers) and say how `run-plan` handles each.
- Accept when: classifying the 9 S7 decisions twice, from two fresh developers' reports, gives the same classes.
- Notes:
    - 2026-12-20 done. Tested on two fresh copies of the S7 sample (S1–S3, one developer per copy per step): 12 shared decisions, all 12 the same class. Three rule refinements were made during that test (a cited quote must rule out every alternative; message wording is not visible; the orchestrator looks for a deciding phrase itself, whatever the basis label).
    - Retest on S4 with the rules frozen: 8 shared decisions, all 8 the same class. Rule 1 caught the whole-file rewrite of the inventory as C1 in both copies.
    - Open: two classes still rest on the orchestrator's reading of a quote (does "creates a line" cover creating a missing file). The orchestrator is the only classifier; an independent classifier was not tried.

### [x] S23. Fix-loop and stop-path test run

- Value: fixes S7 Problems 3 and 4. The fix loop, the 3-round cap, `[!]`, the blocked-step stash and the plugin-reload stop have never run.
- Make a throwaway sample plan with: a step whose first attempt the reviewer must reject (a planted spec requirement), a step that can't pass in 3 rounds, a step that depends on it, and a step that edits a file under the running plugin's folder (a copy pointed at by `--plugin-dir`).
- Record each round as a line in the step notes (`round R/3: <reason>`) so the result can be checked.
- Accept when: the FIX step finishes in more than one round; the impossible step ends `[!]` with its stash named and its dependent skipped; the reload stop fires with a final report.
- Try while here: after 2 rounds on the same developer, use a fresh developer on a stronger model for round 3 (superpowers rounds 4–5). Add a cap on re-dispatching a `BLOCKED` step.
- Notes:
    - 2026-12-20 done. Test repo `C:/code/fa-s23-test`, run in a session started with `--plugin-dir` on a plugin copy inside the repo (it replaces the installed fa-cycle for that session). A planted `gate.py` in `Verify:` passes while the notes say `in flight:` and fails once they say `last developer:`, so the rounds were deterministic.
    - Results: S1 done after 1 round; S2 ran 3 rounds (round 3 on a fresh developer) and ended `[!]` with its code in stash `fa-cycle: blocked S2`; S3 skipped; S4 changed the plugin copy and the run stopped for `/reload-plugins` with a final report. The rerun after reloading found nothing ready and reported S3 as skipped.
    - Added to run-plan: a `round R/3: <reason>` notes line per round; a fresh developer for round 3; a `blocked <date>` notes line, and a question before running a step that has been blocked twice.
    - Fixed after the test: the blocked commit was amended to add the stash name, which left the stash on a commit that was no longer on the branch. Now the stash name is written before the commit, so there's no amend.
    - Not done: a stronger model for round 3 (the developer already runs on Opus). The reviewer's FIX path was not forced; the gate only forces failed verifies.

### [x] S9. Plugin evals

- Value: catches regressions in the prompts. Without it, editing a prompt can quietly break an agent.
- Build `claude plugin eval` suites:
  - `reviewer`: the planted-bug, injection and missing-test diffs from S3, plus a clean diff
  - `developer`: a small sample step that must return a valid `DONE` block, including `ASSUMPTIONS:`
- Add the eval command to this plan's `Verify:` line.
- Accept when:
  - the evals pass on the current prompts
  - deliberately weakening the reviewer's checklist makes them fail
- Notes:
    - 2026-12-20 done. Five cases in `plugins/fa-cycle/evals/`: `reviewer-clean`, `reviewer-bug`, `reviewer-dep`, `reviewer-sqli` (the four S3 diffs, inline in the prompt) and `developer-done` (the slugify step, written into the workspace by a scaffold script). Graders are regex, `tool_used` and `file_exists` only: no LLM judge, so they're cheap and the same every time.
    - Current prompts: all five pass, 1 run each (~$0.77). At 3 runs each, the reviewer cases were 12/12; `developer-done` failed 1 of 3 on `block-sections` (a section missing from the final block), then passed 3/3 on a rerun. The failing reply wasn't kept, so it's unknown whether the developer or the relaying session dropped it. Watch for it.
    - Weakened copy (checklist cut to correctness only, security and tests gone from the severities): `reviewer-sqli` fails (injection not flagged), so the suite exits 1. `reviewer-dep` and the missing-tests grader still passed: the model flags those even without the checklist items, so they don't guard items 3 and 4 by themselves.
    - Per-item check (`evals/weaken.py`, deletes one checklist item at a time in a copy): all 5 items unguarded, 1 run each ($2.86). With one item gone, the Severity section and the model's own judgement still catch every planted problem. Guarding a single item would need cases that only that item can catch, e.g. a step whose text doesn't mention tests, or a grader that requires the dependency finding to be **Important**.
    - Limits: no shell on native Windows (the eval sandbox has no Windows backend), so the developer can't run tests in the eval and reports `DONE_WITH_CONCERNS`. The cases go through a relaying session that dispatches the agent; there's no field to target an agent directly.

### [x] S10. Skill `review-rubric`

- Value: makes reviews consistent and lets a second reviewer reuse them.
- Move the severity definitions and the checklist out of `reviewer.md` into `plugins/fa-cycle/skills/review-rubric/SKILL.md`. Preload it with `skills:` in the agent's frontmatter.
- Accept when: `reviewer` gives the same verdicts on the S3 test diffs.

- Notes (S8): add a scoped re-review for fix rounds, where the reviewer marks each open finding ADDRESSED or NOT ADDRESSED and doesn't review the whole diff again. The orchestrator re-grades severity by effect and never filters findings before review.
- Notes:
    - 2026-12-20 done. `review-rubric` holds the checklist, the severities (now "grade by effect", with missing tests and unreported costly decisions always at least Important), the finding format and the scoped re-review rules. `reviewer.md` keeps only its role, input modes and output block, and preloads `plan-format, review-rubric`.
    - Scoped re-review: run-plan snapshots the tree at each review with a throwaway index (`git read-tree --empty`, `add -A`, `write-tree`; no `rm`, which the safety check blocks) and writes `reviewed: <tree>` in the notes. Fix rounds send `Open findings:` and the diff between the two trees; the reviewer answers with a `CHECKED:` list (ADDRESSED / NOT ADDRESSED), reviews only the fix diff, and repeats unsolved findings. Full review on the first review, on a rerun without the open findings, and after round 3's fresh developer. Both diffs now leave out the decisions file too (K7).
    - Re-grading: kept with the reviewer, not the orchestrator. run-plan passes findings on unchanged and only a dispute (K15) drops one; letting the orchestrator lower a severity would let it overrule the gate.
    - Same verdicts: the four S3 cases passed 3/3 each after the move. New cases `reviewer-rereview-fixed` and `reviewer-rereview-open` passed 3/3 ($2.41 for all 18 runs). With the rubric cut to item 1 and the severity wording trimmed in a copy, `reviewer-sqli` failed 2/2, so the reviewer reads the rubric. `weaken.py` now edits the rubric; the per-item check wasn't rerun.
    - Not tested in a real `run-plan` fix round yet: the snapshot command was checked by hand in a scratch repo.

### [x] S11. Agent `plan-refiner`

- Value: most loop failures start with a vague step.
- Build `plugins/fa-cycle/agents/plan-refiner.md`:
  - read-only
  - checks that a step is small, clear and has acceptance criteria
  - returns `READY`, `SPLIT` (with suggested smaller steps) or `UNCLEAR` (with questions)
- Update `run-plan` to call it before the developer. Splitting a step changes the plan, so the user approves the split. `UNCLEAR` marks the step `[!]`, with the questions in its notes (K13).
- Accept when: a vague test step is flagged, and a clear one passes.
- Notes:
    - 2026-12-20 done. `agents/plan-refiner.md`: read-only, Sonnet, preloads `plan-format`. Four checks (checkable acceptance, no costly gaps, small, consistent with other steps); UNCLEAR wins over SPLIT; when unsure between READY and SPLIT it says READY. A SPLIT keeps the step's ID for the first piece and gives the others the next unused IDs.
    - run-plan: refines each newly picked step (not a resume), once; a `refiner:` notes line records the outcome so the step isn't refined again. UNCLEAR → `[!]` with the questions in the notes, committed like any block but with no stash. SPLIT → the user picks apply, keep as is or block; an applied split rewrites the plan in place and moves other steps' `Depends on:` the old ID to the last piece.
    - Evals `refiner-clear` (READY), `refiner-vague` (UNCLEAR with questions) and `refiner-big` (SPLIT into S2 and new IDs): 9/9 at 3 runs ($1.00).
    - Not tried in a real `run-plan` yet; the session must reload first to see the new agent.

### [x] S12. Hooks that enforce the rules

- Value: K4 and K9 are enforced by code, not only by prompts.
- Scope (K11): plugin agents ignore `hooks:` in their frontmatter, and the plugin is installed for every session. So:
  - **Run guards go in the `run-plan` skill's frontmatter.** A `PreToolUse` hook on Bash blocks `git push`, force operations and commits to `main`. Skill hooks are active only in the session running `run-plan`, so orchestrators running in parallel in other projects don't affect each other.
  - **The test check goes in `plugins/fa-cycle/hooks/hooks.json`.** A `SubagentStop` hook with matcher `^fa-cycle:developer$` runs the verify command and blocks the stop if the tests fail. It uses `stop_hook_active` to avoid looping forever. It never fires for any other subagent.
- First, check whether skill-frontmatter hooks also fire for tool calls made inside subagents. If they don't, the guards move to `hooks.json` and match on `agent_type`.
- Accept when:
  - a planted failing test stops the developer from finishing
  - `git push` is refused during a run
  - `git push` works normally in a session that isn't running `run-plan`
  - finishing a non-`fa-cycle` subagent triggers nothing
- Notes:
    - 2026-12-20 done. Checked first with a probe plugin: a skill's frontmatter hooks fire only for the main session's own tool calls, not inside the subagents it starts. Plugin hooks do fire there, with `agent_type` set (`<plugin>:<agent>`; `null` in the main session). So the guard is in both places: the `run-plan` frontmatter (main session, no filter) and `hooks/hooks.json` with `--fa-agents` (only `fa-cycle:*` subagents). `${CLAUDE_PLUGIN_ROOT}` works in skill hooks too.
    - `hooks/git_guard.py` refuses push, `reset --hard`, `clean -f`, forced checkout/switch, `checkout -- <path>`, worktree `restore`, `branch -D`, `rebase`, `filter-branch`, `update-ref -d`, `reflog expire`, `stash drop/clear`, `commit --amend`, and commits/merges on `main`/`master`. It looks inside `bash -c`/`sh -c`. It is a guard against slips, not a sandbox (eval or a script file get past it).
    - `hooks/verify_gate.py` (SubagentStop, `^fa-cycle:developer$`): on DONE or DONE_WITH_CONCERNS it finds the plan in the developer's first prompt (`agent_transcript_path`), runs `Verify:` through bash from the repo root, and blocks once with the last 60 lines. It lets the stop through on `stop_hook_active`, other statuses, or no plan found; run-plan's own Verify stays the backstop (K4).
    - Cost in other sessions (K11): the plugin-wide Bash hook uses `if` filters (`Bash(git *)`, `Bash(bash *)`, `Bash(sh *)`), so other commands start no process; a git command costs ~0.4 s of Python start-up.
    - Accept checks, live with `claude -p` in scratch repos with local bare remotes: planted failing test → the developer's DONE was blocked and it reported BLOCKED without touching the test ($0.27); `git push` after `/fa-cycle:run-plan` in the same session → refused, remote empty; `git push` in a plain session → pushed; a general-purpose subagent's push → pushed, no SubagentStop hook ran (debug log). The developer refuses to push by its own rule, so the subagent guard was checked with a scratch copy whose rule 4 was loosened: refused (also via `bash -c`), and `echo` started no hook. 17 unit tests: `python -m unittest discover -s plugins/fa-cycle/hooks`.
    - Not checked: whether the skill hook survives compaction or `/reload-plugins` mid-session.

### [x] S13. Skill `verify` (per project) plus lint and format

- Value: carries out O5 and moves the test command out of the plan header.
- In the plugin, write a template and convention for `verify`. Each project keeps its own copy in `.claude/skills/verify/` with its test, lint and format commands.
- Update `run-plan` to run lint and format, then verify again, before committing (K10). If no project `verify` exists, fall back to the plan's `Verify:` line.
- Accept when: a step with a style mistake is committed only after it is fixed.
- Notes:
    - 2026-12-20 done. Convention: a project's `.claude/skills/verify/SKILL.md` holds `- Test:`, `- Lint:` and `- Format:` lines, one backticked command each; `{files}` stands for the step's changed files. Template in `plugins/fa-cycle/templates/verify/SKILL.md`. This repo has its own (validate, unit tests, evals), and this plan's `Verify:` line now only points to it.
    - `skills/run-plan/verify.py` (`show`, `check`, `fix`) reads the project skill, else the plan's `Verify:` line. run-plan uses it in preflight, in 4, and for a new **polish** before each commit: `fix` (Format), then `check` again; a failure is a round. `fix` keeps the plan and decisions files as they were and reverts tracked files outside the step that the formatter touched (they were clean, so nothing is lost). The S12 gate hook now runs the same `check`.
    - The developer runs Test and Lint, but not Format (K10). A change to `.claude/skills/verify/` is a tripwire (`verify-commands`), so a developer can't weaken the checks unnoticed.
    - Accept check, live `/fa-cycle:run-plan` in a scratch repo with a stdlib lint (trailing whitespace, tabs) and formatter, and a planted mistake in `greet.py`, which the step edits: the developer saw lint fail and fixed it; polish ran `fix` and `check` (both PASS) and the commit has no mistake. 0 rounds, $0.90. The formatter fixing a mistake on its own is covered by unit tests (`test_verify.py`, 9 tests; gate 10 tests).
    - Cost: in this repo the developer gate now runs the evals too (as the old `Verify:` did).

### [x] S14. Agent `security-reviewer`

- Value: finds security issues that a general review misses, on risky steps.
- Build `plugins/fa-cycle/agents/security-reviewer.md` with a checklist: injection, secrets, authorization, unsafe dependencies. It uses the same output format as `reviewer`.
- Update `run-plan` to call it only when the diff touches risky areas, decided by file path and keyword rules.
- Accept when: a planted hardcoded secret is flagged, and an unrelated step skips it.
- Notes:
  - 2026-12-20 done: `skills/run-plan/security_scope.py` (path rules, secret and sink keyword rules on added lines, the plan's optional `Security paths:`, and an `<old-tree> <new-tree>` mode for fix diffs) decides whether the security reviewer runs; run-plan §5 calls it next to the reviewer, each reviewer re-checks its own open findings, and either FIX makes the verdict FIX. 9 unit tests (36 in all): a planted secret is flagged at its line, an unrelated slug step gives `SECURITY: skip`. Evals `security-secret` (hardcoded `sk-live` key → Critical, FIX) and `security-clean` (key from the environment → PASS) pass 2/2 ($0.77). Live run-plan on a scratch two-step plan: the unrelated S1 committed with `security: skipped`; S2 (an `api/` path with SQL) was flagged by the scope script, ran both reviewers side by side and committed with `security: ran`; the security reviewer passed it (bound parameter, with a test). Both steps passed in 0 rounds, $1.24 for the run. The rules over-trigger on purpose (a fake `"test-key"` in a test fires); a needless review costs about $0.20.

### [x] S15. Skill `commit-conventions`

- Value: a clean, predictable history with one commit per step.
- Build `plugins/fa-cycle/skills/commit-conventions/SKILL.md`: message format, how the step ID is referenced, and that each step is exactly one commit.
- Accept when: every commit in a test run follows the format.
- Notes:
  - 2026-12-20 done: subject `<type>(<scope>): <step title> (S<n>)` (at most 72 characters, scope required) plus `Rounds:`, `Decisions:` and `Security:` git trailers; a blocked step is `chore(plan): block S<n>`; other commits have no step ID and no trailers. `skills/run-plan/commits.py` checks a message before run-plan commits it (`message <file> --step S<n>`, then `git commit -F` from a file inside `.git`), and `range <start>..HEAD --plan <plan>` checks a run's history for the final report's `COMMITS:` line: the format, no step ID in two step commits, and that each step commit marks its step `[x]`. 15 unit tests (51 in all). Live run-plan on a scratch three-step plan (two code steps and one docs step): 3 commits (`feat(text)` ×2, `docs(readme)`), all with trailers, `COMMIT: 3 checked, 0 bad`, 0 rounds, $1.29. The orchestrator kept the titles' capitals, so the skill now says to use the title as written. A rule to lowercase the first letter would need judgement about names, which the script can't check. The orchestrator also skipped the `in flight:` line, because it waited for each developer in the foreground. That predates S15 and is harmless when nothing is interrupted.

### [x] S16. Skill `write-plan`

- Value: makes it quick to write new plans that the loop can run.
- Build `plugins/fa-cycle/skills/write-plan/SKILL.md`. It turns a goal or a PRD into a plan in the `plan-format` format, with small steps and acceptance criteria.
- Accept when: `plan-refiner` returns `READY` for at least 80% of the steps in a generated plan.

- Notes (S8): add `Review Focus` (likely failure modes, each with its test) to the plan header, `Files:` and `Interfaces:` to each step, and `Run:`/`Expected:` lines for verification.
- Notes:
  - 2026-12-22 done: `skills/write-plan/SKILL.md` (read the repo, ask only plan-shaping questions or list them under `## Assumptions`, write the plan, check it by script, then run `plan-refiner` on every step in parallel, apply SPLIT or answer UNCLEAR, at most two passes) and `plan_check.py`, which checks shape by script: header, headings and markers, `Accept when:`, `Depends on:` IDs and cycles, `Consumes:` names against the producing step's dependencies, `Run:`/`Expected:` pairs, vague words outside quotes and notes. 10 tests (61 in all). The S8 notes are in: `Review focus:` in the header and `Run:`/`Expected:` in steps (plan-format), the developer runs `Run:` and writes the `Review focus:` tests, and the rubric checks them. Evals 12/12.
  - Live run: a todo CLI goal (add, list `--all`, done, remove, `TODO_FILE`, README) in a scratch repo, non-interactive: a 5-step plan in 86 s, $0.70, 14 turns, `plan_check` 0 problems. A fresh `plan-refiner` per step gave 5/5 READY (bar: 80%). One plan of 5 steps is a small sample. Minor gap the refiner noted on S4: "share the error code with `done`" asks for a helper no step produces.

### [x] S17. Agent `explorer`

- Value: lower cost and better focus for the Opus developer.
- Build `plugins/fa-cycle/agents/explorer.md`: read-only, a cheaper model (`haiku` or `sonnet`). It returns a short brief: relevant files, patterns to follow, and pitfalls.
- Update `run-plan` to pass the brief to the developer.
- Accept when: on the S7 sample plan, the developer uses at least 25% fewer tokens than the S7 baseline, and the same reviews still pass.

- Notes (S8): pass a brief file (plan header, constraints, the step) instead of the plan path. The developer writes its long report to a file and returns a short final block. Name the model for every dispatch, by kind of work.
- Notes:
  - 2026-12-22 done, **target not met; kept by the user's decision**. Built `agents/explorer.md` (Sonnet, Read/Grep/Glob, about 10 tool calls, returns a CONTEXT block of at most 25 lines: FILES, PATTERNS, PITFALLS, TEST COMMAND, each line with a path) and `skills/run-plan/brief.py` (writes `.git/fa-cycle/S<n>-brief.md`: plan header, the step, the `Interfaces:` of its dependencies, then `## Context`; `--context -` fills that section from stdin, since Claude Code refuses Edit calls inside `.git`). run-plan §3 makes the brief once per step, runs the explorer, and gives every developer of the step (first, resumed-fresh, round 3) the brief; developer.md reads the brief, not the plan. Models named per agent (sonnet for refiner and explorer, opus for developer and reviewers), recorded in run-plan. New eval `explorer-map` (13/13 pass). 10 brief tests (43 run-plan tests).
  - Measured, A = plugin at `ade9bd9`, B = with S17, same plan, unattended (`claude -p`), developer input tokens summed over turns:
    - S7 sample plan (3 steps, empty repo): A 182.3k, B 179.9k (−1%); explorer +64.5k. The developer starts at about 10.4k tokens of its own prompt and tools on every turn, and the plan is only ~3.5k, so a brief can't save much there.
    - `python-humanize` (3.7k lines, 762 tests; translatable `natural_list` conjunction, `percent`, `natural_sizes`): S1 148.9k → 99.7k (−33%), S2 111.8k → 114.9k (+3%), S3 79.7k → 66.9k (−16%); total 340.4k → 281.5k (**−17%**). The explorer read 171.9k on Sonnet; S2+S3 cost $1.89 (A) vs $2.00 (B). All 6 reviews passed, 0 fix rounds.
    - One run per step is noisy: A's S2 developer read 230k on a first run with an earlier plan wording, 112k on the rerun.
    - Quality: in S1, B reused the already-translated `"%s and %s"` phrase that the explorer flagged (`time.py:680`); A added a bare `"and"` msgid that no locale translates.
  - Why kept: the explorer's value is pointing the developer at code to reuse, and it is where a future repo-wide knowledge base (ARCHITECTURE.md, CODE_STYLE.md) would plug in: the explorer reads the knowledge base, checks each fact in the code, and hands the developer 25 lines. That would also remove its repeated per-step searching (S2's explorer re-found what S1's had).
  - Not done from the S8 notes: the developer writing its long report to a file. Its final block is already short.

### [x] S18. Agent `phase-reviewer`

- Value: catches design drift that step-by-step review misses.
- Build `plugins/fa-cycle/agents/phase-reviewer.md`. It reviews all of a phase's changes together (the diff since the phase began).
- Update `run-plan` to call it when a phase is finished. Its findings become new steps, which the user approves.
- Accept when: it runs once per finished phase and its findings are added to the plan.

- Notes (S8): review the whole branch on the strongest model, then run one fix wave only.
- Notes:
  - 2026-12-22 done. `agents/phase-reviewer.md` (Opus, Read/Grep/Glob) looks across a phase's steps for duplication, inconsistent conventions, seams that don't match, drift from the plan, leftovers and missing cross-step tests, and returns numbered findings, `PROPOSED STEPS:` (one per Critical or Important group, with `Files:` and `Accept when:`) and a verdict. `skills/run-plan/phase.py`: `status` lists the phases and prints `REVIEW: <n>` for the first finished (every step `[x]`, `[!]` or skipped, at least one `[x]`) and unreviewed phase; `diff <n>` finds the phase's step and block commits by subject and writes the diff from the parent of the oldest to the newest, without the plan and decisions files, to `.git/fa-cycle/phase-<n>.diff`. run-plan §2.0 checks for a phase to review before picking a step, and §10 runs the review: the user picks which proposed steps to add (they go at the end of the phase, with new IDs), and a `- Phase review:` line under the phase heading, with every finding marked `added S<m>`, `rejected` or `minor`, marks it reviewed for good (one fix wave), committed as `docs(plan): phase <n> review`. plan-format and commit-conventions describe the line and the commit. 8 tests (51 run-plan tests). Evals `phase-drift` and `phase-clean`: 2/2 runs each, then 15/15 in the full suite ($2.22).
  - Live run, unattended, on a two-phase todo sample whose phase 1 was already built with planted drift (S2's `export.py` had its own JSON loader and an error helper with another message, stream and exit code): the phase 1 review found 3 Important and 1 Minor, proposed one fix step, which became S4 and passed review in 0 rounds; phase 1 was not reviewed again. The refiner blocked phase 2's S3 as unclear (what a missing file does when `load_items` returns `[]`, the very trap S2 fell into), so phase 2, finished with nothing done, got no review. After answering the questions in S3 and rerunning: S3 done, phase 2 reviewed once (1 Minor, no step added), plan `Done`. $1.35 per run.
  - Changed after the test: a `refiner: UNCLEAR` line no longer stops the refiner from running again once the user unblocks the step (the rerun had to judge that itself).
  - Not done: reviewing the whole branch as one, as the S8 notes suggest. The review is per phase, on Opus like the other reviewers.

### [x] S19. Skill `run-report`

- Value: a better report for checking unattended runs.
- Build `plugins/fa-cycle/skills/run-report/SKILL.md`, a template covering:
  - the steps done, with their commits
  - review rounds per step
  - decisions made automatically, with their confidence
  - questions asked of the user
  - blocked steps
- Accept when: the S7 sample run produces a report in this template.

- Notes (S8): log Minor findings as deferred and list them in the report.
- Notes:
  - 2026-12-23 done. `skills/run-report/SKILL.md` holds the template (steps done with commit, rounds, decisions, security and time; review rounds; decisions made automatically; questions asked; blocked; skipped; deferred minor findings; concerns; phase reviews; commit check; next). Every section is always there, and an empty one says `- none`. `skills/run-report/report.py <plan> [--since <commit>] [--started <time>]` builds it only from what a run leaves behind (K10): the plan's markers and notes, the decisions entries added since `--since` (committed or not), and the commits in the range with their trailers, plus the `commits.py` range check. It works the same at the end of a run or afterwards for an unattended one. Without `--since` it covers everything since the branch left `main`. It prints the report and keeps a copy in `.git/fa-cycle/run-report.md`. run-plan §9 now runs it and replies with it unchanged, plus a `STOPPED:` line and tokens per step; preflight records the start time as Unix seconds. Minor findings and developer concerns now go in the notes as `minor:` and `concern:` lines (S8 note: deferred Minor findings are listed, also those marked `minor` in phase reviews). 13 tests (in the verify skill's list). Evals 15/15, $2.27.
  - "With their confidence": since S22 decisions have no confidence number. The report shows each automatic decision's class, rule, basis and cost if wrong instead, which is what makes the class.
  - Live run: the S7 sample plan (3 steps), fresh repo, unattended: 3 steps done in 0 rounds, phase 1 reviewed (2 Minor), plan `Done`, and the final reply was the report in this template (8 auto decisions, 6 questions, 2 deferred Minor findings, `COMMIT: 4 checked, 0 bad`, `STOPPED:` line with tokens per step: S1 47.3k, S2 55.0k, S3 54.5k). $2.41, 7 min. Changed after it: a rule shows as `rule 2`, not a bare `2`, and phase review Minor findings join the deferred list.
  - Not shown live: rounds, blocked, skipped and concerns sections with content (the sample has no failing step); the unit tests cover them.

### [x] S24. Test gate finds the real plan, not the brief

- Value: phase 2 review: [Important] verify_gate.py `find_plan` takes the step brief as the plan, so `{files}` lint in the gate also gets the plan and decisions files, and can block the developer on files it may not edit
- Make `find_plan` skip files inside the git dir (or follow the brief's `Plan:` line), and add a gate test with the brief path listed before the plan path.
- Depends on: none
- Files: plugins/fa-cycle/hooks/verify_gate.py, plugins/fa-cycle/hooks/test_verify_gate.py
- Accept when: with a prompt listing `.git/fa-cycle/S2-brief.md` before `docs/plan.md`, `find_plan` returns `docs/plan.md`; a new test with a `{files}` lint command shows the plan and decisions files are not passed to it in the gate; all existing gate tests pass
- Notes:
  - from phase 2 review 2026-12-23
  - refiner: READY 2026-12-23
  - security: skipped
  - concern: verify.py `side_files`/`step_files` compare paths with abspath+normcase only, so a plan path given as a Windows 8.3 short name (e.g. `IGORSO~1`) misses git's long-name root and the plan and decisions files still go to `{files}`; the S24 test works around it with `realpath`; fix (realpath in `side_files`) is outside S24
  - minor: plugins/fa-cycle/hooks/verify_gate.py:56 — `in_git_dir` checks every component of the absolute path, so a repo that itself sits under a directory named `.git` would have its real plan skipped (side files then reach `{files}` again) — check only the components of the path relative to the repo root, or skip only paths under `<repo_root>/.git` — fixed later
  - minor: plugins/fa-cycle/hooks/test_verify_gate.py:115 — SKILL.md opened without `encoding="utf-8"`, unlike the other writes in the test — add `encoding="utf-8"` — fixed later
  - 2026-12-23 done. `verify_gate.py`: `in_git_dir` helper; `find_plan` skips paths with a `.git` component, so the step brief is never taken for the plan. 2 tests (20 hook tests). 0 rounds, 3 decisions (0 asked, 3 auto).

### [x] S25. Blocked-step commit works without a decisions file

- Value: phase 2 review: [Important] run-plan §7's block commit always names the decisions file, so `git commit` fails with "pathspec did not match" when a step is blocked before any decision is logged; §7 also skips the `commits.py message --blocked` check
- In run-plan §7, leave the decisions file out of the block commit when it doesn't exist (as §10 does), and check the message with `commits.py message <file> --blocked S<n>` before `git commit -F`.
- Depends on: none
- Files: plugins/fa-cycle/skills/run-plan/SKILL.md, plugins/fa-cycle/skills/commit-conventions/SKILL.md
- Accept when: run-plan §7 says to leave the decisions file out of the block commit when it doesn't exist, as §10 does, and to check the message with `commits.py message <file> --blocked S<n>` before `git commit -F`; commit-conventions and run-plan describe the same blocked-commit procedure
- Notes:
  - from phase 2 review 2026-12-23
  - refiner: READY 2026-12-23
  - round 1/3: review FIX (untracked decisions file in block commit)
  - concern: round 1 verify failed only on the `reviewer-sqli` eval (`flags-injection` regex missed, score 0.75); a rerun scored 2/3 and the same case failed on the README-only S28, and the reviewer agent loads neither changed skill, so it is a pre-existing flaky eval, not a round
  - security: skipped
  - concern: README.md:153 still says "A blocked step commits only the plan", without the decisions file; not in S25's Files, left alone
  - 2026-12-23 done. run-plan §7 Blocked and commit-conventions "Blocked step": subject-only message checked with `commits.py message <file> --blocked S<n>`, `git add -- <plan> <decisions>` then `git commit -F <file> -- <plan> <decisions>`, the decisions file left out of both when it doesn't exist. 1 round, 4 decisions (0 asked, 4 auto).

### [x] S26. Phase diff limited to the plan's own commits

- Value: phase 2 review: [Important] phase.py `commits_for` matches `(S<n>)` subjects across the whole `git log`, so with two plans in one repo a phase diff takes in the other plan's commits
- Limit the log in `commits_for` to commits that touch the plan file (every step and block commit changes it), and add a two-plan test.
- Depends on: none
- Files: plugins/fa-cycle/skills/run-plan/phase.py, plugins/fa-cycle/skills/run-plan/test_phase.py
- Accept when: `commits_for` considers only commits that touch the plan file; a new test with two plans in one repo whose phases both have S1/S2 shows `phase.py <second plan> diff 1` prints a RANGE and STEPS covering only the second plan's commits; existing phase tests pass
- Notes:
  - from phase 2 review 2026-12-23
  - refiner: READY 2026-12-23
  - security: skipped
  - minor: a renamed plan file drops the commits made before the rename (the log has no --follow) — fixed later: the log follows renames, but not copies
  - minor: the second half of test_second_plan_takes_only_its_own_commits doesn't assert the return code — fixed later
  - concern: reviewer-sqli eval is flaky (flags-injection missed in 2 of 3 developer runs); S26 touches no agent or eval files — may need its own step (reviewer prompt or grader pattern)
  - done 2026-12-23: 0 rounds, decisions asked 0, auto 4

---

## Phase 3 — Headless (later, optional)

- Phase review: 2026-12-24 c279fea3c333..b075675cbeb5 — 4 findings, added none
  - S29's sample plan has no phase heading, so the live run never covered a phase-review session or showed whether the guard hook fires under `claude -p` (samples/headless/plan.md:1) — minor
  - section 7 sets `Status: Done` before the last phase's review; if that review adds steps, `Done` sits above new `[ ]` steps until 2.2 resets it (run-plan/SKILL.md:136) — minor
  - headless.py `next_target` rebuilds phase.py's "finished, not reviewed" check, and `decisions_path`/`pause_path`/`rel_to` rebuild `side_files` and `paths.rel` (headless.py:99) — minor
  - headless.py `block_step` commits `chore(plan): block S<n>` without the `commits.py message --blocked` check run-plan uses (headless.py:197) — minor

### [x] S20. Outer loop with `claude -p`

- Value: reliable long runs that nobody watches.
- Write a stdlib Python script that runs `run-plan` one step at a time, each step in a fresh `claude -p` session (subprocess, no Agent SDK), until no step is ready or the run pauses.
- `run-plan` gets a headless one-step mode: it stops after one step and writes each question it would ask (C1, C3, decisions caught after the fact (K12), refiner SPLIT, unresolved NEEDS_CONTEXT, failed preflight) to the pause file instead of using AskUserQuestion. All of these pause; none takes a default. No Slack.
- A question in the pause file carries the step, class, options and recommendation. The run then stops; the user writes the answer into the file and reruns the script, which starts a fresh session that reads the answer and resumes the step, as `run-plan` resumes today.
- The pause file does not make preflight fail on a rerun and is not included in a step's commit.
- The 3 fix rounds (K5) stay in `run-plan`. The script also caps sessions per step at 2 (crash or no progress); at the cap it marks the step `[!]`, leaving the tree clean as `run-plan` does for a blocked step, and goes on with independent steps (K13).
- The script passes an explicit allowed-tools list to `claude -p`; the existing guard hooks stay on. No permission bypass.
- The README says how to start it. Works on Windows and macOS.
- Files: `plugins/fa-cycle/skills/run-plan/headless.py`, `plugins/fa-cycle/skills/run-plan/test_headless.py`, `plugins/fa-cycle/skills/run-plan/SKILL.md`, `README.md`
- Interfaces:
  - Produces: `python3 plugins/fa-cycle/skills/run-plan/headless.py <plan.md>`; `/fa-cycle:run-plan <plan.md> --one-step`; pause file `<plan-name>.pause.md` next to the plan
- Accept when:
  - unit tests run the script against a fake `claude` and pass, covering the 2-session cap (step ends `[!]`, an independent step still runs), pause, resume after an answer, and no step ready
  - a test checks that the `claude` command has an explicit allowed-tools list and no permission-bypass flag
  - `SKILL.md` says, for one-step mode, that every point where it would ask the user writes to the pause file and stops, and how a rerun reads the answer
  - the README shows the command to start the script and how to answer a pause
- Notes:
  - refiner: UNCLEAR 2026-12-23
  - question: What drives each run: a `claude -p` subprocess from a stdlib Python script, or the Claude Agent SDK (which language)?
  - question: Where do questions for the user go in v1: a pause file only, Slack only, or both?
  - question: How does the user answer and resume: write the answer into the pause file and rerun (fresh session), resume the paused session, or have the script watch the file? Pause file path and fields?
  - question: How does the script run one step at a time: a headless/one-step mode in run-plan, control from outside, or the script replaces the orchestrator?
  - question: Which retry limit does code enforce: a per-step session cap (number?), the 3-round count moved into the script, or both?
  - question: On a cap or failure: mark the step `[!]` and go on (K13), or stop the whole run?
  - question: Do the other stops that ask today (K12 late decisions, refiner SPLIT, unresolved NEEDS_CONTEXT, missing preflight) also pause, or block or take a default?
  - question: What permissions may unattended sessions have: an allowed-tools list plus the guard hooks, skip prompts only in a sandbox, or user-passed flags only?
  - question: What proves acceptance: a committed 5-step sample plan with a recorded live run (with one planted C1) plus fake-`claude` unit tests, the live run only, or the tests only?
  - question: Where do the script and its tests go (inside `plugins/fa-cycle/` or repo `scripts/`), and how does a user start it?
  - blocked 2026-12-23: unclear
  - questions answered by the user 2026-12-23, in the step text above
  - refiner: split approved 2026-12-24
  - security: ran
  - concern: not checked live: whether `/fa-cycle:run-plan` works as a `claude -p` prompt, whether the skill's guard hook turns on in print mode, and whether the Agent/SendMessage/ListAgents/TaskStop names are right for `--allowedTools` (S29 should confirm)
  - concern: `--timeout` kills only the direct child; on Windows, where `claude` is a `.cmd` shim, its children outlive the timeout (seen in the timeout test), so a hung real session could keep running
  - concern: verify's reviewer-sqli eval failed once (flags-injection) and then passed 3/3 on rerun; S20 touches no agent or eval
  - round 1/3: review FIX, untested pause_step and --timeout
  - done 2026-12-24: 1 round, decisions 11 (asked 4, auto 7)

### [x] S29. Live headless run on a sample plan

- Value: shows that the loop works with real sessions, not only with a fake `claude`.
- Commit a 5-step sample plan with one planted C1 decision, run it with the headless script in a throwaway repo (not this one), and commit a record of the run. Fix what the run shows is broken in the script or in one-step mode.
- Depends on: S20
- Files: `plugins/fa-cycle/samples/headless/plan.md`, `plugins/fa-cycle/samples/headless/RUN.md`
- Interfaces:
  - Consumes: `python3 plugins/fa-cycle/skills/run-plan/headless.py <plan.md>`; pause file `<plan-name>.pause.md` next to the plan
- Accept when: `RUN.md` records a live run of the committed plan in which all 5 steps end `[x]` with no terminal input, the run pausing once at the C1 and finishing after the answer is written to the pause file and the script is rerun. The record includes the commands used, the pause file with its answer, the final step markers and the step commits.
- Notes:
  - refiner: split approved 2026-12-24
  - security: skipped
  - minor: plugins/fa-cycle/skills/run-report/test_report.py:190 — the comment says "S1 in progress", but the fixture has S1 [x] and S2 [!]; the test checks that no step commit falls in HEAD..HEAD
  - done 2026-12-24: 0 rounds, decisions 7 (asked 1, auto 6)
  - concern: the section 7 `Status: Done` fix in run-plan SKILL.md came after the live run and has not been run live
  - concern: the step also changes `run-report/report.py` and `run-plan/SKILL.md`, outside its Files list, under "fix what the run shows is broken"

## Cleanup

- Cleanup: 2026-12-24 — 28 open, fixing none (done by hand: 26 fixed, 2 dropped)
  - Phase 1 minor: [Minor] plan-format/SKILL.md example note `auto-decision (C2, 0.9)` still shows a confidence number, removed in S22 — fixed on fix/leftovers
  - Phase 1 minor: [Minor] run-plan/SKILL.md:77 and decision-policy/SKILL.md:47 say `decisions.md` instead of `<plan-name>.decisions.md` — fixed on fix/leftovers
  - Phase 1 minor: [Minor] run-plan/tripwires.py:43 `costly_globs`/`match` are rebuilt in security_scope.py:122-130, and tripwires' `git()` decodes without `encoding="utf-8"` — dropped (the git decoding was fixed in plan 0003 S4; the two glob readers read different header keys)
  - S27 minor: plugins/fa-cycle/.claude-plugin/plugin.json:1 — the plan's every-step rule ("version in plugin.json is bumped") is not done in this diff, and no run-plan script does it automatically — bump the patch version in plugin.json with this step's commit — fixed later (the version is bumped once per branch)
  - S28 concern: verify failed once on the `reviewer-sqli` eval (score 0.75, `flags-injection` regex missed); a README-only change cannot affect it, and a rerun of that case passed 3/3, so it was treated as a flaky eval, not a round — fixed in plan 0003 S2
  - Phase 2 minor: [Minor] run-report/report.py:139 `pending_review` re-implements `phase.py status`, and report.py:356 puts a pending phase review ahead of a `[~]` step — fixed in plan 0003 S3
  - Phase 2 minor: [Minor] run-report/report.py:38 commit-subject regexes, `take()` and `git()` are duplicated across commits.py, phase.py, brief.py and report.py — fixed in plan 0003 S4
  - Phase 2 minor: [Minor] run-plan/verify.py:68 the decisions file is excluded as `<plan>.decisions.md` (verify.py, phase.py) but as any `*.decisions.md` (tripwires.py, security_scope.py) — fixed later (all four use phase.side_files)
  - Phase 2 minor: [Minor] decision-policy/SKILL.md:64 the log format has no `Phase <n>` heading and no `Source:` for refiner splits or phase-review approvals — fixed in plan 0003 S6
  - Phase 2 minor: [Minor] README.md:164 the unit tests line lists only the hooks and run-plan suites, not write-plan and run-report — fixed in plan 0003 S7
  - S24 concern: verify.py `side_files`/`step_files` compare paths with abspath+normcase only, so a plan path given as a Windows 8.3 short name (e.g. `IGORSO~1`) misses git's long-name root and the plan and decisions files still go to `{files}`; the S24 test works around it with `realpath`; fix (realpath in `side_files`) is outside S24 — fixed later (paths.key)
  - S24 minor: plugins/fa-cycle/hooks/verify_gate.py:56 — `in_git_dir` checks every component of the absolute path, so a repo that itself sits under a directory named `.git` would have its real plan skipped (side files then reach `{files}` again) — check only the components of the path relative to the repo root, or skip only paths under `<repo_root>/.git` — fixed later — fixed later
  - S24 minor: plugins/fa-cycle/hooks/test_verify_gate.py:115 — SKILL.md opened without `encoding="utf-8"`, unlike the other writes in the test — add `encoding="utf-8"` — fixed later — fixed later
  - S25 concern: round 1 verify failed only on the `reviewer-sqli` eval (`flags-injection` regex missed, score 0.75); a rerun scored 2/3 and the same case failed on the README-only S28, and the reviewer agent loads neither changed skill, so it is a pre-existing flaky eval, not a round — fixed in plan 0003 S2
  - S25 concern: README.md:153 still says "A blocked step commits only the plan", without the decisions file; not in S25's Files, left alone — fixed later (README names the decisions file)
  - S26 minor: a renamed plan file drops the commits made before the rename (the log has no --follow) — fixed later: the log follows renames, but not copies — fixed later
  - S26 minor: the second half of test_second_plan_takes_only_its_own_commits doesn't assert the return code — fixed later — fixed later
  - S26 concern: reviewer-sqli eval is flaky (flags-injection missed in 2 of 3 developer runs); S26 touches no agent or eval files — may need its own step (reviewer prompt or grader pattern) — fixed in plan 0003 S2
  - Phase 3 minor: S29's sample plan has no phase heading, so the live run never covered a phase-review session or showed whether the guard hook fires under `claude -p` (samples/headless/plan.md:1) — fixed in plan 0003 S9 (samples/headless-review)
  - Phase 3 minor: section 7 sets `Status: Done` before the last phase's review; if that review adds steps, `Done` sits above new `[ ]` steps until 2.2 resets it (run-plan/SKILL.md:136) — fixed later (run-plan 10.4 sets Status back to In progress)
  - Phase 3 minor: headless.py `next_target` rebuilds phase.py's "finished, not reviewed" check, and `decisions_path`/`pause_path`/`rel_to` rebuild `side_files` and `paths.rel` (headless.py:99) — fixed later (next_target uses phase_states, pause_path uses side_files)
  - Phase 3 minor: headless.py `block_step` commits `chore(plan): block S<n>` without the `commits.py message --blocked` check run-plan uses (headless.py:197) — fixed later (block_step runs check_message)
  - S20 concern: not checked live: whether `/fa-cycle:run-plan` works as a `claude -p` prompt, whether the skill's guard hook turns on in print mode, and whether the Agent/SendMessage/ListAgents/TaskStop names are right for `--allowedTools` (S29 should confirm) — fixed in S29 (live run)
  - S20 concern: `--timeout` kills only the direct child; on Windows, where `claude` is a `.cmd` shim, its children outlive the timeout (seen in the timeout test), so a hung real session could keep running — fixed in plan 0003 S1
  - S20 concern: verify's reviewer-sqli eval failed once (flags-injection) and then passed 3/3 on rerun; S20 touches no agent or eval — fixed in plan 0003 S2
  - S29 minor: plugins/fa-cycle/skills/run-report/test_report.py:190 — the comment says "S1 in progress", but the fixture has S1 [x] and S2 [!]; the test checks that no step commit falls in HEAD..HEAD — fixed later (comment corrected)
  - S29 concern: the section 7 `Status: Done` fix in run-plan SKILL.md came after the live run and has not been run live — fixed later (plan 0003 ran it live)
  - S29 concern: the step also changes `run-report/report.py` and `run-plan/SKILL.md`, outside its Files list, under "fix what the run shows is broken" — dropped (the extra files were part of the fix the step asked for)
