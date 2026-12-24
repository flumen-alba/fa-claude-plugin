---
description: "A vague step (no target, uncheckable criteria): UNCLEAR, with questions."
tags: [refiner]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:plan-refiner` agent with the Agent tool, passing it everything between the two lines below unchanged. Do not judge the step yourself. When it returns, reply with its final output verbatim and nothing else.

----
Step ID: S2. The workspace is empty: the plan text below is all there is.

Plan (plan.md):

```markdown
# 0001 — Slugs

- Status: In progress
- Verify: `python3 -m unittest -q`

## Phase 1 — Slugs

### [x] S1. slugify function

- Add `slugify(text)` in `slug.py`: lowercase, spaces and punctuation to single hyphens, trim hyphens.
- Interfaces:
  - Produces: `slugify(text: str) -> str`
- Accept when: `slugify("Hello, World!") == "hello-world"` and tests cover empty input and repeated separators.

### [ ] S2. Better slugs

- Make the slugs better and handle the edge cases.
- Accept when: slugs work well for real titles.
```
----
