"""MITRE ATT&CK STIX 2.1 adapter."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from frameview.adapters.base import load_json, truncate
from frameview.models import FrameDoc, FrameLink


def _bundles(root: Path) -> list[Path]:
    """Find enterprise (and optionally mobile/ics) STIX bundle files."""
    candidates: list[Path] = []
    for domain in ("enterprise-attack", "mobile-attack", "ics-attack"):
        domain_dir = root / domain
        if not domain_dir.is_dir():
            continue
        # Prefer the unversioned latest file if present
        latest = domain_dir / f"{domain}.json"
        if latest.exists():
            candidates.append(latest)
            continue
        versions = sorted(domain_dir.glob(f"{domain}-*.json"))
        if versions:
            candidates.append(versions[-1])
    if not candidates:
        # Fallback: any large attack-pattern-looking json
        candidates = list(root.rglob("enterprise-attack*.json"))[:3]
    return candidates


def _external_id(obj: dict[str, Any]) -> str | None:
    for ref in obj.get("external_references") or []:
        if ref.get("source_name") in {"mitre-attack", "mitre-mobile-attack", "mitre-ics-attack"}:
            eid = ref.get("external_id")
            if eid:
                return str(eid)
    return None


def _refs(obj: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for ref in obj.get("external_references") or []:
        url = ref.get("url")
        if url:
            out.append(str(url))
        elif ref.get("source_name") and ref.get("external_id"):
            out.append(f"{ref['source_name']}:{ref['external_id']}")
    return out


def _kind_for(stix_type: str) -> str | None:
    return {
        "attack-pattern": "technique",
        "x-mitre-tactic": "tactic",
        "course-of-action": "mitigation",
        "intrusion-set": "group",
        "malware": "software",
        "tool": "software",
    }.get(stix_type)


def ingest_attack(root: Path) -> Iterable[FrameDoc]:
    objects: dict[str, dict[str, Any]] = {}
    relationships: list[dict[str, Any]] = []

    for bundle_path in _bundles(root):
        data = load_json(bundle_path)
        for obj in data.get("objects") or []:
            oid = obj.get("id")
            if not oid:
                continue
            if obj.get("type") == "relationship":
                relationships.append(obj)
            else:
                objects[oid] = obj

    # Map STIX id -> FrameDoc id for link resolution
    stix_to_frame: dict[str, str] = {}
    docs: list[FrameDoc] = []

    for oid, obj in objects.items():
        kind = _kind_for(obj.get("type", ""))
        if not kind:
            continue
        if obj.get("revoked"):
            continue
        ext_id = _external_id(obj)
        name = obj.get("name") or ext_id or oid
        if not ext_id:
            # Still index unnamed custom objects with stix id slug
            ext_id = oid.split("--")[-1][:12]
            frame_id = f"attack:stix:{ext_id}"
        else:
            frame_id = f"attack:{ext_id}"

        stix_to_frame[oid] = frame_id
        description = obj.get("description") or ""
        tags = list(obj.get("x_mitre_platforms") or [])
        if obj.get("x_mitre_is_subtechnique"):
            tags.append("subtechnique")
        domain = None
        for ref in obj.get("external_references") or []:
            if ref.get("source_name", "").startswith("mitre"):
                domain = ref.get("source_name")
        if domain:
            tags.append(domain)

        docs.append(
            FrameDoc(
                id=frame_id,
                framework="attack",
                kind=kind,
                title=f"{ext_id} — {name}" if ext_id and not name.startswith(ext_id) else str(name),
                summary=truncate(description),
                body=description,
                tags=sorted(set(str(t) for t in tags)),
                refs=_refs(obj),
                links=[],
                source_path=str(root),
            )
        )

    # Attach relationships as links where both ends are indexed
    links_by_source: dict[str, list[FrameLink]] = {d.id: [] for d in docs}
    for rel in relationships:
        src = stix_to_frame.get(rel.get("source_ref", ""))
        tgt = stix_to_frame.get(rel.get("target_ref", ""))
        if not src or not tgt:
            continue
        rel_type = rel.get("relationship_type") or "related-to"
        links_by_source.setdefault(src, []).append(
            FrameLink(target_id=tgt, rel=rel_type)
        )

    for doc in docs:
        doc.links = links_by_source.get(doc.id, [])
        yield doc
