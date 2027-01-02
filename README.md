# fa-claude-plugin

A Claude Code marketplace (`flumen-alba`) that contains two plugins:

- `fa-cycle`: the agentic plan cycle (`/fa-cycle:write-plan`, `/fa-cycle:check-plan`, `/fa-cycle:run-plan`, plan-refiner, explorer, developer, reviewer, security-reviewer and phase-reviewer agents). Four more skills work across repos: `/fa-cycle:setup-workspace` clones your repos into one workspace, `/fa-cycle:worktree-create-for-ticket` prepares git worktrees there for a Jira ticket, `/fa-cycle:map-dependencies` records what your repos share with each other, and `/fa-cycle:what-can-break` checks what one change can break in the others.
- `fa-general`: general skills and agents unrelated to the cycle (`/fa-general:redate`, `/fa-general:sounds`), and sounds when Claude finishes or waits for you. For people on call: `/fa-general:oncall-setup`, `/fa-general:oncall-alert-analyze`, `/fa-general:oncall-monitor`, `/fa-general:oncall-handoff` and the agent `fa-general:oncall-investigator`.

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

If you can't install plugins on a machine, see
[Appendix 1](#appendix-1-using-the-plugins-without-installing-them).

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
plugins/fa-general/hooks/                  # hooks.json for the sounds
plugins/fa-cycle/templates/verify/          # template for a project's verify skill
.claude/skills/verify/                     # this repo's own verify commands
```

## The cycle at a glance (fa-cycle)

<!-- docs checked: fa-cycle 0.7.0 -->

Blue is a skill, green is an agent (or a stage that uses one), and yellow is
where you act or decide. The skills call the agents for you. The separate group
"Standalone: across repos" is not part of the cycle: you start its two skills
yourself (see [Dependency map](#dependency-map-fa-cycle) and
[What can break](#what-can-break-fa-cycle)). Not shown are `setup-workspace`,
which you run before those two (see
[Setting up a workspace](#setting-up-a-workspace-fa-cycle)),
`worktree-create-for-ticket`, which prepares the folders for a ticket (see
[Worktrees for a ticket](#worktrees-for-a-ticket-fa-cycle)), and the skills that
hold the cycle's rules: `plan-format`, `decision-policy`, `review-rubric` and
`commit-conventions`.

```mermaid
flowchart TD
    Goal(["👤 Goal or PRD"]) --> WP["/fa-cycle:write-plan"]

    subgraph PLAN["Stage 1: Plan"]
        WP --> PC["plan_check.py +<br/>plan-refiner on every step"]
        PC --> PF[("docs/plans/NNNN-name.md")]
        CP["/fa-cycle:check-plan<br/>optional: same checks + scope,<br/>verify commands run once"]
    end

    PF --> UR["👤 Review and commit the plan"]
    UR -.->|"plan edited, old or written by hand"| CP
    CP -->|"READY or NOT READY,<br/>answers written into the plan"| PF
    UR --> RP["/fa-cycle:run-plan plan.md<br/>(or headless.py for unattended runs)"]
    RP --> NEXT{"What is next?"}

    subgraph STEP["Stage 2: Build, repeated for each step"]
        REF["plan-refiner<br/>is the step ready?"]
        EXP["explorer<br/>finds files and patterns"]
        DEV["developer<br/>writes code and tests"]
        VER["Project verify commands + tripwires<br/>(light step: + light.py)"]
        REV["reviewer<br/>+ security-reviewer on risky diffs"]
        COM["Format, verify again,<br/>one commit per step"]
        BLK["Mark step blocked,<br/>stash its code"]

        REF -->|READY| EXP
        REF -->|"UNCLEAR before the build"| BLK
        EXP --> DEV
        DEV -->|DONE| VER
        DEV -->|BLOCKED| BLK
        VER -->|pass| REV
        VER -->|"light step flagged"| REF
        REF -->|"flagged light step: READY or SPLIT"| REV
        VER -->|"fail: fix round"| DEV
        VER -->|"still failing after 3 rounds"| BLK
        REV -->|PASS| COM
        REV -->|"FIX: fix round"| DEV
        REV -->|"still failing after 3 rounds"| BLK
    end

    NEXT -->|"step ready, not refined yet"| REF
    NEXT -->|"step ready, already refined"| EXP
    NEXT -->|"light step ready"| DEV
    COM --> NEXT
    BLK --> NEXT

    subgraph CLOSE["Stage 3: Review and clean up"]
        PR["phase-reviewer<br/>checks the whole phase"]
        CL["Cleanup<br/>👤 choose which findings to fix"]
    end

    NEXT -->|phase finished| PR
    PR -->|"👤 approved fixes become steps"| NEXT
    NEXT -->|"no step ready, findings open"| CL
    CL -->|"chosen fixes become one step"| NEXT

    NEXT -->|nothing left| REP["run-report"]
    REP --> SHIP(["👤 Push, open a PR, merge"])

    ASK["👤 Costly decisions<br/>and step splits"]
    CP -.->|"all open questions together"| ASK
    REF -.->|"SPLIT before the build,<br/>UNCLEAR on a flagged light step"| ASK
    DEV -.->|DECISION_NEEDED| ASK

    subgraph ACROSS["Standalone: across repos"]
        MD["/fa-cycle:map-dependencies"] --> STALE{"New commits<br/>in the repo?"}
        STALE -->|yes| MAP["dependency-mapper<br/>lists what one repo shares"]
        MAP -->|facts| DM["depmap.py<br/>merges facts, builds the map"]
        STALE -->|no| DM
        DM -->|"facts refused: one retry"| MAP
        DM --> MF[("dependency-map.json")]
        WCB["/fa-cycle:what-can-break"] -->|"diff, or names picked from a goal"| IMP["impact.py<br/>finds where other repos use the shared names"]
        MF --> IMP
        IMP -->|"USE and GONE lines"| IA["impact-analyst<br/>checks one change against one other repo"]
        IA -->|"BREAKS, SAFE, NOT CHECKED"| IR["impact.py report<br/>writes one report"]
        IMP -->|"NOT CHECKED lines, or nothing found"| IR
    end
    CHG(["👤 A branch, or a goal"]) --> WCB
    MF --> MR["👤 Review with git diff"]
    IR --> RR["👤 Read the report"]

    classDef user fill:#fff3cd,stroke:#b58900,color:#000
    classDef skill fill:#d6e9ff,stroke:#1f6feb,color:#000
    classDef agent fill:#dcf5e3,stroke:#2da44e,color:#000
    class Goal,UR,CL,SHIP,ASK,MR,CHG,RR user
    class WP,CP,RP,REP,MD,WCB skill
    class PC,REF,EXP,DEV,REV,PR,MAP,IA agent
```

## Writing a plan (fa-cycle)

```
/fa-cycle:write-plan Add a CLI with add, list and done commands; document it in the README
/fa-cycle:write-plan docs/prd/export.md
```

`write-plan` reads the repo, asks you only about choices that change the
plan, writes `docs/plans/NNNN-<name>.md`, then checks it twice: by script
(`plugins/fa-cycle/skills/write-plan/plan_check.py <plan>`) and with the
`plan-refiner` agent on every step. Its report lists the steps it marked for the
[light path](#light-path-fa-cycle). It never commits: review the plan, commit
it, then `/fa-cycle:run-plan <plan>`.

Each step that passes gets a `refiner: READY <date>` line in its notes, and
`run-plan` doesn't refine it again. If you edit such a step, delete that line or
run `check-plan`.

## Checking a plan (fa-cycle)

```
/fa-cycle:check-plan docs/plans/0007-csv-export.md
```

Use `check-plan` on a plan that you wrote by hand, edited after `write-plan`, or
left for a while. It brings up now what would otherwise stop `run-plan` in the
middle:

- **Shape and steps.** The same checks as `write-plan`: `plan_check.py`, then the
  `plan-refiner` on every step still to do.
- **Baseline.** It runs the project's verify commands once, so tests that already
  fail are not blamed on the first step.
- **Scope.** It flags steps that the plan's goal doesn't need. You decide whether
  they stay.

It asks you all open questions together and writes the answers into the plan.
It decides cheap ones itself and lists them. It ends with `READY` or
`NOT READY`, and changes only the plan file: review the diff and commit it. It
stops if a step is in progress (`[~]`).

## Step briefs and the explorer (fa-cycle)

The developer doesn't read the whole plan. For each step `run-plan` writes a
brief with `plugins/fa-cycle/skills/run-plan/brief.py` (the plan header, the
step, and the `Interfaces:` of the steps it depends on) to
`.git/fa-cycle/S<n>-brief.md`, so it is never committed. Except on the
[light path](#light-path-fa-cycle), the `explorer` agent (Sonnet, read-only)
then searches the repo for that one step and returns at most 25 lines: files to
read or change, patterns to follow, pitfalls, and the test command.
`brief.py --context -` writes that block into the brief, and the developer
starts from it. On a 3-step plan in a mid-sized library this cut the
developer's input tokens by 17%; the explorer read about as many tokens as it
saved, on a cheaper model. Its main value is pointing the developer at code to
reuse.

## Light path (fa-cycle)

A docs-only or small step can skip two agents and still get every check on its
result.

- **Who sets the mark.** `write-plan` adds `- Size: light` to a docs-only step, or
  to a change of one behaviour in at most two files plus tests that gives other
  steps no new name to use. Its report lists the marked steps on `LIGHT:` lines;
  remove a mark you don't agree with, or add one yourself. The step's `Files:`
  must list every file it changes, in backticks, tests included. The mark is only
  a request: `skills/run-plan/light.py` decides by fixed rules when the step
  starts. It refuses a step that lists a file which a tripwire or a security path
  rule flags, or that was blocked or left the light path before.
- **What is skipped.** The `plan-refiner` check just before the step
  (`write-plan` already ran it on every step) and the `explorer`. The developer
  finds the files itself, starting from `Files:`.
- **What always runs.** The developer, the verify commands, the tripwires, the
  security check (and the security reviewer if it flags the diff), the full
  review, the fix rounds and the phase review.
- **What ends it.** After each passing verify, `light.py` checks the step's
  changes. The step leaves the light path if a tripwire or security rule flags
  them, if a changed file is not under `Files:`, or if the script fails. A step
  that reaches fix round 3 leaves too. The `plan-refiner` then checks the step
  before it goes on. The code already exists, so its verdict doesn't block or
  split the step: you are asked its questions instead. If a fresh developer is
  needed later, the `explorer` runs first. The step doesn't return to the light
  path.

The step's notes say `light: on`, or `light: left` with the reason.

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

## Cleanup (fa-cycle)

Reviews set small things aside instead of fixing them: Minor findings and
developer concerns go in the step's notes, and Minor phase-review findings
under the review line. So that they don't pile up from plan to plan, run-plan
collects them all once, when nothing else is left to do
(`skills/run-plan/cleanup.py` lists them and says when the cleanup is due). You
pick which to fix; the rest are dropped. The chosen ones become one last step
in a `## Cleanup` section at the end of the plan, which runs through the normal
loop. A `- Cleanup:` line in that section records what was fixed and what was
dropped, and the cleanup isn't done again. Delete that line to have it run
again.

## Run report (fa-cycle)

A run ends with a report in a fixed template (the `fa-cycle:run-report`
skill): steps done with their commits, review rounds, decisions made
automatically (with their class, rule and basis), questions asked, blocked and
skipped steps, deferred Minor findings, concerns, phase reviews, the cleanup
and a commit check. `skills/run-report/report.py` builds it from the plan, its decisions
file and git, not from the session, so you can also make it after an
unattended run: `python3 plugins/fa-cycle/skills/run-report/report.py <plan
file> --since <commit the run started from>` (without `--since`, everything
since the branch left `main`). It prints the report and keeps a copy in
`.git/fa-cycle/run-report.md`.

## Unattended runs (fa-cycle)

To run a plan with nobody watching, start the outer loop from the repo root,
on the plan's branch:

```
python3 plugins/fa-cycle/skills/run-plan/headless.py docs/plans/0007-csv-export.md
```

(Use the path of the installed plugin if the plugin is not in this repo; on a
Windows python.org install, start it with `python` in place of `python3`.)
It runs each step in a fresh `claude -p "/fa-cycle:run-plan <plan>
--one-step"` session, one after another, until no step is ready. Each session
gets an explicit `--allowedTools` list and no permission-bypass flag, and the
guard hooks stay on. `--timeout <seconds>` ends a session that runs too long.

**Answering a pause.** When a session reaches a question only you can answer
(a costly decision, a refiner split, a decision caught after the fact, missing
context, a failed preflight), it writes the question to
`<plan-name>.pause.md` next to the plan (here
`docs/plans/0007-csv-export.pause.md`) and the script stops with exit code 3.
Each question has its step, class, options and a recommendation; write your
answer on its `- Answer:` line, after the colon (not on a new line):

```
## Q1. S4: date format

- Step: S4
- Class: C1
- Question: Store dates as ISO text or as Unix seconds?
- Options:
  - A: ISO text — readable, sorts as text
  - B: Unix seconds — smaller
- Recommendation: A — the API already returns ISO dates
- Answer: A
```

Then run the same command again: the next session reads the answers, resumes
the step and deletes the file. The pause file is listed in
`.git/info/exclude`, so it is never committed or stashed.

A session that crashes or ends without finishing its step counts against that
step; after 2 such sessions the script marks the step `[!]`, commits
`chore(plan): block S<n>`, stashes its code as run-plan does, and goes on with
the steps that don't depend on it. Exit codes: 0 no step ready, 3 paused, 1 a
failure the script can't recover from (for example a phase review or the
cleanup that did not finish in 2 sessions), 2 bad usage or no `claude` on PATH.

