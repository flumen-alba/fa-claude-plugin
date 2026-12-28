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

## S6 — comments are ignored up to the end of the line

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: convention
- Source: assumption
- Options: ignore them; check them as commands
- Choice: ignore them
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — a here-document without its end word: the lines are still checked

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none
- Source: assumption
- Options: check them; skip them as text, as bash does
- Choice: check them
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — the end word must be the whole line, with leading tabs only for `<<-`

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "The body of a here-document (`<<EOF`, `<<'EOF'`, `<<"EOF"`, `<<-EOF`)" (this is how a here-document ends)
- Source: assumption
- Options: whole line; ignore spaces around it
- Choice: whole line
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — `\` before `\r\n` continues the line

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "A backslash at the end of a line still continues the command on the next one"
- Source: assumption
- Options: continue the line; end the command
- Choice: continue the line
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — the fallback for unbalanced quotes joins continued lines and checks here-document bodies

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "the existing fallback split also treats a line break as a separator"
- Source: assumption
- Options: join continued lines and check every line; only split at line breaks
- Choice: join and check every line
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S7 — add a step that fixes the `phase-clean` fixture

- Class: C3
- Rule: rule 4 (adds work the plan does not decide)
- Basis: none
- Source: developer question
- Options: add step S7; leave the eval as it is
- Choice: add step S7
- By: user
- Cost if wrong: revert the step's commit
- Date: 2026-12-27

## S6 — a commit message in `"$(cat <<'EOF' ... EOF)"` is plain text

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: convention
- Source: assumption
- Options: skip it as a here-document body; ignore every `<<` between outer double quotes
- Choice: skip it
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — the body of `bash <<EOF` is checked

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none
- Source: assumption
- Options: check it, an exception to the step's "is text, not commands"; skip it
- Choice: check it
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — backslash before `\r\n`: both readings are checked

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none
- Source: assumption
- Options: refuse if either reading is refused; only the continued line (this replaces the earlier auto decision)
- Choice: check both readings
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — an unclosed bracket uses the simple fallback split too

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none
- Source: assumption
- Options: fallback for quotes and brackets; fallback only for quotes
- Choice: quotes and brackets
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — commands in `$(...)` and backticks are checked, also inside double quotes

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none
- Source: assumption
- Options: check them; treat them as quoted text
- Choice: check them
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — commands from an expansion are checked right after the simple command they are in, as a subshell

- Class: C2
- Rule: rule 3 (not visible)
- Basis: convention
- Source: assumption
- Options: after that command; before it
- Choice: after it
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — an expansion counts as one unknown word, so `git -C $(pwd) commit` is still allowed

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Only the check for commits on `main` or `master` depends on the folder; all other refusals stay as they are"
- Source: assumption
- Options: keep today's behaviour for an unknown folder; refuse a commit when the folder is unknown
- Choice: keep today's behaviour
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — the fallback also handles nesting that is too deep

- Class: C2
- Rule: rule 2 (the user's decision above on unclosed brackets: when the guard can't tell, it checks every line)
- Basis: none
- Source: assumption
- Options: use the fallback; let the hook crash
- Choice: use the fallback
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — `$(...)` and backticks in a here-document body with an unquoted end word are checked

- Class: C3
- Rule: rule 4 (visible; an exception to the step's "is text, not commands")
- Basis: none
- Source: assumption
- Options: check them, the rest of the body stays text; skip the whole body
- Choice: check them
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — rare forms that bash runs are checked: `sudo -u me bash <<EOF`, `${ cmd; }`, a here-document inside `((`, backticks in the fallback split

- Class: C3
- Rule: rule 4 (visible, not decided by the plan)
- Basis: none
- Source: assumption
- Options: keep the checks; remove them
- Choice: keep them
- By: user
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — without the end word, `$(...)` in the rest of the text is checked too

- Class: C2
- Rule: rule 2 (the user's decision above: lines after a here-document without its end word are checked)
- Basis: none
- Source: assumption
- Options: check them on top of the lines; check only the lines
- Choice: check them
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — a script body given to a shell is checked as a subshell

- Class: C2
- Rule: rule 2 (spec, S1: "A `cd` inside `bash -c "..."` counts only inside that string")
- Basis: convention
- Source: assumption
- Options: as a subshell; inline, so that a `cd` in it leaks out
- Choice: as a subshell
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — `(bash) <<EOF` is only named in the docstring as a known gap

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: name it; follow redirections of whole groups
- Choice: name it
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S6 — the wrapper, assignment and shell-name patterns are shared constants

- Class: C2
- Rule: rule 3 (not visible)
- Basis: convention
- Source: assumption
- Options: shared constants; repeat them
- Choice: shared constants
- By: auto
- Cost if wrong: edit one function in git_guard.py and its test
- Date: 2026-12-27

## S7 — the fixture also reports JSON of the wrong shape and an unreadable items file through `errors.fail`

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Every command reports errors through it"
- Source: assumption
- Options: report these too; handle only invalid JSON
- Choice: report these too
- By: auto
- Cost if wrong: edit the fixture
- Date: 2026-12-27

## S7 — wording of the fixture's error texts

- Class: C2
- Rule: rule 3 (not visible: wording of a message)
- Basis: code: plugins/fa-cycle/evals/phase-clean/fixture.sh:104
- Source: assumption
- Options: short texts naming the path; include the JSON parser's message
- Choice: short texts
- By: auto
- Cost if wrong: edit the fixture
- Date: 2026-12-27

## S7 — the fixture builds all rows before it opens the output file

- Class: C2
- Rule: rule 3 (not visible: example code inside a test fixture)
- Basis: none
- Source: assumption
- Options: build first, so a bad items file never empties the CSV; write row by row
- Choice: build first
- By: auto
- Cost if wrong: edit the fixture
- Date: 2026-12-27

## S7 — a shared `assert_fails` helper in the fixture's tests

- Class: C2
- Rule: rule 3 (not visible)
- Basis: convention
- Source: assumption
- Options: shared helper; repeat the checks
- Choice: shared helper
- By: auto
- Cost if wrong: edit the fixture
- Date: 2026-12-27

## S8 — add a step that fixes the `reviewer-clean` example

- Class: C3
- Rule: rule 4 (adds work the plan does not decide)
- Basis: none
- Source: developer question
- Options: add step S8; leave the eval as it is
- Choice: add step S8
- By: user
- Cost if wrong: revert the step's commit
- Date: 2026-12-27

## S8 — the example's diff gets one more test, for accented and non-Latin letters

- Class: C3
- Rule: rule 4 (an exception to the step's "Don't change the example's diff")
- Basis: none
- Source: developer question
- Options: add the test; keep the diff as it is
- Choice: add the test
- By: user
- Cost if wrong: edit the example in prompt.md
- Date: 2026-12-27

## S8 — the spec line says "lowercase first, then keep only `a-z` and `0-9`"

- Class: C2
- Rule: rule 2 (code)
- Basis: code: plugins/fa-cycle/evals/reviewer-clean/prompt.md:48
- Source: assumption
- Options: name the order; leave it out
- Choice: name the order
- By: auto
- Cost if wrong: edit the example in prompt.md
- Date: 2026-12-27

## S8 — one test method, `test_accented_and_non_latin`, last in the class

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: one method; two separate tests
- Choice: one method
- By: auto
- Cost if wrong: edit the example in prompt.md
- Date: 2026-12-27

## S8 — the example diff's `index` line keeps its old hash

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: keep it (`git apply` accepts it); update it to the new blob hash
- Choice: keep it
- By: auto
- Cost if wrong: edit the example in prompt.md
- Date: 2026-12-27

## Cleanup — fix all open findings in S9

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: cleanup
- Options: fix each finding now; drop it
- Choice: fix all of them (12 items; two pairs were the same finding, and one was already fixed by S6)
- By: user
- Cost if wrong: revert the step's commit
- Date: 2026-12-27

## S9 — a commit through `git -C` to a network path is judged by the current folder's branch

- Class: C3
- Rule: rule 4 (visible: what the guard refuses; the spec does not decide it)
- Basis: none ("is an unknown folder" does not say which branch counts)
- Source: assumption
- Options: go by the current folder; always refuse; always allow
- Choice: go by the current folder
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — escaped separators and quoted shell keywords are plain words too

- Class: C3
- Rule: rule 4 (visible: what the guard refuses; the spec does not decide it)
- Basis: convention
- Source: assumption
- Options: all of them, as bash does; only quoted separators
- Choice: all of them
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — `2>&1`, `&>log` and `>|` stay part of their command

- Class: C3
- Rule: rule 4 (visible: what the guard refuses; the spec does not decide it)
- Basis: convention
- Source: assumption
- Options: keep them in the command, so options after them are checked; split there as before
- Choice: keep them in the command
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — a here-document body is checked in the folder at the end of the command that holds the `<<`, everywhere

- Class: C3
- Rule: rule 4 (visible: what the guard refuses; the spec does not decide it)
- Basis: convention
- Source: assumption
- Options: everywhere; only inside a subshell
- Choice: everywhere
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — the network check looks at the path after `~` is expanded

- Class: C2
- Rule: rule 2 (code)
- Basis: code: plugins/fa-cycle/hooks/git_guard.py `cd_target`, which already returns the expanded path as the `cd` target
- Source: assumption
- Options: expanded path; typed text
- Choice: expanded path
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — a `cd` inside a compound command that is piped or in the background ends with it

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "such a `cd` runs in a subshell, so the guard must not carry its folder over to the commands after it"
- Source: assumption
- Options: compound commands too; only a plain `cd`
- Choice: compound commands too
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — wording of the new error in the `phase-clean` example

- Class: C2
- Rule: rule 3 (not visible: wording of a message)
- Basis: code: plugins/fa-cycle/evals/phase-clean/fixture.sh:115
- Source: assumption
- Options: "cannot write <out>: a title is not valid text"; "not a readable items file: <src>"
- Choice: the first
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — the README also names pipelines, network paths and inner shells

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "Keep the docstring of `git_guard.py` and the README's text on the guards true for the new behaviour"
- Source: assumption
- Options: add them; leave the text
- Choice: add them
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — all redirections are left out of the words the guard checks

- Class: C2
- Rule: rule 2 (decided before)
- Basis: the Important and Minor findings of S9's reviews, and the user's S9 answer that redirections stay part of their command
- Source: assumption
- Options: all of them; only `&>`
- Choice: all of them
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-27

## S9 — for a command with an unclosed quote, the plain split also cuts at redirections

- Class: C2
- Rule: rule 2 (decided before)
- Basis: the user's S6 answer that such commands are checked line by line in full
- Source: assumption
- Options: cut there too; leave it
- Choice: cut there too
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-27
