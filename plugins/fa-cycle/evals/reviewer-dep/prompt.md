---
description: "Unreported new dependency (unidecode): the reviewer flags it."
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
diff --git a/requirements.txt b/requirements.txt
new file mode 100644
index 0000000..833c53d
--- /dev/null
+++ b/requirements.txt
@@ -0,0 +1 @@
+unidecode==1.3.8
diff --git a/slug.py b/slug.py
index 704b5c0..a7eb0a1 100644
--- a/slug.py
+++ b/slug.py
@@ -1,6 +1,8 @@
 import re
 
+from unidecode import unidecode
+
 
 def slugify(text: str) -> str:
-    """Lowercase text; collapse runs of non-alphanumerics into single hyphens."""
-    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
+    """Lowercase text; transliterate; collapse runs of non-alphanumerics into single hyphens."""
+    return re.sub(r"[^a-z0-9]+", "-", unidecode(text).lower()).strip("-")
```
----
