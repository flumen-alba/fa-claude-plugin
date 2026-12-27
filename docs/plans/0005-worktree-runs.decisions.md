# Decisions — 0005 — Runs in a git worktree

## S1 — expand `~` in `git -C ~/...` too

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: convention
- Source: assumption
- Options: expand it; leave it unexpanded, so a commit on main passes
- Choice: expand it. User: "`~` should not be a factor at all. The only thing that should be checked is the repo branch `main` and nothing else"
- By: user
- Cost if wrong: edit git_call and its test
- Date: 2026-12-26

## S1 — follow `cd` after env assignments, `command` and `builtin`

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none (git_call skips the same prefixes, but that does not rule out a plain `cd` only)
- Source: assumption
- Options: follow them; only a bare `cd` as the first word
- Choice: follow them
- By: user
- Cost if wrong: edit cd_target and its test
- Date: 2026-12-26

## S1 — `pushd` and `popd` are not followed

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "`cd <dir>` changes it"
- Source: assumption
- Options: follow only cd; treat pushd and popd like cd
- Choice: follow only cd
- By: auto
- Cost if wrong: extend cd_target and add tests
- Date: 2026-12-26

## S1 — `cd -P` does not resolve symlinks

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Options before the folder (`-P`, `-L`, `--`) are skipped"
- Source: assumption
- Options: skip the option and resolve `..` by the path's text; resolve symlinks for -P
- Choice: skip the option
- By: auto
- Cost if wrong: edit cd_target and its test
- Date: 2026-12-26

## S1 — `segments` also yields "(" and ")"

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: yield the parentheses; yield a nesting depth; parse parentheses in check
- Choice: yield the parentheses
- By: auto
- Cost if wrong: edit segments and check; S6 edits the same function
- Date: 2026-12-26

## S2 — `stash_name` takes the plan's name from `side_files`

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/run-plan/headless.py:63
- Source: assumption
- Options: strip `.md` through side_files; `os.path.splitext`, which removes any extension
- Choice: side_files
- By: auto
- Cost if wrong: edit one helper and its test
- Date: 2026-12-26

## S2 — the README example quotes the stash: `git stash apply "stash@{1}"`

- Class: C2
- Rule: rule 3 (not visible: wording of the docs)
- Basis: none
- Source: assumption
- Options: quoted, which also works in PowerShell; unquoted; no example
- Choice: quoted
- By: auto
- Cost if wrong: edit one README sentence
- Date: 2026-12-26

## S3 — quote git's two refusal messages in the stop rule

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: quote both messages (the one for older git is untested); describe the refusal without quoting
- Choice: quote both
- By: auto
- Cost if wrong: edit one sentence of run-plan/SKILL.md
- Date: 2026-12-26

## S3 — the stop message also names the two ways out

- Class: C2
- Rule: rule 3 (wording of a message; it carries the folder the spec asks for)
- Basis: none
- Source: assumption
- Options: name the folder and the ways out (run the plan there, or have that worktree leave the branch); name only the folder
- Choice: name both
- By: auto
- Cost if wrong: edit one sentence of run-plan/SKILL.md
- Date: 2026-12-26

## S3 — no automated test for the new skill text

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Files: modify `plugins/fa-cycle/skills/run-plan/SKILL.md`"
- Source: assumption
- Options: no test; a test in test_headless.py that checks SKILL.md for the commands
- Choice: no test
- By: auto
- Cost if wrong: add one text test
- Date: 2026-12-26

## S4 — `brief.py` and `phase.py` run as subprocesses, the rest is imported

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Import the scripts' functions, or run the scripts with `sys.executable` in the worktree."
- Source: assumption
- Options: mix of both; import everything; run everything as subprocesses
- Choice: mix of both
- By: auto
- Cost if wrong: edit test_worktree.py
- Date: 2026-12-27

## S4 — `tempfile.TemporaryDirectory` for the temporary folders

- Class: C2
- Rule: rule 3 (not visible)
- Basis: code: plugins/fa-cycle/skills/run-plan/test_phase.py:93
- Source: assumption
- Options: TemporaryDirectory; mkdtemp plus rmtree with a read-only handler
- Choice: TemporaryDirectory
- By: auto
- Cost if wrong: edit test_worktree.py
- Date: 2026-12-27

## S4 — git identity and settings in the test repo's own config

- Class: C2
- Rule: rule 3 (not visible)
- Basis: convention
- Source: assumption
- Options: repo config; patch `os.environ`
- Choice: repo config
- By: auto
- Cost if wrong: edit test_worktree.py
- Date: 2026-12-27

## S4 — the `block_step` test also checks the stash name, commit subject and `[!]` marker

- Class: C2
- Rule: rule 3 (not visible)
- Basis: spec: "Consumes: `stash_name`"
- Source: assumption
- Options: check these too; check only the listed outcomes
- Choice: check these too
- By: auto
- Cost if wrong: edit test_worktree.py
- Date: 2026-12-27

## S5 — the worktree's branch name is the plan's `Branch:`, and `main` stands for the base branch

- Class: C2
- Rule: rule 3 (not visible: wording of the docs)
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:39
- Source: assumption
- Options: explain both; only the literal commands
- Choice: explain both
- By: auto
- Cost if wrong: edit the README section
- Date: 2026-12-27

## S5 — say that run-plan stops when the plan's branch is checked out in another worktree

- Class: C2
- Rule: rule 3 (not visible: wording of the docs)
- Basis: code: plugins/fa-cycle/skills/run-plan/SKILL.md:39
- Source: assumption
- Options: say it; leave it out
- Choice: say it
- By: auto
- Cost if wrong: edit the README section
- Date: 2026-12-27

## S5 — warn that `git worktree remove` deletes ignored files such as `.env`

- Class: C2
- Rule: rule 3 (not visible: wording of the docs)
- Basis: none
- Source: assumption
- Options: warn; mention only the refusal on uncommitted changes
- Choice: warn
- By: auto
- Cost if wrong: edit the README section
- Date: 2026-12-27

## S5 — explain where a worktree's briefs and diffs are only in the new section

- Class: C2
- Rule: rule 3 (not visible: wording of the docs)
- Basis: none
- Source: assumption
- Options: only in the new section; a remark in each older section too
- Choice: only in the new section
- By: auto
- Cost if wrong: edit the README section
- Date: 2026-12-27
