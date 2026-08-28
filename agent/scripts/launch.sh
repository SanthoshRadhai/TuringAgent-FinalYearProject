#!/usr/bin/env bash
# launch.sh — start OpenClaude in this repo with remote Ollama env + local MCP
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
  echo "Loaded $ROOT/.env"
else
  echo "No .env found — using ~/.openclaude.json provider profile if configured."
  echo "Tip: cp .env.example .env  # and set OPENAI_BASE_URL to your remote Ollama /v1 URL"
fi

# Defaults aligned with this project's known remote setup
export OPENAI_API_KEY="${OPENAI_API_KEY:-ollama}"
export OPENAI_MODEL="${OPENAI_MODEL:-ornith:35b}"
export OPENCLAUDE_OLLAMA_NUM_CTX="${OPENCLAUDE_OLLAMA_NUM_CTX:-65536}"
export TOOLCALL_HOME="${TOOLCALL_HOME:-$HOME/.toolcall}"
export FRAMEVIEW_HOME="${FRAMEVIEW_HOME:-$HOME/.frameview}"

# Critical for local/medium models (ornith:35b): do NOT defer MCP tools behind ToolSearch.
# Without this, mcp__knowledge__* tools look "missing" until ToolSearch select: — which weak models often skip.
export ENABLE_TOOL_SEARCH="${ENABLE_TOOL_SEARCH:-false}"

# If OPENAI_BASE_URL is set, prefer OpenAI-compatible path (works for remote Ollama /v1)
if [[ -n "${OPENAI_BASE_URL:-}" ]]; then
  export CLAUDE_CODE_USE_OPENAI="${CLAUDE_CODE_USE_OPENAI:-1}"
fi

if ! command -v openclaude >/dev/null 2>&1; then
  echo "openclaude not found. Install: npm install -g @gitlawb/openclaude"
  exit 1
fi

if ! command -v toolcall >/dev/null 2>&1; then
  echo "toolcall not found. From repo: source .venv/bin/activate && pip install -e ."
  exit 1
fi

echo "Starting OpenClaude in $ROOT"
echo "  model: ${OPENAI_MODEL}"
echo "  base:  ${OPENAI_BASE_URL:-"(from /provider profile)"}"
echo "  MCP:   .mcp.json (knowledge + pentest)"
echo "  ctx:   OPENCLAUDE_OLLAMA_NUM_CTX=$OPENCLAUDE_OLLAMA_NUM_CTX"
echo "  tools: ENABLE_TOOL_SEARCH=$ENABLE_TOOL_SEARCH (false = MCP tools always visible)"
echo

# Pass absolute mcp config so OpenClaude does not try to parse ".mcp.json" as JSON
exec openclaude --mcp-config "$ROOT/.mcp.json" "$@"
