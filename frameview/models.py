"""Canonical FrameDoc model shared by all adapters and UIs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


FRAMEWORKS = (
    "attack",
    "capec",
    "atomic",
    "nuclei",
    "wstg",
    "asvs",
    "metasploit",
)

KINDS = (
    "technique",
    "tactic",
    "pattern",
    "atomic-test",
    "template",
    "test",
    "requirement",
    "module",
    "mitigation",
    "group",
    "software",
)


@dataclass
class FrameLink:
    """Directed crosswalk edge to another FrameDoc id."""

    target_id: str
    rel: str  # e.g. related-to, implements, detects, exploits

    def to_dict(self) -> dict[str, str]:
        return {"target_id": self.target_id, "rel": self.rel}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FrameLink:
        return cls(target_id=data["target_id"], rel=data.get("rel", "related-to"))


@dataclass
class FrameDoc:
    """Normalized document from any supported framework."""

    id: str
    framework: str
    kind: str
    title: str
    summary: str = ""
    body: str = ""
    tags: list[str] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)
    links: list[FrameLink] = field(default_factory=list)
    source_path: str = ""
    raw: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["links"] = [lnk.to_dict() for lnk in self.links]
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FrameDoc:
        links = [FrameLink.from_dict(x) for x in data.get("links") or []]
        return cls(
            id=data["id"],
            framework=data["framework"],
            kind=data["kind"],
            title=data["title"],
            summary=data.get("summary") or "",
            body=data.get("body") or "",
            tags=list(data.get("tags") or []),
            refs=list(data.get("refs") or []),
            links=links,
            source_path=data.get("source_path") or "",
            raw=data.get("raw") or "",
        )
