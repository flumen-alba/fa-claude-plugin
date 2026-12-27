# 0006 — One ticket across several repos (stub)

- Date: 2026-12-26
- Status: Not started
- Plugin: `fa-cycle` (`plugins/fa-cycle/`)
- Depends on plans: 0005 (runs in a worktree), 0004 (`locate.py`, `map-dependencies`, `what-can-break`)

This is not a plan yet: it has no steps, and `run-plan` can't run it. It keeps the design that was taken out of plan 0004 on 2026-12-26, and the questions to answer before writing the steps.

## Goal

A ticket that touches repos A, B and C gets one folder with a worktree of each repo, on branches named after the ticket. One plan can work on all of them, and `what-can-break` checks against the ticket's copies.

## Decided

- One folder per ticket in the workspace, `worktrees/<ticket>/<repo>/`. `what-can-break` run from a ticket's folder uses that ticket's copy of a repo where there is one; the map is built only from the clones in `repos/`, so unfinished work never gets into it (user, 2026-12-24).

  ```
  <root>/
    .fa-workspace
    repos/
      platform/repoA/  platform/repoB/
      product-A/repoC/
    worktrees/                       (optional)
      PROJ-123/repoA/  PROJ-123/repoC/
  ```

## Taken from plan 0004

**`locate.py`**

- A ticket's copy of a repo is exactly `worktrees/<ticket>/<repo>/`, contains `.git`, and has the same folder name as its clone in `repos/`. When `cwd` is in `worktrees/<ticket>/` or below, each such copy replaces the path of the clone with that name; repos without a copy keep their clone's path. The name of the repo that contains `cwd` is found there in the same way.
- A folder in `worktrees/<ticket>/` without `.git`, or with no clone of that name, is skipped with the reason. Other tickets' folders are never looked at, and from anywhere else in the workspace `worktrees/` is ignored.
- A new argument `clones_only: bool = False` of `locate`, and the option `--clones`: always return the clones' paths, wherever `cwd` is; the name of the repo that contains `cwd` stays the same.
- The README says how to add a ticket's worktree: `git worktree add -b feat/PROJ-123 <root>/worktrees/PROJ-123/repoA main`, run in the clone.
- Accept when:
  - with real git worktrees of `repoA` and `repoC` in `worktrees/PROJ-123/`, a call from inside that `repoA` gives the name `repoA`, the ticket's paths for `repoA` and `repoC` and the clone's path for `repoB`; with `--clones` it gives three clone paths and the same name
  - from `worktrees/PROJ-123/` itself the paths are the ticket's and the name is `none`; from `worktrees/PROJ-456/` and from the root, no `PROJ-123` path is returned
  - a folder in `worktrees/PROJ-123/` with no clone of that name is skipped

**`map-dependencies`**

- Calls `locate.py --clones`, so a run started in a ticket's worktree still scans the clones. The skill file says why.

**`what-can-break`**

- Started in a ticket's worktree, it checks the other repos as `locate.py` gives them: that ticket's copy where there is one, the clone otherwise. It never passes `--clones`. The reply shown to the user names the repos that were checked in the ticket's worktree, because the result holds only if those branches are deployed too.
- Remove the limit that plan 0004 puts in the README about unfinished changes in another repo's worktree.

## Open questions

1. Where does a plan that spans repos live, and which repo's history holds its status? Today each step is one commit with the code and the plan together, in one repo.
2. Does a step belong to exactly one repo? That would keep one commit per step.
3. Which verify commands run after a step: only the changed repo's, or also those of the repos that use its data?
4. What does a blocked step in repo A mean for steps in repo B?
5. Do the scripts take a repo argument, or does `run-plan` change folders? They now find the repo from the current folder.
6. Does the plugin create and remove the worktrees, or does the user?
7. Is one plan per repo with a shared ticket name enough? It needs no change to `run-plan`, so try it on a real ticket before building more.
