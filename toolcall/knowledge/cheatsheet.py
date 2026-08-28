"""Cheatsheet lookup: cheat.sheets + OWASP Cheat Sheet Series."""

from __future__ import annotations

from pathlib import Path

from toolcall.config import ToolcallConfig


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def list_cheat_sheets(cfg: ToolcallConfig | None = None) -> list[str]:
    cfg = cfg or ToolcallConfig.load()
    root = cfg.cheat_sheets_dir()
    if not root.is_dir():
        return []
    names = []
    for p in sorted(root.iterdir()):
        if p.is_file() and not p.name.startswith("."):
            names.append(p.name)
        elif p.is_dir() and not p.name.startswith("."):
            for c in sorted(p.rglob("*")):
                if c.is_file() and not c.name.startswith("."):
                    names.append(str(c.relative_to(root)))
    return names


def get_cheat_sheet(topic: str, cfg: ToolcallConfig | None = None) -> str:
    cfg = cfg or ToolcallConfig.load()
    root = cfg.cheat_sheets_dir()
    if not root.is_dir():
        return "cheat.sheets not synced. Run `toolcall sync`."
    topic = topic.strip().lstrip("/")
    candidates = [
        root / topic,
        root / f"{topic}.md",
        root / topic.lower(),
    ]
    # Also try basename match
    for path in candidates:
        if path.is_file():
            return f"# cheat: {topic}\n\n{_read(path)}"
    # Search by stem
    q = topic.lower()
    for path in root.rglob("*"):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.stem.lower() == q or path.name.lower() == q:
            return f"# cheat: {path.relative_to(root)}\n\n{_read(path)}"
    # Substring
    for path in root.rglob("*"):
        if not path.is_file() or path.name.startswith("."):
            continue
        if q in path.name.lower():
            return f"# cheat: {path.relative_to(root)}\n\n{_read(path)}"
    return f"No cheat.sheet found for {topic!r}. Try cheatsheet_search."


def list_owasp_sheets(cfg: ToolcallConfig | None = None) -> list[str]:
    cfg = cfg or ToolcallConfig.load()
    root = cfg.owasp_sheets_dir()
    if not root.is_dir():
        return []
    return sorted(
        p.stem.replace("CheatSheet", "").replace("_", " ").strip()
        for p in root.glob("*.md")
        if not p.name.startswith(".")
    )


def get_owasp_cheatsheet(name_or_query: str, cfg: ToolcallConfig | None = None) -> str:
    cfg = cfg or ToolcallConfig.load()
    root = cfg.owasp_sheets_dir()
    if not root.is_dir():
        return "OWASP CheatSheetSeries not synced. Run `toolcall sync`."
    q = name_or_query.strip().lower().replace(" ", "")
    files = list(root.glob("*.md"))
    # Exact-ish stem match
    for path in files:
        stem = path.stem.lower().replace("_", "").replace("-", "")
        if q in stem or stem in q:
            return f"# OWASP: {path.stem}\n\n{_read(path)}"
    # Content search — return first hit with snippet note
    for path in files:
        text = _read(path)
        if name_or_query.lower() in text.lower():
            return f"# OWASP: {path.stem}\n\n{_read(path)}"
    return f"No OWASP cheatsheet matched {name_or_query!r}."


def search_cheatsheets(
    query: str,
    *,
    source: str | None = None,
    limit: int = 15,
    cfg: ToolcallConfig | None = None,
) -> list[dict[str, str]]:
    cfg = cfg or ToolcallConfig.load()
    q = query.strip().lower()
    hits: list[dict[str, str]] = []

    def scan(root: Path, src: str) -> None:
        nonlocal hits
        if not root.is_dir() or len(hits) >= limit:
            return
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            if path.suffix.lower() not in {".md", "", ".txt"} and "CheatSheet" not in path.name:
                if path.suffix and path.suffix.lower() not in {".md", ".txt"}:
                    continue
            try:
                text = _read(path)
            except Exception:
                continue
            rel = str(path.relative_to(root))
            if q in rel.lower() or q in text.lower():
                hits.append(
                    {
                        "source": src,
                        "name": path.stem,
                        "path": rel,
                        "snippet": next(
                            (ln.strip() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")),
                            "",
                        )[:160],
                    }
                )
                if len(hits) >= limit:
                    return

    if source in (None, "cheat", "cheat.sheets", "all"):
        scan(cfg.cheat_sheets_dir(), "cheat.sheets")
    if source in (None, "owasp", "owasp-cheatsheets", "all"):
        scan(cfg.owasp_sheets_dir(), "owasp")
    return hits
