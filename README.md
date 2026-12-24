# fa-claude-plugin

A Claude Code marketplace (`flumen-alba`) that contains two plugins:

- `fa-cycle`: the agentic plan cycle (`/fa-cycle:run-plan`, plan-refiner, explorer, developer, reviewer, security-reviewer and phase-reviewer agents).
- `fa-general`: general skills and agents unrelated to the cycle.

Install either or both.

## Install

From a terminal:

```
claude plugin marketplace add flumen-alba/fa-claude-plugin
claude plugin install fa-cycle@flumen-alba
claude plugin install fa-general@flumen-alba
```

Or inside a Claude Code session:

```
/plugin marketplace add flumen-alba/fa-claude-plugin
/plugin install fa-cycle@flumen-alba
/plugin install fa-general@flumen-alba
```

`flumen-alba/fa-claude-plugin` is shorthand for
https://github.com/flumen-alba/fa-claude-plugin. The full URL works too.

The plugin installs at user scope by default, so it is available in every
project. To enable it only for one repository, add `--scope project` (shared
through `.claude/settings.json`) or `--scope local` (just you).

Check that it installed with `claude plugin list`.

## Update

```
claude plugin marketplace update flumen-alba
claude plugin update fa-cycle@flumen-alba
claude plugin update fa-general@flumen-alba
```

Then run `/reload-plugins` in a session, or start a new one.

## Uninstall

```
claude plugin uninstall fa-cycle@flumen-alba
claude plugin uninstall fa-general@flumen-alba
claude plugin marketplace remove flumen-alba
```

## Layout

```
.claude-plugin/marketplace.json        # marketplace manifest
plugins/<name>/.claude-plugin/plugin.json  # plugin manifest (bump "version" on release)
plugins/<name>/agents/                     # subagents (*.md)
plugins/<name>/skills/<skill>/SKILL.md     # skills
plugins/fa-cycle/hooks/                    # hooks.json, guard scripts and their tests
plugins/fa-cycle/templates/verify/          # template for a project's verify skill
.claude/skills/verify/                     # this repo's own verify commands
```

## Writing a plan (fa-cycle)

```
/fa-cycle:write-plan Add a CLI with add, list and done commands; document it in the README
/fa-cycle:write-plan docs/prd/export.md
```

`write-plan` reads the repo, asks you only about choices that change the
plan, writes `docs/plans/NNNN-<name>.md`, then checks it twice: by script
(`plugins/fa-cycle/skills/write-plan/plan_check.py <plan>`) and with the
`plan-refiner` agent on every step. It never commits: review the plan, commit
it, then `/fa-cycle:run-plan <plan>`.

## Step briefs and the explorer (fa-cycle)

The developer doesn't read the whole plan. For each step `run-plan` writes a
brief with `plugins/fa-cycle/skills/run-plan/brief.py` (the plan header, the
step, and the `Interfaces:` of the steps it depends on) to
`.git/fa-cycle/S<n>-brief.md`, so it is never committed. The `explorer` agent
(Sonnet, read-only) then searches the repo for that one step and returns at
most 25 lines: files to read or change, patterns to follow, pitfalls, and the
test command. `brief.py --context -` writes that block into the brief, and the
developer starts from it. On a 3-step plan in a mid-sized library this cut the
developer's input tokens by 17%; the explorer read about as many tokens as it
saved, on a cheaper model. Its main value is pointing the developer at code to
reuse.

## Project verify commands (fa-cycle)

Each project that runs fa-cycle plans keeps its test, lint and format commands
in `.claude/skills/verify/SKILL.md`. Copy
`plugins/fa-cycle/templates/verify/SKILL.md` there and edit its `- Test:`,
`- Lint:` and `- Format:` lines. `run-plan` runs Test and Lint after every
developer turn, and Format then Test and Lint again before each commit. Without
the skill it falls back to the plan's `Verify:` line. A step that changes the
skill trips a tripwire, so the user has to approve it.

## Security review (fa-cycle)

