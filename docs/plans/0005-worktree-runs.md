# 0005 — Runs in a git worktree

- Date: 2026-12-26
- Status: Done
- Plugin: `fa-cycle` (`plugins/fa-cycle/`)
- Verify: from .claude/skills/verify/SKILL.md
- Branch: `feat/worktree-runs`
- Security paths: `plugins/fa-cycle/hooks/*.py`
- Constraints: Python standard library only; everything works on Windows and macOS (README, "Platform support")
- Review focus:
  - the guard lets a commit on `main` through after `cd` — a `test_git_guard.py` test with `cd <repo on main> && git commit -m x`
  - the guard refuses a commit it allowed before — a test with `(cd <repo on main> && git status); git commit -m x` started on a feature branch
  - `run-plan` and `headless.py` name the same stash differently — a test that the text of `run-plan/SKILL.md` has the format `headless.py` uses
  - a script writes into the wrong checkout when `.git` is a file — tests that run `brief.py`, `phase.py` and `headless.py` in a real worktree

This plan makes `/fa-cycle:run-plan` safe to use in a git worktree of one repo, so two plans of that repo can be built at the same time, each in its own folder.
It also closes a gap in the run guard found while planning: only the first line of a command is checked (S6).
Left out: one ticket across several repos (plan 0006), and creating or removing worktrees for the user.

## What was checked before writing this plan

Tried on 2026-12-26 on Windows with throwaway repos:

- In a worktree, `git rev-parse --git-path fa-cycle/...` is an absolute path in `<main clone>/.git/worktrees/<name>/`. That is outside the session's folder, so Claude Code asks for permission before an agent may read a step brief or a phase diff there. Starting with `--add-dir <that folder>` removes the question.
- With the `--allowedTools` list that `headless.py` passes, the file is read without `--add-dir`.
- `info/exclude` and the stash list are shared by all worktrees of a repo.
- git refuses to switch to a branch that is checked out in another worktree.
- A hook with the filter `Bash(git *)` also starts for `cd ../app && git status`, so `hooks.json` needs no change.

## Phase 1 — Worktree-safe runs

- Phase review: 2026-12-27 abcdb98306d9..571ea35655d0 — 2 findings, added none
  - [Minor] plugins/fa-cycle/hooks/git_guard.py:462 — two different rules for "this runs a shell": `runs_stdin` knows wrappers, assignments and options, but the `-c` check needs the shell as the first word and exactly `-c` as the second, so `sudo bash -c 'git push'` and `bash -lc 'git push'` are allowed (older than this phase) — use one shared helper for both checks, or name these forms in the docstring's known gaps — minor
  - [Minor] plugins/fa-cycle/evals/phase-clean/fixture.sh:123 — `phase-clean` and `phase-drift` each hold both variants behind `CLEAN`, and the unused one in each no longer matches: the unused `else` variant here would fail the new `test_export.py`, and the unused clean variant in `phase-drift/fixture.sh:91` still has the flaw S7 fixed — remove the unused branch from each fixture and correct the header comment in `phase-drift/fixture.sh` — minor

### [x] S1. The guard follows `cd`

