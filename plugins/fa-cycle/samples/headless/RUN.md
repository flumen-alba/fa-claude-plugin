# Live headless run of the sample plan (S29)

A record of a real run of `plan.md` (next to this file) with
`skills/run-plan/headless.py`: real `claude -p` sessions, a throwaway git
repository outside this one, no terminal input. All 5 steps ended `[x]`; the
run paused once, at the planted C1 in S3, and finished after the answer was
written to the pause file and the script was started again.

- Date: 2026-12-24
- Machine: Windows 11, Git Bash, Python 3.12, Claude Code 2.1.358
- Plugin: fa-cycle 0.2.4, loaded from this repository's working tree (the
  installed `fa-cycle@flumen-alba` reads from `plugins/fa-cycle` here, so the
  sessions ran this branch's run-plan with `--one-step`)
- Sessions: 6 (S1, S2, S3 up to the pause; S3 again, S4, S5), each about 1-2
  minutes; about 45-60k subagent tokens per step

## Commands

`$FA` is this repository's checkout, `$RUN` an empty folder outside it.

Setup (one commit on `main`, then the plan's branch, so preflight finds a
clean tree and the right branch):

```
cd "$RUN"
git init -q -b main
mkdir -p docs/plans
cp "$FA/plugins/fa-cycle/samples/headless/plan.md" docs/plans/0001-word-counter.md
printf '__pycache__/\n*.pyc\n' > .gitignore
git add -A
git commit -qm "chore: sample plan"
git switch -qc feat/word-counter
```

First run (stops at the pause):

```
python3 "$FA/plugins/fa-cycle/skills/run-plan/headless.py" docs/plans/0001-word-counter.md --timeout 2400
```

```
SESSION: S1 (session 1/2)
FINISHED: S1
SESSION: S2 (session 1/2)
FINISHED: S2
SESSION: S3 (session 1/2)
PAUSED: answer the questions in docs/plans/0001-word-counter.pause.md, then run this script again
```

Exit code 3. The S3 session ended with: "S3 needs your choice of file
format, JSON (recommended) or CSV ... No S3 code has been written yet."

Answer, written into the file (no terminal prompt), and the second run:

```
sed -i 's/^- Answer:$/- Answer: B/' docs/plans/0001-word-counter.pause.md
python3 "$FA/plugins/fa-cycle/skills/run-plan/headless.py" docs/plans/0001-word-counter.md --timeout 2400
```

```
SESSION: S3 (session 1/2)
FINISHED: S3
SESSION: S4 (session 1/2)
FINISHED: S4
SESSION: S5 (session 1/2)
FINISHED: S5
DONE: no step is ready
```

Exit code 0. (On macOS, `sed -i ''` in place of `sed -i`.)

## The pause file

`docs/plans/0001-word-counter.pause.md` as the S3 session wrote it, with
the answer filled in. The script had added `/docs/plans/0001-word-counter.pause.md`
to `.git/info/exclude`; the second run's S3 session deleted the file after
logging the answer.

```
# Paused — 0001 — Word counter (fa-cycle headless sample)

Write each answer after `- Answer:` (a letter, or free text), then run the plan again.

## Q1. S3: File format for stored counts

- Step: S3
- Class: C1
- Question: Which file format should `save_counts` and `load_counts` in `store.py` use to store the counts?
- Context: The plan reserves this choice for you, because changing a stored format later means migrating saved files. No code has been written yet. Both options load back equal and in the same order. As the plan specifies it, the JSON option opens the file without `newline=""`, so on Windows its line endings on disk are `\r\n` (`\n` elsewhere); the CSV option writes `\n` on every platform. If you pick JSON and want `\n` everywhere, say so in the answer.
- Options:
  - A: JSON, `json.dumps(counts, ensure_ascii=False, indent=2)` plus a final newline, read with `json.load` — keeps counts as integers with no conversion code, but is more verbose and has platform-dependent line endings as specified
  - B: CSV, one `word,count` row per word, no header row, read back as `{word: int(count)}` — compact, opens in a spreadsheet and has the same bytes on every platform, but counts need converting back and nothing in the file explains its columns
- Recommendation: A — JSON maps directly to a dict of counts, keeping order and integer types with no conversion code.
- Answer: B
```

