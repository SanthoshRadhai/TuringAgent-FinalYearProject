"""Atomic Red Team YAML adapter."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import yaml

from frameview.adapters.base import normalize_attack_id, truncate
from frameview.models import FrameDoc, FrameLink


def ingest_atomic(root: Path) -> Iterable[FrameDoc]:
    # Layout: atomics/T####/T####.yaml or atomics/T####.*/...
    atomics_dir = root / "atomics"
    if not atomics_dir.is_dir():
        atomics_dir = root

    for path in sorted(atomics_dir.rglob("*.yaml")):
        if path.name.startswith("."):
            continue
        # Skip index / schemas
        if path.name.lower() in {"index.yaml", "indexes.yaml"}:
            continue
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue

        attack_technique = data.get("attack_technique") or data.get("auto_generated_guid")
        tech_id = None
        if isinstance(attack_technique, str):
            tech_id = normalize_attack_id(attack_technique) or attack_technique.strip()
        display_name = data.get("display_name") or path.stem
        tests = data.get("atomic_tests") or []
        if not isinstance(tests, list):
            continue

        rel_path = str(path.relative_to(root)) if root in path.parents or path == root else str(path)

        for idx, test in enumerate(tests, start=1):
            if not isinstance(test, dict):
                continue
            name = test.get("name") or f"test-{idx}"
            description = test.get("description") or ""
            guid = test.get("auto_generated_guid") or f"{path.stem}-{idx}"
            platforms = test.get("supported_platforms") or []
            if isinstance(platforms, str):
                platforms = [platforms]
            tags = [str(p) for p in platforms]
            if tech_id:
                tags.append(tech_id)

            executor = test.get("executor") or {}
            exec_name = ""
            command = ""
            if isinstance(executor, dict):
                exec_name = str(executor.get("name") or "")
                command = str(executor.get("command") or executor.get("steps") or "")
                if exec_name:
                    tags.append(f"executor:{exec_name}")

            body_parts = [
                f"# {name}",
                "",
                description.strip(),
                "",
            ]
            if tech_id:
                body_parts.append(f"**ATT&CK:** {tech_id}")
            if exec_name:
                body_parts.append(f"**Executor:** {exec_name}")
            if command:
                body_parts.extend(["", "```", command.strip(), "```"])

            links: list[FrameLink] = []
            if tech_id:
                links.append(FrameLink(target_id=f"attack:{tech_id}", rel="implements"))

            frame_id = f"atomic:{guid}"
            yield FrameDoc(
                id=frame_id,
                framework="atomic",
                kind="atomic-test",
                title=f"{tech_id + ' — ' if tech_id else ''}{name}",
                summary=truncate(description or name),
                body="\n".join(body_parts),
                tags=tags,
                refs=[],
                links=links,
                source_path=rel_path,
                raw="",
            )

        # Also emit a technique-level index doc if we have a technique id
        if tech_id and tests:
            yield FrameDoc(
                id=f"atomic:technique:{tech_id}",
                framework="atomic",
                kind="atomic-test",
                title=f"{tech_id} — {display_name} (atomic suite)",
                summary=truncate(str(display_name)),
                body=f"Atomic Red Team suite for {tech_id}: {display_name}\n\nSource: {rel_path}",
                tags=[tech_id, "suite"],
                refs=[],
                links=[FrameLink(target_id=f"attack:{tech_id}", rel="implements")],
                source_path=rel_path,
            )
