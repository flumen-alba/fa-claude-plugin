#!/usr/bin/env bash
# Workspace for the developer case: a git repo holding only a one-step plan.
set -euo pipefail
cat > plan.md <<'PLAN'
# 0001 — Slugify

- Status: In progress
- Verify: `python3 -m unittest -q`

## Phase 1 — Core

### [~] S1. slugify function

- Add `slugify(text)` in `slug.py`: lowercase, spaces and punctuation to single hyphens, trim hyphens.
- Interfaces:
  - Produces: `slugify(text: str) -> str`
- Accept when: `slugify("Hello, World!") == "hello-world"` and tests cover empty input and repeated separators.
PLAN
git init -q
git add plan.md
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "plan"
