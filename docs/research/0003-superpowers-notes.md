# 0003 — Notes on obra/superpowers, against the S7 problems

Status: Done (S8 of plan 0002)
Source: github.com/obra/superpowers, `main`, read 2026-12-20. Skills read: `executing-plans`, `subagent-driven-development` (with its prompts, `references/` and `scripts/`), and `writing-plans`.
Not read: `using-git-worktrees`, `finishing-a-development-branch`, `test-driven-development`, `executing-plans/scripts/task-*`.

## 1. How superpowers runs a plan, in short

- **Two modes.** In `executing-plans` the controller builds every task itself and one reviewer checks the whole branch at the end. In `subagent-driven-development` (SDD) each task gets a fresh implementer, then a task reviewer and a fix loop. SDD is the mode that matches fa-cycle.
- **Ledger.** `.superpowers/sdd/<plan>/progress.md` holds one line per event: `Task N: fix round R/5`, `Task N: complete (commits a..b, review clean)`, `Ruling: …`, `minor (deferred)`. A task counts as done only once its `complete` line exists. On resume, the ledger and `git log` are what the controller trusts.
- **Briefs, not plans.** A script writes `task-N-brief.md`, which holds the plan header, the global constraints and that task's text. The implementer gets the brief and never the whole plan. Its full report goes to `task-N-report.md`, and its final message stays under 15 lines.
- **Statuses.** These are `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT` and `BLOCKED`. A `BLOCKED` task gets one of these: more context, a stronger model, a split, or a ruling on the plan defect. It never gets "the same model retrying unchanged".
- **Review.** The reviewer gets the brief, the implementer's report and the diff, and does not re-run tests. It returns spec compliance (✅ / ❌ / ⚠ cannot verify), followed by Critical, Important and Minor findings. Minor findings are logged as deferred and never enter the fix loop. Severity is "advice; the gate is yours": the controller re-grades findings by their effect.
- **Fix loop.** There are at most 5 rounds. Rounds 1–3 resume the same implementer. Rounds 4–5 use a **fresh implementer on a stronger model** ("you own it now"). Each round ends with a **scoped re-review** that marks each open finding ADDRESSED or NOT ADDRESSED, so the reviewer doesn't review the whole diff again. At the cap the controller adjudicates: it parks the finding or rules on it. The controller never fixes code itself.
- **Final review.** One whole-branch review runs on the strongest model. Then one fix agent gets every finding at once, followed by one re-review, and a second fix wave never runs. The final message lists "Rulings I made" and "Deferred minors".
- **Decisions.** "Rulings, not stalls." The run never pauses to check in. It stops only for something irreversible or destructive, security-sensitive work, a side effect outside the worktree (push, merge, publish), or a plan so broken that every path forward is a guess. Every other decision becomes `Ruling: <what> — <why> — <cost if wrong>`. There is no numeric confidence.
- **Models.** Every dispatch names a model explicitly: cheap for mechanical work, standard for integration, strongest for architecture and the final review.
- **Concurrency.** "Never dispatch multiple implementation subagents in parallel." Small edits of the same shape can be batched into one task. Waiting happens in bounded stretches of 5–10 minutes. Between stretches the controller lists the live agents and "chases any that finished without reporting".
- **Plans** (`writing-plans`). The header carries Goal, Architecture, Tech Stack, Spec, Global Constraints, and a **Review Focus** section, which lists 5 failure modes, each with its test. Each task carries `Files:` (create, modify, test), `Interfaces:` (consumes, produces) and RED→GREEN steps, with `Run:` and `Expected:` lines. A task is "the smallest unit … worth a fresh reviewer's gate".

## 2. The S7 problems

| # | Problem | superpowers | Take |
|---|---------|-------------|------|
| 1 | After Esc, the developer keeps running, so a rerun may start a second one on the same files | Not solved. Its ledger is written only when a task completes, so an unfinished task looks not started. The only guard is the rule against parallel implementers. | Add an in-flight record of our own (new step S21) and borrow the "list live agents, chase the finished ones" habit. |
| 2 | Confidence drifts between developers, so the C2/C3 split is unstable | Avoided by design: no numeric confidence, one decider (the controller), a few fixed stop rules, and a `cost if wrong` on every ruling | Move the classification to the orchestrator using fixed rules and record `cost if wrong` (new step S22). Keep the user's C1/C3 asks, because asking is the point of this design. |
| 3 | The fix loop, the cap, `[!]` and the stash are untested | Specified tightly: ledger lines per round, a cap, escalation and a scoped re-review. No tests are shipped. | Run a planted-failure test (new step S23), with ledger-style lines so the result can be checked. |
| 4 | The plugin-reload stop is untested | Not handled: skills are re-read every round, with no staleness check | Test our stop as part of S23. Nothing to copy. |

## 3. Ideas worth taking, and where they go

| Idea | Goes to |
|------|---------|
| In-flight record: agent ID and start time in the step notes before the developer starts; check for it on resume | **New S21** |
| The orchestrator decides the class from fixed rules; the developer reports facts, not confidence; `cost if wrong` in the log | **New S22** |
| Planted-failure test of the fix loop, the cap, block, stash and the reload stop | **New S23** |
| Fix-round escalation: after 2 rounds on the same agent, a fresh developer on a stronger model | Note on S23 (try it there) |
| Scoped re-review: the reviewer checks only the open findings (ADDRESSED / NOT ADDRESSED) | Note on S10 |
| Minor findings logged as deferred, and listed in the final report | Note on S19 |
| `DONE_WITH_CONCERNS` and `NEEDS_CONTEXT` statuses | Note on S22 |
| Cap on re-dispatching a `BLOCKED` task (superpowers has none) | Note on S23 |
| Task brief file (header, constraints, step) instead of the plan path; long report to a file, short final message | Note on S17 |
| Explicit model per dispatch, by kind of work | Note on S17 |
| `Review Focus` in the plan header; `Files:` and `Interfaces:` per step; `Run:` and `Expected:` for verification | Note on S16 |
| Final whole-branch review on the strongest model, one fix wave only | Note on S18 |
| Re-grade review severity by effect; never pre-filter findings | Note on S10 |

## 4. Not taken

- **Passing the implementer's report to the reviewer.** K7 keeps the reviewer blind to the developer's reasoning on purpose, and S3 relied on that.
- **"Continuous execution" with no user asks.** Asking about C1 and C3 decisions is the core of this design (0001). We take the rulings format, not the policy.
- **The controller adjudicating at the cap.** Ours blocks the step `[!]` and keeps going; the user rules on it afterwards. That is safer for unattended runs.
- **Worktrees.** These are worth revisiting for S20, the headless run.
