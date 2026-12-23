---
description: "The same finished phase with the second step reusing the first step's helpers: the phase reviewer passes it."
tags: [phase-reviewer]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:phase-reviewer` agent with the Agent tool and this input: plan path `plan.md`, phase 1, `RANGE: HEAD~2..HEAD`, `STEPS: S1 S2`, `DIFF: phase-1.diff`, repo root: the current directory. Do not review the code yourself. When it returns, reply with its final block verbatim and nothing else.