## Working on two plans at once (fa-cycle)

A git worktree is a second folder of the same repo, with its own branch checked
out. It shares the commits and the stash list with your main clone, but has its
own files, so a run in one folder doesn't touch the files in the other. This is
for two plans of one repo; a plan that spans several repos isn't supported.

From the main clone, create the worktree and start Claude Code in it:

```sh
git worktree add -b feat/csv-export ../app-csv-export main
cd ../app-csv-export
claude --add-dir "$(git rev-parse --absolute-git-dir)"
```

Use the plan's `Branch:` as the branch name, and put the branch the work starts
from in place of `main`. `--add-dir` is there because a worktree's step briefs,
diffs and run report are kept in the main clone's `.git/worktrees/` folder,
outside the folder you started in, and without it Claude Code asks before
reading them.
Then run `/fa-cycle:run-plan <plan>` as usual.

- **The plan file.** Uncommitted files don't come along. Commit the plan on the
  base branch before you create the worktree, or write the plan in the worktree.
- **Ignored files** don't come along either. Install the dependencies and copy
  files such as `.env` first, or the verify commands fail.
- **Still shared.** Ports, databases and other services that the tests use can
  clash when both runs test at the same time.
- **One run per worktree**, and never two runs of the same plan. Git allows a
  branch in only one worktree at a time: if the plan's branch is checked out in
  another one, `run-plan` stops and names that folder.

