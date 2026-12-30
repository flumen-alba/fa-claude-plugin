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

## S3 — an error from `light.py diff` ends the light path

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: leave the light path; stop the run; stay on the light path
- Choice: leave the light path
- By: user
- Cost if wrong: edit one sentence in run-plan
- Date: 2026-12-29

## S3 — an old `light: on` note is removed when `start` says full

- Class: C2
- Rule: rule 2
- Basis: spec: "normal steps lose their refiner or explorer" (Review focus) and "Otherwise refine as today" (2.5)
- Source: assumption
- Options: remove it in 2.5; remove it when the step is blocked; leave it
- Choice: remove it in 2.5
- By: auto
- Cost if wrong: edit one sentence in run-plan
- Date: 2026-12-29

## S3 — on leaving, the refiner is called before the note is replaced

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: refiner first; replace the note first
- Choice: refiner first, so an interrupted run checks the diff again
- By: auto
- Cost if wrong: edit one sentence in run-plan
- Date: 2026-12-29

## S3 — the refiner's result on leaving is noted as `refiner: <verdict> <date>`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:60
- Source: assumption
- Options: note the real verdict; always note `READY`; add no note
- Choice: note the real verdict
- By: auto
- Cost if wrong: edit one sentence in run-plan
- Date: 2026-12-29

## S3 — at round 3 the step leaves before the fresh developer starts

- Class: C2
- Rule: rule 2
- Basis: spec: "Whenever a step has left, make a new brief with the explorer's context before starting a fresh developer"
- Source: assumption
- Options: leave before the fresh developer; call the refiner after round 3, before review
- Choice: leave before the fresh developer
- By: auto
- Cost if wrong: edit one sentence in run-plan
- Date: 2026-12-29

## S3 — one-step mode's list of late decisions names section 6 too

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "one-step mode needs no new pause class: the late decisions use `late`"
- Source: assumption
- Options: "3, 4, 5 and 6"; leave "3, 4 and 5"
- Choice: "3, 4, 5 and 6"
- By: auto
- Cost if wrong: edit one word in run-plan
- Date: 2026-12-29

## S4 — the diagram also has an arrow from the refiner to the reviewer

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:92
- Source: assumption
- Options: add the arrow; only the two arrows the step names
- Choice: add the arrow
- By: auto
- Cost if wrong: edit one line of the diagram
- Date: 2026-12-29

## S4 — the refiner's arrow labels say when they apply

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:92
- Source: assumption
- Options: relabel; leave the labels and explain it in the prose
- Choice: relabel
- By: auto
- Cost if wrong: edit two labels of the diagram
- Date: 2026-12-29

## S4 — the verify node names `light.py`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:92
- Source: assumption
- Options: name it in the node; a separate node; no mention
- Choice: name it in the node
- By: auto
- Cost if wrong: edit one label of the diagram
- Date: 2026-12-29

## S4 — the fix round 3 exit has no arrow

- Class: C2
- Rule: rule 2
- Basis: spec: "the diagram has both arrows"
- Source: assumption
- Options: prose only; add an arrow
- Choice: prose only
- By: auto
- Cost if wrong: add one line to the diagram
- Date: 2026-12-29

## S4 — the section follows "Step briefs and the explorer"

- Class: C2
- Rule: rule 3 (not visible: layout of the docs, no behaviour)
- Basis: none
- Source: assumption
- Options: there; after "Writing a plan"; near "Security review"
- Choice: after "Step briefs and the explorer"
- By: auto
- Cost if wrong: move one section
- Date: 2026-12-29

## S4 — two existing README sections mention the light path

- Class: C2
- Rule: rule 2
- Basis: spec: "Do the full docs check from `CLAUDE.md`."
- Source: assumption
- Options: update them; leave them
- Choice: update them
- By: auto
- Cost if wrong: edit two sentences
- Date: 2026-12-29

## S4 — the section says a user may add the mark by hand

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/plan-format/SKILL.md:51
- Source: assumption
- Options: say it; name only `write-plan`
- Choice: say it
- By: auto
- Cost if wrong: edit one sentence
- Date: 2026-12-29

## Cleanup — fix three findings, render the diagram and rehearse once

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: cleanup
- Options: fix the `write-plan` mark; fix `verify.py` file names; wrap the README line; render the diagram; test leaving the light path; drop
- Choice: fix the first three in S5; render the diagram once and rehearse leaving the light path once in a throwaway repo, neither added to the repo
- By: user
- Cost if wrong: revert one commit
- Date: 2026-12-29

## S5 — one test with a tracked and an untracked subtest

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "Add a test for both."
- Source: assumption
- Options: one test with subtests; two tests; test only `changed()`
- Choice: one test with subtests
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-29

## S5 — write-plan's report doesn't call out a removed mark

- Class: C2
- Rule: rule 3 (message wording)
- Basis: none
- Source: assumption
- Options: leave `LIGHT:` and `OPEN:` as they are; list removed marks
- Choice: leave them
- By: auto
- Cost if wrong: edit one line of write-plan
- Date: 2026-12-29

## S5 — the README does not mention the mark removal

- Class: C2
- Rule: rule 2
- Basis: spec: "Change no words."
- Source: assumption
- Options: leave it out; add a sentence
- Choice: leave it out
- By: auto
- Cost if wrong: add one sentence
- Date: 2026-12-29
