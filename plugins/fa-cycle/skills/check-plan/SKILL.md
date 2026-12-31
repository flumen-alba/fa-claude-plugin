---
name: check-plan
description: Check that a whole fa-cycle plan can run without stopping for something that could be settled now. Runs plan_check.py, the verify command once as a baseline and the fa-cycle:plan-refiner agent on every step still to do, flags steps the goal doesn't need, asks all open questions together, writes the answers into the plan, and ends with READY or NOT READY. Use when the user runs /fa-cycle:check-plan <plan.md>, or asks whether an fa plan is ready to run, such as one written by hand, edited after write-plan, or left for a while.
argument-hint: <path/to/plan.md>
---

# check-plan

You check a plan before `/fa-cycle:run-plan` runs it, so that questions come up now, together, and not one by one in the middle of the run. You run in the main session so you can ask the user and call the plan-refiner. Read the `fa-cycle:plan-format` skill first.

Plan: `$ARGUMENTS`. If it is empty, ask the user for the path.

You change only the plan file. Don't build anything, don't fix failing tests, don't change branches, don't commit.

`write-plan` uses sections 1 and 3 for its own checks, with the exceptions it names.

Read the plan. If a step is marked `[~]`, a run is in the middle of it: stop, change nothing, and tell the user to finish that step with `/fa-cycle:run-plan` first. If no step is `[ ]`, say there is nothing left to check and stop.

## 1. Shape

Run `python3 "<this skill's base directory>/../write-plan/plan_check.py" <plan file> --root <repo root>`. If `python3` is not found (a python.org install on Windows has only `python`), use `python` for every script here. Fix every `PLAN:` problem and run it again until it prints `0 problems`:

- Fix the form yourself (a heading, a missing `Status:`, a dependency that `Interfaces:` shows).
- If a step can't be light because of a path it lists, remove the mark, never the path.
- When the fix needs a choice the plan, its source or the repo doesn't settle (what a vague criterion should test), keep it as a question for section 4.
- Never change a step marked `[x]`. Report its problems on `OPEN:`; they don't make the plan NOT READY.

## 2. Baseline and scope

**Baseline.** Run `python3 "<this skill's base directory>/../run-plan/verify.py" <plan file> check` from the repo root, once. It can be slow: run it in the background and go on with the scope check and section 3 meanwhile. Read its result before section 4:

- `RESULT: PASS` → the baseline is good.
- `RESULT: FAIL` → name the failing command and tests. The plan is NOT READY, because `run-plan` runs the same commands after every step and would blame the first step. Exception: the first step to run says that it sets up or fixes exactly what fails.
- No commands found → NOT READY, unless the first step to run creates them. The user needs a `Verify:` line or a verify skill (template: `templates/verify/SKILL.md` in this plugin, two levels above this skill's base directory).

If `git status --porcelain` shows changes outside the plan and its decisions file, say in the report that the baseline includes them: `run-plan` will ask about them too.

**Scope.** The goal is the plan's title, its intro and the file named by `Source:`. Flag a `[ ]` step only when the goal can be met without it and no other step needs what it produces. Tests, docs and setup that the goal or the project's own rules (`CLAUDE.md`, the verify skill) call for are needed. If the plan states no goal beyond its title and you can't tell, flag nothing and say so in the report. A flagged step is a question for section 4: never remove one yourself.

## 3. Refine

Call `fa-cycle:plan-refiner` once for every `[ ]` step, with the plan path and the step ID, including steps that already have a `refiner:` line: the step may have changed since. The calls are read-only, so send them all in one message. Then, for each verdict:

- `READY` → nothing to change.
- `UNCLEAR` → answer each question from the plan, its source or the repo when they answer it, and write the answer into the step. A question that is costly in the plan-refiner's sense (a wrong guess means real rework, or the user would have to approve it) goes to the user in section 4. Decide any other yourself, write it into the step as a fact, and list it on `ASSUMED:`.
- `SPLIT` → a question for section 4: apply the split, or keep the step as it is. To apply it, put the proposed steps in place of the step. IDs are never reused, so check that the new ones are unused. A step that depended on the old ID, by name or because it came right after it, now depends on the last new piece.

After the changes (and the answers, in section 4), run `plan_check.py` again, then call the refiner again on the changed steps only. Stop after this second pass: whatever is still not READY goes on `OPEN:`.

**Notes.** At the end, record the result in the `Notes:` of every `[ ]` step, after removing any old `refiner:` line there:

- Its last verdict is `READY`, and the step has not changed since → `refiner: READY <date>`. `run-plan` then doesn't refine it again.
- The user kept a step whole after `SPLIT` → `refiner: user kept as is <date>`.
- Otherwise → no `refiner:` line, and remove a `- Size: light` line, so that `run-plan` refines the step before the build.

## 4. Ask

Ask everything that is still open in one go: questions from the shape check, scope flags (keep or remove), splits, and costly refiner questions. Use AskUserQuestion, with options and your recommendation first. It takes at most 4 questions, so with more, make further calls right after each other, before you change anything. Each question names its step and says what the step is about.

Write each answer into the text of the step it belongs to, as a fact the developer can build from: the developer sees only the plan header and its own step. An answer that affects several steps goes in each of them. To remove a step, delete its section and leave the other IDs alone; a step that depended on it now depends on what the removed step depended on.

If you can't ask (no AskUserQuestion, a non-interactive session), don't choose for the user: list the questions on `OPEN:`, each with your recommendation. The plan is NOT READY.

Then do the second pass of section 3.

## 5. Report

The plan is `READY` when `plan_check.py` finds no problem in the steps still to do, the baseline is good (or excepted in section 2), every `[ ]` step is READY or was kept as is by the user, no question is open, and no step is marked `[!]`. Otherwise it is `NOT READY`. Reply with:

```
PLAN: <path> — <n> steps to do, <n> done, <n> blocked
BASELINE: PASS | FAIL — <command and failing tests> | none — <why> (add "with uncommitted changes" if there were any)
REFINER: first pass <n>/<n> READY; final <n>/<n> READY
CHANGED: <S<n> — what changed>, one line each, or none
ASKED: <question → answer>, one line each, or none
ASSUMED: <S<n> — choice made without asking>, one line each, or none
OPEN: <S<n> or baseline — what is missing, and your recommendation>, one line each, or none
NEXT: <READY: review the plan's diff, commit it, then /fa-cycle:run-plan <path>. NOT READY: what to do first, then /fa-cycle:check-plan <path>>
VERDICT: READY | NOT READY
```

If the user edits a step after this, its `refiner: READY` line no longer holds: they should delete the line or run check-plan again. Say so in one line under the block when the verdict is READY. READY means that nothing known now would stop the run; a developer can still find a costly decision while building.
