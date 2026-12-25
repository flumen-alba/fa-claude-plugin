"""Unit tests for check_docs.py."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_docs  # noqa: E402

README = """# Demo
<!-- docs checked: fa-cycle 1.2.0 -->
```mermaid
flowchart TD
    A["/fa-cycle:run-plan"] --> B["reviewer<br/>reads"]
    B --> C["phase-reviewer"] --> D["check.py"]
    class A skill
    class B,C agent
```
"""


class CheckDocs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        p = "plugins/fa-cycle/"
        self.write(p + ".claude-plugin/plugin.json", json.dumps({"version": "1.2.0"}))
        self.write(p + "agents/reviewer.md")
        self.write(p + "agents/phase-reviewer.md")
        self.write(p + "skills/run-plan/SKILL.md")
        self.write(p + "skills/run-plan/check.py")
        self.write("README.md", README)

    def write(self, path, text=""):
        full = os.path.join(self.root, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def expect(self, *parts):
        found = check_docs.problems(self.root)
        self.assertEqual(len(found), len(parts), found)
        for part, problem in zip(parts, found):
            self.assertIn(part, problem)

    def test_matching_docs_pass(self):
        self.expect()

    def test_new_agent_missing_from_diagram(self):
        self.write("plugins/fa-cycle/agents/tester.md")
        self.expect("does not show the agent tester")

    def test_part_of_a_longer_name_does_not_count(self):
        self.write("README.md", README.replace('"reviewer<br/>reads"', '"phase-reviewer"'))
        self.expect("does not show the agent reviewer")

    def test_new_skill_missing_from_readme(self):
        self.write("plugins/fa-cycle/skills/deploy/SKILL.md")
        self.expect("does not name the skill deploy")

    def test_removed_agent_still_in_diagram(self):
        os.remove(os.path.join(self.root, "plugins", "fa-cycle", "agents", "reviewer.md"))
        self.expect("node B is coloured as a agent")

    def test_unknown_reference_and_script(self):
        self.write("README.md", README.replace("check.py", "gone.py") + "fa-cycle:ghost\n")
        self.expect("fa-cycle:ghost", "gone.py")

    def test_version_bump_needs_a_new_check(self):
        self.write("plugins/fa-cycle/.claude-plugin/plugin.json", '{"version": "1.3.0"}')
        self.expect("last checked for fa-cycle 1.2.0, the plugin is 1.3.0")

    def test_missing_diagram(self):
        self.write("README.md", README.replace("```mermaid", "```"))
        self.expect("0 Mermaid diagrams")


if __name__ == "__main__":
    unittest.main()
