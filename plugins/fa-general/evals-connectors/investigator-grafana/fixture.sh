#!/usr/bin/env bash
# Workspace for investigator-grafana: the one of investigator-known-cause.
set -euo pipefail
bash "$(dirname "${BASH_SOURCE[0]}")/../../evals/investigator-known-cause/fixture.sh"
