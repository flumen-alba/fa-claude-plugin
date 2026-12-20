# 0002 — v1 implementation plan: plan-driven develop/review loop

- Date: 2026-12-20
- Status: Not started
- Source: [0001 — Agentic metaplan](plans/0001-agentic-metaplan.md)
- Plugin: `fa` (`plugins/fa/`)

## How to read this plan

- Steps are listed in the order they will be built. Each step is one small change that can be released on its own.
- Order rules:
  1. Steps that make a minimum viable product (MVP) come before enhancements.
  2. Within each group, the most valuable steps come first.
  3. Skills, agents and the orchestrator are mixed, not grouped by type.
- Status markers: `[ ]` to do, `[~]` in progress, `[x]` done, `[!]` blocked.
- Every step ends with: `claude plugin validate .` passes, `version` in `plugins/fa/.claude-plugin/plugin.json` is bumped, this plan's status is updated, and one commit.
- This document follows the format defined in S1, so later steps can test the loop on this plan.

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
- K5. The develop → review → fix cycle is capped at 3 rounds, then the user is asked.
- K6. Subagents return short reports in a fixed format. The plan file holds the run's state, so a run can stop and resume.
- K7. The reviewer is independent. It gets only the step's spec and the diff, and has read-only tools.
- K8. Fixes after a review go to the **same** developer agent, resumed with its context.
- K9. Work happens on a feature branch or a worktree, never directly on `main`.
- K10. Fixed tasks (tests, lint, formatting, commits) are done by scripts or hooks, not agents.

---

## Phase 1 — MVP: one plan, built step by step with review

Goal: `/fa:run-plan <plan.md>` builds every step of a small plan. Each step is developed, its tests are run, it is reviewed and fixed, and it is committed. Decisions are handled safely.

### [ ] S1. Skill `plan-format`

- Value: every other piece reads or writes the plan, so its format comes first.
- Build `plugins/fa/skills/plan-format/SKILL.md`. It defines:
  - the header: title, status, and a `Verify:` line with the test command
  - phases
  - step IDs (`S<n>`)
  - status markers
  - for each step: goal, deliverables and acceptance criteria
  - a notes area for each step that the orchestrator writes to
- Include one short example plan.
- Accept when: this document follows the format, and a step can be found and updated by its ID alone.

### [ ] S2. Agent `developer`

- Value: it does the actual work in the loop.
- Build `plugins/fa/agents/developer.md`:
  - model `opus`; tools: Read, Edit, Write, Grep, Glob, Bash
  - builds exactly one step, including its tests, and runs them
  - returns one fixed block, either `STATUS: DONE` (files changed, tests run with their results) or `STATUS: DECISION_NEEDED` (the question, the options, its recommendation). See K2 and K6.
  - must not commit, push or edit the plan file
- Accept when: called by hand on a sample step, it builds the step and returns the fixed block.

### [ ] S3. Agent `reviewer`

- Value: the quality gate. Without it the loop is just "let the agent write code".
- Build `plugins/fa/agents/reviewer.md`:
  - read-only tools (Read, Grep, Glob, plus Bash for `git diff`)
  - input: the step's spec and the diff, nothing else (K7)
  - output: findings, each with a severity (Critical, Important or Minor) and `file:line`, then a `VERDICT: PASS | FIX`
- Accept when: it returns `FIX` on a diff with a planted bug, and `PASS` on a clean one.

### [ ] S4. Orchestrator `run-plan` (one step)

- Value: the first working loop, from start to finish.
- Build the skill `plugins/fa/skills/run-plan/SKILL.md`, which runs in the main session (K1). For one step it:
  1. checks the work is on a feature branch, creating one if needed (K9)
  2. picks the first `[ ]` step and marks it `[~]`
  3. calls `developer`
  4. runs the plan's `Verify:` command itself (K4); if it fails, resumes the same developer with the output (K8)
  5. calls `reviewer` with the spec and the diff
  6. on `FIX` with Critical or Important findings, resumes the developer, at most 3 rounds and then asks the user (K5)
  7. marks the step `[x]`, adds notes and commits
- For now a `DECISION_NEEDED` result always goes to the user.
- Accept when: a test plan with one step ends in one reviewed commit and the step marked `[x]`.

### [ ] S5. Skill `decision-policy` and the decision log

- Value: carries out C1–C3. The loop can keep running without taking architectural risks.
- Build `plugins/fa/skills/decision-policy/SKILL.md` with:
  - the rule list that marks a decision as costly to reverse (K3)
  - how to classify a decision as C1, C2 or C3
  - how to ask the user (AskUserQuestion)
  - the format of `decisions.md`, kept next to the plan: decision, options, choice, confidence, rule that applied, step
- Update `run-plan`: C2 decides automatically and logs the decision; C1 and C3 ask the user.
- Accept when: a decision about a new dependency is always sent to the user, and a cheap naming decision is made automatically and logged.

### [ ] S6. Orchestrator `run-plan` (whole plan, resumable)

