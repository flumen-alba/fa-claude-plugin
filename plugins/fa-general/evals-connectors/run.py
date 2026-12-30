"""Runs the evals in this folder, with stand-in Slack and Grafana servers.

Usage: python3 run.py [any further arguments of `claude plugin eval`]

Mocks only replace servers that the plugin declares, and fa-general must not
declare any: its users bring their own connectors. So this copies the plugin to
a temporary folder, declares the servers in the copy, runs the evals there,
deletes the copy and exits with the exit code of the evals. The results go to
results/<timestamp>/ in this folder, unless `--output-dir` names another one.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.realpath(__file__))
PLUGIN = os.path.dirname(HERE)
SERVERS = ("slack", "grafana")
NOT_COPIED = shutil.ignore_patterns("results", "__pycache__")
STOP_WAIT = 15  # seconds that the evals get to end by themselves
DELETE_TRIES = 10
# On Linux the evals' sandbox lets Bash write nowhere below these, not even in the case's workspace.
READ_ONLY = ("/tmp", "/var/tmp", "/dev/shm", "/run/shm")

# Only the mocks may answer. If a server is started after all, it fails at once.
NEVER_STARTED = {"command": sys.executable,
                 "args": ["-c", "raise SystemExit('this server must never be started')"]}


def grants_bash(extra):
    """Whether the arguments grant Bash, in any form: `Bash`, `Bash(git:*)`, `--allow-tools=Bash`."""
    option = None
    for arg in extra:
        value = arg
        if arg.startswith("--"):
            option, _, value = arg.partition("=")
        if option == "--allow-tools" and any(
                tool.strip().split("(")[0] == "Bash" for tool in value.split(",")):
            return True
    return False


def is_read_only(folder):
    """Whether the evals' sandbox on Linux keeps Bash from writing in this folder."""
    return any(folder == top or folder.startswith(top + "/") for top in READ_ONLY)


def make_copy(folder):
    """Copy the plugin into `folder`, with the servers declared; the path of the copy."""
    copy = os.path.join(folder, os.path.basename(PLUGIN))
    shutil.copytree(PLUGIN, copy, ignore=NOT_COPIED)
    with open(os.path.join(copy, ".mcp.json"), "w", encoding="utf-8") as f:
        json.dump({"mcpServers": {name: NEVER_STARTED for name in SERVERS}}, f, indent=2)
    return copy


def eval_args(copy, extra):
    args = ["plugin", "eval", copy, "--eval-dir", os.path.basename(HERE), "--ablation", "none",
            "--runs", "1", "--trust-plugin", "--no-publish", "--scaffold"]
    if not any(arg.split("=")[0] == "--output-dir" for arg in extra):
        # By default they would go into the copy, and be deleted with it.
        args += ["--output-dir", os.path.join(HERE, "results", time.strftime("%Y-%m-%dT%H-%M-%S"))]
    return args + extra


def run(command):
    """The exit code of the command, which never outlives this function."""
    process = subprocess.Popen(command)
    try:
        return process.wait()
    except BaseException:  # Ctrl+C reaches the evals too; let them end first
        try:
            process.wait(STOP_WAIT)
        except BaseException:
            process.kill()
            process.wait()
        raise


def delete(folder):
    """Delete the folder; False when that fails. Windows may hold a file for a moment."""
    for _ in range(DELETE_TRIES):
        shutil.rmtree(folder, ignore_errors=True)
        if not os.path.exists(folder):
            return True
        time.sleep(0.5)
    print(f"The temporary copy could not be deleted: {folder}", file=sys.stderr)
    return False


def main(extra, claude=None):
    temp = os.path.realpath(tempfile.gettempdir())
    if sys.platform.startswith("linux") and grants_bash(extra) and is_read_only(temp):
        print(f"Not started: the evals' sandbox lets Bash write nothing below {temp}, so a case that\n"
              "needs Bash can't pass. Create another temporary folder once:\n\n"
              '  sudo install -d -o "$(id -un)" /srv/evaltmp\n\n'
              "Then put this in front of the same command: TMPDIR=/srv/evaltmp", file=sys.stderr)
        return 1
    if claude is None:
        path = shutil.which("claude")
        if path is None:
            print("claude is not on PATH", file=sys.stderr)
            return 1
        claude = [path]
    folder = os.path.realpath(tempfile.mkdtemp(prefix="fa-general-evals-"))
    deleted = False
    try:
        code = run(claude + eval_args(make_copy(folder), extra))
    finally:
        deleted = delete(folder)
    return code if deleted else code or 1


def stop(signum, frame):
    sys.exit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)  # so that the copy is deleted then too
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
