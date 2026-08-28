"""ProjectDiscovery Nuclei templates adapter."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import yaml

from frameview.adapters.base import CVE_RE, CWE_RE, truncate
from frameview.models import FrameDoc, FrameLink


def _parse_template(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        # Nuclei YAML can contain multiple docs; take first
        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def ingest_nuclei(root: Path) -> Iterable[FrameDoc]:
    root = root.resolve()
    for path in sorted(root.rglob("*.yaml")):
        try:
            rel_parts = path.resolve().relative_to(root).parts
        except ValueError:
            continue
        # Skip hidden dirs/files under the source root only (not e.g. ~/.frameview)
        if any(part.startswith(".") for part in rel_parts):
            continue
        data = _parse_template(path)
        if not data:
            continue
        tid = data.get("id")
        info = data.get("info") or {}
        if not isinstance(info, dict):
            info = {}
        name = info.get("name") or tid or path.stem
        if not tid:
            # Relative path based id
            try:
                rel = path.relative_to(root).with_suffix("").as_posix()
            except ValueError:
                rel = path.stem
            tid = rel

        severity = str(info.get("severity") or "unknown").lower()
        tags_raw = info.get("tags") or []
        if isinstance(tags_raw, str):
            tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        elif isinstance(tags_raw, list):
            tags = [str(t) for t in tags_raw]
        else:
            tags = []
        tags.append(f"severity:{severity}")

        description = str(info.get("description") or "")
        reference = info.get("reference") or []
        if isinstance(reference, str):
            refs = [reference]
        elif isinstance(reference, list):
            refs = [str(r) for r in reference]
        else:
            refs = []

        # Classification may hold cve-id / cwe-id
        classification = info.get("classification") or data.get("classification") or {}
        if isinstance(classification, dict):
            for key in ("cve-id", "cwe-id", "cvss-metrics", "cvss-score"):
                val = classification.get(key)
                if val:
                    if isinstance(val, list):
                        tags.extend(str(v) for v in val)
                        refs.extend(str(v) for v in val)
                    else:
                        tags.append(str(val))
                        refs.append(str(val))

        blob = f"{name}\n{description}\n{' '.join(refs)}\n{' '.join(tags)}"
        links: list[FrameLink] = []
        for cve in set(CVE_RE.findall(blob)):
            links.append(FrameLink(target_id=f"cve:{cve.upper()}", rel="detects"))
            tags.append(cve.upper())
        for cwe in set(CWE_RE.findall(blob)):
            links.append(FrameLink(target_id=f"cwe:{cwe.upper()}", rel="related-to"))
            tags.append(cwe.upper())

        try:
            rel_path = path.relative_to(root).as_posix()
        except ValueError:
            rel_path = str(path)

        body = "\n".join(
            [
                f"# {name}",
                "",
                f"**ID:** `{tid}`",
                f"**Severity:** {severity}",
                "",
                description,
                "",
                f"Source: `{rel_path}`",
            ]
        )

        yield FrameDoc(
            id=f"nuclei:{tid}",
            framework="nuclei",
            kind="template",
            title=str(name),
            summary=truncate(description or str(name)),
            body=body,
            tags=sorted(set(tags)),
            refs=refs,
            links=links,
            source_path=rel_path,
        )
