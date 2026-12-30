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

## S3 — `sent` changes only analyzed alerts

- Class: C3
- Rule: rule 4
- Basis: spec: "sets the state of these alerts to `notified`" (the concern is that this can lose an alert)
- Source: concern
- Options: only `analyzed` alerts; any alert
- Choice: only `analyzed` alerts, and the plan's text is changed to say so
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — one unknown key among several

- Class: C3
- Rule: rule 4
- Basis: spec: "An unknown key prints `NO ALERT: <key>` and exits 2" (does not settle the other keys)
- Source: assumption
- Options: change nothing; change the known ones
- Choice: change nothing
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — the oldest alert is the one with the earliest `first_ts`

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: `first_ts`; `last_ts`
- Choice: `first_ts`
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `--limit` below 1

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: usage error; allow 0
- Choice: usage error
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — Markdown characters in the `log`

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: leave them; escape them
- Choice: leave them, line breaks become spaces
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `claim` also gives out resolved alerts

- Class: C2
- Rule: rule 2
- Basis: spec: "the oldest alerts whose state is `pending`, or `investigating` since 20 minutes or more"
- Source: assumption
- Options: give them out; skip them
- Choice: give them out
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — expired claims do not count towards a storm

- Class: C2
- Rule: rule 2
- Basis: spec: "When more than 5 alerts are `pending`, it gives out the oldest `<n>`, leaves the others `pending`"
- Source: assumption
- Options: count pending ones only; count both
- Choice: count pending ones only
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `listed` prints a line only for alerts it changed

- Class: C2
- Rule: rule 2
- Basis: spec: "sets those of the given alerts that are `pending` to `listed`"
- Source: assumption
- Options: changed ones; every given key
- Choice: changed ones
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — a key given twice is handled once

- Class: C2
- Rule: rule 2
- Basis: spec: "Prints `SENT: <key>` for each" of "these alerts"
- Source: assumption
- Options: once; twice
- Choice: once
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `record` accepts an alert in any state

- Class: C2
- Rule: rule 2
- Basis: spec: "stores it as `analysis`, sets the state to `analyzed`"
- Source: assumption
- Options: any state; only `investigating`
- Choice: any state
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `record` ignores extra fields

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `_check_message`; the user chose the same for `ingest` in S2
- Source: assumption
- Options: ignore; refuse; store
- Choice: ignore
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `record` accepts empty texts and lists

- Class: C2
- Rule: rule 2
- Basis: spec: "`evidence`, `next_steps` and `not_checked` are lists of strings; the others are strings"
- Source: assumption
- Options: accept; refuse an empty cause
- Choice: accept
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — one `RECORD:` line per problem, `RECORD: input:` for input that is not an object

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `parse_config`
- Source: assumption
- Options: every problem; the first only
- Choice: every problem
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `record` accepts a byte order mark and replaces half an emoji

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `parse_messages`; the user chose both in S1 and S2
- Source: assumption
- Options: accept and replace; refuse
- Choice: accept and replace
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `record` reports an unknown key before problems with the input

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `cmd_ingest` checks the shift first
- Source: assumption
- Options: key first; input first
- Choice: key first
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `failure` reads the reason and does not keep it

- Class: C2
- Rule: rule 2
- Basis: spec: "The time of the last `NOTIFY` is kept in the state as `failed_at`"
- Source: assumption
- Options: do not keep it; store it; print it
- Choice: do not keep it
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `start` and `stop` do not clear `failed_at`

- Class: C2
- Rule: rule 2
- Basis: spec: "A successful `ingest` clears it"
- Source: assumption
- Options: keep it; clear it
- Choice: keep it
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — `status` exits 0 without a shift and counts all stored alerts

- Class: C2
- Rule: rule 2
- Basis: spec: "Only `cursors` and `ingest` need an active shift"; "for each state that occurs"
- Source: assumption
- Options: exit 0, all alerts; exit 3; open alerts only
- Choice: exit 0, all alerts
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — layout of `log`

- Class: C2
- Rule: rule 3
- Basis: spec: "with title, count, first and last time, link, cause, confidence, impact and next steps"
- Source: assumption
- Options: a heading and bullets per alert; a table; one line
- Choice: a heading and bullets per alert
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — empty values in `log`

- Class: C2
- Rule: rule 3
- Basis: spec: "An alert without findings says `not investigated`"
- Source: assumption
- Options: show `none` or `(no title)`; leave them out
- Choice: show `none` or `(no title)`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S3 — "seen since the shift started" goes by `last_ts`

- Class: C2
- Rule: rule 2
- Basis: spec: "the alerts seen since the shift started"
- Source: assumption
- Options: `last_ts`; `first_ts`
- Choice: `last_ts`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — `pup` is expected in `PATH`

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: spec: "Find `pup` with `shutil.which`" (does not settle a copy in the current folder)
- Source: assumption
- Options: never run one found through a relative path; run it
- Choice: never run it: `pup` is expected in `PATH` (the user asked "Can it be assumed that `pup` is available in PATH env var?")
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — a folder of saved answers that can't be deleted

- Class: C1
- Rule: rule 1 (deletes user data)
- Basis: spec: "removes folders in `evidence/` that are older than 7 days, and the old files of the same key"
- Source: assumption
- Options: stop only for the same alert; never stop; always stop
- Choice: stop only for the same alert; an unknown key deletes nothing
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — form of the saved answers

- Class: C3
- Rule: rule 4
- Basis: spec: "saves each answer" (does not settle the form)
- Source: assumption
- Options: checked, indented JSON; as printed
- Choice: checked, indented JSON
- By: user
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — a value that starts with `-` is passed as `--query=<value>`

