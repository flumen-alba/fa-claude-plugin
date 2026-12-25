"""Check that README.md and its workflow diagram still match the fa-cycle plugin.

Usage: python3 scripts/check_docs.py

Run from the repo root. Prints one FAIL line per problem and exits 1, or prints
OK and exits 0. It checks that:
- the README has exactly one Mermaid diagram, and it names every fa-cycle agent;
- the README names every fa-cycle skill;
- every `fa-cycle:<name>` in the README is a real agent or skill, every node
  coloured as an agent or skill names one, and every script in the diagram exists;
- the `<!-- docs checked: fa-cycle <version> -->` line has the plugin's current
  version. Each branch that changes the plugin bumps the version, so each such
  branch has to check the docs again. See CLAUDE.md for what to check.

It can't tell whether the diagram's arrows or the prose are right.
"""
import json
import os
import re
import sys

PLUGIN = "plugins/fa-cycle"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def names(text, name):
    """True if text has name as a whole word (reviewer is not in phase-reviewer)."""
    return re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text) is not None


def problems(root="."):
    plugin = os.path.join(root, *PLUGIN.split("/"))
    agents = sorted(f[:-3] for f in os.listdir(os.path.join(plugin, "agents"))
                    if f.endswith(".md"))
    skill_dir = os.path.join(plugin, "skills")
    skills = sorted(d for d in os.listdir(skill_dir)
                    if os.path.isfile(os.path.join(skill_dir, d, "SKILL.md")))
    scripts = {f for _, _, files in os.walk(plugin) for f in files if f.endswith(".py")}
    version = json.loads(read(os.path.join(plugin, ".claude-plugin", "plugin.json")))["version"]
    readme = read(os.path.join(root, "README.md"))
    out = []

    blocks = re.findall(r"^```mermaid\n(.*?)^```", readme, re.M | re.S)
    if len(blocks) != 1:
        out.append(f"README.md has {len(blocks)} Mermaid diagrams, expected 1")
    diagram = "\n".join(blocks)
    if blocks:
        out += [f"the diagram does not show the agent {a}" for a in agents
                if not names(diagram, a)]
    out += [f"README.md does not name the skill {s}" for s in skills if not names(readme, s)]

    for ref in sorted(set(re.findall(r"\bfa-cycle:([a-z][a-z0-9-]*)", readme))):
        if ref not in agents + skills:
            out.append(f"README.md names fa-cycle:{ref}, which is not an agent or skill")
    for script in sorted(set(re.findall(r"\w+\.py\b", diagram))):
        if script not in scripts:
            out.append(f"the diagram names {script}, which is not in {PLUGIN}")
    labels = dict(re.findall(r'\b(\w+)[\[({]+"([^"]*)"', diagram))
    for kind, known in (("agent", agents), ("skill", skills)):
        for ids in re.findall(rf"^\s*class ([\w,]+) {kind}\s*$", diagram, re.M):
            for node in ids.split(","):
                if not any(names(labels.get(node, ""), k) for k in known):
                    out.append(f"diagram node {node} is coloured as a {kind} "
                               f"but its label names no current {kind}")

    stamp = re.search(r"<!-- docs checked: fa-cycle (\S+) -->", readme)
    if not stamp or stamp.group(1) != version:
        have = stamp.group(1) if stamp else "none"
        out.append(f"docs last checked for fa-cycle {have}, the plugin is {version}: compare "
                   "the README and its diagram with the workflow (see CLAUDE.md), fix them, "
                   f"then set the line to <!-- docs checked: fa-cycle {version} -->")
    return out


def main():
    found = problems()
    for p in found:
        print(f"FAIL: {p}")
    if not found:
        print("OK: README.md and its diagram match fa-cycle")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
