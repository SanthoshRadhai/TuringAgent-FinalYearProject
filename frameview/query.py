"""Query layer: search, show, related, list, export."""

from __future__ import annotations

from frameview.config import FrameViewConfig
from frameview.models import FrameDoc
from frameview.store import FrameStore


class FrameQuery:
    """High-level query API over FrameStore."""

    def __init__(self, store: FrameStore | None = None, cfg: FrameViewConfig | None = None) -> None:
        self.cfg = cfg or FrameViewConfig.load()
        self.store = store or FrameStore(self.cfg.db_path)

    def search(
        self,
        query: str,
        *,
        frameworks: list[str] | None = None,
        limit: int = 50,
    ) -> list[FrameDoc]:
        return self.store.search(query, frameworks=frameworks, limit=limit)

    def show(self, doc_id: str) -> FrameDoc | None:
        doc = self.store.get(doc_id)
        if doc:
            return doc
        # Allow bare technique ids like T1059.001
        if ":" not in doc_id:
            if doc_id.upper().startswith("CAPEC"):
                return self.store.get(f"capec:{doc_id.upper()}")
            if doc_id.upper().startswith("WSTG"):
                return self.store.get(f"wstg:{doc_id.upper()}")
            for prefix in (
                "attack",
                "capec",
                "wstg",
                "asvs",
                "atomic",
                "nuclei",
                "metasploit",
            ):
                doc = self.store.get(f"{prefix}:{doc_id}")
                if doc:
                    return doc
        return None

    def related(self, doc_id: str, *, limit: int = 100):
        doc = self.show(doc_id)
        if not doc:
            return None, []
        return doc, self.store.related(doc.id, limit=limit)

    def list(
        self,
        *,
        framework: str | None = None,
        kind: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[FrameDoc]:
        return self.store.list_docs(
            framework=framework, kind=kind, limit=limit, offset=offset
        )

    def frameworks(self) -> list[tuple[str, int]]:
        return self.store.frameworks()

    def stats(self) -> dict:
        return {
            "db_path": str(self.store.db_path),
            "total": self.store.count(),
            "frameworks": dict(self.store.frameworks()),
            "last_sync": self.store.get_meta("last_sync"),
        }

    def export_markdown(self, doc_id: str, *, include_related: bool = True) -> str | None:
        doc = self.show(doc_id)
        if not doc:
            return None
        parts = [
            f"# {doc.title}",
            "",
            f"- **ID:** `{doc.id}`",
            f"- **Framework:** {doc.framework}",
            f"- **Kind:** {doc.kind}",
        ]
        if doc.tags:
            parts.append(f"- **Tags:** {', '.join(doc.tags)}")
        if doc.refs:
            parts.append(f"- **Refs:** {', '.join(doc.refs)}")
        if doc.source_path:
            parts.append(f"- **Source:** `{doc.source_path}`")
        parts.extend(["", doc.body or doc.summary or "", ""])

        if include_related:
            _, rels = self.related(doc.id)
            if rels:
                parts.append("## Related")
                parts.append("")
                for link, target in rels:
                    label = target.title if target else link.target_id
                    tid = target.id if target else link.target_id
                    parts.append(f"- ({link.rel}) `{tid}` — {label}")
                parts.append("")
        return "\n".join(parts)
