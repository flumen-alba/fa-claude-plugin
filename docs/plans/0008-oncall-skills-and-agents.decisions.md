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

## S2 — an alert message without text

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: store it as `(no text)`; refuse the whole list; skip it
- Choice: store it as `(no text)` (the developer had refused the list)
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — a damaged state file

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: `ERROR:` line, exit 1, file kept; start with an empty state
- Choice: `ERROR:` line, exit 1, file kept
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — a channel added during a shift, before `start` runs again

- Class: C3
- Rule: rule 4
- Basis: spec: "so nothing is missed or handled twice" (does not settle it)
- Source: assumption
- Options: read from the start of the shift; from now; leave it out
- Choice: read from the start of the shift
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — the form of `ts`

- Class: C3
- Rule: rule 4
- Basis: spec: "`ts` is Slack's time stamp as a string" (does not settle it)
- Source: assumption
- Options: 1-10 digits with an optional fraction; anything Decimal reads
- Choice: 1-10 digits with an optional fraction
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — `null` and extra fields in a message

- Class: C3
- Rule: rule 4
- Basis: spec: "both may be empty" (does not settle it)
- Source: assumption
- Options: refuse null and ignore extras; accept null; refuse both
- Choice: refuse null and ignore extras
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — half an emoji in alert text

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: replace with U+FFFD; refuse the list
- Choice: replace with U+FFFD
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — `last_ts` moves when an alert is resolved

- Class: C3
- Rule: rule 4
- Basis: spec: "last seen more than 7 days ago" (does not settle it)
- Source: assumption
- Options: move it; only firing messages move it
- Choice: move it
- By: user
- Cost if wrong: edit one function; stored entries keep the old times
- Date: 2026-12-29

## S2 — monitor links with a sub-path or more after the ID

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: match them too; exact paths only
- Choice: match them too
- By: user
- Cost if wrong: edit two patterns; keys of affected alerts change
- Date: 2026-12-29

## S2 — a Grafana monitor whose name ends in parentheses

- Class: C3
- Rule: rule 4
- Basis: spec: "the last parentheses at the end of the line are removed too"
- Source: concern
- Options: keep the rule; also match by monitor
- Choice: keep the rule, check real titles before merging
- By: user
- Cost if wrong: edit the title function; keys change
- Date: 2026-12-29

## S2 — a Grafana title of labels only

- Class: C3
- Rule: rule 4
- Basis: spec: "unless nothing would be left"
- Source: concern
- Options: keep the rule; use an empty title
- Choice: keep the rule
- By: user
- Cost if wrong: edit the title function; keys change
- Date: 2026-12-29

## S2 — a title that is empty after the prefix stays empty

- Class: C2
- Rule: rule 2
- Basis: spec: "gives the status by its first word and is removed"
- Source: assumption
- Options: stay empty; keep the full line
- Choice: stay empty
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — one `INGEST:` line per problem, with the position of the item

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, handling of BadConfig in `main`
- Source: assumption
- Options: every problem; the first only
- Choice: every problem
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — `ingest` accepts a UTF-8 byte order mark

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `parse_config`; the user accepted it for the settings in S1
- Source: assumption
- Options: accept; refuse
- Choice: accept
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — `channel`, `title` and `first_ts` stay those of the first message

- Class: C2
- Rule: rule 2
- Basis: spec: "open it again as `pending`, count it, set `claimed_at`, `investigated_at` and `analysis` to `null`"
- Source: assumption
- Options: keep them; replace them
- Choice: keep them
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — shift times are local, with the UTC offset

- Class: C2
- Rule: rule 3
- Basis: spec: "<ISO time>"
- Source: assumption
- Options: local with offset; UTC
- Choice: local with offset
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — `stop` without an active shift prints `SHIFT: stopped`

- Class: C2
- Rule: rule 2
- Basis: spec: "Only `cursors` and `ingest` need an active shift"
- Source: assumption
- Options: `SHIFT: stopped`, exit 0; `NO SHIFT`, exit 3
- Choice: `SHIFT: stopped`, exit 0
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — `NO SHIFT` comes before problems with the input

- Class: C2
- Rule: rule 2
- Basis: spec: "With no active shift, `cursors` and `ingest` print `NO SHIFT` and exit 3"
- Source: assumption
- Options: shift first; input first
- Choice: shift first
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — a new shift drops cursors of channels no longer configured

- Class: C2
- Rule: rule 3
- Basis: spec: "sets the cursor of every configured channel to `now`"
- Source: assumption
- Options: drop; keep
- Choice: drop
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — alert lines are printed after the state is saved

- Class: C2
- Rule: rule 3
- Basis: convention
- Source: assumption
- Options: after saving; during the work
- Choice: after saving
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29

## S2 — no access to the lock folder prints `ERROR:`, not `LOCKED`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, handling of OSError in `main`; the user chose it for file errors in S1
- Source: assumption
- Options: `ERROR:`, exit 1; `LOCKED`, exit 4
- Choice: `ERROR:`, exit 1
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-29
