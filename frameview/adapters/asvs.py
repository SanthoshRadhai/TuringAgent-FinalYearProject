"""OWASP ASVS adapter."""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable
from pathlib import Path

from frameview.adapters.base import truncate
from frameview.models import FrameDoc

REQ_RE = re.compile(
    r"^\|\s*(?P<id>V?\d+(?:\.\d+)+)\s*\|\s*(?P<text>[^|]+)\|",
    re.MULTILINE,
)
MD_REQ_RE = re.compile(
    r"^#+\s*(?P<id>V\d+(?:\.\d+)+)\s*[—:-]?\s*(?P<title>.+)$",
    re.MULTILINE,
)


def _from_csv(path: Path) -> list[FrameDoc]:
    docs: list[FrameDoc] = []
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Common ASVS CSV column names vary by release
            rid = (
                row.get("item")
                or row.get("Item")
                or row.get("req_id")
                or row.get("id")
                or row.get("ID")
                or ""
            ).strip()
            text = (
                row.get("requirement")
                or row.get("Requirement")
                or row.get("description")
                or row.get("Description")
                or row.get("text")
                or ""
            ).strip()
            level = (
                row.get("l1")
                or row.get("L1")
                or row.get("level")
                or row.get("Level")
                or ""
            )
            section = row.get("section") or row.get("Section") or row.get("chapter") or ""
            if not rid or not text:
                # Try first two columns
                vals = list(row.values())
                if len(vals) >= 2 and not rid:
                    rid, text = vals[0], vals[1]
            if not rid:
                continue
            if not str(rid).upper().startswith("V"):
                # Some CSVs use section.item without V prefix
                rid = f"V{rid}" if re.match(r"^\d", str(rid)) else str(rid)
            tags = ["asvs"]
            if section:
                tags.append(str(section))
            if level:
                tags.append(f"level:{level}")
            docs.append(
                FrameDoc(
                    id=f"asvs:{rid}",
                    framework="asvs",
                    kind="requirement",
                    title=f"{rid} — {truncate(text, 120)}",
                    summary=truncate(text),
                    body=f"# {rid}\n\n{text}",
                    tags=tags,
                    refs=[],
                    links=[],
                    source_path=str(path),
                )
            )
    return docs


def _from_markdown(root: Path) -> Iterable[FrameDoc]:
    for path in sorted(root.rglob("*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        # Table-style requirements
        for m in REQ_RE.finditer(text):
            rid = m.group("id")
            if not rid.upper().startswith("V"):
                continue
            req_text = m.group("text").strip()
            yield FrameDoc(
                id=f"asvs:{rid}",
                framework="asvs",
                kind="requirement",
                title=f"{rid} — {truncate(req_text, 120)}",
                summary=truncate(req_text),
                body=f"# {rid}\n\n{req_text}",
                tags=["asvs"],
                refs=[],
                links=[],
                source_path=str(path.relative_to(root)) if root in path.parents else str(path),
            )
        for m in MD_REQ_RE.finditer(text):
            rid = m.group("id")
            title = m.group("title").strip()
            yield FrameDoc(
                id=f"asvs:{rid}",
                framework="asvs",
                kind="requirement",
                title=f"{rid} — {title}",
                summary=truncate(title),
                body=f"# {rid} — {title}",
                tags=["asvs"],
                refs=[],
                links=[],
                source_path=str(path.relative_to(root)) if root in path.parents else str(path),
            )


def ingest_asvs(root: Path) -> Iterable[FrameDoc]:
    # Prefer CSV exports commonly found under 5.0/ or similar
    csv_files = sorted(root.rglob("*.csv"))
    seen: set[str] = set()
    if csv_files:
        # Prefer files with "asvs" or "requirements" in the name
        csv_files.sort(
            key=lambda p: (
                0 if "asvs" in p.name.lower() or "req" in p.name.lower() else 1,
                len(str(p)),
            )
        )
        for path in csv_files[:5]:
            try:
                for doc in _from_csv(path):
                    if doc.id in seen:
                        continue
                    seen.add(doc.id)
                    yield doc
            except Exception:
                continue
        if seen:
            return

    for doc in _from_markdown(root):
        if doc.id in seen:
            continue
        seen.add(doc.id)
        yield doc