After the merge, remove the worktree from the main clone:

```sh
git worktree remove ../app-csv-export
```

Git refuses while the worktree has uncommitted changes. Ignored files don't
count, so a changed `.env` is deleted without a warning.

## Dependency map (fa-cycle)

The dependency map records which repos share which data, so that you know where
to look before you change something. It never says that a change is safe.

```
/fa-cycle:map-dependencies
/fa-cycle:map-dependencies --map ~/maps/shop --repo billing=~/code/billing --repo web=~/code/web
```

Without arguments it finds the repos and the map folder itself, if they follow
the [workspace layout](#workspace-layout-fa-cycle). `--map` replaces only the map
folder, and `--repo` replaces the whole list of repos. It scans the repos that
have commits since their last scan; `--all` scans every repo.

A repo with uncommitted changes is scanned too, but the report marks it
`uncommitted changes`: its entries may include that work, although the facts name
the HEAD commit. If you undo the changes instead of committing them, rescan the
repo with `--repo <name>=<path> --all` (plus your `--map`, if you use one); the
other repos stay in the map.

Claude Code must be allowed to read every repo path: start it in the workspace
root, or use `--add-dir <folder>`.

The map folder holds:

| File | Content |
|---|---|
| `facts/<repo>.json` | what one repo produces and consumes, and the commit that was scanned |
| `dependency-map.json` | the facts of all repos joined: each shared name with its producers and consumers |

The `dependency-mapper` agent does the reading, up to 4 repos at a time. It goes
through one repo and lists what the repo shares with others: events, HTTP and
GraphQL endpoints, database tables, browser storage keys and cookies, URL
parameters, feature flags, internal packages, and files or buckets. Each entry
says whether the repo produces or consumes it, and has the file and line that
proves it. The agent only reads, and skips tests, generated code and vendored
folders.

The report at the end lists the repos that were scanned, unchanged or not
scanned (with the reason), and:

- `NEW:` and `NOT SEEN:`: what the scan found for the first time, and what it no
  longer found. An entry that is not seen stays in the map, with the date in
  `not_seen_since`.
- `UNRESOLVED:`: names the code builds at run time, which are never guessed, and
  parts of a repo that were not searched.
- `SKIPPED:`: folders in the workspace that don't count as a repo.
- `DOCUMENTED, NOT IN MAP:`: dependencies that
  `knowledge-base/docs/INTERDEPENDENCIES.md` states and the map lacks, if you have
  that file. It is never edited.

The skill never asks a question, changes only the map folder and never commits,
so review the change and commit it yourself. `git diff` leaves out new facts files:
those show in `git status`, or in `git diff` after `git add -N .`.

**Manual entries.** To record a dependency that a scan can't find, add it to
`produces` or `consumes` in `facts/<repo>.json`, then run the skill again:

```json
{"kind": "event", "name": "audit.login", "source": "manual", "note": "name is built at run time"}
```

A rescan never removes an entry with `"source": "manual"`.

## Weekly map refresh (fa-cycle)

A local scheduled task in the Claude desktop app can refresh the
[dependency map](#dependency-map-fa-cycle) every week. The plugin can't ship the
task, because the app keeps its schedule and folder outside the task's
`SKILL.md` file, so you create it once. The repos must follow the
[workspace layout](#workspace-layout-fa-cycle).

The schedule below is the cron expression `0 9 * * 6`: every Saturday at 9:00
local time. Days are numbers, from Sunday `0` to Saturday `6`. A run starts up to
a few minutes late.

**Ask Claude.** In the app's Code tab, open a local session, replace the folder
in this request with your workspace root, and send it:

```
Create a local scheduled task on this computer:
- Name: weekly-map-refresh
- Folder: <absolute path of the workspace root>
- Schedule: the cron expression 0 9 * * 6 (every Saturday at 9:00 local time)
- Prompt: Use the fa-cycle:map-dependencies skill and show its report.
```

Then open the task from the **Scheduled** page and check the folder and the
schedule on its detail page.

**Or create it by hand:**

1. In the Code tab, click **Scheduled** in the sidebar (it may be under **More**,
   or be called **Routines**), then **New task** (or **New routine**). If a menu
   opens, choose **Set up manually** or **Local**.
2. Enter a name, such as `weekly-map-refresh`, and this prompt as the
   instructions:

   ```
   Use the fa-cycle:map-dependencies skill and show its report.
   ```

3. In the **New scheduled task** dialog, expand **Advanced settings**, turn on
   **Only on this computer** on the **General** tab, and pick the workspace root
   as **Local folder**. If you got a full-page form instead, it has no such
   switch: enter a description and pick the workspace root as the folder.
4. Set the schedule to **Custom** with `0 9 * * 6`. The dialog doesn't offer
   Custom: pick **Weekly** there, click **Create**, then click the pencil icon on
   the task's detail page and switch to **Custom**. The full-page form offers it
   directly.

**Permissions.** The task's permission mode must allow the skill's scripts and
`git` commands to run and the map folder to be changed; otherwise the run stops
at a permission prompt and waits for you. Set the mode to **Accept edits**, click
**Run now** once, and choose "always allow" at each prompt. Later runs then skip
most prompts.

**Limits**

- The task runs only while the app is open and the computer is awake.
- A run whose time passes while the app is closed or the computer sleeps is
  skipped. When the app starts or the computer wakes, it starts one catch-up run,
  for the most recently missed time in the last seven days.
- Repos are scanned as they are checked out. The task doesn't pull, so pull them
  first.
- The map is left uncommitted: review the change in the map folder and commit it
  yourself. `git diff` leaves out new facts files: those show in `git status`, or in
  `git diff` after `git add -N .`.
- `/loop` is not a replacement: it needs an open session and expires after 30
  days.

See [Schedule recurring tasks in Claude Code Desktop](https://code.claude.com/docs/en/desktop-scheduled-tasks)
for the details.

## What can break (fa-cycle)

`/fa-cycle:what-can-break` checks one change in the current repo against the
current code of the repos that share its data. Run it before you build the
change, with a goal, and again before you merge it, on the branch:

```
/fa-cycle:what-can-break Make customerId nullable in the order.updated event
/fa-cycle:what-can-break
```

Without a goal it takes the current branch since its merge base with `main` (or
`master`), including uncommitted changes and new files. For other commits, give
a range, such as `v1.4..HEAD`.

It needs a [dependency map](#dependency-map-fa-cycle), and finds the map, the
repos and the changed repo's name through the
[workspace layout](#workspace-layout-fa-cycle). You can set them yourself:

| Option | Meaning |
|---|---|
| `--map <folder>` | the map folder |
| `--name <repo>` | the name of the changed repo; always needed in a git worktree |
| `--repo <name>=<path>...` | the repos to check; replaces the whole list |
| `--out <file>` | the report file; by default `fa-cycle/impact-report.md` in the git folder |

Claude Code must be allowed to read the other repos: use
`--add-dir <folder with the repos>`. In a git worktree, also add
`--add-dir "$(git rev-parse --absolute-git-dir)"`, where the diff is written.

How it works:

1. It lists the shared names (events, endpoints, tables and so on) that the
   change touches, also those that the map lacks.
2. `impact.py` searches the other repos for these names.
3. For each repo that uses one, or did according to the map, the
   `impact-analyst` agent (Opus, read-only) compares that repo's code with the
   change, in both directions. It looks for wrong assumptions about the data,
   which compile and pass each repo's own tests: a new enum value, a field that
   becomes null, another unit or time zone, old records without the new shape, or
   old and new versions running at the same time.
4. One report joins the results. For each shared name in each repo it has one or
   more of these verdicts:

| Verdict | Meaning |
|---|---|
| `BREAKS` | a line in each repo that conflict, with what goes wrong and a fix or rollout order; for a goal, the changed repo's line is `planned` |
| `SAFE` | the line in the other repo that copes with the change; it holds only for that name in that repo |
| `NOT CHECKED` | unknown, with the reason, such as a missing clone, a failed agent or code that can't be read; it never means safe |

The report also lists data checks: read-only queries to run before the deploy, and
signals to watch after it, each with the name of its repo. With it you see the
map's age and the uses that the map does not have yet, as suggested additions.
For a goal, each break also gets compatibility steps and a rollout order. The
skill changes no code and does not edit the map.

**What it does not find.** A report without breaks, or "no shared surface found",
does not prove that a change is safe. It can't see:

- problems visible only in production data, such as old records with a value that
  no code writes any more; the data checks are there for this
- uses whose name or address is put together from pieces at run time
- unfinished changes in another repo's worktree: the other repos are read from
  their clones in `repos/`, as they are on disk, so update those first

## Setting up a workspace (fa-cycle)

`/fa-cycle:setup-workspace` builds the [workspace](#workspace-layout-fa-cycle)
that the dependency map needs: it lists your repos, finds the team that owns each
one, and clones them into `repos/<team>/<repo>/`. It starts only when you type
the command:

```
/fa-cycle:setup-workspace C:/code/shop
```

It first asks where the repos are, whether you have an older workspace, and which
Confluence pages say who owns what. Confluence decides the owner first, then the
older workspace, then Jira, and it asks you about the rest. You can also have all
repos in one flat list, `repos/monorepo/<repo>/`. Then you correct and approve the
list, `<root>/repos.csv`, in a spreadsheet, and only after your yes are the repos
cloned. At the end it lists the work that exists only in the older workspace.

It needs `git`, and depending on your answers:

| For | Tool | Log in with |
|---|---|---|
| Azure DevOps | `az` with the `azure-devops` extension | `az login` |
| GitHub | `gh` | `gh auth login` |
| Confluence and Jira | an MCP connector, `acli` or the Playwright MCP | the tool's own login; with Playwright, you log in in the browser window |

Azure DevOps Server and GitHub Enterprise Server are not supported.

- **Where the answers are kept.** In `<root>/.fa-setup/answers.json`, next to the
  other working files. The list of repos is `<root>/repos.csv`.
- **What a second run does.** It shows the saved answers and asks what has
  changed, adds new repos to the list, and clones what is missing. Clones that are
  there stay as they are. In `repos.csv`, your changes to `include`, `project`,
  `folder` and `url` stay, except that with one flat list every `project` is set
  to `monorepo`. The other columns are written again, and columns that you add are
  not kept. Run it again also after a failed clone or a closed session.
- **What it never does.** It doesn't ask for, show or store a token, write to
  Confluence or Jira, change the older workspace, clone before you approved the
  list, or overwrite, move or delete anything of yours.

## Worktrees for a ticket (fa-cycle)

`/fa-cycle:worktree-create-for-ticket` prepares the folders to start or continue
work on a Jira ticket: a git worktree per repo, in
`<root>/worktrees/<ticket>/<repo>/`. Run it anywhere in the
[workspace](#workspace-layout-fa-cycle):

```
/fa-cycle:worktree-create-for-ticket PROJ-123 my-repo-1 my-repo-2
/fa-cycle:worktree-create-for-ticket PROJ-123
```

Without repos it continues with those that already have a worktree for the
ticket. If two teams have a repo of the same name, write `<team>/<repo>`.

For each repo it fetches, then does the first of these that applies:

1. The worktree exists: it is used as it is.
2. A local or remote branch has the ticket's key in its name: that branch gets a
   worktree. If there are several, you choose.
3. Otherwise you confirm a name, and a new branch starts from the remote's
   current default branch.

A table at the end shows each repo's branch, path, uncommitted changes and
distance from the default branch. A repo that fails doesn't stop the others.

The ticket's summary and type come from `acli`, which only reads; log in with
`acli jira auth login`. Without it, the skill still works. It never changes the
checkout of a clone in `repos/`, forces anything, or removes a worktree. Files
that git ignores, such as `.env` and `node_modules`, are not in a new worktree.

## Workspace layout (fa-cycle)

The dependency map covers many repos, so it needs to know where they are.
`skills/map-dependencies/locate.py` finds them when they are laid out like this.
[`/fa-cycle:setup-workspace`](#setting-up-a-workspace-fa-cycle) creates all of it,
or you can do it by hand:

```
<root>/
  .fa-workspace
  knowledge-base/
    docs/  plans/  incidents/  dependency-map/
  repos/
    platform/repoA/  platform/repoB/
    product-A/repoC/
  worktrees/                 # optional
    PROJ-123/repoA/
```

- **The marker.** `.fa-workspace` marks the root. Only its presence counts, so an
  empty file is enough. In Git Bash, macOS or Linux, run this in the root:

  ```sh
  touch .fa-workspace
  ```

- **Repos** are always at `repos/<project>/<repo>/`, and a folder there counts
  only if it contains `.git`. Repo names must be unique across projects (upper
  and lower case count as the same), start with a letter or digit, and have only
  letters, digits, `.`, `_` and `-`. Other folders at that depth are skipped with
  the reason, and so are git worktrees, which are second copies of a repo, and
  folders that can't be read.
- **The map folder** is `knowledge-base/dependency-map/`. It doesn't have to
  exist yet.
- **Worktrees** for a ticket go in `worktrees/<ticket>/<repo>/`, which is optional.
  [`/fa-cycle:worktree-create-for-ticket`](#worktrees-for-a-ticket-fa-cycle) adds
  them. `locate.py` ignores this folder, so `/fa-cycle:what-can-break` needs
  `--name <repo>` there.

Make `knowledge-base/` a git repo of its own that stays on your machine, so that
you can review changes to the map with `git diff`:

```sh
cd knowledge-base
git init
```

Don't add a remote: the map is for you and is not shared.

To see what is found, run
`python3 plugins/fa-cycle/skills/map-dependencies/locate.py --cwd <folder>` from
a clone of this repo. Without `--cwd` it starts from the current folder.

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
aside with `git stash push -u -m "fa-cycle: <plan-name> blocked S<n>"`, where
`<plan-name>` is the plan's file name without `.md`. To get it back later, find
the stash by that name in `git stash list` and apply that one, for example
`git stash apply "stash@{1}"`. Don't run `git stash apply` without a stash: it
takes the newest one, and all worktrees of a repo share one stash list, so that
can be another worktree's.
`skills/run-plan/commits.py` checks each message before `run-plan` commits it,
and the run's whole range for the run report (`## Commits`). To check a
branch by hand: `python3 plugins/fa-cycle/skills/run-plan/commits.py range
main..HEAD --plan <plan file>`.

## Guards (fa-cycle)

`fa-cycle` enforces two rules with hooks, not only with prompts:

- **Run guard.** In a session that has started `/fa-cycle:run-plan`, and inside
  `fa-cycle` subagents anywhere, Bash calls that push, force or throw away work,
  or commit on `main`/`master`, are refused (`hooks/git_guard.py`). The guard
  follows `cd` and `git -C`, so a commit in another clone that is on `main` is
  refused too, and one in a clone on a feature branch is not. As in the shell, a
  `cd` in a subshell, a pipeline or a background job ends with it. After
  `x || cd <folder>`, or a line `x && cd <folder>`, the `cd` may have been skipped,
  so both folders count; write `x && cd <folder> && git commit ...` to count only
  the new one. On Windows, network paths (`//host/share`) are not followed. A command inside another
  shell, such as `sudo bash -lc '...'`, is checked too. Other sessions
  and other subagents are not affected; `git push` works as usual there. The
  guard stays on in a run-plan session until it ends or is `/clear`ed.
- **Test gate.** When `fa-cycle:developer` reports DONE, the project's verify
  check runs, and a failure sends the developer back once with the output
  (`hooks/verify_gate.py`).

In sessions that aren't running run-plan, the plugin-wide guard starts only for
Bash commands that run `git`, `bash`, `sh` or `zsh` (an `if` filter on the hook), and
it exits at once outside `fa-cycle` agents (about 0.4 s on Windows).

Unit tests: run `python3 -m unittest discover -s <folder>` (`python` on a
Windows python.org install) for each of
`plugins/fa-cycle/hooks`, `plugins/fa-cycle/skills/run-plan`,
`plugins/fa-cycle/skills/write-plan`, `plugins/fa-cycle/skills/run-report`,
`plugins/fa-cycle/skills/map-dependencies`,
`plugins/fa-cycle/skills/what-can-break`,
`plugins/fa-cycle/skills/setup-workspace`,
`plugins/fa-cycle/evals/reviewer-sqli`, `plugins/fa-general/skills/redate`,
`plugins/fa-general/skills/sounds` and
`plugins/fa-general/skills/oncall-setup`, or run this repo's `/verify`.

## Commit dates (fa-general)

`/fa-general:redate` sets a commit's AuthorDate and CommitDate to the same
chosen time:

```
/fa-general:redate commit yesterday at 14:30
/fa-general:redate amend HEAD to Dec 18, 9:15
/fa-general:redate spread this branch over Dec 17 to Dec 19
```

- `commit` makes a new commit from what is staged.
- `amend` changes only the dates of one existing commit, the last by default.
- `spread` dates a range of commits in order, evenly between two times, a fixed
  number of minutes apart, or at exact times. The first two skip the night.

Times are Pacific unless you name another zone. `skills/redate/redate.py`
refuses a time outside 06:00-22:00 or in the future, a commit dated before its
parent, and a rewrite of commits that are already on a remote, until you say
yes. Rewriting leaves files, messages, names and the working tree alone, but
gives the commits (and later ones on the branch) new hashes and drops
signatures. It prints a command that undoes it, and never pushes. The skill
runs only when you type its command.

## Sounds (fa-general)

Claude Code plays a sound when Claude finishes a turn, and another when it has
waited about six seconds for you to answer a permission prompt or a question:

| | Windows | macOS |
|---|---|---|
| Finished | `chimes.wav` | `Glass.aiff` |
| Waiting for you | `notify.wav` | `Ping.aiff` |

The plugin's own hooks (`hooks/hooks.json`) do this, so the sounds are on as
soon as it is installed and gone when it is uninstalled, and `settings.json`
isn't changed. Unattended sessions (`claude -p`) are silent, and so is Linux.

```
/fa-general:sounds off
/fa-general:sounds on
/fa-general:sounds test
/fa-general:sounds status
```

`off` applies at once to every session on the machine and survives updates. If
you had set up the same sounds in `settings.json` by hand, remove them there, or
they play twice; `status` tells you.

## On-call (fa-general)

Four skills for the person on call. They watch the Slack channels where Grafana
and Datadog alerts arrive, look for the cause of each new alert, and write the
handoff. **They were built from documentation and have not been tried yet with a
real Slack, Grafana or Datadog.**

```
/fa-general:oncall-setup
/fa-general:oncall-alert-analyze https://<workspace>.slack.com/archives/<channel ID>/p<digits>
/fa-general:oncall-monitor start
/fa-general:oncall-handoff Sam
```

- `oncall-setup` asks for the settings, checks the tools and saves. Run it again
  to change a setting.
- `oncall-alert-analyze` takes a Slack link or the alert's text. The agent
  `fa-general:oncall-investigator` looks for the cause in Grafana, saved Datadog
  answers and your local repos.
- `oncall-monitor` checks on a schedule and sends you the findings as a Slack
  direct message, with a push notification. `stop` and `status` work too.
- `oncall-handoff` writes the handoff for the next person from the shift log and
  the Slack threads.

The skills never act on production: they suggest next steps, and a person carries
them out. The monitor sends direct messages to you without asking. Only the
handoff posts to a channel, and only after your yes.

### What to connect

- **Slack** (required): an MCP connector that can read channels and threads, find
  users and send messages.
- **Grafana**: an MCP connector that can query metrics and logs and read alert
  rules. Give it a service account with the Viewer role, and start its server
  with `--disable-write`: the investigator is told only to read, but these two
  make sure of it.
- **Datadog**: its command-line tool [`pup`](https://github.com/datadog-labs/pup).
  Log in with `pup auth login --read-only`, and again every 30 days, when the
  login ends.

You need Slack and at least one of the other two. To drop Datadog later, run
`/fa-general:oncall-setup` and choose Grafana alone.

### Schedule

The schedule is a cron expression in the machine's local time:

- `*/5 7-18 * * *` (the default): every 5 minutes, every day, from 07:00 to 18:55
- `*/5 7-18 * * 1-5`: the same, Monday to Friday

Hours are whole: `7-18` includes all of the hour from 18:00, so "until 19:00" is
`7-18`. While a shift is active, alerts from outside these hours are reported at
the first check of the day.

### Limits of the monitor

- The session must stay open and the machine awake. If not, checks are missed;
  the next check catches up, after `/fa-general:oncall-monitor` if the session
  was closed.
- After `/fa-general:oncall-monitor stop`, nothing is caught up: the next start
  begins a new shift from that moment.
- The schedule ends after 30 days. `/fa-general:oncall-monitor` starts it again.
- One check investigates up to 4 alerts. If more than 5 wait, you get the titles
  of all of them, and the rest are not investigated; use `oncall-alert-analyze`
  for those that matter.

### Permission rules

A permission prompt would hold up the monitor while you are away, so setup offers
to add rules to `.claude/settings.local.json` of the current project. Start the
monitor in that project, and run setup again after each update of the plugin,
because the rules contain its version.

**The rule for sending Slack messages lets every session in that project send any
message, to anyone, without asking.** The rules for your repos let those sessions
read everything in them.

### Stored data

Everything is in `~/.claude/plugins/data/fa-general-flumen-alba/`, as plain text:

- `oncall.json`: the settings, also the address of your Slack workspace if the
  connector gives no links to messages. No password or token is stored.
- `oncall-state.json`: the shift, the alerts and the findings, which can quote log
  lines. Starting a new shift removes alerts that were resolved more than 7 days
  ago.
- `evidence/`: Datadog's answers, with logs. Those older than 7 days are removed
  at the next Datadog query, so after dropping Datadog, delete the folder yourself.

Uninstalling the plugin deletes this folder, unless you add `--keep-data` to
`claude plugin uninstall`.

## Platform support

`fa-cycle` runs on macOS, Linux and Windows. It needs `git` and Python 3.8 or
later; on Windows, Claude Code's Git Bash supplies `sh` and `bash`.

**Rule: every change must keep working on both Windows and macOS.** Most of
the code is written on Windows, so check a change against these points before
it is merged:

- **Python command.** macOS and Linux have only `python3`, and a python.org
  install on Windows has only `python`. Hook commands start Python through
  `sh "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh" <script>`, which picks whichever is
  there. Commands in skills, agents, docs and eval fixtures say `python3`; the
  skills tell Claude to fall back to `python`. Never write a bare `python`
  command. Tests start scripts with `sys.executable`.
- **Paths.** One file can have two names: on macOS `/var` is `/private/var`,
  and on Windows a folder can have an 8.3 short name (`IGORSO~1`). Compare
  paths with `paths.key()` and make git paths with `paths.rel()`
  (`skills/run-plan/paths.py`), never by comparing text. Use `/` in paths
  passed to git.
- **Shells.** Commands run in bash: Git Bash on Windows, and the old bash 3.2
  on macOS. Use only POSIX `sh` features in `.sh` files, no GNU-only flags
  (`sed -i` without a suffix, `date -d`, `readlink -f`, `grep -P`). zsh is the
  macOS default shell, so anything that matches shell commands, such as the
  guard's `if` filters, must cover `zsh` as well as `bash` and `sh`.
- **File modes.** Windows ignores the executable bit, so set it in git for
  every `.sh` file: `git update-index --chmod=+x <file>`.
- **Text.** Open files with `encoding="utf-8"`, and accept both `\n` and
  `\r\n` line endings in anything that parses text.

`hooks/test_portability.py` checks the mechanical parts (hook commands, no
bare `python`, the shells in the guard filter, executable `.sh` files), and
`skills/run-plan/test_paths.py` checks the path helpers. They run on every
platform, but some cases are skipped on a platform where they can't occur.
Run the verify commands on a Mac before a release.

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

A branch that changes a plugin must bump `version` in that plugin's
`.claude-plugin/plugin.json` (once per branch is enough): GitHub installs cache
each version separately. `scripts/check_versions.py` checks this against `main`,
and verify runs it.

A branch that changes the workflow must also check this README and its diagram;
`CLAUDE.md` says how. `scripts/check_docs.py` checks the names in them and that
the `docs checked` line has the plugin's current version, and verify runs it.

## Appendix 1. Using the plugins without installing them

Use this when `claude plugin install` isn't an option, for example because
something on the machine clears `~/.claude/plugins` or removes the marketplace.
Claude Code then reads the plugins straight from a clone of this repo. It needs
Claude Code 2.1.280 or later (`claude --version`).

On macOS (zsh):

```sh
git clone https://github.com/flumen-alba/fa-claude-plugin ~/code/fa-claude-plugin
echo 'export CLAUDE_CODE_PLUGIN_DIRS="$HOME/code/fa-claude-plugin/plugins"' >> ~/.zshrc
source ~/.zshrc
claude plugin list
```

The list should show `fa-cycle@inline` and `fa-general@inline` as loaded, under
"Session-only plugins". If it doesn't, managed settings may have turned this
off. On a managed machine, check that loading your own plugins is allowed.

- **Paths.** Use absolute paths: Claude Code skips relative ones. Keep the
  clone outside `~/.claude`. To load only one plugin, end the path with
  `/plugins/fa-cycle` or `/plugins/fa-general`. To list several paths, separate
  them with `:` (`;` on Windows).
- **One session only.** Run
  `claude --plugin-dir ~/code/fa-claude-plugin/plugins` instead of setting the
  variable. Don't rely on the flag for unattended runs: `headless.py` starts
  its own `claude` sessions and doesn't pass the flag on, but they do inherit
  the variable.
- **Apps opened from the Dock** may not see a variable set in `~/.zshrc`.
- **Update.** Run `git -C ~/code/fa-claude-plugin pull`, then `/reload-plugins`
  or start a new session. You get whatever branch the clone has checked out.
- **Already installed plugins.** The copy from the clone replaces an installed
  plugin of the same name, so hooks don't run twice.
- **Sounds.** `/fa-general:sounds off` is saved in
  `~/.claude/plugins/data/fa-general-inline/`, apart from an installed copy's
  setting. If that folder is cleared, sounds are on again.
- **On-call.** The on-call settings, alerts and findings are in the same folder,
  also apart from an installed copy's. If it is cleared, run
  `/fa-general:oncall-setup` again.

Skills, agents and hooks work, under the same names, as in an installed plugin.