- Value: unattended runs across many steps.
- Update `run-plan` so it:
  - loops until no `[ ]` step is left (O6)
  - on start, resumes any `[~]` step it finds (K6)
  - skips `[!]` steps and records why they are blocked
  - writes a short report at the end (O7): steps done, decisions made automatically, questions asked
- Accept when: stopping in the middle of a run and running again continues from the right step.

### [ ] S7. MVP test run

- Value: shows the MVP works before anything is added.
- Write a sample plan with 3 steps in a throwaway repo and run it to the end.
- Record what failed in this plan, as new steps or as notes on existing steps.
- Accept when: there are 3 reviewed commits, a `decisions.md`, a report, and no steps left unfinished.

---

## Phase 2 — Enhancements, most valuable first

### [ ] S8. Skill `review-rubric`

- Value: makes reviews consistent and lets a second reviewer reuse them.
- Move the severity definitions and the checklist out of `reviewer.md` into `plugins/fa/skills/review-rubric/SKILL.md`. Preload it with `skills:` in the agent's frontmatter.
- Accept when: `reviewer` gives the same verdicts on the S3 test diffs.

### [ ] S9. Agent `plan-refiner`

- Value: most loop failures start with a vague step.
- Build `plugins/fa/agents/plan-refiner.md`:
  - read-only
  - checks that a step is small, clear and has acceptance criteria
  - returns `READY`, `SPLIT` (with suggested smaller steps) or `UNCLEAR` (with questions)
- Update `run-plan` to call it before the developer. Splitting a step changes the plan, so the user approves the split.
- Accept when: a vague test step is flagged, and a clear one passes.

### [ ] S10. Hooks that enforce the rules

- Value: K4 and K9 are enforced by code, not only by prompts.
- Add `plugins/fa/hooks/hooks.json` and scripts:
  - `SubagentStop` runs the verify command when the developer finishes
  - `PreToolUse` blocks `git push`, force operations and commits to `main`
- Accept when: a planted failing test blocks the developer from finishing, and `git push` is refused during a run.

### [ ] S11. Skill `verify` (per project) plus lint and format

- Value: carries out O5 and moves the test command out of the plan header.
- In the plugin, write a template and convention for `verify`. Each project keeps its own copy in `.claude/skills/verify/` with its test, lint and format commands.
- Update `run-plan` to run lint and format, then verify again, before committing (K10). If no project `verify` exists, fall back to the plan's `Verify:` line.
- Accept when: a step with a style mistake is committed only after it is fixed.

### [ ] S12. Agent `security-reviewer`

- Value: finds security issues that a general review misses, on risky steps.
- Build `plugins/fa/agents/security-reviewer.md` with a checklist: injection, secrets, authorization, unsafe dependencies. It uses the same output format as `reviewer`.
- Update `run-plan` to call it only when the diff touches risky areas, decided by file path and keyword rules.
- Accept when: a planted hardcoded secret is flagged, and an unrelated step skips it.

### [ ] S13. Skill `commit-conventions`

- Value: a clean, predictable history with one commit per step.
- Build `plugins/fa/skills/commit-conventions/SKILL.md`: message format, how the step ID is referenced, and that each step is exactly one commit.
- Accept when: every commit in a test run follows the format.

### [ ] S14. Skill `write-plan`

- Value: makes it quick to write new plans that the loop can run.
- Build `plugins/fa/skills/write-plan/SKILL.md`. It turns a goal or a PRD into a plan in the `plan-format` format, with small steps and acceptance criteria.
- Accept when: a generated plan passes `plan-refiner` without changes on most steps.

### [ ] S15. Agent `explorer`

- Value: lower cost and better focus for the Opus developer.
- Build `plugins/fa/agents/explorer.md`: read-only, a cheaper model (`haiku` or `sonnet`). It returns a short brief: relevant files, patterns to follow, and pitfalls.
- Update `run-plan` to pass the brief to the developer.
- Accept when: the developer uses fewer tokens on the S7 sample plan with the same result.

### [ ] S16. Agent `phase-reviewer`

- Value: catches design drift that step-by-step review misses.
- Build `plugins/fa/agents/phase-reviewer.md`. It reviews all of a phase's changes together (the diff since the phase began).
- Update `run-plan` to call it when a phase is finished. Its findings become new steps, which the user approves.
- Accept when: it runs once per finished phase and its findings are added to the plan.

### [ ] S17. Skill `run-report`

- Value: a better report for checking unattended runs.
- Build `plugins/fa/skills/run-report/SKILL.md`, a template covering:
  - the steps done, with their commits
  - review rounds per step
  - decisions made automatically, with their confidence
  - questions asked of the user
  - blocked steps
- Accept when: the S7 sample run produces a report in this template.

---

## Phase 3 — Headless (later, optional)

### [ ] S18. Outer loop with the Agent SDK or `claude -p`

- Value: reliable long runs that nobody watches.
- Write a script that runs `run-plan` one step at a time. Code enforces the retry limit, and questions for the user go to a pause file or a Slack message.
- Accept when: a sample plan with 5 steps finishes with no one at the terminal, pausing only on C1 or C3 decisions.
