"""List a plan's open findings and say whether its cleanup is due.

Usage: python3 cleanup.py <plan file> status

A run sets small things aside instead of fixing them: `minor:` and `concern:`
lines in step notes, and phase-review findings marked `— minor`. The cleanup
(run-plan, section 11) collects them once, at the end of the plan, so the user
picks which to fix and which to drop, and the plan ends with nothing open.

status prints one line per open item, in file order:
    ITEM <k>: <S<n> | Phase <n>> <minor | concern>: <text>
and then one of:
    CLEANUP: not yet   a step is still to do or in progress, or a phase review is due
    CLEANUP: done      the plan has a `- Cleanup:` line (the cleanup is done once)
    CLEANUP: none      everything is finished and nothing is open
    CLEANUP: due       everything is finished and there are open items

Exit 0 on success, 2 on bad usage or an unreadable plan.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brief import sections  # noqa: E402
from phase import REVIEW_LINE, markers, phase_states, phases, skipped  # noqa: E402

CLEANUP_LINE = "- Cleanup:"
NOTE = re.compile(r"^\s+- (minor|concern):\s*(.*\S)")
REVIEW_MINOR = re.compile(r"^\s+- (.*\S)\s+[—–-]+\s*minor\s*$")


def items(lines):
    """[(where, kind, text)] for every open finding, in file order."""
    secs, _ = sections(lines)
    found = []
    for sid, (start, end) in secs.items():
        for i in range(start + 1, end):
            m = NOTE.match(lines[i])
            if m:
                found.append((i, sid, m.group(1), m.group(2)))
    for num, _, head, _, reviewed in phases(lines):
        if not reviewed:
            continue
        i = next(j for j in range(head + 1, len(lines)) if lines[j].startswith(REVIEW_LINE))
        for j in range(i + 1, len(lines)):
            if not lines[j].startswith((" ", "\t")):
                break
            m = REVIEW_MINOR.match(lines[j])
            if m:
                found.append((j, f"Phase {num}", "minor", m.group(1)))
    return [(where, kind, text) for _, where, kind, text in sorted(found)]


def state(text):
    """(open items, "not yet" | "done" | "none" | "due")."""
    lines = text.splitlines()
    open_items = items(lines)
    if any(line.startswith(CLEANUP_LINE) for line in lines):
        return open_items, "done"
    secs, _ = sections(lines)
    marks = markers(lines)
    skip = skipped(lines, secs, marks)
    if any(m == "~" or (m == " " and sid not in skip) for sid, m in marks.items()):
        return open_items, "not yet"
    if phase_states(text)[1]:
        return open_items, "not yet"
    return open_items, "due" if open_items else "none"


def status(text):
    open_items, st = state(text)
    rows = [f"ITEM {k}: {where} {kind}: {t}" for k, (where, kind, t) in enumerate(open_items, 1)]
    rows.append(f"CLEANUP: {st}")
    return rows


def emit(line):
    sys.stdout.buffer.write((line + "\n").encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def main(argv):
    if len(argv) != 3 or argv[2] != "status":
        emit(__doc__.strip().split("\n\n")[1])
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        emit(f"ERROR: cannot read {argv[1]}: {e}")
        return 2
    for row in status(text):
        emit(row)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
