# 0001 — Agentic metaplan: plan-driven develop/review loop

- Date: 2026-12-19
- Status: Draft (analysis)

## The proposed system

**Prerequisite**

- P1. A plan (`P`): an `*.md` document with a phased, step-by-step (`S`) roadmap that can be done in small iterations (`I`).

**Loop**

- O1. The orchestrator picks the first unfinished step `S` from plan `P`.
- O2. The orchestrator starts an independent developer subagent (`DA`), on the Opus model, to build step `S` as iteration `I`. `DA` makes the changes, writes the relevant tests of every kind, and makes sure they pass.
- O3. When `DA` finishes, the orchestrator starts an independent reviewer subagent (`RA`). `RA` checks the code for correctness, security issues and similar problems.
- O4. If `RA` finds Critical or Important issues, the orchestrator tells `DA` what to fix and returns to O2. The cycle runs O2 → O3 → O4 → O2 … → O5.
- O5. Once step `S` is done, the plan document is updated, linters and style fixes run, and a commit is made.
- O6. The orchestrator returns to O1 to check whether another step exists and is ready.
- O7. When no steps remain, the orchestrator stops and writes a summary report.

**Decision policy**

- C1. If a decision is costly to reverse, the orchestrator asks the user.
- C2. If a decision is cheap to reverse and the orchestrator is highly confident it would be approved, it makes the decision itself. It records the decision, with its confidence level, in a list of "automatically chosen decisions".
- C3. If a decision is cheap to reverse but the orchestrator has low confidence in every option, it asks the user.

The goal is to keep the loop running without interruptions, but not at the cost of architectural risk.

---

## 1. Feasibility

**It is very doable.** Claude Code has all the building blocks:

- subagents
- a model choice for each agent
- continuing an earlier subagent where it left off
- Markdown files to hold state
- hooks

Several public projects already run much the same loop. The design gets the important parts right:

- the plan file is the single source of truth
- a reviewer works separately from the developer
- whether to ask the user depends on how hard a decision is to undo

These constraints shape how it must be built:

| Issue | What it means | Fix |
|---|---|---|
| **Subagents can't start other subagents** | The orchestrator can't be a subagent. | Run the orchestrator in the **main session**, as a skill or command such as `/fa:run-plan`. |
| **Subagents can't ask the user questions** | C1 and C3 fail when `DA` hits a decision partway through a step. | `DA` stops and returns a structured `DECISION_NEEDED` block. The orchestrator classifies the decision, asks the user if needed, then resumes `DA`. |
| **The model's confidence is not reliable** | A self-reported "Confidence: 90%" is not calibrated, so C2 can approve risky choices without anyone noticing. | Decide the cost of reversal with a **fixed list of rules**, not the model's judgment. Treat these as always costly to reverse, so the user is asked: schema changes, public API, new dependencies, auth and security, data migrations, structure that spans modules. Use the model's confidence only as a tie-breaker. |
| **"Tests are green" is only a claim** | `DA` may say tests pass when they don't. | The orchestrator, or a hook, **runs the tests itself** before review and before the commit. |
| **The fix-and-review cycle can loop forever** | O2 → O3 → O4 may never settle. | Allow at most 2–3 rounds, then ask the user. |
| **The orchestrator's context fills up** | On long plans, subagent reports pile up in the main session. | Subagents return short reports in a fixed format. The plan file records progress, so a run can stop and resume. |
| **The reviewer loses independence** | If `RA` sees `DA`'s reasoning, it tends to accept it. | Give `RA` only the step's spec and the diff, with read-only tools. |

To get fixes after a review, **resume the same `DA`** with its context instead of starting a new one. It already knows the code it wrote.

## 2. Agents needed

1. **`developer`**
   - Model: opus. Tools: edit, write, bash.
   - Builds one step and writes its tests.
   - Returns either `DONE`, with the files changed and the tests run, or `DECISION_NEEDED`.
2. **`reviewer`**
   - Read-only. Works from the step's spec and the diff.
   - Returns findings with a severity (Critical, Important or Minor) and a location (`file:line`).
   - Ends with a verdict: `PASS` or `FIX`.

## 3. Missing agents that would help

Ranked by value:

