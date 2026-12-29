---
name: run-plan
description: Run a whole fa-cycle plan, step by step, resuming where it stopped, each step through the develop → verify → review → fix → commit loop, using the fa-cycle:plan-refiner, fa-cycle:explorer, fa-cycle:developer and fa-cycle:reviewer agents, plus fa-cycle:security-reviewer on risky diffs and fa-cycle:phase-reviewer when a phase is finished, then a cleanup of the findings set aside along the way, and ends with the fa-cycle:run-report report. Use when the user runs /fa-cycle:run-plan <plan.md> or asks to run, execute or continue an fa plan.
argument-hint: <path/to/plan.md> [--one-step]
hooks:
  PreToolUse:
    - matcher: "Bash"
      hooks:
        - type: command
          command: 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh" --fail-closed "${CLAUDE_PLUGIN_ROOT}/hooks/git_guard.py"'
          timeout: 30
---

# run-plan

You are the orchestrator. You run the plan's ready steps one after another, until none is ready or the user stops you; a rerun continues from where the last run stopped. You run in the main session because subagents cannot spawn subagents or ask the user questions. Keep your own context small: pass paths and short blocks around, not whole files. The plan file is the run's state. Read the `fa-cycle:plan-format` skill if you are unsure of the format.

Plan: `$ARGUMENTS`. If it ends with `--one-step`, take that word off: the rest is the plan path, and this run is in one-step mode (see below). If the plan path is empty, ask the user for it (in one-step mode, write that question to the pause file).

**One-step mode (S20).** `headless.py` in this skill's folder runs the plan with nobody watching: it starts a fresh `claude -p "/fa-cycle:run-plan <plan> --one-step"` session for each step, and stops when you pause. In one-step mode:

