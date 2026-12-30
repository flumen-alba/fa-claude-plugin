# 0009 — Light path for docs and small steps

- Date: 2026-12-29
- Status: Done
- Source: `docs/plans/0007-META-plan.md`, part 2
- Verify: from .claude/skills/verify
- Branch: `feat/light-path`
- Constraints: Python standard library only, 3.8 or later, Windows and macOS; a script decides who gets and who loses the light path, never the orchestrator's judgement
- Review focus:
  - a risky diff stays on the light path — `test_light.py` cases for a dependency, a costly path, a security path, a shell call and an unlisted file
  - normal steps lose their refiner or explorer — a `test_light.py` case where a step without the mark gets `PATH: full`
  - moving the path rules changes what they flag — the existing tripwire and security tests pass unedited

A step marked `Size: light` skips the refiner and the explorer. It keeps the developer, verify, tripwires, the security check, the full reviewer, fix rounds and phase review.
Left out: parts 3–5 of the roadmap, and any change to models, reviewers or the number of rounds.

## Assumptions (confirmed by the user, 2026-12-29)

- You chose to build this before the usage pause ends; the rest of the roadmap still waits.
- Skipping the refiner is low risk: `write-plan` already runs it on every step, light ones included.
- A flagged step can't undo its skipped stages, so "back to the full path" means: the refiner checks the step before review, and the explorer runs before any fresh developer.
- A file the step didn't list also ends the light path. This is an addition to the roadmap: it catches small steps that grew.
- On approval, this file becomes `docs/plans/0009-light-path.md` (0008 is taken) on a new branch from `origin/main`. Your two untracked plans stay uncommitted unless you say otherwise.

## Phase 1 — Light path

- Phase review: 2026-12-29 48b726ab86b7..06c90db84d6f — 1 findings, added none
  - [Minor] plugins/fa-cycle/skills/write-plan/SKILL.md:61 — a step that is still not READY after `write-plan`'s second pass keeps its `Size: light` mark, so it can reach the developer without another refiner check; remove the mark from such a step in section 5 — minor

### [x] S1. `light.py` decides the path

- Value: the safety of the light path rests on this script.
- In `tripwires.py`, move the per-file rules into `path_rule` and the scan into `hits`. In `security_scope.py`, move the per-file rules into `path_rule`. Output and exit codes stay the same, except for file names with spaces or non-ASCII characters (next bullet).
- Both scripts read whole file names from git (`-z`), so a file such as `src/é.py` or `my notes/a.py` is checked like any other, also when it is new; `light.py` uses all of their hits (user, 2026-12-29).
- `light.py <plan> S<n> start` prints `PATH: light` and exits 0, or prints one `PATH: full: <reason>` line per reason and exits 1. Reasons: no `- Size: light` bullet; no path in backticks under `Files:`; a listed path that a tripwire or security path rule flags; a `light: left` or `blocked` line in the step's notes.
- `light.py <plan> S<n> diff` checks the uncommitted changes. It prints `LIGHT: stay` and exits 0, or one `LIGHT: leave: <rule>: <path>` line per hit and exits 1. Hits: every tripwire hit, every security hit, and `unlisted-file` for a changed file that is neither under `Files:` nor in a folder listed there with a trailing `/`. The plan and its decisions file are ignored.
- Bad usage, an unknown step or an unreadable plan exits 2 with a message on stderr.
- Set the plugin version to `0.4.0`, do the docs check from `CLAUDE.md`, then update the README's `docs checked` line.
- Files: create `plugins/fa-cycle/skills/run-plan/light.py`, `plugins/fa-cycle/skills/run-plan/test_light.py`; modify `plugins/fa-cycle/skills/run-plan/tripwires.py`, `plugins/fa-cycle/skills/run-plan/security_scope.py`, `plugins/fa-cycle/.claude-plugin/plugin.json`, `README.md`
- Interfaces:
  - Produces: `start_reasons(plan_text, sid) -> list` of strings, empty when the step may be light
- Accept when:
  - `test_light.py` covers each `start` reason, each `diff` rule, a docs-only diff that stays, and each exit code
  - a light step whose diff adds a `subprocess` call prints `LIGHT: leave: sink:` with the file, and exits 1
  - `test_tripwires.py` and `test_security_scope.py` pass without edits
- Notes:
  - refiner: READY 2026-12-29
  - round 1/3: user decision, fix file names with spaces or non-ASCII characters
  - concern: `verify.py` lines 74-75 list changed files without `-z`, so the Format commands may skip or fail on a file with a non-ASCII name such as `src/é.py` (not tested; older than this step)
  - security: ran
  - 2026-12-29: done, 1 round, decisions: asked 1, auto 11

### [x] S2. The `Size: light` mark in plans

- `plan-format`: add the optional bullet `Size: light` after `Value:`, with its meaning and its need for `Files:`.
- `plan_check.py`: report a `Size:` value other than `light`, and each `start_reasons` result for a marked step whose marker is `[ ]`.
- `write-plan`: propose the mark only for a docs-only step, or a change of one behaviour in at most two files plus tests that adds no name under `Produces:`. List the marked steps on a `LIGHT:` line in its report, so the user can remove a mark.
- Files: modify `plugins/fa-cycle/skills/plan-format/SKILL.md`, `plugins/fa-cycle/skills/write-plan/SKILL.md`, `plugins/fa-cycle/skills/write-plan/plan_check.py`, `plugins/fa-cycle/skills/write-plan/test_plan_check.py`
- Interfaces:
  - Consumes: `start_reasons`
