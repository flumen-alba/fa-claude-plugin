#!/usr/bin/env bash
# Workspace for the explorer case: a small repo whose step should reuse an existing helper.
set -euo pipefail
mkdir -p textkit tests
cat > textkit/__init__.py <<'PY'
PY
cat > textkit/strings.py <<'PY'
"""String helpers shared by the whole package."""

ELLIPSIS = "\u2026"


def ellipsize(text, width):
    """Cut text to at most width characters, ending with an ellipsis when cut."""
    if width < 1:
        raise ValueError("width must be at least 1")
    if len(text) <= width:
        return text
    return text[: width - 1] + ELLIPSIS
PY
cat > textkit/titles.py <<'PY'
"""Title formatting."""


def title_case(text):
    return " ".join(w.capitalize() for w in text.split())
PY
cat > tests/__init__.py <<'PY'
PY
cat > tests/test_titles.py <<'PY'
import unittest

from textkit import titles


class TitleCaseTest(unittest.TestCase):
    def test_words(self):
        self.assertEqual(titles.title_case("hello  world"), "Hello World")
PY
cat > plan.md <<'PLAN'
# 0001 — Short titles

- Status: In progress
- Verify: `python3 -m unittest discover -s tests -t .`

## Phase 1 — Titles

### [~] S1. Short title

- Add `short_title(text)` to `textkit/titles.py`: title-case the text, then shorten it to at most 20 characters, ending with an ellipsis when it was cut.
- Interfaces:
  - Produces: `short_title(text: str) -> str`
- Accept when: `short_title("the quick brown fox jumps")` returns a 20-character string ending in an ellipsis, and tests cover a title that fits and one that is cut.
PLAN
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "init"