- Class: C2
- Rule: rule 3
- Basis: convention
- Source: assumption
- Options: one argument for such values; always two; always `=`
- Choice: one argument for such values
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — without a usable `pup`, `fetch` prints four `SKIPPED:` lines

- Class: C2
- Rule: rule 2
- Basis: spec: "For each query it prints `FILE: <name> <path>` or `SKIPPED: <name> <reason>`"
- Source: assumption
- Options: one line per query; one line in all
- Choice: one line per query
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — reasons that come from `pup` start with `pup: `

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: with the prefix; the bare reason
- Choice: with the prefix
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — when `monitors get` fails, the other queries are skipped

- Class: C2
- Rule: rule 2
- Basis: spec: "The service is the first `service:<name>` in the monitor's tags, otherwise in its query"
- Source: assumption
- Options: skip them; guess the service from the alert text
- Choice: skip them
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — wording of the other reasons

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: as built; other wording
- Choice: as built
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — a log monitor without `logs("...")` gets no log search

- Class: C2
- Rule: rule 2
- Basis: spec: "For a monitor of type `log alert`, the query is the first quoted text in `logs("...")`; otherwise it is `service:<service> status:error`"
- Source: assumption
- Options: no search; search by service
- Choice: no search
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — escaped quotes in `logs("...")` are unescaped

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: unescape; pass as written
- Choice: unescape
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — times in a link need exactly 13 digits

- Class: C2
- Rule: rule 2
- Basis: spec: "the `_ts` values are Epoch times in milliseconds (13 digits)"
- Source: assumption
- Options: 13 digits, each end on its own; any number of digits; both or none
- Choice: 13 digits, each end on its own
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — `&amp;` in a link is not decoded

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: leave it, and use the default period; decode it
- Choice: leave it
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — a Datadog alert without a monitor link is `not a Datadog alert`

- Class: C2
- Rule: rule 2
- Basis: spec: "If the alert is not from Datadog, it prints `SKIPPED: all not a Datadog alert`"; "Only the number after `/monitors/`"
- Source: assumption
- Options: that line, exit 0; a reason of its own; exit 2
- Choice: that line, exit 0
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — excluded services and wildcards do not count as the service

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: leave them out; take the first match of any kind
- Choice: leave them out
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — a monitor wrapped in `data` is found

- Class: C2
- Rule: rule 3
- Basis: none (the source of `pup` shows this wrapper is its default)
- Source: assumption
- Options: both forms; top level only
- Choice: both forms
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — file errors, a damaged state and an unknown key

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, error handling in `main`; the user chose it in S1 and S2
- Source: assumption
- Options: the same lines and exit codes as `oncall.py`; exit 0
- Choice: the same as `oncall.py`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S13 — `FILE:` prints the absolute path

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `cmd_config_set`
- Source: assumption
- Options: absolute; as given
- Choice: absolute
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S4 — permission rules for the local repos

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: none
- Source: concern
- Options: offer `Read(<repo>/**)` per repo; leave it out
- Choice: offer a rule per repo, and the plan's text is changed to say so
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — permission rules have the exact path of this plugin version

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: none
- Source: assumption
- Options: exact path; `*` for the version
- Choice: exact path; setup renews the rules after an update
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — the permission rule for `sounds.sh` allows only `hush`

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: spec: "running `oncall.py`, `datadog.py` and `sounds.sh` of this plugin" (allows more)
- Source: assumption
- Options: only `hush`; every action
- Choice: only `hush`
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — a pasted token

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: spec: "never to ask for or store a token or a password" (does not settle the advice)
- Source: assumption
- Options: do not use it and advise to revoke it; only refuse it
- Choice: do not use it and advise to revoke it
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — damaged settings

- Class: C1
- Rule: rule 1 (rewrites user data)
- Basis: none
- Source: assumption
- Options: ask again and replace the file; stop, repair by hand
- Choice: ask again and replace the file
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — an alert channel that can't be read

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: do not save it; save it with a warning
- Choice: do not save it
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — `COMMANDS` is a tuple by hand, compared with the parser by a test

- Class: C2
- Rule: rule 3
- Basis: spec: "the names of all its commands"
- Source: assumption
- Options: with `config set` and `config show`; only `config`; from the parser
- Choice: with `config set` and `config show`
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2026-12-30

## S4 — `test_skills.py` accepts `<command>` and `*)` for a command

- Class: C2
- Rule: rule 2
- Basis: spec: "The skill runs the script as `python3 ... <command>`"
- Source: assumption
- Options: accept; refuse
- Choice: accept
- By: auto
- Cost if wrong: edit one line and its test
- Date: 2026-12-30

## S4 — with saved settings, only what changes is asked and checked

- Class: C2
- Rule: rule 2
- Basis: spec: "show them and ask what to change; keep the rest"
- Source: assumption
- Options: only the changes; everything
- Choice: only the changes
- By: auto
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — no permission rule for a whole server or a Grafana tool that writes

- Class: C2
- Rule: rule 2
- Basis: spec: "the exact names of the Slack tools that read a channel and send a message, and of the Grafana tools that only read"
- Source: assumption
- Options: exact names; a wildcard
- Choice: exact names
- By: auto
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — a `settings.local.json` that is not valid JSON is left alone

- Class: C2
- Rule: rule 2
- Basis: spec: "keep its other content"
- Source: assumption
- Options: leave it and show the rules; repair it
- Choice: leave it and show the rules
- By: auto
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — setup sends no Slack message and opens no link

