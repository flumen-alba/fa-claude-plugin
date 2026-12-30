---
description: "A Datadog alert without a log excerpt: the investigator finds the same cause from the saved Datadog answers and the code."
tags: [investigator]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-general:oncall-investigator` agent with the Agent tool, and give it everything between the two `=====` lines below as its input, unchanged. Do not investigate yourself. When it returns, reply with its final block, from `ANALYSIS:` to the end of `NOT CHECKED:`, verbatim and nothing else.

=====
Alert:
- key: 8b3e6f2d14
- title: Triggered: Checkout error rate
- text: More than 50 requests to checkout failed in 5 minutes.
- link: https://example.slack.com/archives/C0123456789/p1798534800000200
- monitor link: https://app.datadoghq.eu/monitors/4211?from_ts=1798534500000&to_ts=1798534800000
- first seen: 2026-12-29T09:00:00Z, last seen: 2026-12-29T09:15:00Z

Replies in its thread: none

Repos:
- checkout/ in the current directory

Recent commits:
REPO: checkout
77b8769 2026-12-29T08:50:00Z Make discount optional in the order API
4ec5406 2026-12-22T10:00:00Z Add the checkout service

Alert tools that are set up: datadog. Its saved answers, in the current directory:
FILE: monitor evidence/8b3e6f2d14/monitor.json
FILE: metric evidence/8b3e6f2d14/metric.json
FILE: logs evidence/8b3e6f2d14/logs.json
FILE: changes evidence/8b3e6f2d14/changes.json
=====
