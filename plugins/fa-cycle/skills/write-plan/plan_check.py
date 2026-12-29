"""Check an fa-cycle plan file against the plan-format rules a script can check.

Usage: python3 plan_check.py <plan file> [--root <repo root>]

Prints one `PLAN: <problem>` line per problem, then `PLAN: <n> steps, <n> problems`.
Exit 0 when there are no problems, 1 when there are, 2 on bad usage or an unreadable file.
It checks shape only (header keys, step headings, required bullets, IDs, interface
names, vague words, the `Size: light` mark); whether a step is clear and small is the plan-refiner's job.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "run-plan"))
from light import start_reasons  # noqa: E402

STEP = re.compile(r"^### \[(.)\] (S\d+)\.\s*(.*)$")
STEP_LOOSE = re.compile(r"^###\s+\[.*?\]\s*S\d+")
HEADING = re.compile(r"^#{1,3} ")
KEY = re.compile(r"^- ([A-Z][A-Za-z ]*?)(?: \([^)]*\))?:\s*(.*)$")
MARKERS = " ~x!"
STATUSES = ("Not started", "In progress", "Done", "Blocked")
VAGUE = [
    r"\bTBD\b", r"\bTODO\b", r"\bhandle (?:all )?edge cases\b", r"\bworks? well\b",
    r"\bis robust\b", r"\bclean ?up\b", r"\bas needed\b", r"\band so on\b",
    r"\bif necessary\b", r"\bsomehow\b",
]
VAGUE_RE = re.compile("|".join(VAGUE), re.IGNORECASE)
QUOTED = re.compile(r"`[^`]*`|\"[^\"]*\"|\u201c[^\u201d]*\u201d")
NAME = re.compile(r"`([A-Za-z_$][\w.$/\-]*)")


def parse(text):
    """Return (header lines, steps). A step is a dict: marker, id, title, line, body (list of lines)."""
    lines = text.splitlines()
    header, steps, cur, in_header = [], [], None, True
    for no, line in enumerate(lines, 1):
        m = STEP.match(line)
        if m or STEP_LOOSE.match(line):
            in_header = False
            cur = {"marker": m.group(1) if m else None, "id": m.group(2) if m else None,
                   "title": m.group(3).strip() if m else "", "line": no, "raw": line, "body": []}
            steps.append(cur)
            continue
        if HEADING.match(line):
            if no > 1:
                in_header = False
            cur = None
            continue
        if in_header:
            header.append(line)
        elif cur is not None:
            cur["body"].append(line)
    return lines, header, steps


def bullets(body):
    """Top-level bullets: {key: [value text, sub-bullet lines...]} in order; free bullets under None."""
    out, key = {}, None
    for line in body:
        if line.startswith("- "):
            m = KEY.match(line)
            key = m.group(1) if m else None
            out.setdefault(key, []).append(m.group(2) if m else line[2:])
        elif line.startswith((" ", "\t")) and line.strip() and key is not None:
            out[key].append(line.strip())
    return out


def names(parts):
    return {m.group(1).rstrip(".") for p in parts for m in NAME.finditer(p)}


def interfaces(parts):
    """Split an Interfaces: bullet into consumed and produced names."""
    consumes, produces, side = [], [], None
    for p in parts:
        s = p.lstrip("- ").strip()
        if s.startswith("Consumes:"):
            side, s = consumes, s[len("Consumes:"):]
        elif s.startswith("Produces:"):
            side, s = produces, s[len("Produces:"):]
        if side is not None:
            side.append(s)
    return names(consumes), names(produces)


def check(text, root="."):
    problems = []
    lines, header, steps = parse(text)
    if not lines or not lines[0].startswith("# "):
        problems.append("line 1: the plan must start with `# <title>`")
    keys = {}
    for line in header:
        m = KEY.match(line)
        if m:
            keys[m.group(1)] = m.group(2)
    if "Status" not in keys:
        problems.append("header: no `- Status:` line")
    elif keys["Status"].strip() not in STATUSES:
        problems.append(f"header: Status `{keys['Status'].strip()}` is not one of {', '.join(STATUSES)}")
    if "Verify" not in keys:
        if not os.path.isfile(os.path.join(root, ".claude", "skills", "verify", "SKILL.md")):
            problems.append("header: no `- Verify:` line and no .claude/skills/verify/SKILL.md")
    elif "`" not in keys["Verify"] and not os.path.isfile(
            os.path.join(root, ".claude", "skills", "verify", "SKILL.md")):
        problems.append("header: Verify has no command in backticks and there is no verify skill")
    if not steps:
        problems.append("no steps (`### [ ] S<n>. <title>`)")

    ids = [s["id"] for s in steps if s["id"]]
    seen = set()
    for s in steps:
        where = f"line {s['line']}"
        if s["id"] is None:
            problems.append(f"{where}: bad step heading `{s['raw']}`; use `### [ ] S<n>. <title>`")
            continue
        if s["marker"] not in MARKERS:
            problems.append(f"{s['id']}: marker `[{s['marker']}]` is not one of [ ], [~], [x], [!]")
        if s["id"] in seen:
            problems.append(f"{s['id']}: the ID is used twice")
        seen.add(s["id"])
        if not s["title"]:
            problems.append(f"{s['id']}: no title")

    deps = {}
    for i, s in enumerate(steps):
        if s["id"] is None:
            continue
        b = bullets(s["body"])
        if "Size" in b:
            size = b["Size"][0].strip()
            if size != "light":
                problems.append(f"{s['id']}: `Size: {size}` is not `Size: light`, the only value")
            elif s["marker"] == " ":
                problems += [f"{s['id']}: can't be `Size: light`: {r}" for r in start_reasons(text, s["id"])]
        acc = b.get("Accept when")
        if not acc:
            problems.append(f"{s['id']}: no `Accept when:` line")
        elif not "".join(acc).strip():
            problems.append(f"{s['id']}: `Accept when:` is empty")
        if "Depends on" in b:
            val = b["Depends on"][0]
            refs = re.findall(r"S\d+", val)
            if not refs and val.strip().lower() != "none":
                problems.append(f"{s['id']}: `Depends on:` should list step IDs or say `none`")
            for r in refs:
                if r == s["id"]:
                    problems.append(f"{s['id']}: depends on itself")
                elif r not in seen:
                    problems.append(f"{s['id']}: depends on {r}, which is not in the plan")
            deps[s["id"]] = [r for r in refs if r != s["id"]]
        else:
            prev = next((t["id"] for t in reversed(steps[:i]) if t["id"]), None)
            deps[s["id"]] = [prev] if prev else []
        if ("Run" in b) != ("Expected" in b):
            problems.append(f"{s['id']}: `Run:` and `Expected:` go together")
        for line in s["body"]:
            if line.startswith("- Notes"):
                break
            m = VAGUE_RE.search(QUOTED.sub("", line))
            if m:
                problems.append(f"{s['id']}: vague wording `{m.group(0)}`: say what to check instead")
                break
        s["consumes"], s["produces"] = interfaces(b.get("Interfaces", []))

    def ancestors(sid, acc=None):
        acc = set() if acc is None else acc
        for d in deps.get(sid, []):
            if d not in acc:
                acc.add(d)
                ancestors(d, acc)
        return acc

    producer = {}
    for s in steps:
        for n in s.get("produces", ()):
            producer.setdefault(n, s["id"])
    for s in steps:
        if s["id"] is None:
            continue
        up = ancestors(s["id"])
        for n in sorted(s.get("consumes", ())):
            p = producer.get(n)
            if p and p != s["id"] and p not in up:
                problems.append(f"{s['id']}: consumes `{n}` from {p} but does not depend on it")
    for sid in ids:
        if sid in ancestors(sid):
            problems.append(f"{sid}: dependency cycle")
    return len([s for s in steps if s["id"]]), problems


def main(argv):
    args = argv[1:]
    root = "."
    if "--root" in args:
        i = args.index("--root")
        if i + 1 >= len(args):
            print("usage: plan_check.py <plan file> [--root <repo root>]", file=sys.stderr)
            return 2
        root = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        print("usage: plan_check.py <plan file> [--root <repo root>]", file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print(f"PLAN: cannot read {args[0]}: {e.strerror}", file=sys.stderr)
        return 2
    n, problems = check(text, root)
    out = "".join(f"PLAN: {p}\n" for p in problems) + f"PLAN: {n} steps, {len(problems)} problems\n"
    sys.stdout.buffer.write(out.encode("utf-8"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
