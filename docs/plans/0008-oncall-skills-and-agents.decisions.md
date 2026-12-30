# Decisions — 0008 — On-call skills and agent

## S1 — file errors print `ERROR: <reason>` and exit 1

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: `ERROR:` line and exit 1; exit 2; a traceback
- Choice: `ERROR:` line and exit 1
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — text with control characters is refused

- Class: C3
- Rule: rule 4
- Basis: none (code: plugins/fa-cycle/skills/map-dependencies/depmap.py:345 cleans output only)
- Source: assumption
- Options: refuse, and clean output lines; accept, and clean output lines
- Choice: refuse, and clean output lines
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — a UTF-8 byte order mark is accepted

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: accept; refuse as not JSON
- Choice: accept
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — several spaces between cron fields

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: accept and save as typed; require single spaces
- Choice: accept and save as typed
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — the verify skill runs the oncall-setup tests

- Class: C1
- Rule: rule 1 (tripwire: verify-commands)
- Basis: spec: "add the new test folder to the chained unit test line"
- Source: tripwire
- Options: approve; undo
- Choice: approve
- By: user
- Cost if wrong: edit one line
- Date: 2026-12-29

## S1 — missing repo folders are reported together with the other problems

- Class: C2
- Rule: rule 2
- Basis: spec: "For each problem, `config set` prints"
- Source: assumption
- Options: report folders only when the rest is valid; report them together
- Choice: report them together (the developer had chosen the other option)
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — wording for input that is not a JSON object

- Class: C2
- Rule: rule 3
- Basis: spec: "names the key (or says that the input isn't JSON)"
- Source: assumption
- Options: `CONFIG: input: ...`; a line without a key
- Choice: `CONFIG: input: ...`, and `CONFIG: oncall.json: ...` for the file
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — channel and user objects have exactly `id` and `name`

- Class: C2
- Rule: rule 2
- Basis: spec: "A missing key and an unknown key are problems"
- Source: assumption
- Options: refuse extra keys; ignore them; check the Slack ID format
- Choice: refuse extra keys, no check of the ID format
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — duplicate channels and repos are accepted

- Class: C2
- Rule: rule 2
- Basis: spec: "a non-empty list without duplicates" is said of `alert_sources` only
- Source: assumption
- Options: accept; refuse
- Choice: accept
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — steps in the schedule

- Class: C2
- Rule: rule 2
- Basis: spec: "`*` and a range may have a step `/n`, with `n` at least 1"
- Source: assumption
- Options: refuse `5/10` and set no upper limit; accept `5/10`; limit the step
- Choice: refuse `5/10` and set no upper limit
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S1 — `SAVED:` prints the absolute path

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: absolute path; path as given
- Choice: absolute path
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2026-12-29

## S1 — `write_json` uses a unique temporary file and `fsync`

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: unique name and `fsync`; a fixed `.tmp` name
- Choice: unique name and `fsync`
- By: auto
- Cost if wrong: edit one function
- Date: 2026-12-29

## S1 — `main` takes a text or byte stream and gives commands `(args, stdin, now)`

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: text or bytes; one of them only
- Choice: text or bytes
- By: auto
- Cost if wrong: edit one function and the tests that call it
- Date: 2026-12-29

## S1 — `BadConfig` carries a `problems` tuple

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/redate/redate.py:45
- Source: assumption
- Options: a tuple; one message
- Choice: a tuple
- By: auto
- Cost if wrong: edit one class and its callers
- Date: 2026-12-29

## S1 — `parse_config` takes an optional `checks` argument

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: a third argument; a flag; a separate check after parsing
- Choice: a third argument
- By: auto
- Cost if wrong: edit one function and its caller
- Date: 2026-12-29
