"""Test gate for the developer (K4): a SubagentStop hook for fa-cycle:developer.

Reads the hook input (JSON) on stdin. When the developer stops with
`STATUS: DONE` or `STATUS: DONE_WITH_CONCERNS`, it finds the plan named in the
developer's prompt, runs the plan's `Verify:` command from the repo root, and
if it fails prints `{"decision": "block", "reason": ...}` so the developer
keeps working with the last 60 lines of output. It lets the stop through when:
  - stop_hook_active is true (it already blocked once; the orchestrator's own
    verify run is the backstop, and blocking again could loop forever)
  - the status is anything else (BLOCKED, NEEDS_CONTEXT, DECISION_NEEDED)
  - no plan with a `Verify:` line is found in the prompt
  - the agent is not fa-cycle:developer (hooks.json matches only it anyway)
"""
import json
import os
import re
import shutil
import subprocess
import sys

AGENT = "fa-cycle:developer"
TIMEOUT = 840  # seconds; hooks.json gives the hook 900
TAIL = 60
VERIFY = re.compile(r"^- Verify:\s*`([^`]+)`", re.MULTILINE)
STATUS = re.compile(r"^STATUS:\s*([A-Z_]+)", re.MULTILINE)
MD_PATH = re.compile(r"""(?:[A-Za-z]:)?[^\s`'"<>|*?]*\.md\b""")


def first_prompt(transcript):
    """The text of the first user message in a subagent transcript."""
    try:
        with open(transcript, encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if entry.get("type") != "user":
                    continue
                content = (entry.get("message") or {}).get("content")
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
    except OSError:
        pass
    return ""


def find_verify(prompt, cwd):
    """(plan path, verify command) for the first .md path in prompt whose header has Verify:."""
    for raw in MD_PATH.findall(prompt):
        path = raw if os.path.isabs(raw) else os.path.join(cwd, raw)
        try:
            with open(path, encoding="utf-8") as f:
                head = f.read(8000)
        except OSError:
            continue
        m = VERIFY.search(head)
        if m:
            return path, m.group(1).strip()
    return None, None


def repo_root(cwd):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd,
                             capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return cwd


def run_verify(command, root):
    """(passed, output tail). Runs through bash, as run-plan does."""
    bash = shutil.which("bash") or "bash"
    try:
        p = subprocess.run([bash, "-c", command], cwd=root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, f"Verify timed out after {TIMEOUT} s."
    except OSError as e:
        return True, f"Could not run bash ({e}); gate skipped."  # don't trap the agent
    lines = (p.stdout + p.stderr).splitlines()
    return p.returncode == 0, "\n".join(lines[-TAIL:])


def decide(data):
    """The hook's stdout JSON as a dict, or None to let the stop through."""
    if data.get("agent_type") != AGENT or data.get("stop_hook_active"):
        return None
    m = STATUS.search(data.get("last_assistant_message") or "")
    if not m or m.group(1) not in {"DONE", "DONE_WITH_CONCERNS"}:
        return None
    cwd = data.get("cwd") or os.getcwd()
    plan, command = find_verify(first_prompt(data.get("agent_transcript_path") or ""), cwd)
    if not command:
        return None
    passed, tail = run_verify(command, repo_root(cwd))
    if passed:
        return None
    return {"decision": "block", "reason": (
        f"fa-cycle test gate: you reported STATUS: {m.group(1)}, but the plan's Verify command "
        f"`{command}` fails (plan {plan}). Fix the failure and report again; if you cannot, "
        f"report STATUS: BLOCKED with the reason. Don't weaken or skip tests. "
        f"Last {TAIL} lines of output:\n{tail}")}


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    out = decide(data)
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
