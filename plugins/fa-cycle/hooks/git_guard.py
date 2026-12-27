"""Run guard for run-plan (K9, K11): a PreToolUse hook on Bash.

Two hooks call it:
  - the run-plan skill's frontmatter, with no argument: guards the main
    session's own Bash calls once run-plan has started there (skill hooks
    don't fire inside subagents)
  - hooks/hooks.json, with --fa-agents: guards Bash calls made inside
    fa-cycle subagents only (agent_type "fa-cycle:..."); every other call,
    in any session, passes untouched (K11)

Reads the hook input (JSON) on stdin. If the Bash command would push, force
or destroy work, or commit on main/master, it prints the reason on stderr and
exits 2, which refuses the call. Otherwise it exits 0 and prints nothing.

Refused:
  - git push (any form)
  - force or destructive git: reset --hard, clean -f, checkout/switch -f,
    branch -D / --force, rebase, filter-branch, update-ref -d, reflog expire,
    stash drop/clear
  - git checkout -- <path> and git restore of the worktree (they discard edits)
  - git commit --amend (a blocked step's stash sits on the last commit)
  - git commit (or merge, cherry-pick, revert, am) while on main or master,
    in the folder the command runs in: the guard follows cd (in a subshell
    only up to its closing parenthesis) and git -C. A cd to something that is
    not an existing folder, such as a variable or "cd -", is ignored
  The same checks run on the inner command of bash -c / sh -c.

It is a guard against slips, not a sandbox: a command built at run time
(eval, a script file, an alias) can still get past it.
"""
import json
import os
import re
import shlex
import subprocess
import sys

PROTECTED = {"main", "master"}
COMMITTING = {"commit", "merge", "cherry-pick", "revert", "am"}
# git options that take a separate value before the subcommand.
VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
SEPARATORS = {"&&", "||", ";", "|", "&", "(", ")", "{", "}", "!", "then", "do", "else"}


def segments(command):
    """Split a shell command into simple commands, as lists of words.

    Each parenthesis is yielded too, as the string "(" or ")", so that the
    caller can see where a subshell starts and ends.
    """
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|(){}")
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:  # unbalanced quotes: fall back to a plain split
        words = command.replace(";", " ; ").replace("&&", " && ").replace("|", " | ").split()
    current = []
    for word in words:
        if word in SEPARATORS or (word and set(word) <= set(";&|(){}")):
            if current:
                yield current
            current = []
            yield from (c for c in word if c in "()")
        else:
            current.append(word)
    if current:
        yield current


def native(path):
    """Return a path from a shell command as this system's Python and git read it."""
    if os.name == "nt":  # Git Bash: /c/code -> C:/code
        path = re.sub(r"^/([A-Za-z])(?:/|$)", lambda m: m.group(1).upper() + ":/", path)
    return os.path.expanduser(path)


def cd_target(words):
    """Return the folder that words cd to, or None if they don't run cd."""
    i = 0
    while i < len(words) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[i])
                              or words[i] in {"command", "builtin"}):
        i += 1
    if words[i:i + 1] != ["cd"]:
        return None
    i += 1
    while i < len(words) and re.match(r"^-.", words[i]):
        i += 1
        if words[i - 1] == "--":
            break
    return native(words[i] if i < len(words) else "~")


def git_call(words):
    """Return (git -C path or None, subcommand, args) if words run git, else None."""
    i = 0
    # Skip env assignments and wrappers: FOO=1 git ..., command git, sudo git.
    while i < len(words) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[i])
                              or words[i] in {"command", "exec", "sudo", "env", "time", "nohup"}):
        i += 1
    if i >= len(words) or not re.search(r"(^|[/\\])git(\.exe)?$", words[i]):
        return None
    i += 1
    path = None
    while i < len(words) and words[i].startswith("-"):
        opt = words[i]
        if opt in VALUE_OPTS and i + 1 < len(words):
            if opt == "-C":
                path = os.path.join(path or "", native(words[i + 1]))
            i += 2
        else:
            i += 1
    if i >= len(words):
        return None
    return path, words[i], words[i + 1:]


def has_flag(args, *flags):
    for a in args:
        if a in flags:
            return True
        # combined short flags such as -fd or -fdx
        for f in flags:
            if len(f) == 2 and f[0] == "-" and re.match(r"^-[A-Za-z]+$", a) and f[1] in a[1:]:
                return True
    return False


def branch(cwd, path):
    try:
        out = subprocess.run(["git", "-C", path or ".", "branch", "--show-current"],
                             cwd=cwd or None, capture_output=True, text=True, timeout=10)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def refusal(sub, args, cwd, path):
    if sub == "push":
        return "git push is refused (K11): the user pushes after reviewing the branch"
    if sub == "reset" and has_flag(args, "--hard", "--merge", "--keep"):
        return "git reset --hard is refused: it throws away work"
    if sub == "clean" and has_flag(args, "-f", "--force"):
        return "git clean -f is refused: delete stray files by name instead"
    if sub in {"checkout", "switch"} and has_flag(args, "-f", "--force", "--discard-changes"):
        return f"git {sub} --force is refused: it throws away work"
    if sub == "checkout" and "--" in args:
        return "git checkout -- <path> is refused: it throws away work"
    if sub == "restore" and (has_flag(args, "--worktree", "-W") or not has_flag(args, "--staged", "-S")):
        return "git restore is refused: it throws away work (git restore --staged is allowed)"
    if sub == "branch" and has_flag(args, "-D", "--force", "-f"):
        return "forced git branch is refused"
    if sub in {"rebase", "filter-branch", "filter-repo"}:
        return f"git {sub} is refused: it rewrites history"
    if sub == "update-ref" and has_flag(args, "-d"):
        return "git update-ref -d is refused"
    if sub == "reflog" and args[:1] == ["expire"]:
        return "git reflog expire is refused"
    if sub == "stash" and args[:1] in (["drop"], ["clear"]):
        return f"git stash {args[0]} is refused: blocked steps keep their stash"
    if sub == "commit" and has_flag(args, "--amend"):
        return "git commit --amend is refused: make a new commit"
    if sub in COMMITTING and branch(cwd, path) in PROTECTED:
        return f"git {sub} on {branch(cwd, path)} is refused (K9): work on the plan's branch"
    return None


def check(command, cwd=None):
    """Return the refusal reason for a Bash command, or None if it may run."""
    folders = [cwd or "."]  # the current folder, one entry per open subshell
    for words in segments(command):
        if words == "(":
            folders.append(folders[-1])
            continue
        if words == ")":
            if len(folders) > 1:
                folders.pop()
            continue
        target = cd_target(words)
        if target is not None:
            folder = os.path.normpath(os.path.join(folders[-1], target))
            if os.path.isdir(folder):
                folders[-1] = folder
            continue
        # bash -c "..." / sh -c "...": check the inner command too.
        if len(words) >= 3 and re.search(r"(^|[/\\])(ba|z)?sh(\.exe)?$", words[0]) and words[1] == "-c":
            reason = check(words[2], folders[-1])
            if reason:
                return reason
            continue
        call = git_call(words)
        if call:
            reason = refusal(call[1], call[2], folders[-1], call[0])
            if reason:
                return reason
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if data.get("tool_name") != "Bash":
        return 0
    if "--fa-agents" in sys.argv[1:] and not str(data.get("agent_type") or "").startswith("fa-cycle:"):
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    reason = check(command, data.get("cwd"))
    if reason:
        print(f"fa-cycle run guard: {reason}. Command: {command}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
