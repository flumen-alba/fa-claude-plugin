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

Other header keys (Date, Source, ...) are allowed. Text after the backticked command on the `Verify:` line is a comment.

## Phases

`## Phase <n> — <name>`. Phases group steps; they carry no state. Sections whose heading does not start with `Phase` are not phases.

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
- the work — free bullets saying what to build (the deliverables).
- `Depends on: S2, S5` — optional. Without it, the step depends on the step above it; the first step depends on nothing. `Depends on: none` makes a step independent.
- `Files:` — optional. Paths to create, modify and test.
- `Interfaces:` — optional, with `Consumes:` and `Produces:` sub-bullets giving exact names or signatures. A developer sees only its own step, so this is how it learns its neighbours' names.
- `Tests:` — optional. Overrides the plan's `Tests:` for this step.
- `Accept when:` — required. Checkable criteria, inline or as sub-bullets.
- `Notes:` — optional, written by the orchestrator: decisions, findings, reasons for `[!]`. Append; never rewrite earlier notes.

## Readiness

A step is **ready** when its marker is `[ ]` and every step it depends on is `[x]`. A step that depends, directly or indirectly, on a `[!]` step is skipped. Steps are taken in file order.

## Sizing and self-check

- A step is the smallest unit with its own test cycle that a fresh reviewer can gate.
- Before handing a plan over, check: every step has `Accept when:`; no line says `TBD`, "handle edge cases" or similar vagueness; names used in `Interfaces:` match across steps; every `Depends on:` ID exists.

## Example

```markdown
# 0007 — CSV export

- Status: Not started
- Verify: `npm test && npm run lint`
- Costly paths: `src/api/**`
- Branch: `feat/csv-export`

## Phase 1 — Export

### [x] S1. Row serializer

- Value: everything else builds on it.
- Add `toCsvRow(record)` that quotes commas, quotes and newlines.
- Files: `src/export/csv.ts`, `src/export/csv.test.ts`
- Interfaces:
  - Produces: `toCsvRow(record: Record<string, unknown>): string`
- Accept when: the tests cover quoting, empty values and unicode.
- Notes:
  - 2026-12-20 auto-decision (C2, 0.9): empty values become `""`.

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
