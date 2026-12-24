#!/bin/sh
# Runs a Python script with the Python this machine has: macOS and most Linux
# systems have only `python3`, while python.org installs on Windows have only
# `python`. Hooks call it as `sh py.sh [--fail-closed] <script> [args...]`;
# stdin, stdout and the exit code pass through unchanged.
#
# With no Python, it exits 1 (Claude Code shows the error and goes on), or 2
# with --fail-closed (a PreToolUse hook then refuses the tool call), and says
# why on stderr.
miss=1
if [ "${1:-}" = "--fail-closed" ]; then miss=2; shift; fi
case "${OS:-}" in
    Windows_NT) order="python python3" ;;
    *) order="python3 python" ;;
esac
for py in $order; do
    if command -v "$py" >/dev/null 2>&1; then
        exec "$py" "$@"
    fi
done
echo "fa-cycle: found neither python3 nor python on PATH, so $1 did not run; install Python 3.8 or later" >&2
exit "$miss"
