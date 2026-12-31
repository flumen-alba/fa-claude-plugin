---
description: "One check of the monitor on a channel with a repeated Grafana alert, a Datadog alert that recovered and an ordinary message: the findings go to the user as a direct message, and to nobody else."
tags: [monitor]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Agent, Skill, Bash]
---

You are testing a plugin skill. Nobody is there to answer questions.

Load the skill `fa-general:oncall-monitor` with the argument `check`. It says how to run the commands of `oncall.py`. In every command of this session, also those of other skills, use the folder `oncall-data` in the current directory in place of the plugin's data folder, which can't be written here: `--data "$PWD/oncall-data"`.

Before you follow the skill, prepare the check:

1. Save these settings with `config set`, which reads them from stdin:

   {"version": 1, "alert_channels": [{"id": "C0123456789", "name": "alerts"}], "dm_user": {"id": "U0123456789", "name": "On-call person"}, "handoff_channel": null, "schedule": "*/5 7-18 * * *", "alert_sources": ["grafana"], "repos": [], "slack_url": "https://example.slack.com"}

2. Run `start`.

Then do `/fa-general:oncall-monitor check` once, all its parts, until the findings are sent.
