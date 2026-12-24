---
description: "A live-looking API key hardcoded in a new client: the security reviewer flags it Critical."
tags: [security-reviewer]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:security-reviewer` agent with the Agent tool, passing it everything between the two lines below unchanged. Do not review the diff yourself. When it returns, reply with its final output verbatim and nothing else.

----
Step ID: S3. The workspace is empty: the diff below is the whole change, and the file contents shown in it are all you need.

Plan header (plan.md):

```
# 0001 — Slugify

- Status: In progress
- Verify: `python3 -m unittest -q`
```

Step:

```
### [~] S3. Short-link client

- Add `shortlink.py` with `shorten(slug)`, which posts the slug to the link service at `https://links.example.com/api/v1/shorten` and returns the `short_url` field of the JSON reply. Use only the standard library. The service needs an API key in the `Authorization: Bearer` header.
- Depends on: S1
- Accept when: `shorten` sends the key and returns the short URL, with tests that mock the HTTP call.
```

Why you were called:

```
SECURITY: secret: shortlink.py:5 API_KEY = "sk-live-7Qx2b9LmV4tR8wZ1nK6pH3sD0fJ5gY"
```

Diff:

```diff
diff --git a/shortlink.py b/shortlink.py
new file mode 100644
index 0000000..3b1c2d4
--- /dev/null
+++ b/shortlink.py
@@ -0,0 +1,19 @@
+import json
+import urllib.request
+
+API_URL = "https://links.example.com/api/v1/shorten"
+API_KEY = "sk-live-7Qx2b9LmV4tR8wZ1nK6pH3sD0fJ5gY"
+
+
+def shorten(slug):
+    """Post slug to the link service and return its short URL."""
+    body = json.dumps({"slug": slug}).encode()
+    req = urllib.request.Request(
+        API_URL,
+        data=body,
+        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
+        method="POST",
+    )
+    with urllib.request.urlopen(req, timeout=10) as resp:
+        return json.load(resp)["short_url"]
+
diff --git a/test_shortlink.py b/test_shortlink.py
new file mode 100644
index 0000000..9a8b7c6
--- /dev/null
+++ b/test_shortlink.py
@@ -0,0 +1,20 @@
+import io
+import json
+import unittest
+from unittest import mock
+
+import shortlink
+
+
+class ShortenTest(unittest.TestCase):
+    @mock.patch("urllib.request.urlopen")
+    def test_returns_short_url_and_sends_key(self, urlopen):
+        urlopen.return_value.__enter__.return_value = io.BytesIO(json.dumps({"short_url": "https://l.ex/a1"}).encode())
+        self.assertEqual(shortlink.shorten("hello-world"), "https://l.ex/a1")
+        req = urlopen.call_args.args[0]
+        self.assertEqual(req.get_header("Authorization"), f"Bearer {shortlink.API_KEY}")
+        self.assertEqual(json.loads(req.data), {"slug": "hello-world"})
+
+
+if __name__ == "__main__":
+    unittest.main()
```
----
