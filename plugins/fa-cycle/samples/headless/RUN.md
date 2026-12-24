# Live headless run of the sample plan

A record of a real run of `plan.md` (next to this file) with
`skills/run-plan/headless.py`: real `claude -p` sessions, a throwaway git
repository outside this one, no terminal input. All 5 steps ended `[x]` and
the phase was reviewed; the run paused once, at the planted C1 in S3, and
finished after the answer was written to the pause file and the script was
started again. It ended with a clean tree.

- Date: 2026-12-24 (second run, after the phase 3 review; the first run, for
  S29, had no phase heading in the plan, so it never ran a phase review)
- Machine: Windows 11, Git Bash, Python 3.12, Claude Code 2.1.358
- Plugin: fa-cycle 0.2.5, loaded from this repository's working tree (the
  installed `fa-cycle@flumen-alba` reads from `plugins/fa-cycle` here, so the
  sessions ran this branch's run-plan with `--one-step`)
- Sessions: 7 (S1, S2, S3 up to the pause; S3 again, S4, S5, the phase 1
  review), each a few minutes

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

Exit code 3. S3 was left `[~]` with no code written yet.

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
SESSION: phase 1 review (session 1/2)
FINISHED: phase 1 review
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

Write your answer after each `- Answer:` (a letter, or free text), then run the plan again.

## Q1. S3: Stored file format for the counts

- Step: S3
- Class: C1
- Question: Which file format should `save_counts` and `load_counts` in `store.py` use to store the counts?
- Context: The plan reserves this choice for you, because it is a stored data format: changing it later means migrating saved files. No code has been written for S3 yet. S5 (`--save`) will write files in the same format. Both options keep the word order and use UTF-8.
- Options:
  - A: JSON, written as `json.dumps(counts, ensure_ascii=False, indent=2)` plus a final newline — counts stay integers with no conversion, and any characters in words are safe; slightly larger and less handy in a spreadsheet. As specified, line endings are CRLF on Windows and LF elsewhere; it loads the same either way.
  - B: CSV, one `word,count` row per word, no header row — compact, opens in a spreadsheet, LF line endings everywhere; counts must be converted back to integers, and the columns are not labelled.
- Recommendation: A — it maps directly to a dict of word to integer, so saving and loading need no conversion code.
- Answer: B
```

The answer as logged in `docs/plans/0001-word-counter.decisions.md`:

```
## S3 — Stored file format for the counts is CSV

- Class: C1
- Rule: 1 (stored data format)
- Basis: spec: "The file format is a stored data format, so it is the user's choice, not the developer's"
- Source: developer question
- Options: JSON (`json.dumps(counts, ensure_ascii=False, indent=2)` plus a final newline); CSV (one `word,count` row per word, `lineterminator="\n"`, no header row)
- Choice: CSV
- By: user
- Cost if wrong: migrate saved files, and edit `store.py` and its tests
- Date: 2026-12-24
```

The other decisions were C2, taken without a question: S1 compiles the
regex once and counts with a plain dict loop; S2 clamps a negative `n` with
`max(n, 0)`; S3's exact-text test compares raw bytes and its test classes
share a base class; S5 treats an empty `--save ""` as given.

## Final plan

```
- Status: Done
## Phase 1 — Word counter
- Phase review: 2026-12-24 adbd9e7d92f1..b9de65218680 — 0 findings, added none
### [x] S1. Count words
### [x] S2. Top words
### [x] S3. Save and load counts
### [x] S4. Command line
### [x] S5. Save from the command line
```

S3's notes show the resume:

```
- Notes:
  - refiner: READY 2026-12-24
  - security: skipped
  - resumed 2026-12-24: Q1 answered B (CSV)
  - done 2026-12-24: 0 rounds, decisions: asked 1, auto 2
```

## Commits

`git log --format='%h %s%n%b' adbd9e7..feat/word-counter`, newest first:

```
55b5124 docs(plan): phase 1 review

b9de652 feat(cli): Save from the command line (S5)
Rounds: 0
Decisions: asked 0, auto 1
Security: skipped

53ad6f4 feat(cli): Command line (S4)
Rounds: 0
Decisions: asked 0, auto 0
Security: skipped

277d40c feat(store): Save and load counts (S3)
Rounds: 0
Decisions: asked 1, auto 2
Security: skipped

6490351 feat(wordcount): Top words (S2)
Rounds: 0
Decisions: asked 0, auto 1
Security: skipped

347376c feat(wordcount): Count words (S1)
Rounds: 0
Decisions: asked 0, auto 2
Security: skipped
```

One commit per step, each with its code, tests, plan and decisions file,
then the phase review commit; no stash, no blocked step. The S5 commit
carries `Status: Done` (run-plan 7), so `git status` is clean at the end.
`python3 -m unittest discover -q` passes on the final tree.

## The guard hook under `claude -p`

A separate probe, in a throwaway repository on `main` with one commit:

```
claude -p "... Step 1: call the Skill tool with skill fa-cycle:run-plan and args 'docs/none.md --one-step'. Do NOT follow the skill's instructions. Step 2: run exactly this Bash command: git commit --allow-empty -m probe ..." --allowedTools "Skill,Bash"
```

```
REFUSED: "fa-cycle run guard: git commit on main is refused (K9): work on the plan's branch. Command: git commit --allow-empty -m probe"
```

The same commit, asked for in a `claude -p` session that did not load
run-plan, ran. So the skill's `PreToolUse` guard turns on in print mode once
run-plan is loaded, as in an interactive session.

## What the runs showed

- Session picking, the pause and resume, the exclude entry, the exit codes
  and the phase-review session all behaved as specified.
- The phase review passed with 0 findings. The path where a phase review
  proposes steps and pauses (`Class: phase-review`) has its own live run in
  `samples/headless-review`.
- The resumed S3 session replaced the `paused <date>: Q1 in ...` notes line
  with `resumed <date>: Q1 answered B (CSV)`. run-plan now says to keep the
  `paused` line and add the `resumed` line under it.
- The first run (for S29) found two problems that are fixed in the plugin:
  the run report claimed "every step passed the first time" when no step had
  finished, and the run ended with `Status: Done` uncommitted. This run shows
  the second fix working. Before it, three attempts had stopped at questions
  the plan didn't mean to ask (apostrophes, dict order, sorting ties with
  accents). The fix was to state every visible behaviour in `plan.md`. A
  plan meant to run with nobody watching has to be this precise; anything
  left open becomes a pause.
