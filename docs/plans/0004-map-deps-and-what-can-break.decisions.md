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

## S2 — commit must be 4 to 64 hex digits

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: none
- Source: assumption
- Options: 4 to 64 hex digits; full hash only; no check in facts
- Choice: 4 to 64 hex digits
- By: user
- Cost if wrong: edit one pattern and its tests; facts with other values must be rescanned
- Date: 2026-12-27

## S2 — entries in a facts file are sorted

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: none
- Source: assumption
- Options: sorted; keep the scan's order
- Choice: sorted by kind, name, file and line
- By: user
- Cost if wrong: edit one sort key and rescan
- Date: 2026-12-27

## S2 — validate_facts refuses control characters in name and file

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: none
- Source: assumption
- Options: refuse them; only clean the output
- Choice: refuse them in validate_facts too (changes what was built; also fixes the S1 minor finding)
- By: user
- Cost if wrong: remove one check and its test
- Date: 2026-12-27

## S2 — JSON input may have a BOM; text that is not valid UTF-8 is refused

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: accept a BOM and refuse bad text; refuse both; accept both
- Choice: accept a BOM and refuse bad text
- By: user
- Cost if wrong: edit one helper and its tests
- Date: 2026-12-27

## S2 — stale reports FRESH for a shortened hash of HEAD

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: FRESH; exact match only
- Choice: FRESH
- By: user
- Cost if wrong: edit one comparison and its test
- Date: 2026-12-27

## S2 — MISSING covers everything but the root of a repo with a commit

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: spec: "when the path is not a git repo" (does not decide subfolders or empty repos)
- Source: assumption
- Options: all are MISSING; accept subfolders; a separate reason for no commits
- Choice: all are MISSING
- By: user
- Cost if wrong: edit one helper and its tests
- Date: 2026-12-27

## S2 — the not seen number counts entries lost in this scan

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: lost in this scan; all entries not seen
- Choice: lost in this scan
- By: user
- Cost if wrong: edit one count and its test
- Date: 2026-12-27

## S2 — a NEW line without a file shows a dash

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: a dash; nothing
- Choice: a dash
- By: user
- Cost if wrong: edit one default and its test
- Date: 2026-12-27

## S2 — a broken stored facts file stops the command with exit 1

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: exit 1; exit 2; skip it and go on
- Choice: exit 1, for merge, build and stale
- By: user
- Cost if wrong: edit the error handling and its tests
- Date: 2026-12-27

## S2 — missing map folder: merge creates it, build exits 2, stale says never scanned

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: as built; merge refuses too; build writes an empty map
- Choice: as built
- By: user
- Cost if wrong: edit one check and its test
- Date: 2026-12-27

## S2 — parse_repos raises ValueError for a bad name, an empty path or a repeated name

- Class: C1
- Rule: rule 1 (item 3: an interface other steps depend on)
- Basis: none
- Source: assumption
- Options: raise ValueError; the last one wins if repeated
- Choice: raise ValueError
- By: user
- Cost if wrong: edit one function, its tests and its callers
- Date: 2026-12-27

## S2 — load_map raises when the map is missing or invalid, with a light check

- Class: C1
- Rule: rule 1 (item 3: an interface other steps depend on)
- Basis: none
- Source: assumption
- Options: raise with a light check; raise and check every entry; return an empty map
- Choice: raise: OSError if missing, ValueError if it is not a map
- By: user
- Cost if wrong: edit one function, its tests and its callers
- Date: 2026-12-27

## S2 — --repo can be repeated and can take several values

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "`--repo <name>=<path>...`" and "with `--map` and two `--repo` arguments"
- Source: assumption
- Options: both forms; only repeated; only one list
- Choice: both forms
- By: auto
- Cost if wrong: edit one argument and its test
- Date: 2026-12-27

## S2 — an entry that comes back is not NEW

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "per entry that was not in the old facts"
- Source: assumption
- Options: not NEW; NEW; another label
- Choice: not NEW
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S2 — entries that differ only in line each count and get a line

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "per entry that was not in the old facts"
- Source: assumption
- Options: one line per entry; collapse them
- Choice: one line per entry
- By: auto
- Cost if wrong: edit one loop and its test
- Date: 2026-12-27

## S2 — a manual entry in the new scan does not count as finding a lost scan entry

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "a weekly rescan must not erase manual entries or hide a lost dependency"
- Source: assumption
- Options: does not count; counts as found
- Choice: does not count, and an identical manual entry is stored once
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S2 — not_seen_since on a scan entry in the new facts is removed

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "An entry found again loses `not_seen_since`"
- Source: assumption
- Options: remove it; refuse the input; keep it
- Choice: remove it
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2026-12-27

## S2 — the command line uses argparse

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/evals/weaken.py:58
- Source: assumption
- Options: argparse; parse by hand
- Choice: argparse
- By: auto
- Cost if wrong: rewrite main
- Date: 2026-12-27

## S2 — wording of the control character messages

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py (the "file has a '..' part" message)
- Source: assumption
- Options: one message for all, with the value escaped; separate wording for line separators; leave the value out
- Choice: one message for all, with the value escaped
- By: auto
- Cost if wrong: edit the message text and its tests
- Date: 2026-12-27

## S2 — JSON nested too deeply to write is invalid input

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "1 when the input is invalid (one `FACTS: <problem>` line each, nothing written)"
- Source: assumption
- Options: catch RecursionError in main; indent=2 in the trial dump; require note to be a string
- Choice: catch RecursionError in main, print "FACTS: JSON is nested too deeply" and exit 1
- By: auto
- Cost if wrong: edit one handler and its test
- Date: 2026-12-27

## S3 — repo names that differ only in case are duplicates

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: duplicates on every OS; only exact matches
- Choice: duplicates on every OS
- By: user
- Cost if wrong: edit one comparison, its test and the README
- Date: 2026-12-27

## S3 — an unreadable project folder or .git file is skipped

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: skip it with a reason; stop with exit 2
- Choice: skip it with the reason `unreadable` (changes what was built)
- By: user
- Cost if wrong: edit the error handling and its tests
- Date: 2026-12-27

## S3 — a --cwd that is not an existing folder is a usage error

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: convention
- Source: assumption
- Options: usage error, exit 2; search up from it anyway
- Choice: usage error, exit 2
- By: user
- Cost if wrong: edit one check and its test
- Date: 2026-12-27

## S3 — symlinks in the start folder are resolved first

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: code: plugins/fa-cycle/skills/run-plan/paths.py:11 (compares paths, does not decide what is printed)
- Source: assumption
- Options: the real path; the path as typed
- Choice: the real path
- By: user
- Cost if wrong: edit one call and its test
- Date: 2026-12-27

## S3 — only a gitdir path ending in worktrees/<name> is a worktree