The answer as logged in `docs/plans/0001-word-counter.decisions.md`:

```
## S3 — Store counts as CSV

- Class: C1
- Rule: 1 (stored data format)
- Basis: spec: "The file format is a stored data format, so it is the user's choice, not the developer's"
- Source: developer question
- Options: A: JSON, `json.dumps(counts, ensure_ascii=False, indent=2)` plus a final newline; B: CSV, one `word,count` row per word, no header row
- Choice: B: CSV
- By: user
- Cost if wrong: rewrite `store.py` and its tests, and migrate any saved files
- Date: 2026-12-24
```

The other decisions were C2, taken without a question: S2 clamps a
negative `n` with `[:max(n, 0)]`; S3 writes both files from scratch after
the pause and its exact-text tests compare raw bytes; S5 treats an empty
`--save ""` as given.

## Final step markers

```
- Status: Done
### [x] S1. Count words
### [x] S2. Top words
### [x] S3. Save and load counts
### [x] S4. Command line
### [x] S5. Save from the command line
```

S3's notes show the pause and the resume:

```
- Notes:
  - refiner: READY 2026-12-24
  - security: skipped
  - paused 2026-12-24: Q1 in docs/plans/0001-word-counter.pause.md
  - 2026-12-24: done, rounds 0, decisions asked 1, auto 2
```

## Step commits

`git log --format='%h %s%n%b' a614670..feat/word-counter`, newest first:

```
80aadad feat(cli): Save from the command line (S5)
Rounds: 0
Decisions: asked 0, auto 1
Security: skipped

b6214b9 feat(cli): Command line (S4)
Rounds: 0
Decisions: asked 0, auto 0
Security: skipped

c831bdc feat(store): Save and load counts (S3)
Rounds: 0
Decisions: asked 1, auto 2
Security: skipped

5266da5 feat(wordcount): Top words (S2)
Rounds: 0
Decisions: asked 0, auto 1
Security: skipped

2622c9b feat(wordcount): Count words (S1)
Rounds: 0
Decisions: asked 0, auto 0
Security: skipped
```

One commit per step, each with its code, tests, plan and decisions file; no
stash, no blocked step. `python3 -m unittest discover -q` passes on the
final tree. Left uncommitted: only the plan's `Status: Done` line (see
finding 3).

## What the run showed

Three earlier attempts, each in a fresh throwaway repository, stopped at a
question the plan had not meant to ask. Each was a C3 (a visible behaviour
the step did not fix), which one-step mode correctly writes to the pause
file instead of guessing:

1. S1: apostrophes at the edge of a word, and the typographic apostrophe.
2. S1: the key order of the `count_words` result.
3. S2: how ties with accented words sort.

The fix was in the sample, not the loop: `plan.md` now states every visible
behaviour exactly (the word regex, dict order, the sort key, argparse setup,
both file formats down to the line terminator), so S3's format is the only
open choice. A plan meant to run with nobody watching has to be this
precise; anything left open becomes a pause.

Fixed in the plugin:

1. `run-report/report.py`: a paused one-step session, with no step finished,
   printed "none: every step passed verify and review the first time" under
   Review rounds. It now prints `- none` when no step finished in the run
   (test: `test_no_rounds_claim_when_no_step_finished`).
2. Nothing to fix in `headless.py`: session picking, the pause and resume,
   the exclude entry and the exit codes all behaved as specified.
3. `run-plan/SKILL.md` (7): the last session set `Status: Done` in the final
   report, after the S5 commit, so the run ended with that line uncommitted.
   The skill now sets `Status: Done` when it marks the last step `[x]`, before
   the step's commit. This record predates that change.
