---
name: decision-policy
description: How the fa-cycle run-plan orchestrator classifies a decision as C1, C2 or C3, when it must ask the user, and how it logs decisions in decisions.md. Use whenever run-plan meets a developer question, an ASSUMPTIONS list, a diff tripwire, a review flag about an unreported decision, or a dispute.
---

# Decision policy

Goal: keep the loop running, but never take a costly-to-reverse decision without the user.

## Costly to reverse (K3)

A decision is **costly** if it touches any of these. The list is fixed; your confidence never overrides it.

1. A dependency: adding, removing or upgrading a package, or changing a manifest or lockfile.
2. A database schema, migration or stored data format.
3. A public API, a wire or file format other code depends on, or a file matching the plan's `Costly paths:`.
4. Authentication, authorization, secrets, crypto or other security behaviour.
5. Project structure: moving code across modules, new top-level folders, new services.
6. Anything that deletes or rewrites user data, or history (git or otherwise).

Everything else is **cheap**: names, messages, defaults, internal helpers, edge-case behaviour within the step, test layout.

## Classes

You are the only one who classifies. The developer reports facts, not a class and not a confidence number (see the developer's `ASSUMPTIONS:` format). Classify each decision by these rules, in order; the first that matches wins:

1. **C1** if `affects:` names anything on the costly list above (dependency, schema or data format, public API or `Costly paths:`, security, structure, deleting user data). When unsure whether something is costly, treat it as costly.
2. **C2** if `basis:` cites the spec or the code: a quote from the step or plan header (`spec: "<quote>"`), or an existing file and line (`code: <file>:<line>`). Check that the quote or line really exists and that it rules out every listed alternative; if it doesn't, treat the basis as `none`. Whatever basis the developer gave (`convention` and `none` included), also look in the step text and plan header yourself for a phrase that rules out the alternatives: developers label the same decision differently, and the class must not depend on the label.
3. **C2** if `visible:` is `no`: only internal names, helpers, structure inside the step's files, or test layout change. The wording of a message counts as not visible, as long as it carries what the spec asks it to; which errors exist, and when they are raised, is visible.
4. **C3** otherwise: a visible behaviour (output, error text, exit code, what is written to files, accepted input) that neither the spec nor the code decides.

| Class | Action |
|---|---|
| C1 | Ask the user. |
| C2 | Decide, log, continue. |
| C3 | Ask the user. |

A `convention:` basis (a common practice that the code doesn't show) is not a citation: it falls through to rules 3 and 4. If the developer gave no facts (an older report, or a confidence number), work them out yourself from the diff, never from a number.

**Cost if wrong.** For every decision, write one line saying what it would take to undo it if it is wrong: for example "edit one function and its test", "migrate stored files", "callers break". It is logged, not used to classify.

## Sources of decisions

- **`DECISION_NEEDED`** from the developer: classify, then ask (C1, C3) or answer with its recommendation (C2).
- **`CONCERNS:`** after `DONE_WITH_CONCERNS`: a concern that the spec may be wrong or contradictory is C3: ask. Any other concern goes in the step's notes as a `concern: <text>` line, which the run report lists.
- **`ASSUMPTIONS:`** after `DONE`: classify each item. C2 items are logged as `auto`. C1 or C3 items are decisions caught after the fact.
- **Diff tripwire** hits (`tripwires.py`): always C1, caught after the fact, unless that exact change was already approved in `<plan-name>.decisions.md` for this step.
- **Reviewer** finding about an unreported costly decision: C1, caught after the fact.
- **Dispute** of a Critical or Important finding: classify the disputed choice like any decision (K15).
- **Refiner split**: the user's answer to a `SPLIT` verdict (apply, keep as is, or block). It changes the plan, so it is always asked; log it under the step's ID with `Class: C3`, `Rule: rule 4 (changes the plan; always asked)` and `Source: refiner split`.
- **Cleanup**: the user's answer on which open findings to fix at the end of the plan (run-plan, section 11). Always asked; log it under a `Cleanup` heading with `Class: C3`, `Rule: rule 4 (adds work the plan does not decide; always asked)` and `Source: cleanup`.
- **Phase review**: the user's answer on which proposed phase-review steps to add. Always asked; log it under a `Phase <n>` heading with `Class: C3`, `Rule: rule 4 (adds work the plan does not decide; always asked)` and `Source: phase review`.

## Caught after the fact (K12)

Ask the user, showing what changed and the alternative. If they approve, log it and continue. If they reject it, resume the same developer with "Undo this: <decision>. Use <alternative> instead.", then verify again. That counts as a round.

## Asking

Use AskUserQuestion. One question per decision, at most 4 per call. Put the recommended option first with "(Recommended)". The question names the step and the file, so it stands on its own.

## decisions.md

Kept next to the plan, as `<plan-name>.decisions.md` (for `docs/plans/0007-csv.md`: `docs/plans/0007-csv.decisions.md`). Create it with a `# Decisions — <plan title>` heading. Append one entry per decision. Its heading is one of the two below: `S<n>` for a decision about a step, `Phase <n>` for one about a whole phase (a phase review):

```markdown
## S<n> — <short decision>     (or ## Phase <n> — … for a phase review, ## Cleanup — … for the cleanup)

- Class: C1 | C2 | C3
- Rule: <classification rule 1–4, and for C1 the costly item>
- Basis: <spec: "<quote>" | code: <file>:<line> | convention | none>
- Source: developer question | assumption | concern | tripwire | reviewer | dispute | refiner split | phase review | cleanup
- Options: <A>; <B>
- Choice: <chosen option>
- By: user | auto
- Cost if wrong: <one line>
- Date: YYYY-MM-DD
```

Commit it with the step.
