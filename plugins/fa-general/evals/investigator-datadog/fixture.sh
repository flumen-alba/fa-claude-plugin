#!/usr/bin/env bash
# Workspace for investigator-datadog: the one of investigator-known-cause, and the
# answers of Datadog that `datadog.py fetch` would have saved.
set -euo pipefail
bash "$(dirname "${BASH_SOURCE[0]}")/../investigator-known-cause/fixture.sh"
folder=evidence/8b3e6f2d14
mkdir -p "$folder"

cat > "$folder/monitor.json" <<'JSON'
{
  "id": 4211,
  "name": "Checkout error rate",
  "type": "query alert",
  "query": "sum(last_5m):sum:trace.http.request.errors{service:checkout,env:prod}.as_count() > 50",
  "tags": ["service:checkout", "env:prod"],
  "options": {"thresholds": {"critical": 50}}
}
JSON
# One point every 5 minutes, from 08:45 to 09:15 UTC.
cat > "$folder/metric.json" <<'JSON'
{
  "status": "ok",
  "series": [
    {
      "metric": "trace.http.request.errors",
      "scope": "env:prod,service:checkout",
      "pointlist": [
        [1798533900000, 1], [1798534200000, 0], [1798534500000, 2], [1798534800000, 64],
        [1798535100000, 118], [1798535400000, 121], [1798535700000, 117]
      ]
    }
  ]
}
JSON
cat > "$folder/logs.json" <<'JSON'
{
  "data": [
    {
      "id": "log-1",
      "type": "log",
      "attributes": {
        "timestamp": "2026-12-29T08:57:12Z",
        "service": "checkout",
        "status": "error",
        "message": "POST /checkout 500\nTraceback (most recent call last):\n  File \"/app/src/api.py\", line 11, in post_checkout\n    return 200, {\"id\": order[\"id\"], \"total\": total(order)}\n  File \"/app/src/pricing.py\", line 10, in total\n    discount = order[\"discount\"]\nKeyError: 'discount'"
      }
    },
    {
      "id": "log-2",
      "type": "log",
      "attributes": {
        "timestamp": "2026-12-29T09:01:40Z",
        "service": "checkout",
        "status": "error",
        "message": "POST /checkout 500\nTraceback (most recent call last):\n  File \"/app/src/api.py\", line 11, in post_checkout\n    return 200, {\"id\": order[\"id\"], \"total\": total(order)}\n  File \"/app/src/pricing.py\", line 10, in total\n    discount = order[\"discount\"]\nKeyError: 'discount'"
      }
    }
  ]
}
JSON
cat > "$folder/changes.json" <<'JSON'
{
  "data": [
    {
      "type": "deployment",
      "service": "checkout",
      "env": "prod",
      "timestamp": "2026-12-29T08:56:00Z",
      "title": "Deployment of checkout: Make discount optional in the order API"
    }
  ]
}
JSON
