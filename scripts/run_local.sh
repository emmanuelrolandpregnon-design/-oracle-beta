#!/usr/bin/env bash
set -euo pipefail

ORACLE_REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ORACLE_REPO_ROOT"
export PYTHONPATH="$ORACLE_REPO_ROOT/packages/simulation_core:$ORACLE_REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export ORACLE_HOST="${ORACLE_HOST:-127.0.0.1}"
exec python3 -m apps.api.server "$@"

