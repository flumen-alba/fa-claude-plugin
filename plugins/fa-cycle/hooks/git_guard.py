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
    in the folder the command runs in: the guard follows cd (in a subshell, a
    pipeline or a background job only up to its end) and git -C. After
    "x || cd <folder>" and after a line "x && cd <folder>" the cd may have been
    skipped, so both folders count, but not where the cd must have run: in
    "x && cd <folder> && y", or after "x && cd <folder> || exit". In an if or a
    loop a cd is taken to have run. A cd
    to something that is not an existing folder, such as a variable or "cd -",
    is ignored, and so is a network path (//host/share) in cd or git -C on Windows
  The same checks run on the inner command of bash -c / sh -c, also after
  wrappers, assignments and other options (sudo bash -lc), and on every line
  of a command, also after if, while and the like. Comments and the body of a
  here-document are text and are not checked, except a body that a shell reads
  directly (bash <<EOF).
  Commands in $(...), <(...) and backticks are checked too, the first and last
  also inside double quotes and in the body of a here-document whose end word is
  not quoted.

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
GIT = re.compile(r"(^|[/\\])git(\.exe)?$")
SHELL = re.compile(r"(^|[/\\])(ba|z)?sh(\.exe)?$")
KEYWORDS = {"!", "then", "do", "else"}  # a command starts after them
BODY = {"then", "do"}  # they start what runs if the condition before them succeeded
CONDITIONS = {"if", "elif", "while", "until"}  # the same, but only as the first word
# The start of a simple command that opens or ends a case, if group 1 or 2 matched.
CASE = re.compile(r"[\s;&|]*(?:(?:if|then|elif|else|while|until|do|time|!|\{)\s+)*(?:(case)\s|(esac)(?!\S))")
# Put around the commands of an expansion or a here-document. They are a subshell too, but
# a stray ")" in them, as after a case pattern, must not close a subshell around them.
INNER, INNER_END = "\1", "\2"
PUNCTUATION = ";&|(){}" + INNER + INNER_END
OPERATOR = re.compile(rf"&&|\|\||\|&|[{PUNCTUATION}]")
JOINING = {"&&", "||", "|", "|&"}  # the command goes on after them, also on the next line
# What starts a group of commands: what ends it.
GROUPS = {INNER: INNER_END, "(": ")", "{": "}", "if": "fi", "case": "esac",
          "for": "done", "select": "done", "while": "done", "until": "done"}
# Put before a quoted part of a word, so that ")" is not taken for a parenthesis.
QUOTED = "\0"
# Put before the target of a redirection, so that it is not taken for an argument.
TARGET = "\3"
MARKS = QUOTED + INNER + INNER_END + TARGET
# The start of a here-document: <<EOF, <<'EOF', <<"EOF", <<-EOF.
HEREDOC = re.compile(r"""<<(-?)[ \t]*((?:\\.|'[^'\n]*'|"[^"\n]*"|[^\s;&|()<>'"\\])+)""")

# The start of a redirection up to its target; <( and >( are words instead.
REDIRECTION = re.compile(r"(&>>?|<<<|<>|[<>]&|>>|>\||[<>](?!\())(?:[ \t]|\\\n)*")
# A redirection, or else (group 1) a word, in a simple command.
WORD = r"""(?:\\.|'[^']*'|"(?:\\.|[^"\\])*"|[^\s;&|()<>'"\\])+"""
REDIRECTION_OR_WORD = re.compile(
    r"(?:\d+|\{\w+\})?(?:<<<|<<-?|<>|[<>]&|>>|>\||&>>?|[<>])\s*" + WORD + "|(" + WORD + ")", re.S)


def unquote(word):
    return re.sub(r"\\(.)|['\"]", r"\1", word, flags=re.S)


def after_command(words, name):
    """Return the position after the command that words run if it matches name, else None.

    Skips what may come before a command: keywords, assignments, wrappers and their options.
    """
    wrapped = False
    for i, word in enumerate(words):
        if name.search(word):
            return i + 1
        if word in WRAPPERS:
            wrapped = True
        elif not (word == "{" or word in KEYWORDS or word in CONDITIONS or ASSIGNMENT.match(word)
                  or wrapped and (word[:1] == "-" or words[i - 1][:1] == "-")):  # sudo -u me
            return None
    return None


def shell_call(words):
    """Return (option letters, words after the options) if words run a shell, else None."""
    i = after_command(words, SHELL)
    if i is None:
        return None
    letters = ""
    while i < len(words) and words[i][:1] in ("-", "+"):
        option = words[i]
        i += 1
        if option in {"-", "--"}:
            break
        if option in {"--rcfile", "--init-file"}:
            i += 1
        elif option[:2] != "--":
            letters += option[1:]
            i += option.count("o") + option.count("O")  # their values, as in -euo pipefail
    return letters, words[i:]


def runs_stdin(command):
    """Tell if the simple command is a shell that runs its standard input as a script."""
    call = shell_call([unquote(m.group(1)) for m in REDIRECTION_OR_WORD.finditer(command) if m.group(1)])
    if not call or "c" in call[0]:
        return False
    return "s" in call[0] or not call[1]  # else the next word is a script file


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
    """Read the $(...), <(...), >(...), `...`, ${...} or $'...' at text[i]; quoted: inside "...".

    Return the position after it and the commands in it, each as from one_line,
    or None if there is no expansion at i. Raises ValueError if it is not closed.
    """
    if text[i] == "`":  # ends at the next backtick, whatever the quotes inside
        body = re.compile(r"`((?:[^`\\]|\\.)*)`", re.S).match(text, i)
        if not body:
            raise ValueError("unbalanced")
        escaped = r'\\([`$"\\])' if quoted else r"\\([`$\\])"
        return body.end(), [one_line(re.sub(escaped, r"\1", body.group(1)))]
    if text.startswith("$(", i) or text.startswith(("<(", ">("), i) and not quoted:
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
        elif c == "\\":  # shlex removes it before " and \\ only
            out.append(re.sub(r"\\([$`\n])", unescape, text[i:i + 2]))
            i += 2
        else:
            out.append(c)
            i += 1
            if c == '"':
                return "".join(out), i, commands
    raise ValueError("unbalanced")


def subshell(commands):
    return f" {INNER} {commands} {INNER_END} "


def drop_descriptor(out):
    """Remove the 2 of 2> or the {fd} of {fd}> from the end of out, a list of tokens."""
    i = len(out)
    while i and re.fullmatch(r"[\w{}]", out[i - 1]):
        i -= 1
    before = out[i - 1] if i else " "
    if re.fullmatch(r"\d+|\{\w+\}", "".join(out[i:])) and before[:1] != QUOTED and before[-1:] in " \t;&|()":
        del out[i:]


def scan(text, i, closer=""):
    """Do the work of one_line from text[i] up to closer; return the result and the position after it."""
    out = []
    commands = []  # from expansions in the current simple command
    simple = []  # the text of the current simple command
    # Of each here-document whose body starts on the next line: the << match, its simple
    # command, the number of open brackets, where in out its commands go, once known,
    # and whether it is in "((".
    heredocs = []
    # Open "(": whether it starts a word, as a subshell does and a=(1 2) doesn't;
    # the simple command that goes on after its ")", if any; whether it is part of "((".
    brackets = []
    # Of each open case: the number of open brackets, and whether a pattern comes next.
    cases = []
    word_start = True  # a # here starts a comment

    def add(token, mark=""):
        out.append(mark + token)
        simple.append(token)

    def flush():
        """End the simple command: its expansions follow it, then its here-documents."""
        out.extend(map(subshell, commands))
        commands.clear()
        for heredoc in heredocs:
            if heredoc[3] is None and heredoc[2] == len(brackets):
                heredoc[3] = len(out)
                out.append("")

    def add_script(heredoc, start):
        """Add the commands of a body that a shell runs, whose lines are also read as commands."""
        match, command, _, place, _ = heredoc
        if start and runs_stdin("".join(command)):
            body, _ = heredoc_body(text, start, unquote(match.group(2)), bool(match.group(1)))
            found = heredoc_commands(body, re.search(r"""[\\'"]""", match.group(2)), True)
            out[len(out) - 1 if place is None else place] += "".join(map(subshell, found))

    while i < len(text):
        c = text[i]
        if c in ";&|()\n":
            case = CASE.match("".join(simple) + " ")
            if case and case.group(1):
                cases.append([len(brackets), True])
                simple = []
            elif case and cases and cases[-1][0] == len(brackets):
                cases.pop()
        in_case = cases and cases[-1][0] == len(brackets)
        if in_case and c in ";&" and out[-1:] == [";"]:  # ;; or ;&
            cases[-1][1] = True
        pattern_end = in_case and cases[-1][1] and c == ")"
        if c == closer and not brackets and not pattern_end and (c == ")" or word_start):
            flush()
            # bash 5 reads the body from the next line on, bash 3 runs those lines.
            for heredoc in heredocs:
                add_script(heredoc, text.find("\n", i) + 1)
            return "".join(out), i + 1
        redirection = REDIRECTION.match(text, i)
        if c == "&" and out[-1:] in (["&"], ["|"]):  # && or |& and then >
            redirection = None
        if c in ";&|)\n" and not redirection:  # the & of &> doesn't end the command
            flush()
            simple = []
        found = expansion(text, i, False)
        start = None if text.startswith("<<<", i) else HEREDOC.match(text, i)
        if c == "\\":
            if text[i + 1:i + 2] != "\n":
                add(text[i:i + 2], QUOTED)
                word_start = False
            i += 2
        elif found:
            add("$_")
            i = found[0]
            commands += found[1]
            word_start = False
        elif c == '"':
            word, i, more = double_quoted(text, i)
            add(word, QUOTED)
            commands += more
            word_start = False
        elif c == "'":
            end = text.index("'", i + 1) + 1
            add(text[i:end], QUOTED)
            i = end
            word_start = False
        elif c == "\n":
            out.append(" ; ")
            i += 1
            for heredoc in heredocs:
                match, command, _, place, double = heredoc
                if double:
                    add_script(heredoc, i)
                    continue
                body, i = heredoc_body(text, i, unquote(match.group(2)), bool(match.group(1)))
                quoted = re.search(r"""[\\'"]""", match.group(2))
                found = heredoc_commands(body, quoted, runs_stdin("".join(command)))
                out[len(out) - 1 if place is None else place] += "".join(map(subshell, found))
            heredocs.clear()
            word_start = True
        elif c == "#" and word_start:
            while i < len(text) and text[i] != "\n":
                i += 1
        elif start:
            drop_descriptor(out)
            out.append(f" {TARGET} ")
            simple.append(start.group())
            # In "((" it is a shift, or bash may run the body: check the lines as commands.
            double = any(double for _, _, double in brackets)
            heredocs.append([start, simple, len(brackets), None, double])
            i = start.end()
            word_start = False
        elif redirection:
            if c != "&":
                drop_descriptor(out)
            out.append(" " + TARGET)
            simple.append(redirection.group(1) + " ")
            i = redirection.end()
            word_start = True
        else:
            double = "((" in text[max(i - 1, 0):i + 2]
            i += 1
            if c == "(":
                out.append(c)
                brackets.append((word_start, simple if simple[-1:] == ["="] else None, double))
                simple = []
                word_start = True
            elif pattern_end:
                out.append(c)
                cases[-1][1] = False
                word_start = True
            elif c == ")" and brackets:
                out.append(c)
                # After a subshell's ")" a # starts a comment, after a=(1)# it doesn't.
                word_start, outer, _ = brackets.pop()
                if cases and cases[-1] == [len(brackets), True]:  # the pattern was (a)
                    cases[-1][1] = False
                if outer is not None:
                    simple = outer
                    simple.append("$_")
            else:
                add(c)
                word_start = c in " \t;&|<>"
    if closer or brackets:
        raise ValueError("unbalanced")
    flush()
    return "".join(out), i


def one_line(command):
    """Return command as one line that shlex splits the way a shell does.

    - An unquoted line break becomes " ; ", and continued lines are joined.
    - Comments and here-document bodies are left out.
    - $(...), <(...), `...` and ${...} become $_, also inside double quotes. The commands
      in them, and those a here-document runs, follow their simple command, each
      between INNER and INNER_END.
    - The quoted parts of a word start with QUOTED.
    - A redirection becomes a word of its own that starts with TARGET.
    Raises ValueError if a quote or bracket is not closed.
    """
    return scan(command, 0)[0]


def segments(command):
    """Split a shell command into simple commands, as lists of words.

    Each operator, parenthesis, brace, then and do between them is yielded too, as
    a string, so that the caller can see where a subshell or a pipeline ends.
    Redirections are left out; a command that has nothing else is an empty list.
    """
    command = re.sub(f"[{MARKS}]", "", command.replace("\r\n", "\n"))
    try:
        lexer = shlex.shlex(one_line(command), posix=True, punctuation_chars=PUNCTUATION)
        lexer.whitespace_split = True
        lexer.commenters = ""
        words = list(lexer)
    except (ValueError, RecursionError):  # unbalanced quotes or brackets: fall back to a plain split
        command = command.replace("\\\n", "").replace("\n", " ; ").replace("`", " ; ")
        words = re.sub(r"(;|&&|\|\|?|[()]|&?[<>]+)", r" \1 ", command).split()
    current = []
    redirected = False
    for word in words:
        if word in KEYWORDS or (word and set(word) <= set(PUNCTUATION)):
            if current or redirected:
                yield current
            current = []
            redirected = False
            yield from [word] if word in BODY else OPERATOR.findall(word)
        elif word[:1] == TARGET:
            redirected = True
        else:
            current.append(word.replace(QUOTED, ""))
    if current:
        yield current


def unique(folders):
    return tuple(dict.fromkeys(folders))


class Group:
    """Commands that belong together, as in (...) or if ... fi, and the folders they may be in."""

    def __init__(self, closer, folders):
        self.closer = closer
        self.folders = folders
        self.pipeline = folders  # the folders at the start of the current pipeline
        self.list = folders  # the same for the current list: pipelines joined by && and ||
        self.skipped = ()  # after ||: the folders if the pipeline after it doesn't run
        self.failed = ()  # after &&: the folders if a pipeline before it failed
        self.succeeded = folders  # the folders if the last list succeeded
        self.exited = False  # an exit or return ran in the current pipeline, or earlier in { }
        self.piped = False
        self.last = ""  # the last operator, if nothing follows it yet

    def separate(self, operator):
        """Go past an operator: a cd in a pipeline or background job ends with it."""
        if operator == ";" and self.last in JOINING:  # a line break after it
            return
        self.last = operator
        self.piped = self.piped or operator in {"|", "|&"}
        if self.piped:
            self.folders = self.pipeline
        if operator in {"|", "|&"}:
            return
        exited = self.exited and not self.piped and operator != "&"
        if exited and (self.skipped or self.failed):  # what follows runs only if the exit didn't
            self.folders = self.skipped or self.failed
        else:
            self.folders = unique(self.folders + self.skipped)
        self.exited = exited and self.closer == "}" and not (self.skipped or self.failed)
        self.skipped = self.folders if operator == "||" else ()
        self.succeeded = self.folders
        if operator == "&&":
            self.failed = unique(self.failed + self.folders)
        else:
            self.folders = unique(self.folders + self.failed)
            self.failed = ()
        if operator == "&":
            self.folders = self.succeeded = self.list
        self.pipeline = self.folders
        self.piped = False
        if operator in {";", "&"}:
            self.list = self.folders

    def enter_body(self):
        """Start the commands after then or do: the condition before them succeeded."""
        self.folders = self.pipeline = self.list = self.succeeded


def close(groups, closer):
    """Leave the group that closer ends, if it is open; unless it is a subshell, its folders stay."""
    if closer in {")", INNER_END}:
        for i in range(len(groups) - 1, 0, -1):
            if groups[i].closer == closer:
                del groups[i:]
                return
            if groups[i].closer == INNER_END:
                return
    elif groups[-1].closer == closer:
        inner = groups.pop()
        inner.separate(";")
        groups[-1].folders = groups[-1].succeeded = inner.folders
        groups[-1].exited = inner.exited


def native(path):
    """Return a path from a shell command as this system's Python and git read it."""
    if os.name == "nt":  # Git Bash: /c/code -> C:/code
        path = re.sub(r"^/([A-Za-z])(?:/|$)", lambda m: m.group(1).upper() + ":/", path)
    return os.path.expanduser(path)


def is_network(path):
    """Tell if path is on another host: looking there can hang, or send it the user's login."""
    return os.name == "nt" and re.match(r"[/\\]{2}", path) is not None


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
    i = after_command(words, GIT)
    if i is None:
        return None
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
    if path and is_network(path):  # unknown, as for cd
        path = None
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
    groups = [Group("", (cwd or ".",))]  # the open groups, innermost last
    for words in segments(command):
        group = groups[-1]
        if words == ")" and group.closer == "esac":  # after a pattern
            group.separate(";")
            continue
        if isinstance(words, str) and words not in GROUPS:
            if words in BODY:
                if group.closer in {"fi", "done"}:
                    group.enter_body()
            elif words in GROUPS.values():
                close(groups, words)
            else:
                group.separate(words)
            continue
        group.last = ""
        first = words[0] if words else ""
        if isinstance(words, list) and first in ("(", ")", "{", "}"):  # quoted: a command of that name
            continue
        if first in GROUPS.values():
            close(groups, first)
        while first in GROUPS or first in CONDITIONS:
            if first in GROUPS:
                group = Group(GROUPS[first], group.folders)
                groups.append(group)
            if first not in CONDITIONS:
                break
            words = words[1:]
            first = words[0] if words else ""
        if isinstance(words, str):
            continue
        group.exited = group.exited or first in {"exit", "return"}
        target = cd_target(words)
        if target is not None:
            if not is_network(target):
                moves = [(f, os.path.normpath(os.path.join(f, target))) for f in group.folders]
                group.folders = unique(new if os.path.isdir(new) else old for old, new in moves)
            continue
        # bash -c "..." / sh -c "...": check the inner command too.
        shell = shell_call(words)
        if shell and "c" in shell[0]:
            reasons = (check(shell[1][0], folder) for folder in group.folders if shell[1])
        else:
            call = git_call(words)
            reasons = (refusal(call[1], call[2], folder, call[0]) for folder in group.folders if call)
        reason = next(filter(None, reasons), None)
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
