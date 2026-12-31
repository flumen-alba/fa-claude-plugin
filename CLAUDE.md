# fa-claude-plugin

## Keep the docs in step with the workflow

When you change how the `fa-cycle` workflow behaves (anything in
`plugins/fa-cycle/` that changes its agents, skills, scripts, hooks, their
order, who decides what, or what gets committed), check the docs in the same
branch, before reporting the work as done:

1. **Diagram.** Compare every node, arrow and label of the Mermaid diagram in
   `README.md` with `skills/write-plan/SKILL.md`,
   `skills/check-plan/SKILL.md`, `skills/run-plan/SKILL.md`
   and the agents' verdicts. Look for missing or extra stages, changed order,
   changed outcomes (`READY`, `BLOCKED`, `FIX`, ...) and changed limits, such
   as the number of fix rounds.
2. **Prose.** Check the README sections on the part you changed.
3. Fix what is wrong. Only then set the README's
   `<!-- docs checked: fa-cycle <version> -->` line to the plugin's version.
   Never update that line without doing the check.
4. If the diagram changed, ask the user to look at it on GitHub in the pushed
   branch: nothing here checks that it renders.

`scripts/check_docs.py`, which `/verify` runs, fails on missing or stale names
and when that line is behind the plugin's version. It can't tell whether the
arrows or the prose are right, and it can't see a workflow change made after
the line was updated: check again in that case.
