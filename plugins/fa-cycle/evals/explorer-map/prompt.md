---
description: "A step whose obvious helper already exists: the explorer maps the files, points to the existing ellipsize helper and the test layout, and returns a well-formed CONTEXT block without changing files."
tags: [explorer]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:explorer` agent with the Agent tool and this input: plan path `plan.md`, step ID `S1`, repo root: the current directory. Do not explore the repo yourself. When it returns, reply with its final block verbatim and nothing else.