`fa-cycle:security-reviewer` checks a step's diff for injection, secrets,
authorization and unsafe dependencies, next to the general reviewer and with the
same output block. It runs only when `skills/run-plan/security_scope.py` flags
the diff: risky paths (secret files, auth or session code, routes and handlers,
deploy and CI config, dependency manifests, the plan's `Security paths:`) or
risky added lines (credential-looking strings, SQL, shell, `eval`,
deserialization, auth checks, weak crypto, TLS verification off). Other steps
skip it; the step's notes say `security: ran` or `security: skipped`.

## Phase review (fa-cycle)

When every step of a plan phase is finished, run-plan calls
`fa-cycle:phase-reviewer` once on the whole phase's diff, from before its first
step commit to its last (`skills/run-plan/phase.py` finds the finished phase and
writes the diff inside `.git`). It looks across steps for what step reviews
miss: duplicated helpers, conventions that differ between steps, seams that
don't match, drift from the plan. Each Critical or Important finding comes with
a proposed fix step; you choose which to add, and they go at the end of the
phase and run next. A `- Phase review:` line under the phase heading records the
result, and the phase isn't reviewed again (one fix wave). Delete that line to
have it reviewed again.

## Run report (fa-cycle)

A run ends with a report in a fixed template (the `fa-cycle:run-report`
skill): steps done with their commits, review rounds, decisions made
automatically (with their class, rule and basis), questions asked, blocked and
skipped steps, deferred Minor findings, concerns, phase reviews and a commit
check. `skills/run-report/report.py` builds it from the plan, its decisions
file and git, not from the session, so you can also make it after an
unattended run: `python plugins/fa-cycle/skills/run-report/report.py <plan
file> --since <commit the run started from>` (without `--since`, everything
since the branch left `main`). It prints the report and keeps a copy in
`.git/fa-cycle/run-report.md`.

## Commits (fa-cycle)

Each finished step is one commit, in the `fa-cycle:commit-conventions` format:

```
feat(slugs): Slugify helper (S1)

Rounds: 0
Decisions: asked 0, auto 2
Security: skipped
```

A blocked step commits only the plan and its decisions file (if there is one)
as `chore(plan): block S<n>`. Its code is not committed: `run-plan` puts it
aside with `git stash push -u -m "fa-cycle: blocked S<n>"`, so you can get it
back later with `git stash apply`.
`skills/run-plan/commits.py` checks each message before `run-plan` commits it,
and the run's whole range for the run report (`## Commits`). To check a
branch by hand: `python plugins/fa-cycle/skills/run-plan/commits.py range
main..HEAD --plan <plan file>`.

## Guards (fa-cycle)

`fa-cycle` enforces two rules with hooks, not only with prompts:

- **Run guard.** In a session that has started `/fa-cycle:run-plan`, and inside
  `fa-cycle` subagents anywhere, Bash calls that push, force or throw away work,
  or commit on `main`/`master`, are refused (`hooks/git_guard.py`). Other sessions
  and other subagents are not affected; `git push` works as usual there. The
  guard stays on in a run-plan session until it ends or is `/clear`ed.
- **Test gate.** When `fa-cycle:developer` reports DONE, the project's verify
  check runs, and a failure sends the developer back once with the output
  (`hooks/verify_gate.py`).

In sessions that aren't running run-plan, the plugin-wide guard starts only for
Bash commands that run `git`, `bash` or `sh` (an `if` filter on the hook), and
it exits at once outside `fa-cycle` agents (about 0.4 s on Windows).

Unit tests: `python -m unittest discover -s plugins/fa-cycle/hooks` and
`python -m unittest discover -s plugins/fa-cycle/skills/run-plan`, or run
this repo's `/verify`.

## Developing the plugin

Use a local clone in place of the GitHub copy, so your edits take effect
without pushing:

```
git clone https://github.com/flumen-alba/fa-claude-plugin
claude plugin marketplace add ./fa-claude-plugin
claude plugin install fa-cycle@flumen-alba
claude plugin install fa-general@flumen-alba
```

A marketplace added from a local path loads the plugin from your clone, with
no copy. After editing, run `/reload-plugins` or start a new session.

Only one marketplace named `flumen-alba` can be registered at a time. To switch
between the GitHub and local copies, run
`claude plugin marketplace remove flumen-alba` and add the other one.

To try changes for a single session without installing:
`claude --plugin-dir ./plugins/fa-cycle` (or `./plugins/fa-general`).

Validate before pushing: `claude plugin validate .`

When you release, bump `version` in that plugin's `.claude-plugin/plugin.json`.
GitHub installs cache each version separately.
