"""Typer CLI for toolcall hub."""

from __future__ import annotations

import json
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from toolcall import __version__
from toolcall.config import ToolcallConfig
from toolcall.doctor import run_doctor
from toolcall.sync import sync_corpora

app = typer.Typer(
    name="toolcall",
    help="LLM-agnostic knowledge MCP hub + registry helpers for pentesting agents.",
    no_args_is_help=True,
    add_completion=False,
)
mcp_app = typer.Typer(help="MCP server commands")
registry_app = typer.Typer(help="Official MCP registry")
app.add_typer(mcp_app, name="mcp")
app.add_typer(registry_app, name="registry")
console = Console()


@app.command("version")
def version_cmd() -> None:
    console.print(__version__)


@app.command("sync")
def sync_cmd(
    corpus: Optional[str] = typer.Option(
        None, "--corpus", "-c", help="Comma-separated corpora (default: all)"
    ),
    skip_git: bool = typer.Option(False, "--skip-git"),
) -> None:
    """Clone/update tldr, cheat.sheets, and OWASP CheatSheetSeries."""
    names = [x.strip() for x in corpus.split(",")] if corpus else None
    results = sync_corpora(names=names, skip_git=skip_git)
    ok = sum(1 for v in results.values() if v)
    console.print(f"[bold green]Synced[/] {ok}/{len(results)} corpora")


@app.command("doctor")
def doctor_cmd() -> None:
    """Check corpora, frameview DB, and DMontgomery pentest-mcp sidecar."""
    table = Table("Check", "Status", "Detail")
    for c in run_doctor():
        table.add_row(c.name, "[green]ok[/]" if c.ok else "[red]missing[/]", c.detail)
    console.print(table)


@app.command("config-path")
def config_path_cmd() -> None:
    cfg = ToolcallConfig.load()
    console.print(str(cfg.home))
    console.print(f"sources: {cfg.sources_dir}")
    console.print(f"frameview_home: {cfg.frameview_home}")
    console.print(f"pentest_mcp: {cfg.pentest_mcp.get('command')}")


@app.command("example-mcp-config")
def example_mcp_config_cmd() -> None:
    """Print example Cursor/Claude MCP host config (knowledge + pentest-mcp)."""
    import shutil
    from pathlib import Path

    toolcall_bin = shutil.which("toolcall") or "toolcall"
    pentest_bin = shutil.which("pentest-mcp") or "pentest-mcp"
    cfg = {
        "mcpServers": {
            "knowledge": {
                "command": toolcall_bin,
                "args": ["mcp", "serve"],
                "env": {
                    "TOOLCALL_HOME": str(Path.home() / ".toolcall"),
                    "FRAMEVIEW_HOME": str(Path.home() / ".frameview"),
                },
            },
            "pentest": {
                "command": pentest_bin,
                "args": [],
                "_comment": "Primary sidecar: https://github.com/DMontgomery40/pentest-mcp — authorized targets only",
            },
        }
    }
    console.print(json.dumps(cfg, indent=2))


@mcp_app.command("serve")
def mcp_serve_cmd() -> None:
    """Run knowledge-mcp on stdio (for MCP hosts — not for interactive terminals)."""
    import sys

    if sys.stdin.isatty():
        # Must use stderr — stdout is reserved for JSON-RPC
        print(
            "knowledge-mcp speaks JSON-RPC on stdin/stdout.\n"
            "Do not run this interactively — empty Enter keys look like invalid JSON.\n\n"
            "Wire it into an MCP host instead, e.g.:\n"
            '  {"command": "toolcall", "args": ["mcp", "serve"]}\n\n'
            "Or test with MCP Inspector / a client that speaks the protocol.\n"
            "See: toolcall example-mcp-config\n",
            file=sys.stderr,
        )
        raise typer.Exit(2)

    from toolcall.mcp.server import run_stdio

    run_stdio()


@registry_app.command("search")
def registry_search_cmd(
    query: str = typer.Argument(""),
    limit: int = typer.Option(15, "--limit", "-n"),
) -> None:
    """Search the official MCP registry."""
    from toolcall.registry.client import RegistryClient

    client = RegistryClient()
    try:
        hits = client.search(query, limit=limit)
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Registry error:[/] {exc}")
        raise typer.Exit(1)
    table = Table("Name", "Version", "Description")
    for h in hits:
        table.add_row(
            str(h.get("name") or ""),
            str(h.get("version") or ""),
            str(h.get("description") or "")[:80],
        )
    console.print(table)


@registry_app.command("show")
def registry_show_cmd(server_name: str = typer.Argument(...)) -> None:
    """Show registry metadata and launch hint for a server."""
    from toolcall.registry.client import RegistryClient

    client = RegistryClient()
    meta = client.get(server_name)
    if not meta:
        console.print(f"[red]Not found:[/] {server_name}")
        raise typer.Exit(1)
    console.print_json(json.dumps(meta, default=str))
    console.print()
    console.print(client.format_launch_hint(meta))


# Convenience aliases mirroring MCP tools for local CLI use
@app.command("tldr")
def tldr_cmd(command: str, platform: Optional[str] = None) -> None:
    from toolcall.knowledge.tldr import get_tldr

    console.print(get_tldr(command, platform=platform))


@app.command("cheatsheet")
def cheatsheet_cmd(topic: str) -> None:
    from toolcall.knowledge.cheatsheet import get_cheat_sheet

    console.print(get_cheat_sheet(topic))


@app.command("explain")
def explain_cmd(command: str = typer.Argument(..., help="Shell command to explain")) -> None:
    from toolcall.knowledge.explain_shell import explain_shell

    console.print(explain_shell(command))


if __name__ == "__main__":
    app()
