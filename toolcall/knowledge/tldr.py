"""Local tldr-pages lookup."""

from __future__ import annotations

from pathlib import Path

from toolcall.config import ToolcallConfig

# Prefer common platforms in order
PLATFORM_ORDER = ("common", "linux", "osx", "windows", "sunos", "android")


def _pages_root(cfg: ToolcallConfig | None = None) -> Path:
    cfg = cfg or ToolcallConfig.load()
    return cfg.tldr_pages_dir()


def find_tldr_page(
    command: str,
    *,
    platform: str | None = None,
    cfg: ToolcallConfig | None = None,
) -> tuple[Path, str] | None:
    """Return (path, markdown) for a command, or None."""
    root = _pages_root(cfg)
    if not root.is_dir():
        return None
    cmd = command.strip().lower().replace(" ", "-")
    platforms = [platform] if platform else list(PLATFORM_ORDER)
    for plat in platforms:
        if not plat:
            continue
        path = root / plat / f"{cmd}.md"
        if path.exists():
            return path, path.read_text(encoding="utf-8", errors="replace")
    # Fuzzy: search all platforms for filename
    matches = sorted(root.rglob(f"{cmd}.md"))
    if matches:
        p = matches[0]
        return p, p.read_text(encoding="utf-8", errors="replace")
    return None


def search_tldr(
    query: str,
    *,
    limit: int = 20,
    cfg: ToolcallConfig | None = None,
) -> list[dict[str, str]]:
    root = _pages_root(cfg)
    if not root.is_dir():
        return []
    q = query.strip().lower()
    hits: list[dict[str, str]] = []
    for path in sorted(root.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        name = path.stem
        platform = path.parent.name
        text = path.read_text(encoding="utf-8", errors="replace")
        if q in name.lower() or q in text.lower():
            # First meaningful line as summary
            summary = ""
            for line in text.splitlines():
                line = line.strip()
                if line.startswith(">") or (line and not line.startswith("#") and not line.startswith("-")):
                    summary = line.lstrip("> ").strip()
                    break
            hits.append(
                {
                    "command": name,
                    "platform": platform,
                    "path": str(path.relative_to(root)),
                    "summary": summary[:200],
                }
            )
            if len(hits) >= limit:
                break
    return hits


def get_tldr(command: str, platform: str | None = None, cfg: ToolcallConfig | None = None) -> str:
    found = find_tldr_page(command, platform=platform, cfg=cfg)
    if not found:
        return (
            f"No tldr page for {command!r}. "
            "Run `toolcall sync` to download tldr-pages, or try tldr_search."
        )
    path, body = found
    return f"# tldr: {command}\n\n_Source: `{path}`_\n\n{body}"
