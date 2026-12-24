"""Path helpers that give one answer for every name of the same file.

A file can have more than one name: on macOS /var is a symlink to
/private/var (and git reports the real path), and on Windows a folder can have
an 8.3 short name (IGORSO~1) as well as its long one. Comparing names as text
then misses the plan file. realpath resolves both.
"""
import os


def key(path):
    """A key that is equal for two names of the same file (case folded on Windows)."""
    return os.path.normcase(os.path.realpath(path))


def rel(path, start=os.curdir):
    """path relative to start (the current directory), with / separators, as git expects."""
    return os.path.relpath(os.path.realpath(path), os.path.realpath(start)).replace(os.sep, "/")
