#!/usr/bin/env bash
# Robust launcher for knowledge-mcp (venv + absolute python).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TOOLCALL="${TOOLCALL_BIN:-$ROOT/.venv/bin/toolcall}"

if [[ ! -x "$TOOLCALL" ]]; then
  echo "knowledge-mcp wrapper: toolcall not found at $TOOLCALL" >&2
  echo "Fix: cd $ROOT && source .venv/bin/activate && pip install -e ." >&2
  exit 127
fi

export TOOLCALL_HOME="${TOOLCALL_HOME:-$HOME/.toolcall}"
export FRAMEVIEW_HOME="${FRAMEVIEW_HOME:-$HOME/.frameview}"
export PATH="$(dirname "$TOOLCALL"):$PATH"

exec "$TOOLCALL" mcp serve
