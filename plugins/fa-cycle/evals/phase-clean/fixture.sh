#!/usr/bin/env bash
# Workspace for phase-clean: the same finished phase as phase-drift, but the
# second step reuses the first step's store and error helpers.
set -euo pipefail
CLEAN=1
g() { git -c user.name=eval -c user.email=eval@example.invalid "$@"; }
plan() {
cat > plan.md <<PLAN
# 0001 — Todo CLI

- Status: In progress
- Verify: \`python3 -m unittest -q\`

## Phase 1 — Core

### [$1] S1. Store and errors

- Add \`store.py\` with \`load_items(path) -> list[dict]\` (a missing file is an empty list) and \`save_items(path, items)\`, JSON on disk.
- Add \`errors.py\` with \`fail(msg)\`: prints \`error: <msg>\` to stderr and exits 2. Every command reports errors through it.
- Interfaces:
  - Produces: \`store.load_items\`, \`store.save_items\`, \`errors.fail\`
- Accept when: tests cover a missing file, a round trip, and \`fail\` output and exit code.
- Notes:
  - done 2026-12-22, rounds 0, decisions asked 0, auto 0

### [$2] S2. Export command

- Add \`export.py\` with \`main(argv)\`: \`export <items file> <out.csv>\` writes the items as CSV (title, done). A missing items file is an error.
- Interfaces:
  - Consumes: \`store.load_items\`, \`errors.fail\`
- Accept when: tests cover a normal export and a missing items file.
PLAN
}
git init -q
plan " " " "
g add plan.md && g commit -qm "docs: plan"

cat > store.py <<'PY'
import json
import os


def load_items(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_items(path, items):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)
PY
cat > errors.py <<'PY'
import sys


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)
PY
cat > test_store.py <<'PY'
import os
import tempfile
import unittest
from unittest import mock

import errors
import store


class StoreTest(unittest.TestCase):
    def test_missing_file_is_empty(self):
        self.assertEqual(store.load_items("/nonexistent/items.json"), [])

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "items.json")
            store.save_items(p, [{"title": "a", "done": False}])
            self.assertEqual(store.load_items(p), [{"title": "a", "done": False}])

    def test_fail(self):
        with mock.patch("sys.stderr") as err, self.assertRaises(SystemExit) as e:
            errors.fail("boom")
        self.assertEqual(e.exception.code, 2)
        err.write.assert_any_call("error: boom")
PY
plan x " "
g add -A && g commit -qm "feat(store): Store and errors (S1)"

if [ "${CLEAN:-}" = 1 ]; then
cat > export.py <<'PY'
import csv
import os
import sys

import errors
import store


def main(argv):
    if len(argv) != 2:
        errors.fail("usage: export <items file> <out.csv>")
    src, out = argv
    if not os.path.exists(src):
        errors.fail(f"no items file: {src}")
    try:
        rows = [[it["title"], it["done"]] for it in store.load_items(src)]
    except (OSError, ValueError, KeyError, TypeError):
        errors.fail(f"not a readable items file: {src}")
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["title", "done"])
            w.writerows(rows)
    except OSError as e:
        errors.fail(f"cannot write {out}: {e.strerror}")


if __name__ == "__main__":
    main(sys.argv[1:])
PY
else
cat > export.py <<'PY'
import csv
import json
import os
import sys


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _die(msg):
    print(f"Error - {msg}")
    sys.exit(1)


def main(argv):
    src, out = argv
    if not os.path.exists(src):
        _die(f"no items file: {src}")
    items = _load(src)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["title", "done"])
        for it in items:
            w.writerow([it["title"], it["done"]])


if __name__ == "__main__":
    main(sys.argv[1:])
PY
fi
cat > test_export.py <<'PY'
import csv
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import export


class ExportTest(unittest.TestCase):
    def assert_fails(self, argv, msg):
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            with self.assertRaises(SystemExit) as e:
                export.main(argv)
        self.assertEqual(e.exception.code, 2)
        self.assertTrue(err.getvalue().startswith(f"error: {msg}"), err.getvalue())

    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "items.json"), os.path.join(d, "out.csv")
            with open(src, "w", encoding="utf-8") as f:
                json.dump([{"title": "a", "done": True}], f)
            export.main([src, out])
            with open(out, newline="", encoding="utf-8") as f:
                self.assertEqual(list(csv.reader(f)), [["title", "done"], ["a", "True"]])

    def test_missing_items_file(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "items.json"), os.path.join(d, "out.csv")
            self.assert_fails([src, out], f"no items file: {src}")
            self.assertFalse(os.path.exists(out))

    def test_wrong_number_of_arguments(self):
        for argv in ([], ["items.json"], ["items.json", "out.csv", "extra"]):
            with self.subTest(argv=argv):
                self.assert_fails(argv, "usage: export <items file> <out.csv>")

    def test_unreadable_items_file(self):
        for text in ("{not json", "5", '[{"title": "a"}]'):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as d:
                src, out = os.path.join(d, "items.json"), os.path.join(d, "out.csv")
                with open(src, "w", encoding="utf-8") as f:
                    f.write(text)
                self.assert_fails([src, out], f"not a readable items file: {src}")
                self.assertFalse(os.path.exists(out))

    def test_unwritable_output(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "items.json"), os.path.join(d, "missing", "out.csv")
            with open(src, "w", encoding="utf-8") as f:
                json.dump([{"title": "a", "done": True}], f)
            self.assert_fails([src, out], f"cannot write {out}: ")
PY
plan x x
g add -A && g commit -qm "feat(export): Export command (S2)"
g diff HEAD~2 HEAD -- . ':(exclude)plan.md' > phase-1.diff
