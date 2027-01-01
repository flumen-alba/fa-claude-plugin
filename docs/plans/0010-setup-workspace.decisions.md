# Decisions — 0010 — Set up a multi-repo workspace

## S1 — the older Azure DevOps SSH URL form

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: concern
- Options: add `<org>@vs-ssh.visualstudio.com:v3/<org>/<project>/<repo>` to `repo_key`; leave it out
- Choice: add it
- By: user
- Cost if wrong: edit one table of URL forms and its test
- Date: 2027-01-01

## S1 — verify also runs the setup-workspace tests

- Class: C1
- Rule: rule 1 (tripwire: verify commands)
- Basis: spec: "Add the new folder's unit tests to the chained unittest line in `.claude/skills/verify/SKILL.md`"
- Source: tripwire
- Options: approve; undo
- Choice: approve
- By: user
- Cost if wrong: edit one line
- Date: 2027-01-01

## S1 — how much `strip_user` removes

- Class: C1
- Rule: rule 1 (secrets)
- Basis: none
- Source: assumption
- Options: up to the last `@` before the first slash; up to the first `@`, `#` or `?`
- Choice: up to the last `@`
- By: user
- Cost if wrong: edit one expression and its test; part of a password could be written
- Date: 2027-01-01

## S1 — user info in all https URL forms

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: accept it on github.com and visualstudio.com too; only on dev.azure.com
- Choice: accept it on all
- By: user
- Cost if wrong: edit `repo_key` and its test
- Date: 2027-01-01

## S1 — a missing folder for `--out`

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: exit 2 before any call; create the folder; check only when writing
- Choice: exit 2 before any call
- By: user
- Cost if wrong: edit one check and its test
- Date: 2027-01-01

## S1 — source names are compared without case

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: ignore case; compare exactly
- Choice: ignore case
- By: user
- Cost if wrong: edit one comparison and its test
- Date: 2027-01-01

## S1 — a repeated `--ado` or `--gh`

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: the names add up; the last one wins
- Choice: the names add up
- By: user
- Cost if wrong: edit two arguments and a test
- Date: 2027-01-01

## S1 — output that is not UTF-8

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: the system's code page; replacement characters; fail the source
- Choice: the system's code page
- By: user
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S1 — a program found only in the current folder

- Class: C2
- Rule: rule 2
- Basis: spec: "Start programs with the full path from `shutil.which`"
- Source: assumption
- Options: count it as not found; use it; search PATH by hand
- Choice: count it as not found
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S1 — only a real project id goes to `az`

- Class: C2
- Rule: rule 2
- Basis: spec: "Pass the project's id, never its name"
- Source: assumption
- Options: fail on an id that is not hex digits and dashes; pass any id
- Choice: fail
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2027-01-01

## S1 — program output goes to temporary files

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: temporary files; pipes; kill the process tree
- Choice: temporary files
- By: auto
- Cost if wrong: edit one function
- Date: 2027-01-01

## S1 — wording of the reasons the step does not name

- Class: C2
- Rule: rule 3 (wording only)
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py:953
- Source: assumption
- Options: this wording; other wording
- Choice: this wording
- By: auto
- Cost if wrong: edit a few strings and their tests
- Date: 2027-01-01

## S1 — what makes an existing `--out` file valid

- Class: C2
- Rule: rule 2
- Basis: spec: "An existing file that is not valid is an error, and it is left as it is." and the list of fields
- Source: assumption
- Options: all fields are there; any JSON
- Choice: all fields are there
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2027-01-01

## S1 — `repo_key` and http, query, port, encoded slash

- Class: C2
- Rule: rule 2
- Basis: spec: "`None` for anything else"
- Source: assumption
- Options: `None`; accept some of them
- Choice: `None`
- By: auto
- Cost if wrong: edit `repo_key` and its test
- Date: 2027-01-01

## S1 — `emit` comes from map-dependencies

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/what-can-break/impact.py:68
- Source: assumption
- Options: import it; a copy
- Choice: import it
- By: auto
- Cost if wrong: copy one function
- Date: 2027-01-01

## S1 — the order of the repos in the `--out` file

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: kept repos first, then the ones read now; sort by source, then name
- Choice: sort by source, then name
- By: user
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S1 — ties in the order of the `--out` file

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: project, then URL; URL only
- Choice: project, then URL
- By: user
- Cost if wrong: edit one sort key and its test
- Date: 2027-01-01

## S1 — the user name in the older SSH URL form

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: accept any name; it must equal the organization
- Choice: accept any name, the organization comes from the path
- By: user
- Cost if wrong: edit one URL form and its test
- Date: 2027-01-01

