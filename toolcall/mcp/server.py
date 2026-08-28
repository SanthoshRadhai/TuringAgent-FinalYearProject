"""knowledge-mcp FastMCP stdio server."""

from __future__ import annotations

import json
import os
from typing import Optional

from mcp.server.fastmcp import FastMCP

from toolcall.config import ToolcallConfig
from toolcall.knowledge.cheatsheet import (
    get_cheat_sheet,
    get_owasp_cheatsheet,
    search_cheatsheets,
)
from toolcall.knowledge.explain_shell import explain_shell
from toolcall.knowledge.tldr import get_tldr, search_tldr
from toolcall.registry.client import RegistryClient

mcp = FastMCP(
    "knowledge-mcp",
    instructions=(
        "Read-only knowledge tools for pentesting agents: tldr, cheatsheets, "
        "explain_shell, frameview framework search, and MCP registry discovery. "
        "For live scanning use the separate pentest-mcp sidecar (DMontgomery40)."
    ),
)


def _cfg() -> ToolcallConfig:
    return ToolcallConfig.load()


def _frame_query():
    # Ensure FrameView sees the configured home
    os.environ.setdefault("FRAMEVIEW_HOME", str(_cfg().frameview_home))
    from frameview.config import FrameViewConfig
    from frameview.query import FrameQuery

    fv = FrameViewConfig.load(_cfg().frameview_home)
    return FrameQuery(cfg=fv)


# --- tldr ---


@mcp.tool()
def tldr(command: str, platform: Optional[str] = None) -> str:
    """Get the tldr simplified man page for a command (local corpus)."""
    return get_tldr(command, platform=platform, cfg=_cfg())


@mcp.tool()
def tldr_search(query: str, limit: int = 20) -> str:
    """Search local tldr pages by command name or content."""
    hits = search_tldr(query, limit=limit, cfg=_cfg())
    return json.dumps(hits, indent=2)


# --- cheatsheets ---


@mcp.tool()
def cheatsheet(topic: str) -> str:
    """Get a UNIX/command cheatsheet from local cheat.sheets corpus."""
    return get_cheat_sheet(topic, cfg=_cfg())


@mcp.tool()
def owasp_cheatsheet(name_or_query: str) -> str:
    """Get an OWASP Cheat Sheet by name or search query (local corpus)."""
    return get_owasp_cheatsheet(name_or_query, cfg=_cfg())


@mcp.tool()
def cheatsheet_search(query: str, source: Optional[str] = None, limit: int = 15) -> str:
    """Search cheat.sheets and/or OWASP cheatsheets. source: cheat|owasp|all."""
    hits = search_cheatsheets(query, source=source, limit=limit, cfg=_cfg())
    return json.dumps(hits, indent=2)


# --- explain shell ---


@mcp.tool(name="explain_shell")
def explain_shell_tool(command: str) -> str:
    """Explain a shell command using bashlex + local tldr/man (no invented flags)."""
    return explain_shell(command, cfg=_cfg())


# --- frameview ---


@mcp.tool()
def frameview_search(query: str, frameworks: Optional[str] = None, limit: int = 25) -> str:
    """Search FrameView indexed frameworks. frameworks: comma-separated filter."""
    q = _frame_query()
    fws = [x.strip() for x in frameworks.split(",")] if frameworks else None
    docs = q.search(query, frameworks=fws, limit=limit)
    rows = [
        {"id": d.id, "framework": d.framework, "kind": d.kind, "title": d.title}
        for d in docs
    ]
    return json.dumps(rows, indent=2)


@mcp.tool()
def frameview_show(doc_id: str) -> str:
    """Show one FrameView document by id (e.g. attack:T1059.001)."""
    doc = _frame_query().show(doc_id)
    if not doc:
        return f"Not found: {doc_id}"
    return json.dumps(doc.to_dict(), indent=2)


@mcp.tool()
def frameview_related(doc_id: str, limit: int = 40) -> str:
    """List crosswalk related documents for a FrameView id."""
    doc, rels = _frame_query().related(doc_id, limit=limit)
    if not doc:
        return f"Not found: {doc_id}"
    rows = [
        {
            "rel": link.rel,
            "id": target.id if target else link.target_id,
            "title": target.title if target else None,
        }
        for link, target in rels
    ]
    return json.dumps({"doc": doc.id, "related": rows}, indent=2)


@mcp.tool()
def frameview_export(doc_id: str) -> str:
    """Export a FrameView document (and related links) as markdown."""
    text = _frame_query().export_markdown(doc_id)
    return text or f"Not found: {doc_id}"


@mcp.tool()
def frameview_stats() -> str:
    """FrameView index statistics."""
    return json.dumps(_frame_query().stats(), indent=2)


# --- registry ---


@mcp.tool()
def registry_search(query: str, limit: int = 20) -> str:
    """Search the official MCP registry for servers."""
    client = RegistryClient(cfg=_cfg())
    try:
        hits = client.search(query, limit=limit)
    except Exception as exc:  # noqa: BLE001
        return f"Registry error: {exc}"
    # Drop raw blobs for readability
    slim = [
        {"name": h.get("name"), "description": h.get("description"), "version": h.get("version")}
        for h in hits
    ]
    return json.dumps(slim, indent=2)


@mcp.tool()
def registry_get(server_name: str) -> str:
    """Get metadata and a suggested launch config for an MCP registry server."""
    client = RegistryClient(cfg=_cfg())
    try:
        meta = client.get(server_name)
    except Exception as exc:  # noqa: BLE001
        return f"Registry error: {exc}"
    if not meta:
        return f"Not found in registry: {server_name}"
    hint = client.format_launch_hint(meta)
    return json.dumps({"server": meta, "launch_hint": hint}, indent=2, default=str)


def run_stdio() -> None:
    """Entrypoint for `toolcall mcp serve`."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run_stdio()
