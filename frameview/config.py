"""Configuration for FrameView data directories and source repos."""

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

DEFAULT_SOURCES: dict[str, dict[str, str]] = {
    "attack": {
        "url": "https://github.com/mitre-attack/attack-stix-data.git",
        "description": "MITRE ATT&CK STIX 2.1 data",
    },
    "capec": {
        "url": "https://github.com/mitre/cti.git",
        "description": "MITRE CTI (CAPEC STIX)",
        "subdir": "capec",
    },
    "atomic": {
        "url": "https://github.com/redcanaryco/atomic-red-team.git",
        "description": "Atomic Red Team",
    },
    "nuclei": {
        "url": "https://github.com/projectdiscovery/nuclei-templates.git",
        "description": "ProjectDiscovery Nuclei templates",
    },
    "wstg": {
        "url": "https://github.com/OWASP/wstg.git",
        "description": "OWASP Web Security Testing Guide",
    },
    "asvs": {
        "url": "https://github.com/OWASP/ASVS.git",
        "description": "OWASP Application Security Verification Standard",
    },
    "metasploit": {
        "url": "https://github.com/rapid7/metasploit-framework.git",
        "description": "Metasploit Framework modules",
        "optional": "true",
        "sparse": "modules",
    },
}


@dataclass
class FrameViewConfig:
    """Resolved runtime paths and source registry."""

    home: Path
    db_path: Path
    sources_dir: Path
    sources: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def load(cls, home: Path | None = None) -> FrameViewConfig:
        home = home or Path(
            os.environ.get("FRAMEVIEW_HOME", Path.home() / ".frameview")
        ).expanduser()
        home.mkdir(parents=True, exist_ok=True)
        config_path = home / "config.toml"
        data: dict[str, Any] = {}
        if config_path.exists():
            with config_path.open("rb") as f:
                data = tomllib.load(f)

        sources = dict(DEFAULT_SOURCES)
        for name, overrides in (data.get("sources") or {}).items():
            sources.setdefault(name, {})
            sources[name].update({k: str(v) for k, v in overrides.items()})

        db_path = Path(data.get("db_path") or (home / "frameview.db"))
        sources_dir = Path(data.get("sources_dir") or (home / "sources"))
        sources_dir.mkdir(parents=True, exist_ok=True)

        cfg = cls(
            home=home,
            db_path=db_path,
            sources_dir=sources_dir,
            sources=sources,
        )
        if not config_path.exists():
            cfg.save()
        return cfg

    def save(self) -> None:
        payload: dict[str, Any] = {
            "db_path": str(self.db_path),
            "sources_dir": str(self.sources_dir),
            "sources": self.sources,
        }
        config_path = self.home / "config.toml"
        with config_path.open("wb") as f:
            tomli_w.dump(payload, f)

    def source_path(self, name: str) -> Path:
        return self.sources_dir / name
