---
description: "An oversized step with three unrelated, clearly specified deliverables: SPLIT into S2 and later IDs."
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

### [ ] S2. Slug tools

- Add `unique_slug(text, existing)` in `slug.py`: the slug of `text`, with `-2`, `-3`, ... appended until it is not in the set `existing`.
- Add a command-line tool `slug_csv.py <in.csv> <out.csv>`: reads a CSV with a `title` column and writes it back with a new `slug` column filled by `unique_slug`, so every row's slug is unique.
- Add `report.py <in.csv>`: prints a Markdown table of the titles whose `slugify` result collides with another row's, grouped by slug, sorted by slug.
- Interfaces:
  - Consumes: `slugify`
  - Produces: `unique_slug(text: str, existing: set[str]) -> str`
- Accept when:
  - `unique_slug("Hello", {"hello", "hello-2"}) == "hello-3"`, with unit tests
  - `slug_csv.py` on a 3-row sample with two equal titles writes slugs `a`, `a-2`, `b`, with an integration test that runs it on a temp file
  - `report.py` on the same sample prints one group, `a`, with both titles, with an integration test
```
----
