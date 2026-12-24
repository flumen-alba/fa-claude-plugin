"""Test gate for the developer (K4): a SubagentStop hook for fa-cycle:developer.

Reads the hook input (JSON) on stdin. When the developer stops with
`STATUS: DONE` or `STATUS: DONE_WITH_CONCERNS`, it runs the project's verify
check, the same one run-plan runs (`skills/run-plan/verify.py check`: the
project's `.claude/skills/verify` Test and Lint commands, else the Verify:
line of the plan named in the developer's prompt). If that fails it prints
`{"decision": "block", "reason": ...}` so the developer keeps working with
the last 60 lines of output. It lets the stop through when:
  - stop_hook_active is true (it already blocked once; the orchestrator's own
    verify run is the backstop, and blocking again could loop forever)
  - the status is anything else (BLOCKED, NEEDS_CONTEXT, DECISION_NEEDED)
  - no verify commands are found
  - the agent is not fa-cycle:developer (hooks.json matches only it anyway)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "run-plan"))
import verify  # noqa: E402

AGENT = "fa-cycle:developer"
TIMEOUT = 840  # seconds per command; hooks.json gives the hook 900
STATUS = re.compile(r"^STATUS:\s*([A-Z_]+)", re.MULTILINE)
MD_PATH = re.compile(r"""(?:[A-Za-z]:)?[^\s`'"<>|*?]*\.md\b""")
PLAN_MARK = re.compile(r"^(- Verify:|### \[[ ~x!]\] S\d+)", re.MULTILINE)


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


def in_git_dir(path, cwd):
    """True if the path lies in a `.git` directory (run-plan's briefs live there).

    Only the part of the path below cwd is checked, so a repo that itself sits
    under a directory named `.git` still finds its plan.
    """
    try:
        path = os.path.relpath(os.path.realpath(path), os.path.realpath(cwd))
    except ValueError:  # another drive on Windows: check the whole path
        pass
    parts = os.path.normcase(os.path.normpath(path)).replace("\\", "/").split("/")
    return ".git" in parts


def find_plan(prompt, cwd):
    """The first .md path in the prompt that is an fa-cycle plan, or None.

    Files inside a `.git` directory are skipped: the step brief there holds a
    copy of the plan header and step, but it is not the plan.
    """
    for raw in MD_PATH.findall(prompt):
        path = raw if os.path.isabs(raw) else os.path.join(cwd, raw)
        if in_git_dir(path, cwd):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                head = f.read(20000)
        except OSError:
            continue
        if PLAN_MARK.search(head):
            return path
    return None


def decide(data):
    """The hook's stdout JSON as a dict, or None to let the stop through."""
    if data.get("agent_type") != AGENT or data.get("stop_hook_active"):
        return None
    m = STATUS.search(data.get("last_assistant_message") or "")
    if not m or m.group(1) not in {"DONE", "DONE_WITH_CONCERNS"}:
        return None
    cwd = data.get("cwd") or os.getcwd()
    plan = find_plan(first_prompt(data.get("agent_transcript_path") or ""), cwd)
    try:
        code, report = verify.check(verify.repo_root(cwd), plan, TIMEOUT)
    except OSError:
        return None  # can't run the commands; don't trap the agent
    if code != 1:
        return None
    return {"decision": "block", "reason": (
        f"fa-cycle test gate: you reported STATUS: {m.group(1)}, but the verify check fails. "
        f"Fix the failure and report again; if you cannot, report STATUS: BLOCKED with the "
        f"reason. Don't weaken or skip tests.\n{report}")}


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
