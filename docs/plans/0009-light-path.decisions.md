# Decisions — 0009 — Light path for docs and small steps

## S1 — file names with spaces or non-ASCII characters

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: none
- Source: concern
- Options: fix in S1; a separate step; leave as a concern
- Choice: fix in S1: both scripts read whole names with `-z`, and light.py uses all their hits
- By: user
- Cost if wrong: edit two functions and their tests
- Date: 2026-12-29

## S1 — a rename counts under both names

- Class: C2
- Rule: rule 2
- Basis: spec: "`unlisted-file` for a changed file"
- Source: assumption
- Options: list both names; list only the new name
- Choice: list both names
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — secret and sink hits print the bare path, once per rule and path

- Class: C2
- Rule: rule 2
- Basis: spec: "one `LIGHT: leave: <rule>: <path>` line per hit"
- Source: assumption
- Options: bare path; `path:line`
- Choice: bare path
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — wording of the `PATH: full` reasons

- Class: C2
- Rule: rule 3 (message wording)
- Basis: none
- Source: assumption
- Options: the developer's texts; other wording
- Choice: the developer's texts
- By: auto
- Cost if wrong: edit the texts and their tests
- Date: 2026-12-29

## S1 — `start_reasons` for an unknown step

- Class: C2
- Rule: rule 2
- Basis: spec: "`start_reasons(plan_text, sid) -> list` of strings, empty when the step may be light"
- Source: assumption
- Options: return one reason; raise KeyError; return an empty list
- Choice: return one reason
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — which notes lines end the light path

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/headless.py:214
- Source: assumption
- Options: the line starts with the word, after an optional date; the word anywhere
- Choice: the line starts with the word
- By: auto
- Cost if wrong: edit one pattern and its test
- Date: 2026-12-29

## S1 — globs under `Files:` are not expanded

- Class: C2
- Rule: rule 2
- Basis: spec: "neither under `Files:` nor in a folder listed there with a trailing `/`"
- Source: assumption
- Options: no expansion; expand globs
- Choice: no expansion
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — a failed git call or a non-UTF-8 plan exits 2

- Class: C2
- Rule: rule 2
- Basis: spec: "Bad usage, an unknown step or an unreadable plan exits 2 with a message on stderr"
- Source: assumption
- Options: exit 2 with a message; a traceback with exit 1, the code for `leave`
- Choice: exit 2 with a message
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — tripwires.py and security_scope.py print UTF-8

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/write-plan/plan_check.py:205 (scripts here write UTF-8)
- Source: assumption
- Options: always UTF-8; system encoding with escapes
- Choice: always UTF-8
- By: auto
- Cost if wrong: edit two output lines
- Date: 2026-12-29

## S1 — run on their own, the two scripts list a rename under its new name only

- Class: C2
- Rule: rule 2
- Basis: spec: "Output and exit codes stay the same"
- Source: assumption
- Options: new name only; both names
- Choice: new name only
- By: auto
- Cost if wrong: edit one default argument
- Date: 2026-12-29

## S1 — for a rename, only the lines the diff adds are scanned

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/security_scope.py:7 (the lines the change adds)
- Source: assumption
- Options: only added lines; the whole moved file
- Choice: only added lines
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — names with quotes, backslashes or control characters are unquoted too

- Class: C2
- Rule: rule 2
- Basis: spec: "Both scripts read whole file names from git (`-z`)"
- Source: assumption
- Options: unquote every quoted name; only non-ASCII names
- Choice: unquote every quoted name
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — wording of the `Size:` problems

- Class: C2
- Rule: rule 3 (message wording)
- Basis: code: plugins/fa-cycle/skills/write-plan/plan_check.py:130
- Source: assumption
- Options: one line per reason with a prefix; the bare reason; all reasons on one line
- Choice: one line per reason with a prefix
- By: auto
- Cost if wrong: edit the texts and their tests
- Date: 2026-12-29

## S2 — a wrong `Size:` value is reported whatever the marker

- Class: C2
- Rule: rule 2
- Basis: spec: "report a `Size:` value other than `light`, and each `start_reasons` result for a marked step whose marker is `[ ]`"
- Source: assumption
- Options: always; only on `[ ]` steps
- Choice: always
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-29

## S2 — write-plan removes the mark, never the path, when a path rules it out

- Class: C2
- Rule: rule 2
- Basis: spec: "a script decides who gets and who loses the light path, never the orchestrator's judgement"
- Source: assumption
- Options: remove the mark; say nothing; ask the user
- Choice: remove the mark
- By: auto
- Cost if wrong: edit one or two sentences in write-plan
- Date: 2026-12-29

## S2 — write-plan leaves the mark out when in doubt and lists every changed file

- Class: C2
- Rule: rule 2
- Basis: spec: "propose the mark only for"; code: plugins/fa-cycle/skills/run-plan/light.py:14
- Source: assumption
- Options: say both; state only the two qualifying cases
- Choice: say both
- By: auto
- Cost if wrong: edit one or two sentences in write-plan
- Date: 2026-12-29

## S2 — form of the `LIGHT:` report line

- Class: C2
- Rule: rule 3 (message wording)
- Basis: code: plugins/fa-cycle/skills/write-plan/SKILL.md:69
- Source: assumption
- Options: IDs with the reason, or none; IDs only; no line when empty
- Choice: IDs with the reason, or none
- By: auto
- Cost if wrong: edit one or two sentences in write-plan
- Date: 2026-12-29

## S2 — plan-format's self-check sentence mentions the mark

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: mention it; leave the sentence as it was
- Choice: mention it
- By: auto
- Cost if wrong: edit one sentence
- Date: 2026-12-29
