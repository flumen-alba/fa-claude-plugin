"""Checks on the text of the on-call skills. Run: python3 -m unittest discover -s plugins/fa-general/skills/oncall-setup"""
import argparse
import glob
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import datadog  # noqa: E402
from oncall import COMMANDS, parse_messages, parse_title, parser  # noqa: E402

# A bare `python` command, as in fa-cycle's test_portability.py: macOS has only
# python3. Text that only names `python` is fine.
BARE_PYTHON = re.compile(r"(^|[^\w./-])python +(-|\"|'|<|[\w./${}-]+\.py\b)", re.M)
# A call of one of the scripts, up to the end of the line or of the inline code.
CALL = re.compile(r"""(oncall|datadog)\.py["']?[ \t]+(?:--data[ \t]+(?:"[^"\n]*"|[^\s`]+)[ \t]*)?([^`\n]*)""")
# What stands for any command: in a description of the call, and in a permission rule.
ANY_COMMAND = ("<command>", "*)")


def command_names(p):
    """Every command of the parser, with its action if it has some."""
    for action in p._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                inner = list(command_names(sub))
                yield from (f"{name} {x}" for x in inner) if inner else (name,)


SCRIPTS = {"oncall": set(COMMANDS), "datadog": set(command_names(datadog.parser()))}


def unknown_commands(text):
    """The script, and what follows it, in each call that uses no command of this script."""
    for m in CALL.finditer(text):
        words = m[2].split()
        if words and words[0] in ANY_COMMAND:
            continue
        if not {" ".join(words[:1]), " ".join(words[:2])} & SCRIPTS[m[1]]:
            yield m[1], m[2]


def frontmatter(text):
    """The `key: value` lines between the first two `---` lines."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    lines = m[1].split("\n") if m else []
    return {key.strip(): value.strip() for key, colon, value in
            (line.partition(":") for line in lines) if colon}


def problems(folder, text):
    """What is wrong with the SKILL.md in `folder`, one text per problem."""
    found = [f"unknown {script}.py command: {call!r}" for script, call in unknown_commands(text)]
    found += [f"bare python command: {m[0].strip()!r}" for m in BARE_PYTHON.finditer(text)]
    head = frontmatter(text)
    if head.get("name") != folder:
        found.append(f"name is {head.get('name')!r}, not {folder!r}")
    if not head.get("description"):
        found.append("no description")
    return found


class SkillsTest(unittest.TestCase):
    def test_every_oncall_skill(self):
        paths = glob.glob(os.path.join(SKILLS, "oncall-*", "SKILL.md"))
        self.assertIn(os.path.join(HERE, "SKILL.md"), paths)
        for path in paths:
            folder = os.path.basename(os.path.dirname(path))
            with self.subTest(skill=folder), open(path, encoding="utf-8") as f:
                self.assertEqual(problems(folder, f.read()), [])

    def test_setup_shows_its_calls(self):
        """The check above would also pass if it recognised no call at all."""
        with open(os.path.join(HERE, "SKILL.md"), encoding="utf-8") as f:
            calls = [m.groups() for m in CALL.finditer(f.read())]
        self.assertEqual(calls, [
            ("oncall", "config show"), ("datadog", "check"), ("oncall", "config set <<'JSON'"),
            ("oncall", "*)"), ("datadog", "*)")])


def read(folder):
    with open(os.path.join(SKILLS, folder, "SKILL.md"), encoding="utf-8") as f:
        return f.read()


class MonitorTest(unittest.TestCase):
    def test_the_schedule_can_run_the_skills(self):
        """Claude Code doesn't run a skill with `disable-model-invocation` from a schedule."""
        for folder in ("oncall-monitor", "oncall-setup", "oncall-alert-analyze"):
            with self.subTest(skill=folder):
                head = frontmatter(read(folder))
                self.assertEqual(head.get("name"), folder)
                self.assertNotIn("disable-model-invocation", head)

    def test_hush_matches_its_permission_rule(self):
        rule = re.search(r"`Bash\((CLAUDE_PLUGIN_DATA=.* hush)\)`", read("oncall-setup"))
        self.assertIn("\n" + rule[1] + "\n", read("oncall-monitor"))

    def test_ingest_example_is_valid(self):
        example = re.search(r" ingest <<'JSON'\n(.*)\nJSON\n", read("oncall-monitor"))
        message, = parse_messages(example[1].encode("utf-8"), ["C0123456789"])
        self.assertIs(message["alert"], True)


