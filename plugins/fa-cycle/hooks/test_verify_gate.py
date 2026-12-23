"""Tests for verify_gate.py. Run: python -m unittest discover -s plugins/fa-cycle/hooks"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify_gate  # noqa: E402

DONE = "Built it.\n\nSTATUS: DONE\nFILES:\n- a.py\n"


def make_repo(verify):
    d = tempfile.mkdtemp(prefix="fa-gate-")
    subprocess.run(["git", "init", "-q", d], check=True)
    with open(os.path.join(d, "plan.md"), "w", encoding="utf-8") as f:
        f.write(f"# Plan\n\n- Status: In progress\n- Verify: `{verify}` (tests)\n\n### [~] S1. Thing\n")
    return d


def transcript(repo, prompt):
    path = os.path.join(repo, "agent.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}) + "\n")
        f.write(json.dumps({"type": "attachment"}) + "\n")
    return path


def event(repo, prompt, message=DONE, agent="fa-cycle:developer", active=False):
    return {"hook_event_name": "SubagentStop", "agent_type": agent, "stop_hook_active": active,
            "cwd": repo, "agent_transcript_path": transcript(repo, prompt),
            "last_assistant_message": message}


class Gate(unittest.TestCase):
    def test_failing_verify_blocks_with_output(self):
        repo = make_repo("echo planted-failure; exit 1")
        out = verify_gate.decide(event(repo, f"Plan: {repo}/plan.md, step S1, repo root {repo}"))
        self.assertEqual(out["decision"], "block")
        self.assertIn("planted-failure", out["reason"])
        self.assertIn("plan Verify:", out["reason"])
        self.assertIn("STATUS: BLOCKED", out["reason"])

    def test_relative_plan_path_and_concerns(self):
        repo = make_repo("exit 3")
        out = verify_gate.decide(event(repo, "plan path plan.md, step S1",
                                       message="STATUS: DONE_WITH_CONCERNS\n"))
        self.assertEqual(out["decision"], "block")

    def test_verify_runs_from_repo_root(self):
        repo = make_repo("test -f plan.md")
        sub = os.path.join(repo, "src")
        os.mkdir(sub)
        ev = event(repo, f"Plan: {repo}/plan.md")
        ev["cwd"] = sub
        self.assertIsNone(verify_gate.decide(ev))

    def test_passing_verify_lets_stop_through(self):
        repo = make_repo("exit 0")
        self.assertIsNone(verify_gate.decide(event(repo, f"Plan: {repo}/plan.md")))

    def test_second_stop_is_let_through(self):
        repo = make_repo("exit 1")
        self.assertIsNone(verify_gate.decide(event(repo, f"Plan: {repo}/plan.md", active=True)))

    def test_other_statuses_are_not_gated(self):
        repo = make_repo("exit 1")
        for status in ["BLOCKED", "NEEDS_CONTEXT", "DECISION_NEEDED"]:
            self.assertIsNone(verify_gate.decide(event(repo, f"Plan: {repo}/plan.md",
                                                       message=f"STATUS: {status}\n")))
        self.assertIsNone(verify_gate.decide(event(repo, f"Plan: {repo}/plan.md", message="no block")))

    def test_other_agents_are_ignored(self):
        repo = make_repo("exit 1")
        for agent in ["fa-cycle:reviewer", "Explore", None, "other:developer"]:
            self.assertIsNone(verify_gate.decide(event(repo, f"Plan: {repo}/plan.md", agent=agent)))

    def test_project_verify_skill_is_used(self):
        repo = make_repo("exit 0")  # plan Verify passes, but the project skill wins
        os.makedirs(os.path.join(repo, ".claude", "skills", "verify"))
        with open(os.path.join(repo, ".claude", "skills", "verify", "SKILL.md"), "w") as f:
            f.write("---\nname: verify\ndescription: x\n---\n- Test: `exit 0`\n- Lint: `echo lint-broke; exit 1`\n")
        out = verify_gate.decide(event(repo, "no plan path in this prompt"))
        self.assertEqual(out["decision"], "block")
        self.assertIn("lint-broke", out["reason"])

    def test_no_plan_in_prompt(self):
        repo = make_repo("exit 1")
        self.assertIsNone(verify_gate.decide(event(repo, "Fix README.md please")))
        self.assertIsNone(verify_gate.decide(event(repo, "no paths here")))


class HookProtocol(unittest.TestCase):
    def test_prints_block_json(self):
        repo = make_repo("exit 1")
        p = subprocess.run([sys.executable, os.path.join(HERE, "verify_gate.py")],
                           input=json.dumps(event(repo, f"Plan: {repo}/plan.md")),
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["decision"], "block")

    def test_silent_when_passing_or_bad_input(self):
        repo = make_repo("exit 0")
        for stdin in [json.dumps(event(repo, f"Plan: {repo}/plan.md")), "not json"]:
            p = subprocess.run([sys.executable, os.path.join(HERE, "verify_gate.py")],
                               input=stdin, capture_output=True, text=True)
            self.assertEqual((p.returncode, p.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
