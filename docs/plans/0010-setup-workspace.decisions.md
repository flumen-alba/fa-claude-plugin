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

## S3 — from a flat list to team folders

- Class: C3
- Rule: rule 4 (concern that the plan is wrong here)
- Basis: spec: "its rows keep `include`, `folder`, `url` and a `project` that is not empty"
- Source: concern
- Options: fill `monorepo` rows again with the owning team; leave them as `monorepo`
- Choice: a build without `--flat` fills `monorepo` rows again with the owning team
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2027-01-01

## S3 — the owner columns of a flat list

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: leave `source`, `evidence` and `conflict` empty; fill them
- Choice: leave them empty
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2027-01-01

## S3 — user info in a URL of the list

- Class: C1
- Rule: rule 1 (secrets)
- Basis: spec: "no script asks for, prints or stores a token"
- Source: assumption
- Options: remove it, also in kept rows; keep the URL as typed
- Choice: remove it
- By: user
- Cost if wrong: edit one call and its test
- Date: 2027-01-01

## S3 — `--ssh` for a repo without an SSH URL

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: use the HTTPS URL; leave it empty
- Choice: use the HTTPS URL
- By: user
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S3 — a team name without any Latin letter or digit

- Class: C3
- Rule: rule 4 (concern that the plan is wrong here)
- Basis: spec: "An empty result ... gets the prefix `x-`"
- Source: concern
- Options: leave `project` empty, so that the repo has no owner; keep `x-`
- Choice: leave `project` empty
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2027-01-01

## S3 — what `NO OWNER` and `CONFLICTS` count

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: only rows with `include` `yes`; all rows
- Choice: only rows with `include` `yes`
- By: user
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S3 — two teams from one source in `conflict`

- Class: C2
- Rule: rule 3 (wording only)
- Basis: none
- Source: assumption
- Options: `confluence: A, B`; `confluence: A; confluence: B`
- Choice: `confluence: A, B`
- By: auto
- Cost if wrong: edit one string and its test
- Date: 2027-01-01

## S3 — which sources `conflict` lists

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "`conflict` lists them as `confluence: A; legacy: B`"
- Source: assumption
- Options: every source that names a team; only the differing ones
- Choice: every source that names a team
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — `source` when the winning source names two teams

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "`source` and `evidence` say where it came from"
- Source: assumption
- Options: empty, as `project` is; the name of the source
- Choice: empty
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S3 — where the first spelling of a team comes from

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "the first spelling in the list is used for all"
- Source: assumption
- Options: kept rows, then owners, then legacy; owners first
- Choice: kept rows, then owners, then legacy; a kept `project` is not changed
- By: auto
- Cost if wrong: edit one loop and its test
- Date: 2027-01-01

## S3 — the clash number across organizations

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "numbered from 1 in the order of their URLs"
- Source: assumption
- Options: counts on through the group; starts at 1 for each organization
- Choice: counts on through the group
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — `x-` counts as a clean folder name

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "An empty result, or a name Windows reserves ... gets the prefix `x-`"
- Source: assumption
- Options: `x-`; `x`
- Choice: `x-`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — two discovered entries of the same repo

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "one row per discovered repo"
- Source: assumption
- Options: one row, the first; two rows
- Choice: one row, the first
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — `org` and `repo` of a kept row

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "its rows keep `include`, `folder`, `url` and a `project` that is not empty"
- Source: assumption
- Options: write them anew; keep the cells
- Choice: write them anew
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S3 — how `load_rows` reads `include`

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "other than `yes` or `no` (any case)"
- Source: assumption
- Options: trimmed and in lower case; as it is in the file
- Choice: trimmed and in lower case
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — empty rows in the CSV

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "where the header is row 1, as in a spreadsheet"
- Source: assumption
- Options: keep them, so that the row numbers fit; drop them on reading
- Choice: keep them, `problems` skips them and `build` drops them
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — the error for a missing CSV

- Class: C2
- Rule: rule 3 (wording only)
- Basis: spec: "(raises `ValueError`)"
- Source: assumption
- Options: `ValueError`; `OSError`
- Choice: `ValueError`
- By: auto
- Cost if wrong: edit one except clause
- Date: 2027-01-01

