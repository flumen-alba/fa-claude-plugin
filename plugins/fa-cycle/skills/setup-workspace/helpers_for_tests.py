"""Helpers for the tests of this folder. The name doesn't start with test_, so that
unittest doesn't load it as a test.
"""
import contextlib
import io
import os
import subprocess


def git(cwd, *args):
    """The output, without white space around it; the call must succeed."""
    return subprocess.run(["git", *args], cwd=cwd, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).stdout.decode("utf-8").strip()


def write(*parts, text="x\n"):
    with open(os.path.join(*parts), "w", encoding="utf-8") as f:
        f.write(text)


def snapshot(folder):
    """{path: (size, modification time)} of all files and folders."""
    found = {}
    for parent, folders, files in os.walk(folder):
        for name in folders + files:
            path = os.path.join(parent, name)
            info = os.lstat(path)
            found[path] = (info.st_size, info.st_mtime_ns)
    return found


def run_captured(main, argv):
    """Calls main(argv); (exit code, output lines, error output)"""
    out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as e:
            code = e.code
    return code, out.buffer.getvalue().decode("utf-8").splitlines(), err.getvalue()
