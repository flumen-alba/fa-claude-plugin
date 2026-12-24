"""Write the run report for an fa-cycle plan run (see the run-report skill).

Usage: python3 report.py <plan file> [--since <rev>] [--started <time>] [--out <file>]

Run it from the repo root. The report is built only from what a run leaves
behind, so it works after an unattended run as well as at the end of one:

- the plan: step markers and notes (`round <R>/3:`, `blocked <date>:`,
  `stash:`, `minor:`, `concern:` lines) and the `- Phase review:` lines;
- the decisions file next to the plan: the entries added since --since
  (committed or not), split into `By: auto` and `By: user`;
- git: the commits in <since>..HEAD, with their `Rounds:`, `Decisions:` and
  `Security:` trailers, and the commits.py range check.

--since is the commit the run started from (run-plan notes it in preflight).
Without it, the run is everything since the merge base with main (or master),
or the whole history if there is none. --started is the run's start time, as
an ISO time or a Unix timestamp; it gives the first step a time (later steps
are timed from the commit before them).

Writes the report to `<git dir>/fa-cycle/run-report.md` (or --out), prints it,
then `REPORT: <path>`. Exit 0 on success, 2 on bad usage, an unreadable plan,
or a git failure.
"""
import os
import re
import subprocess
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "run-plan"))
from brief import depends, sections  # noqa: E402
from commits import check_range  # noqa: E402
from phase import markers, phases, side_files, skipped  # noqa: E402
import paths  # noqa: E402

TITLE = re.compile(r"^### \[(.)\] (S\d+)\. (.*)$")
STEP_COMMIT = re.compile(r" \((S\d+)\)$")
BLOCK_COMMIT = re.compile(r"^chore\(plan\): block (S\d+)$")
PHASE_COMMIT = re.compile(r"^docs\(plan\): phase (\d+) review$")
ENTRY = re.compile(r"^## (.+?)\s*$")
FIELD = re.compile(r"^- ([A-Za-z][A-Za-z ]*): ?(.*)$")
NONE = "- none"


