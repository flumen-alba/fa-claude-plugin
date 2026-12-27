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
  The same checks run on the inner command of bash -c / sh -c, and on every
  line of a command. Comments and the body of a here-document are text and are
  not checked, except a body that a shell reads directly (bash <<EOF).
  Commands in $(...) and backticks are checked too, also inside double quotes
  and in the body of a here-document whose end word is not quoted.

It is a guard against slips, not a sandbox: a command built at run time
(eval, a script file, an alias), or handed to a shell in a roundabout way
(cat <<EOF | bash, (bash) <<EOF), can still get past it.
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
# Commands that run the command after them.
WRAPPERS = {"command", "exec", "sudo", "env", "time", "nohup"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SHELL = re.compile(r"(^|[/\\])(ba|z)?sh(\.exe)?$")
SEPARATORS = {"&&", "||", ";", "|", "&", "(", ")", "{", "}", "!", "then", "do", "else"}
# The start of a here-document: <<EOF, <<'EOF', <<"EOF", <<-EOF.
HEREDOC = re.compile(r"""<<(-?)[ \t]*((?:\\.|'[^'\n]*'|"[^"\n]*"|[^\s;&|()<>'"\\])+)""")

# A redirection, or else (group 1) a word, in a simple command.
WORD = r"""(?:\\.|'[^']*'|"(?:\\.|[^"\\])*"|[^\s;&|()<>'"\\])+"""
REDIRECTION_OR_WORD = re.compile(
    r"(?:\d+|\{\w+\})?(?:<<<|<<-?|<>|[<>]&|>>|>\||&>>?|[<>])\s*" + WORD + "|(" + WORD + ")", re.S)


def unquote(word):
    return re.sub(r"\\(.)|['\"]", r"\1", word, flags=re.S)


def runs_stdin(command):
    """Tell if the simple command is a shell that runs its standard input as a script."""
    words = [unquote(m.group(1)) for m in REDIRECTION_OR_WORD.finditer(command) if m.group(1)]
    i = 0
    wrapped = False
    while i < len(words) and not SHELL.search(words[i]):
        if words[i] in WRAPPERS:
            wrapped = True
        elif not (words[i] in {"{", "!", "if", "then", "elif", "else", "while", "until", "do"}
                  or ASSIGNMENT.match(words[i])
                  or wrapped and (words[i][:1] == "-" or words[i - 1][:1] == "-")):  # sudo -u me
            return False
        i += 1
    if i == len(words):
        return False
    i += 1
    while i < len(words) and words[i][:1] in ("-", "+"):
        option = words[i]
        i += 1
        if option in {"-", "--"}:
            break
        if option in {"--rcfile", "--init-file"}:
            i += 1
        elif option[:2] != "--":
            if "c" in option:
                return False
            if "s" in option:
                return True
            i += option.count("o") + option.count("O")  # their values, as in -euo pipefail
    return i >= len(words)  # else the next word is a script file


def heredoc_body(text, i, word, tabs):
    """Return the here-document body that starts at i and the position after its end word.

    Without a line that is the end word, return the rest of the text and i: the <<
    may be something else, such as a shift in ((x << 2)), so the lines are still checked.
    """
    end = i
    while end < len(text):
        start, end = end, text.find("\n", end) + 1 or len(text) + 1
        line = text[start:end - 1]
        if (line.lstrip("\t") if tabs else line) == word:
            return text[i:start], end
    return text[i:], i


def heredoc_commands(body, quoted, script):
    """Return the commands that run because of a here-document body, each as from one_line.

    quoted: its end word is quoted, so nothing in it is expanded.
    script: a shell runs the body.
    """
    commands = []
    i = 0
    while not quoted and i < len(body):
        found = expansion(body, i, True)
        if found:
            i = found[0]
            commands += found[1]
        else:
            i += 2 if body[i] == "\\" else 1
    if script:
        commands.append(one_line(body if quoted else re.sub(r"\\([$`\\\n])", unescape, body)))
    return commands


def unescape(match):
    return match.group(1).strip("\n")


def expansion(text, i, quoted):
    """Read the $(...), `...`, ${...} or $'...' at text[i]; quoted: inside "...".

    Return the position after it and the commands in it, each as from one_line,
    or None if there is no expansion at i. Raises ValueError if it is not closed.
    """
    if text[i] == "`":  # ends at the next backtick, whatever the quotes inside
        body = re.compile(r"`((?:[^`\\]|\\.)*)`", re.S).match(text, i)
        if not body:
            raise ValueError("unbalanced")
        escaped = r'\\([`$"\\])' if quoted else r"\\([`$\\])"
        return body.end(), [one_line(re.sub(escaped, r"\1", body.group(1)))]
    if text.startswith("$(", i):
        inner, end = scan(text, i + 2, ")")
        return end, [inner]
    if text.startswith("$'", i) and not quoted:
        body = re.compile(r"\$'(?:[^'\\]|\\.)*'", re.S).match(text, i)
        if not body:
            raise ValueError("unbalanced")
        return body.end(), []
    if not text.startswith("${", i):
        return None
    if text[i + 2:i + 3] in {" ", "\t", "\n", "|"}:  # bash 5.3: ${ command; }
        inner, end = scan(text, i + 3, "}")
        return end, [inner]
    i += 2
    commands = []
    while i < len(text):
        c = text[i]
        if c == "}":
            return i + 1, commands
        found = expansion(text, i, quoted)
        if found:
            i = found[0]
            commands += found[1]
        elif c == '"':
            _, i, more = double_quoted(text, i)
            commands += more
        elif c == "'" and not quoted:  # in "${x:-it's}" it is a plain character
            i = text.index("'", i + 1) + 1
        else:
            i += 2 if c == "\\" else 1
    raise ValueError("unbalanced")


def double_quoted(text, i):
    """Read the "..." at text[i]: return it, the position after it and the commands in it."""
    out = ['"']
    commands = []
    i += 1
    while i < len(text):
        c = text[i]
        found = expansion(text, i, True)
        if found:
            out.append("$_")
            i = found[0]
            commands += found[1]
        elif c == "\\":
            out.append(text[i:i + 2].replace("\\\n", ""))
            i += 2
        else:
            out.append(c)
            i += 1
            if c == '"':
                return "".join(out), i, commands
    raise ValueError("unbalanced")


def scan(text, i, closer=""):
    """Do the work of one_line from text[i] up to closer; return the result and the position after it."""
    out = []
    commands = []  # from expansions in the current simple command
    simple = []  # the text of the current simple command
    heredocs = []  # (<< match, its simple command) of bodies that start on the next line
    # Open "(": whether it starts a word, as a subshell does and a=(1 2) doesn't;
    # the simple command that goes on after its ")", if any; whether it is part of "((".
    brackets = []
    word_start = True  # a # here starts a comment

    def add(token):
        out.append(token)
        simple.append(token)

    def flush():
        out.extend(f" ; ( {c} ) ; " for c in commands)
        commands.clear()

    while i < len(text):
        c = text[i]
        if c == closer and not brackets and (c == ")" or word_start):
            flush()
            return "".join(out), i + 1
        if c in ";&|)\n":
            flush()
            # The & and | of >&, &> and >| don't end the command.
            if not (c in "&|" and simple[-1:] in (["<"], [">"]) or text.startswith("&>", i)):
                simple = []
        found = expansion(text, i, False)
        start = None if text.startswith("<<<", i) else HEREDOC.match(text, i)
        if c == "\\":
            if text[i + 1:i + 2] != "\n":
                add(text[i:i + 2])
                word_start = False
            i += 2
        elif found:
            add("$_")
            i = found[0]
            commands += found[1]
            word_start = False
        elif c == '"':
            word, i, more = double_quoted(text, i)
            add(word)
            commands += more
            word_start = False
        elif c == "'":
            end = text.index("'", i + 1) + 1
            add(text[i:end])
            i = end
            word_start = False
        elif c == "\n":
            out.append(" ; ")
            i += 1
            for match, command in heredocs:
                body, i = heredoc_body(text, i, unquote(match.group(2)), bool(match.group(1)))
                quoted = re.search(r"""[\\'"]""", match.group(2))
                commands += heredoc_commands(body, quoted, runs_stdin("".join(command)))
            flush()
            heredocs = []
            word_start = True
        elif c == "#" and word_start:
            while i < len(text) and text[i] != "\n":
                i += 1
        elif start:
            add(start.group())
            # In "((" it is a shift, or bash may run the body: check the lines as commands.
            if not any(double for _, _, double in brackets):
                heredocs.append((start, simple))
            i = start.end()
            word_start = False
        else:
            token = "<<<" if text.startswith("<<<", i) else c
            double = "((" in text[max(i - 1, 0):i + 2]
            i += len(token)
            if c == "(":
                out.append(c)
                if simple[-1:] in (["<"], [">"]):  # <(command) is a word
                    simple.pop()
                    brackets.append((word_start, simple, double))
                else:
                    brackets.append((word_start, simple if simple[-1:] == ["="] else None, double))
                simple = []
                word_start = True
            elif c == ")" and brackets:
                out.append(c)
                # After a subshell's ")" a # starts a comment, after a=(1)# it doesn't.
                word_start, outer, _ = brackets.pop()
                if outer is not None:
                    simple = outer
                    simple.append("$_")
            else:
                add(token)
                word_start = c in " \t;&|<>"
    if closer or brackets:
        raise ValueError("unbalanced")
    flush()
    return "".join(out), i


def one_line(command):
    """Return command as one line that shlex splits the way a shell does.

    - An unquoted line break becomes " ; ", and continued lines are joined.
    - Comments and here-document bodies are left out.
    - $(...), `...` and ${...} become $_, also inside double quotes. The commands
      in them follow the simple command they are in, as subshells.
    Raises ValueError if a quote or bracket is not closed.
    """
    return scan(command, 0)[0]


def segments(command):
    """Split a shell command into simple commands, as lists of words.

    Each parenthesis is yielded too, as the string "(" or ")", so that the
    caller can see where a subshell starts and ends.
    """
    command = command.replace("\r\n", "\n")
    try:
        lexer = shlex.shlex(one_line(command), posix=True, punctuation_chars=";&|(){}")
        lexer.whitespace_split = True
        lexer.commenters = ""
        words = list(lexer)
    except (ValueError, RecursionError):  # unbalanced quotes or brackets: fall back to a plain split
        command = command.replace("\\\n", "").replace("\n", " ; ").replace("`", " ; ")
        for separator in (";", "&&", "|", "(", ")"):
            command = command.replace(separator, f" {separator} ")
        words = command.split()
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
    while i < len(words) and (ASSIGNMENT.match(words[i]) or words[i] in {"command", "builtin"}):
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
    while i < len(words) and (ASSIGNMENT.match(words[i]) or words[i] in WRAPPERS):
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
    if "\\\r\n" in command:  # bash may read it as a continued line or as a line end: check both
        return (check(command.replace("\\\r\n", "\\\n"), cwd)
                or check(command.replace("\\\r\n", "\n"), cwd))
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
        if len(words) >= 3 and SHELL.search(words[0]) and words[1] == "-c":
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
