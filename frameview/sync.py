"""Source sync: clone/update git repos then run adapters."""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from rich.console import Console

from frameview.adapters import ADAPTERS
from frameview.config import FrameViewConfig
from frameview.models import FrameDoc
from frameview.store import FrameStore

console = Console()


def _run(cmd: list[str], *, cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)


def ensure_source(cfg: FrameViewConfig, name: str) -> Path:
    """Clone or pull a configured source repository."""
    meta = cfg.sources.get(name)
    if not meta or "url" not in meta:
        raise KeyError(f"Unknown source: {name}")
    dest = cfg.source_path(name)
    # Metasploit is huge — sparse-checkout modules/ only
    sparse_paths = meta.get("sparse")
    if dest.exists() and (dest / ".git").exists():
        console.print(f"[cyan]Updating[/] {name} …")
        try:
            _run(["git", "pull", "--ff-only"], cwd=dest)
        except subprocess.CalledProcessError:
            console.print(
                f"[yellow]Warning:[/] git pull failed for {name}; using existing clone"
            )
    elif dest.exists():
        console.print(f"[yellow]Using existing non-git path[/] {dest}")
    else:
        console.print(f"[cyan]Cloning[/] {name} → {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if sparse_paths:
            _run(
                [
                    "git",
                    "clone",
                    "--depth",
                    "1",
                    "--filter=blob:none",
                    "--sparse",
                    meta["url"],
                    str(dest),
                ]
            )
            paths = [p.strip() for p in sparse_paths.split(",") if p.strip()]
            _run(["git", "sparse-checkout", "set", *paths], cwd=dest)
        else:
            _run(["git", "clone", "--depth", "1", meta["url"], str(dest)])
    return dest


def resolve_root(cfg: FrameViewConfig, name: str, *, skip_git: bool = False) -> Path:
    """Return the path adapters should read (honors optional subdir)."""
    if skip_git:
        root = cfg.source_path(name)
    else:
        root = ensure_source(cfg, name)
    sub = cfg.sources.get(name, {}).get("subdir")
    return root / sub if sub else root


def sync(
    cfg: FrameViewConfig | None = None,
    *,
    frameworks: list[str] | None = None,
    skip_git: bool = False,
    include_optional: bool = False,
    progress: Callable[[str], None] | None = None,
) -> dict[str, int]:
    """
    Sync sources and rebuild the index for selected frameworks.

    Returns a map of framework -> document count ingested.
    """
    cfg = cfg or FrameViewConfig.load()
    store = FrameStore(cfg.db_path)

    if frameworks:
        selected = frameworks
    else:
        selected = [
            name
            for name, meta in cfg.sources.items()
            if include_optional or meta.get("optional") != "true"
        ]

    counts: dict[str, int] = {}
    for name in selected:
        if name not in ADAPTERS:
            console.print(f"[yellow]No adapter for[/] {name}; skipping")
            continue
        if progress:
            progress(f"Syncing {name}")
        console.print(f"[bold]Ingesting[/] {name}")

        try:
            root = resolve_root(cfg, name, skip_git=skip_git)
        except (subprocess.CalledProcessError, KeyError) as exc:
            console.print(f"[red]Failed to sync {name}:[/] {exc}")
            counts[name] = 0
            continue

        if not root.exists():
            console.print(f"[red]Missing source[/] {root}")
            counts[name] = 0
            continue

        adapter = ADAPTERS[name]
        try:
            docs: list[FrameDoc] = list(adapter(root))
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Adapter error for {name}:[/] {exc}")
            counts[name] = 0
            continue

        n = store.upsert_docs(docs, clear_framework=name)
        counts[name] = n
        console.print(f"  [green]{n}[/] documents")

    store.set_meta("last_sync", datetime.now(timezone.utc).isoformat())
    return counts
