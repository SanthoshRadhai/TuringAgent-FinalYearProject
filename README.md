# Tool-call-agent

Pentesting agent toolkit in three layers:

| Module | Package | Role |
|--------|---------|------|
| 1 | [FrameView](README.md#module-1--frameview) | Local framework knowledge base (ATT&CK, WSTG, Nuclei, …) |
| 2 | [toolcall](toolcall/README.md) | Knowledge MCP + registry + DMontgomery pentest sidecar wiring |
| 3 | [agent](agent/README.md) | OpenClaude + **remote Ollama** + local MCP integration |

```
This device:  OpenClaude  →  knowledge-mcp / pentest-mcp / frameview
Remote GPU:   Ollama      →  ornith:35b, gpt-oss:20b, …
```

## Install

```bash
cd Tool-call-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Optional scanner sidecar
npm install -g pentest-mcp

# Agent harness (if needed)
npm install -g @gitlawb/openclaude
```

## Module 1 — FrameView

```bash
frameview sync
frameview search "sql injection" -f nuclei,wstg
frameview show attack:T1059.001
frameview tui
```

Data: `~/.frameview/` (`FRAMEVIEW_HOME` to override).

## Module 2 — toolcall

Full guide: **[toolcall/README.md](toolcall/README.md)**

```bash
toolcall sync
toolcall doctor
toolcall tldr nmap
toolcall mcp serve          # only via MCP hosts — not interactive terminals
toolcall example-mcp-config
```

## Module 3 — agent (OpenClaude + remote Ollama)

Full guide: **[agent/README.md](agent/README.md)**

```bash
cp .env.example .env        # set OPENAI_BASE_URL to your remote Ollama /v1
chmod +x agent/scripts/*.sh
./agent/scripts/doctor-agent.sh
./agent/scripts/launch.sh
```

Project MCP config: [`.mcp.json`](.mcp.json) · instructions: [`CLAUDE.md`](CLAUDE.md)

## Tests

```bash
pytest -q
```
