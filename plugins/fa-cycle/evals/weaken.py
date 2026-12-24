"""Check which reviewer eval cases guard which checklist item.

For each numbered item in the reviewer's checklist, copy the plugin to a temp
folder, delete that one item from the copy's review-rubric skill, run the reviewer
cases on the copy, and report the graders that failed. An item that no case
catches is unguarded: deleting it from the real prompt would go unnoticed.

The real plugin is never changed. Costs about $0.55 per item (4 cases, 1 run).

Usage, from the repo root:
    python3 plugins/fa-cycle/evals/weaken.py [--items 2,3] [--runs 1]
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
ITEM = re.compile(r"^(\d+)\. \*\*(.+?)\*\*.*\n", re.M)


def checklist(text):
    """Return {number: (title, line)} for the items in the Checklist section."""
    start = text.index("## Checklist")
    end = text.index("\n## ", start + 1)
    return {int(m[1]): (m[2].rstrip("."), m[0]) for m in ITEM.finditer(text, start, end)}


def run(item, line, runs, tmp):
    copy = Path(tmp) / f"item{item}"
    for part in (".claude-plugin", "agents", "skills", "evals"):
        shutil.copytree(PLUGIN / part, copy / part, ignore=shutil.ignore_patterns("results"))
    reviewer = copy / "skills" / "review-rubric" / "SKILL.md"
    text = reviewer.read_text(encoding="utf-8")
    reviewer.write_text(text.replace(line, "", 1), encoding="utf-8")
    out = Path(tmp) / f"item{item}.json"
    subprocess.run(
        ["claude", "plugin", "eval", str(copy), "--tag", "reviewer", "--runs", str(runs),
         "--ablation", "none", "--trust-plugin", "--no-publish", "-j", "4", "--json", str(out)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    result = json.loads(out.read_text(encoding="utf-8"))
    failed = []
    for case in result["cases"]:
        for i, r in enumerate(case["arms"]["with"], 1):
            if r.get("error"):
                failed.append(f"{case['name']} run {i}: error")
            failed += [f"{case['name']}/{g['name']}" for g in r["graders"] if not g["passed"]]
    return sorted(set(failed)), result.get("costUsd", 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", help="comma-separated item numbers (default: all)")
    ap.add_argument("--runs", type=int, default=1)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    items = checklist((PLUGIN / "skills" / "review-rubric" / "SKILL.md").read_text(encoding="utf-8"))
    chosen = [int(n) for n in args.items.split(",")] if args.items else sorted(items)
    unguarded, total = [], 0.0
    with tempfile.TemporaryDirectory(prefix="fa-weaken-") as tmp:
        for n in chosen:
            title, line = items[n]
            failed, cost = run(n, line, args.runs, tmp)
            total += cost
            print(f"item {n} ({title}): " + (", ".join(failed) if failed else "UNGUARDED (all cases still pass)"))
            if not failed:
                unguarded.append(n)
    print(f"cost ${total:.2f}")
    return 1 if unguarded else 0


if __name__ == "__main__":
    sys.exit(main())