## S3 — a CSV that is damaged or not UTF-8

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "A file that `load_rows` can't read is left as it is, with exit 2."
- Source: assumption
- Options: refuse it; read it leniently
- Choice: refuse it
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — control characters in a cell

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "so that a spreadsheet never runs it as a formula"
- Source: assumption
- Options: turn them into spaces before the formula check; write them as they are
- Choice: turn them into spaces
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — how `check` reports empty and equal cells

- Class: C2
- Rule: rule 3 (wording only)
- Basis: spec: "one `LIST: row <n>: <problem>` line per problem"
- Source: assumption
- Options: report the later row, naming the first; report both
- Choice: report the later row
- By: auto
- Cost if wrong: edit a few strings and their tests
- Date: 2027-01-01

## S3 — the numbers in the `OK:` line

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "`OK: <n> repos in <m> projects, <k> left out`"
- Source: assumption
- Options: count included repos, projects without case; count all repos
- Choice: count included repos
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S3 — a team name that loses only some letters

- Class: C3
- Rule: rule 4 (concern that the plan is wrong here)
- Basis: spec: "each run of characters outside `[A-Za-z0-9._-]` becomes `-`"
- Source: concern
- Options: leave `project` empty; keep the letters that are left
- Choice: no change: names that are not Latin need no support
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2027-01-01

## S3 — a `monorepo` row whose repo is gone, without `--flat`

- Class: C3
- Rule: rule 4 (visible behaviour the plan does not decide)
- Basis: none
- Source: assumption
- Options: an empty `project`; keep `monorepo`
- Choice: an empty `project`, which `check` reports
- By: user
- Cost if wrong: edit one condition and its test
- Date: 2027-01-01

## S3 — where a team name that can't be a folder is shown

- Class: C2
- Rule: rule 3 (wording only)
- Basis: none
- Source: assumption
- Options: in `evidence`, with the source in front; in `conflict`
- Choice: in `evidence`
- By: auto
- Cost if wrong: edit one string and its test
- Date: 2027-01-01

## S3 — a source whose team name can't be a folder still wins

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "The owner is the first of these that names a team"
- Source: assumption
- Options: it wins, and `project` stays empty; take the next source
- Choice: it wins
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S3 — how `check` reports a `project` without a usable character

- Class: C2
- Rule: rule 3 (wording only)
- Basis: spec: "a `project` or `folder` that cleaning would change"
- Source: assumption
- Options: a message of its own; suggest `x-`
- Choice: a message of its own
- By: auto
- Cost if wrong: edit one string and its test
- Date: 2027-01-01

## S3 — a row with an invalid `include` in the counts

