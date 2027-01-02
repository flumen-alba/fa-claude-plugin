---
name: verify
description: Test commands for the fa-claude-plugin repo (plugin validation, hook and script unit tests, plugin evals). Use when asked to verify or test this repo, and before reporting work as done.
---

# verify

fa-cycle's `run-plan` reads the lines below with a script (see
`plugins/fa-cycle/templates/verify/SKILL.md` for the format). They run in
order from the repo root; each must exit 0.

- Test: `claude plugin validate .`
- Test: `sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/hooks && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/run-plan && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/write-plan && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/run-report && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/map-dependencies && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/what-can-break && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/setup-workspace && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/skills/worktree-create-for-ticket && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-cycle/evals/reviewer-sqli && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-general/skills/redate && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-general/skills/sounds && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s plugins/fa-general/skills/oncall-setup && sh plugins/fa-cycle/hooks/py.sh -m unittest discover -s scripts`
- Test: `sh plugins/fa-cycle/hooks/py.sh scripts/check_versions.py`
- Test: `sh plugins/fa-cycle/hooks/py.sh scripts/check_docs.py`
- Test: `claude plugin eval plugins/fa-cycle --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit -j 5`
- Test: `claude plugin eval plugins/fa-general --ablation none --runs 1 --trust-plugin --no-publish --scaffold -j 2`

The unit tests start Python through `plugins/fa-cycle/hooks/py.sh`, which picks
`python3` or `python`, so these lines work on macOS, Linux and Windows.

The `fa-cycle` eval run costs about $2 and takes a few minutes; see
`plugins/fa-cycle/evals/README.md`. The `fa-general` run has three cases; see
`plugins/fa-general/evals/README.md`.

`scripts/check_versions.py` fails when a plugin changed since `main` but its
version was not bumped. `scripts/check_docs.py` fails when the README or its
diagram no longer matches the plugin, or was not checked for its current
version (see `CLAUDE.md`). No lint or format tool is set up for this repo yet.