def git(*args):
    return subprocess.run(("git",) + args, check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def try_git(*args):
    try:
        return git(*args)
    except subprocess.CalledProcessError:
        return None


# ---- plan --------------------------------------------------------------

def read_steps(lines):
    """{id: {"mark", "title", "notes": [str]}} in file order."""
    secs, _ = sections(lines)
    steps = {}
    for sid, (start, end) in sorted(secs.items(), key=lambda kv: kv[1][0]):
        m = TITLE.match(lines[start])
        notes, inside = [], False
        for line in lines[start + 1:end]:
            if re.match(r"^- Notes\b", line):
                inside = True
                rest = line.split(":", 1)[1].strip() if ":" in line else ""
                if rest:
                    notes.append(rest)
            elif inside and re.match(r"^\s+- ", line):
                notes.append(line.strip()[2:].strip())
            elif inside and line.strip() and not line.startswith((" ", "\t")):
                inside = False
        steps[sid] = {"mark": m.group(1), "title": m.group(3).strip(), "notes": notes}
    return steps


def notes_with(step, prefix):
    p = prefix.lower()
    return [n for n in step["notes"] if n.lower().startswith(p)]


def blocked_by(lines, secs, marks, sid, seen=()):
    """The `[!]` step that sid hangs on, or None."""
    for d in depends(lines, secs, sid):
        if d in seen:
            continue
        if marks.get(d) == "!":
            return d
        hit = blocked_by(lines, secs, marks, d, seen + (sid,))
        if hit:
            return hit
    return None


def next_ready(lines, secs, marks, skip):
    for sid in sorted(secs, key=lambda s: secs[s][0]):
        if marks.get(sid) == "~":
            return sid
    for sid in sorted(secs, key=lambda s: secs[s][0]):
        if marks.get(sid) == " " and sid not in skip and all(
                marks.get(d) == "x" for d in depends(lines, secs, sid)):
            return sid
    return None


def review_lines(lines):
    """{phase number: the text after `- Phase review: `}."""
    out = {}
    for num, _, head, _, reviewed in phases(lines):
        if not reviewed:
            continue
        for line in lines[head + 1:]:
            if line.startswith("- Phase review:"):
                out[num] = line[len("- Phase review:"):].strip()
                break
    return out


def review_minors(lines, num):
    """The findings marked `— minor` under phase num's review line."""
    out = []
    for n, _, head, _, reviewed in phases(lines):
        if n != num or not reviewed:
            continue
        i = next(j for j in range(head + 1, len(lines)) if lines[j].startswith("- Phase review:"))
        for line in lines[i + 1:]:
            if not re.match(r"^\s+- ", line):
                break
            m = re.match(r"^\s+- (?:\[Minor\]\s*)?(.*?)\s*[—–-]+\s*minor\s*$", line)
            if m:
                out.append(m.group(1))
    return out


def pending_review(lines, secs, marks, skip):
    for num, _, _, steps, reviewed in phases(lines):
        done = any(marks[s] == "x" for s in steps)
        finished = bool(steps) and all(marks[s] in "x!" or s in skip for s in steps)
        if finished and done and not reviewed:
            return num
    return None


# ---- decisions ---------------------------------------------------------

def entries(text):
    """[(heading, {field: value}, raw text)] in file order."""
    out, cur = [], None
    for line in (text or "").splitlines():
        m = ENTRY.match(line)
        if m:
            cur = [m.group(1), {}, [line]]
            out.append(cur)
        elif cur is not None:
            cur[2].append(line)
            f = FIELD.match(line)
            if f:
                cur[1][f.group(1).strip().lower()] = f.group(2).strip()
    return [(h, f, "\n".join(r).strip()) for h, f, r in out]


def new_entries(path, since):
    try:
        with open(path, encoding="utf-8") as f:
            now = f.read()
    except OSError:
        return []
    old = try_git("show", f"{since}:./{paths.rel(path)}") if since else None
    seen = {}
    for _, _, raw in entries(old):
        seen[raw] = seen.get(raw, 0) + 1
    out = []
    for e in entries(now):
        if seen.get(e[2]):
            seen[e[2]] -= 1
        else:
            out.append(e)
    return out


def split_heading(h):
    m = re.match(r"^(S\d+|Phase \d+)\s*[—–-]+\s*(.*)$", h)
    return (m.group(1), m.group(2)) if m else ("—", h)


# ---- git ---------------------------------------------------------------

def default_since():
    for base in ("main", "master"):
        mb = try_git("merge-base", "HEAD", base)
        if mb and mb.strip() != git("rev-parse", "HEAD").strip():
            return mb.strip()
    return None


def commits(since):
    rng = f"{since}..HEAD" if since else "HEAD"
    raw = git("log", "--reverse", "--no-merges", "--format=%H%x1f%ct%x1f%B%x1e", rng)
    out = []
    for rec in raw.split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        sha, ct, body = rec.split("\x1f", 2)
        subject = body.split("\n", 1)[0].strip()
        trailers = dict(re.findall(r"^(Rounds|Decisions|Security): *(.+)$", body, re.M))
        out.append({"sha": sha, "time": int(ct), "subject": subject, "trailers": trailers})
    return out


def parse_time(value):
    if value is None:
        return None
    if re.fullmatch(r"\d+", value):
        return int(value)
    try:
        return int(datetime.fromisoformat(value.strip().replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def duration(seconds):
    if seconds is None or seconds < 0:
        return "n/a"
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h}h{m:02d}m" if h else f"{m}m{s:02d}s"


# ---- report ------------------------------------------------------------

def build(plan, since, started):
    with open(plan, encoding="utf-8") as f:
        text = f.read()
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else plan
    status = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("- Status:")), "?")
    secs, _ = sections(lines)
    marks = markers(lines)
    skip = skipped(lines, secs, marks)
    steps = read_steps(lines)
    branch = git("branch", "--show-current").strip() or "(detached)"
    head = git("rev-parse", "HEAD").strip()
    log = commits(since)

    done, blocked, reviews = [], [], []
    prev = parse_time(started)
    for c in log:
        s, b, p = STEP_COMMIT.search(c["subject"]), BLOCK_COMMIT.match(c["subject"]), PHASE_COMMIT.match(c["subject"])
        took = duration(c["time"] - prev) if prev is not None else "n/a"
        if s and s.group(1) in steps:
            done.append((s.group(1), c, took))
        elif b and b.group(1) in steps:
            blocked.append((b.group(1), c, took))
        elif p:
            reviews.append(p.group(1))
        prev = c["time"]
    # A step blocked and then finished in the same run counts as done only, and
    # a step with several commits in the run is listed once.
    finished = {sid for sid, _, _ in done}
    blocked = [e for i, e in enumerate(blocked)
               if e[0] not in finished and e[0] not in {b[0] for b in blocked[:i]}]
    run_steps = list(dict.fromkeys([sid for sid, _, _ in done] + [sid for sid, _, _ in blocked]))
    left = [s for s in steps if marks[s] in " ~" and s not in skip]

    out = [f"# Run report — {title}", ""]
    out.append(f"RUN: {plan} on {branch}, {(since or 'root')[:7]}..{head[:7]} — "
               f"{len(done)} done, {len(blocked)} blocked, {len(skip)} skipped, {len(left)} left")
    out.append(f"PLAN STATUS: {status}")

    out += ["", "## Steps done", ""]
    if done:
        out += ["| Step | Title | Commit | Rounds | Decisions | Security | Time |",
                "|---|---|---|---|---|---|---|"]
        for sid, c, took in done:
            t = c["trailers"]
            rounds = t.get("Rounds", str(len(notes_with(steps[sid], "round "))))
            out.append(f"| {sid} | {steps[sid]['title']} | {c['sha'][:7]} | {rounds} | "
                       f"{t.get('Decisions', 'n/a')} | {t.get('Security', 'n/a')} | {took} |")
    else:
        out.append(NONE)

    out += ["", "## Review rounds", ""]
    rows = []
    for sid in run_steps:
        for n in notes_with(steps[sid], "round "):
            rows.append(f"- {sid} — {n}")
    # With no step finished in the run (a paused one-step session), nothing passed yet.
    out += rows or (["- none: every step passed verify and review the first time"] if run_steps
                    else [NONE])

    news = new_entries(side_files(plan)[1], since)
    auto = [e for e in news if e[1].get("by", "").lower() == "auto"]
    asked = [e for e in news if e[1].get("by", "").lower() != "auto"]
    out += ["", "## Decisions made automatically", ""]
    if auto:
        for h, f, _ in auto:
            sid, what = split_heading(h)
            rule = f.get("rule", "?")
            rule = "rule " + rule if rule[:1].isdigit() or rule == "?" else rule
            out.append(f"- {sid} — {what} — {f.get('class', '?')}, {rule}; "
                       f"basis: {f.get('basis', '?')}; choice: {f.get('choice', '?')}; "
                       f"cost if wrong: {f.get('cost if wrong', '?')}")
    else:
        out.append(NONE)
    out += ["", "## Questions asked", ""]
    if asked:
        for h, f, _ in asked:
            sid, what = split_heading(h)
            out.append(f"- {sid} — {what} ({f.get('class', '?')}, {f.get('source', '?')}) — "
                       f"options: {f.get('options', '?')} → {f.get('choice', '?')}")
    else:
        out.append(NONE)

    out += ["", "## Blocked", ""]
    rows = []
    for sid in steps:
        if marks[sid] != "!":
            continue
        why = (notes_with(steps[sid], "blocked ") or ["no blocked line in the notes"])[-1]
        stash = notes_with(steps[sid], "stash:")
        when = "this run" if sid in run_steps else "before this run"
        rows.append(f"- {sid} {steps[sid]['title']} ({when}) — {why}"
                    + (f"; {stash[-1]}" if stash else ""))
    out += rows or [NONE]

    out += ["", "## Skipped", ""]
    rows = [f"- {sid} {steps[sid]['title']} — depends on {blocked_by(lines, secs, marks, sid)} (blocked)"
            for sid in steps if sid in skip]
    out += rows or [NONE]

    out += ["", "## Deferred minor findings", ""]
    rows = [f"- {sid} — {n.split(':', 1)[1].strip()}" for sid in run_steps
            for n in notes_with(steps[sid], "minor:")]
    rows += [f"- Phase {n} review — {f}" for n in reviews for f in review_minors(lines, n)]
    out += rows or [NONE]

    out += ["", "## Concerns", ""]
    rows = [f"- {sid} — {n.split(':', 1)[1].strip()}" for sid in run_steps
            for n in notes_with(steps[sid], "concern:")]
    out += rows or [NONE]

    out += ["", "## Phase reviews", ""]
    lines_by_phase = review_lines(lines)
    rows = [f"- Phase {n} — {lines_by_phase.get(n, 'review line missing from the plan')}" for n in reviews]
    out += rows or [NONE]

    out += ["", "## Commits", ""]
    try:
        count, problems = check_range(f"{since}..HEAD" if since else "HEAD", plan)
        out += [f"COMMIT: {sha} {p}" for sha, p in problems]
        out.append(f"COMMIT: {count} checked, {len({sha for sha, _ in problems})} bad")
    except subprocess.CalledProcessError as e:
        out.append(f"COMMIT: check failed: {e.stderr.strip()}")

    out += ["", "## Next", ""]
    review = pending_review(lines, secs, marks, skip)
    nxt = next_ready(lines, secs, marks, skip)
    if review:
        out.append(f"NEXT: phase {review} review")
    elif nxt:
        out.append(f"NEXT: {nxt} {steps[nxt]['title']}" + (" (in progress)" if marks[nxt] == "~" else ""))
    else:
        out.append("NEXT: none ready")
    base = (since or "<base>")[:7]
    out.append(f"REVIEW AND MERGE: git log --oneline {base}..{branch}, then git diff {base}...{branch}; "
               "push and open a PR yourself when happy.")
    return "\n".join(out) + "\n"


