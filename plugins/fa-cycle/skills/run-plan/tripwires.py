"""Diff tripwires for run-plan (K10, K12).

Usage: python3 tripwires.py <plan.md>   (run from the repo root)

Lists uncommitted changed files (tracked and untracked) that are costly to
reverse: dependency manifests and lockfiles, schema or migration files, the
project's verify commands (`.claude/skills/verify/`, which decide whether a
step passes), and files matching the plan's `Costly paths:` globs. Prints one `TRIPWIRE: <rule>:
<path>` line per hit and exits 1 if there are any, else prints `TRIPWIRES:
none` and exits 0. The plan file and its own decisions file are ignored;
other plans' decisions files are checked like any other file.
"""
import fnmatch
import os
import re
import sys

import paths  # same folder
from phase import side_files  # same folder
from shared import git  # same folder

MANIFESTS = {
    "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb",
    "requirements.txt", "requirements-dev.txt", "pyproject.toml", "poetry.lock",
    "Pipfile", "Pipfile.lock", "uv.lock", "setup.py", "setup.cfg", "environment.yml",
    "go.mod", "go.sum", "Cargo.toml", "Cargo.lock", "Gemfile", "Gemfile.lock",
    "composer.json", "composer.lock", "pom.xml", "build.gradle", "build.gradle.kts",
    "packages.config", "Directory.Packages.props", "global.json",
}
MANIFEST_GLOBS = ["*.csproj", "*.fsproj", "*.vbproj", "requirements*.txt"]
SCHEMA_GLOBS = [
    "*migrations/*", "*migration/*", "*migrate/*", "*schema.prisma", "*schema.sql",
    "*.sql", "*schema.graphql", "*.proto", "*alembic/*", "*db/schema.rb",
]


def git_names(*args):
    """The file names a git command lists. -z gives them whole: never quoted, whatever they contain."""
    return [n for n in git(*args, "-z").split("\0") if n]


def changed_files(renames=True):
    """The uncommitted changed files. A rename gives its new name only, or both names if renames is False."""
    flags = [] if renames else ["--no-renames"]
    files = set(git_names("diff", "--name-only", *flags, "HEAD"))
    files |= set(git_names("ls-files", "--others", "--exclude-standard"))
    return sorted(f.replace("\\", "/") for f in files)


def costly_globs(plan_text):
    m = re.search(r"^- Costly paths:\s*(.+)$", plan_text, re.MULTILINE)
    if not m:
        return []
    return [g.strip().strip("`") for g in m.group(1).split(",") if g.strip()]


def match(path, pattern):
    pattern = pattern.replace("**/", "*").replace("/**", "/*")
    return fnmatch.fnmatch(path, pattern)


def path_rule(path, costly):
    """The name of the first rule that flags path, or None. costly: the plan's `Costly paths:` globs."""
    name = path.rsplit("/", 1)[-1]
    if path.startswith(".claude/skills/verify/"):
        return "verify-commands"
    if name in MANIFESTS or any(fnmatch.fnmatch(name, g) for g in MANIFEST_GLOBS):
        return "dependency"
    if any(match(path, g) for g in SCHEMA_GLOBS):
        return "schema"
    if any(match(path, g) for g in costly):
        return "costly-path"
    return None


def hits(plan, files=None):
    """[(rule, path)] for the flagged files (default: the uncommitted changes), without the plan's own."""
    with open(plan, encoding="utf-8") as f:
        costly = costly_globs(f.read())
    own = {paths.rel(p) for p in side_files(plan)}
    rules = [(path_rule(p, costly), p) for p in (changed_files() if files is None else files) if p not in own]
    return [(rule, path) for rule, path in rules if rule]


def main():
    found = hits(sys.argv[1])
    for rule, path in found:
        print(f"TRIPWIRE: {rule}: {path}")
    if not found:
        print("TRIPWIRES: none")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows code page can't print every file name
    main()