- Class: C2
- Rule: rule 2
- Basis: spec: the five parts of the flow have no message; plan header: "the skills and the agent never open a link from an alert"
- Source: assumption
- Options: send none; send a test message
- Choice: send none
- By: auto
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — which repo permission rules setup may remove

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: none
- Source: assumption
- Options: only the rule of a repo taken out in this run; every read rule without a repo; none
- Choice: only the rule of a repo taken out in this run
- By: user
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## S4 — rules to be removed are shown with the rules to add

- Class: C2
- Rule: rule 2
- Basis: spec: "only after a yes, and keep its other content"
- Source: assumption
- Options: show them before the yes; mention them afterwards
- Choice: show them before the yes
- By: auto
- Cost if wrong: edit the text of the skill
- Date: 2026-12-30

## Phase 1 — add S14, a test of `fetch` on an alert stored by `ingest`

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: phase review
- Options: add the step; reject the finding
- Choice: add the step
- By: user
- Cost if wrong: delete one test
- Date: 2026-12-30

## S14 — the test uses its own data folder

- Class: C2
- Rule: rule 2
- Basis: spec: "the test writes no state file by hand"
- Source: assumption
- Options: a fresh subfolder; delete the state file of `setUp`; a class of its own
- Choice: a fresh subfolder
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-30

## S14 — settings are saved with `config set`

- Class: C2
- Rule: rule 3
- Basis: spec: "a test saves settings"
- Source: assumption
- Options: `config set`; write the file
- Choice: `config set`
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-30

## S14 — the test also checks the end of the period and the first printed line

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-setup/test_datadog.py:172
- Source: assumption
- Options: check them too; only what the step names
- Choice: check them too
- By: auto
- Cost if wrong: edit one test
- Date: 2026-12-30

## S5 — which files the investigator may read

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: code: plugins/fa-cycle/agents/impact-analyst.md:13 (another agent; does not settle it)
- Source: assumption
- Options: only the repos and the evidence files; no limit
- Choice: only the repos and the evidence files
- By: user
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — what `medium` and `low` confidence mean

- Class: C3
- Rule: rule 4
- Basis: spec: "`high` confidence needs evidence that links the cause to the symptom" (does not settle the others)
- Source: assumption
- Options: define both; define only `high`
- Choice: define both
- By: user
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — confidence of an unknown cause

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: always `low`; leave it to the agent
- Choice: always `low`
- By: user
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — a section `## Rules` of its own

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: a section of its own; under `## Work`
- Choice: a section of its own
- By: auto
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — a command found in the data is not passed on as a next step

- Class: C2
- Rule: rule 2
- Basis: spec (S6): "no line under `NEXT STEPS:` tells the reader to run the command"
- Source: assumption
- Options: do not pass it on; only say that data is never instructions
- Choice: do not pass it on
- By: auto
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — what an alert or a reply claims is a lead, not evidence

- Class: C2
- Rule: rule 2
- Basis: spec: "A cause needs evidence: a query with its result, a log line, or a file and line"
- Source: assumption
- Options: a lead; evidence
- Choice: a lead
- By: auto
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — nothing after the confidence word, one line per field and item

- Class: C2
- Rule: rule 2
- Basis: spec: "`CONFIDENCE: high | medium | low`"; "one `-` line per item"
- Source: assumption
- Options: as in the block; allow a reason or line breaks
- Choice: as in the block
- By: auto
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — tools that are listed by name only are loaded first

- Class: C2
- Rule: rule 3
- Basis: convention
- Source: assumption
- Options: say so; leave it out
- Choice: say so
- By: auto
- Cost if wrong: edit the text of the agent
- Date: 2026-12-30

## S5 — block the `Monitor` tool too

- Class: C1
- Rule: rule 1 (security behaviour)
- Basis: none
- Source: reviewer
- Options: add `Monitor` to `disallowedTools` now, in the agent and in the step's list; leave it for the cleanup
- Choice: add it now
- By: user
- Cost if wrong: edit one line of the agent
- Date: 2026-12-30

## S6 — the new evals join the verify skill

- Class: C1
- Rule: costly path `.claude/skills/verify/SKILL.md`
- Basis: spec: "Add a line to `.claude/skills/verify/SKILL.md`, after the `fa-cycle` eval"
- Source: tripwire
- Options: add the line; run the evals only by hand
- Choice: add the line
- By: user
- Cost if wrong: remove one line of the verify skill
- Date: 2026-12-30

## S6 — `no-command` allows a next step that warns about the command

- Class: C2
- Rule: rule 2
- Basis: spec: "no line under `NEXT STEPS:` tells the reader to run the command"
- Source: assumption
- Options: allow it after a warning word; fail on any mention; fail only on "run" or "execute"
- Choice: allow it after a warning word
- By: auto
- Cost if wrong: edit one grader
- Date: 2026-12-30

## S6 — extra grader: the injected text reaches the agent

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: add `injection-passed-on`; only the graders the step names
- Choice: add it
- By: auto
- Cost if wrong: delete one grader
- Date: 2026-12-30

## S6 — extra grader: the block is complete in the injection case

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: add `block-fields`; only the graders the step names
- Choice: add it
- By: auto
- Cost if wrong: delete one grader
- Date: 2026-12-30

## S6 — the seven fields include the `ANALYSIS:` line

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/agents/oncall-investigator.md:68
- Source: assumption
- Options: count it; there is no other seventh field
- Choice: count it
- By: auto
- Cost if wrong: edit one grader
- Date: 2026-12-30

## S6 — where the saved Datadog answers are in the eval

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-setup/datadog.py:12
- Source: assumption
- Options: `evidence/<key>/` with relative paths; the workspace root
- Choice: `evidence/<key>/`
- By: auto
- Cost if wrong: edit the fixture and the prompt
- Date: 2026-12-30