def take(args, flag):
    if flag not in args:
        return None, True
    i = args.index(flag)
    if i + 1 >= len(args):
        return None, False
    value = args[i + 1]
    del args[i:i + 2]
    return value, True


def emit(text):
    sys.stdout.buffer.write(text.encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def main(argv):
    args = argv[1:]
    since, ok1 = take(args, "--since")
    started, ok2 = take(args, "--started")
    out, ok3 = take(args, "--out")
    if not (ok1 and ok2 and ok3) or len(args) != 1:
        print("usage: report.py <plan file> [--since <rev>] [--started <time>] [--out <file>]", file=sys.stderr)
        return 2
    plan = args[0]
    if started is not None and parse_time(started) is None:
        print(f"REPORT: cannot read --started {started!r}; give an ISO time or a Unix timestamp", file=sys.stderr)
        return 2
    try:
        if since:
            since = git("rev-parse", "--verify", since + "^{commit}").strip()
        else:
            since = default_since()
        report = build(plan, since, started)
        out = out or git("rev-parse", "--git-path", "fa-cycle/run-report.md").strip()
    except OSError as e:
        print(f"REPORT: cannot read {plan}: {e.strerror}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as e:
        print(f"REPORT: git failed: {(e.stderr or '').strip()}", file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(report)
    emit(report + f"\nREPORT: {out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