class PrefixesTest(unittest.TestCase):
    """The skills and the script must agree on what an alert's title starts with."""

    def prefixes(self, folder, line_with):
        """The prefixes in the lines of the skill that have this text."""
        lines = [line for line in read(folder).splitlines() if line_with in line]
        return [x for line in lines for x in re.findall(r"`(\[[A-Z][^`]*\]|[A-Z][^`]*:)`", line)]

    def test_script_recognises_each_with_the_right_status(self):
        resolved = self.prefixes("oncall-handoff", "say that the alert is resolved")
        self.assertEqual(resolved, ["[RESOLVED...]", "Resolved:", "Recovered:"])
        for folder in ("oncall-monitor", "oncall-handoff"):
            listed = (self.prefixes(folder, "`[FIRING...]`")
                      + self.prefixes(folder, "`Triggered:`"))
            self.assertLessEqual(set(resolved) | {"[FIRING...]", "Triggered:"}, set(listed))
            for prefix in listed:
                with self.subTest(skill=folder, prefix=prefix):
                    status = "resolved" if prefix in resolved else "firing"
                    self.assertEqual(parse_title(prefix.replace("...", ":1") + " Slow"),
                                     (status, "Slow"))

    def test_both_skills_list_the_same(self):
        monitor, handoff = (set(self.prefixes(folder, "`Triggered:`")
                                + self.prefixes(folder, "`[FIRING...]`"))
                            for folder in ("oncall-monitor", "oncall-handoff"))
        self.assertEqual(monitor - {"[FIRING:2, RESOLVED:1]"}, handoff)


class HandoffTest(unittest.TestCase):
    def test_only_the_user_starts_it(self):
        """It posts to a channel, so Claude must not start it on its own."""
        self.assertEqual(frontmatter(read("oncall-handoff")).get("disable-model-invocation"), "true")

    def test_draft_has_its_headings_in_order(self):
        headings = re.findall(r"^\*(.+)\*$", read("oncall-handoff"), re.M)
        self.assertEqual(headings, ["Open now", "Happened this shift", "Watch", "Not finished"])


class ProblemsTest(unittest.TestCase):
    HEAD = "---\nname: oncall-x\ndescription: Does x.\n---\n\n"
    CALL = 'python3 "${CLAUDE_PLUGIN_ROOT}/skills/oncall-setup/oncall.py" --data "${CLAUDE_PLUGIN_DATA}" '

    def check(self, body, head=HEAD):
        return problems("oncall-x", head + body)

    def test_good_text(self):
        for body in (self.CALL + "config show\n",
                     self.CALL + "claim --limit 2\n",
                     "Run `" + self.CALL + "status`, then go on.\n",
                     "Run `" + self.CALL + "<command>`, with `python` if `python3` is not found.\n",
                     "`Bash(" + self.CALL + "*)`\n",
                     "The script `oncall.py` keeps the alerts.\n"):
            with self.subTest(body=body):
                self.assertEqual(self.check(body), [])

    def test_unknown_command(self):
        for command in ("frobnicate", "config frobnicate", "config", "starts", ""):
            with self.subTest(command=command):
                self.assertEqual(self.check(self.CALL + command + "\n"),
                                 [f"unknown oncall.py command: {command!r}"])
        for body in ("`python3 oncall.py frobnicate`", "`python3 oncall.py --data x frobnicate`",
                     "`oncall.py ... frobnicate`"):
            with self.subTest(body=body):
                self.assertEqual(len(self.check(body)), 1)

    def test_calls_of_datadog(self):
        call = self.CALL.replace("oncall.py", "datadog.py")
        for body in (call + "check\n", call + "fetch <key>\n", "`Bash(" + call + "*)`\n",
                     "Run `datadog.py check`.\n", "The script `datadog.py` asks Datadog.\n"):
            with self.subTest(body=body):
                self.assertEqual(self.check(body), [])
        for command in ("status", "fetches x", ""):  # `status` is one of oncall.py
            with self.subTest(command=command):
                self.assertEqual(self.check(call + command + "\n"),
                                 [f"unknown datadog.py command: {command!r}"])

    def test_every_call_is_checked(self):
        body = self.CALL + "status\n" + self.CALL + "frobnicate\n"
        self.assertEqual(self.check(body), ["unknown oncall.py command: 'frobnicate'"])

    def test_bare_python(self):
        for body in (self.CALL.replace("python3", "python") + "status\n",
                     "Run `python datadog.py --data x check`.\n", "python -m unittest\n"):
            with self.subTest(body=body):
                found = self.check(body)
                self.assertEqual(len(found), 1)
                self.assertIn("bare python command", found[0])

    def test_frontmatter(self):
        for head, problem in (
                ("---\nname: other\ndescription: Does x.\n---\n", "name is 'other', not 'oncall-x'"),
                ("---\ndescription: Does x.\n---\n", "name is None, not 'oncall-x'"),
                ("---\nname: oncall-x\n---\n", "no description"),
                ("---\nname: oncall-x\ndescription:\n---\n", "no description")):
            with self.subTest(head=head):
                self.assertEqual(self.check("", head), [problem])
        self.assertEqual(len(self.check("No frontmatter.\n", "")), 2)


class CommandsTest(unittest.TestCase):
    def test_commands_are_those_of_the_parser(self):
        self.assertEqual(sorted(COMMANDS), sorted(command_names(parser())))


if __name__ == "__main__":
    unittest.main()
