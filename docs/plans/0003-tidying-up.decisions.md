# Decisions — 0003 — Tidying up after plan 0002

## S1 — stop the process group with SIGKILL, no SIGTERM first

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: SIGKILL; SIGTERM then SIGKILL after a grace period; SIGTERM only
- Choice: SIGKILL, to match `taskkill /F` on Windows
- By: auto
- Cost if wrong: edit stop_session and its test
- Date: 2026-12-24

## S1 — Ctrl+C during a session stops the session's whole process tree

- Class: C2
- Rule: rule 2 (code)
- Basis: code: plugins/fa-cycle/skills/run-plan/headless.py:127 (the old `subprocess.run` already killed the session on KeyboardInterrupt; keeping that rules out leaving it orphaned)
- Source: assumption
- Options: stop the group and re-raise; let the interrupt orphan the session
- Choice: stop the group and re-raise
- By: auto
- Cost if wrong: edit run_session's except branch
- Date: 2026-12-24

## S1 — ignore errors while stopping the group, then always wait

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: ignore ProcessLookupError/PermissionError and taskkill's exit code; report a failure to stop
- Choice: ignore, then proc.wait()
- By: auto
- Cost if wrong: edit stop_session
- Date: 2026-12-24

## S1 — taskkill output goes to DEVNULL

- Class: C2
- Rule: rule 3 (not visible)
- Basis: none
- Source: assumption
- Options: DEVNULL; capture and print
- Choice: DEVNULL
- By: auto
- Cost if wrong: one argument
- Date: 2026-12-24

## S1 — plugin version 0.2.5 -> 0.2.6

- Class: C2
- Rule: rule 2 (spec)
- Basis: spec: "The plugin version in `plugins/fa-cycle/.claude-plugin/plugin.json` is bumped once for the branch, with the first step's commit."
- Source: assumption
- Options: 0.2.6 (patch); 0.3.0
- Choice: 0.2.6, a fix branch
- By: auto
- Cost if wrong: edit one line
- Date: 2026-12-24

## S1 — fake claude gets a `child` action; the test uses --timeout 2

- Class: C2
- Rule: rule 3 (test layout)
- Basis: code: plugins/fa-cycle/skills/run-plan/test_headless.py:56-58
- Source: assumption
- Options: new `child` key with --timeout 2; reuse --timeout 1
- Choice: new `child` key, --timeout 2
- By: auto
- Cost if wrong: edit the test
- Date: 2026-12-24
