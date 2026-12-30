{
  "ok": true,
  "messages": [
    {
      "type": "message",
      "user": "U0DATADOG01",
      "ts": "4102446000.000100",
      "text": "",
      "attachments": [
        {
          "color": "good",
          "title": "Recovered: Payment queue is long",
          "title_link": "https://datadog.example.com/monitors/4211?event_id=1&link_event_ts=4102446000000&from_ts=4102445100000&to_ts=4102446000000",
          "text": "More than 1000 payments wait.\n<https://datadog.example.com/monitors/4211|Monitor> · <https://datadog.example.com/dashboard/abc-123|Dashboard>\nNotified: #alerts"
        }
      ],
      "permalink": "https://example.slack.com/archives/C0123456789/p4102446000000100"
    },
    {
      "type": "message",
      "user": "U0GRAFANA01",
      "ts": "4102445700.000100",
      "text": "",
      "attachments": [
        {
          "color": "#D63232",
          "title": "[FIRING:1] HighErrorRate (checkout)",
          "title_link": "https://grafana.example.com/alerting/grafana/ae1b2c3d/view?orgId=1",
          "text": "More than 5% of the requests to checkout fail.\n<https://grafana.example.com/explore?schemaVersion=1&panes=%7B%22a1%22%3A%7B%22datasource%22%3A%22loki-prod%22%2C%22queries%22%3A%5B%7B%22refId%22%3A%22A%22%2C%22expr%22%3A%22%7Bapp%3D%5C%22checkout%5C%22%2C%20env%3D%5C%22prod%5C%22%7D%20%7C%3D%20%5C%22status%3D500%5C%22%22%2C%22queryType%22%3A%22range%22%2C%22datasource%22%3A%7B%22type%22%3A%22loki%22%2C%22uid%22%3A%22loki-prod%22%7D%7D%5D%2C%22range%22%3A%7B%22from%22%3A%22now-15m%22%2C%22to%22%3A%22now%22%7D%7D%7D&orgId=1|View error logs>\n<https://grafana.example.com/alerting/silence/new?alertmanager=grafana&matcher=alertname%3DHighErrorRate&orgId=1|Silence this alert>"
        }
      ],
      "permalink": "https://example.slack.com/archives/C0123456789/p4102445700000100"
    },
    {
      "type": "message",
      "user": "U0987654321",
      "ts": "4102445400.000100",
      "text": "Good morning! Who is on duty today?",
      "permalink": "https://example.slack.com/archives/C0123456789/p4102445400000100"
    },
    {
      "type": "message",
      "user": "U0DATADOG01",
      "ts": "4102445100.000100",
      "text": "",
      "attachments": [
        {
          "color": "danger",
          "title": "Triggered: Payment queue is long",
          "title_link": "https://datadog.example.com/monitors/4211?event_id=1&link_event_ts=4102445100000&from_ts=4102444200000&to_ts=4102445100000",
          "text": "More than 1000 payments wait.\n<https://datadog.example.com/monitors/4211|Monitor> · <https://datadog.example.com/dashboard/abc-123|Dashboard>\nNotified: #alerts"
        }
      ],
      "permalink": "https://example.slack.com/archives/C0123456789/p4102445100000100"
    },
    {
      "type": "message",
      "user": "U0GRAFANA01",
      "ts": "4102444800.000100",
      "text": "",
      "attachments": [
        {
          "color": "#D63232",
          "title": "[FIRING:1] HighErrorRate (checkout)",
          "title_link": "https://grafana.example.com/alerting/grafana/ae1b2c3d/view?orgId=1",
          "text": "More than 5% of the requests to checkout fail.\n<https://grafana.example.com/explore?schemaVersion=1&panes=%7B%22a1%22%3A%7B%22datasource%22%3A%22loki-prod%22%2C%22queries%22%3A%5B%7B%22refId%22%3A%22A%22%2C%22expr%22%3A%22%7Bapp%3D%5C%22checkout%5C%22%2C%20env%3D%5C%22prod%5C%22%7D%20%7C%3D%20%5C%22status%3D500%5C%22%22%2C%22queryType%22%3A%22range%22%2C%22datasource%22%3A%7B%22type%22%3A%22loki%22%2C%22uid%22%3A%22loki-prod%22%7D%7D%5D%2C%22range%22%3A%7B%22from%22%3A%22now-15m%22%2C%22to%22%3A%22now%22%7D%7D%7D&orgId=1|View error logs>\n<https://grafana.example.com/alerting/silence/new?alertmanager=grafana&matcher=alertname%3DHighErrorRate&orgId=1|Silence this alert>"
        }
      ],
      "permalink": "https://example.slack.com/archives/C0123456789/p4102444800000100"
    }
  ],
  "has_more": false
}