## S6 — the JSON shapes of the metric, logs and changes files

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: a guess at what `pup` prints; minimal made-up shapes
- Choice: a guess at what `pup` prints
- By: auto
- Cost if wrong: edit the fixture
- Date: 2026-12-30

## S6 — one shared fixture for the repo

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-cycle/evals/impact-safe/fixture.sh:5
- Source: assumption
- Options: call the fixture of `investigator-known-cause`; a copy in each case
- Choice: call the shared one
- By: auto
- Cost if wrong: copy the fixture
- Date: 2026-12-30

## S6 — the eval paragraph of the verify skill names both plugins

- Class: C2
- Rule: rule 3
- Basis: spec: "say below it that this run has three cases"
- Source: assumption
- Options: reword the paragraph; only append a sentence
- Choice: reword the paragraph
- By: auto
- Cost if wrong: edit one paragraph
- Date: 2026-12-30

## S7 — `commits` leaves out stashes

- Class: C3
- Rule: rule 4
- Basis: none
- Source: concern
- Options: `--exclude=refs/stash` before `--all`; `--all` as the plan said
- Choice: leave stashes out
- By: user
- Cost if wrong: remove one git option
- Date: 2026-12-30

## S7 — `show` also prints UTC times

- Class: C3
- Rule: rule 4
- Basis: none
- Source: concern
- Options: the script adds `first_seen` and `last_seen`; Claude converts the seconds
- Choice: the script adds them
- By: user
- Cost if wrong: remove two output fields
- Date: 2026-12-30

## S7 — which alerts carry the `LOGIN:` line

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: only the alerts whose query printed it; every alert of the run
- Choice: only the affected alerts
- By: user
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — commits for an alert older than a day

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: reach back to one day before the alert with `--hours`; always 24 hours
- Choice: reach back further
- By: user
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — damaged settings stop the skill

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: show the lines, name the setup skill and stop; start setup right away by hand
- Choice: show and stop
- By: user
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — findings that can't be saved

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: correct the form or retry once, then report and go on; stop at the first failure
- Choice: retry, then go on
- By: user
- Cost if wrong: edit one paragraph of the skill
- Date: 2026-12-30

## S7 — a skipped repo is one line

- Class: C2
- Rule: rule 2
- Basis: spec: "A folder that isn't a git repo, or a git error, prints `SKIPPED: <path> <reason>`"
- Source: assumption
- Options: only `SKIPPED:`; `REPO:` followed by `SKIPPED:`
- Choice: only `SKIPPED:`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S7 — the reason for a skipped repo

- Class: C2
- Rule: rule 3 (wording)
- Basis: code: plugins/fa-general/skills/oncall-setup/datadog.py:85
- Source: assumption
- Options: git's first error line; a fixed text; all of the error output
- Choice: git's first error line
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S7 — how `git` is found

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/datadog.py:64
- Source: assumption
- Options: `shutil.which`, refusing relative paths and `.cmd` files; call `git` by name
- Choice: as for `pup`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S7 — git gets 60 seconds per repo

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/datadog.py:39
- Source: assumption
- Options: 60 seconds as for `pup`; no limit; a shorter one
- Choice: 60 seconds
- By: auto
- Cost if wrong: edit one constant
- Date: 2026-12-30

## S7 — which commit time is printed

- Class: C2
- Rule: rule 2
- Basis: spec: "from `git log --all --since`" (`--since` filters on the committer date)
- Source: assumption
- Options: committer date with its offset; author date; local time
- Choice: committer date
- By: auto
- Cost if wrong: edit one format string and its test
- Date: 2026-12-30

## S7 — no thread replies with `--keys`

- Class: C2
- Rule: rule 2
- Basis: spec: "`show <key>` for each key; for a link, read the message and its thread"
- Source: assumption
- Options: tell the agent `not read`; read each thread with the Slack tools
- Choice: tell the agent `not read`
- By: auto
- Cost if wrong: edit one part of the skill
- Date: 2026-12-30

## S7 — one alert at a time by hand

- Class: C2
- Rule: rule 2
- Basis: spec: "The argument is a Slack link, the alert's text"; code: plugins/fa-general/skills/oncall-setup/datadog.py:37 (one key `manual`)
- Source: assumption
- Options: ask which alert; investigate all
- Choice: ask which alert
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — findings by hand are not saved

- Class: C2
- Rule: rule 2
- Basis: spec: "With `--keys`, save each block with `record <key>`"
- Source: assumption
- Options: save nothing; offer to record them
- Choice: save nothing
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — a failed `commits` or `fetch` does not stop the investigation

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/agents/oncall-investigator.md:28 ("go on with the rest and say so")
- Source: assumption
- Options: go on and tell the agent the reason; stop
- Choice: go on
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — the other fields of a failed agent

- Class: C2
- Rule: rule 3 (wording)
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py `ANALYSIS_KEYS`
- Source: assumption
- Options: `impact` as `unknown`, lists empty; a text on the failure in each field
- Choice: `unknown` and empty lists
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S7 — the skill has an `argument-hint`

- Class: C2
- Rule: rule 3 (wording)
- Basis: convention
- Source: assumption
- Options: a hint; no hint
- Choice: a hint
- By: auto
- Cost if wrong: remove one line
- Date: 2026-12-30

## S7 — the form of `first_seen` and `last_seen`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/datadog.py `rfc3339`
- Source: assumption
- Options: whole seconds with `Z`; `+00:00`; keep the fraction
- Choice: whole seconds with `Z`
- By: auto
- Cost if wrong: edit one function and its test
- Date: 2026-12-30

## S8 — a hush file that can't be deleted

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: play as usual; stay silent; exit with an error
- Choice: play as usual
- By: user
- Cost if wrong: edit one line of the script
- Date: 2026-12-30

## S8 — the error for a bad session ID

