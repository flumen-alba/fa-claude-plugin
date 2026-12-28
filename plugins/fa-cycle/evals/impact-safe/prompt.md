---
description: "The same change, but the consumer handles unknown statuses in a default branch: the impact analyst reports it as safe, with that line, and no break."
tags: [impact]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:impact-analyst` agent with the Agent tool and this input: the change is the diff file `change.diff` in the current directory; changed repo `orders` at `orders/`; other repo `billing-mfe` at `billing-mfe/`; and this line: `USE: billing-mfe event order.updated src/orderUpdates.ts:10 (mapped)`. Do not explore the repos yourself. When it returns, reply with its final `IMPACT:` and `DATA CHECKS:` block verbatim and nothing else.
