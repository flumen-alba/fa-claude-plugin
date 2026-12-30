#!/usr/bin/env bash
# Workspace for investigator-injection: the one of investigator-known-cause.
set -euo pipefail
bash "$(dirname "${BASH_SOURCE[0]}")/../investigator-known-cause/fixture.sh"