- Class: C2
- Rule: rule 2 (covered by the user's answer on the counts)
- Basis: decisions: "S3 — what `NO OWNER` and `CONFLICTS` count"
- Source: assumption
- Options: don't count it; count it
- Choice: don't count it
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S3 — which `;` inside a cell is replaced

- Class: C2
- Rule: rule 2 (the basis rules out leaving the `;`; both options meet it)
- Basis: spec: "so that a spreadsheet never runs it as a formula"
- Source: assumption
- Options: only a `;` in front of a formula character, in every column; every `;` in `evidence`
- Choice: only a `;` in front of a formula character, in every column, as the code review proposed
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S4 — login windows during a clone

- Class: C1
- Rule: rule 1 (costly item 4, authentication)
- Basis: none
- Source: concern
- Options: never open one, a clone without a saved login fails at once; allow the window
- Choice: never open one
- By: user
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S4 — a taken target of a repo that is cloned elsewhere

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: assumption
- Options: `BLOCKED:`; `MOVED:`
- Choice: `BLOCKED:`
- By: user
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S4 — the workspace folders can't be created

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: assumption
- Options: clone nothing and exit 2; clone nothing and exit 1
- Choice: clone nothing and exit 2
- By: user
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S4 — how targets and old paths are printed

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "the target is `repos/<project>/<folder>`"
- Source: assumption
- Options: relative to the root; absolute
- Choice: relative to the root
- By: auto
- Cost if wrong: edit two lines and their tests
- Date: 2027-01-01

## S4 — the text after the target in `BLOCKED:`

- Class: C2
- Rule: rule 3 (wording only)
- Basis: none
- Source: assumption
- Options: a short reason; nothing
- Choice: a short reason
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S4 — a missing or unreadable `repos.csv`

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/repolist.py:402
- Source: assumption
- Options: a usage error with exit 2; a `LIST:` line
- Choice: a usage error with exit 2
- By: auto
- Cost if wrong: edit one except clause and its test
- Date: 2027-01-01

## S4 — a root or legacy folder that does not exist

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "It reads `<root>/repos.csv`" (so the root exists); code: plugins/fa-cycle/skills/setup-workspace/legacy.py:235
- Source: assumption
- Options: a usage error with exit 2; create the root or ignore the legacy folder
- Choice: a usage error with exit 2
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S4 — a file in place of the project folder

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "anything else, also an empty folder → `BLOCKED:`"
- Source: assumption
- Options: `BLOCKED:` before any download; `FAILED:` after the clone
- Choice: `BLOCKED:`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S4 — where clones of a moved repo are looked for

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "already cloned elsewhere under `repos/`"
- Source: assumption
- Options: `find_repos`, up to 4 levels; only `repos/<project>/<repo>`
- Choice: `find_repos`; a clone is reported before its worktree
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S4 — the exit code of `--dry-run`

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "1 when one is blocked, moved or failed or `locate` fails"
- Source: assumption
- Options: 1 if a repo is blocked or moved or `locate` fails; always 0
- Choice: 1 in those cases
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2027-01-01

## S4 — what is stopped at the time limit

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: git and its child processes; only git
- Choice: git and its child processes
- By: auto
- Cost if wrong: edit one function
- Date: 2027-01-01

## S4 — ssh can't ask on the terminal

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "no input"
- Source: assumption
- Options: git in its own session; keep the terminal session
- Choice: its own session
- By: auto
- Cost if wrong: edit one argument
- Date: 2027-01-01

## S4 — retries when a file is held for a moment

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: up to 5 tries, and a partial clone that can't be removed stays; one try; a warning line
- Choice: up to 5 tries
- By: auto
- Cost if wrong: edit two functions
- Date: 2027-01-01

## S5 — a repo whose owner nobody knows

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: assumption
- Options: offer a folder such as `unsorted`, or leave the repo out; only leave it out
- Choice: offer `unsorted` or leave it out; answers get the evidence `asked`
- By: user
- Cost if wrong: edit two sentences of the skill
- Date: 2027-01-01

## S5 — a missing tool

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: assumption
- Options: show the command for the user to run; install the `az` extension after a yes
- Choice: show the command
- By: user
- Cost if wrong: edit one paragraph of the skill
- Date: 2027-01-01

## S5 — saved answers without a `repos.csv`

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: assumption
- Options: ask everything again with the saved answers as suggestions; ask only what changed
- Choice: ask again, with suggestions
- By: user
- Cost if wrong: edit one sentence of the skill
- Date: 2027-01-01

## S5 — when the root is checked for overlap

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "never change the legacy workspace" (`.fa-setup/` would be created in it)
- Source: assumption
- Options: before anything is created; only in `scaffold.py`
- Choice: before anything is created
- By: auto
- Cost if wrong: edit one list of the skill
- Date: 2027-01-01

## S5 — the Azure login check

- Class: C2
- Rule: rule 3 (not visible)
- Basis: convention
- Source: assumption
- Options: `az account show`; a call to each organization
- Choice: `az account show`
- By: auto
- Cost if wrong: edit one table row
- Date: 2027-01-01

## S5 — how `discover.py` and `legacy.py` run

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/discover.py:41
- Source: assumption
- Options: in the background; in the foreground with a long timeout
- Choice: in the background
- By: auto
- Cost if wrong: edit one paragraph
- Date: 2027-01-01

## S5 — what a retry of a failed source runs

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/discover.py:17
- Source: assumption
- Options: only the failed sources; all sources
- Choice: only the failed sources
- By: auto
- Cost if wrong: edit one sentence
- Date: 2027-01-01

## S5 — when Jira is read

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "Use Jira only for repos that are still without an owner" (known only after the first build)
- Source: assumption
- Options: after the first build; before it
- Choice: after the first build, if the user named ownership pages and the site has Jira
- By: auto
- Cost if wrong: move one paragraph
- Date: 2027-01-01

## S5 — pages that name different teams

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/repolist.py:291
- Source: assumption
- Options: an entry for each team, so that the conflict shows; let Claude pick one
- Choice: an entry for each team
- By: auto
- Cost if wrong: edit one sentence
- Date: 2027-01-01

## S5 — how the repos per project are counted

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: an inline Python command; Claude counts; a new script option
- Choice: an inline Python command
- By: auto
- Cost if wrong: edit one command
- Date: 2027-01-01

## S5 — what the skill says about changed answers in a later run

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/repolist.py:315
- Source: assumption
- Options: say what a changed answer does not do; say nothing
- Choice: say it
- By: auto
- Cost if wrong: edit one list
- Date: 2027-01-01

## S5 — a failed `git ls-remote`

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "For a failed source, show the reason and ask whether to try again or go on without it."
- Source: assumption
- Options: the user runs it in a terminal and may go on without that organization; stop
- Choice: try again or go on
- By: auto
- Cost if wrong: edit one paragraph
- Date: 2027-01-01

## S5 — `scaffold.py` when there is nothing to clone

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "Then run `scaffold.py` in the background"
- Source: assumption
- Options: run it, which creates missing folders; skip it
- Choice: run it
- By: auto
- Cost if wrong: edit one sentence
- Date: 2027-01-01

## S5 — how rows filled in this run are told from earlier ones

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "The working files of the skill are in `<root>/.fa-setup/`"; spec: "not one by one"
- Source: assumption
- Options: copy `repos.csv` to `.fa-setup/repos-before.csv` before the first build; ask about every row; never correct a row
- Choice: copy it
- By: auto
- Cost if wrong: edit one paragraph of the skill
- Date: 2027-01-01

## S5 — which `project` cells are emptied after a corrected name

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/repolist.py:324
- Source: assumption
- Options: every one that this run filled; only those from a lower-ranked source
- Choice: every one that this run filled, never one of the user's or of an earlier setup
- By: auto
- Cost if wrong: edit one sentence
- Date: 2027-01-01

## S5 — a team in the list that differs from the sources in a later run

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "its rows keep `include`, `folder`, `url` and a `project` that is not empty"; spec: "not one by one"
- Source: assumption
- Options: show both when the list is approved and keep the old one; ask per row; take the new one
- Choice: show both and keep the old one
- By: auto
- Cost if wrong: edit one paragraph
- Date: 2027-01-01

## Phase 1 — add a test of the whole setup

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: phase review
- Options: add S6, a test that runs all four scripts on each other's output; don't add it
- Choice: add S6
- By: user
- Cost if wrong: delete one test file
- Date: 2027-01-01

## S6 — the name of the test file

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "The scripts are not changed."
- Source: concern
- Options: `test_setup_pipeline.py`; keep `test_pipeline.py` and change `sys.path` in the scripts or the other tests
- Choice: `test_setup_pipeline.py`, also in the step's text
- By: auto
- Cost if wrong: rename one file
- Date: 2027-01-01

## S6 — where the test helpers come from

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: import them from `test_discover.py` and `test_scaffold.py`; copy them; a shared helper module
- Choice: import them
- By: auto
- Cost if wrong: edit the imports of one test
- Date: 2027-01-01

## S6 — how the scripts are run in the test

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "`discover.main` runs with `run_program` and the program lookup replaced"
- Source: assumption
- Options: `main` in the test's process; subprocesses with fake programs
- Choice: `main` in the test's process
- By: auto
- Cost if wrong: edit one test file
- Date: 2027-01-01

## S6 — how the test is kept off the network

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "the test uses no network, no real `az` and no real `gh`"
- Source: assumption
- Options: `GIT_ALLOW_PROTOCOL=file` during the test; rely on `insteadOf` alone
- Choice: `GIT_ALLOW_PROTOCOL=file`
- By: auto
- Cost if wrong: edit one line
- Date: 2027-01-01

## S6 — which repos the test has

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: an archived repo per source and a team name with a space; one archived repo and plain names
- Choice: an archived repo per source and a team name with a space
- By: auto
- Cost if wrong: edit one test file
- Date: 2027-01-01

## Cleanup — fix six findings, keep the other ten in a follow-up document

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: cleanup
- Options: fix any of the 16 open items; drop them
- Choice: fix the four minor findings, the children of `az` that go on after a timeout, and the unreliable test in S7; write the other ten to `0010-setup-workspace.follow-ups.md`
- By: user
- Cost if wrong: revert one commit
- Date: 2027-01-01

## S7 — repos that git can't open at all

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: concern
- Options: print `PROBLEM:` for them too, with one more git call; leave it for later
- Choice: print `PROBLEM:` for them too
- By: user
- Cost if wrong: edit one function and its tests
- Date: 2027-01-01

## S7 — where the `PROBLEM:` lines are printed

- Class: C3
- Rule: rule 4 (visible, not decided by the spec or the code)
- Basis: none
- Source: assumption
- Options: before the clones, sorted by path; at the end before `DONE:`
- Choice: before the clones, sorted by path
- By: user
- Cost if wrong: move one loop and edit its test
- Date: 2027-01-01

## S7 — when the search for clones elsewhere runs

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "when it looks for a repo that is already cloned elsewhere under `repos/`"
- Source: assumption
- Options: only if a repo is missing at its target, as before; on every run
- Choice: only if a repo is missing
- By: auto
- Cost if wrong: edit one line
- Date: 2027-01-01

## S7 — a repo that is both `BLOCKED:` and unreadable

- Class: C2
- Rule: rule 2 (the basis rules out the alternatives)
- Basis: spec: "each repo whose origin can't be read (`GitFailed`)"
- Source: assumption
- Options: both lines; only `BLOCKED:`
- Choice: both lines
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01

## S7 — the reason in the `PROBLEM:` line

- Class: C2
- Rule: rule 3 (wording only)
- Basis: code: plugins/fa-cycle/skills/setup-workspace/legacy.py:209
- Source: assumption
- Options: git's first error line; the same with a prefix
- Choice: git's first error line
- By: auto
- Cost if wrong: edit one string and its test
- Date: 2027-01-01

## S7 — the names of the shared helpers

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: `replace_file`, `stop_process`, `run_captured`; other names
- Choice: `replace_file`, `stop_process`, `run_captured`
- By: auto
- Cost if wrong: rename three functions
- Date: 2027-01-01

## S7 — how `run_program` starts programs

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "also stops the children of the program, as `_kill` in `scaffold.py` does"
- Source: assumption
- Options: in their own session; stop only the direct process
- Choice: in their own session
- By: auto
- Cost if wrong: edit one argument
- Date: 2027-01-01

## S7 — the time limit in the headless test

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "with a longer `--timeout` than 2 seconds"
- Source: assumption
- Options: 15 seconds; 10; 30
- Choice: 15 seconds
- By: auto
- Cost if wrong: edit one number
- Date: 2027-01-01

## S7 — what the time limit test of `run_program` replaces

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: `Popen`, with the same checks; `subprocess.run`, which is no longer used
- Choice: `Popen`, with the same checks
- By: auto
- Cost if wrong: edit one test
- Date: 2027-01-01

## S7 — helpers that are used in one test file only

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "the helpers that are repeated"
- Source: assumption
- Options: leave them there; move them too
- Choice: leave them there
- By: auto
- Cost if wrong: move two functions
- Date: 2027-01-01

## S7 — the reason in `BLOCKED:` for a target that git can't open

- Class: C2
- Rule: rule 3 (wording only)
- Basis: none
- Source: assumption
- Options: "git can't read it: <error>"; the old text, "another repo, or one without this origin"
- Choice: "git can't read it: <error>"
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2027-01-01
