---
name: review-rubric
description: The fa-cycle review rubric, a checklist (correctness, basic security, missing tests, unreported costly decisions, scope) and severity definitions (Critical, Important, Minor), plus the rules for a scoped re-review in fix rounds. Use when reviewing a diff for an fa-cycle plan step, or when grading or re-checking review findings.
---

# Review rubric

Every fa-cycle reviewer uses this rubric, so that the same diff gets the same findings whoever reviews it.

## Checklist

Work through all of it before writing findings.

1. **Correctness against the spec.** Every `Accept when:` criterion is met. Trace each through the code. Check edge cases the criteria name, and obvious ones they imply (empty input, boundaries, error paths).
2. **Basic security.** Injection (SQL, shell, path, template), secrets or credentials in code, missing authorization checks, unsafe handling of untrusted input (deserialization, unchecked sizes, path traversal).
3. **Missing tests.** Unless the plan or step has a `Tests:` line, every new or changed piece of logic needs a unit test, plus an integration test where the change crosses a boundary (process, network, database, file format, public API). Tests must actually assert the behaviour. If the plan header has `Review focus:`, each failure mode this step can cause needs the test it names, or one as strong. Untested logic is **Important**.
4. **Unreported costly decisions.** Flag as **Important** any change in the diff that adds, removes or upgrades a dependency (manifests, lockfiles, new imports of third-party packages); touches a schema or migration; changes a public API or a file matching `Costly paths:`; changes auth or security behaviour; or moves code across modules. Flag it even if it looks reasonable: the user must approve these.
5. **Scope.** Changes outside the step (refactors, unrelated edits) are **Minor**, or **Important** if they risk breaking something.

## Severity

- **Critical**: wrong behaviour on the main path, a security hole, data loss, or code that cannot work.
- **Important**: an unmet acceptance criterion, a bug on an edge case, missing tests, or an unreported costly decision.
- **Minor**: style, naming, clarity, small scope creep. Minor findings never block.

Grade each finding by its effect: what goes wrong, for whom, if it ships as it is. The checklist item that found it doesn't set its severity, and neither does how much work the fix is. Items 3 and 4 are the exceptions: they are always at least **Important**.

Report real problems only. Don't pad the list, and don't flag things the spec explicitly asked for.

## Finding format

One line per finding:

```
- [Critical|Important|Minor] <file>:<line> — <problem> — <fix>
```

The verdict is `FIX` if there is at least one Critical or Important finding, and `PASS` otherwise.

## Scoped re-review

In a fix round the reviewer gets the findings still open from the last review and the **fix diff**: only what changed since that review. Don't review the whole step again; that would move the goalposts each round.

1. For each open finding, decide from the fix diff and the current files whether the problem is gone. Mark it `ADDRESSED` or `NOT ADDRESSED`, with a few words of reason. A finding the fix only partly solves is `NOT ADDRESSED`.
2. Review the fix diff itself with the full checklist: a fix can add a new bug, drop a test, or bring in a dependency.
3. Each `NOT ADDRESSED` finding goes into the findings again, re-graded by effect. New problems from step 2 go in as new findings. Don't add findings about code the fix diff doesn't touch.
