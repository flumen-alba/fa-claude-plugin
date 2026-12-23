"""Diff tripwires for run-plan (K10, K12).

Usage: python tripwires.py <plan.md>   (run from the repo root)

Lists uncommitted changed files (tracked and untracked) that are costly to
reverse: dependency manifests and lockfiles, schema or migration files, the
project's verify commands (`.claude/skills/verify/`, which decide whether a
step passes), and files matching the plan's `Costly paths:` globs. Prints one `TRIPWIRE: <rule>:
<path>` line per hit and exits 1 if there are any, else prints `TRIPWIRES:
none` and exits 0. The plan file itself is ignored.
"""
import fnmatch
import os
import re
import subprocess
import sys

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


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def changed_files():
    files = set(git("diff", "--name-only", "HEAD").split())
    files |= set(git("ls-files", "--others", "--exclude-standard").split())
    return sorted(f.replace("\\", "/") for f in files)


def costly_globs(plan_text):
    m = re.search(r"^- Costly paths:\s*(.+)$", plan_text, re.MULTILINE)
    if not m:
        return []
    return [g.strip().strip("`") for g in m.group(1).split(",") if g.strip()]


def match(path, pattern):
    pattern = pattern.replace("**/", "*").replace("/**", "/*")
    return fnmatch.fnmatch(path, pattern)


def main():
    plan = sys.argv[1]
    with open(plan, encoding="utf-8") as f:
        costly = costly_globs(f.read())
    plan_rel = os.path.relpath(os.path.abspath(plan)).replace("\\", "/")
    hits = []
    for path in changed_files():
        if path == plan_rel or path.endswith(".decisions.md"):
            continue
        name = path.rsplit("/", 1)[-1]
        if path.startswith(".claude/skills/verify/"):
            hits.append(("verify-commands", path))
        elif name in MANIFESTS or any(fnmatch.fnmatch(name, g) for g in MANIFEST_GLOBS):
            hits.append(("dependency", path))
        elif any(match(path, g) for g in SCHEMA_GLOBS):
            hits.append(("schema", path))
        elif any(match(path, g) for g in costly):
            hits.append(("costly-path", path))
    for rule, path in hits:
        print(f"TRIPWIRE: {rule}: {path}")
    if not hits:
        print("TRIPWIRES: none")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
