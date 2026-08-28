"""Clone/update knowledge corpora for offline tools."""

from __future__ import annotations

import subprocess
from pathlib import Path

from rich.console import Console

from toolcall.config import ToolcallConfig

console = Console(stderr=True)


def _run(cmd: list[str], *, cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)


def ensure_corpus(cfg: ToolcallConfig, name: str) -> Path:
    meta = cfg.corpora.get(name)
    if not meta or "url" not in meta:
        raise KeyError(f"Unknown corpus: {name}")
    dest = cfg.corpus_path(name)
    if dest.exists() and (dest / ".git").exists():
        console.print(f"[cyan]Updating[/] {name} …")
        try:
            _run(["git", "pull", "--ff-only"], cwd=dest)
        except subprocess.CalledProcessError:
            console.print(f"[yellow]Warning:[/] git pull failed for {name}")
    elif dest.exists():
        console.print(f"[yellow]Using existing path[/] {dest}")
    else:
        console.print(f"[cyan]Cloning[/] {name} → {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "clone", "--depth", "1", meta["url"], str(dest)])
    return dest


def sync_corpora(
    cfg: ToolcallConfig | None = None,
    *,
    names: list[str] | None = None,
    skip_git: bool = False,
) -> dict[str, bool]:
    cfg = cfg or ToolcallConfig.load()
    selected = names or list(cfg.corpora.keys())
    results: dict[str, bool] = {}
    for name in selected:
        if name not in cfg.corpora:
            console.print(f"[yellow]Unknown corpus[/] {name}")
            results[name] = False
            continue
        try:
            if skip_git:
                ok = cfg.corpus_path(name).exists()
                if not ok:
                    console.print(f"[red]Missing[/] {cfg.corpus_path(name)}")
                results[name] = ok
            else:
                ensure_corpus(cfg, name)
                results[name] = True
            console.print(f"[green]OK[/] {name}")
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Failed {name}:[/] {exc}")
            results[name] = False
    return results
