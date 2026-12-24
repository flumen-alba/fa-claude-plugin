"""Helpers the run-plan and run-report scripts share: the commit-subject
patterns, a git runner and a command-line flag reader.

Defined here once so the scripts agree on what a step, block or phase-review
commit looks like.
"""
import re
import subprocess

STEP_COMMIT = re.compile(r" \((S\d+)\)$")
BLOCK_COMMIT = re.compile(r"^chore\(plan\): block (S\d+)$")
PHASE_COMMIT = re.compile(r"^docs\(plan\): phase (\d+) review$")


def git(*args, cwd=None, check=True):
    """Run git and return its stdout as UTF-8 text (bad bytes replaced).

    Raises CalledProcessError on a non-zero exit unless check is False.
    """
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def try_git(*args, cwd=None):
    """git(), but None instead of an exception when git exits non-zero."""
    try:
        return git(*args, cwd=cwd)
    except subprocess.CalledProcessError:
        return None


def take(args, flag):
    """Remove `flag value` from args; return (value, ok)."""
    if flag not in args:
        return None, True
    i = args.index(flag)
    if i + 1 >= len(args):
        return None, False
    value = args[i + 1]
    del args[i:i + 2]
    return value, True