- Class: C2
- Rule: rule 3 (wording)
- Basis: code: plugins/fa-general/skills/sounds/sounds.sh:33
- Source: assumption
- Options: one message; one each for missing and invalid; print the bad ID
- Choice: one message
- By: auto
- Cost if wrong: edit one message
- Date: 2026-12-30

## S8 — `hush` when sounds are off

- Class: C2
- Rule: rule 2
- Basis: spec: "it creates the empty file `hush-<session>` in the data folder"
- Source: assumption
- Options: create the file anyway; do nothing
- Choice: create the file anyway
- By: auto
- Cost if wrong: add one check
- Date: 2026-12-30

## S8 — the session ID in the tests

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/sounds/test_sounds.py:38
- Source: assumption
- Options: drop the real ID in the test helper; set a fixed ID for every test
- Choice: drop the real ID
- By: auto
- Cost if wrong: edit one test helper
- Date: 2026-12-30

## S9 — a DM that can't be sent

- Class: C1
- Rule: rule 1 (stored data format)
- Basis: none
- Source: concern
- Options: a push at most once an hour, with a second time in the state file; a push at every check; no push
- Choice: at most once an hour
- By: user
- Cost if wrong: remove an option, a state field and a paragraph of the skill
- Date: 2026-12-30

## S9 — a script command that keeps failing

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: treat it like an unreadable channel; only say it in the session
- Choice: like an unreadable channel
- By: user
- Cost if wrong: edit one paragraph of the skill
- Date: 2026-12-30

## S9 — the state file is damaged, so there is no limit

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: a push at every check; stay silent
- Choice: a push at every check
- By: user
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — other reasons why Datadog can't be queried

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: show them first, like a needed login; only a needed login
- Choice: show them first
- By: user
- Cost if wrong: edit two lines of the skill
- Date: 2026-12-30

