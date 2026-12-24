"""Check that every plugin changed on this branch has a higher version than on main.

Usage: python3 scripts/check_versions.py [--base <ref>]

Run from the repo root. For each plugins/<name>/.claude-plugin/plugin.json it
compares the branch (commits since it left the base, plus uncommitted changes)
with the base, `main` by default, or `origin/main` when there is no local
main. A plugin with changed files whose version is not higher than the base's
fails. Prints one line per plugin and exits 1 if any fails, else 0. When the
base can't be found (a shallow clone, say), it prints SKIP and exits 0.
"""
import glob
import json
import os
import re
import subprocess
import sys

IGNORED = ("evals/results/",)  # eval run output, not part of a release


def git(*args, check=True):
    r = subprocess.run(("git",) + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return r


def version_key(v):
    return tuple(int(n) for n in re.findall(r"\d+", v)[:3])


def find_base(ref):
    for cand in ([ref] if ref else ["main", "origin/main"]):
        r = git("merge-base", "HEAD", cand, check=False)
        if r.returncode == 0:
            return cand, r.stdout.strip()
    return None, None


def changed(base, root):
    files = set(git("diff", "--name-only", base, "--", root).stdout.split())
    files |= set(git("ls-files", "--others", "--exclude-standard", "--", root).stdout.split())
    prefix = root.rstrip("/") + "/"
    return sorted(f for f in files if not f[len(prefix):].startswith(IGNORED))


def main(argv):
    ref = argv[argv.index("--base") + 1] if "--base" in argv else None
    name, base = find_base(ref)
    if base is None:
        print(f"SKIP: no merge base with {ref or 'main or origin/main'}")
        return 0
    bad = 0
    for manifest in sorted(glob.glob("plugins/*/.claude-plugin/plugin.json")):
        manifest = manifest.replace(os.sep, "/")
        root = manifest.split("/.claude-plugin/")[0]
        files = changed(base, root)
        with open(manifest, encoding="utf-8") as f:
            now = json.load(f).get("version", "")
        old_r = git("show", f"{base}:{manifest}", check=False)
        old = json.loads(old_r.stdout).get("version", "") if old_r.returncode == 0 else None
        if not files:
            print(f"OK: {root} unchanged since {name}")
        elif old is None:
            print(f"OK: {root} is new ({now})")
        elif version_key(now) > version_key(old):
            print(f"OK: {root} {old} -> {now}")
        else:
            bad = 1
            print(f"FAIL: {root} changed since {name} ({len(files)} files, e.g. {files[0]}) "
                  f"but its version is still {now}; bump it in {manifest}")
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv))
