---
name: plan-format
description: The Markdown format of an fa-cycle implementation plan (header lines, phases, S<n> steps, status markers, dependencies, notes). Use when reading, writing, validating or updating a plan file, including when run-plan picks or marks a step.
---

# Plan format

A plan is one Markdown file, usually `docs/plans/NNNN-<name>.md`. The file is the run's state: status lives in the step headings, and decisions and progress live in step notes. Anything the format does not define (intro text, constraint lists, tables) is allowed and ignored by tools.

## Header

The first line is `# <title>`. Right under it is a bullet list of `- Key: value` lines:

| Key | Required | Meaning |
|---|---|---|
| `Status:` | yes | `Not started`, `In progress`, `Done` or `Blocked` |
| `Verify:` | yes, unless the project has a verify skill | One shell command, in backticks, that must pass after every step. It may chain linting: `` `npm test && npm run lint` ``. A project's `.claude/skills/verify/SKILL.md` (with `Test:`, `Lint:` and `Format:` lines) takes its place; without backticks the line is only a pointer, e.g. `- Verify: from .claude/skills/verify` |
| `Costly paths:` | no | Comma-separated globs (public API, schema). Changes there always go to the user (diff tripwires). |
| `Security paths:` | no | Comma-separated globs. Changes there always get the security reviewer, on top of its built-in path and keyword rules. |
| `Tests:` | no | Kinds of tests required, overriding the default "unit, plus integration across a boundary". Example: `unit + e2e` |
| `Branch:` | no | Branch the plan is built on. |
| `Review focus:` | no | Sub-bullets, one per likely failure mode of the whole plan, each with the test that would catch it: `- <failure mode> — <test>`. The developer and the reviewer both see it. |

Other header keys (Date, Source, ...) are allowed. Text after the backticked command on the `Verify:` line is a comment.

## Phases

`## Phase <n> — <name>`. Phases group steps; their only state is the phase review line. Sections whose heading does not start with `Phase` are not phases.

When every step of a phase is finished, run-plan reviews the phase as a whole and writes a `- Phase review: <date> <range> — <k> findings, added S<a> | added none` line, with the findings as sub-bullets, between the phase heading and its first step. That line marks the phase reviewed; delete it to have the phase reviewed again. Steps the review adds go at the end of the phase.

## Cleanup

At the end of the plan, run-plan collects the findings set aside during the run (`minor:` and `concern:` notes lines, Minor phase-review findings) and the user picks which to fix. It writes a `## Cleanup` section last in the file, with a `- Cleanup: <date> — <k> open, fixing <j> in S<m> | fixing none` line and the items as sub-bullets, followed by the cleanup step if any item is fixed. The line marks the cleanup done; delete it to have the cleanup run again. `## Cleanup` is not a phase, so it gets no phase review.

## Steps

Each step is a level-3 heading:

```
### [<marker>] S<n>. <title>
```

- `S<n>` is unique in the file and never reused. Find a step by matching `### [?] S<n>.` — the ID alone is enough.
- Markers: `[ ]` to do, `[~]` in progress, `[x]` done, `[!]` blocked.
- To change status, replace only the marker character in that heading line.

The step body is a bullet list. Recognised bullets, in this order:

- `Value:` — optional. Why the step matters.
- `Size: light` — optional; `light` is the only value. Marks a docs-only or small step that run-plan may build without the plan-refiner and the explorer; every later check stays. It needs `Files:` listing, in backticks, every file the step changes, tests included. A script decides whether the step gets the light path and keeps it: a listed or changed path that a tripwire or security rule flags, or a changed file that is not listed, rules it out.
- the work — free bullets saying what to build (the deliverables).
- `Depends on: S2, S5` — optional. Without it, the step depends on the step above it; the first step depends on nothing. `Depends on: none` makes a step independent.
- `Files:` — optional. Paths to create, modify and test.
- `Interfaces:` — optional, with `Consumes:` and `Produces:` sub-bullets giving exact names or signatures. A developer sees only its own step, so this is how it learns its neighbours' names.
- `Tests:` — optional. Overrides the plan's `Tests:` for this step.
- `Run:` and `Expected:` — optional, always together. One command, in backticks, that shows the step works, and what it should print or do. The developer runs it before reporting.
- `Accept when:` — required. Checkable criteria, inline or as sub-bullets.
- `Notes:` — optional, written by the orchestrator: decisions, findings, reasons for `[!]`. Append; never rewrite earlier notes, except status lines that a skill keeps current (`refiner:`, `light:`, `in flight:`). `refiner: READY <date>`, written by run-plan, write-plan or check-plan, means the plan-refiner passed the step as it is now, and run-plan doesn't refine it again: delete the line if you edit the step.

## Readiness

A step is **ready** when its marker is `[ ]` and every step it depends on is `[x]`. A step that depends, directly or indirectly, on a `[!]` step is skipped. Steps are taken in file order.

## Sizing and self-check

- A step is the smallest unit with its own test cycle that a fresh reviewer can gate.
- Before handing a plan over, check: every step has `Accept when:`; no line says `TBD`, "handle edge cases" or similar vagueness; names used in `Interfaces:` match across steps; every `Depends on:` ID exists; a step marked `Size: light` may start on the light path. `python3 <fa-cycle>/skills/write-plan/plan_check.py <plan>` checks these by script; the `write-plan` skill runs it and then the plan-refiner. For a plan written by hand or edited later, `/fa-cycle:check-plan <plan>` does the same and also runs the verify command once.

## Example

```markdown
# 0007 — CSV export

- Status: Not started
- Verify: `npm test && npm run lint`
- Costly paths: `src/api/**`
- Branch: `feat/csv-export`
- Review focus:
  - a field with a newline splits a row — a test with `"a\nb"` in a field
  - the export loads every record at once — a test that counts rows held in memory

## Phase 1 — Export

### [x] S1. Row serializer

- Value: everything else builds on it.
- Add `toCsvRow(record)` that quotes commas, quotes and newlines.
- Files: `src/export/csv.ts`, `src/export/csv.test.ts`
- Interfaces:
  - Produces: `toCsvRow(record: Record<string, unknown>): string`
- Run: `npm test -- csv`
- Expected: the csv tests pass, none skipped
- Accept when: the tests cover quoting, empty values and unicode.
- Notes:
  - 2026-12-20 auto-decision (C2, rule 2): empty values become `""`.

### [~] S2. Export endpoint

- Add `GET /api/export.csv` streaming all records.
- Interfaces:
  - Consumes: `toCsvRow`
- Accept when: a 10k-record export streams without loading all rows in memory.

### [ ] S3. README section

- Depends on: S1
- Document the CSV format.
- Accept when: the README has an "Export" section with an example row.
```