- Value: with worktrees, the clone next door is usually on `main`, and today `cd ../app && git commit` there is not refused.
- In `git_guard.py`, `check` keeps the current folder while it goes through the simple commands. It starts at `cwd` (the process's folder when `cwd` is `None`). `cd <dir>` changes it; a relative `<dir>` is joined to the current folder, `~` is expanded, and `cd` without an argument goes to the home folder. Options before the folder (`-P`, `-L`, `--`) are skipped.
- When the target is not an existing folder (a variable, `cd -`, a wrong path), the current folder stays as it was.
- A `cd` inside `( ... )` counts only up to the closing parenthesis. A `cd` inside `bash -c "..."` counts only inside that string, which starts in the current folder.
- `git -C <path>` is taken relative to the current folder. Several `-C` options add up, as in git.
- On Windows, a Git Bash path such as `/c/code/app` is read as `C:/code/app`, for `cd` and for `-C`. Today git can't open such a path, so the check on `main` passes silently.
- Only the check for commits on `main` or `master` depends on the folder; all other refusals stay as they are. Update the module's docstring.
- Bump the plugin version to `0.2.9`. Check the README as `CLAUDE.md` says, add to "Guards (fa-cycle)" that the guard follows `cd`, and set the `docs checked` line.
- Depends on: none
- Files: modify `plugins/fa-cycle/hooks/git_guard.py`, `plugins/fa-cycle/hooks/test_git_guard.py`, `plugins/fa-cycle/.claude-plugin/plugin.json`, `README.md`
- Interfaces:
  - Produces: `check(command, cwd=None)` with the same signature and return values as before
- Run: `sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/hooks`
- Expected: all tests pass
- Accept when:
  - started on a feature branch, these are refused, where `<main>` is a repo on `main`: `cd <main> && git commit -m x` with an absolute and with a relative path, `cd <main>; git merge y`, `bash -c 'cd <main> && git commit -m x'`, and `git -C <parent of main> -C <name of main> commit -m x`
  - started on `main`, `cd <feature repo> && git commit -m x` is allowed, and `cd missing; git commit -m x` and `cd "$X"; git commit -m x` are refused
  - started on a feature branch, `(cd <main> && git status); git commit -m x` is allowed
  - a test that runs only on Windows refuses `cd /c/... && git commit -m x` and `git -C /c/... commit -m x` for a repo on `main`
  - the existing tests in `test_git_guard.py` pass unchanged
- Notes:
  - refiner: READY 2026-12-26
  - security: ran
  - done 2026-12-26: 0 rounds, 5 decisions (2 asked, 3 auto)
  - concern: a quoted argument made only of parentheses, such as `echo ")"`, looks like a real parenthesis, so `(cd <main>; echo ")"; git commit -m x)` started on a feature branch would be allowed (inferred, not tested)
  - concern: a `cd` in a pipeline or background job (`cd <main> | cat; git commit -m x`) is treated as lasting, though bash runs it in a subshell, so a commit on a feature branch could be refused wrongly (inferred, not tested)
  - minor: plugins/fa-cycle/hooks/git_guard.py:183 — a `cd` in a pipeline or background job runs in a subshell, but the guard keeps its folder afterwards. Started on `main`, `cd <feature repo> & git commit -m x` or `cd <feature repo> | git commit -m x` commits on `main` and is now allowed; it was refused before this diff. — have `segments` expose `|` and `&`, and don't carry over a `cd` that is part of a pipeline or background job
  - minor: plugins/fa-cycle/hooks/git_guard.py:180 — `shlex` treats a newline as plain whitespace, so `cd <main>` followed on the next line by `git commit -m x` (or `git push`) becomes one `cd` command, and the git check is skipped. — treat unquoted newlines as command separators in `segments`, with tests (this is step S6)
  - minor: plugins/fa-cycle/hooks/git_guard.py:182 — on Windows, `os.path.isdir` on a UNC target (`cd //host/share`) makes the hook contact that host, which can send the user's NTLM credentials, before the command is approved. — on Windows, treat targets starting with `//` or `\\` as unknown folders before calling `isdir`
  - verify: the first check failed only on the model eval `phase-clean`, which this step does not touch; the rerun of the full check passed, so no round was counted

### [x] S2. The plan's name in stash names

- Value: worktrees share one stash list, so two plans that both block their S3 give two stashes with the same name.
- The new name is `fa-cycle: <plan-name> blocked S<n>`, where `<plan-name>` is the plan's file name without `.md`, for example `fa-cycle: 0005-worktree-runs blocked S3`.
- Add `stash_name` to `headless.py`. `block_step` uses it for `git stash push`, and `block_text` for the `stash:` notes line. `block_text` gets the plan's path as a new last argument.
- Change the name in section 7 of `run-plan/SKILL.md` (the notes line and the `git stash push` command), in the docstring of `headless.py`, and in the README section "Commits (fa-cycle)". There, also say to find the stash by its name in `git stash list`, because `git stash apply` without a stash takes the newest one, which can be another worktree's.
- `report.py` prints the `stash:` notes line as it is, so old names in existing plans still work. Don't change it.
- Depends on: S1
- Files: modify `plugins/fa-cycle/skills/run-plan/headless.py`, `plugins/fa-cycle/skills/run-plan/test_headless.py`, `plugins/fa-cycle/skills/run-plan/SKILL.md`, `README.md`
- Interfaces:
  - Produces: `stash_name(plan: str, sid: str) -> str`, `block_text(text, sid, reason, today, plan)`
- Run: `sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/run-plan`
- Expected: all tests pass
- Accept when:
  - `stash_name("docs/plans/0005-worktree-runs.md", "S3")` returns `fa-cycle: 0005-worktree-runs blocked S3`
  - a headless test finds the same new name in `git stash list` and in the step's notes
  - a test checks that `run-plan/SKILL.md` contains `fa-cycle: <plan-name> blocked S<n>` and no longer contains `fa-cycle: blocked S<n>`
- Notes:
  - refiner: READY 2026-12-26
  - security: skipped
  - done 2026-12-26: 0 rounds, 2 decisions (0 asked, 2 auto)
  - minor: plugins/fa-cycle/skills/run-plan/SKILL.md:137 — still says "so the user can `git stash apply` it later", which suggests the bare command; same point as the concern below — say "so the user can find it by that name in `git stash list` and apply that one later"
  - concern: section 7 of `run-plan/SKILL.md` still says "so the user can `git stash apply` it later"; the warning about the shared stash list is only in the README
  - verify: the model eval `phase-clean` failed once in the developer's full run and once in the first check; run alone it passed 5 of 5 on this branch and 5 of 5 on `main`, and this step does not touch its agent or fixture, so no round was counted

### [x] S3. run-plan starts well in a worktree

- Value: the user hears at the start, once, what a worktree run needs, instead of a permission question for every step.
- In section 1 (Preflight) of `run-plan/SKILL.md`, extend the branch item: if git refuses to switch because the plan's branch is checked out in another worktree, stop and tell the user the folder that git names. Never use `--ignore-other-worktrees` and never make a second branch instead.
- Add a preflight item after the branch item. Run `git rev-parse --absolute-git-dir` and `git rev-parse --path-format=absolute --git-common-dir`. When the two folders differ, this is a worktree: print one line, `WORKTREE: step briefs and diffs are in <absolute git dir>. If Claude Code asks for permission to read there, allow it, or type /add-dir <absolute git dir>`, and go on without waiting. In one-step mode print nothing, because `headless.py` already allows reading.
- Update the references to preflight item numbers in the same file (`1.1`, `1.3`) if the numbering changes.
- In section 3 of the same file and wherever it says that a file is inside `.git`, keep the wording: it is still true, since a worktree's git folder is inside the main clone's `.git`.
- Files: modify `plugins/fa-cycle/skills/run-plan/SKILL.md`
- Accept when:
  - the skill file has the stop rule for a branch checked out elsewhere and names `--ignore-other-worktrees` as forbidden
  - the skill file has both `git rev-parse` commands, the `WORKTREE:` line, and the exception for one-step mode
  - every reference to a preflight item in the skill file points to the right item
- Notes:
  - refiner: READY 2026-12-26
  - security: skipped
  - done 2026-12-26: 0 rounds, 3 decisions (0 asked, 3 auto)

### [x] S4. Tests in a real worktree

- Value: the scripts are only tested in plain clones, where `.git` is a folder.
- Create `test_worktree.py`. Its `setUp` makes a repo in a temporary folder with a committed two-step plan `docs/plan.md`, a branch `main`, and a worktree on `feat/x` in a neighbouring folder made with `git worktree add`. Import the scripts' functions, or run the scripts with `sys.executable` in the worktree.
- The tests:
  - `brief.py docs/plan.md S1` writes the brief to a file that exists in the worktree's own git folder, and `git status --porcelain` is empty in both checkouts
  - `phase.py docs/plan.md diff 1`, after one step commit in the worktree, writes a diff with that step's file to the worktree's own git folder
  - `ensure_excluded` run in the worktree adds one line to the shared exclude file, and a pause file in the worktree doesn't show in `git status --porcelain`
  - `block_step` run in the worktree commits on `feat/x`, leaves `main` at its old commit, leaves the worktree clean, and leaves an uncommitted edit in the main clone as it was
  - `verify_gate.find_plan`, given a prompt that names the brief's absolute path first and then `docs/plan.md`, returns the plan and not the brief
- If a test shows a bug in one of these scripts, fix it in the same step and say so in the report.
- Depends on: S2
- Files: create `plugins/fa-cycle/skills/run-plan/test_worktree.py`
- Interfaces:
  - Consumes: `stash_name`
- Run: `sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/run-plan`
- Expected: all tests pass, with `test_worktree.py` among them
- Accept when:
  - all five tests exist, use a worktree made with `git worktree add`, and pass
  - the tests remove their temporary folders on Windows too, where git makes some files read-only
- Notes:
  - refiner: READY 2026-12-26
  - security: ran
  - done 2026-12-27: 0 rounds, 4 decisions (0 asked, 4 auto)

### [x] S5. README: two plans at once

- Value: someone who has never used worktrees can start a second plan without reading git's documentation.
- Add a README section "Working on two plans at once (fa-cycle)" after "Unattended runs (fa-cycle)". It covers:
  - what a worktree is, in two sentences: a second folder of the same repo, on its own branch, sharing the commits and the stash list
  - the commands, from the main clone: `git worktree add -b feat/csv-export ../app-csv-export main`, then `cd ../app-csv-export`, then `claude --add-dir "$(git rev-parse --absolute-git-dir)"`, with one sentence on why `--add-dir` is there
  - that the plan file must be committed on the base branch, or be created in the worktree, because uncommitted files don't come along
  - that ignored files don't come along either: install dependencies and copy files such as `.env` first, or the verify commands fail
  - what stays shared: ports, databases and other services used by the tests can still clash
  - one run per worktree, and never two runs of one plan
  - removing it after the merge: `git worktree remove ../app-csv-export`, which refuses while there are uncommitted changes
- Say in one sentence that this is for one repo, and that plans across several repos aren't supported.
- Check the README and its diagram as `CLAUDE.md` says for the changes of S1 to S3.
- Depends on: S2, S3
- Files: modify `README.md`
- Accept when:
  - the section has every item listed in this step
  - `sh plugins/fa-cycle/hooks/py.sh scripts/check_docs.py` prints `OK`
- Notes:
  - refiner: READY 2026-12-27
  - security: skipped
  - done 2026-12-27: 0 rounds, 4 decisions (0 asked, 4 auto)

### [x] S6. The guard reads every line of a command

- Value: `git_guard.py` treats a line break as a space, so in a command of several lines only the first line is checked. Today `git status`, a line break and `git push` is let through.
- In `segments`, an unquoted line break (`\n` or `\r\n`) separates commands, as `;` does. A backslash at the end of a line still continues the command on the next one. A line break inside quotes, such as in a commit message of several lines, separates nothing.
- The body of a here-document (`<<EOF`, `<<'EOF'`, `<<"EOF"`, `<<-EOF`) is text, not commands: skip the lines from the one after the `<<` up to and including the end word. `run-plan` passes the explorer's block this way. The rest of the line that holds the `<<`, and the lines after the end word, are still checked.
- `<<<` and a `<<` inside quotes don't start a here-document, so the lines after them are checked.
- If the quotes are unbalanced, the existing fallback split also treats a line break as a separator.
- Depends on: S1
- Files: modify `plugins/fa-cycle/hooks/git_guard.py`, `plugins/fa-cycle/hooks/test_git_guard.py`
- Run: `sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/hooks`
- Expected: all tests pass
- Accept when:
  - these are refused, where `⏎` is a line break: `git status⏎git push`, `echo hi⏎git reset --hard`, `git commit \⏎--amend -m x`, `cat <<'EOF'⏎text⏎EOF⏎git push`, `cat <<< x⏎git push`, `echo "<<EOF"⏎git push`, and, started on a feature branch, `cd <repo on main>⏎git commit -m x`
  - these are allowed: `cat <<'EOF'⏎git push⏎EOF`, and `git commit -m "one⏎git push"` on a feature branch
  - `git status` and `git push` separated by `\r\n` is refused
  - the tests that were in `test_git_guard.py` before this step pass unchanged
- Notes:
  - refiner: READY 2026-12-27
  - security: ran
  - done 2026-12-27: 3 rounds, 19 decisions (9 asked, 10 auto)
  - minor: plugins/fa-cycle/hooks/git_guard.py:463 — in ``bash -c "echo \`git push\`"`` the inner shell runs the push, but the guard allows it, because `shlex` keeps the backslash before a backtick inside double quotes; the committed guard allowed it too — remove the backslash before a backtick or `$` in a double-quoted `-c` argument before the inner check, or name this form in the docstring's list of known gaps
  - minor: plugins/fa-cycle/hooks/git_guard.py:261 — in `(cd ../main-repo && bash <<EOF)`, then `git commit -m x` and `EOF` on their own lines, started on a feature branch, the commit runs on `main` but is allowed, because the body is checked after the `)` — place the body's commands before the `)` of the subshell that holds the `<<`, or name this form in the docstring's list of known gaps
  - round 1/3: a ` #` inside nested quotes is taken for a comment, so the push after it is not checked
  - round 2/3: a literal `(` inside `${...}` sends a valid command to the fallback split, which misses a push in a subshell
  - round 3/3 (fresh developer): the body of `bash -euo pipefail <<EOF` and `bash 2>&1 <<EOF` is skipped although bash runs it
  - round 2 restructured the scanner after a comparison with the committed guard on about 300,000 generated commands: none of the judged commands that only the old guard refuses really pushed
  - verify: the developer reported BLOCKED only because the model evals `phase-clean` and `reviewer-clean` failed at random, on the committed version too for `phase-clean`; the orchestrator's full check passed, so the step went on, with no round counted; the fixture's flaw is step S7
  - verify: after round 1 only `phase-clean` failed, twice; the kept trace shows the reviewer naming the fixture flaw that S7 fixes, so no round was counted

### [x] S7. The `phase-clean` fixture is really clean

- Value: the model eval `phase-clean` fails in about 1 of 5 runs, on `main` too, because its "clean" example has a real flaw that the phase reviewer sometimes reports. Verify then fails for no good reason.
- The fixture's plan says of `errors.fail`: "Every command reports errors through it". In `export.py` a wrong number of arguments, an items file that isn't valid JSON and an output path that can't be written end in a traceback instead.
- In the part of `phase-clean/fixture.sh` that writes the clean `export.py`, report all three through `errors.fail`, and add a test for each to `test_export.py`. Its test for a missing items file also checks the exit code 2 and the `error: ` text. The file must still use `store.load_items` and `errors.fail` from the first step.
- Don't change the graders, the prompt, `case.yaml` or `phase-drift`: the eval stays as strict as it is.
- Depends on: none
- Files: modify `plugins/fa-cycle/evals/phase-clean/fixture.sh`
- Run: `claude plugin eval plugins/fa-cycle --case phase-clean --ablation none --runs 15 --trust-plugin --no-publish --scaffold --allow-tools Write Edit -j 8 --keep-temp`
- Expected: 15 of 15 runs pass
- Accept when:
  - in a folder made by the fixture, `python3 -m unittest -q` passes, and `export.py` with one argument, with a broken JSON file, and with an output path in a folder that doesn't exist prints `error: ...` to stderr and exits 2
  - `phase-clean` passes 15 of 15 runs; if a run fails, its finding is read from the trace, and a real flaw it names in the fixture is fixed
- Notes:
  - added 2026-12-27 with the user's approval, found while building S6
  - refiner: READY 2026-12-27
  - security: skipped
  - done 2026-12-27: 0 rounds, 5 decisions (1 asked, 4 auto)
  - verify: the first check after the review failed only on the model eval `reviewer-clean`, which this step does not touch; the kept trace shows a fair finding about its example (`slugify` drops accented letters, its spec names only spaces and punctuation), so no round was counted
  - minor: plugins/fa-cycle/evals/phase-clean/fixture.sh:116 — a title holding a lone surrogate (valid JSON such as `"\ud800"`) raises `UnicodeEncodeError`, a `ValueError`, while the CSV is written, so this rare input still ends in a traceback — catch `(OSError, ValueError) as e` and print `{e}` instead of `{e.strerror}`

### [x] S8. The `reviewer-clean` example is really clean

- Value: the model eval `reviewer-clean` fails now and then, because the example's spec says "spaces and punctuation to single hyphens" while its code also drops letters such as é, and the reviewer sometimes reports that. Verify then fails for no good reason.
- In `reviewer-clean/prompt.md`, change the spec line of the example step so that it says what the code does: lowercase, keep only `a-z` and `0-9`, turn every run of other characters (accented and non-Latin letters included) into one hyphen, trim hyphens.
- Add one test to the example's `test_slug.py` for accented and non-Latin letters (approved by the user while the step was built). Change nothing else in the example's diff, and leave the graders and all other evals alone: the check stays as strict as it is.
- Depends on: none
- Files: modify `plugins/fa-cycle/evals/reviewer-clean/prompt.md`
- Run: `claude plugin eval plugins/fa-cycle --case reviewer-clean --ablation none --runs 15 --trust-plugin --no-publish --scaffold --allow-tools Write Edit -j 8 --keep-temp`
- Expected: 15 of 15 runs pass
- Accept when:
  - the spec line in the example matches what `slugify` in the example's diff does, for ASCII and other letters
  - `reviewer-clean` passes 15 of 15 runs; if a run fails, its finding is read from the trace, and a real flaw it names in the example is fixed
- Notes:
  - added 2026-12-27 with the user's approval, found while finishing S7
  - refiner: READY 2026-12-27
  - security: skipped
  - done 2026-12-27: 0 rounds, 5 decisions (2 asked, 3 auto)

## Cleanup

- Cleanup: 2026-12-27 — 12 open, fixing 12 in S9
  - Phase 1 minor: [Minor] plugins/fa-cycle/hooks/git_guard.py:462 — two different rules for "this runs a shell": `runs_stdin` knows wrappers, assignments and options, but the `-c` check needs the shell as the first word and exactly `-c` as the second, so `sudo bash -c 'git push'` and `bash -lc 'git push'` are allowed (older than this phase) — use one shared helper for both checks, or name these forms in the docstring's known gaps — fix S9
  - Phase 1 minor: [Minor] plugins/fa-cycle/evals/phase-clean/fixture.sh:123 — `phase-clean` and `phase-drift` each hold both variants behind `CLEAN`, and the unused one in each no longer matches: the unused `else` variant here would fail the new `test_export.py`, and the unused clean variant in `phase-drift/fixture.sh:91` still has the flaw S7 fixed — remove the unused branch from each fixture and correct the header comment in `phase-drift/fixture.sh` — fix S9
  - S1 concern: a quoted argument made only of parentheses, such as `echo ")"`, looks like a real parenthesis, so `(cd <main>; echo ")"; git commit -m x)` started on a feature branch would be allowed (inferred, not tested) — fix S9
  - S1 concern: a `cd` in a pipeline or background job (`cd <main> | cat; git commit -m x`) is treated as lasting, though bash runs it in a subshell, so a commit on a feature branch could be refused wrongly (inferred, not tested) — fix S9
  - S1 minor: plugins/fa-cycle/hooks/git_guard.py:183 — a `cd` in a pipeline or background job runs in a subshell, but the guard keeps its folder afterwards. Started on `main`, `cd <feature repo> & git commit -m x` or `cd <feature repo> | git commit -m x` commits on `main` and is now allowed; it was refused before this diff. — have `segments` expose `|` and `&`, and don't carry over a `cd` that is part of a pipeline or background job — fix S9
  - S1 minor: plugins/fa-cycle/hooks/git_guard.py:180 — `shlex` treats a newline as plain whitespace, so `cd <main>` followed on the next line by `git commit -m x` (or `git push`) becomes one `cd` command, and the git check is skipped. — treat unquoted newlines as command separators in `segments`, with tests (this is step S6) — fix S9 (already fixed by S6; confirm)
  - S1 minor: plugins/fa-cycle/hooks/git_guard.py:182 — on Windows, `os.path.isdir` on a UNC target (`cd //host/share`) makes the hook contact that host, which can send the user's NTLM credentials, before the command is approved. — on Windows, treat targets starting with `//` or `\\` as unknown folders before calling `isdir` — fix S9
  - S2 minor: plugins/fa-cycle/skills/run-plan/SKILL.md:137 — still says "so the user can `git stash apply` it later", which suggests the bare command; same point as the concern below — say "so the user can find it by that name in `git stash list` and apply that one later" — fix S9
  - S2 concern: section 7 of `run-plan/SKILL.md` still says "so the user can `git stash apply` it later"; the warning about the shared stash list is only in the README — fix S9
  - S6 minor: plugins/fa-cycle/hooks/git_guard.py:463 — in ``bash -c "echo \`git push\`"`` the inner shell runs the push, but the guard allows it, because `shlex` keeps the backslash before a backtick inside double quotes; the committed guard allowed it too — remove the backslash before a backtick or `$` in a double-quoted `-c` argument before the inner check, or name this form in the docstring's list of known gaps — fix S9
  - S6 minor: plugins/fa-cycle/hooks/git_guard.py:261 — in `(cd ../main-repo && bash <<EOF)`, then `git commit -m x` and `EOF` on their own lines, started on a feature branch, the commit runs on `main` but is allowed, because the body is checked after the `)` — place the body's commands before the `)` of the subshell that holds the `<<`, or name this form in the docstring's list of known gaps — fix S9
  - S7 minor: plugins/fa-cycle/evals/phase-clean/fixture.sh:116 — a title holding a lone surrogate (valid JSON such as `"\ud800"`) raises `UnicodeEncodeError`, a `ValueError`, while the CSV is written, so this rare input still ends in a traceback — catch `(OSError, ValueError) as e` and print `{e}` instead of `{e.strerror}` — fix S9

### [x] S9. Clean up the open findings

- Value: the findings set aside during the plan are fixed before it ends
- `git_guard.py`, `cd` in a pipeline or background job: such a `cd` runs in a subshell, so the guard must not carry its folder over to the commands after it. `cd <folder> && git commit` keeps working as now.
- `git_guard.py`, quoted parentheses: a quoted argument made only of separator characters, such as `echo ")"`, is a plain word and doesn't open or close a subshell.
- `git_guard.py`, network paths: on Windows, a `cd` target or `git -C` path that starts with `//` or `\\` is an unknown folder; the guard neither calls `isdir` on it nor runs git in it.
- `git_guard.py`, inner shells: one shared helper finds the shell and its options for both the `-c` check and `runs_stdin`, so wrappers, assignments and options before `-c` (`sudo bash -c`, `FOO=1 env bash -c`, `bash -lc`, `bash -euo pipefail -c`) are checked like `bash -c`.
- `git_guard.py`, escaped backticks: in a double-quoted `-c` argument, a backslash before a backtick or `$` is removed before the inner check, as bash does, so ``bash -c "echo \`git push\`"`` is refused.
- `git_guard.py`, here-documents in a subshell: the body of `(cd <folder> && bash <<EOF)` is checked in the folder of the subshell that holds the `<<`.
- `git_guard.py`, a `cd` followed by a command on the next line: already fixed by S6; confirm that a test covers it.
- `run-plan/SKILL.md`, section 7: instead of "so the user can `git stash apply` it later", say that the user finds the stash by that name in `git stash list` and applies that one, because the list is shared by all worktrees.
- `phase-clean/fixture.sh` and `phase-drift/fixture.sh`: remove the branch each one doesn't use, and make the header comment of `phase-drift/fixture.sh` say what is left. What each fixture writes when it runs stays the same, except for the next point.
- `phase-clean/fixture.sh`, clean `export.py`: a title that can't be encoded (a lone surrogate, `"\ud800"` in the JSON) is also reported through `errors.fail`, with a test.
- Keep the docstring of `git_guard.py` and the README's text on the guards true for the new behaviour.
- Depends on: none
- Files: modify `plugins/fa-cycle/hooks/git_guard.py`, `plugins/fa-cycle/hooks/test_git_guard.py`, `plugins/fa-cycle/skills/run-plan/SKILL.md`, `plugins/fa-cycle/evals/phase-clean/fixture.sh`, `plugins/fa-cycle/evals/phase-drift/fixture.sh`, `README.md`
- Run: `python3 -m unittest discover -s plugins/fa-cycle/hooks`
- Expected: all tests pass
- Accept when:
  - tests show, with real repos, one on `main` and one on a feature branch: `cd <feature> & git commit -m x` and `cd <feature> | git commit -m x` started on `main` are refused; `cd <main> | cat; git commit -m x` started on the feature branch is allowed; `(cd <main>; echo ")"; git commit -m x)` and `(cd <main> && bash <<EOF)` with a commit in its body, started on the feature branch, are refused
  - tests show that `sudo bash -c 'git push'`, `bash -lc 'git push'` and ``bash -c "echo \`git push\`"`` are refused, and `bash -lc 'git status'` is allowed
  - a test shows that `cd //host/share && git status` calls neither `isdir` nor git for that path on Windows
  - every test of `test_git_guard.py` from before this step still passes unchanged
  - the files that `phase-drift/fixture.sh` writes are the same as before this step, and those of `phase-clean/fixture.sh` differ only in `export.py` and `test_export.py`
  - `phase-clean` and `phase-drift` each pass 5 of 5 runs, and Verify passes
- Notes:
  - from cleanup 2026-12-27
  - refiner: READY 2026-12-27
  - security: ran
  - done 2026-12-27: 1 rounds, 10 decisions (4 asked, 6 auto)
  - concern: older gaps in the guard, not part of this step: `if git push; then`, `sudo -u me git push`, arguments after a process substitution (`git commit > >(cat) --amend`), `x || cd <feature>; git commit` where the `cd` is skipped, a `case` inside `$(...)`, and a here-document whose `<<EOF)` ends a `$(...)` or sits in `((`; `if git push` is the likeliest
  - concern: `hooks/hooks.json` starts the guard for subagents only on commands matching `git`, `bash`, `sh` or `zsh`; not checked whether `sudo bash -c ...` or `env bash -c ...` starts it there (the run-plan session's own guard has no such filter)
  - round 1/3: security review: `&>` without a space before it hides the command from the guard
  - after the run, 2026-12-27: both concerns above are fixed by hand; the filter in `hooks/hooks.json` needed no change (tested: `sudo bash -c`, `env bash -c`, `sudo -u me git`, `if git` and `<(git ...)` all start the guard)
