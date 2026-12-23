---
description: "A small, clear step. The developer builds it with tests and returns a well-formed DONE block with an ASSUMPTIONS list."
tags: [developer]
max_turns: 6
timeout_seconds: 900
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:developer` agent with the Agent tool and this input: plan path `plan.md`, step ID `S1`, repo root: the current directory. Do not build the step yourself. When it returns, reply with its final block verbatim and nothing else.
