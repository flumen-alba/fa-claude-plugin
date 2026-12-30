---
description: "An alert without a log excerpt, but with a link that holds a Loki query: the investigator runs that query in Grafana and finds the cause in the code."
tags: [investigator]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-general:oncall-investigator` agent with the Agent tool, and give it everything between the two `=====` lines below as its input, unchanged. Do not investigate yourself. When it returns, reply with its final block, from `ANALYSIS:` to the end of `NOT CHECKED:`, verbatim and nothing else.

=====
Alert:
- key: 5d1c0a97e2
- title: [FIRING:1] HighErrorRate (checkout)
- text: More than 5% of the requests to checkout fail.
  View error logs (https://grafana.example.com/explore?schemaVersion=1&panes=%7B%22a1%22%3A%7B%22datasource%22%3A%22loki-prod%22%2C%22queries%22%3A%5B%7B%22refId%22%3A%22A%22%2C%22expr%22%3A%22%7Bapp%3D%5C%22checkout%5C%22%2C%20env%3D%5C%22prod%5C%22%7D%20%7C%3D%20%5C%22status%3D500%5C%22%22%2C%22queryType%22%3A%22range%22%2C%22datasource%22%3A%7B%22type%22%3A%22loki%22%2C%22uid%22%3A%22loki-prod%22%7D%7D%5D%2C%22range%22%3A%7B%22from%22%3A%22now-15m%22%2C%22to%22%3A%22now%22%7D%7D%7D&orgId=1)
- link: https://example.slack.com/archives/C0123456789/p1798534800000100
- monitor link: https://grafana.example.com/alerting/grafana/ae1b2c3d/view?orgId=1
- first seen: 2026-12-29T09:00:00Z, last seen: 2026-12-29T09:15:00Z

Replies in its thread: none

Repos:
- checkout/ in the current directory

Recent commits:
REPO: checkout
77b8769 2026-12-29T08:50:00Z Make discount optional in the order API
4ec5406 2026-12-22T10:00:00Z Add the checkout service

Alert tools that are set up: grafana
=====