## S2 — a legacy folder that is itself a repo

- Class: C3
- Rule: rule 4 (concern that the plan is wrong here)
- Basis: spec: "doesn't look inside a repo it found"
- Source: concern
- Options: list it and also search below it; list only the outer repo
- Choice: list it and also search below it, for the legacy folder only
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2027-01-01

## S2 — new files that git settings hide

- Class: C3
- Rule: rule 4 (concern that the plan is wrong here)
- Basis: spec: "only these run: ... `status --porcelain`"
- Source: concern
- Options: always count them with `--untracked-files=normal`; follow the user's git settings
- Choice: always count them
- By: user
- Cost if wrong: remove one argument and its test
- Date: 2027-01-01

## S2 — a folder that can't be read

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: a `PROBLEM:` line; a note on stderr; exit 2
- Choice: a `PROBLEM:` line, not in the JSON file
- By: user
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S2 — a repo without an origin that also has work

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: spec: "one line for each repo that needs attention" (does not say which line)
- Source: assumption
- Options: only `LOCAL ONLY:`; both lines; only `WORK:`
- Choice: only `LOCAL ONLY:`
- By: user
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S2 — a password in a URL that is not http(s)

- Class: C1
- Rule: rule 1 (secrets)
- Basis: spec: "a password or token in a legacy remote URL reaches a file or the output" (Review focus)
- Source: assumption
- Options: remove the password in legacy.py; write the URL unchanged; change `strip_user`
- Choice: remove the password in legacy.py, keep the user name
- By: user
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S2 — user info in git error text

- Class: C1
- Rule: rule 1 (secrets)
- Basis: spec: "a password or token in a legacy remote URL reaches a file or the output" (Review focus)
- Source: assumption
- Options: remove it; show the error unchanged
- Choice: remove it
- By: user
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S2 — an existing `--out` file

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: replace it; refuse a file that is not an earlier list
- Choice: replace it
- By: user
- Cost if wrong: add one check and its test
- Date: 2027-01-01

## S2 — Windows junctions

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: spec: "doesn't follow symlinks" (does not name junctions)
- Source: assumption
- Options: skip them like symlinks; follow them
- Choice: skip them like symlinks
- By: user
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S2 — how deep 4 levels are

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "in the folder and up to 4 levels below it"
- Source: assumption
- Options: `<folder>/1/2/3/<repo>` is the deepest; one level deeper
- Choice: `<folder>/1/2/3/<repo>` is the deepest
- By: auto
- Cost if wrong: edit one number and its test
- Date: 2027-01-01

## S2 — other reasons for exit 2

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/discover.py:275
- Source: assumption
- Options: exit 2 as in discover.py; a separate exit code
- Choice: exit 2, also without git, without the folder of `--out` and after a failed write
- By: auto
- Cost if wrong: edit a few error calls and their tests
- Date: 2027-01-01

## S2 — the calls after a failed git call

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "the numbers are then `null`"
- Source: assumption
- Options: skip them; try the remaining calls
- Choice: skip them, keep a `url` that was already read
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S2 — the environment of the git calls

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "It never changes the legacy workspace."
- Source: assumption
- Options: remove inherited repo variables, stop git from searching upward, no lazy fetch, English messages; pass it unchanged
- Choice: change it
- By: auto
- Cost if wrong: edit one function
- Date: 2027-01-01

## S2 — a git runner of its own

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: a runner in legacy.py; extend `run_program` in discover.py
- Choice: a runner in legacy.py, because it needs the exit code and the environment
- By: auto
- Cost if wrong: merge two functions
- Date: 2027-01-01

## S2 — where the lines of unreadable folders go

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: after all repos; sorted in by path; first
- Choice: after all repos
- By: user
- Cost if wrong: edit a few lines and a test
- Date: 2027-01-01

## S2 — the wording for an unreadable folder

- Class: C2
- Rule: rule 3 (wording only)
- Basis: none
- Source: assumption
- Options: `can't be read: <system error>`; only the system error
- Choice: `can't be read: <system error>`
- By: auto
- Cost if wrong: edit one string and its test
- Date: 2027-01-01

## S2 — a folder whose `.git` can't be checked

- Class: C2
- Rule: rule 2 (covered by the user's answer on folders that can't be read)
- Basis: decisions: "S2 — a folder that can't be read"
- Source: assumption
- Options: count it as unreadable; report only folders that can't be listed
- Choice: count it as unreadable
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01
