# 0004 — Idea: validate what-can-break against past incidents

- Date: 2026-12-24
- Status: idea, not planned. Cut from `docs/plans/0004-map-deps-and-what-can-break.md` to keep that plan small.

**Question it answers:** would `map-dependencies` and `what-can-break` have caught breaks that really reached production, and how often do they raise false alarms?

## By hand (try this first)

1. Pick 3–5 past incidents where a change in one repo broke another, and a few changes that were harmless.
2. For each, clone the repos involved into a temporary folder. Check out the changed repo at the breaking commit, and the others as they were just before that change was deployed.
3. Run `/fa-cycle:map-dependencies`, then `/fa-cycle:what-can-break <base>..<head>` from the changed repo's clone. Pass `--map` and `--repo` so that they use the clones. Don't tell the session what broke.
4. Note for each incident whether the consumer was in the map, and whether the report has a `BREAKS` line for it. For harmless changes, count the `BREAKS` lines.

How to read the results:

- Not in the map and not found: improve the mapper, or add runtime sources such as broker subscriptions.
- In the map but not found: improve the `impact-analyst` agent.
- Many false alarms: tighten what counts as proof for `BREAKS`.

Keep notes on incidents in the workspace's `knowledge-base/incidents/`, not in this repo: they describe private repos.

## As a script (only if replays become frequent)

A `replay.py` with two commands:

- `prepare` reads an incident file (changed repo, base and head commits, the commit of each other repo, the expected break), makes the clones, and prints the commands to run without revealing the expected break.
- `score` compares each report with the expected break and prints the totals: found, in the map, false alarms.
