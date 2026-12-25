---
name: run-report
description: The fa-cycle run report, a fixed template (steps done with commits, review rounds, decisions made automatically with their class and basis, questions asked, blocked and skipped steps, deferred Minor findings, phase reviews, cleanup, commit check), built by report.py from the plan, its decisions file and git. Use when run-plan finishes or stops, or when the user asks for a report on a plan run, including checking an unattended one afterwards.
argument-hint: <path/to/plan.md> [since <commit>]
---

# run-report

A run leaves its whole record behind: step markers and notes in the plan, entries in `<plan-name>.decisions.md`, and one commit per step with `Rounds:`, `Decisions:` and `Security:` trailers. The report is built from that record by a script (K10), not from memory, so it is the same whether run-plan writes it at the end of a run or you write it a day later for an unattended run.

## Making the report

From the repo root:

```
python3 "<this skill's base directory>/report.py" <plan file> [--since <commit>] [--started <time>]
```

If `python3` is not found (a python.org install on Windows has only `python`), run the same command with `python`.

- `--since`: the commit the run started from. run-plan notes it in preflight. Run by hand without it, the report covers everything since the branch left `main` (or `master`).
- `--started`: the run's start time (ISO or Unix seconds), so the first step gets a time. Every later step is timed from the commit before it.

It writes the report to `.git/fa-cycle/run-report.md` (never committed), prints it, and ends with `REPORT: <path>`. Reply with the report as printed. Don't rewrite, shorten or re-grade it; add anything the script can't know (why the run stopped, tokens) as lines after it.

## Template

```
# Run report — <plan title>

RUN: <plan> on <branch>, <since>..<head> — <n> done, <n> blocked, <n> skipped, <n> left
PLAN STATUS: <the plan's Status:>

## Steps done
| Step | Title | Commit | Rounds | Decisions | Security | Time |

## Review rounds
- S<n> — round <R>/3: <reason>

## Decisions made automatically
- S<n> — <decision> — <class>, rule <n>; basis: <basis>; choice: <choice>; cost if wrong: <cost>

## Questions asked
- S<n> — <decision> (<class>, <source>) — options: <A; B> → <choice>

## Blocked
- S<n> <title> (this run | before this run) — blocked <date>: <reason>; stash: "<name>"

## Skipped
- S<n> <title> — depends on S<m> (blocked)

## Deferred minor findings
- S<n> — <finding>   (or: - Phase <n> review — <finding>)

## Concerns
- S<n> — <concern>

## Phase reviews
- Phase <n> — <the plan's phase review line>

## Cleanup
- Cleanup: <the plan's cleanup line>
  - <its items>

## Commits
COMMIT: <n> checked, <n> bad

## Next
NEXT: S<m> <title> | phase <n> review | cleanup of the open findings | none ready
REVIEW AND MERGE: git log --oneline <since>..<branch>, then git diff <since>...<branch>; push and open a PR yourself when happy.
```

An empty section says `- none`. Every section is always there, so a reader (or a script) can check a run by section.

**Confidence.** Since S22 a decision has no confidence number: the class comes from fixed rules over facts (see `fa-cycle:decision-policy`). What tells you how safe an automatic decision was is its rule and its basis, a spec quote or a file and line, plus its cost if wrong. Read those, not a score.

## Where each part comes from

| Section | Source |
|---|---|
| Steps done | step commits in the range (`... (S<n>)`) and their trailers |
| Review rounds | `round <R>/3:` lines in the notes of steps done or blocked in the range |
| Decisions, Questions | entries added to the decisions file since `--since`, committed or not: `By: auto`, then the rest |
| Blocked | every `[!]` step, with its last `blocked <date>:` and `stash:` notes lines |
| Skipped | `[ ]` steps that hang on a `[!]` step |
| Deferred minor findings | `minor:` notes lines of the run's steps, and findings marked `minor` under the phase reviews in the range |
| Concerns | `concern:` notes lines of the run's steps |
| Phase reviews | `docs(plan): phase <n> review` commits, with that phase's `- Phase review:` line |
| Cleanup | the plan's `- Cleanup:` line and its sub-bullets |
| Commits | `commits.py range <since>..HEAD --plan <plan>` |
| Next | a `[~]` step, else a phase waiting for its review, else the first ready step, else the cleanup when `cleanup.py` says it is due |

So the report is only as good as the notes. run-plan writes those lines in a fixed form for this reason: one `minor: <finding>` line per Minor finding, one `concern: <text>` line per developer concern, and the `round` and `blocked` lines described in its sections 6 and 7.
