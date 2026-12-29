"""Tests for locate.py, depmap.py and impact.py together, run in the order SKILL.md gives.
Run: python3 -m unittest discover -s plugins/fa-cycle/skills/what-can-break

Not named test_pipeline.py: impact.py puts the map-dependencies folder first on sys.path,
so discover would import the test_pipeline.py of that folder instead."""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_impact import make_repo  # noqa: E402

IMPACT = os.path.join(HERE, "impact.py")
LOCATE = os.path.join(HERE, "..", "map-dependencies", "locate.py")
DEPMAP = os.path.join(HERE, "..", "map-dependencies", "depmap.py")

EVENTS = "export const publish = (order) =>\n  emit('order.updated', { id: order.id, total: order.total });\n"
ROUTES = "app.get('/orders/:id', (req, res) => {\n  res.json({ total: 1 });\n});\n"
CLIENT = ("on('order.updated', (e) => show(e.total));\n"
          "export const load = (id) => get(`/orders/${id}`);\n")


def git(path, *args):
    return subprocess.run(["git", "-C", path, *args], check=True, capture_output=True).stdout


def head_commit(path):
    return git(path, "rev-parse", "HEAD").decode().strip()


def entry(kind, name, file, line):
    return {"kind": kind, "name": name, "file": file, "line": line}


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fa-pipeline-")
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(os.path.realpath(tmp.name), "work space")
        os.mkdir(self.root)
        with open(os.path.join(self.root, ".fa-workspace"), "w", encoding="utf-8"):
            pass
        self.api = self.make_repo("platform", "orders-api",
                                  {"src/events.ts": EVENTS, "src/routes.ts": ROUTES})
        self.web = self.make_repo("product-A", "billing-mfe", {"src/orders.ts": CLIENT})

    def make_repo(self, project, name, files):
        path = make_repo(os.path.join(self.root, "repos", project, name), files)
        git(path, "commit", "-q", "-m", name)
        return path

    def run_script(self, script, *args, stdin=b""):
        """The lines that script prints when it is run from inside the changed repo."""
        done = subprocess.run([sys.executable, script, *args], input=stdin, capture_output=True,
                              cwd=os.path.join(self.api, "src"))
        self.assertEqual((done.returncode, done.stderr), (0, b""), done.stdout)
        return done.stdout.decode("utf-8").splitlines()

    def store_facts(self, map_dir, path, **sides):
        facts = {"repo": os.path.basename(path), "commit": head_commit(path),
                 "scanned": datetime.date.today().isoformat(), "produces": [], "consumes": [], **sides}
        self.run_script(DEPMAP, "merge", "--map", map_dir, stdin=json.dumps(facts).encode("utf-8"))

    def change(self, file, old, new):
        path = os.path.join(self.api, *file.split("/"))
        with open(path, "rb") as f:
            text = f.read()
        self.assertIn(old, text)
        with open(path, "wb") as f:
            f.write(text.replace(old, new))

    def test_locate_merge_build_touched_uses_report(self):
        located = [line.partition(": ") for line in self.run_script(LOCATE)]
        maps, names, repos = ([value for key, _, value in located if key == wanted]
                              for wanted in ("MAP", "NAME", "REPO"))
        self.assertEqual((len(maps), names, len(repos)), (1, ["orders-api"], 2), located)
        map_dir, name = maps[0], names[0]
        self.assertIn(" ", map_dir)

        # Each repo writes the path parameter in its own way.
        self.store_facts(map_dir, self.api, produces=[
            entry("event", "order.updated", "src/events.ts", 2),
            entry("endpoint", "GET /orders/:id", "src/routes.ts", 1)])
        self.store_facts(map_dir, self.web, consumes=[
            entry("event", "order.updated", "src/orders.ts", 1),
            entry("endpoint", "GET /orders/${id}", "src/orders.ts", 2)])
        self.assertEqual(self.run_script(DEPMAP, "build", "--map", map_dir),
                         ["MAP: 2 repos, 2 surfaces, 2 shared"])

        # The event's name is on a changed line; for the endpoint only its file changes.
        base = head_commit(self.api)
        self.change("src/events.ts", b"total: order.total", b"amount: order.total")
        self.change("src/routes.ts", b"total: 1", b"amount: 1")
        git(self.api, "commit", "-q", "-a", "-m", "rename total")
        head = head_commit(self.api)
        diff_path = os.path.join(self.root, "impact.diff")
        with open(diff_path, "wb") as f:
            f.write(git(self.api, "diff", "--no-color", "--no-ext-diff", "--no-textconv",
                        "--no-relative", "--merge-base", base, head))

        *touched, age = self.run_script(IMPACT, "touched", "--map", map_dir, "--name", name,
                                        "--diff", diff_path)
        self.assertEqual(touched, ["SURFACE: endpoint GET /orders/{} (file)",
                                   "SURFACE: event order.updated (name)"])
        self.assertEqual(age, "MAP AGE: 0 days")

        shown = [line[len("SURFACE: "):].rpartition(" (")[0] for line in touched]
        surfaces = [surface.replace(" ", ":", 1) for surface in shown]
        uses = self.run_script(IMPACT, "uses", "--map", map_dir, "--name", name,
                               "--repo", *repos, "--surface", *surfaces)
        self.assertEqual(uses, [
            "USE: billing-mfe endpoint GET /orders/{} src/orders.ts:2 (mapped)",
            "USE: billing-mfe event order.updated src/orders.ts:1 (mapped)",
            "MAP AGE: 0 days"])

        endpoint, event = shown
        # In the form that agents/impact-analyst.md gives.
        block = "\n".join([
            "IMPACT:",
            f"- BREAKS | billing-mfe | {endpoint} | src/routes.ts:2 in orders-api "
            "| src/orders.ts:2 in billing-mfe | total is gone | read amount first",
            f"- SAFE | billing-mfe | {event} | src/orders.ts:1 | reads no renamed field",
            "DATA CHECKS:",
            "- none", ""])
        out = os.path.join(self.root, "impact-report.md")
        report = self.run_script(IMPACT, "report", "--out", out, stdin=block.encode("utf-8"))
        self.assertEqual(report[0], "RESULT: 1 breaks, 0 not checked, 1 safe")
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read().splitlines(), report)


if __name__ == "__main__":
    unittest.main()
