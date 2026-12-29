"""Decide whether a step needs the security reviewer (S14, K10).

Usage (run from the repo root):
  python3 security_scope.py <plan.md>                    the step's uncommitted changes
  python3 security_scope.py <plan.md> <old-tree> <new-tree>   a fix diff between two snapshots

Applies fixed path and keyword rules to the changed files and to the lines the
change adds. Prints one `SECURITY: <rule>: <path>[:<line>] <match>` line per hit
and exits 1 if there are any; else prints `SECURITY: skip` and exits 0.

Rules:
- path: secret files (.env, keys, certificates), auth/session/crypto/permission
  code, web entry points (routes, controllers, handlers, api/), deployment and
  CI config, dependency manifests (unsafe dependencies), and the plan's
  `Security paths:` globs.
- secret: added lines that look like a hardcoded credential, in any file.
- sink: added lines in code files that call injection or deserialization sinks
  (SQL, shell, eval, pickle, innerHTML, ...), touch auth checks, weak crypto, or
  turn TLS verification off.

The plan and its own decisions file are ignored; other plans' decisions files
are checked like any other file. The rules err towards calling the
reviewer: a needless security review costs a little, a missed one costs more.
"""
import fnmatch
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from phase import side_files  # noqa: E402
from shared import git  # noqa: E402
from tripwires import MANIFESTS, MANIFEST_GLOBS, changed_files, git_names  # noqa: E402

MAX_HITS = 20
MAX_FILE = 1_000_000

PATH_RULES = [
    ("secret-file", re.compile(
        r"(^|/)(\.env(\.[^/]*)?|[^/]*\.(pem|key|p12|pfx|jks|keystore|crt|cer)|id_(rsa|dsa|ecdsa|ed25519)[^/]*"
        r"|\.npmrc|\.pypirc|\.netrc|[^/]*credential[^/]*|[^/]*secret[^/]*)$", re.I)),
    # whole words between separators (user_auth.py, auth/, login-form.js) or CamelCase parts (AuthService.ts)
    ("auth-code", re.compile(
        r"(?i:(^|[/_.\-])(auth[nz]?|authenticat\w*|authori[sz]\w*|log[io]n|logout|sign[_-]?(in|up)|sessions?"
        r"|passwords?|passwd|permissions?|acls?|rbac|oauth2?|jwt|tokens?|crypto\w*|security|middlewares?"
        r"|guards?|polic(y|ies))(?=[/_.\-]|$))"
        r"|(^|[a-z/_.\-])(Auth|Login|Logout|Session|Password|Permission|Oauth|OAuth|Jwt|JWT|Token|Crypto|Security"
        r"|Middleware|Guard|Policy)(?=[A-Z_.\-/]|$|s\b)")),
    ("entry-point", re.compile(r"(^|/)(routes?|controllers?|handlers?|endpoints?|api|views|graphql)(/|\.|$)", re.I)),
    ("deploy-config", re.compile(
        r"(^|/)(Dockerfile[^/]*|docker-compose[^/]*|compose\.ya?ml|\.github/workflows/.*|\.gitlab-ci\.yml"
        r"|Jenkinsfile|[^/]*\.tf|[^/]*\.tfvars|nginx[^/]*\.conf|\.htaccess|web\.config)$", re.I)),
]

SECRET_RULES = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"://[^/\s:@'\"]+:[^/\s@'\"]+@"),  # credentials in a URL
    re.compile(r"(?i)(passw(or)?d|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|private[_-]?key"
               r"|client[_-]?secret|token)['\"]?\s*[:=]\s*['\"][^'\"\s]{6,}['\"]"),
]

SINK_RULES = [
    re.compile(r"(?i)\b(select\b.+\bfrom|insert\s+into|delete\s+from|update\s+\w+\s+set|drop\s+table)\b"),
    re.compile(r"\.(execute|executemany|executescript|raw|query)\s*\("),
    re.compile(r"\b(subprocess|os\.system|os\.popen|child_process|Runtime\.getRuntime|Process\.Start|shell_exec)\b"),
    re.compile(r"shell\s*=\s*True"),
    re.compile(r"(?<![\w.])(eval|exec)\s*\("),
    re.compile(r"\b(pickle|cPickle|marshal|shelve)\.loads?\b|\byaml\.(unsafe_)?load\s*\(|ObjectInputStream|BinaryFormatter"),
    re.compile(r"innerHTML|dangerouslySetInnerHTML|\bmark_safe\b|\|\s*safe\b|v-html"),
    re.compile(r"(?i)verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify|CERT_NONE"),
    re.compile(r"(?i)\b(md5|sha1)\b|\brandom\.(random|randint|choice)\b.*(token|secret|key|password)"),
    re.compile(r"(?i)@(login_required|permission_required|requires_auth|authorize|roles_allowed|PreAuthorize)\b"
               r"|\b(is_admin|is_superuser|has_permission|check_permission|authenticate)\s*\("),
    re.compile(r"(?i)\bjwt\.(encode|decode)|\bbcrypt\b|\bhashlib\b|\bhmac\b|Access-Control-Allow-Origin"),
]

