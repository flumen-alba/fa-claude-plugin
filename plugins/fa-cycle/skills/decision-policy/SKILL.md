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

| Class | When | Action |
|---|---|---|
| C1 | costly | Ask the user. |
| C2 | cheap, and confidence ≥ 0.8 | Decide, log, continue. |
| C3 | cheap, and confidence < 0.8 | Ask the user. |

Confidence is the developer's number from its `ASSUMPTIONS:` or `RECOMMENDATION:`, or your own if it gave none. When unsure whether something is costly, treat it as costly.

## Sources of decisions

- **`DECISION_NEEDED`** from the developer: classify, then ask (C1, C3) or answer with its recommendation (C2).
- **`ASSUMPTIONS:`** after `DONE`: classify each item. C2 items are logged as `auto`. C1 or C3 items are decisions caught after the fact.
- **Diff tripwire** hits (`tripwires.py`): always C1, caught after the fact, unless that exact change was already approved in `decisions.md` for this step.
- **Reviewer** finding about an unreported costly decision: C1, caught after the fact.
- **Dispute** of a Critical or Important finding: classify the disputed choice like any decision (K15).

## Caught after the fact (K12)

Ask the user, showing what changed and the alternative. If they approve, log it and continue. If they reject it, resume the same developer with "Undo this: <decision>. Use <alternative> instead.", then verify again. That counts as a round.

## Asking

Use AskUserQuestion. One question per decision, at most 4 per call. Put the recommended option first with "(Recommended)". The question names the step and the file, so it stands on its own.

## decisions.md

Kept next to the plan, as `<plan-name>.decisions.md` (for `docs/plans/0007-csv.md`: `docs/plans/0007-csv.decisions.md`). Create it with a `# Decisions — <plan title>` heading. Append one entry per decision:

```markdown
## S<n> — <short decision>

- Class: C1 | C2 | C3
- Rule: <K3 rule number and name, or "cheap">
- Source: developer question | assumption | tripwire | reviewer | dispute
- Options: <A>; <B>
- Choice: <chosen option>
- By: user | auto
- Confidence: 0.x
- Date: YYYY-MM-DD
```

Commit it with the step.
