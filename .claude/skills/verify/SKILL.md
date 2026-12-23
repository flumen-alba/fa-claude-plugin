---
name: verify
description: Test commands for the fa-claude-plugin repo (plugin validation, hook and script unit tests, plugin evals). Use when asked to verify or test this repo, and before reporting work as done.
---

# verify

fa-cycle's `run-plan` reads the lines below with a script (see
`plugins/fa-cycle/templates/verify/SKILL.md` for the format). They run in
order from the repo root; each must exit 0.

- Test: `claude plugin validate .`
- Test: `python -m unittest discover -s plugins/fa-cycle/hooks && python -m unittest discover -s plugins/fa-cycle/skills/run-plan && python -m unittest discover -s plugins/fa-cycle/skills/write-plan && python -m unittest discover -s plugins/fa-cycle/skills/run-report`
- Test: `claude plugin eval plugins/fa-cycle --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit -j 5`

The eval run costs about $2 and takes a few minutes; see
`plugins/fa-cycle/evals/README.md`. No lint or format tool is set up for this
repo yet.
