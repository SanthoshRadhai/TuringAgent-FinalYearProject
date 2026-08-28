"""Configuration for Toolcall knowledge corpora and MCP sidecar."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore

import tomli_w

DEFAULT_CORPORA: dict[str, dict[str, str]] = {
    "tldr": {
        "url": "https://github.com/tldr-pages/tldr.git",
        "description": "tldr-pages simplified man pages",
        "pages_subdir": "pages",
    },
    "cheat.sheets": {
        "url": "https://github.com/chubin/cheat.sheets.git",
        "description": "cheat.sheets UNIX/command sheets",
        "sheets_subdir": "sheets",
    },
    "owasp-cheatsheets": {
        "url": "https://github.com/OWASP/CheatSheetSeries.git",
        "description": "OWASP Cheat Sheet Series",
        "sheets_subdir": "cheatsheets",
    },
}

# Primary pentest MCP sidecar (DMontgomery40/pentest-mcp)
DEFAULT_PENTEST_MCP = {
    "name": "pentest-mcp",
    "repo": "https://github.com/DMontgomery40/pentest-mcp",
    "command": "pentest-mcp",
    "args": [],
    "transport": "stdio",
    "install_hint": "npm install -g pentest-mcp  # requires Node.js 22.7.5+",
}


@dataclass
class ToolcallConfig:
    home: Path
    sources_dir: Path
    cache_dir: Path
    frameview_home: Path
    registry_url: str = "https://registry.modelcontextprotocol.io"
    corpora: dict[str, dict[str, str]] = field(default_factory=dict)
    pentest_mcp: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, home: Path | None = None) -> ToolcallConfig:
        home = home or Path(
            os.environ.get("TOOLCALL_HOME", Path.home() / ".toolcall")
        ).expanduser()
        home.mkdir(parents=True, exist_ok=True)
        config_path = home / "config.toml"
        data: dict[str, Any] = {}
        if config_path.exists():
            with config_path.open("rb") as f:
                data = tomllib.load(f)

        corpora = dict(DEFAULT_CORPORA)
        for name, overrides in (data.get("corpora") or {}).items():
            corpora.setdefault(name, {})
            corpora[name].update({k: str(v) for k, v in overrides.items()})

        fv_home = Path(
            data.get("frameview_home")
            or os.environ.get("FRAMEVIEW_HOME")
            or (Path.home() / ".frameview")
        ).expanduser()

        pentest = dict(DEFAULT_PENTEST_MCP)
        pentest.update(data.get("pentest_mcp") or {})

        cfg = cls(
            home=home,
            sources_dir=Path(data.get("sources_dir") or (home / "sources")),
            cache_dir=Path(data.get("cache_dir") or (home / "cache")),
            frameview_home=fv_home,
            registry_url=str(
                data.get("registry_url") or "https://registry.modelcontextprotocol.io"
            ),
            corpora=corpora,
            pentest_mcp=pentest,
        )
        cfg.sources_dir.mkdir(parents=True, exist_ok=True)
        cfg.cache_dir.mkdir(parents=True, exist_ok=True)
        if not config_path.exists():
            cfg.save()
        return cfg

    def save(self) -> None:
        payload = {
            "sources_dir": str(self.sources_dir),
            "cache_dir": str(self.cache_dir),
            "frameview_home": str(self.frameview_home),
            "registry_url": self.registry_url,
            "corpora": self.corpora,
            "pentest_mcp": self.pentest_mcp,
        }
        with (self.home / "config.toml").open("wb") as f:
            tomli_w.dump(payload, f)

    def corpus_path(self, name: str) -> Path:
        return self.sources_dir / name

    def tldr_pages_dir(self) -> Path:
        root = self.corpus_path("tldr")
        sub = self.corpora.get("tldr", {}).get("pages_subdir", "pages")
        return root / sub

    def cheat_sheets_dir(self) -> Path:
        root = self.corpus_path("cheat.sheets")
        sub = self.corpora.get("cheat.sheets", {}).get("sheets_subdir", "sheets")
        return root / sub

    def owasp_sheets_dir(self) -> Path:
        root = self.corpus_path("owasp-cheatsheets")
        sub = self.corpora.get("owasp-cheatsheets", {}).get("sheets_subdir", "cheatsheets")
        return root / sub