1. **`plan-refiner` (step-readiness checker).** Runs before O2. It checks that the step is small and clear, with acceptance criteria, and splits or clarifies it if not. Most loop failures start with a vague step.
2. **`security-reviewer`**, separate from the general reviewer. A focused checklist finds more than a general review does: injection, secrets, authorization, unsafe dependencies. Run it only on steps that touch risky areas.
3. **`explorer`** (context gatherer; read-only, on a cheaper model). It maps the code relevant to the step and gives `DA` a short brief, so the Opus developer doesn't spend tokens searching.
4. **`phase-reviewer`.** At the end of each phase it reviews all the phase's changes together for design drift, which step-by-step review misses.

Linters, formatting, running tests and committing should be scripts or hooks, not agents. They always run the same way, and a script is cheaper and faster.

## 4. Skills needed

1. **`run-plan`**: the orchestrator loop itself, and the entry point.
2. **`plan-format`**: the plan's structure:
   - phases
   - steps with IDs
   - status markers: `[ ]` to do, `[~]` in progress, `[x]` done, `[!]` blocked
   - acceptance criteria for each step

   Pair it with a `write-plan` skill that produces plans in this format.
3. **`decision-policy`**: the C1/C2/C3 rules, the list of costly-to-reverse decisions, the decision log format, and how to ask the user.
4. **`review-rubric`**: severity definitions and the checklist, shared by both reviewers.
5. **`verify`**: how to run tests, linters and the formatter. This one is per project and belongs in each project's repo, not in the plugin.
6. **`commit-conventions`**: the message format, and one commit per step.
7. **`run-report`**: a template for the O7 report covering:
   - the steps completed
   - decisions made automatically, with their confidence
   - questions asked of the user
   - review rounds per step

A subagent definition can preload skills through the `skills:` field in its frontmatter. That gives `developer` and `reviewer` the rubric and conventions without repeating them in their prompts.

## 5. How to build the orchestrator

### Phase A: inside Claude Code (start here)

`/fa:run-plan <plan.md>` runs in the main session:

```
1. Read plan; find first [ ] step. None → write report, stop.
2. Mark step [~]. (Optional) plan-refiner → if unclear, ask user.
3. explorer → brief.  developer(step, brief) →
     DECISION_NEEDED → apply decision-policy → ask user or auto-decide+log → resume developer
     DONE → run verify script yourself; red → resume developer with output
4. reviewer(step spec, git diff) → FIX with Critical/Important →
     resume developer with findings (max 3 rounds, then ask user)
5. Run lint/format, re-verify, update plan [x] + notes, append decision log, commit.
6. Go to 1.
```

Supporting pieces:

- Work on a **feature branch** or a worktree, never directly on `main`.
- **Hooks** enforce the rules:
  - a `SubagentStop` hook checks that `DA`'s tests really pass
  - a `PreToolUse` hook blocks `git push` and other dangerous commands
- The **decision log** is a file (`decisions.md`) next to the plan, not only in the conversation.
- The orchestrator only **coordinates** and never writes code itself. This keeps its context small.

### Phase B: headless and robust (later)

Once the loop works, move the outer loop into a script using the **Claude Agent SDK** or `claude -p`. Code then handles the loop, the retry limits and the "ask the user" step, for example through a Slack message or a pause file. This is more reliable than a prompt for long runs nobody is watching.

Build Phase A first. It shows what the prompts need, and Phase B is mostly a wrapper around them.

## 6. Existing solutions

These come from knowledge as of 2026-12-19 and were not checked online. Check each one's current state before adopting it.

- **obra/superpowers** is the closest to this design. It has skills for writing plans and carrying them out, plus "subagent-driven development": a fresh subagent per task, with code review between tasks. Read it first.
- **Anthropic's official plugins** in the `anthropics/claude-code` repo:
  - `feature-dev`: explorer, architect and reviewer agents
  - `pr-review-toolkit`: specialized reviewers
  - `ralph-wiggum`: a "keep looping until it's done" technique
- **The Ralph loop pattern**: the simplest version. A bash loop runs `claude -p` against a task list until the list is empty.
- **Spec-driven toolkits**:
  - GitHub **spec-kit**
  - **BMAD Method**
  - **Task Master**, which turns a PRD into tasks for agents
- **Already available in the current environment**:
  - the `to-prd`, `to-issues`, `tdd` and `grill-me` skills cover writing a good plan
  - the built-in `/code-review` and `/security-review` can act as a first reviewer until custom ones exist

## Recommendation

1. Read superpowers' plan-execution skills to learn how they work.
2. In the `fa` plugin, build only `developer`, `reviewer` and `run-plan` at first.
3. Test them on a small plan of three steps.
4. Add the other agents only when a real failure shows they are needed.

Build the `plan-format` skill first, because every other piece reads and writes the plan.
