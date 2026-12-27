---
name: redate
description: Make a git commit with a chosen date, or change the dates of one commit or a range of commits, always setting AuthorDate and CommitDate to the same time (Pacific Time, 06:00-22:00 by default). Use when the user runs /fa-general:redate.
argument-hint: "commit <when> | amend [commit] <when> | spread <range> <from> [to]"
disable-model-invocation: true
---

# Redate commits

`redate.py`, in this skill's base directory, does all the date work. Your part is to turn the user's words into one command. Don't set dates with `git commit --date`, `git rebase` or `filter-branch` instead: they change only one of the two dates, or touch more than the dates.

Run it from the user's repo as `python3 "<this skill's base directory>/redate.py" ...`. If `python3` is not found (a python.org install on Windows has only `python`), use `python`.

| The user wants | Command |
|---|---|
| a new commit with a given date | `commit --at "2026-12-18 14:30" -- -m "message"` |
| another date on an existing commit | `amend [<commit>] --at "2026-12-18 14:30"` (default: the last commit) |
| new dates on several commits, evenly from one time to another | `spread <base>..<tip> --start "..." --end "..."` |
| the same, a fixed number of minutes apart | `spread <base>..<tip> --start "..." --every 45` (default 30) |
| the same, with an exact time for each, oldest first | `spread <base>..<tip> --at "..." --at "..."` |

`amend` and `spread` also take `--branch <name>` for a local branch that isn't checked out, and `--dry-run`. `<base>` is not included, so the last 3 commits are `HEAD~3..HEAD`; with `--branch x`, write `x~3..x`. The range `all` means the whole branch, first commit included.

## Times

- Write times as `YYYY-MM-DD HH:MM`. They are Pacific Time, and the script works out daylight time. Add an offset (`2026-12-18 14:30+01:00`) only if the user names another zone.
- For "yesterday" or "last Friday", run `redate.py now` first: it prints the current Pacific date and weekday, which may differ from the machine's. "Last Friday" means the most recent Friday before today, even if that was yesterday. Give the full date in your reply, so a misreading shows.
- If the user gives a day but no time, choose one between 06:00 and 22:00 that is after the parent commit, and say which you chose. If they give no day either, ask.

## New commit

Commit what is staged. If nothing is staged, stage the changes the user means, and ask if that isn't clear. Without a message from the user, write one in the style of the repo's recent commits. Everything after `--` goes to `git commit`, and its hooks run as usual.

## Existing commits

For "this branch" or "my commits", the range is usually `<main branch>..<branch>`. Run with `--dry-run` first and check that it lists exactly the commits the user meant, since a wrong range is easy to miss afterwards. If it does, run it for real without asking again.

## When it refuses

The script changes nothing and prints `REFUSED: <check>: <reason>` lines. The checks are `hours` (outside 06:00-22:00), `order` (a commit would be dated before its parent), `future`, and `pushed` (the commit is already on a remote). Tell the user the reason and ask before running again with `--allow <check>`, unless they already asked for exactly that, such as naming a 23:30 time. For `order`, first suggest a time that fits, or `spread` over the neighbouring commits too.

## Afterwards

Tell the user the new dates, and for `amend` and `spread` also the `UNDO:` command and any `NOTE:` lines. Rewritten commits have new hashes, so old hashes quoted in files or tickets no longer match. Never push: if the remote has the old commits, give the user the force-push command from the note and leave it to them.
