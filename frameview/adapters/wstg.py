"""OWASP WSTG adapter (markdown chapters + checklist JSON when present)."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

from frameview.adapters.base import WSTG_ID_RE, truncate
from frameview.models import FrameDoc, FrameLink

FRONT_MATTER_RE = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)
HEADING_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def _strip_front_matter(text: str) -> str:
    return FRONT_MATTER_RE.sub("", text, count=1)


def _from_checklist_json(path: Path) -> list[FrameDoc]:
    data = json.loads(path.read_text(encoding="utf-8"))
    docs: list[FrameDoc] = []
    categories = data.get("categories") or data
    if not isinstance(categories, dict):
        return docs
    for cat_name, cat in categories.items():
        if not isinstance(cat, dict):
            continue
        cat_id = cat.get("id") or cat_name
        tests = cat.get("tests") or []
        for test in tests:
            if not isinstance(test, dict):
                continue
            tid = test.get("id")
            name = test.get("name") or tid
            if not tid:
                continue
            objectives = test.get("Objectives") or test.get("objectives") or ""
            if isinstance(objectives, list):
                objectives = "\n".join(f"- {o}" for o in objectives)
            ref = test.get("Reference") or test.get("reference") or ""
            body = f"# {tid} — {name}\n\nCategory: {cat_name}\n\n{objectives}"
            docs.append(
                FrameDoc(
                    id=f"wstg:{tid}",
                    framework="wstg",
                    kind="test",
                    title=f"{tid} — {name}",
                    summary=truncate(str(objectives) or str(name)),
                    body=body,
                    tags=[str(cat_id), "wstg"],
                    refs=[str(ref)] if ref else [],
                    links=[],
                    source_path=str(path),
                )
            )
    return docs


def _from_markdown(root: Path) -> Iterable[FrameDoc]:
    # Typical layout: document/4-Web_Application_Security_Testing/**/*.md
    md_roots = [
        root / "document",
        root,
    ]
    seen_ids: set[str] = set()
    for base in md_roots:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            text = path.read_text(encoding="utf-8", errors="replace")
            plain = _strip_front_matter(text)
            ids = WSTG_ID_RE.findall(plain) or WSTG_ID_RE.findall(path.name)
            if not ids:
                continue
            tid = ids[0]
            if tid in seen_ids:
                continue
            seen_ids.add(tid)
            headings = HEADING_RE.findall(plain)
            title = headings[0].strip() if headings else path.stem.replace("-", " ")
            # Drop leading numeric prefixes from title if id already present
            summary = truncate(plain)
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                rel = str(path)
            cat = tid.rsplit("-", 1)[0]
            yield FrameDoc(
                id=f"wstg:{tid}",
                framework="wstg",
                kind="test",
                title=f"{tid} — {title}" if tid not in title else title,
                summary=summary,
                body=plain.strip(),
                tags=[cat, "wstg"],
                refs=[],
                links=[],
                source_path=rel,
            )


def ingest_wstg(root: Path) -> Iterable[FrameDoc]:
    # Prefer machine-readable checklist if present
    for candidate in [
        root / "checklists" / "checklist.json",
        root / "checklist.json",
    ]:
        if candidate.exists():
            docs = _from_checklist_json(candidate)
            if docs:
                # Enrich bodies from markdown when available
                md_docs = {d.id: d for d in _from_markdown(root)}
                for d in docs:
                    md = md_docs.get(d.id)
                    if md and len(md.body) > len(d.body):
                        d.body = md.body
                        d.source_path = md.source_path
                    yield d
                return

    yield from _from_markdown(root)
