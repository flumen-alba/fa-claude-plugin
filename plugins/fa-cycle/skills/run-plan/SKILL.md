---
name: run-plan
description: Run one step of an fa-cycle plan through the develop → verify → review → fix → commit loop, using the fa-cycle:developer and fa-cycle:reviewer agents. Use when the user runs /fa-cycle:run-plan <plan.md> or asks to run, execute or continue an fa plan.
argument-hint: <path/to/plan.md>
---

# run-plan

You are the orchestrator. You run in the main session because subagents cannot spawn subagents or ask the user questions. Keep your own context small: pass paths and short blocks around, not whole files. The plan file is the run's state. Read the `fa-cycle:plan-format` skill if you are unsure of the format.

Plan: `$ARGUMENTS`. If it is empty, ask the user for the plan path.

## 1. Preflight

1. Read the plan header. Stop and tell the user if it has no `Verify:` line.
2. Branch (K9). Run `git branch --show-current`. If it is `main` or `master`, switch to the plan's `Branch:` value (creating it if needed), or else create `feat/<plan-file-name>`. If you are on some other branch that differs from the plan's `Branch:` line, ask the user which to use. Never work on `main` or `master`.
3. Run `git status --porcelain`. If there are uncommitted changes outside the plan file, stop and ask the user what to do. Don't stash or discard them yourself.

## 2. Pick the step

Pick the first step whose marker is `[ ]` and whose dependencies are all `[x]` (see plan-format, Readiness). If there is none, report that and stop. Replace its marker with `[~]` and set the plan's `Status:` to `In progress`.

## 3. Develop

Call the `fa-cycle:developer` agent (foreground) with: the plan path, the step ID, and the repo root. Remember its agent ID: every fix round **resumes** this same agent with SendMessage to that ID, so it keeps its context (K8). If resuming fails, start a fresh developer instead and give it the step ID, the current `git diff`, the findings or verify output, and the step's notes.

Handle its final block:
- `STATUS: DONE` → classify every `ASSUMPTIONS:` item with `fa-cycle:decision-policy`. Log C2 items as `auto`. Handle C1 and C3 items as decisions caught after the fact (see Decisions below). Then go to 4.
- `STATUS: DECISION_NEEDED` → classify it with the `fa-cycle:decision-policy` skill. C1 or C3: ask the user with AskUserQuestion. C2: take the developer's recommendation. Log it in the decisions file either way, resume the same developer with the answer, and handle its next block the same way.
- `STATUS: BLOCKED` → mark the step `[!]`, put REASON and NEEDS in its notes, and go to 7.

## 4. Verify (K4)

Run the plan's `Verify:` command yourself. Never trust the developer's claim that tests pass. If it fails, resume the same developer with the last 60 lines of output and "Verify failed; fix it". That counts as one round (see 6). When it passes, run the **tripwires** from the repo root: `python "<this skill's base directory>/tripwires.py" <plan file>`. Each `TRIPWIRE:` line is a C1 decision caught after the fact, unless `decisions.md` already approves that change for this step. Handle them (see Decisions below), then go to 5. This check is a script, not a judgement (K10): never skip it.

## 5. Review

Collect the diff: `git add -N .` (so new files show up) then `git diff -- . ':!<plan file>'`. Call `fa-cycle:reviewer` with the plan path, the step ID, the plan header and step text, and the diff inline. Never pass the developer's reasoning or report (K7).

- `VERDICT: PASS` → go to 7 as done. Put any Minor findings in the step's notes.
- `VERDICT: FIX` → if a finding says a costly decision went unreported, treat it as a C1 decision caught after the fact (see Decisions below) instead of sending it to the developer. Resume the same developer with the remaining Critical and Important findings verbatim; Minor findings are passed as optional. Go to 6.

If the developer answers a finding with `DISPUTES:`, that dispute is a decision (K15): classify it with `fa-cycle:decision-policy`, with the finding, the developer's reason and both options. If the outcome sides with the developer, drop that finding.

## Decisions

Follow the `fa-cycle:decision-policy` skill. Log every decision in `<plan-name>.decisions.md` next to the plan. For a decision caught after the fact (K12): ask the user. Approved → log it and continue. Rejected → resume the same developer with "Undo this: <decision>. Use <alternative> instead." and go back to 4; that counts as a round.

## 6. Rounds (K5)

A round is one resume of the developer after a failed verify or a FIX verdict. After the fix, go back to 4. After **3 rounds** that still fail, mark the step `[!]`, put the latest findings or verify output in its notes, and go to 7.

## 7. Finish the step

- Done: mark the step `[x]` and add a notes line: date, rounds used, and the number of decisions (asked and auto). Then commit everything, plan and decisions file included: `git add -A` then `git commit -m "<type>(<scope>): <step title> (S<n>)"`. Use `feat` unless the step is clearly docs, test or fix work.
- Blocked: don't commit the step's code. Commit only the plan and decisions files with the `[!]` marker and notes: `git commit -m "chore(plan): block S<n>" -- <plan file> <decisions file>`. Leave the step's code uncommitted, and say so in the report.

Never push and never open a PR.

## 8. Report

Reply with a short block:

```
STEP: S<n> <title> → DONE | BLOCKED
ROUNDS: <n>
COMMIT: <sha> | none
DECISIONS: asked <n>, auto <n>, caught after the fact <n>
MINOR FINDINGS: <n> (in notes)
NEXT: S<m> <title> | none ready
```
