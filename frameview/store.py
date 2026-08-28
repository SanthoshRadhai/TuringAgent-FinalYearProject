"""SQLite storage with FTS5 full-text search for FrameDocs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from frameview.models import FrameDoc, FrameLink

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS docs (
    id TEXT PRIMARY KEY,
    framework TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    refs_json TEXT NOT NULL DEFAULT '[]',
    source_path TEXT NOT NULL DEFAULT '',
    raw TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS links (
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    rel TEXT NOT NULL DEFAULT 'related-to',
    PRIMARY KEY (source_id, target_id, rel),
    FOREIGN KEY (source_id) REFERENCES docs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_docs_framework ON docs(framework);
CREATE INDEX IF NOT EXISTS idx_docs_kind ON docs(kind);
CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_id);

CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
    id UNINDEXED,
    title,
    summary,
    body,
    tags,
    content='docs',
    content_rowid='rowid'
);

CREATE TRIGGER IF NOT EXISTS docs_ai AFTER INSERT ON docs BEGIN
  INSERT INTO docs_fts(rowid, id, title, summary, body, tags)
  VALUES (
    new.rowid, new.id, new.title, new.summary, new.body,
    COALESCE(json_extract(new.tags_json, '$'), '')
  );
END;

CREATE TRIGGER IF NOT EXISTS docs_ad AFTER DELETE ON docs BEGIN
  INSERT INTO docs_fts(docs_fts, rowid, id, title, summary, body, tags)
  VALUES ('delete', old.rowid, old.id, old.title, old.summary, old.body, '');
END;

CREATE TRIGGER IF NOT EXISTS docs_au AFTER UPDATE ON docs BEGIN
  INSERT INTO docs_fts(docs_fts, rowid, id, title, summary, body, tags)
  VALUES ('delete', old.rowid, old.id, old.title, old.summary, old.body, '');
  INSERT INTO docs_fts(rowid, id, title, summary, body, tags)
  VALUES (
    new.rowid, new.id, new.title, new.summary, new.body,
    COALESCE(json_extract(new.tags_json, '$'), '')
  );
END;

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class FrameStore:
    """Persist and retrieve FrameDocs."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(SCHEMA)

    def clear(self) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM links")
            conn.execute("DELETE FROM docs")
            # Rebuild FTS content table
            try:
                conn.execute("INSERT INTO docs_fts(docs_fts) VALUES('rebuild')")
            except sqlite3.OperationalError:
                pass

    def upsert_docs(self, docs: list[FrameDoc], *, clear_framework: str | None = None) -> int:
        """Insert or replace docs. Optionally wipe a framework first."""
        with self.connection() as conn:
            if clear_framework:
                # Delete links originating from that framework's docs
                conn.execute(
                    """
                    DELETE FROM links WHERE source_id IN (
                        SELECT id FROM docs WHERE framework = ?
                    )
                    """,
                    (clear_framework,),
                )
                conn.execute("DELETE FROM docs WHERE framework = ?", (clear_framework,))

            for doc in docs:
                conn.execute(
                    """
                    INSERT INTO docs (
                        id, framework, kind, title, summary, body,
                        tags_json, refs_json, source_path, raw
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        framework=excluded.framework,
                        kind=excluded.kind,
                        title=excluded.title,
                        summary=excluded.summary,
                        body=excluded.body,
                        tags_json=excluded.tags_json,
                        refs_json=excluded.refs_json,
                        source_path=excluded.source_path,
                        raw=excluded.raw
                    """,
                    (
                        doc.id,
                        doc.framework,
                        doc.kind,
                        doc.title,
                        doc.summary,
                        doc.body,
                        json.dumps(doc.tags),
                        json.dumps(doc.refs),
                        doc.source_path,
                        doc.raw,
                    ),
                )
                conn.execute("DELETE FROM links WHERE source_id = ?", (doc.id,))
                for link in doc.links:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO links (source_id, target_id, rel)
                        VALUES (?, ?, ?)
                        """,
                        (doc.id, link.target_id, link.rel),
                    )
        return len(docs)

    def set_meta(self, key: str, value: str) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO meta(key, value) VALUES(?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value
                """,
                (key, value),
            )

    def get_meta(self, key: str) -> str | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else None

    def _row_to_doc(self, row: sqlite3.Row, links: list[FrameLink] | None = None) -> FrameDoc:
        return FrameDoc(
            id=row["id"],
            framework=row["framework"],
            kind=row["kind"],
            title=row["title"],
            summary=row["summary"] or "",
            body=row["body"] or "",
            tags=json.loads(row["tags_json"] or "[]"),
            refs=json.loads(row["refs_json"] or "[]"),
            links=links or [],
            source_path=row["source_path"] or "",
            raw=row["raw"] or "",
        )

    def _links_for(self, conn: sqlite3.Connection, doc_id: str) -> list[FrameLink]:
        rows = conn.execute(
            "SELECT target_id, rel FROM links WHERE source_id = ?",
            (doc_id,),
        ).fetchall()
        return [FrameLink(target_id=r["target_id"], rel=r["rel"]) for r in rows]

    def get(self, doc_id: str) -> FrameDoc | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM docs WHERE id = ?", (doc_id,)).fetchone()
            if not row:
                return None
            return self._row_to_doc(row, self._links_for(conn, doc_id))

    def count(self, framework: str | None = None) -> int:
        with self.connection() as conn:
            if framework:
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM docs WHERE framework = ?",
                    (framework,),
                ).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) AS c FROM docs").fetchone()
            return int(row["c"])

    def frameworks(self) -> list[tuple[str, int]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT framework, COUNT(*) AS c
                FROM docs
                GROUP BY framework
                ORDER BY framework
                """
            ).fetchall()
            return [(r["framework"], int(r["c"])) for r in rows]

    def list_docs(
        self,
        *,
        framework: str | None = None,
        kind: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[FrameDoc]:
        clauses: list[str] = []
        params: list[Any] = []
        if framework:
            clauses.append("framework = ?")
            params.append(framework)
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT * FROM docs
            {where}
            ORDER BY framework, id
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_doc(r, self._links_for(conn, r["id"])) for r in rows]

    def search(
        self,
        query: str,
        *,
        frameworks: list[str] | None = None,
        limit: int = 50,
    ) -> list[FrameDoc]:
        query = query.strip()
        if not query:
            return []

        # Prefer FTS; fall back to LIKE for simple substring / id lookups
        with self.connection() as conn:
            fw_filter = ""
            params: list[Any] = []
            if frameworks:
                placeholders = ",".join("?" for _ in frameworks)
                fw_filter = f"AND d.framework IN ({placeholders})"
                params.extend(frameworks)

            fts_query = self._to_fts_query(query)
            try:
                rows = conn.execute(
                    f"""
                    SELECT d.*
                    FROM docs_fts f
                    JOIN docs d ON d.id = f.id
                    WHERE docs_fts MATCH ?
                    {fw_filter}
                    ORDER BY rank
                    LIMIT ?
                    """,
                    [fts_query, *params, limit],
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []

            if not rows:
                like = f"%{query}%"
                like_fw = ""
                like_params: list[Any] = [like, like, like]
                if frameworks:
                    placeholders = ",".join("?" for _ in frameworks)
                    like_fw = f"AND framework IN ({placeholders})"
                    like_params.extend(frameworks)
                like_params.append(limit)
                rows = conn.execute(
                    f"""
                    SELECT * FROM docs
                    WHERE (
                        id LIKE ? OR title LIKE ? OR summary LIKE ?
                    )
                    {like_fw}
                    ORDER BY framework, id
                    LIMIT ?
                    """,
                    like_params,
                ).fetchall()

            return [self._row_to_doc(r, self._links_for(conn, r["id"])) for r in rows]

    @staticmethod
    def _to_fts_query(query: str) -> str:
        """Build a forgiving FTS5 query from free text."""
        tokens = [t for t in query.replace('"', " ").split() if t]
        if not tokens:
            return '""'
        parts = []
        for t in tokens:
            safe = t.replace('"', "")
            if not safe:
                continue
            parts.append(f'"{safe}"*')
        return " AND ".join(parts) if parts else '""'

    def related(self, doc_id: str, *, limit: int = 100) -> list[tuple[FrameLink, FrameDoc | None]]:
        """Return outbound links and inbound reverse links with target docs when present.

        Prefer cross-framework edges (atomic/capec/nuclei/…) before noisy
        same-framework software/mitigation fan-out.
        """
        results: list[tuple[FrameLink, FrameDoc | None]] = []
        seen: set[tuple[str, str, str]] = set()

        def add(link: FrameLink, other_id: str, conn: sqlite3.Connection) -> None:
            key = (doc_id, other_id, link.rel)
            if key in seen:
                return
            seen.add(key)
            row = conn.execute("SELECT * FROM docs WHERE id = ?", (other_id,)).fetchone()
            doc = self._row_to_doc(row, self._links_for(conn, row["id"])) if row else None
            results.append((link, doc))

        with self.connection() as conn:
            outbound = conn.execute(
                "SELECT target_id, rel FROM links WHERE source_id = ?",
                (doc_id,),
            ).fetchall()
            inbound = conn.execute(
                "SELECT source_id, rel FROM links WHERE target_id = ?",
                (doc_id,),
            ).fetchall()

            for row in outbound:
                add(FrameLink(target_id=row["target_id"], rel=row["rel"]), row["target_id"], conn)
            for row in inbound:
                add(
                    FrameLink(target_id=row["source_id"], rel=f"reverse:{row['rel']}"),
                    row["source_id"],
                    conn,
                )

        def priority(item: tuple[FrameLink, FrameDoc | None]) -> tuple[int, str]:
            link, doc = item
            fw = doc.framework if doc else link.target_id.split(":", 1)[0]
            # Same-framework uses/mitigates are useful but noisy — sort later
            if fw != doc_id.split(":", 1)[0]:
                return (0, link.rel)
            if link.rel.startswith("reverse:uses"):
                return (2, link.rel)
            return (1, link.rel)

        results.sort(key=priority)
        return results[:limit]
