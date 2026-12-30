---
name: write-plan
description: Turn a goal or a PRD into an fa-cycle implementation plan that run-plan can execute (plan-format header, small S<n> steps with Files, Interfaces, Run/Expected and checkable Accept when), then check it with plan_check.py and the fa-cycle:plan-refiner agent. Use when the user runs /fa-cycle:write-plan <goal or PRD path> or asks to write, draft or generate an fa plan.
argument-hint: <goal text | path/to/prd.md>
---

# write-plan

You write one plan file that `/fa-cycle:run-plan` can run without guessing. You run in the main session so you can ask the user and call the plan-refiner. Read the `fa-cycle:plan-format` skill first: the plan must follow it exactly.

Input: `$ARGUMENTS`. If it names a file, read it as the PRD or spec. Otherwise it is the goal. If it is empty, ask the user for the goal.

You write only the plan file. Don't write code, don't change branches, don't commit: the user reviews the plan and commits it.

## 1. Look at the repo

Spend a few reads, not a survey:

- **Verify.** If `.claude/skills/verify/SKILL.md` exists, the header says `- Verify: from .claude/skills/verify`. Otherwise find the test command (package.json scripts, pyproject or setup.cfg, Makefile, CI config) and use it in backticks, chained with a linter if one is set up. If there is no test setup at all, the first step creates one, and `Verify:` names the command that step sets up.
- **Layout and conventions.** Source and test folders, the test framework, and how neighbouring code is named. You need these for `Files:` and `Interfaces:`.
- **Plan file.** Plans live in `docs/plans/NNNN-<name>.md`: take the next free number (`0001` if there are none) and a short kebab-case name from the goal. If the user named a path, use it.
- **Risk.** Paths that are public API, schema or migrations go in `Costly paths:`. Auth, secrets, crypto or input parsing that the goal touches go in `Security paths:`.

## 2. Ask only what changes the plan

List the open questions whose answer would change which steps exist or what they produce: scope (in or out), a dependency to add, a public interface or data format, an external service. Ask them in one AskUserQuestion call (at most 4 questions, each with options and your recommendation first). Decide everything cheaper yourself and write it into the step as a fact.

If you can't ask (no AskUserQuestion, a non-interactive session), take your recommendation and list each such choice under `## Assumptions` at the top of the plan, so the user sees it before running.

## 3. Write the plan

Header:

- `# NNNN — <title>`, then `Status: Not started`, `Verify:`, `Branch: feat/<name>`, and `Costly paths:` and `Security paths:` when there are any. Add `Source:` with the PRD path when there is one.
- `Review focus:` with 3–5 sub-bullets: the ways this whole change is most likely to go wrong, each with the test that would catch it (`- <failure mode> — <test>`). Specific to this goal, not generic advice.
- A 2–4 line intro under the header saying what the plan delivers and what it leaves out.

Steps, in phases if there are more than about 6:

- **Size.** A step is the smallest piece with its own test cycle that a fresh reviewer can gate: usually one function, module, endpoint or command plus its tests, a few files at most. Unrelated deliverables are separate steps. Aim for 3–12 steps; if you need more, the goal is two plans.
- **Order.** Each step builds on finished ones. Start with the smallest thing that runs end to end; leave docs and polish for last. Write `Depends on:` only when the dependency is not simply the step above (`none` for independent steps).
- **Self-contained.** The developer sees only the header and its own step. Each step says what to build in concrete terms: names, paths, inputs and outputs, error behaviour. No "see above", no "as discussed".
- **Bullets**, in plan-format order: `Value:` (one line), `Size: light` if the step qualifies (next rule), the work bullets, `Depends on:` if needed, `Files:` (create, modify and test paths), `Interfaces:` with `Consumes:` and `Produces:` giving exact names and signatures whenever another step uses them, `Run:` and `Expected:` when one command shows the step works, and `Accept when:`.
- **Light mark.** Add `- Size: light` only to a docs-only step, or to a change of one behaviour in at most two files plus tests that adds no name under `Produces:`. Its `Files:` must list every file it changes, tests included. When in doubt, leave the mark out: the step then gets the full path.
- **Accept when** criteria are checkable by a test or by reading the diff: an input and its output, a named error, a file that exists with named content. Never "works well", "is robust", "handles edge cases", "clean", `TBD`: name the cases instead.
- **Names agree.** A name in a later step's `Consumes:` is spelled exactly as in the earlier step's `Produces:`, and the later step depends on it.

Write the file.

## 4. Check by script

Run `python3 "<this skill's base directory>/plan_check.py" <plan file> --root <repo root>`. If `python3` is not found (a python.org install on Windows has only `python`), run the same command with `python`. Fix every `PLAN:` problem (if a step can't be light because of a path it lists, remove the mark, never the path) and run it again until it prints `0 problems`.

## 5. Check with the refiner

Call `fa-cycle:plan-refiner` once for every step, with the plan path and the step ID. They are read-only, so send all the calls in one message. Count the `READY` verdicts. Then:

- `SPLIT` → apply the proposed steps in place of the step. The plan has not run yet, so renumber all steps `S1`, `S2`, ... in file order and update every `Depends on:` and `S<n>` reference to match.
- `UNCLEAR` → answer each question from the goal, the PRD or the repo when they answer it, and write the answer into the step. Ask the user (one AskUserQuestion call for all of them) only for questions that are costly in the plan-refiner's sense; otherwise decide and say so in the step.

Run `plan_check.py` again, then call the refiner again on the changed steps only. Stop after this second pass: report whatever is still not READY rather than looping. Remove the `- Size: light` line from every step that is still not READY, so that `run-plan` runs the refiner on it again before the build.

## 6. Report

Reply with:

```
PLAN: <path> — <n> steps, <n> phases
REFINER: first pass <n>/<n> READY; final <n>/<n> READY
CHANGED: <S<n> — split into S<a>–S<b> | clarified: <what>>, one line each, or none
LIGHT: <S<n> — why it qualifies>, one line each, or none (tell me which marks to remove)
ASKED: <question → answer>, one line each, or none
ASSUMED: <choice made without asking>, one line each, or none
OPEN: <S<n> — refiner's remaining reason>, or none
NEXT: review the plan, commit it, then /fa-cycle:run-plan <path>
```
