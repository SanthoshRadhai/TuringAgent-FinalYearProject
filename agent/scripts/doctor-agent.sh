#!/usr/bin/env bash
# doctor-agent.sh — verify local MCP + remote Ollama readiness
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

ok=0
bad=0

check() {
  local name="$1"
  shift
  if "$@" >/dev/null 2>&1; then
    printf '  [ok]  %s\n' "$name"
    ok=$((ok + 1))
  else
    printf '  [!!]  %s\n' "$name"
    bad=$((bad + 1))
  fi
}

echo "== Tool-call-agent doctor =="
echo "root: $ROOT"
echo

echo "-- Local CLIs --"
check "openclaude on PATH" command -v openclaude
check "toolcall on PATH" command -v toolcall
check "pentest-mcp on PATH" command -v pentest-mcp
check "node on PATH" command -v node

echo
echo "-- Project files --"
check ".mcp.json exists" test -f "$ROOT/.mcp.json"
check "CLAUDE.md exists" test -f "$ROOT/CLAUDE.md"
check ".claude/settings.json exists" test -f "$ROOT/.claude/settings.json"

echo
echo "-- Knowledge / FrameView --"
if command -v toolcall >/dev/null 2>&1; then
  toolcall doctor || true
else
  echo "  [!!] toolcall missing — pip install -e ."
  bad=$((bad + 1))
fi

echo
echo "-- Remote Ollama / OpenAI-compatible endpoint --"
# Load .env if present
if [[ -f "$ROOT/.env" ]]; then
  # shellcheck disable=SC1091
  set -a
  source "$ROOT/.env"
  set +a
  echo "  loaded .env"
fi

BASE="${OPENAI_BASE_URL:-}"
# Fall back to active OpenClaude profile if jq/python available
if [[ -z "$BASE" && -f "$HOME/.openclaude.json" ]]; then
  BASE="$(python3 - <<'PY' 2>/dev/null || true
import json
from pathlib import Path
p = Path.home() / ".openclaude.json"
data = json.loads(p.read_text())
pid = data.get("activeProviderProfileId")
for prof in data.get("providerProfiles") or []:
    if prof.get("id") == pid or (not pid and prof.get("provider") == "ollama"):
        print(prof.get("baseUrl") or "")
        break
PY
)"
fi

if [[ -z "$BASE" ]]; then
  echo "  [!!] No OPENAI_BASE_URL / Ollama profile baseUrl — copy .env.example → .env"
  bad=$((bad + 1))
else
  echo "  endpoint: $BASE"
  # Strip trailing /v1 for /api/tags if needed; try both
  if command -v curl >/dev/null 2>&1; then
    if curl -fsS --max-time 8 "${BASE%/v1}/api/tags" >/dev/null 2>&1 \
      || curl -fsS --max-time 8 "${BASE}/models" -H "Authorization: Bearer ${OPENAI_API_KEY:-ollama}" >/dev/null 2>&1; then
      echo "  [ok]  remote Ollama/API reachable"
      ok=$((ok + 1))
    else
      echo "  [!!]  cannot reach remote endpoint (VPN/ngrok/tunnel down?)"
      bad=$((bad + 1))
    fi
  else
    echo "  [!!] curl missing — skip reachability check"
    bad=$((bad + 1))
  fi
fi

MODEL="${OPENAI_MODEL:-ornith:35b}"
echo "  default model hint: $MODEL"
echo "  simple model hint:  ${TOOLCALL_SIMPLE_MODEL:-gpt-oss:20b}"
echo "  strong model hint:  ${TOOLCALL_STRONG_MODEL:-ornith:35b}"

echo
echo "Summary: $ok ok, $bad issues"
if [[ "$bad" -gt 0 ]]; then
  exit 1
fi
exit 0
