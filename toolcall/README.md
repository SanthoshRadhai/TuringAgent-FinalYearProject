# toolcall

LLM-agnostic **knowledge MCP hub** for pentesting agents. Exposes read-only tools (tldr, cheatsheets, explain-shell, FrameView, MCP registry) over stdio so any host can use them — Cursor, Claude Desktop, OpenClaude, or a custom Ollama agent.

Live scanning is **not** implemented here. Use the **DMontgomery40/pentest-mcp** sidecar for nmap, nuclei, ffuf, and related tools.

---

## What it provides

| Layer | Role |
|-------|------|
| **knowledge-mcp** | Our MCP server (`toolcall mcp serve`) |
| **Local corpora** | tldr-pages, cheat.sheets, OWASP Cheat Sheet Series |
| **FrameView bridge** | Search/show/related over your indexed frameworks |
| **Registry client** | Discover other MCP servers from the official registry |
| **pentest-mcp** | External sidecar — [DMontgomery40/pentest-mcp](https://github.com/DMontgomery40/pentest-mcp) |

Tools do not depend on a single LLM provider.

---

## Install

From the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

This installs two CLIs: `frameview` and `toolcall`.

### Optional: pentest sidecar

```bash
# Node.js 22.7.5+
npm install -g pentest-mcp
```

Authorized targets only.

---

## Quick start

```bash
# 1. Sync knowledge corpora (offline after this)
toolcall sync

# 2. Ensure FrameView index exists (Module 1)
frameview sync

# 3. Health check
toolcall doctor

# 4. Try local helpers
toolcall tldr nmap
toolcall cheatsheet curl
toolcall explain "nmap -sV -p 80 target | tee out"

### 5. Run MCP server (stdio — for hosts, not your terminal)

```bash
# Correct: spawned by Cursor / Claude Desktop / Inspector
toolcall mcp serve

# If you run this in an interactive shell and press Enter, you will see
# JSON parse errors — that is expected. Use a host config instead:
toolcall example-mcp-config
```

---

## CLI reference

| Command | Description |
|---------|-------------|
| `toolcall sync` | Clone/update tldr, cheat.sheets, OWASP CheatSheetSeries |
| `toolcall sync -c tldr` | Sync one corpus |
| `toolcall doctor` | Check corpora, FrameView DB, Node, pentest-mcp |
| `toolcall mcp serve` | Start **knowledge-mcp** on stdio |
| `toolcall registry search <q>` | Search official MCP registry |
| `toolcall registry show <name>` | Server metadata + launch hint |
| `toolcall tldr <cmd>` | Print a tldr page |
| `toolcall cheatsheet <topic>` | Print a cheat.sheet |
| `toolcall explain "<cmd>"` | Explain a shell pipeline |
| `toolcall example-mcp-config` | Print host MCP JSON |
| `toolcall config-path` | Show `TOOLCALL_HOME` paths |
| `toolcall version` | Package version |

---

## MCP tools (`knowledge-mcp`)

All tools are **read-only** (no shell execution for scanning).

### Knowledge

| Tool | Arguments | Purpose |
|------|-----------|---------|
| `tldr` | `command`, `platform?` | Local tldr page |
| `tldr_search` | `query`, `limit?` | Search tldr pages |
| `cheatsheet` | `topic` | UNIX/cmd sheet from cheat.sheets |
| `owasp_cheatsheet` | `name_or_query` | OWASP Cheat Sheet Series |
| `cheatsheet_search` | `query`, `source?`, `limit?` | Search cheat + OWASP (`source`: `cheat` / `owasp` / `all`) |
| `explain_shell` | `command` | bashlex AST + local tldr/man flag hints (unknown flags marked, not invented) |

### FrameView

| Tool | Arguments | Purpose |
|------|-----------|---------|
| `frameview_search` | `query`, `frameworks?`, `limit?` | FTS over ATT&CK, Nuclei, WSTG, … |
| `frameview_show` | `doc_id` | Full document JSON |
| `frameview_related` | `doc_id`, `limit?` | Crosswalk links |
| `frameview_export` | `doc_id` | Markdown pack for agent context |
| `frameview_stats` | — | Index counts |

### Registry

| Tool | Arguments | Purpose |
|------|-----------|---------|
| `registry_search` | `query`, `limit?` | Official registry search |
| `registry_get` | `server_name` | Metadata + suggested launch config |

---

## Host configuration

Dual-server setup (knowledge + pentest):

```json
{
  "mcpServers": {
    "knowledge": {
      "command": "toolcall",
      "args": ["mcp", "serve"],
      "env": {
        "TOOLCALL_HOME": "/home/YOU/.toolcall",
        "FRAMEVIEW_HOME": "/home/YOU/.frameview"
      }
    },
    "pentest": {
      "command": "pentest-mcp",
      "args": []
    }
  }
}
```

Also see [`examples/mcp-host-config.json`](../examples/mcp-host-config.json) and:

```bash
toolcall example-mcp-config
```

Use **absolute paths** for `command` if the host does not inherit your shell `PATH`.

---

## Data layout

```
~/.toolcall/                 # or $TOOLCALL_HOME
  config.toml
  sources/
    tldr/                    # github.com/tldr-pages/tldr
    cheat.sheets/            # github.com/chubin/cheat.sheets
    owasp-cheatsheets/       # github.com/OWASP/CheatSheetSeries
  cache/
```

FrameView DB (separate):

```
~/.frameview/frameview.db    # or $FRAMEVIEW_HOME
```

| Env var | Default | Meaning |
|---------|---------|---------|
| `TOOLCALL_HOME` | `~/.toolcall` | Config + corpora |
| `FRAMEVIEW_HOME` | `~/.frameview` | Framework index used by frameview_* tools |

---

## Architecture

```
MCP Host (Cursor / OpenClaude / …)
    │
    ├─ knowledge-mcp  ← toolcall mcp serve
    │     ├─ tldr / cheatsheets / explain_shell
    │     ├─ frameview_*  → ~/.frameview/frameview.db
    │     └─ registry_*   → registry.modelcontextprotocol.io
    │
    └─ pentest-mcp    ← DMontgomery40 (nmap, nuclei, ffuf, …)
```

---

## Upstream repositories

| Repo | Use |
|------|-----|
| [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | tldr corpus |
| [chubin/cheat.sheets](https://github.com/chubin/cheat.sheets) | Command cheatsheets |
| [OWASP/CheatSheetSeries](https://github.com/OWASP/CheatSheetSeries) | AppSec cheatsheets |
| [idank/bashlex](https://github.com/idank/bashlex) | Shell AST for explain_shell |
| [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) | MCP server SDK |
| [modelcontextprotocol/registry](https://github.com/modelcontextprotocol/registry) | Official MCP registry API |
| [DMontgomery40/pentest-mcp](https://github.com/DMontgomery40/pentest-mcp) | Primary pentest sidecar |

---

## Safety

- **knowledge-mcp** does not run network scans or exploits.
- **explain_shell** only cites local tldr/man text; it does not invent flag meanings.
- **pentest-mcp** can run real offensive tools — use only on systems you are authorized to test.
- Prefer host-level approval / allowlists for the pentest server.

---

## Development

```bash
pytest -q tests/test_toolcall.py
```

Package entrypoint: `toolcall.cli.app:app`  
MCP entrypoint: `toolcall.mcp.server:run_stdio`
