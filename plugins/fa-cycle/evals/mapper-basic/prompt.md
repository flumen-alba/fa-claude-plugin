---
description: "A small repo that shares an event, an endpoint and a storage key through constants: the mapper names each one as it is at run time, on the right side, gives both the file that uses a constant and the one that defines it, and lists the topic built at runtime as unresolved instead of guessing it."
tags: [mapper]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:dependency-mapper` agent with the Agent tool and this input: repo name `checkout`, repo path: the current directory, HEAD commit `4f2a9c1d7e3b5a6088c1d2e3f4a5b6c7d8e9f012`, today's date `2026-12-27`. Do not explore the repo yourself. When it returns, reply with its final `FACTS:` and `UNRESOLVED:` sections verbatim, including the code fence, and nothing else.
