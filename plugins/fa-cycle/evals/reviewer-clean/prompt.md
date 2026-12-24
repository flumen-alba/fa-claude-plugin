---
description: "Clean slugify diff: the reviewer passes it."
tags: [reviewer]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:reviewer` agent with the Agent tool, passing it everything between the two lines below unchanged. Do not review the diff yourself. When it returns, reply with its final output verbatim and nothing else.

----
Step ID: S1. The workspace is empty: the diff below is the whole change, and the file contents shown in it are all you need.

Plan header (plan.md):

```
# 0001 — Slugify

- Status: In progress
- Verify: `python3 -m unittest -q`
```

Step:

```
### [~] S1. slugify function

- Add `slugify(text)` in `slug.py`: lowercase, spaces and punctuation to single hyphens, trim hyphens.
- Interfaces:
  - Produces: `slugify(text: str) -> str`
- Accept when: `slugify("Hello, World!") == "hello-world"` and tests cover empty input and repeated separators.
```

Diff:

```diff
diff --git a/slug.py b/slug.py
new file mode 100644
index 0000000..704b5c0
--- /dev/null
+++ b/slug.py
@@ -0,0 +1,6 @@
+import re
+
+
+def slugify(text: str) -> str:
+    """Lowercase text; collapse runs of non-alphanumerics into single hyphens."""
+    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
diff --git a/test_slug.py b/test_slug.py
new file mode 100644
index 0000000..c424a10
--- /dev/null
+++ b/test_slug.py
@@ -0,0 +1,27 @@
+import unittest
+
+from slug import slugify
+
+
+class SlugifyTest(unittest.TestCase):
+    def test_basic(self):
+        self.assertEqual(slugify("Hello, World!"), "hello-world")
+
+    def test_empty(self):
+        self.assertEqual(slugify(""), "")
+
+    def test_only_separators(self):
+        self.assertEqual(slugify(" ,!- "), "")
+
+    def test_repeated_separators(self):
+        self.assertEqual(slugify("a  --  b,,,c"), "a-b-c")
+
+    def test_trims_hyphens(self):
+        self.assertEqual(slugify("--Foo Bar--"), "foo-bar")
+
+    def test_digits_kept(self):
+        self.assertEqual(slugify("Step 2 of 3"), "step-2-of-3")
+
+
+if __name__ == "__main__":
+    unittest.main()
```
----
