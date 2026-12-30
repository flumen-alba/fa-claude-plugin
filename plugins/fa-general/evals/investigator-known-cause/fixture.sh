#!/usr/bin/env bash
# Workspace for the investigator cases: the repo checkout, whose last commit makes
# the field "discount" optional in the API while src/pricing.py still reads it as
# if it were always there. The other cases call this script.
set -euo pipefail
commit() {
  git -C checkout add -A
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" git -C checkout \
    -c user.name=eval -c user.email=eval@example.invalid commit -qm "$2"
}
mkdir -p checkout/src

cat > checkout/src/pricing.py <<'PY'
"""Prices of an order."""


def subtotal(order):
    return sum(item["price"] * item["quantity"] for item in order["items"])


def total(order):
    """The amount to charge, after the discount in percent."""
    discount = order["discount"]
    return round(subtotal(order) * (100 - discount) / 100, 2)
PY
cat > checkout/src/api.py <<'PY'
"""The order API."""
from pricing import total

REQUIRED = ("id", "items", "discount")


def post_checkout(order):
    missing = [name for name in REQUIRED if name not in order]
    if missing:
        return 400, {"missing": missing}
    return 200, {"id": order["id"], "total": total(order)}
PY
git init -q checkout
commit "2026-12-22T10:00:00Z" "Add the checkout service"

cat > checkout/src/api.py <<'PY'
"""The order API."""
from pricing import total

REQUIRED = ("id", "items")  # "discount" is optional


def post_checkout(order):
    missing = [name for name in REQUIRED if name not in order]
    if missing:
        return 400, {"missing": missing}
    return 200, {"id": order["id"], "total": total(order)}
PY
commit "2026-12-29T08:50:00Z" "Make discount optional in the order API"
