"""Tests for git_guard.py. Run: python3 -m unittest discover -s plugins/fa-cycle/hooks"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import git_guard  # noqa: E402


def make_repo(branch):
    d = tempfile.mkdtemp(prefix="fa-guard-")
    subprocess.run(["git", "init", "-q", "-b", branch, d], check=True)
    return d


class Refused(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    def assertRefused(self, command, repo=None):
        self.assertIsNotNone(git_guard.check(command, repo or self.repo), command)

    def test_push_forms(self):
        for c in ["git push", "git push origin feat/x", "git push --force", "git push -f origin HEAD",
                  "git -C . push", "GIT_TRACE=1 git push", "git status && git push",
                  "echo hi; git push", "bash -c 'git push origin x'", "/usr/bin/git push",
                  "git.exe push", "git -c core.x=1 push"]:
            self.assertRefused(c)

    def test_destructive(self):
        for c in ["git reset --hard", "git reset --hard HEAD~1", "git clean -fd", "git clean -f",
                  "git checkout -f main", "git checkout -- src/a.py", "git checkout HEAD -- .",
                  "git switch --discard-changes x", "git restore src/a.py",
                  "git restore --staged --worktree a", "git branch -D old", "git rebase main",
                  "git stash drop", "git stash clear", "git commit --amend -m x",
                  "git update-ref -d refs/heads/x", "git reflog expire --all"]:
            self.assertRefused(c)

    def test_commit_on_main(self):
        main = make_repo("main")
        self.assertRefused("git commit -m x", main)
        self.assertRefused("git merge feat/x", main)
        self.assertRefused(f'git -C "{main}" commit -m x', self.repo)


class Allowed(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    def assertAllowed(self, command):
        self.assertIsNone(git_guard.check(command, self.repo), command)

    def test_run_plan_commands(self):
        for c in ["git status --porcelain", "git branch --show-current", "git add -N .",
                  "git diff -- . ':!plan.md'", "git add -A", 'git commit -m "feat(x): y (S1)"',
                  'git commit -m "chore(plan): block S2" -- plan.md plan.decisions.md',
                  'git stash push -u -m "fa-cycle: blocked S2"', "git switch -c feat/y",
                  "git checkout -b feat/y", "git restore --staged a.py", "git log --oneline -5",
                  'idx="$(git rev-parse --git-path fa-review-index)"; GIT_INDEX_FILE="$idx" git read-tree --empty '
                  '&& GIT_INDEX_FILE="$idx" git add -A && GIT_INDEX_FILE="$idx" git write-tree',
                  "python -m pytest -q", "echo 'git push is not run here'", "grep -r 'git push' docs",
                  "git branch -d merged", "git stash list"]:
            self.assertAllowed(c)


class FollowsCd(unittest.TestCase):
    def setUp(self):
        self.feature = make_repo("feat/x")
        self.main = make_repo("main")
        self.parent, self.name = os.path.split(self.main)

    def assertRefused(self, command, cwd=None):
        self.assertIsNotNone(git_guard.check(command, cwd or self.feature), command)

    def assertAllowed(self, command, cwd=None):
        self.assertIsNone(git_guard.check(command, cwd or self.feature), command)

    def test_cd_to_main(self):
        for c in [f'cd "{self.main}" && git commit -m x', f"cd ../{self.name} && git commit -m x",
                  f'cd "{self.main}"; git merge y', f'cd -P -- "{self.main}" && git commit -m x',
                  f"cd .. && cd {self.name} && git commit -m x",
                  f"command cd ../{self.name} && git commit -m x",
                  f"{{ cd ../{self.name}; }}; git commit -m x"]:
            self.assertRefused(c)

    def test_cd_to_feature_repo(self):
        self.assertAllowed(f'cd "{self.feature}" && git commit -m x', self.main)

    def test_unknown_folder_is_ignored(self):
        for c in ["cd missing; git commit -m x", 'cd "$X"; git commit -m x', "cd -; git commit -m x",
                  "cd $(pwd); git commit -m x"]:
            self.assertRefused(c, self.main)
            self.assertAllowed(c)

    def test_subshell(self):
        self.assertAllowed(f"(cd ../{self.name} && git status); git commit -m x")
        self.assertAllowed(f"(cd ../{self.name}); (git commit -m x)")
        self.assertAllowed(f"((cd ../{self.name}))&&git commit -m x")
        self.assertRefused(f"(cd ../{self.name} && (git status); git commit -m x)")
        self.assertRefused(f"(git status); cd ../{self.name}; git commit -m x")

    def test_inner_shell(self):
        self.assertRefused(f"bash -c 'cd \"{self.main}\" && git commit -m x'")
        self.assertRefused(f"cd ../{self.name} && bash -c 'git commit -m x'")
        self.assertAllowed(f"bash -c 'cd ../{self.name}'; git commit -m x")

    def test_git_c_options(self):
        self.assertRefused(f'git -C "{self.parent}" -C {self.name} commit -m x')
        self.assertRefused(f"cd .. && git -C {self.name} commit -m x")
        self.assertAllowed(f'git -C "{self.main}" -C "{self.feature}" commit -m x', self.main)

    def test_home(self):
        with mock.patch.dict(os.environ, {"HOME": self.main, "USERPROFILE": self.main}):
            for c in ["cd && git commit -m x", "cd ~ && git commit -m x", "git -C ~ commit -m x"]:
                self.assertRefused(c)

    def test_without_cwd(self):
        self.assertIsNotNone(git_guard.check(f'cd "{self.main}" && git commit -m x'))

    @unittest.skipUnless(os.name == "nt", "Git Bash paths exist only on Windows")
    def test_git_bash_paths(self):
        drive, rest = os.path.splitdrive(self.main)
        path = f"/{drive[0].lower()}" + rest.replace("\\", "/")
        self.assertRefused(f'cd "{path}" && git commit -m x')
        self.assertRefused(f'git -C "{path}" commit -m x')


class SeveralLines(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    def assertRefused(self, *commands):
        for c in commands:
            self.assertIsNotNone(git_guard.check(c, self.repo), c)

    def assertAllowed(self, *commands):
        for c in commands:
            self.assertIsNone(git_guard.check(c, self.repo), c)

    def test_line_break_separates_commands(self):
        self.assertRefused("git status\ngit push", "git status\r\ngit push", "echo hi\ngit reset --hard",
                           "git status &&\ngit push", "bash -c 'git status\ngit push'")

    def test_cd_on_its_own_line(self):
        main = os.path.basename(make_repo("main"))
        self.assertRefused(f"cd ../{main}\ngit commit -m x")
        self.assertAllowed(f"(\ncd ../{main}\ngit status\n)\ngit commit -m x")

    def test_continued_line(self):
        self.assertRefused("git commit \\\n--amend -m x", "git commit \\\r\n--amend -m x", "git \\\n  push")
        self.assertAllowed("echo \\\ngit push")

    def test_quoted_line_break(self):
        self.assertAllowed('git commit -m "one\ngit push"', "git commit -m 'one\ngit push'",
                           'git commit -m "a \\"b\\"\ngit push"')
        self.assertRefused('git commit -m "one\ntwo"\ngit push')

    def test_heredoc_body_is_text(self):
        for start in ["<<EOF", "<<'EOF'", '<<"EOF"', "<<\\EOF", "<< EOF", "<<-EOF"]:
            self.assertAllowed(f"cat {start}\ngit push\nEOF", f"cat {start}\r\ngit push\r\nEOF\r\n",
                               f"cat {start}\ndon't\ngit push\nEOF\ngit status")
            self.assertRefused(f"cat {start}\ntext\nEOF\ngit push", f"cat {start}\ndon't\nEOF\ngit push",
                               f"cat {start} && git push\ntext\nEOF")

    def test_heredoc_end_word(self):
        self.assertAllowed("cat <<-EOF\n\tgit push\n\tEOF", "cat <<EOF\n EOF\ngit push\nEOF",
                           "cat <<A <<B\ngit push\nA\ngit push\nB")
        self.assertRefused("cat <<-EOF\n\ttext\n\tEOF\ngit push", "cat <<A <<B\nA\nB\ngit push")

    def test_not_a_heredoc(self):
        self.assertRefused("cat <<< x\ngit push\nx", 'echo "<<EOF"\ngit push\nEOF', "echo '<<EOF'\ngit push\nEOF",
                           "echo \\<<EOF\ngit push", "echo $((1 << 2))\ngit push", "git status # <<EOF\ngit push\nEOF")

    def test_comments(self):
        self.assertRefused("# don't\ngit push # don't", "echo a#b; git push", "echo \\ #; git push",
                           "echo '' '#'; git push")
        self.assertAllowed("# git push\ngit status", "git status # then; git push")

    def test_hash_is_not_a_comment(self):
        self.assertRefused('git commit -m "$(printf "fix #12")" && git push',
                           'git commit -m "`printf "fix #12"`" && git push',
                           'git commit -m "$(printf "$(printf "fix #12")")" && git push',
                           'echo "${x:-"a #b"}" && git push', "echo ${x/ #/}; git push",
                           "echo $(echo a)#b && git push",
                           "echo `echo a # b` && git push", 'echo "$( (echo a) ; echo "b #c")" && git push')
        self.assertRefused("echo $(echo a # b)\ngit push", 'echo "$(echo a) #b" && git push')

    def test_parenthesis_in_expansion(self):
        main = os.path.basename(make_repo("main"))
        self.assertRefused("echo ${x%%(*}; (git push)", 'echo "${x%%(*}"; (git push)',
                           f"v=${{x%%(*}}; (cd ../{main} && git commit -m x)", "echo ${x#*)}; (git push)")

    def test_commands_in_expansions(self):
        main = os.path.basename(make_repo("main"))
        self.assertRefused('echo "$(git push)"', "echo $(git push)", "echo `git push`", 'echo "`git push`"',
                           'echo "${x:-$(git push)}"', 'echo "$(echo # "\ngit push\n)"',
                           "git -C $(pwd) push", "echo ${ git push; }", 'echo "${| git push; }"',
                           f'cd ../{main} && echo "$(git commit -m x)" && cd missing')
        self.assertAllowed('x="$(git rev-parse HEAD)"', "echo '$(git push)' '`git push`'", "echo \\`git push\\`",
                           'echo "\\$(git push)"', f'x="$(cd ../{main} && pwd)"; git commit -m x')

    def test_nested_quotes(self):
        self.assertRefused('echo "${x:-"it\'s"}" \'a\' && git push', "echo $'it\\'s' '; ' && git push",
                           "echo `echo a # don't` && git push")

    def test_comment_after_parenthesis(self):
        self.assertRefused("(echo a)# don't\ngit push # don't", "a=(1)#b; git push")
        self.assertAllowed("(echo a)# b; git push")

    def test_quotes_in_expansions(self):
        self.assertRefused('echo "${x:-it\'s}"\ngit push', 'echo "$(echo "a\nb")"\ngit push',
                           "echo '$('\ngit push", "echo '`${'\ngit push", "echo \\$\\(\ngit push")
        self.assertAllowed('git commit -m "$(printf "one\ngit push")"')

    def test_commit_message_from_heredoc(self):
        for body in ["don't\ngit push", '5" wide\ngit push', 'say "one\ngit push" x']:
            c = f"git commit -m \"$(cat <<'EOF'\n{body}\nEOF\n)\""
            self.assertAllowed(c)
            self.assertRefused(c + "\ngit push", c + " && git push")

    def test_heredoc_read_by_a_shell(self):
        for shell in ["bash", "sh", "/bin/zsh -s", "cd . && bash -e", "sudo bash", "FOO=1 env bash",
                      "{ bash", "if true; then bash", "bash -s arg", "bash -e -s a b",
                      "bash -euo pipefail", "bash -o pipefail", "bash +O extglob -e", "bash --norc -eo pipefail --",
                      "bash --rcfile x", "bash 2>&1", "bash >log", "bash &>log", "bash > 'a b' 2>/dev/null",
                      "bash -o pipefail 2>&1 -e", "bash > >(tee log)", ">log bash", "sudo -u me bash", "bash <<A"]:
            self.assertRefused(f"{shell} <<'EOF'\ngit push\nEOF")
        self.assertAllowed("echo bash <<EOF\ngit push\nEOF", "bash x.sh <<EOF\ngit push\nEOF", "cat x.sh <<EOF\ngit push\nEOF",
                           "bash <<EOF\ngit status\nEOF", "bash -euo pipefail x.sh <<EOF\ngit push\nEOF",
                           "bash 2>&1 x.sh <<EOF\ngit push\nEOF", "bash -c 'cat' <<EOF\ngit push\nEOF",
                           "echo a 2>&1 bash <<EOF\ngit push\nEOF", "bash <<EOF x.sh\ngit push\nEOF")

    def test_script_in_heredoc_among_other_commands(self):
        main = os.path.basename(make_repo("main"))
        self.assertRefused("bash <<A; cat <<B\ngit push\nA\ntext\nB", "<<EOF bash\ngit push\nEOF",
                           "cat <<A; bash <<B\nA\ngit push\nB", "bash <<EOF\necho \\`git push\\`\nEOF",
                           f"bash <<EOF\ncd ../{main}\ngit commit -m x\nEOF")
        self.assertAllowed("cat <<A; bash <<B\ngit push\nA\ntext\nB",
                           f"bash <<EOF\ncd ../{main}\nEOF\ngit commit -m x")

    def test_heredoc_in_double_parenthesis(self):
        self.assertRefused("((cat <<'EOF'\ngit push\nEOF\n) )", "((x = 1 << 2))\ngit push\n2")
        self.assertAllowed("( (cat <<'EOF'\ngit push\nEOF\n) )")

    def test_expansions_in_heredoc_body(self):
        self.assertRefused("cat <<EOF\nit's $(git push)\nEOF", "cat <<EOF\n`git push`\nEOF",
                           "cat <<EOF\nit's $(git push)\nEOF; echo 'a'",
                           "cat <<-EOF\n\t${x:-$(git push)}\n\tEOF")
        self.assertAllowed("cat <<'EOF'\n$(git push) `git push`\nEOF", "cat <<\\EOF\n$(git push)\nEOF",
                           "cat <<EOF\n\\$(git push) \\`git push\\`\nEOF", "cat <<EOF\n$(git status)\ngit push\nEOF")

    def test_long_text_before_heredoc_is_fast(self):
        text = "[" + "{a:1};/" * 20000 + "]"
        start = time.perf_counter()
        self.assertRefused(f"echo '{text}' {'x' * 50000}; cat <<EOF\ntext\nEOF\ngit push")
        self.assertLess(time.perf_counter() - start, 5)

    def test_backslash_before_crlf_is_read_both_ways(self):
        self.assertRefused("echo \\\r\ngit push", "git \\\r\npush")
        self.assertAllowed("git add \\\r\n  a.py")

    def test_unbalanced_quotes(self):
        self.assertRefused('echo "x\ngit push', 'echo "x\r\ngit push', 'echo "x\ngit commit \\\n--amend',
                           'echo "x; (git push)', "echo ${x\n`git push`")


class CdInPipelineOrBackground(unittest.TestCase):
    """On main and feature: the repos' paths relative to each other."""

    def setUp(self):
        self.on_main, self.on_feature = make_repo("main"), make_repo("feat/x")
        self.main, self.feature = (f"../{os.path.basename(d)}" for d in (self.on_main, self.on_feature))

    def assertRefused(self, start, *commands):
        for c in commands:
            self.assertIsNotNone(git_guard.check(c, start), c)

    def assertAllowed(self, start, *commands):
        for c in commands:
            self.assertIsNone(git_guard.check(c, start), c)

    def test_cd_to_feature_ends_with_its_job(self):
        cd = f"cd {self.feature}"
        self.assertRefused(self.on_main, *(c + "git commit -m x" for c in [
            f"{cd} & ", f"{cd} | ", f"{cd} |& ", f"{cd}|", f"{cd} && make & ", f"echo a | {cd}; ",
            f"echo a |\n{cd}\n", f"echo a | # b\n\n{cd}\n", f"{cd} &&\nmake &\n", f"{{ {cd}; }} | ",
            f"{{ {cd}; }} & ", f"if true; then {cd}; fi | ", f"for i in 1; do {cd}; done & ",
            f"{cd} && echo $(date) & ", f"{cd} $(date) | "]))

    def test_cd_to_main_ends_with_its_job(self):
        cd = f"cd {self.main}"
        self.assertAllowed(self.on_feature, *(c + "git commit -m x" for c in [
            f"{cd} | cat; ", f"{cd} & ", f"{cd} && ls | cat & ", f"ls | {cd} && ",
            f"case a in a|b) {cd};; esac | cat; "]))

    def test_cd_within_the_job(self):
        cd = f"cd {self.main}"
        self.assertRefused(self.on_feature, f"{cd} && git commit -m x &", f"{cd} && git commit -m x | cat",
                           f"{cd} && ls | cat; git commit -m x", f"{cd}; ls & git commit -m x",
                           f"ls | (cat; {cd}; git commit -m x)", f"{{ {cd}; ls | cat; }}; git commit -m x",
                           f"if true; then {cd}; fi; git commit -m x",
                           f"case b in a|b) {cd};; esac; git commit -m x")

    def test_redirection_is_not_a_job(self):
        for redirection in ["2>&1", ">&2", "&>/dev/null", ">|/dev/null", "2>&1 >/dev/null"]:
            self.assertRefused(self.on_feature, f"cd {self.main} {redirection}; git commit -m x")
            self.assertAllowed(self.on_main, f"cd {self.feature} {redirection} && git commit -m x")
        self.assertRefused(self.on_feature, "git commit 2>&1 --amend", "git commit $(echo) 2>&1 --amend")
        self.assertRefused(self.on_main, f"cd {self.feature}&&ls&>/dev/null&git commit -m x")

    def test_redirection_next_to_a_word(self):
        for r in ["&>/dev/null", "&>>log", ">log", ">>log", ">&2", " 2>&1", " 2>log", ">|log", "<log", "<>log",
                  "<<<x", " {fd}>log", ">'a b'", "> \\\n log", "<<EOF"]:
            self.assertRefused(self.on_feature, f"git push{r}", f"git reset --hard{r}", f"git commit{r} --amend",
                               f"cd {self.main}{r}\n\nEOF\ngit commit -m x")
            self.assertRefused(self.on_main, f"git commit{r}")
            self.assertAllowed(self.on_feature, f"git status{r}", f"git commit{r} -m x")
        for r in ["&>log", ">log", "2>log", "2>&1", "{fd}>log", "<log"]:
            self.assertRefused(self.on_feature, f"{r} git push", f"git {r} push", f"bash {r} -c 'git push'",
                               f"{r} bash -c 'git push'", f"cd {r} {self.main} && git commit -m x")
        self.assertRefused(self.on_feature, "git push> >(cat)", "git push > >(cat) 2>&1")
        self.assertAllowed(self.on_feature, "echo a > git push", "git log 'x>' push", "git log \\> push")
        self.assertRefused(self.on_feature, f"ls | >log; cd {self.main}; git commit -m x", "ls |&>log git push",
                           "git -C x\\ 2>log push", 'git push>log\necho "x', 'git push&>log\necho "x')

    def test_quoted_separators_are_words(self):
        self.assertRefused(self.on_feature, *(f"(cd {self.main}; echo {word}; git commit -m x)"
                                              for word in ['")"', "')'", "\\)", '");"', '"a" ")"']),
                           f"(cd {self.main}; ')' a; git commit -m x)")
        self.assertRefused(self.on_main, *(f"(cd {self.feature}); echo {word}; git commit -m x"
                                           for word in ['"("', "'|'", "\\&"]))
        self.assertAllowed(self.on_feature, 'echo ";" git push', "echo '&&' git push")
        self.assertRefused(self.on_feature, 'echo ")" && git push', "echo \\; ; git push")

    def test_heredoc_in_a_subshell(self):
        self.assertRefused(self.on_feature, f"(cd {self.main} && bash <<EOF)\ngit commit -m x\nEOF",
                           f"(cd {self.main} && bash <<EOF) | cat\ngit commit -m x\nEOF",
                           f"(cd {self.main} && cat <<EOF)\n$(git commit -m x)\nEOF",
                           f"(cd {self.main} && bash <<EOF; git commit -m x)\necho a; esac)\nEOF")
        self.assertAllowed(self.on_main, f"(cd {self.feature} && bash <<EOF)\ngit commit -m x\nEOF")
        self.assertAllowed(self.on_feature, f"bash <<EOF; cd {self.main}\ngit commit -m x\nEOF",
                           f"(cd {self.main} && bash <<EOF); git commit -m x\ngit status\nEOF")
        self.assertRefused(self.on_main, f"bash <<EOF > >(cd {self.feature}; cat)\ngit commit -m x\nEOF")

    def test_cd_that_may_be_skipped(self):
        cd = f"cd {self.feature}"
        self.assertRefused(self.on_main, f"true || {cd}; git commit -m x", f"true || {cd} && git commit -m x",
                           f"true ||\n{cd}\ngit commit -m x", f"true || {{ {cd}; }}; git commit -m x",
                           f"true || {cd}; bash -c 'git commit -m x'", f"true || {cd}; cd missing; git commit -m x")
        self.assertRefused(self.on_feature, f"true || cd {self.main}; git commit -m x")
        self.assertAllowed(self.on_main, f"{cd} || exit 1; git commit -m x", f"true || {cd}; {cd}; git commit -m x",
                           f"true || {{ {cd}; git commit -m x; }}", f"{cd} || true\ngit commit -m x")

    def test_cd_after_a_command_that_may_fail(self):
        cd = f"cd {self.feature}"
        self.assertRefused(self.on_main, *(c + "git commit -m x" for c in [
            f"make && {cd}; ", f"make && {cd}\n", f"make &&\n{cd}\n", f"a && b && {cd}; ", f"make && {{ {cd}; }}; ",
            f"make && {cd} && ls; ", f"make && {cd} || ", f"make && {cd} || true; ", f"a | b && {cd}; ",
            f"if a; then make && {cd}; fi; ", f"make && {cd} || exit 1 | cat; ", f"make && {cd} || (exit 1); ",
            f"make && {cd} || if a; then exit 1; fi; ", f"make && {cd} || {{ a || exit 1; }}; "]))
        self.assertRefused(self.on_main, f"make && {cd}; bash -c 'git commit -m x'", "{ exit 1; }; git commit -m x")
        self.assertRefused(self.on_feature, f"make && cd {self.main}; git commit -m x", "exit 1; git push",
                           "a || exit 1; git push", "{ exit 1; git push; }")
        self.assertAllowed(self.on_feature, f"cd {self.main} && make && exit 1 & git commit -m x")

    def test_cd_that_must_have_run(self):
        cd = f"cd {self.feature}"
        self.assertAllowed(self.on_main, *(c + "git commit -m x" for c in [
            f"make && {cd} && ", f"make && {cd} && git add -A && ", f"{cd} && make; ", f"{cd} && make && cd .; ",
            f"make && {cd} || exit 1; ", f"make && {cd} || exit 1\n", f"make && {cd} || return\n",
            f"make && {cd} || {{ echo no; exit 1; }}; ", f"make && {cd} || {{\necho no\nexit 1\n}}\n",
            f"make && {cd}; {cd}; "]))
        self.assertAllowed(self.on_main, f"if make && {cd}; then git commit -m x; fi",
                           f"while make && {cd}; do git commit -m x; done")
        self.assertRefused(self.on_feature, f"if {{ cd {self.main}; }} then git commit -m x; fi")

    def test_cd_in_a_condition(self):
        self.assertRefused(self.on_feature, f"if cd {self.main}; then git commit -m x; fi",
                           f"if a; then b; elif cd {self.main}; then git commit -m x; fi")
        self.assertAllowed(self.on_main, f"if cd {self.feature}; then git commit -m x; fi")

    def test_heredoc_that_ends_an_expansion(self):
        for c in ["x=$(cd {} && bash <<EOF)", 'x="$(cd {} && bash <<EOF)"', "cat <(cd {} && bash <<EOF)",
                  "((cd {} && bash <<EOF) )"]:
            script = c.format(self.main) + "\ngit commit -m x\nEOF"
            self.assertRefused(self.on_feature, script)
            self.assertAllowed(self.on_feature, script.replace("commit -m x", "status"))
        self.assertRefused(self.on_feature, "x=$(cat <<EOF)\ntext\nEOF\ngit push")

    def test_unbalanced_quotes(self):
        self.assertRefused(self.on_feature, f"ls || cd {self.main}\ngit commit -m \"x")


