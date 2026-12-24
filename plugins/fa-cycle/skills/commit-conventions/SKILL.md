---
name: commit-conventions
description: The fa-cycle commit message format (Conventional Commits subject with the step ID, plus Rounds, Decisions and Security trailers) and the one-commit-per-step rule, with the script that checks them. Use when run-plan commits a step or blocks one, when writing any commit by hand on a branch that runs an fa-cycle plan, or when checking a branch's history.
---

# Commit conventions

A run's history should read as the plan: one commit per finished step, each saying which step it is and how it went. `commits.py` in the run-plan skill's folder checks the rules below, so a commit is checked by a script, not by eye (K10).

## Step commit

```
<type>(<scope>): <summary> (S<n>)

Rounds: <n>
Decisions: asked <n>, auto <n>
Security: ran | skipped
```

- **type**: `feat` for new behaviour, `fix` for a bug fix, `docs` for documentation only, `test` for tests only, `refactor` for a change that keeps behaviour, `chore` for anything else (build, config, the plan itself). Pick by what the step's diff does, not by what the plan calls it.
- **scope**: one lowercase word or kebab-case name (`a-z`, `0-9`, `-`) for the part of the code the step changes most: a module, package, skill or folder. Required in a step commit.
- **summary**: the step's title as the plan writes it, backticks included. No full stop at the end.
- **step ID**: `(S<n>)` at the very end of the subject, once, and it is the step being committed. A step ID in the summary itself (for example "replace S3's parser") is fine.
- The whole subject is at most 72 characters. If the title is too long, shorten the summary, never the ID.
- **Trailers**: a blank line after the subject, then these three lines, in this order. They are git trailers, so `git log --format='%h %(trailers:key=Rounds,valueonly)'` reads them back.
  - `Rounds:` the rounds the step used (0–3).
  - `Decisions:` decisions logged for the step, asked (the user answered) and auto.
  - `Security:` `ran` or `skipped`, as in the step's notes.

Example:

```
feat(slugs): Slugify helper (S1)

Rounds: 0
Decisions: asked 0, auto 2
Security: skipped
```

## Blocked step

A blocked step commits only the plan and decisions files (see run-plan, 7), leaving out the decisions file if it doesn't exist. Its subject is `chore(plan): block S<n>`, with no body and no trailers. Nothing else is needed: the reason is in the step's notes. Write the subject to the file `git rev-parse --git-path fa-cycle-commit-msg` names and check it with `commits.py message <file> --blocked S<n>` (see Checking). Then run `git add -- <plan file> <decisions file>`, so a decisions file created in this step is tracked, and commit with `git commit -F <file> -- <plan file> <decisions file>`. Leave out the decisions file in both commands if it doesn't exist.

## Other commits

A commit made by hand, outside a step (fixing the plan, a note after a run), uses the same `<type>(<scope>): <summary>` subject, at most 72 characters, without `(S<n>)` and without trailers. Example: `docs(plan): record S14 live run result`. run-plan's phase review commits the plan and decisions files the same way, as `docs(plan): phase <n> review`. Its scope is optional.

## One commit per step

- A finished step is **exactly one commit**: its code, its tests, the plan's `[x]` marker and notes, and its decisions file entries, together. `git add -A` takes them all once the stray-files rule (run-plan, 4) has run.
- No commits while a step is in progress: none after a round, none for a work-in-progress save. The developer never commits.
- Never amend or rewrite a step commit (the run guard refuses `--amend`). A mistake found after the commit is fixed in a later step or by hand in a new commit.
- If the commit itself fails (a pre-commit hook, say), fix the cause and run the same commit again. It is still the step's one commit.
- So in a run's history each step ID appears in at most one step commit, and that commit changes the step's marker to `[x]`.

## Checking

From the repo root, with `<dir>` the run-plan skill's folder:

- Before a commit: write the message to a file and run `python3 <dir>/commits.py message <file> --step S<n>` (or `--blocked S<n>` for a blocked step, or no option for an other commit). Exit 0 prints `COMMIT: ok`; exit 1 prints one `COMMIT: <problem>` line each. Then commit with `git commit -F <file>`.
- If `python3` is not found (a python.org install on Windows has only `python`), run the same command with `python`.
- After a run: `python3 <dir>/commits.py range <base>..<head> --plan <plan file>` checks every commit in the range, that no step ID is in two step commits, and that each step commit marks its step `[x]` in the plan. It prints `COMMIT: <sha> <problem>` lines, then `COMMIT: <n> checked, <n> bad`.
