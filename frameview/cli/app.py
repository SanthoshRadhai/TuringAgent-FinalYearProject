"""Typer CLI entrypoint for FrameView."""

from __future__ import annotations

from typing import Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.table import Table

from frameview import __version__
from frameview.config import FrameViewConfig
from frameview.query import FrameQuery
from frameview.sync import sync as run_sync

app = typer.Typer(
    name="frameview",
    help="Local searchable viewer for major pentesting frameworks.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _parse_frameworks(value: Optional[str]) -> list[str] | None:
    if not value:
        return None
    return [p.strip() for p in value.split(",") if p.strip()]


@app.callback()
def main() -> None:
    """FrameView — pentesting framework knowledge base."""


@app.command("version")
def version_cmd() -> None:
    """Print version."""
    console.print(__version__)


@app.command("sync")
def sync_cmd(
    framework: Optional[str] = typer.Option(
        None,
        "--framework",
        "-f",
        help="Comma-separated frameworks to sync (default: all non-optional).",
    ),
    skip_git: bool = typer.Option(
        False, "--skip-git", help="Do not clone/pull; use existing sources only."
    ),
    include_optional: bool = typer.Option(
        False,
        "--include-optional",
        help="Also sync optional sources (e.g. metasploit).",
    ),
) -> None:
    """Clone/update sources and rebuild the SQLite index."""
    frameworks = _parse_frameworks(framework)
    counts = run_sync(
        frameworks=frameworks,
        skip_git=skip_git,
        include_optional=include_optional
        or (frameworks is not None and "metasploit" in (frameworks or [])),
    )
    total = sum(counts.values())
    console.print(
        f"\n[bold green]Done.[/] Indexed {total} documents across {len(counts)} frameworks."
    )


@app.command("stats")
def stats_cmd() -> None:
    """Show index statistics."""
    q = FrameQuery()
    s = q.stats()
    console.print(f"DB: {s['db_path']}")
    console.print(f"Last sync: {s['last_sync'] or 'never'}")
    console.print(f"Total docs: {s['total']}")
    table = Table("Framework", "Count")
    for name, count in sorted(s["frameworks"].items()):
        table.add_row(name, str(count))
    console.print(table)


@app.command("search")
def search_cmd(
    query: str = typer.Argument(..., help="Search text"),
    framework: Optional[str] = typer.Option(
        None, "--framework", "-f", help="Comma-separated framework filter"
    ),
    limit: int = typer.Option(25, "--limit", "-n"),
) -> None:
    """Full-text search across indexed frameworks."""
    q = FrameQuery()
    docs = q.search(query, frameworks=_parse_frameworks(framework), limit=limit)
    if not docs:
        console.print("[yellow]No results.[/]")
        raise typer.Exit(1)
    table = Table("ID", "Framework", "Kind", "Title")
    for d in docs:
        table.add_row(d.id, d.framework, d.kind, d.title[:80])
    console.print(table)


@app.command("show")
def show_cmd(
    doc_id: str = typer.Argument(..., help="Document id (e.g. attack:T1059.001)"),
    json_out: bool = typer.Option(False, "--json", help="Print raw JSON"),
) -> None:
    """Show a single document."""
    q = FrameQuery()
    doc = q.show(doc_id)
    if not doc:
        console.print(f"[red]Not found:[/] {doc_id}")
        raise typer.Exit(1)
    if json_out:
        import json

        console.print_json(json.dumps(doc.to_dict()))
        return
    console.print(f"[bold]{doc.title}[/]")
    console.print(f"[dim]{doc.id} · {doc.framework} · {doc.kind}[/]")
    if doc.tags:
        console.print(f"Tags: {', '.join(doc.tags)}")
    if doc.refs:
        console.print(f"Refs: {', '.join(doc.refs[:10])}")
    console.print()
    console.print(Markdown(doc.body or doc.summary or "_empty_"))


@app.command("related")
def related_cmd(
    doc_id: str = typer.Argument(...),
    limit: int = typer.Option(50, "--limit", "-n"),
) -> None:
    """List crosswalk links for a document."""
    q = FrameQuery()
    doc, rels = q.related(doc_id, limit=limit)
    if not doc:
        console.print(f"[red]Not found:[/] {doc_id}")
        raise typer.Exit(1)
    console.print(f"[bold]Related to[/] {doc.id} — {doc.title}")
    if not rels:
        console.print("[yellow]No links.[/]")
        return
    table = Table("Rel", "ID", "Title")
    for link, target in rels:
        title = target.title if target else "[missing]"
        tid = target.id if target else link.target_id
        table.add_row(link.rel, tid, title[:70])
    console.print(table)


@app.command("list")
def list_cmd(
    framework: Optional[str] = typer.Option(None, "--framework", "-f"),
    kind: Optional[str] = typer.Option(None, "--kind", "-k"),
    limit: int = typer.Option(50, "--limit", "-n"),
    offset: int = typer.Option(0, "--offset"),
) -> None:
    """List documents by framework/kind."""
    q = FrameQuery()
    docs = q.list(framework=framework, kind=kind, limit=limit, offset=offset)
    table = Table("ID", "Kind", "Title")
    for d in docs:
        table.add_row(d.id, d.kind, d.title[:80])
    console.print(table)
    console.print(f"[dim]{len(docs)} shown[/]")


@app.command("export")
def export_cmd(
    doc_id: str = typer.Argument(...),
    format: str = typer.Option("md", "--format", help="md"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
) -> None:
    """Export a document (and related links) as markdown."""
    if format != "md":
        console.print("[red]Only --format md is supported currently.[/]")
        raise typer.Exit(2)
    q = FrameQuery()
    text = q.export_markdown(doc_id)
    if not text:
        console.print(f"[red]Not found:[/] {doc_id}")
        raise typer.Exit(1)
    if output:
        from pathlib import Path

        Path(output).write_text(text, encoding="utf-8")
        console.print(f"Wrote {output}")
    else:
        console.print(text)


@app.command("tui")
def tui_cmd() -> None:
    """Launch the interactive terminal UI."""
    from frameview.cli.tui import run_tui

    run_tui()


@app.command("config-path")
def config_path_cmd() -> None:
    """Print the resolved config home directory."""
    cfg = FrameViewConfig.load()
    console.print(str(cfg.home))
    console.print(f"db: {cfg.db_path}")
    console.print(f"sources: {cfg.sources_dir}")


if __name__ == "__main__":
    app()
