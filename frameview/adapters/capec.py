"""MITRE CAPEC STIX adapter."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from frameview.adapters.base import ATTACK_ID_RE, load_json, truncate
from frameview.models import FrameDoc, FrameLink


def _capec_files(root: Path) -> list[Path]:
    # mitre/cti layout: capec/2.1/*.json or capec/*.json
    files = sorted(root.rglob("*.json"))
    # Skip empty stubs; keep small fixtures and real STIX bundles
    return [f for f in files if f.stat().st_size > 50]


def _capec_id(obj: dict[str, Any]) -> str | None:
    for ref in obj.get("external_references") or []:
        if ref.get("source_name") == "capec":
            eid = ref.get("external_id")
            if eid:
                return str(eid).upper() if str(eid).upper().startswith("CAPEC") else f"CAPEC-{eid}"
    # Sometimes name embeds it
    name = obj.get("name") or ""
    if "CAPEC-" in name.upper():
        return name.split()[0].upper()
    return None


def ingest_capec(root: Path) -> Iterable[FrameDoc]:
    objects: dict[str, dict[str, Any]] = {}
    relationships: list[dict[str, Any]] = []

    for path in _capec_files(root):
        try:
            data = load_json(path)
        except Exception:
            continue
        objs = data.get("objects") if isinstance(data, dict) else None
        if not objs and isinstance(data, list):
            objs = data
        if not objs:
            continue
        for obj in objs:
            if not isinstance(obj, dict):
                continue
            oid = obj.get("id")
            if not oid:
                continue
            if obj.get("type") == "relationship":
                relationships.append(obj)
            else:
                objects[oid] = obj

    stix_to_frame: dict[str, str] = {}
    docs: list[FrameDoc] = []

    for oid, obj in objects.items():
        if obj.get("type") != "attack-pattern":
            continue
        capec = _capec_id(obj)
        if not capec:
            continue
        if not capec.upper().startswith("CAPEC-"):
            capec = f"CAPEC-{capec}"
        frame_id = f"capec:{capec.upper()}"
        stix_to_frame[oid] = frame_id
        description = obj.get("description") or ""
        name = obj.get("name") or capec
        tags = []
        if obj.get("x_capec_likelihood_of_attack"):
            tags.append(f"likelihood:{obj['x_capec_likelihood_of_attack']}")
        if obj.get("x_capec_typical_severity"):
            tags.append(f"severity:{obj['x_capec_typical_severity']}")

        # Extract ATT&CK technique references from external refs / description
        links: list[FrameLink] = []
        for ref in obj.get("external_references") or []:
            url = ref.get("url") or ""
            ext = ref.get("external_id") or ""
            blob = f"{url} {ext}"
            for m in ATTACK_ID_RE.findall(blob):
                links.append(FrameLink(target_id=f"attack:{m}", rel="related-to"))
        for m in ATTACK_ID_RE.findall(description):
            links.append(FrameLink(target_id=f"attack:{m}", rel="related-to"))

        # Dedupe links
        seen: set[tuple[str, str]] = set()
        uniq: list[FrameLink] = []
        for lnk in links:
            key = (lnk.target_id, lnk.rel)
            if key not in seen:
                seen.add(key)
                uniq.append(lnk)

        refs = []
        for ref in obj.get("external_references") or []:
            if ref.get("url"):
                refs.append(str(ref["url"]))

        docs.append(
            FrameDoc(
                id=frame_id,
                framework="capec",
                kind="pattern",
                title=f"{capec.upper()} — {name}",
                summary=truncate(description),
                body=description,
                tags=tags,
                refs=refs,
                links=uniq,
                source_path=str(root),
            )
        )

    # CAPEC internal relationships
    by_id = {d.id: d for d in docs}
    for rel in relationships:
        src = stix_to_frame.get(rel.get("source_ref", ""))
        tgt = stix_to_frame.get(rel.get("target_ref", ""))
        if src and tgt and src in by_id:
            by_id[src].links.append(
                FrameLink(target_id=tgt, rel=rel.get("relationship_type") or "related-to")
            )

    yield from docs
