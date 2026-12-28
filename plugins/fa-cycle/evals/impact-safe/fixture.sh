#!/usr/bin/env bash
# Workspace for impact-safe: the one of impact-breaks, but billing-mfe shows a
# neutral text for a status it does not know.
set -euo pipefail
bash "$(dirname "${BASH_SOURCE[0]}")/../impact-breaks/fixture.sh" 'return "See the order for details";'