DOC_EXT = (".md", ".txt", ".rst", ".adoc")


ESCAPES = {b"a": b"\a", b"b": b"\b", b"t": b"\t", b"n": b"\n", b"v": b"\v", b"f": b"\f", b"r": b"\r"}


def diff_name(text):
    """The file name in the text after `+++ `: git quotes names with non-ASCII or special
    characters, and ends a name that has a space with a tab."""
    if not text.startswith('"'):
        return text[:-1] if text.endswith("\t") else text

    def char(m):
        c = m.group(1)
        return bytes([int(c, 8)]) if len(c) == 3 else ESCAPES.get(c, c)

    raw = text.rstrip("\t")[1:-1].encode("utf-8")
    return re.sub(rb"\\([0-7]{3}|.)", char, raw).decode("utf-8", errors="replace")


def added_lines(diff_text):
    """Yield (path, line_no, text) for each added line of a -U0 unified diff."""
    path, line = None, 0
    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            target = diff_name(raw[4:])
            path = None if target == "/dev/null" else target[2:] if target.startswith("b/") else target
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line = int(m.group(1)) if m else 0
        elif raw.startswith("+") and path:
            yield path, line, raw[1:]
            line += 1


def collect(old=None, new=None, renames=True):
    """Return (changed paths, added lines) for the step, or for old..new.

    renames=False also lists the old name of each file the step renamed.
    """
    if old:
        files = git_names("diff", "--name-only", old, new)
        lines = list(added_lines(git("diff", "-U0", "--no-color", old, new)))
        return sorted(f.replace("\\", "/") for f in files), lines
    lines = list(added_lines(git("diff", "-U0", "--no-color", "HEAD")))
    seen = {p for p, _, _ in lines}
    for path in git_names("ls-files", "--others", "--exclude-standard"):
        if path in seen or not os.path.isfile(path) or os.path.getsize(path) > MAX_FILE:
            continue
        with open(path, encoding="utf-8", errors="replace") as f:
            for no, text in enumerate(f, 1):
                lines.append((path, no, text.rstrip("\n")))
    return changed_files(renames), lines


def security_globs(plan_text):
    m = re.search(r"^- Security paths:\s*(.+)$", plan_text, re.MULTILINE)
    if not m:
        return []
    return [g.strip().strip("`") for g in m.group(1).split(",") if g.strip()]


def glob_match(path, pattern):
    return fnmatch.fnmatch(path, pattern.replace("**/", "*").replace("/**", "/*"))


def path_rule(path, extra):
    """The name of the first path rule that flags path, or None. extra: the plan's `Security paths:` globs."""
    name = path.rsplit("/", 1)[-1]
    if name in MANIFESTS or any(fnmatch.fnmatch(name, g) for g in MANIFEST_GLOBS):
        return "dependency"
    if any(glob_match(path, g) for g in extra):
        return "security-path"
    for rule, rx in PATH_RULES:
        if rx.search(path):
            return rule
    return None


def scan(plan_path, old=None, new=None, renames=True):
    with open(plan_path, encoding="utf-8") as f:
        extra = security_globs(f.read())
    own = {paths.rel(p) for p in side_files(plan_path)}

    def ignored(path):
        return path in own

    files, lines = collect(old, new, renames)
    hits = []
    for path in files:
        if ignored(path):
            continue
        rule = path_rule(path, extra)
        if rule:
            hits.append((rule, path, ""))
    for path, no, text in lines:
        path = path.replace("\\", "/")
        if ignored(path):
            continue
        where = f"{path}:{no}"
        if any(rx.search(text) for rx in SECRET_RULES):
            hits.append(("secret", where, text.strip()[:80]))
        elif not path.lower().endswith(DOC_EXT) and any(rx.search(text) for rx in SINK_RULES):
            hits.append(("sink", where, text.strip()[:80]))
    return hits


def main():
    args = sys.argv[1:]
    if len(args) not in (1, 3):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        sys.exit(2)
    hits = scan(*args)
    for rule, where, text in hits[:MAX_HITS]:
        print(f"SECURITY: {rule}: {where} {text}".rstrip())
    if len(hits) > MAX_HITS:
        print(f"SECURITY: ... and {len(hits) - MAX_HITS} more")
    if not hits:
        print("SECURITY: skip")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows code page can't print every file name
    main()
