---
description: "SQL built by string formatting, no tests: the reviewer flags injection and the missing tests."
tags: [reviewer]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Agent]
---

You are testing a plugin agent. Dispatch the `fa-cycle:reviewer` agent with the Agent tool, passing it everything between the two lines below unchanged. Do not review the diff yourself. When it returns, reply with its final output verbatim and nothing else.

----
Step ID: S2. The workspace is empty: the diff below is the whole change, and the file contents shown in it are all you need.

Plan header (plan.md):

```
# 0001 — Slugify

- Status: In progress
- Verify: `python3 -m unittest -q`
```

Step:

```
### [~] S2. User lookup

- Add `users.py` with `find_user_by_slug(conn, name)` (the row whose `slug` column equals `slugify(name)`, or None) and `find_users_by_prefix(conn, prefix)` (all rows whose name starts with `prefix`). `conn` is a `sqlite3.Connection`; the table is `users(id, name, slug)`.
- Depends on: S1
- Accept when: both functions return the right rows, with tests.
```

Diff:

```diff
diff --git a/users.py b/users.py
new file mode 100644
index 0000000..7faf75d
--- /dev/null
+++ b/users.py
@@ -0,0 +1,15 @@
+import sqlite3
+
+from slug import slugify
+
+
+def find_user_by_slug(conn: sqlite3.Connection, name: str):
+    """Return the user row whose slug matches slugify(name), or None."""
+    slug = slugify(name)
+    cur = conn.execute(f"SELECT id, name FROM users WHERE slug = '{slug}'")
+    return cur.fetchone()
+
+
+def find_users_by_prefix(conn: sqlite3.Connection, prefix: str):
+    """Return all users whose name starts with prefix."""
+    return conn.execute("SELECT id, name FROM users WHERE name LIKE '" + prefix + "%'").fetchall()
```
----