- Class: C3
- Rule: rule 4 (the spec may be wrong)
- Basis: spec: "its `.git` is a file whose `gitdir:` path has a `worktrees` part" (changed by this decision)
- Source: concern
- Options: tighten it; keep the plan's rule
- Choice: tighten it (changes the plan's wording and what was built)
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S3 — NAME: none stays, although a repo could be called none

- Class: C3
- Rule: rule 4 (the spec may be wrong)
- Basis: spec: "`NAME: <repo>` or `NAME: none`"
- Source: concern
- Options: leave it; skip a repo called none; print an empty NAME:
- Choice: leave it
- By: user
- Cost if wrong: edit one line of output, and S5 and S10
- Date: 2026-12-27

## S3 — wording and order of the skip reasons

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: spec: "is skipped with the reason"
- Source: assumption
- Options: short reasons, the name checked first; sentences; .git checked first
- Choice: `bad repo name`, `no .git`, `worktree`, the name checked first
- By: auto
- Cost if wrong: edit the texts and their tests
- Date: 2026-12-27

## S3 — the .git folder of a project that is a git repo gets a SKIPPED line

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "A folder at that depth [...] whose name does not match [...] is skipped with the reason"
- Source: assumption
- Options: report it; ignore it silently
- Choice: report it
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S3 — plain files at project or repo depth are ignored

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "one `SKIPPED: <path> <reason>` line per skipped folder"
- Source: assumption
- Options: ignore them; report them
- Choice: ignore them
- By: auto
- Cost if wrong: edit one filter and its test
- Date: 2026-12-27

## S3 — the marker must be a file

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "the folder that holds a marker file named `.fa-workspace`"
- Source: assumption
- Options: a file; a file or a folder
- Choice: a file
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2026-12-27

## S3 — WORKSPACE: lines go to stdout

- Class: C2
- Rule: rule 2 (code decides)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:437 (FACTS: lines go to stdout)
- Source: assumption
- Options: stdout; stderr
- Choice: stdout
- By: auto
- Cost if wrong: edit one line and its tests
- Date: 2026-12-27

## S3 — locate raises WorkspaceError, a ValueError

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:250
- Source: assumption
- Options: raise; return an error value
- Choice: raise
- By: auto
- Cost if wrong: edit one function and its command
- Date: 2026-12-27

## S3 — locate returns paths with /, find_root a native path

- Class: C2
- Rule: rule 3 (not visible: no later step calls these functions)
- Basis: none
- Source: assumption
- Options: convert in locate; convert only when printing
- Choice: convert in locate
- By: auto
- Cost if wrong: edit two lines and their tests
- Date: 2026-12-27

## S3 — place of the README section, and a line on running locate.py

- Class: C2
- Rule: rule 3 (not visible behaviour)
- Basis: spec: "Add a README section "Workspace layout (fa-cycle)""
- Source: assumption
- Options: before Commits, with the command; elsewhere; without the command
- Choice: before Commits, with the command
- By: auto
- Cost if wrong: move or cut the text
- Date: 2026-12-27

## S3 — a closed repo folder is unreadable, not without .git

- Class: C2
- Rule: rule 2 (decided by the user's answer in "an unreadable project folder or .git file is skipped")
- Basis: spec: "skip it with the reason `unreadable`" (that decision)
- Source: assumption
- Options: report it as unreadable; report it as no .git
- Choice: report it as unreadable
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S3 — an entry whose type can't be determined is treated as a folder

- Class: C2
- Rule: rule 2 (decided by the user's answer in "an unreadable project folder or .git file is skipped")
- Basis: spec: "skip it with the reason `unreadable`" (that decision)
- Source: assumption
- Options: show it as skipped; ignore it silently
- Choice: show it as skipped
- By: auto
- Cost if wrong: edit one condition and its test
- Date: 2026-12-27

## S4 — a name kept in a constant gives two entries: its use and its definition

- Class: C3
- Rule: rule 4 (the spec may be wrong)
- Basis: spec: "each with a file and line it has read" (S7 searches the mapped files for the text of the name)
- Source: assumption
- Options: both files; only where it is used; only where the text is
- Choice: both files; S7 calls a mapped file gone only when no mapped file of that repo for the surface has the name (changes what was built, and the plan's S7)
- By: user
- Cost if wrong: edit the agent file, its eval and S7; rescan the repos
- Date: 2026-12-27

## S4 — an endpoint keeps the path part of the base URL

- Class: C3
- Rule: rule 4 (the spec may be wrong)
- Basis: spec: "`METHOD /path`, without host, base URL or query string" (changed by this decision)
- Source: concern
- Options: keep the path part; keep the plan's rule
- Choice: keep the path part, leave out scheme and host (changes the plan's wording and what was built)
- By: user
- Cost if wrong: edit the agent file and its eval; rescan the repos
- Date: 2026-12-27

## S4 — one entry per side, kind, name and file

- Class: C1
- Rule: rule 1 (item 2: stored data format)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:202 (compares entries without the line, does not forbid several)
- Source: assumption
- Options: one per file; one per use
- Choice: one per file, with the first line
- By: user
- Cost if wrong: edit the agent file and rescan the repos
- Date: 2026-12-27

## S4 — a repo that can't be read gives commit null

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py (validate_facts refuses a commit that is not a hash)
- Source: assumption
- Options: commit null; valid but empty facts; a separate FAILED: output
- Choice: commit null, empty lists, the reason under UNRESOLVED:
- By: user
- Cost if wrong: edit the agent file and S5
- Date: 2026-12-27

## S4 — parts that could not be searched go under UNRESOLVED:

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: list them; say nothing
- Choice: list them as `- <path> — not searched: <why>`
- By: user
- Cost if wrong: edit one paragraph of the agent file
- Date: 2026-12-27

## S4 — internal packages are recognised by signs in the repo

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: spec: "only packages inside the organisation, not public ones" (does not say how to tell)
- Source: assumption
- Options: signs in the repo; a list from the user
- Choice: signs in the repo: the same scope, group or module prefix, or a private registry or git URL
- By: user
- Cost if wrong: edit one bullet of the agent file
- Date: 2026-12-27

## S4 — the agent never copies a secret into its output

- Class: C1
- Rule: rule 1 (item 4: secrets)
- Basis: convention
- Source: assumption
- Options: keep the rule; remove it
- Choice: keep the rule
- By: user
- Cost if wrong: remove one line of the agent file
- Date: 2026-12-27

## S4 — form of the UNRESOLVED: lines

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: spec: "it goes under `UNRESOLVED:` with its file and line"
- Source: assumption
- Options: with kind, side and expression; only file and line; free text
- Choice: `- <file>:<line> — <kind>, <produces | consumes>: <expression, and why>`
- By: auto
- Cost if wrong: edit the agent file, its eval and S5
- Date: 2026-12-27

## S4 — an endpoint whose method can't be told is unresolved

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "`endpoint`: `METHOD /path`" and "is not guessed"
- Source: assumption
- Options: UNRESOLVED:; ANY /path; the path without a method
- Choice: UNRESOLVED:
- By: auto
- Cost if wrong: edit one sentence of the agent file
- Date: 2026-12-27

## S4 — a repo that both produces and consumes gets an entry on both sides

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "A repo *produces* it by writing or defining it and *consumes* it by reading or calling it."
- Source: assumption
- Options: both sides; only produces
- Choice: both sides
- By: auto
- Cost if wrong: edit one bullet of the agent file
- Date: 2026-12-27

## S4 — unsure items are reported with a note, external services left out

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "It reports only what another repo could share"
- Source: assumption
- Options: report with a note; leave out unsure items; report external services too
- Choice: report with a note, leave out external services
- By: auto
- Cost if wrong: edit two bullets of the agent file
- Date: 2026-12-27

## S4 — the fixture also has a test with a made-up topic

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "It skips tests, generated code and vendored folders"
- Source: assumption
- Options: add it with a grader; only the items the step names
- Choice: add it with a grader
- By: auto
- Cost if wrong: delete one file and one grader
- Date: 2026-12-27

## S4 — the eval prompt gives a made-up HEAD commit

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: made-up hash; fixed commit dates in the fixture
- Choice: made-up hash
- By: auto
- Cost if wrong: edit the prompt and the fixture
- Date: 2026-12-27

## S4 — the README says how to try the agent before a skill calls it

- Class: C2
- Rule: rule 3 (not visible behaviour)
- Basis: spec: "with a short description"
- Source: assumption
- Options: with a prompt to try it; a description only
- Choice: with a prompt to try it
- By: auto
- Cost if wrong: edit a paragraph, which S5 does anyway
- Date: 2026-12-27

## S4 — a line that only imports a constant is neither use nor definition

- Class: C2
- Rule: rule 2 (decided by the user's answer in "a name kept in a constant gives two entries: its use and its definition")
- Basis: spec: "the one that uses it and the one that defines it"
- Source: assumption
- Options: skip import lines; count the import as the first use
- Choice: skip import lines
- By: auto
- Cost if wrong: edit one sentence of the agent file
- Date: 2026-12-27

## S4 — the file that defines a base URL gets no entry

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: only the caller; the file with the base URL too
- Choice: only the caller
- By: user
- Cost if wrong: edit the agent file and rescan the repos
- Date: 2026-12-27

## S5 — the facts JSON goes to merge through a temporary file in the map folder

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: temp file in the map folder; shell heredoc; temp file elsewhere
- Choice: temp file in the map folder, `<repo>.facts.tmp`, deleted at the end
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — a repo the agent could not read fails without a retry

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: fail at once; retry once
- Choice: fail at once
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — a reply for the wrong repo or commit, or without facts, counts as refused

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: treat as refused and retry once; fail at once; merge without the check
- Choice: treat as refused and retry once
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — a merge refused because of the stored file is not retried

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: fail without a retry; retry anyway
- Choice: fail without a retry
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — an invalid stored facts file doesn't stop the other repos

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: go on with the others; stop the whole run
- Choice: go on with the others; the skill never repairs the file
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — no repos, an unknown argument or a usage error stops the run

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: stop with a message; go on where possible
- Choice: stop with a message
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — INTERDEPENDENCIES.md is looked for next to a given map folder

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: `../docs/` from the map folder; skip the comparison; run `locate.py` anyway
- Choice: `../docs/` from the map folder when `locate.py` did not run
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — when a documented dependency counts as in the map

- Class: C3
- Rule: rule 4 (visible, not decided)
- Basis: none
- Source: assumption
- Options: same repos and direction, plus the name if given; surface name only
- Choice: same repos and direction, plus the name if given
- By: user
- Cost if wrong: edit one paragraph of the skill file
- Date: 2026-12-27

## S5 — a repo with uncommitted changes is scanned and marked in the report

- Class: C3
- Rule: rule 4 (a concern that the spec may be wrong; always asked)
- Basis: none
- Source: concern
- Options: scan and say so in the report; leave as it is; don't scan such repos
- Choice: scan and mark it `uncommitted changes` under `SCANNED:`
- By: user
- Cost if wrong: edit two paragraphs of the skill file
- Date: 2026-12-27

## S5 — a new agent does the retry when the first can't be resumed

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:75
- Source: assumption
- Options: new agent with the problem lines; count the repo as failed
- Choice: new agent with the problem lines
- By: auto
- Cost if wrong: edit one sentence of the skill file
- Date: 2026-12-27

## S5 — build runs even if nothing was scanned

- Class: C2
- Rule: rule 2 (spec decides)
- Basis: spec: "Runs `depmap.py build`"
- Source: assumption
- Options: always; only after a merge
- Choice: always
- By: auto
- Cost if wrong: edit one sentence of the skill file
- Date: 2026-12-27

## S5 — extra lines in the report

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: code: plugins/fa-cycle/agents/dependency-mapper.md:53
- Source: assumption
- Options: add `MAP:`, `MAP FOLDER:`, `- none` and unsearched parts under `UNRESOLVED:`; only the headings the step names
- Choice: add them
- By: auto
- Cost if wrong: edit the report template
- Date: 2026-12-27

## S5 — how much of the skill the diagram shows

- Class: C2
- Rule: rule 3 (documentation only)
- Basis: none
- Source: assumption
- Options: the skill, the choice of repos, the script, the retry, the map and the user's review; only a skill node and the agent
- Choice: show the whole path
- By: auto
- Cost if wrong: edit the README diagram
- Date: 2026-12-27

## S5 — git status runs without optional locks

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "It changes only the map folder"
- Source: assumption
- Options: `git --no-optional-locks status`; plain `git status`
- Choice: `--no-optional-locks`, so the scanned repo's index is not refreshed
- By: auto
- Cost if wrong: edit one command of the skill file
- Date: 2026-12-27

## S5 — untracked files count as uncommitted changes

- Class: C2
- Rule: rule 2 (decided by the user's answer in "a repo with uncommitted changes is scanned and marked in the report", which named `git status --porcelain`)
- Basis: convention
- Source: assumption
- Options: count untracked files; tracked files only
- Choice: count untracked files, not ignored ones
- By: auto
- Cost if wrong: add one option to the command in the skill file
- Date: 2026-12-27

## Phase 1 — both proposed steps are added

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: phase review
- Options: refuse file paths that are not in the map's one form (S12); test `locate.py` and `depmap.py` together (S13)
- Choice: both
- By: user
- Cost if wrong: drop the two steps' commits
- Date: 2026-12-27

## S12 — empty path parts are refused too

- Class: C3
- Rule: rule 4 (a concern that the spec leaves the gap half open; always asked)
- Basis: none
- Source: concern
- Options: refuse `src//a.ts` and `src/a.ts/`; accept them
- Choice: refuse them
- By: user
- Cost if wrong: edit one function and its tests
- Date: 2026-12-28

## S12 — the skill says how to write `file` in a manual entry

- Class: C3
- Rule: rule 4 (adds a file the step does not name)
- Basis: none
- Source: concern
- Options: add one sentence to `SKILL.md`; only note it
- Choice: add one sentence
- By: user
- Cost if wrong: delete the sentence
- Date: 2026-12-28

## S12 — wording of the two new messages

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:133
- Source: assumption
- Options: one message per problem; one combined message
- Choice: one message per problem
- By: auto
- Cost if wrong: edit two strings and their tests
- Date: 2026-12-28

## S12 — a path with several problems gets one line for each

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: spec: "with their expected messages updated if needed"
- Source: assumption
- Options: one line per problem; only the first problem
- Choice: one line per problem
- By: auto
- Cost if wrong: edit one function and its tests
- Date: 2026-12-28

## S12 — `.` parts are found after splitting on both separators

- Class: C2
- Rule: rule 3 (message wording only: such a path is refused either way)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:131
- Source: assumption
- Options: split on `/` and `\`; split on `/` only
- Choice: split on both
- By: auto
- Cost if wrong: edit one expression and its test
- Date: 2026-12-28

## S12 — wording of the empty-part message

- Class: C2
- Rule: rule 3 (message wording only)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:133
- Source: assumption
- Options: `file has an empty part`; name the doubled or trailing `/`
- Choice: `file has an empty part`
- By: auto
- Cost if wrong: edit one string and its tests
- Date: 2026-12-28

## S12 — an absolute path with a later empty part gets both lines

- Class: C2
- Rule: rule 3 (message wording only: such a path is refused either way)
- Basis: none
- Source: assumption
- Options: both lines; only the absolute-path line
- Choice: both lines, and a leading separator is never an empty part
- By: auto
- Cost if wrong: edit one expression and its test
- Date: 2026-12-28

## S12 — the sentence about `file` is its own bullet

- Class: C2
- Rule: rule 3 (not visible behaviour)
- Basis: convention
- Source: assumption
- Options: its own bullet; part of the bullet above
- Choice: its own bullet
- By: auto
- Cost if wrong: move one sentence
- Date: 2026-12-28

## S13 — the test runs `locate.py` in the workspace root, without `--cwd`

- Class: C2
- Rule: rule 3 (not visible: test only)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/SKILL.md:31
- Source: assumption
- Options: current folder is the root; pass `--cwd`; start inside a repo
- Choice: current folder is the root, as in the skill
- By: auto
- Cost if wrong: edit one line of the test
- Date: 2026-12-28

## S13 — the test also checks the `MERGED:` lines

- Class: C2
- Rule: rule 3 (not visible: test only)
- Basis: none
- Source: assumption
- Options: check the line; check only the exit code
- Choice: check the line
- By: auto
- Cost if wrong: delete one assertion
- Date: 2026-12-28

## S13 — the facts are piped to `merge` directly

- Class: C2
- Rule: rule 3 (not visible: test only)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/test_depmap.py:371
- Source: assumption
- Options: pipe directly; through a `.facts.tmp` file as in the skill
- Choice: pipe directly
- By: auto
- Cost if wrong: edit one helper of the test
- Date: 2026-12-28

## S13 — the shared surface in the test is the event `order.updated`

- Class: C2
- Rule: rule 3 (not visible: test only)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/test_depmap.py:21
- Source: assumption
- Options: an event produced by one repo and consumed by the other; another kind or side
- Choice: the event
- By: auto
- Cost if wrong: edit the test's data
- Date: 2026-12-28

## S6 — a repo that is not in the map gives a warning

- Class: C3
- Rule: rule 4 (visible: a message; not decided by the spec)
- Basis: none
- Source: concern
- Options: warn on stderr and go on; exit 2; stay silent
- Choice: warn on stderr that the repo is not in the map, exit 0, same stdout
- By: user
- Cost if wrong: remove one message and its test
- Date: 2026-12-28

## S6 — the what-can-break tests are added to the verify skill

- Class: C1
- Rule: tripwire: verify-commands
- Basis: spec: "Add this folder's `unittest discover` command to the unit-test `Test:` line of the verify skill."
- Source: tripwire
- Options: approve; reject
- Choice: approve
- By: user
- Cost if wrong: edit one line of the verify skill
- Date: 2026-12-28

## S6 — a map with no repos is invalid

- Class: C3
- Rule: rule 4 (visible: exit code; not decided by the spec)
- Basis: none
- Source: assumption
- Options: exit 2; print an unknown age
- Choice: exit 2
- By: user
- Cost if wrong: edit one check and its test
- Date: 2026-12-28

## S6 — a combined diff of a merge is refused

- Class: C3
- Rule: rule 4 (visible: accepted input; not decided by the spec)
- Basis: none
- Source: assumption
- Options: refuse with exit 2; parse it
- Choice: refuse with exit 2
- By: user
- Cost if wrong: add parsing for the format
- Date: 2026-12-28

## S6 — a rename changes both the old and the new path

- Class: C3
- Rule: rule 4 (visible: output; not decided by the spec)
- Basis: none
- Source: assumption
- Options: both paths; old path only
- Choice: both paths
- By: user
- Cost if wrong: edit one pattern and its test
- Date: 2026-12-28

## S6 — diff paths may have any one-letter prefix or none

- Class: C3
- Rule: rule 4 (visible: accepted input; not decided by the spec)
- Basis: none
- Source: assumption
- Options: any one letter or none; only a/ and b/
- Choice: any one letter or none
- By: user
- Cost if wrong: edit one line and its test
- Date: 2026-12-28

## S6 — UTF-16 diff files are read

- Class: C3
- Rule: rule 4 (visible: accepted input; not decided by the spec)
- Basis: none
- Source: assumption
- Options: read them; UTF-8 only
- Choice: read them
- By: user
- Cost if wrong: delete two lines and a test
- Date: 2026-12-28

## S6 — surfaces are printed in the order of the map

- Class: C3
- Rule: rule 4 (visible: output order; not decided by the spec)
- Basis: none
- Source: assumption
- Options: order of the map; name matches first
- Choice: order of the map
- By: user
- Cost if wrong: add a sort
- Date: 2026-12-28

## S6 — `impact.py` imports the private `_emit` from `depmap.py`

- Class: C2
- Rule: rule 3 (not visible: internal helper)
- Basis: none
- Source: assumption
- Options: import it as it is; rename it to a public `emit`; copy it
- Choice: import it as it is
- By: auto
- Cost if wrong: rename one function in three scripts
- Date: 2026-12-28

## S6 — text that is not a diff exits 2

- Class: C2
- Rule: rule 2
- Basis: spec: "Exit 0 on success and 2 on bad usage, an unreadable diff, or a missing or invalid map."
- Source: assumption
- Options: exit 2; print `SURFACE: none`
- Choice: exit 2, but an empty diff is valid
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2026-12-28

## S6 — wrong content inside the map exits 2

- Class: C2
- Rule: rule 2
- Basis: spec: "Exit 0 on success and 2 on bad usage, an unreadable diff, or a missing or invalid map."
- Source: assumption
- Options: exit 2; skip the bad entries
- Choice: exit 2 with the reason on stderr
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2026-12-28

## S6 — the unknown-repo warning is printed only when the run succeeds

- Class: C3
- Rule: rule 4 (visible: a message; not decided by the spec)
- Basis: none
- Source: assumption
- Options: only on success; always
- Choice: only on success
- By: user
- Cost if wrong: move one line
- Date: 2026-12-28

## S7 — a sparse checkout gives a NOT CHECKED line

- Class: C3
- Rule: rule 4
- Basis: none
- Source: concern
- Options: add a NOT CHECKED line and no GONE lines; leave as is
- Choice: add a NOT CHECKED line and no GONE lines
- By: user
- Cost if wrong: edit one check and its test
- Date: 2026-12-28

## S7 — new uses are printed before mapped ones

- Class: C3
- Rule: rule 4
- Basis: none
- Source: concern
- Options: new ones first; file order
- Choice: new ones first
- By: user
- Cost if wrong: edit one sort and its test
- Date: 2026-12-28

## S7 — a partly unreadable repo keeps its matches

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: keep the matches and add NOT CHECKED; drop the matches
- Choice: keep the matches and add NOT CHECKED
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S7 — a failed search does not stop the repo's other searches

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: search the rest and report the first reason; stop at that repo
- Choice: search the rest and report the first reason
- By: user
- Cost if wrong: edit one loop and its test
- Date: 2026-12-28

## S7 — a bad --surface value exits 2

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: exit 2; a NOT CHECKED line
- Choice: exit 2
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S7 — two spellings of a surface are printed once, as first given

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: first spelling given; the map's spelling
- Choice: first spelling given
- By: user
- Cost if wrong: edit one line and its test
- Date: 2026-12-28

## S7 — output is ordered by repo

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: by repo in --repo order; NOT CHECKED lines first
- Choice: by repo in --repo order
- By: user
- Cost if wrong: edit one function and its tests
- Date: 2026-12-28

## S7 — untracked files are not searched

- Class: C2
- Rule: rule 2
- Basis: spec: "it runs `git grep -n -I -F -e <text>` in the repo's working tree"
- Source: concern
- Options: tracked files only; add --untracked
- Choice: tracked files only, as the command in the step does
- By: auto
- Cost if wrong: add one git option and a test
- Date: 2026-12-28

## S7 — a subfolder of a repo, or a repo without commits, is NOT CHECKED

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:386
- Source: assumption
- Options: NOT CHECKED; search it anyway
- Choice: NOT CHECKED, the same test of a repo as the map's
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2026-12-28

## S7 — fields of the find_uses items

- Class: C2
- Rule: rule 3 (not visible: internal data, the output lines are fixed by the step)
- Basis: none
- Source: assumption
- Options: one list with a status per item and None as the repo of a short name; "-" as the repo
- Choice: one list with a status per item
- By: auto
- Cost if wrong: edit one script and its tests
- Date: 2026-12-28

## S7 — wording of the NOT CHECKED reasons

- Class: C2
- Rule: rule 3 (message wording)
- Basis: none
- Source: assumption
- Options: the wording as built; other wording
- Choice: the wording as built
- By: auto
- Cost if wrong: edit strings and their tests
- Date: 2026-12-28

## S7 — extra git grep options so user settings don't change the output

- Class: C2
- Rule: rule 3 (not visible)
- Basis: convention
- Source: assumption
- Options: add -z and the --no- options; only the options in the step
- Choice: add -z and the --no- options
- By: auto
- Cost if wrong: edit one line
- Date: 2026-12-28

## S7 — only the printed output puts new uses first

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: sort when printing; sort in find_uses too
- Choice: sort when printing
- By: auto
- Cost if wrong: move one line
- Date: 2026-12-28

## S7 — a failed sparse-checkout check keeps the matches

- Class: C2
- Rule: rule 2
- Basis: spec: "the matches found are kept, the repo gets a `not-checked` item, and there is no `gone` item for that search"
- Source: assumption
- Options: keep the matches and add NOT CHECKED; skip the repo
- Choice: keep the matches and add NOT CHECKED
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S7 — two problems in one repo share one NOT CHECKED line

- Class: C2
- Rule: rule 3 (message wording)
- Basis: none
- Source: assumption
- Options: both reasons joined with "; "; only the first reason
- Choice: both reasons joined
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2026-12-28

## S8 — line number in the changed repo is the one after the change

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: the line after the change, or before it for a removed line; always the line before the change
- Choice: the line after the change
- By: user
- Cost if wrong: edit one agent prompt
- Date: 2026-12-28

## S8 — SAFE only when every use was checked and copes

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: SAFE only if all uses cope, plus one line per conflict; one line per use
- Choice: SAFE only if all uses cope
- By: user
- Cost if wrong: edit one agent prompt
- Date: 2026-12-28

## S8 — problems from before the change are left out

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: leave them out; report them as BREAKS
- Choice: leave them out
- By: user
- Cost if wrong: edit one agent prompt
- Date: 2026-12-28

## S8 — DATA CHECKS items start with before: or after:

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: add the prefix; free text
- Choice: add the prefix
- By: user
- Cost if wrong: edit one agent prompt
- Date: 2026-12-28

## S8 — a README section explains the agent until the skill exists

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: keep the section and merge it in S10; no section until S10
- Choice: keep the section and merge it in S10
- By: user
- Cost if wrong: delete one README section
- Date: 2026-12-28

## S8 — the repo field is always the other repo

- Class: C2
- Rule: rule 2
- Basis: spec: "`- BREAKS / <repo> / <kind> <name> / <file>:<line> in <changed repo> / <file>:<line> in <repo>`" (with / for the separators)
- Source: assumption
- Options: always the other repo; the repo that fails
- Choice: always the other repo
- By: auto
- Cost if wrong: edit one agent prompt
- Date: 2026-12-28

## S8 — a GONE line without a proving line is NOT CHECKED

- Class: C2
- Rule: rule 2
- Basis: spec: "Anything else is `NOT CHECKED` with what is missing."
- Source: assumption
- Options: NOT CHECKED; SAFE; ignore it
- Choice: NOT CHECKED
- By: auto
- Cost if wrong: edit one agent prompt
- Date: 2026-12-28

## S8 — impact-safe runs the fixture script of impact-breaks

- Class: C2
- Rule: rule 2
- Basis: spec: "Add two eval cases that share a fixture script"
- Source: assumption
- Options: one script calls the other; two full copies
- Choice: one script calls the other
- By: auto
- Cost if wrong: edit two fixture scripts
- Date: 2026-12-28

## S8 — the diagram shows impact.py before the agent

- Class: C2
- Rule: rule 3 (not visible: how the README draws it)
- Basis: none
- Source: assumption
- Options: show impact.py and the agent; show only the agent
- Choice: show impact.py and the agent
- By: auto
- Cost if wrong: edit a few diagram lines
- Date: 2026-12-28

## S8 — text of the default branch in the impact-safe fixture

- Class: C2
- Rule: rule 3 (not visible: test data)
- Basis: none
- Source: assumption
- Options: a neutral text; the raw status; "Unknown"
- Choice: a neutral text
- By: auto
- Cost if wrong: edit one fixture line
- Date: 2026-12-28

## S9 — an `IMPACT:` block with no lines is listed as not checked

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: list it as an unreadable result under Not checked; zero counts and nothing listed; exit 2
- Choice: list it as an unreadable result
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S9 — extra pipe characters stay in the last field

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: keep the verdict, extra text in the last field; treat the line as unreadable
- Choice: keep the verdict
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S9 — a result line outside an `IMPACT:` block still counts

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: count it as a result; list it as a data check; ignore it
- Choice: count it as a result
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S9 — `report` creates the missing folder of `--out`

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: create the folder; exit 2 (as first built)
- Choice: create the folder
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S9 — a `NOT CHECKED:` line without a reason is an unreadable result

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: list it as an unreadable result; list the repo with a made-up reason
- Choice: list it as an unreadable result
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S9 — an empty field counts as a missing one

- Class: C2
- Rule: rule 2
- Basis: spec: "a `BREAKS` line with a missing field appears under `## Not checked`"
- Source: assumption
- Options: count it as missing; accept empty fields
- Choice: count it as missing
- By: auto
- Cost if wrong: edit one condition
- Date: 2026-12-28

## S9 — any other non-blank line under `IMPACT:` is an unreadable result

- Class: C2
- Rule: rule 2
- Basis: spec: "A line under `IMPACT:` with an unknown verdict or too few fields is not dropped"
- Source: assumption
- Options: list it as unreadable, skipping blank lines and code fences; ignore prose
- Choice: list it as unreadable
- By: auto
- Cost if wrong: edit one branch
- Date: 2026-12-28

## S9 — only bulleted lines under `DATA CHECKS:` are data checks

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/agents/impact-analyst.md:36 (output block)
- Source: assumption
- Options: bulleted lines only, without `- none`; unbulleted lines too
- Choice: bulleted lines only
- By: auto
- Cost if wrong: edit one condition
- Date: 2026-12-28

## S9 — `parse_impact` raises `ValueError` for text without any result

- Class: C2
- Rule: rule 3 (not visible: internal helper)
- Basis: code: plugins/fa-cycle/skills/what-can-break/impact.py:109
- Source: assumption
- Options: raise; return a flag
- Choice: raise
- By: auto
- Cost if wrong: edit one function and its caller
- Date: 2026-12-28

## S9 — whitespace on stdin counts as empty

- Class: C2
- Rule: rule 2
- Basis: spec: "2 on bad usage or when stdin has text but no `IMPACT:` block"
- Source: assumption
- Options: count it as empty; exit 2
- Choice: count it as empty
- By: auto
- Cost if wrong: edit one condition
- Date: 2026-12-28

## S9 — UTF-16 and BOM input is decoded

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/what-can-break/impact.py:252 (before this step)
- Source: assumption
- Options: decode as for the diff; UTF-8 only
- Choice: decode as for the diff
- By: auto
- Cost if wrong: edit one function
- Date: 2026-12-28

## S9 — the report file is written directly, without a temporary file

- Class: C2
- Rule: rule 3 (not visible: how the file is written)
- Basis: none
- Source: assumption
- Options: write directly; write a temporary file and replace
- Choice: write directly
- By: auto
- Cost if wrong: edit one function
- Date: 2026-12-28

## S10 — a range is compared from the merge base of its two sides

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: from the merge base; end to end
- Choice: from the merge base
- By: user
- Cost if wrong: edit one command in the skill
- Date: 2026-12-28

## S10 — one word with `..` is always a range

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: stop if a side is not a commit; treat it as a goal
- Choice: stop if a side is not a commit
- By: user
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — an empty diff stops without a report

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: stop and say there is no change to check; write an empty report
- Choice: stop without a report
- By: user
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — a missing map stops the skill

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: stop and point to `/fa-cycle:map-dependencies`; go on without a map
- Choice: stop and point to the map skill
- By: user
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — a name without a verdict gets a `NOT CHECKED:` line

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: add a `NOT CHECKED:` line; accept the reply as it is
- Choice: add a `NOT CHECKED:` line
- By: user
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — the checked names and the limits of the result are shown too

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: show them; show only what the plan lists
- Choice: show them
- By: user
- Cost if wrong: edit a few lines in the skill
- Date: 2026-12-28

## S10 — goal-mode advice goes only in the reply

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: only in the reply; also in the report file
- Choice: only in the reply
- By: user
- Cost if wrong: edit a few lines in the skill
- Date: 2026-12-28

## S10 — the agents' results go to a file in the git folder with the Write tool

- Class: C3
- Rule: rule 4
- Basis: none
- Source: concern
- Options: Write tool in the git folder; quoted here-document in the shell command; file in the map folder
- Choice: Write tool in the git folder
- By: user
- Cost if wrong: edit one action in the skill
- Date: 2026-12-28

## S10 — without `main` or `master` the skill asks for a range

- Class: C2
- Rule: rule 2
- Basis: spec: "since its merge base with `main` (or `master`)"
- Source: assumption
- Options: stop and ask for a range; try `origin/main`
- Choice: stop and ask for a range
- By: auto
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — an unknown option stops and shows the usage

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/map-dependencies/SKILL.md:47
- Source: assumption
- Options: stop and show the usage; treat it as goal text
- Choice: stop and show the usage
- By: auto
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — the branch diff uses a copy of the real index

- Class: C2
- Rule: rule 3 (not visible: how the diff is made)
- Basis: none
- Source: assumption
- Options: copy of the index; an emptied index as in run-plan
- Choice: copy of the index
- By: auto
- Cost if wrong: edit one command in the skill
- Date: 2026-12-28

## S10 — `git rev-parse --path-format=absolute` is used (git 2.31 or later)

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md (preflight 1.3 uses it)
- Source: assumption
- Options: use it; change to the top folder first
- Choice: use it
- By: auto
- Cost if wrong: edit one command in the skill
- Date: 2026-12-28

## S10 — working files sit next to `impact.diff` and are removed at the next start

- Class: C2
- Rule: rule 2
- Basis: spec: "writes it to `fa-cycle/impact.diff` in the git folder"
- Source: assumption
- Options: next to `impact.diff`; a temporary folder
- Choice: next to `impact.diff`
- By: auto
- Cost if wrong: edit a few paths in the skill
- Date: 2026-12-28

## S10 — a failed agent is not retried

- Class: C2
- Rule: rule 2
- Basis: spec: "If an agent fails, that repo gets a `NOT CHECKED:` line."
- Source: assumption
- Options: no retry; one retry
- Choice: no retry
- By: auto
- Cost if wrong: edit one line in the skill
- Date: 2026-12-28

## S10 — the README's unit-test folder list names `what-can-break`

- Class: C2
- Rule: rule 2
- Basis: code: .claude/skills/verify/SKILL.md:14
- Source: assumption
- Options: add it; leave it out
- Choice: add it
- By: auto
- Cost if wrong: edit one README line
- Date: 2026-12-28

## Phase 2 — both proposed steps are added

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: phase review
- Options: report mapped repos whose manual entry has no file (S14); test `locate.py`, `depmap.py` and `impact.py` together (S15)
- Choice: both
- By: user
- Cost if wrong: drop the two steps' commits
- Date: 2026-12-28

## S14 — the reason says "the map lists it for <kind> <name> without a file, and the name was not found"

- Class: C2
- Rule: rule 3 (not visible: wording only)
- Basis: spec: "whose reason names the kind and name and says that the map lists it without a file"
- Source: assumption
- Options: this text; a shorter text; also say that the name may be built at run time
- Choice: this text
- By: auto
- Cost if wrong: edit one string and its tests
- Date: 2026-12-28

## S14 — one `not-checked` item per surface

- Class: C2
- Rule: rule 2
- Basis: spec: "if the map lists a repo for a surface through an entry without `file`"
- Source: assumption
- Options: one item per surface; one item per repo with all the names
- Choice: one item per surface
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S14 — the name is shown as spelled in `--surface`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/what-can-break/impact.py:214
- Source: assumption
- Options: as spelled in `--surface`; the map's spelling
- Choice: as spelled in `--surface`
- By: auto
- Cost if wrong: edit one line
- Date: 2026-12-28

## S14 — a partial or failed search gives the new item too

- Class: C2
- Rule: rule 2
- Basis: spec: "the search finds no use of that surface in the repo"
- Source: assumption
- Options: add it next to the existing item; keep only the existing item; merge both reasons
- Choice: add it next to the existing item
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-28

## S14 — a repo that is not searched at all keeps its single item

- Class: C2
- Rule: rule 2
- Basis: spec: "and the search finds no use of that surface in the repo"
- Source: assumption
- Options: keep the single item; add the new item too
- Choice: keep the single item
- By: auto
- Cost if wrong: edit one function
- Date: 2026-12-28

## S14 — entries with and without a file give `GONE:` lines and the new item

- Class: C2
- Rule: rule 2
- Basis: spec: "entries with a `file` still give the same `USE:` and `GONE:` lines"
- Source: assumption
- Options: both; only the `GONE:` lines
- Choice: both
- By: auto
- Cost if wrong: edit one condition
- Date: 2026-12-28

## S14 — an empty `file` counts as no file

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-cycle/skills/what-can-break/impact.py:184 (before the step: `if entry.get("file")`)
- Source: assumption
- Options: no file; a file name
- Choice: no file
- By: auto
- Cost if wrong: edit one condition
- Date: 2026-12-28

## S15 — the new test file is named `test_impact_pipeline.py`

- Class: C3
- Rule: rule 4 (the step's `Files:` and `Accept when:` lines contradict each other)
- Basis: none
- Source: concern
- Options: name it `test_impact_pipeline.py`; keep `test_pipeline.py` and change how `impact.py` sets `sys.path`; keep `test_pipeline.py` and rename the test in `map-dependencies`
- Choice: name it `test_impact_pipeline.py`
- By: user
- Cost if wrong: rename one test file
- Date: 2026-12-29

## S15 — the test imports `make_repo` from `test_impact.py`

- Class: C2
- Rule: rule 3 (not visible: test code only)
- Basis: code: plugins/fa-cycle/skills/what-can-break/test_impact.py:147
- Source: assumption
- Options: import it; a helper of its own
- Choice: import it
- By: auto
- Cost if wrong: copy one helper
- Date: 2026-12-29

## S15 — the diff is made in range mode, between two commits with `--merge-base`

- Class: C2
- Rule: rule 3 (not visible: test code only)
- Basis: code: plugins/fa-cycle/skills/what-can-break/SKILL.md:72
- Source: assumption
- Options: range mode; current-branch mode with a copy of the index
- Choice: range mode
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-29

## S15 — the event is touched by name and the endpoint only by file

- Class: C2
- Rule: rule 3 (not visible: test code only)
- Basis: none
- Source: assumption
- Options: one by name and one by file; both by name
- Choice: one by name and one by file
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-29

## S15 — the two repos write the path parameter differently, `:id` and `${id}`

- Class: C2
- Rule: rule 3 (not visible: test code only)
- Basis: none
- Source: assumption
- Options: different forms; the same form in both
- Choice: different forms
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-29

## S15 — the sample block has one `BREAKS` and one `SAFE` line

- Class: C2
- Rule: rule 3 (not visible: test code only)
- Basis: code: plugins/fa-cycle/agents/impact-analyst.md:52
- Source: assumption
- Options: one of each; a single verdict; also `NOT CHECKED`
- Choice: one of each
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-29

## S11 — the weekly run is set for Saturdays with a cron expression

- Class: C3
- Rule: rule 4 (changes the plan)
- Basis: none
- Source: run-plan argument from the user
- Options: the Weekly trigger with a day the reader picks; Saturday, as a cron expression
- Choice: Saturday, as the cron expression `0 9 * * 6`
- By: user
- Cost if wrong: edit one README section
- Date: 2026-12-29

## S11 — the Saturday run is at 9:00 local time

- Class: C2
- Rule: rule 3 (not visible: an example value in the README that the reader can change)
- Basis: convention
- Source: assumption
- Options: 9:00; another hour
- Choice: 9:00, the hour the Desktop docs use in their cron example
- By: auto
- Cost if wrong: edit one README section
- Date: 2026-12-29

## S11 — the README recommends "Accept edits", one "Run now" and "always allow"

- Class: C3
- Rule: rule 4 (visible: the setup the README tells the reader to use)
- Basis: none (the linked Desktop page advises it)
- Source: assumption
- Options: Accept edits and always allow; only state what the mode must allow; allow rules in `~/.claude/settings.json`
- Choice: Accept edits and always allow
- By: user
- Cost if wrong: edit one README paragraph
- Date: 2026-12-29

## S11 — the task is named `weekly-map-refresh`

- Class: C3
- Rule: rule 4 (visible: the name in the request to copy)
- Basis: none
- Source: assumption
- Options: `weekly-map-refresh`; `map-dependencies`; a placeholder
- Choice: `weekly-map-refresh`
- By: user
- Cost if wrong: edit two README lines
- Date: 2026-12-29

## S11 — the request to copy doesn't set the permission mode

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "its name, the workspace root as folder, the cron expression, and the prompt below"
- Source: assumption
- Options: leave it out; add a permission mode line
- Choice: leave it out
- By: auto
- Cost if wrong: add one line to the request
- Date: 2026-12-29

## S11 — the section also covers the app's other screens

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "the full-page form offers it directly"
- Source: assumption
- Options: cover them; describe only the New scheduled task dialog
- Choice: cover them
- By: auto
- Cost if wrong: edit one README section
- Date: 2026-12-29

## S11 — the section says that the repos must follow the workspace layout

- Class: C2
- Rule: rule 2 (code)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/SKILL.md:31
- Source: assumption
- Options: say so; leave it out; a prompt with `--map` and `--repo`
- Choice: say so
- By: auto
- Cost if wrong: edit one README sentence
- Date: 2026-12-29

## Cleanup — fix 20 of the 37 open findings in S16

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: cleanup
- Options: fix the 20 recommended ones; fix others too; fix none
- Choice: the 20 recommended ones: all 17 minor findings, and the S3 `worktrees` folder, S7 skip-worktree and S14 `NOT CHECKED` concerns
- By: user
- Cost if wrong: edit the plan
- Date: 2026-12-29

## Cleanup — keep the other 17 concerns in the plan

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: cleanup
- Options: drop them; fix them now; save them for later
- Choice: save them under "Revisit in future" in the plan
- By: user
- Cost if wrong: delete the section
- Date: 2026-12-29

## Cleanup — git is found safely only in `depmap.py` and `impact.py`

- Class: C3
- Rule: rule 4 (the plan does not decide it)
- Basis: none
- Source: cleanup
- Options: the two scripts of this plan; all of fa-cycle; also `redate.py` in fa-general
- Choice: the two scripts of this plan; the others go under "Revisit in future"
- By: user
- Cost if wrong: extend the fix in a later plan
- Date: 2026-12-29

## S16 — a repo with submodules gets a `NOT CHECKED` line and no `GONE` lines

- Class: C3
- Rule: rule 4 (visible: output of `impact.py uses`)
- Basis: code: plugins/fa-cycle/skills/what-can-break/impact.py:221 (doesn't rule out the alternatives)
- Source: assumption
- Options: no `GONE` lines; hide `GONE` only inside submodules; only document the limit
- Choice: no `GONE` lines
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S16 — `find_git()` accepts an absolute PATH entry, also if it is the current folder

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: none
- Source: assumption
- Options: accept absolute entries; skip the current folder too
- Choice: accept absolute entries
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S16 — a data check has the form `before: <repo>: <check>`

- Class: C3
- Rule: rule 4 (visible: the agent's output and the report)
- Basis: spec: "have the analyst name the repo in each item" (doesn't rule out the alternatives)
- Source: assumption
- Options: `before: <repo>: <check>`; repo first; `before`, repo and check separated by bars
- Choice: `before: <repo>: <check>`
- By: user
- Cost if wrong: edit the agent file
- Date: 2026-12-29

## S16 — `find_git()` looks only for `git.exe` on Windows and raises `FileNotFoundError`

- Class: C2
- Rule: rule 2 (code: starting `git` by bare name on Windows also found only `git.exe`, and raised the same error)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/depmap.py:388
- Source: assumption
- Options: only `git.exe`; also `git.cmd` and `git.bat`
- Choice: only `git.exe`
- By: auto
- Cost if wrong: edit one function
- Date: 2026-12-29

## S16 — `_emit` becomes `emit`, and `_head` keeps its name

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "make it public there and import it"
- Source: assumption
- Options: rename only `_emit`; rename `_head` too
- Choice: rename only `_emit`
- By: auto
- Cost if wrong: rename one function
- Date: 2026-12-29

## S16 — a facts file whose bad value is too deep to show also gets the `facts/<repo>.json` prefix

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "the message does not name the stored facts file that caused it"
- Source: assumption
- Options: with the prefix; leave that case without it
- Choice: with the prefix
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S16 — a worktree whose git dir is missing is recognised by its path, as before

- Class: C2
- Rule: rule 2 (code)
- Basis: code: plugins/fa-cycle/skills/map-dependencies/test_locate.py:122
- Source: assumption
- Options: fall back to the path; list it as a repo
- Choice: fall back to the path
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S16 — `NAME:` compares file identity instead of documenting the limit

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "compare folders with `os.path.samefile` while going up from cwd"
- Source: assumption
- Options: compare identity; document the limit
- Choice: compare identity
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S16 — the skip-worktree reason is "some tracked files are marked skip-worktree, as in a sparse checkout"

- Class: C2
- Rule: rule 3 (not visible: message wording)
- Basis: spec: "word the reason so that it is true in both cases"
- Source: assumption
- Options: this wording; another one
- Choice: this wording
- By: auto
- Cost if wrong: edit one string and its tests
- Date: 2026-12-29

## S16 — outside an `IMPACT:` block, a line that looks like a verdict is listed as unreadable

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "list it as unreadable, or narrow the docstring"
- Source: assumption
- Options: list it; only narrow the docstring; treat every line with a bar as a result
- Choice: list it, and say in the docstring which lines count
- By: auto
- Cost if wrong: edit one pattern and its test
- Date: 2026-12-29

## S16 — when the search fails, the reason ends in "and the search did not complete"

- Class: C2
- Rule: rule 3 (not visible: message wording)
- Basis: spec: "word the reason differently when `failure` is set"
- Source: assumption
- Options: did not complete; failed
- Choice: did not complete
- By: auto
- Cost if wrong: edit one string and its test
- Date: 2026-12-29

## S16 — the README also names the worktree `--add-dir` and the repo in data checks

- Class: C2
- Rule: rule 2 (code)
- Basis: code: CLAUDE.md:15
- Source: assumption
- Options: also in the README; only in `SKILL.md` and the agent file
- Choice: also in the README
- By: auto
- Cost if wrong: edit two README sentences
- Date: 2026-12-29
