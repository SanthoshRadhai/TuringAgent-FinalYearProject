# Agent layer (Module 3) — OpenClaude + remote Ollama + local MCP

This folder wires a **pentest agent** on top of FrameView + toolcall:

| Piece | Where it runs |
|-------|----------------|
| **OpenClaude** | This device (REPL, tool loop, permissions) |
| **knowledge-mcp / pentest-mcp** | This device (stdio MCP) |
| **Ollama models** | **Remote** GPU server (any tags you pull) |

Your machine already has OpenClaude configured with remote Ollama-style `/v1` and model **`ornith:35b`**. This pack makes the Tool-call-agent project the default workspace with MCP + pentest instructions.

---

## Architecture

```
Operator
   └─ openclaude  (this device)
         ├─ HTTP  →  remote Ollama (/v1)   e.g. ornith:35b, gpt-oss:20b
         ├─ stdio →  toolcall mcp serve    (knowledge)
         └─ stdio →  pentest-mcp           (DMontgomery40)
```

---

## One-time setup

### 1. Python tools (this device)

```bash
cd Tool-call-agent
source .venv/bin/activate
pip install -e .
toolcall sync
frameview sync   # if needed
```

### 2. Pentest sidecar (this device)

```bash
npm install -g pentest-mcp   # Node 22.7.5+
```

### 3. Remote Ollama

On the GPU host, pull models and expose an OpenAI-compatible endpoint (ngrok, VPN, or SSH tunnel), e.g.:

```bash
ollama pull ornith:35b
ollama pull gpt-oss:20b
```

On **this** device, copy env template:

```bash
cp .env.example .env
# set OPENAI_BASE_URL=https://YOUR-REMOTE-HOST/v1
# set OPENAI_MODEL=ornith:35b
```

Or keep using OpenClaude `/provider` (your saved Ollama profile).

### 4. OpenClaude

```bash
npm install -g @gitlawb/openclaude   # if needed
```

Project files already included:

| File | Purpose |
|------|---------|
| [`.mcp.json`](../.mcp.json) | Registers `knowledge` + `pentest` MCP servers |
| [`CLAUDE.md`](../CLAUDE.md) | Always-on pentest agent instructions |
| [`.claude/settings.json`](../.claude/settings.json) | Default model + env + permission hints |
| [`.env.example`](../.env.example) | Remote Ollama URL / model tags |

---

## Launch

```bash
chmod +x agent/scripts/*.sh
./agent/scripts/doctor-agent.sh
./agent/scripts/launch.sh
```

Inside the session:

- `/mcp` — **enable/connect** `knowledge` and `pentest` (accept trust prompt if asked)
- Confirm tools appear as `mcp__knowledge__tldr`, `mcp__knowledge__frameview_search`, etc. — **not** bare `tldr`
- `/provider` — confirm remote Ollama / model  
- `/smartroute` — optional simple=`gpt-oss:20b` vs strong=`ornith:35b` (see [settings.example.json](openclaude/settings.example.json))  
- Ask: *“Use mcp__knowledge__tldr for nmap”* or *“Search FrameView for SQL injection WSTG tests”*

---

## Model roles

| Role | Suggested tag | Use |
|------|---------------|-----|
| Parse / simple | `gpt-oss:20b` | Summarize tool output, trivial turns |
| Reason / strong | `ornith:35b` | Planning, methodology, tool choice |
| Generate | `ornith:35b` | Reports (`agent/skills/report.md`) |

Pull whatever you want on the remote server; change tags in `.env` / `/model` / smart routing.

Large context (this device → remote):

```bash
export OPENCLAUDE_OLLAMA_NUM_CTX=65536
```

---

## Skills (prompts)

| File | When |
|------|------|
| [skills/recon.md](skills/recon.md) | Attack surface / recon |
| [skills/web-app-test.md](skills/web-app-test.md) | Web app methodology |
| [skills/report.md](skills/report.md) | Finding writeups |

Paste or reference these in chat, or keep them as operator checklists.

---

## Safety

- Knowledge MCP is read-only.  
- Pentest MCP can run real scanners — **authorized targets only**; settings ask before `pentest` tools.  
- Do not expose remote Ollama to the public internet without auth; prefer VPN or SSH tunnel.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `toolcall mcp serve` JSON errors in a terminal | Normal — only hosts should spawn it |
| MCP tools missing | Run from this repo so `.mcp.json` loads; check `/mcp` |
| Model unreachable | `./agent/scripts/doctor-agent.sh`; check ngrok/VPN/tunnel |
| Wrong model | `/model ornith:35b` or set `OPENAI_MODEL` in `.env` |
| **`pentest` MCP fails after reboot** | `.mcp.json` must use absolute wrappers (already set). Restart OpenClaude. Ensure Node still at `~/.nvm/versions/node/v22.23.1`. Reinstall: `npm install -g pentest-mcp` |
| **Missing nuclei/subfinder/httpx** | On Kali: `sudo apt install nuclei subfinder httpx-toolkit`. Note: `/usr/bin/httpx` is often **Python** httpx — install `httpx-toolkit` (wrapper maps it for pentest-mcp) |
| **john not found** | Install `john` and ensure `/usr/sbin` is on PATH (wrapper includes it) |
| **MCP connected but model says tldr missing** | Deferred ToolSearch. Set `ENABLE_TOOL_SEARCH=false` (already in launch.sh / .env). Restart via `./agent/scripts/launch.sh`. Verify: `openclaude mcp list` shows knowledge ✓ Connected |
| **Verify MCP end-to-end** | `openclaude mcp list` · `openclaude mcp doctor knowledge` · or `ENABLE_TOOL_SEARCH=false ./agent/scripts/launch.sh` then ask for `mcp__knowledge__tldr` |
