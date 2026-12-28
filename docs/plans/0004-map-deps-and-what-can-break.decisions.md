# Decisions — 0004 — map-dependencies and what-can-break

## S1 — an endpoint has a path when the part after the method contains a "/"

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: none
- Source: assumption
- Options: any "/" means a path; the path must start with "/"; only known HTTP methods count
- Choice: any "/" means a path; the method is a first word without "/" followed by a space
- By: user
- Cost if wrong: edit one function and its tests, rebuild stored maps
- Date: 2026-12-27

## S1 — ":word" is a parameter unless it follows a word character, "}" or "]"

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: convention
- Source: assumption
- Options: not after a word or parameter; every ":word"; only directly after "/"
- Choice: not after a word or parameter
- By: user
- Cost if wrong: edit one pattern and its tests, rebuild stored maps
- Date: 2026-12-27

## S1 — "[[...slug]]" is one parameter

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: convention
- Source: assumption
- Options: one parameter; match only single brackets
- Choice: one parameter
- By: user
- Cost if wrong: edit one pattern and its tests, rebuild stored maps
- Date: 2026-12-27

## S1 — map entries keep the name as the repo wrote it

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: spec: "Each producer and consumer is its entry plus `"repo"`"
- Source: assumption
- Options: as the repo wrote it; normalised name
- Choice: as the repo wrote it
- By: user
- Cost if wrong: edit build_map and rebuild stored maps
- Date: 2026-12-27

## S1 — fixed order for repos, entries without file or line, and ties

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: spec: "the same facts in a different order give an identical map"
- Source: assumption
- Options: fixed order everywhere; input order for ties
- Choice: fixed order: repos by name, entries without file or line first, ties by JSON text
- By: user
- Cost if wrong: edit the sort key and rebuild stored maps
- Date: 2026-12-27

## S1 — mentions returns False for an empty text

- Class: C3
- Rule: rule 4 (visible, not decided by spec or code)
- Basis: none
- Source: assumption
- Options: False; raise an error; True
- Choice: False
- By: user
- Cost if wrong: edit one line and its test
- Date: 2026-12-27

## S1 — validate_facts reports wrong types as problems

- Class: C3
- Rule: rule 4 (visible, not decided by spec or code)
- Basis: none
- Source: assumption
- Options: report as problems; raise an error
- Choice: report as problems
- By: user
- Cost if wrong: edit validate_facts and its tests
- Date: 2026-12-27

## S1 — a name of only spaces counts as empty

- Class: C3
- Rule: rule 4 (visible, not decided by spec or code)
- Basis: none
- Source: assumption
- Options: reject it; accept it
- Choice: reject it
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S1 — validate_facts also checks the dates and source

- Class: C3
- Rule: rule 4 (concern that the spec is incomplete; always asked)
- Basis: none
- Source: concern
- Options: check that scanned and not_seen_since are YYYY-MM-DD and source is scan or manual; keep the list of problems in the step
- Choice: add the checks
- By: user
- Cost if wrong: remove a few checks and their tests
- Date: 2026-12-27

## S1 — word boundaries apply at both ends of the text, and letters include non-ASCII ones

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "At an end of the text that is a letter, digit or `_`, the next character in the line must not be one"
- Source: assumption
- Options: both ends, any letter; only the end; ASCII only
- Choice: both ends, any letter
- By: auto
- Cost if wrong: edit one pattern and its tests
- Date: 2026-12-27

## S1 — messages start with the place of the entry

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: none
- Source: assumption
- Options: prefix such as consumes[1]:; no position; name the entry
- Choice: prefix with the place
- By: auto
- Cost if wrong: edit the message text and its tests
- Date: 2026-12-27

## S1 — absolute and ".." file paths are checked as text, the same on every OS

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "everything works on Windows and macOS"
- Source: assumption
- Options: check the text for both separators and drive letters; os.path.isabs
- Choice: check the text
- By: auto
- Cost if wrong: edit one helper and its tests
- Date: 2026-12-27

## S1 — file and line of a manual entry are checked when given

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "a `manual` entry may leave out `file` and `line`"
- Source: assumption
- Options: check them when given; skip the check for manual entries
- Choice: check them when given
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S1 — no type annotations in depmap.py

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/run-plan/paths.py:11
- Source: assumption
- Options: no annotations; annotations with a __future__ import
- Choice: no annotations
- By: auto
- Cost if wrong: add annotations
- Date: 2026-12-27

## S1 — wording of the date and source messages

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: none
- Source: assumption
- Options: "<key> is not a YYYY-MM-DD date: <value>" and "unknown source: <value>"; other wording
- Choice: as built
- By: auto
- Cost if wrong: edit the message text and its tests
- Date: 2026-12-27

## S1 — an entry with an unknown source still needs file and line

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "a `manual` entry may leave out `file` and `line`"
- Source: assumption
- Options: require file and line; report only the unknown source
- Choice: require file and line
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S1 — a null source or not_seen_since is a problem

- Class: C2
- Rule: rule 2 (decided by the user's answer in "validate_facts also checks the dates and source")
- Basis: spec: "check that scanned and not_seen_since are YYYY-MM-DD and source is scan or manual" (that decision)
- Source: assumption
- Options: report null as a problem; treat null as absent
- Choice: report null as a problem
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S1 — run the map-dependencies tests in the verify skill

- Class: C1
- Rule: rule 1 (tripwire: verify commands changed)
- Basis: spec: "Add this folder's `unittest discover` command to the unit-test `Test:` line of the verify skill."
- Source: tripwire
- Options: approve; undo it
- Choice: approve
- By: user
- Cost if wrong: edit one line of the verify skill
- Date: 2026-12-27