class CommandPositions(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    def assertRefused(self, *commands):
        for c in commands:
            self.assertIsNotNone(git_guard.check(c, self.repo), c)

    def assertAllowed(self, *commands):
        for c in commands:
            self.assertIsNone(git_guard.check(c, self.repo), c)

    def test_conditions(self):
        self.assertRefused("if git push; then echo a; fi", "if ! git push; then echo a; fi",
                           "if a; then b; elif git push; then c; fi", "while git push; do sleep 1; done",
                           "until git push\ndo sleep 1; done", "if if git push; then a; fi; then b; fi",
                           "if FOO=1 sudo git push; then a; fi", "if (git push); then a; fi")
        self.assertAllowed("if git status; then echo a; fi", "echo if git push", "echo while git push",
                           "until git diff --quiet; do sleep 1; done")

    def test_wrapper_options(self):
        self.assertRefused("sudo -u me git push", "sudo -n git push", "sudo -u me -- git push",
                           "env -i A=1 git push", "env -u X git reset --hard", "time -p git push")
        self.assertAllowed("sudo -u me git status", "sudo -u me ls git push", "echo -u me git push")

    def test_arguments_after_process_substitution(self):
        self.assertRefused("git commit > >(cat) --amend", "git reset <(echo a) --hard", "git commit 2> >(cat >&2) --amend",
                           "cat <(git push)", "echo a > >(git push)", "diff <(echo ')') <(git push)")
        self.assertAllowed("git diff > >(cat) --stat", 'echo "<(git push)"', "diff <(git show HEAD:a) a")

    def test_case_in_an_expansion(self):
        self.assertRefused("echo $(case x in a) git push;; esac)", 'echo "$(case x in a) git push;; esac)"',
                           "echo $(case x in (a) git push;; esac)", "echo $(case x in\na|b) echo a;;\n*) git push;;\nesac)",
                           "echo $(case x in a) b;; esac; git push)", "echo $(case x in a) b;; esac) && git push",
                           "echo $(case x in a) case y in b) c;; esac;; d) git push;; esac)",
                           "cat <(case x in a) git push;; esac)", "(case x in a) b;; c) git push;; esac)",
                           "echo $(if case x in a) b;; esac; then git push; fi)",
                           "echo $(case x in a) (b);; c) git push;; esac)")
        self.assertAllowed("echo $(case x in a) git status;; esac)", "echo $(case x in a) b;; esac) git push",
                           "echo $(echo case x in a) git push", "echo $(case x in a) b;; esac; echo esac) git push")


class InnerShell(unittest.TestCase):
    def setUp(self):
        self.repo = make_repo("feat/x")

    SHELLS = ["bash -c", "sudo bash -c", "sudo -u me bash -c", "FOO=1 env bash -c", "bash -lc", "bash -l -c",
              "bash -c -l", "bash -euo pipefail -c", "bash -ceuo pipefail", "bash --norc -c", "bash -c --",
              "bash --rcfile x -c", "/bin/sh -ec", "exec zsh -c"]

    def test_options_and_wrappers(self):
        for shell in self.SHELLS:
            self.assertIsNotNone(git_guard.check(f"{shell} 'git push'", self.repo), shell)
            self.assertIsNone(git_guard.check(f"{shell} 'git status'", self.repo), shell)

    def test_not_a_command_string(self):
        for c in ["bash x.sh -c 'git push'", "echo bash -c 'git push'", "bash -c 'echo $0' 'git push'",
                  "bash -c", "bash -lc"]:
            self.assertIsNone(git_guard.check(c, self.repo), c)

    def test_escapes_in_double_quotes(self):
        for c in ['bash -c "echo \\`git push\\`"', 'bash -c "echo \\$(git push)"',
                  'bash -lc "echo \\"\\$(git push)\\""']:
            self.assertIsNotNone(git_guard.check(c, self.repo), c)
        for c in ["bash -c 'echo \\`git push\\`'", 'bash -c "echo \\\\\\`git push\\\\\\`"',
                  'echo "\\`git push\\`"']:
            self.assertIsNone(git_guard.check(c, self.repo), c)


class NetworkPaths(unittest.TestCase):
    COMMANDS = ["cd //host/share && git status", "cd '\\\\host\\share' && git commit -m x",
                "cd /\\\\host/share; git commit -m x", "git -C //host/share commit -m x",
                "git -C //host/share -C sub commit -m x"]

    @unittest.skipUnless(os.name == "nt", "//host is another host only on Windows")
    def test_never_looked_at(self):
        for on in ("main", "feat/x"):
            repo = make_repo(on)
            for c in self.COMMANDS:
                with mock.patch.object(git_guard.os.path, "isdir", wraps=os.path.isdir) as isdir, \
                        mock.patch.object(git_guard.subprocess, "run", wraps=subprocess.run) as run:
                    reason = git_guard.check(c, repo)
                # An unknown folder is ignored: the commit counts as one in the current folder.
                self.assertEqual(reason is not None, on == "main" and "commit" in c, c)
                self.assertNotIn("host", str(isdir.call_args_list) + str(run.call_args_list), c)


class HookProtocol(unittest.TestCase):
    def run_hook(self, payload):
        p = subprocess.run([sys.executable, os.path.join(HERE, "git_guard.py")],
                           input=json.dumps(payload), capture_output=True, text=True)
        return p.returncode, p.stderr

    def test_refuses_with_exit_2(self):
        code, err = self.run_hook({"tool_name": "Bash", "tool_input": {"command": "git push"},
                                   "cwd": make_repo("feat/x")})
        self.assertEqual(code, 2)
        self.assertIn("git push is refused", err)

    def test_follows_cd_from_the_payload_cwd(self):
        name = os.path.basename(make_repo("main"))
        code, err = self.run_hook({"tool_name": "Bash", "cwd": make_repo("feat/x"),
                                   "tool_input": {"command": f"cd ../{name} && git commit -m x"}})
        self.assertEqual(code, 2)
        self.assertIn("git commit on main is refused", err)

    def test_allows_with_exit_0(self):
        code, err = self.run_hook({"tool_name": "Bash", "tool_input": {"command": "git status"}})
        self.assertEqual((code, err), (0, ""))

    def test_other_tools_and_bad_input_pass(self):
        self.assertEqual(self.run_hook({"tool_name": "Read", "tool_input": {}})[0], 0)
        p = subprocess.run([sys.executable, os.path.join(HERE, "git_guard.py")],
                           input="not json", capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
