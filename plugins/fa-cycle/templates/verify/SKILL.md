---
name: verify
description: This project's test, lint and format commands. Use when asked to verify, test, lint or format the project, and before reporting work as done.
---

# verify

The commands that decide whether work in this project is done. fa-cycle's
`run-plan` reads the lines below with a script, so keep their shape:
`- Test:`, `- Lint:` or `- Format:`, then one command in backticks. A kind can
have several lines; they run in order. Leave a kind out if the project has none.

- Test: `python3 -m pytest -q`
- Lint: `ruff check {files}`
- Format: `ruff format {files} && ruff check --fix {files}`

## Rules

- **Test** and **Lint** only check; they must not change files. Verify passes
  when every Test and Lint command exits 0.
- **Format** changes files to fix style. run-plan runs it once a step has passed
  review, then runs Test and Lint again before it commits.
- `{files}` is replaced by the files the current change touches (quoted), so
  Lint and Format stay inside the change. A command with `{files}` is skipped
  when nothing changed. Leave `{files}` out to run on the whole project.
- Commands run through bash from the repository root.

## Running it by hand

Run each Test and Lint command above from the repository root, or:
`python3 "<fa-cycle plugin>/skills/run-plan/verify.py" <plan.md> check`
(`fix` runs Format; `show` prints the commands found).