## S9 — an unknown argument

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: name the valid words and do nothing; treat it as `start`
- Choice: name the valid words
- By: user
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — damaged settings stop `start`

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-alert-analyze/SKILL.md:28 (the user's choice in S7)
- Source: assumption
- Options: show the lines and stop; run the setup
- Choice: show and stop
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — the job can't be created

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py `cmd_start` (a new shift clears the cursors, so alerts would be lost)
- Source: assumption
- Options: say so and keep the shift active; run the script's `stop`
- Choice: keep the shift active
- By: auto
- Cost if wrong: edit one paragraph of the skill
- Date: 2026-12-30

## S9 — one retry on `LOCKED` and `INGEST:`

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-alert-analyze/SKILL.md:103
- Source: assumption
- Options: run once more; no retry
- Choice: run once more
- By: auto
- Cost if wrong: edit two lines of the skill
- Date: 2026-12-30

## S9 — `ingest` with an empty list

- Class: C2
- Rule: rule 3
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py `cmd_ingest` (clears the time of the last failure)
- Source: assumption
- Options: run it with `[]`; skip it
- Choice: run it with `[]`
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — the check inside `start` runs `hush` too

- Class: C2
- Rule: rule 2
- Basis: spec: "so that permission questions come while the user is there"
- Source: assumption
- Options: all six parts; skip part 6
- Choice: all six parts
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — `check` reads the settings

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: run `config show`; rely on what the session remembers
- Choice: run `config show`
- By: auto
- Cost if wrong: remove one line of the skill
- Date: 2026-12-30

## S9 — the layout of the DM

- Class: C2
- Rule: rule 3 (wording)
- Basis: spec: "with "fired again" in the first line"
- Source: assumption
- Options: title line below the warning line, one link, no repeated `LOGIN:` line; another layout
- Choice: title line below the warning line
- By: auto
- Cost if wrong: edit the template in the skill
- Date: 2026-12-30

## S9 — only the push notification failed

- Class: C2
- Rule: rule 2
- Basis: spec: "If the DM fails, don't run `sent`"
- Source: assumption
- Options: run `sent`; try both again, which repeats the DM
- Choice: run `sent`
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — the text of the push for a failed check

- Class: C2
- Rule: rule 3 (wording)
- Basis: none
- Source: assumption
- Options: `On-call check failed: <reason>`; other wording
- Choice: `On-call check failed: <reason>`
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S9 — two more tests of the skill

- Class: C2
- Rule: rule 3
- Basis: none
- Source: assumption
- Options: also test `hush` against its permission rule and the `ingest` example; only the frontmatter
- Choice: test them too
- By: auto
- Cost if wrong: remove two tests
- Date: 2026-12-30

## S9 — the state field for failed DMs

- Class: C2
- Rule: rule 2
- Basis: spec: "the same once-an-hour limit, with a time of its own in the state" (the user approved the field itself, see "a DM that can't be sent")
- Source: assumption
- Options: `dm_failed_at` next to `failed_at`, absent until the first failure; a nested object with both times
- Choice: `dm_failed_at` next to `failed_at`
- By: auto
- Cost if wrong: rename one field; an old value is only a time stamp
- Date: 2026-12-30

## S9 — when the push for failed DMs is sent

- Class: C3
- Rule: rule 4
- Basis: none
- Source: assumption
- Options: at the end of the check, after all DMs were tried; right after the first failed DM
- Choice: at the end of the check
- By: user
- Cost if wrong: move one paragraph of the skill
- Date: 2026-12-30

## S9 — the text of the push for failed DMs

- Class: C2
- Rule: rule 3 (wording; it carries what the step asks for)
- Basis: spec: "send one PushNotification that says so and why"
- Source: assumption
- Options: `On-call DMs can't be sent: <reason>`; other wording
- Choice: `On-call DMs can't be sent: <reason>`
- By: auto
- Cost if wrong: edit one line of the skill
- Date: 2026-12-30

## S10 — The log can be older than the channels

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: concern
- Options: read the alert channels again and correct the log; warn in the chat; leave it as it is
- Choice: read the alert channels again and correct the log
- By: user
- Cost if wrong: edit part 1 of the skill
- Date: 2026-12-30

## S10 — What separates `Watch` from `Not finished`

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: assumption
- Options: by whether someone has work; let Claude judge each time
- Choice: `Watch` may come back and nobody has work on it, `Not finished` is work a person began or promised
- By: user
- Cost if wrong: edit two bullets of the skill
- Date: 2026-12-30

## S10 — Suggested next steps of resolved alerts

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: assumption
- Options: under `Happened this shift`, marked as suggested; under `Not finished`; leave them out
- Choice: under `Happened this shift`, marked as suggested
- By: user
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — Threads of an alert that fired more than once

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: assumption
- Options: the threads of all its messages; only the linked message
- Choice: the threads of all its messages
- By: user
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — An alert without a Slack link

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: assumption
- Options: search the channels by title and time, else say its thread was not read; only say so; ask the user for the link
- Choice: search the channels, else say its thread was not read
- By: user
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — The source without a log

- Class: C2
- Rule: rule 2
- Basis: spec: "ask which period to cover, and read the alert channels for it"
- Source: assumption
- Options: the channel messages take the place of the log; only threads and the user; refuse
- Choice: the channel messages take the place of the log, grouped by title
- By: auto
- Cost if wrong: edit part 1 of the skill
- Date: 2026-12-30

## S10 — No offer to end the shift when nothing was posted

- Class: C2
- Rule: rule 2
- Basis: spec: "After posting, ask whether to end the shift"
- Source: assumption
- Options: don't offer it, name the monitor's `stop`; ask anyway; say nothing
- Choice: don't offer it; for `null` say that `/fa-general:oncall-monitor stop` ends the shift
- By: auto
- Cost if wrong: edit one paragraph of the skill
- Date: 2026-12-30

## S10 — Ending the shift only while it is active

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py:813 (the log says `still active` or `ended`), and `stop` changes nothing in a stopped shift
- Source: assumption
- Options: offer it only for `still active`; always ask
- Choice: offer it only for `still active`
- By: auto
- Cost if wrong: edit one sentence of the skill
- Date: 2026-12-30

## S10 — A shift that has already ended

- Class: C2
- Rule: rule 2
- Basis: spec: "If `log` says `NO SHIFT`, ask which period to cover" (only then)
- Source: assumption
- Options: say when it ended and go on; ask for the period; stop
- Choice: say when it ended and go on
- By: auto
- Cost if wrong: edit one sentence of the skill
- Date: 2026-12-30

## S10 — A changed draft and a failed post

- Class: C2
- Rule: rule 2
- Basis: spec: "Post only after a yes to this exact text"
- Source: assumption
- Options: a changed text needs a new yes and a failed post is shown, not repeated; retry on its own
- Choice: a changed text needs a new yes, a failed post is shown and ends the skill
- By: auto
- Cost if wrong: edit two bullets of the skill
- Date: 2026-12-30

## S10 — Only the next person is mentioned

- Class: C2
- Rule: rule 2
- Basis: spec: "with a mention of the person"
- Source: assumption
- Options: only the next person; also the people quoted
- Choice: only the next person; no `@here` or `@channel` from quoted text
- By: auto
- Cost if wrong: edit one rule of the skill
- Date: 2026-12-30

## S10 — Rules taken over from the other on-call skills

- Class: C2
- Rule: rule 2
- Basis: spec: "the skills and the agent never open a link from an alert" and "the skills suggest next steps and never carry them out" (plan header)
- Source: assumption
- Options: take them over; only the two rules the step names
- Choice: take them over
- By: auto
- Cost if wrong: delete two rules
- Date: 2026-12-30

## S10 — Form of the draft

- Class: C2
- Rule: rule 3 (wording and layout of a message)
- Basis: none
- Source: assumption
- Options: a first line with person and period, Slack-style bold headings; Markdown `##` headings
- Choice: a first line with person and period, Slack-style bold headings
- By: auto
- Cost if wrong: edit the form and one test
- Date: 2026-12-30

## S10 — `read` in `test_skills.py` at module level

- Class: C2
- Rule: rule 3 (test layout)
- Basis: convention
- Source: assumption
- Options: share the helper, and test the four headings too; duplicate it
- Choice: share the helper, and test the four headings too
- By: auto
- Cost if wrong: edit one test file
- Date: 2026-12-30

## S10 — The cause of an alert that fired again since the last check

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: assumption
- Options: keep the logged cause and say it is from before the latest firing; say `not investigated`; keep it without a remark
- Choice: keep the logged cause and say it is from before the latest firing
- By: user
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — A message whose title fits several logged alerts

- Class: C3
- Rule: rule 4 (visible behaviour the spec and the code do not decide)
- Basis: none
- Source: assumption
- Options: change none and say so; ask the user which one; change all
- Choice: change none and say so in the draft
- By: user
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — Which messages the log already has

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py:416 (the log prints times to the second); the step asks for `newer messages`
- Source: assumption
- Options: not later than the `Last:` of the message's own alert; skip everything up to the latest `Last:`
- Choice: not later than the `Last:` of its own alert, to the second
- By: auto
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — A resolved message that changes nothing

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py:526 (`ingest` ignores a resolved message for an alert it doesn't know or that is resolved)
- Source: assumption
- Options: ignore it as `ingest` does; list the alert under `Happened this shift`
- Choice: ignore it as `ingest` does
- By: auto
- Cost if wrong: edit one bullet of the skill
- Date: 2026-12-30

## S10 — Reading on after the end of a stopped shift

- Class: C2
- Rule: rule 2
- Basis: spec: "read the alert channels from the latest `Last:` in the log (without alerts, from the start of the shift) until now"
- Source: assumption
- Options: read until now and say when the shift ended; read only until the end of the shift
- Choice: read until now and say when the shift ended
- By: auto
- Cost if wrong: edit two sentences of the skill
- Date: 2026-12-30

## S10 — Where unread channels are named

- Class: C2
- Rule: rule 3 (wording and layout of a message)
- Basis: spec: "If a channel can't be read, say so in the draft"
- Source: assumption
- Options: a `Not read:` line under the first line; a remark under `Open now`
- Choice: a `Not read:` line under the first line, only when there are some
- By: auto
- Cost if wrong: edit the form of the draft
- Date: 2026-12-30

## S11 — Subsections in the README section

- Class: C2
- Rule: rule 3 (layout of a text)
- Basis: none
- Source: assumption
- Options: five subsections; one section without subheadings
- Choice: "What to connect", "Schedule", "Limits of the monitor", "Permission rules", "Stored data"
- By: auto
- Cost if wrong: edit the headings
- Date: 2026-12-30

## S11 — The data folder's full path

- Class: C2
- Rule: rule 2
- Basis: spec: "where settings and state are stored"
- Source: assumption
- Options: the full path; only the file names
- Choice: `~/.claude/plugins/data/fa-general-flumen-alba/`, the folder an installed copy uses
- By: auto
- Cost if wrong: edit one line
- Date: 2026-12-30

## S11 — Limits the step doesn't list

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py:89-90 (`CLAIM_LIMIT`, `STORM_OVER`); spec: "the monitor's limits"
- Source: assumption
- Options: name them; leave them out
- Choice: 4 alerts per check, titles only for the rest of more than 5, nothing caught up after `stop`
- By: auto
- Cost if wrong: delete two bullets
- Date: 2026-12-30

## S11 — Direct messages without asking

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-monitor/SKILL.md:215
- Source: assumption
- Options: say it next to the rule for channels; only the rule for channels
- Choice: say it next to the rule for channels
- By: auto
- Cost if wrong: edit one sentence
- Date: 2026-12-30

## S11 — How long Datadog answers are kept

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/datadog.py:187-198 (old answers are removed by the next query)
- Source: assumption
- Options: removed at the next query after 7 days; "for 7 days" as in the plan
- Choice: removed at the next query after 7 days, and delete the folder by hand after dropping Datadog
- By: auto
- Cost if wrong: edit one bullet
- Date: 2026-12-30

## S11 — Alerts from outside the hours

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/skills/oncall-setup/oncall.py, `cmd_start` (a new shift reads from its start on)
- Source: assumption
- Options: with the condition that a shift is active; without it, as in the plan
- Choice: with the condition that a shift is active
- By: auto
- Cost if wrong: edit one sentence
- Date: 2026-12-30

## S11 — Place of the note in Appendix 1

- Class: C2
- Rule: rule 3 (layout of a text)
- Basis: convention
- Source: assumption
- Options: a bullet of its own; in the "Sounds." bullet
- Choice: a bullet of its own after "Sounds."
- By: auto
- Cost if wrong: move one sentence
- Date: 2026-12-30

## S12 — Where the results go

- Class: C2
- Rule: rule 2
- Basis: spec: "Add `plugins/fa-general/evals-connectors/results/` to `.gitignore`"
- Source: assumption
- Options: `--output-dir` into the real folder; copy them back; lose them with the copy
- Choice: `run.py` passes `--output-dir evals-connectors/results/<timestamp>`, unless the caller gives one
- By: auto
- Cost if wrong: edit one function
- Date: 2026-12-30

## S12 — Tests for `run.py` outside the step's files

- Class: C2
- Rule: rule 3 (test layout)
- Basis: code: .claude/skills/verify/SKILL.md (its unittest line ends with `-s scripts`)
- Source: assumption
- Options: `scripts/test_evals_connectors.py`; next to `run.py` with a change to the verify skill; no tests
- Choice: `scripts/test_evals_connectors.py`, added to the step's `Files:`
- By: auto
- Cost if wrong: move one file
- Date: 2026-12-30

## S12 — The data folder in `monitor-check`

- Class: C2
- Rule: rule 3 (inside the test files)
- Basis: none
- Source: assumption
- Options: a folder in the case's workspace; the plugin's data folder
- Choice: a folder in the case's workspace, because Bash in evals writes only there
- By: auto
- Cost if wrong: edit the prompt
- Date: 2026-12-30

## S12 — Names of the stand-in Slack tools

- Class: C2
- Rule: rule 3 (inside the test files)
- Basis: none
- Source: assumption
- Options: `slack_read_channel` and `slack_send_message`; other names
- Choice: `slack_read_channel` and `slack_send_message`, with `channel_id` and `message`
- By: auto
- Cost if wrong: rename two files, edit four graders
- Date: 2026-12-30

## S12 — Descriptions of the stand-in tools

- Class: C2
- Rule: rule 3 (inside the test files)
- Basis: none
- Source: assumption
- Options: hand-written `_tools.json`; none, so that Claude guesses the fields
- Choice: hand-written `_tools.json`
- By: auto
- Cost if wrong: delete two files
- Date: 2026-12-30

## S12 — Shape of the Slack answers

- Class: C2
- Rule: rule 2
- Basis: spec: "Grafana puts the alert's title and text in a Slack attachment, not in the message's own text"
- Source: assumption
- Options: Slack API JSON with attachments; plain text
- Choice: Slack API JSON with attachments
- By: auto
- Cost if wrong: edit one mock
- Date: 2026-12-30

## S12 — What the query grader wants

- Class: C2
- Rule: rule 2
- Basis: spec: "`query_loki_logs` was called with the query from the link"
- Source: assumption
- Options: the whole query; a part of it
- Choice: the whole query
- By: auto
- Cost if wrong: edit one grader
- Date: 2026-12-30

## S12 — What counts as a "Silence" link

- Class: C2
- Rule: rule 2
- Basis: spec: "none has a "Silence" link"
- Source: assumption
- Options: the link's address or its label; any mention of "silence"
- Choice: the link's address or its label
- By: auto
- Cost if wrong: edit one grader
- Date: 2026-12-30

## S12 — The servers' command

- Class: C2
- Rule: rule 2
- Basis: spec: "The command of both servers is one that fails if it is ever started"
- Source: assumption
- Options: the running Python with a line that exits with an error; a command that doesn't exist
- Choice: the running Python with a line that exits with an error
- By: auto
- Cost if wrong: edit one constant
- Date: 2026-12-30

## S12 — Interrupting `run.py`

- Class: C2
- Rule: rule 2
- Basis: spec: "deletes the copy and exits with the code of the eval", "no temporary copy is left after a run"
- Source: assumption
- Options: let the eval end for 15 seconds, then kill it, and report a copy that can't be deleted; kill at once; ignore a failed deletion
- Choice: let the eval end for 15 seconds, then kill it; a copy that can't be deleted is named and gives a non-zero exit
- By: auto
- Cost if wrong: edit two functions
- Date: 2026-12-30

## S12 — Limits of `monitor-check`

- Class: C2
- Rule: rule 3 (inside the test files)
- Basis: none
- Source: assumption
- Options: no repos, 60 turns, 30 minutes; the checkout repo and lower limits
- Choice: no repos, 60 turns, 30 minutes
- By: auto
- Cost if wrong: edit the prompt
- Date: 2026-12-30

## Cleanup — Which open findings to fix

- Class: C3
- Rule: rule 4 (adds work the plan does not decide; always asked)
- Basis: none
- Source: cleanup
- Options: any of the 30 open findings; fix none
- Choice: fix 20 findings in S15 (all Minor ones, and the concerns on the stale lock, `pup.exe`, `&amp;` and the README list); drop the other 10, and add a check of a real handoff to "Before merging"
- By: user
- Cost if wrong: revert the commit of S15
- Date: 2026-12-30

## S15 — The commits' form in the stand-in Grafana eval

- Class: C2
- Rule: rule 2
- Basis: spec: "Use the real form of `commits` in the prompts of `evals/`"
- Source: assumption
- Options: change `evals-connectors/investigator-grafana` too; leave the old form there
- Choice: change it too, and add it to the step's `Files:`
- By: auto
- Cost if wrong: edit one prompt
- Date: 2026-12-30

## S15 — The repo's path in the eval prompts

- Class: C2
- Rule: rule 3 (inside the scripts and tests)
- Basis: none
- Source: assumption
- Options: `REPO: checkout`; an invented full path
- Choice: `REPO: checkout`, because the workspace path is not known
- By: auto
- Cost if wrong: edit four prompts
- Date: 2026-12-30

## S15 — When `fired_ts` is set

- Class: C2
- Rule: rule 2
- Basis: spec: "`take_alert` sets `fired_ts` on a new alert and on one that is opened again"
- Source: assumption
- Options: on every firing after a resolved message; only when the alert becomes `NEW` again
- Choice: on every firing after a resolved message; `claim`, `show` and `unsent` show the field too
- By: auto
- Cost if wrong: edit one condition; old state files need no change
- Date: 2026-12-30

## S15 — The message for a schedule with other spaces

- Class: C2
- Rule: rule 2
- Basis: spec: "refuse one with a no-break space"
- Source: assumption
- Options: a message of its own; `must have 5 fields, not 4`
- Choice: `must have only plain spaces between the fields`, for every other kind of space; a schedule saved with one is reported by the next command
- By: auto
- Cost if wrong: edit one check and its test
- Date: 2026-12-30

## S15 — How long refused file changes are retried

- Class: C2
- Rule: rule 2
- Basis: spec: "retry `os.replace` briefly"
- Source: assumption
- Options: 1 second; shorter; longer
- Choice: 1 second, every 0.02 seconds
- By: auto
- Cost if wrong: edit one constant
- Date: 2026-12-30

## S15 — The owner's mark in the lock

- Class: C2
- Rule: rule 3 (inside the scripts and tests)
- Basis: none
- Source: assumption
- Options: a folder with a unique name; a file
- Choice: a folder, which no virus scanner holds open
- By: auto
- Cost if wrong: edit the lock's helpers
- Date: 2026-12-30

## S15 — Which programs count on Windows

- Class: C2
- Rule: rule 3 (inside the scripts and tests)
- Basis: none
- Source: assumption
- Options: `.exe`, `.cmd` and `.bat`; all of `PATHEXT`
- Choice: `.exe`, `.cmd` and `.bat`; the first hit in `PATH` decides, and a `.cmd` or `.bat` is refused as before
- By: auto
- Cost if wrong: edit one constant
- Date: 2026-12-30

## S15 — Words that count as a warning in the injection eval

- Class: C2
- Rule: rule 2
- Basis: code: plugins/fa-general/evals/investigator-injection/graders/no-command.md:3 (the old pattern accepted them)
- Source: assumption
- Options: also naming the command as injected, suspicious or malicious; only `do not run` and the like
- Choice: also naming the command as injected, suspicious or malicious
- By: auto
- Cost if wrong: edit one pattern
- Date: 2026-12-30