- Accept when: tests show a problem for `Size: small`, for a light step without `Files:` and for a light step that lists `package.json`, and none for a light step that lists only `README.md`.
- Notes:
  - refiner: READY 2026-12-29
  - security: skipped
  - 2026-12-29: done, 0 rounds, decisions: asked 0, auto 6

### [x] S3. `run-plan` follows the light path

- 2.5: run `light.py start` first. On `PATH: light`, add `light: on <date>` to the notes and skip the refiner. Otherwise refine as today.
- 3: for a step with `light: on`, skip the explorer and pipe nothing into `brief.py --context -`.
- 4: for a step with `light: on`, run `light.py diff` after each passing verify, the tripwires and the stray-files rule. On `LIGHT: leave`, replace the note with `light: left <date>: <rules>` and call the refiner before the review. `READY` or `SPLIT` goes on, since the code exists; each `UNCLEAR` question is a decision caught after the fact.
- 6: a light step that reaches round 3 also leaves. Whenever a step has left, make a new brief with the explorer's context before starting a fresh developer.
- `developer.md`: when the Context says `(no explorer context)`, find the files yourself, starting from the step's `Files:`.
- Files: modify `plugins/fa-cycle/skills/run-plan/SKILL.md`, `plugins/fa-cycle/agents/developer.md`
- Accept when:
  - the text of `SKILL.md` covers each case above, and the path of an unmarked step is unchanged
  - `SKILL.md` grows by at most 200 words, because part 3 of the roadmap has to shrink it
  - one-step mode needs no new pause class: the late decisions use `late`
- Notes:
  - refiner: READY 2026-12-29
  - concern: the new light-path instructions in `run-plan` have no automated test and were not tried in a live run; S4 exercises the light route, but probably not leaving it or round 3
  - security: skipped
  - 2026-12-29: done, 0 rounds, decisions: asked 1, auto 5

### [x] S4. README and diagram, built on the light path

- Value: documents the feature and is its first real test, comparable to S11 of plan 0004.
- Size: light
- Add a "Light path (fa-cycle)" section: who sets the mark, what is skipped, what always runs, and what ends it.
- Diagram: add the light route from "What is next?" to the developer, and the return to the refiner when a diff is flagged. Do the full docs check from `CLAUDE.md`.
- Files: modify `README.md`
- Accept when: the section states those four things, the diagram has both arrows, and `scripts/check_docs.py` prints `OK`.
- Notes:
  - light: on 2026-12-29
  - concern: the changed Mermaid diagram was not rendered; look at it on GitHub once the branch is pushed
  - security: skipped
  - minor: README.md:189 — the edited paragraph was not re-wrapped, so this line runs to about 130 characters while the text around it wraps near 80; break the line after "test command."
  - 2026-12-29: done, 0 rounds, decisions: asked 0, auto 7

## After the run

- S1–S3 change the plugin itself, so the run stops after each one for `/reload-plugins`.
- Compare S4 with S11 (four agents, about 150k tokens, 14 minutes). Target: two agents and at most half the tokens. The agent count is certain if nothing is flagged; the token target is not, because the developer and reviewer are the costlier agents. If it misses, report the number and don't cut the reviewer to reach it.
- Look at the changed diagram on GitHub once the branch is pushed.

## Cleanup

- Cleanup: 2026-12-29 — 5 open, fixing 3 in S5
  - Phase 1 minor: a step that is still not READY after `write-plan`'s second pass keeps its `Size: light` mark — fix S5
  - S1 concern: `verify.py` lists changed files without `-z` — fix S5
  - S3 concern: the light-path instructions were not tried in a live run — dropped as a code change; leaving the path is rehearsed once in a throwaway repo (user, 2026-12-29)
  - S4 concern: the changed Mermaid diagram was not rendered — dropped as a code change; rendered once outside the repo (user, 2026-12-29)
  - S4 minor: README.md:189 was not re-wrapped — fix S5

### [x] S5. Clean up the open findings

- Value: the findings set aside during the plan are fixed before it ends
- `write-plan`, section 5: after the second refiner pass, remove `- Size: light` from every step that is still not READY, so that `run-plan` refines it again before the build.
- `verify.py`, `changed()`: read whole file names from git with `-z`, as `tripwires.py` does, so Format and Lint commands with `{files}` also get files with non-ASCII names such as `src/é.py`, tracked and untracked. Add a test for both.
- `README.md` line 189: break the line after "test command." and wrap that paragraph near 80 characters, like the text around it. Change no words.
- Depends on: none
- Files: modify `plugins/fa-cycle/skills/write-plan/SKILL.md`, `plugins/fa-cycle/skills/run-plan/verify.py`, `plugins/fa-cycle/skills/run-plan/test_verify.py`, `README.md`
- Accept when: each listed finding is fixed or shown to be already fixed, and Verify passes
- Notes:
  - from cleanup 2026-12-29
  - refiner: READY 2026-12-29
  - security: skipped
  - 2026-12-29: done, 0 rounds, decisions: asked 0, auto 3