- **Never use AskUserQuestion.** Every point below where you would ask the user (preflight that fails or asks in 1, the long wait in 2.1, a step blocked before in 2.3, a refiner `SPLIT` in 2.5, C1 and C3 decisions and concerns that the spec may be wrong in 3, an unresolved `NEEDS_CONTEXT` in 3, decisions caught after the fact (K12) in 3, 4, 5 and 6, disputes that decision-policy says to ask, the proposed phase-review steps in 10.4, and the cleanup's question in 11.2) instead writes the question to the pause file and stops. None of them takes a default, not even the recommendation. Write all the questions you have at that point, then stop: leave the step `[~]` with its uncommitted work, add a notes line `paused <date>: <question IDs> in <pause file>`, write the final report (9) with `STOPPED: paused`, and end the session.
- **Pause file.** `<plan-name>.pause.md` next to the plan (the plan's file name with `.md` replaced by `.pause.md`). It is never committed, stashed or counted as a change: before writing it, check that `/<its path from the repo top>` is a line of the file `git rev-parse --git-path info/exclude` names, and append it with Bash if not (`headless.py` adds it too). Because of that, preflight's `git status` in 1.4, the stray-files rule in 4, `git add -A` and `git stash push -u` in 7 never see it. One `## Q<k>. <step or "preflight">: <short title>` section per question, with these bullets: `- Step: S<n>` (or `none`), `- Class: C1 | C3 | late | split | needs-context | preflight | blocked-before | dispute | phase-review | cleanup`, `- Question: <one sentence>`, `- Context: <what the user needs to decide, a few lines>`, `- Options:` with `  - A: <option> — <trade-off>` sub-bullets, `- Recommendation: <letter> — <why>`, and an empty `- Answer:` line last. The user writes the answer after `- Answer:` (a letter, or free text).
- **Rerun with answers.** Right after preflight 1.1, look for the pause file. If any `- Answer:` line is empty, stop at once with `STOPPED: paused` (no step, no report changes). If every question has an answer: log each in the decisions file as the user's answer (see Decisions), then carry it out at the point where it was asked, as if the user had answered there: resume the paused `[~]` step as in 2.1 (the previous session's developer is gone, so start a fresh developer with the brief, the diff and the notes, plus the answer; keep its `paused <date>: …` notes line as it is and add a `resumed <date>: <question IDs> answered` line under it, since notes are only added to), apply or reject a split, approve or undo a late decision, add the approved phase-review steps or cleanup step, and so on. Then delete the pause file and go on with the step.
- **One step only.** Do at most one step (2–8), one phase review (10) or the cleanup (11), then go to 9 and stop, instead of going back to 2. Skip the plugin reload stop in 7: the next step runs in a fresh session anyway.
- `headless.py` caps sessions per step at 2 and marks the step `[!]` itself; the 3 fix rounds (6) stay with you.

**Models.** Each agent's file names its model, by the kind of work: `plan-refiner` and `explorer` (reading and checking) run on sonnet; `developer`, `reviewer`, `security-reviewer` and `phase-reviewer` (writing and judging code) run on opus. Don't pass a `model` to override them.

**Python.** The scripts below run with `python3`. If it is not found (a python.org install on Windows has only `python`), use `python` for every script in this run.

**Guards (S12).** Two hooks back up the rules below with code, so don't try to work around them:
- This skill's `PreToolUse` hook refuses your own Bash calls that push, force or throw away work (`reset --hard`, `clean -f`, `checkout -- <path>`, `restore`, `branch -D`, `rebase`, `stash drop`, `commit --amend`), and any commit or merge on `main` or `master`. The plugin's `hooks.json` applies the same check to Bash calls inside `fa-cycle` subagents. A refused call is a bug in the run: stop and tell the user. Once run-plan has started in a session, its guard stays on until the session ends or is `/clear`ed.
- The plugin's `SubagentStop` hook runs the verify check (see 4) when `fa-cycle:developer` reports DONE, and sends it back once with the output if it fails. That doesn't replace your own Verify run in 4 (K4).

## 1. Preflight

1. Read the plan header. Run `python3 "<this skill's base directory>/verify.py" <plan file> show` from the repo root: it prints where the verify commands come from, the project's `.claude/skills/verify/SKILL.md` or else the plan's `Verify:` line. If it prints `VERIFY: none`, stop and tell the user to add one (template: `templates/verify/SKILL.md` in this plugin, two levels above this skill's base directory).
2. Branch (K9). Run `git branch --show-current`. If it is `main` or `master`, switch to the plan's `Branch:` value (creating it if needed), or else create `feat/<plan-file-name>`. If you are on some other branch that differs from the plan's `Branch:` line, ask the user which to use. If git refuses to switch because the branch is checked out in another worktree (`already used by worktree at '<folder>'`, or `already checked out at '<folder>'` in older git), stop and tell the user the folder git names: the plan has to run there, or that worktree has to leave the branch first. Never use `--ignore-other-worktrees`, and never make a second branch instead. Never work on `main` or `master`.
3. Worktree. Run `git rev-parse --absolute-git-dir` and `git rev-parse --path-format=absolute --git-common-dir`. If they print different folders, this is a git worktree: print one line, `WORKTREE: step briefs and diffs are in <absolute git dir>. If Claude Code asks for permission to read there, allow it, or type /add-dir <absolute git dir>`, and go on without waiting (in one-step mode, print nothing: `headless.py` already allows reading there).
4. Run `git status --porcelain`. If a step is marked `[~]`, uncommitted changes are expected: they are that step's partial work (see 2). Otherwise, if there are uncommitted changes outside the plan and decisions files, stop and ask the user what to do. Don't stash or discard them yourself.
5. Note the run's start time (`date +%s`) and start commit (`git rev-parse HEAD`); the run report (9) needs both.

## 2. Pick the step

Re-read the plan's markers each time you come here; the plan file is the only state.

0. **Phase review first.** Unless a step is marked `[~]` (resume it first, as in 2.1), run `python3 "<this skill's base directory>/phase.py" <plan file> status` from the repo root. If its last line is `REVIEW: <n>`, phase <n> is finished and not yet reviewed: do the phase review (see 10) before picking a step, then come back here.

1. **Resume (K6, K8).** If a step is marked `[~]`, a run stopped in the middle of it. Take that step. Esc does not stop a subagent, so the last developer may still be writing. Never start a second developer while the first is live. Look in the step's notes for an `in flight: <id>` or `last developer: <id>` line (see 3), then run ListAgents. It lists this session's subagents only while they run; a finished one is not listed but can still be resumed by its ID.
   - **Listed as running:** don't touch the files. Wait for its completion notification. If none comes within 10 minutes, check ListAgents again; after 3 such waits, ask the user whether to keep waiting or stop it (TaskStop) and start fresh. When it finishes, use its final block as in 3.
   - **Not listed:** resume it with SendMessage to the ID: "The run stopped before your result was read. Check the files are as you left them and repeat your final block." Write a new in-flight line and use that block as in 3.
   - **No ID line, or the send fails** (another session, or the agent is gone): start a **fresh** developer and give it the brief (see 3), the step ID, the current `git diff` (after `git add -N .`), and the step's notes, with: "A previous run stopped during this step. Continue the partial work or redo it, and say which you chose in ASSUMPTIONS."

   Then go on as in 3, with rounds counted from 1.
2. Otherwise pick the first **ready** step (K13): marker `[ ]`, and every dependency `[x]` (see plan-format, Readiness). A step that depends, directly or through other steps, on a `[!]` step is never ready: skip it and remember it as skipped, with the blocked step as the reason.
3. **Blocked before.** A ready step whose notes already hold 2 or more `blocked` lines (the user put it back to `[ ]` after earlier blocks) is not run again on its own: ask the user whether to run it once more or leave it `[!]`. Don't count it as ready until they answer.
4. If no step is ready, run `python3 "<this skill's base directory>/cleanup.py" <plan file> status` from the repo root. If its last line is `CLEANUP: due`, do the cleanup (see 11), then come back here. Otherwise go to 9 (O6).
5. **Refine.** For a step picked in 2.2 (not a resume), first run `python3 "<this skill's base directory>/light.py" <plan file> S<n> start`. On `PATH: light`, add `light: on <date>` to the notes and skip the refiner. Otherwise remove any old `light: on` line and call `fa-cycle:plan-refiner` with the plan path and step ID, unless the step's notes already have a `refiner: READY`, `refiner: split approved` or `refiner: user kept as is` line. A `refiner: UNCLEAR` line doesn't count: the user has since changed the step to unblock it, so refine it again. Handle its verdict:
   - `READY` → add `refiner: READY <date>` to the notes and go on.
   - `UNCLEAR` (K13) → mark the step `[!]` and add the refiner's questions to its notes, one per line. Go to 7 (blocked) with the reason `unclear`. No code was written, so leave out the stash line and the `git stash`. The user unblocks it by answering the questions in the step's text and setting it back to `[ ]`.
   - `SPLIT` → the split changes the plan, so ask the user with AskUserQuestion. Show the refiner's reasons and its proposed steps (titles and `Accept when:` lines), with the options: apply the split, run the step as it is, or block it.
     - **Apply**: replace the step in the plan with the proposed steps, in place. Check the new IDs are unused. Any other step whose `Depends on:` names the old ID now names the last new piece instead. Add `refiner: split approved <date>` to the notes of every piece, so they aren't refined again. Go back to 2.
     - **As it is**: add `refiner: user kept as is <date>` and go on.
     - **Block**: as UNCLEAR, with the refiner's reasons in place of questions.

   Log the answer in the decisions file (see Decisions), under `## S<n> — <short decision>` with the old step's ID and `Source: refiner split`. Never apply a split without the user.

Replace the step's marker with `[~]`, set the plan's `Status:` to `In progress`, and note the step's start time.

## 3. Develop

**Brief.** The developer gets a brief instead of the whole plan. Run `python3 "<this skill's base directory>/brief.py" <plan file> S<n>`; it writes the plan header, the step and the interfaces of the steps it depends on to a file inside `.git` and prints `BRIEF: <path>`. Then call `fa-cycle:explorer` (foreground) with the brief path and the repo root, and put its block into the brief with the same script, the block unchanged on stdin: `python3 "<this skill's base directory>/brief.py" <plan file> S<n> --context - <<'EOF'` … `EOF`. Don't edit the brief with Edit or Write: Claude Code refuses edits inside `.git`. If the explorer fails, pipe in nothing; the script then writes `(no explorer context)`. Go on either way. For a step with `light: on`, skip the explorer and pipe in nothing. Make the brief once per step: a fresh developer later in the same step (2.1, a failed resume, round 3) gets the same brief. Exception: if the notes say `light: left`, first make a new one, with both commands and the explorer.

Call the `fa-cycle:developer` agent (foreground) with: the brief path, the plan path, the step ID, and the repo root. Remember its agent ID: every fix round **resumes** this same agent with SendMessage to that ID, so it keeps its context (K8). If resuming fails, start a fresh developer instead and give it the brief, the step ID, the current `git diff`, the findings or verify output, and the step's notes.

**In-flight line.** As soon as you have a developer's agent ID (a new call, a fresh replacement, or a resume), write `in flight: <id> since <time>` into the step's notes, replacing any older in-flight line, and save the plan. When the developer's final block arrives, change it to `last developer: <id>`. A rerun relies on this line (see 2); remove it when the step is finished (7).

Handle its final block:
- `STATUS: DONE` → classify every `ASSUMPTIONS:` item with `fa-cycle:decision-policy`. Log C2 items as `auto`. Handle C1 and C3 items as decisions caught after the fact (see Decisions below). Then go to 4.
- `STATUS: DECISION_NEEDED` → classify it with the `fa-cycle:decision-policy` skill. C1 or C3: ask the user with AskUserQuestion. C2: take the developer's recommendation. Log it in the decisions file either way, resume the same developer with the answer, and handle its next block the same way.
- `STATUS: DONE_WITH_CONCERNS` → as `DONE`, and also handle each `CONCERNS:` item with `fa-cycle:decision-policy`: a concern that the spec may be wrong is asked; any other goes in the step's notes as one `concern: <text>` line each, which the run report lists. Never pass concerns to the reviewer (K7).
- `STATUS: NEEDS_CONTEXT` → look for MISSING yourself (read the files at WHERE, or the repo). If you find it, resume the same developer with it. If not, ask the user, then resume with the answer. This doesn't count as a round. A second `NEEDS_CONTEXT` for the same thing → treat as `BLOCKED`.
- `STATUS: BLOCKED` → mark the step `[!]`, put REASON and NEEDS in its notes, and go to 7.

## 4. Verify (K4)

Run the verify check yourself, from the repo root: `python3 "<this skill's base directory>/verify.py" <plan file> check`. It runs the project's Test and Lint commands (or the plan's `Verify:` line when the project has no verify skill) and prints the tail of any failure. Never trust the developer's claim that tests pass. If it fails, resume the same developer with that output and "Verify failed; fix it". That counts as one round (see 6). When it passes, run the **tripwires** from the repo root: `python3 "<this skill's base directory>/tripwires.py" <plan file>`. Each `TRIPWIRE:` line is a C1 decision caught after the fact, unless `<plan-name>.decisions.md` already approves that change for this step. Handle them (see Decisions below), then go to 5. This check is a script, not a judgement (K10): never skip it.

**Stray files.** Running Verify can leave build or cache output (`__pycache__`, `*.pyc`, `.pytest_cache`, `coverage` files, `node_modules/.cache` and the like). Before review, run `git status --porcelain` and look at the untracked files the developer did not list in FILES. Delete the ones that are clearly build or cache output. Treat any other unlisted file as a decision caught after the fact (see Decisions below). Never let such files reach the `git add -A` in 7.

**Light path.** For a step with `light: on`, then run `python3 "<this skill's base directory>/light.py" <plan file> S<n> diff`. On `LIGHT: leave` or an error, the step leaves the light path before review: call `fa-cycle:plan-refiner`, then replace the note with `light: left <date>: <rules>` and add `refiner: <verdict> <date>`. The code exists, so don't block or split as in 2.5: `READY` and `SPLIT` go on, and each `UNCLEAR` question is a decision caught after the fact, about what the code does now.

## 5. Review

**Snapshot.** Each review records the tree it saw, so a fix round can show the reviewer only what changed since. Take a snapshot with a throwaway index, which leaves the real index alone:

```
idx="$(git rev-parse --git-path fa-review-index)"; GIT_INDEX_FILE="$idx" git read-tree --empty && GIT_INDEX_FILE="$idx" git add -A && GIT_INDEX_FILE="$idx" git write-tree
```

It prints a tree ID. The throwaway index stays in `.git`; don't delete it, the next snapshot empties it first. Write `reviewed: <tree>` into the step's notes after each review, replacing any older one.

**Full review** (the step's first review; a rerun that no longer has the open findings; or after round 3's fresh developer, who may have redone the approach): `git add -N .` (so new files show up), then `git diff -- . ':!<plan file>' ':!<decisions file>'`. Call `fa-cycle:reviewer` with the plan path, the step ID, the plan header and step text, and the diff inline.

**Re-review** (every other review after a fix round): take a new snapshot and diff the two trees, `git diff <reviewed tree> <new tree> -- . ':!<plan file>' ':!<decisions file>'`. Call `fa-cycle:reviewer` with the plan header and step text, `Open findings:` (the Critical and Important findings you sent the developer, verbatim), and that fix diff. The reviewer marks each open finding ADDRESSED or NOT ADDRESSED and reviews only the fix diff.

Never pass the developer's reasoning or report (K7).

**Security review (S14).** Some steps also get `fa-cycle:security-reviewer`, which uses the same input and output block as the reviewer. Whether it runs is decided by a script, not by you (K10):

- **Full review:** after `git add -N .`, run `python3 "<this skill's base directory>/security_scope.py" <plan file>` from the repo root. Exit 0 (`SECURITY: skip`) → no security review; add `security: skipped` to the step's notes. Exit 1 → call `fa-cycle:security-reviewer` with the same input as the reviewer plus `Why you were called:` and the `SECURITY:` lines, and add `security: ran` to the notes. Call both reviewers in the same message, so they run side by side.
- **Re-review:** call the security reviewer again if it has open findings, or if `security_scope.py <plan file> <reviewed tree> <new tree>` flags the fix diff (then with `Open findings: none`, and the notes line becomes `security: ran`). Each reviewer gets back only its own open findings.

Treat the two results as one review: the verdict is `FIX` if either says `FIX`. Send the developer both lists, under `Review findings:` and `Security findings:`, so you know which reviewer re-checks each in the next round.

- `VERDICT: PASS` → go to 7 as done. Put any Minor findings in the step's notes, one `minor: <finding>` line each: they are deferred, not fixed, and the run report lists them.
- `VERDICT: FIX` → if a finding says a costly decision went unreported, treat it as a C1 decision caught after the fact (see Decisions below) instead of sending it to the developer. Resume the same developer with the remaining Critical and Important findings verbatim; Minor findings are passed as optional. Go to 6.

Pass the findings on as the reviewers wrote them. Don't drop, merge or re-grade any yourself, even when both reviewers report the same problem: severity is the reviewer's call (see `fa-cycle:review-rubric`), and only a dispute can drop a finding.

If the developer answers a finding with `DISPUTES:`, that dispute is a decision (K15): classify it with `fa-cycle:decision-policy`, with the finding, the developer's reason and both options. If the outcome sides with the developer, drop that finding.

## Decisions

Follow the `fa-cycle:decision-policy` skill. Log every decision in `<plan-name>.decisions.md` next to the plan. For a decision caught after the fact (K12): ask the user. Approved → log it and continue. Rejected → resume the same developer with "Undo this: <decision>. Use <alternative> instead." and go back to 4; that counts as a round.

## 6. Rounds (K5)

A round is one resume of the developer after a failed verify, a FIX verdict, or a failed polish (see 7). Before each round, add a line `round <R>/3: <reason in a few words>` to the step's notes and save the plan, so the rounds can be checked afterwards. After the fix, go back to 4.

Rounds 1 and 2 resume the same developer. For **round 3**, start a **fresh** developer instead (the stuck one may be anchored on a wrong approach): give it the brief, the step ID, the current `git diff` (after `git add -N .`), the latest findings or verify output, and the step's notes, with "Two fix rounds did not pass. Take a fresh look; you may redo the approach." Update the in-flight line to its ID. A step with `light: on` first leaves the light path as in 4, with `round 3` as the rule; give the new developer the answers to any refiner questions.

After **3 rounds** that still fail, mark the step `[!]`, put the latest findings or verify output in its notes, and go to 7.

## 7. Finish the step

- Done or blocked: first remove the step's `in flight:`, `last developer:` and `reviewed:` lines.
- Done: first **polish** (O5, K10). Run `python3 "<this skill's base directory>/verify.py" <plan file> fix`, which runs the project's Format commands on the step's files, then the `check` command again. If either fails, that's a round (see 6): resume the developer with the output and "Formatting or lint failed after review; fix it", then go back to 4. `fix` keeps the plan and decisions files as they were and reverts files outside the step that the formatter touched; copy its `KEPT:` and `REVERTED` lines, if any, into the step's notes. Apply the stray-files rule (see 4) again. When both pass, mark the step `[x]` and add a notes line: date, rounds used, and the number of decisions (asked and auto). If every step of the plan is now `[x]`, also set the plan's `Status:` to `Done` here, so the step's commit carries it and the run doesn't end with that line uncommitted (9 would set it after the last commit). Then commit everything as the step's one commit, plan and decisions file included, in the `fa-cycle:commit-conventions` format: subject `<type>(<scope>): <step title> (S<n>)`, then the `Rounds:`, `Decisions:` and `Security:` trailers. Write the message to the file `git rev-parse --git-path fa-cycle-commit-msg` names (inside `.git`, so it is never committed) and check it: `python3 "<this skill's base directory>/commits.py" message <file> --step S<n>`. Fix the message until it prints `COMMIT: ok`, then `git add -A` and `git commit -F <file>`.
- Blocked: add a notes line `blocked <date>: <reason in a few words>`. Also add `stash: "fa-cycle: <plan-name> blocked S<n>"` to the notes, so the user can later find the stash by that name in `git stash list` and apply that one (all worktrees of a repo share the list, so the newest stash may be another run's). Don't commit the step's code. Commit only the plan and decisions files with the `[!]` marker and notes. Write the subject `chore(plan): block S<n>`, alone, with no body or trailers, to the file `git rev-parse --git-path fa-cycle-commit-msg` names and check it: `python3 "<this skill's base directory>/commits.py" message <file> --blocked S<n>`. Fix the message until it prints `COMMIT: ok`, then `git add -- <plan file> <decisions file>` (a decisions file created in this step is not tracked yet, and `git commit -- <path>` refuses an untracked path) and `git commit -F <file> -- <plan file> <decisions file>`; in both commands, leave out the decisions file if it doesn't exist. Then put the step's code aside under that name so the next step starts clean: `git stash push -u -m "fa-cycle: <plan-name> blocked S<n>"`. Preflight made sure every uncommitted change is this step's own. Don't amend the commit afterwards: the stash would then sit on a commit that is no longer on the branch.

Never push and never open a PR (K11).

**Plugin reload.** If the commit changed files of the plugin you are running from (the folder two levels above this skill's base directory), the agents and skills in this session are out of date. Stop the run and tell the user: "Run `/reload-plugins`, then run `/fa-cycle:run-plan <plan>` again to continue." You cannot run that command yourself. Write the final report (9) before stopping.

## 8. Step report

Print a one-line progress note: step, result, rounds, decisions, time taken, and tokens if the Agent tool results reported them (keep the tokens for the line after the report, see 9). Everything else the report needs is already in the plan, the decisions file and the commit. Then go back to 2.

## 9. Final report (O7, S19)

When no step is ready, or the run stops for any reason, first set the plan's `Status:` to `Done` if every step is `[x]` (it is part of the report). Then make the run report with the `fa-cycle:run-report` skill's script, from the repo root, with the start commit and time from preflight:

```
python3 "<this skill's base directory>/../run-report/report.py" <plan file> --since <start commit> --started <start time>
```

Reply with the report as it prints it, unchanged: steps done with commits, review rounds, decisions made automatically, questions asked, blocked and skipped steps, deferred Minor findings, concerns, phase reviews, the commit check and what comes next. It reads only the plan, the decisions file and git, so it is right even when this session lost track. After it, add one line for anything the script can't know: why the run stopped (`STOPPED: <reason>`, e.g. rerun after `/reload-plugins`), and tokens per step if the Agent tool results reported them. If the report shows a bad commit, don't amend or rewrite it (see `fa-cycle:commit-conventions`): the user decides.

## 10. Phase review (S18)

A phase is reviewed once, as a whole, after its last step is finished: step reviews can't see how the steps fit together (duplicated helpers, conventions that differ between steps, seams that don't match). `phase.py status` decides when (see 2.0): a phase is finished when every step is `[x]`, `[!]`, or skipped because of a `[!]` step, and at least one is `[x]`.

1. Run `python3 "<this skill's base directory>/phase.py" <plan file> diff <n>`. It writes the phase's diff (from before its first step commit to its last, without the plan and decisions files) inside `.git` and prints `RANGE:`, `STEPS:`, `STAT:` and `DIFF:`. If it exits 2 (no commits), write the review line (step 5) with `skipped: no commits` and go back to 2.
2. Call `fa-cycle:phase-reviewer` (foreground) with the plan path, the phase number, and the `RANGE:`, `STEPS:` and `DIFF:` lines. Don't pass the diff inline, or any developer's report (K7).
3. `VERDICT: PASS`, or no proposed steps: nothing to add. Go to 5.
4. `VERDICT: FIX`: the findings become new steps only with the user's approval. Ask with AskUserQuestion (multiSelect), one option per proposed step: its title, the findings it fixes (severity and text) and its `Accept when:`. Mark the question's recommended answer as all of them. With more than 4 proposed steps, ask in several questions of up to 4. Log the answer in the decisions file (see Decisions), under `## Phase <n> — <short decision>` with `Source: phase review`. For each approved step, add a step at the end of the phase, after its last step and before the next `##` heading, in plan order:

   ```
   ### [ ] S<next free number>. <title>

   - Value: phase <n> review: <the findings it fixes, one line each>
   - <the fix, from the findings>
   - Depends on: none
   - Files: <paths>
   - Accept when: <criteria>
   - Notes:
     - from phase <n> review <date>
   ```

   Number new steps from the highest `S<n>` anywhere in the plan, plus one; never reuse an ID. They run next, in file order, through the normal loop (refiner, developer, reviews). If the plan's `Status:` is `Done` (7 set it with the last step), set it back to `In progress` in the same edit, so the review commit doesn't show `Done` above new `[ ]` steps.
5. Write the review line right under the phase heading, after any text there and before its first step, then the findings as sub-bullets (all of them, Minor and rejected ones included, each marked `added S<m>`, `rejected` or `minor`):

   ```
   - Phase review: <date> <RANGE> — <k> findings, added S<a>, S<b> | added none
     - <finding> — added S<m> | rejected | minor
   ```

   The line marks the phase reviewed: it is never reviewed again, even after its new steps are done (one fix wave only). Commit only the plan and decisions files: `git commit -m "docs(plan): phase <n> review" -- <plan file> <decisions file>` (leave out the decisions file if it doesn't exist). Then go back to 2.

## 11. Cleanup

A run sets small things aside instead of fixing them: Minor findings (`minor:` notes lines), developer concerns (`concern:` lines) and Minor phase-review findings. Left alone they pile up from plan to plan. So once, at the end of the plan, run-plan collects every one of them and the user decides on each: fix it now, in this branch, or drop it. The plan then ends with nothing open. `cleanup.py` decides when (see 2.4): no step is left to do or in progress, no phase review is due, there are open items, and the plan has no `- Cleanup:` line yet.

1. Take the `ITEM <k>:` lines `cleanup.py <plan file> status` printed.
2. Ask the user with AskUserQuestion (multiSelect), one option per item: where it is (step or phase), its kind and its text. Recommend fixing every `minor` item, and each `concern` that names something the code does wrong; a concern that only notes a risk or a test not run is better dropped, unless a fix is plain. With more than 4 items, ask in several questions of up to 4 (several calls if needed). Items left unchosen are dropped. Log the answer in the decisions file (see Decisions), under `## Cleanup — <short decision>` with `Source: cleanup`.
3. If any item was chosen, add one step to a `## Cleanup` section at the end of the plan (create it after everything else in the file):

   ```
   ### [ ] S<next free number>. Clean up the open findings

   - Value: the findings set aside during the plan are fixed before it ends
   - <one bullet per chosen item: where it is and the fix>
   - Depends on: none
   - Files: <the paths the items name>
   - Accept when: each listed finding is fixed or shown to be already fixed, and Verify passes
   - Notes:
     - from cleanup <date>
   ```

   Number it as in 10.4. If the plan's `Status:` is `Done`, set it back to `In progress` in the same edit. It runs next, through the normal loop (refiner, developer, reviews). Its own new Minor findings and concerns stay in its notes: the cleanup is done once.
4. Write the cleanup line right under the `## Cleanup` heading (create the section if step 3 didn't), before its step, then every item as a sub-bullet:

   ```
   - Cleanup: <date> — <k> open, fixing <j> in S<m> | fixing none
     - <where> <kind>: <text> — fix S<m> | dropped
   ```

   The line marks the cleanup done. Commit only the plan and decisions files: `git commit -m "docs(plan): cleanup" -- <plan file> <decisions file>`. Then go back to 2.
