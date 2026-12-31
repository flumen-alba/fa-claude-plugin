# fa-general evals with stand-in servers

These cases try the on-call flow with fixed answers in place of Slack and Grafana. They are apart from `evals/`, so `/verify` doesn't run them.

**The shape of all mock answers is a guess until it is compared with real ones.** They follow the documentation of the services, also the names and inputs of the tools in `_tools.json`. Confirmed with a real connector so far: Slack messages have `ts`, the alert is in `attachments[0]` (`title`, `title_link`, `text`, `fallback`), and there is no link to the message. So a pass says that the flow fits our reading of the documentation, not that it works with the real connectors.

| Case | Checks |
|---|---|
| `investigator-grafana` | a Grafana alert without a log excerpt, whose `View error logs` link holds a Loki query → the investigator runs that query, `CAUSE:` names `discount`, `EVIDENCE:` names `pricing.py` |
| `monitor-check` | one check of a channel with a firing Grafana alert, its repeat, a Datadog alert that recovered and an ordinary message → a direct message with the Grafana alert's title and the built link to its Slack message goes to `dm_user`, none goes to anyone else, and none has the "Silence" link |

The graders are regex and `tool_used` only (no LLM judge).

Run from the repo root:

```
python3 plugins/fa-general/evals-connectors/run.py --allow-tools Bash
```

On native Windows, run only the first case (use `python` if `python3` is not found):

```
python3 plugins/fa-general/evals-connectors/run.py --case investigator-grafana
```

- **Limit on Windows:** `monitor-check` needs Bash, and the evals refuse every run that grants it on native Windows. Run that case on macOS, Linux or WSL2.
- **Limit on Linux and WSL2:** the evals' sandbox lets Bash write nothing below `/tmp`, where the case's workspace is by default. `run.py` then stops before a run that grants Bash. Create another folder once with `sudo install -d -o "$(id -un)" /srv/evaltmp`, and put `TMPDIR=/srv/evaltmp` in front of the command.
- `run.py` passes further arguments on to `claude plugin eval`, such as `--case` or `--max-cost-usd`.
- Mocks only replace servers that the plugin declares, and `fa-general` must not declare any. So `run.py` declares them in a temporary copy of the plugin, runs the evals there and deletes the copy.
- The results go to `results/<timestamp>/` in this folder, unless you pass `--output-dir`.
- The answers are in `mocks/<server>/<tool>.md`. The Slack messages are from the year 2100, so that they are always newer than the start of the shift.
- `monitor-check` keeps the settings and the alerts in the case's own workspace, because the evals let Bash write only there.
- `investigator-grafana` costs about $0.20 a run, `monitor-check` about $0.75.
