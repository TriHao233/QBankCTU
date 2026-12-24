"""PostgreSQL + pgvector HNSW Vector Store (ADR-003) with Document Version & Subject Isolation.

Provides:
  - `PgVectorChunkStore`: SQL queries against live `v3_chunks` + `v3_document_versions`
    (with legacy `v3_document_chunks` compatibility) using `<=>` cosine distance and strict
    subject / document_version / non-revoked / READY isolation.
  - `InMemoryVectorStore`: Exact cosine vector store with identical fail-closed isolation
    semantics for offline unit tests and RAG ablations.
"""

from __future__ import annotations

import hashlib
import math
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Sequence


def format_pgvector_literal(vector: Sequence[float]) -> str:
    """Serialize a float vector to pgvector literal syntax `[v1,v2,...]`."""
    return "[" + ",".join(f"{float(v):.8f}" for v in vector) + "]"


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def compute_nfc_sha256(text: str) -> str:
    """Canonical NFC UTF-8 SHA-256 hash matching v3_platform.services.text_digest."""
    return hashlib.sha256(unicodedata.normalize("NFC", text or "").encode("utf-8")).hexdigest()


@dataclass
class IndexedChunkRecord:
    chunk_id: str
    document_id: str
    document_version_id: str
    index_version_id: str
    subject_id: str | None
    chunk_tier: str  # "PARENT" | "CHILD"
    parent_chunk_id: str | None
    section_id: str | None
    heading_path: list[str]
    block_ids: list[str]
    source_span_ids: list[str]
    page_start: int | None
    page_end: int | None
    content: str
    content_hash: str
    token_count: int
    embedding: list[float] = field(default_factory=list)
    retrieval_eligible: bool = True
    parse_status: str = "READY"
    is_revoked: bool = False


class InMemoryVectorStore:
    """Exact cosine store enforcing fail-closed document_version_id, subject_id, READY & non-revoked isolation."""

    def __init__(self) -> None:
        self._chunks: dict[str, IndexedChunkRecord] = {}

    def upsert_chunks(self, records: Sequence[IndexedChunkRecord]) -> int:
        for rec in records:
            self._chunks[rec.chunk_id] = rec
        return len(records)

    def revoke_document_version(self, document_version_id: str) -> int:
        count = 0
        for rec in self._chunks.values():
            if rec.document_version_id == document_version_id:
                rec.is_revoked = True
                rec.retrieval_eligible = False
                count += 1
        return count

    def set_version_parse_status(self, document_version_id: str, parse_status: str) -> int:
        count = 0
        for rec in self._chunks.values():
            if rec.document_version_id == document_version_id:
                rec.parse_status = parse_status
                if parse_status != "READY":
                    rec.retrieval_eligible = False
                count += 1
        return count

    def get_chunk(self, chunk_id: str) -> IndexedChunkRecord | None:
        return self._chunks.get(chunk_id)

    def list_eligible_chunks(
        self,
        *,
        document_version_id: str,
        index_version_id: str | None = None,
        subject_id: str | None = None,
        chunk_tier: str = "CHILD",
        section_id: str | None = None,
        allowed_section_ids: Sequence[str] | None = None,
    ) -> list[IndexedChunkRecord]:
        if not document_version_id:
            return []
        sec_set = set(allowed_section_ids) if allowed_section_ids is not None else None
        results: list[IndexedChunkRecord] = []
        for rec in self._chunks.values():
            if not rec.retrieval_eligible:
                continue
            if rec.is_revoked or rec.parse_status != "READY":
                continue
            if rec.document_version_id != document_version_id:
                continue
            if index_version_id is not None and rec.index_version_id != index_version_id:
                continue
            if subject_id is not None and rec.subject_id != subject_id:
                continue
            if rec.chunk_tier != chunk_tier:
                continue
            if section_id is not None and rec.section_id != section_id:
                continue
            if sec_set is not None and rec.section_id not in sec_set:
                continue
            if not rec.source_span_ids:
                continue
            results.append(rec)
        return results

    def dense_search(
        self,
        *,
        query_vector: Sequence[float],
        document_version_id: str,
        index_version_id: str | None = None,
        subject_id: str | None = None,
        section_id: str | None = None,
        allowed_section_ids: Sequence[str] | None = None,
        top_k: int = 20,
    ) -> list[tuple[IndexedChunkRecord, float]]:
        candidates = self.list_eligible_chunks(
            document_version_id=document_version_id,
            index_version_id=index_version_id,
            subject_id=subject_id,
            chunk_tier="CHILD",
            section_id=section_id,
            allowed_section_ids=allowed_section_ids,
        )
        scored = [
            (rec, cosine_similarity(query_vector, rec.embedding))
            for rec in candidates
            if rec.embedding
        ]
        scored.sort(key=lambda item: (-item[1], item[0].chunk_id))
        return scored[: max(1, top_k)]


class PgVectorChunkStore:
    """PostgreSQL + pgvector HNSW store with strict version, subject, READY, non-revoked & span SQL isolation."""

    def __init__(self, connection_factory=None, *, table_mode: str = "v3_chunks") -> None:
        if connection_factory is None:
            from core.postgres import postgres_connection
            connection_factory = postgres_connection
        self._connect = connection_factory
        self._table_mode = table_mode

    def dense_search(
        self,
        *,
        query_vector: Sequence[float],
        document_version_id: str,
        index_version_id: str | None = None,
        subject_id: str | None = None,
        section_id: str | None = None,
        allowed_section_ids: Sequence[str] | None = None,
        top_k: int = 20,
    ) -> list[dict[str, Any]]:
        if not document_version_id:
            return []
        vec_lit = format_pgvector_literal(query_vector)
        if self._table_mode == "v3_chunks":
            clauses = [
                "c.document_version_id = %s",
                "c.chunk_level = 'CHILD'",
                "c.embedding IS NOT NULL",
                "dv.is_revoked = FALSE",
                "dv.parse_status = 'READY'",
                "jsonb_array_length(c.source_span_ids) > 0",
                (
                    "NOT EXISTS ("
                    "SELECT 1 FROM jsonb_array_elements_text(c.source_span_ids) AS sid(val) "
                    "LEFT JOIN v3_source_spans s ON s.id = sid.val "
                    "WHERE s.id IS NULL OR s.is_unreadable = TRUE "
                    "OR s.document_version_id <> c.document_version_id "
                    "OR s.subject_id <> c.subject_id)"
                ),
            ]
            params: list[Any] = [vec_lit, document_version_id]
            if subject_id is not None:
                clauses.append("c.subject_id = %s")
                clauses.append("dv.subject_id = %s")
                params.extend([subject_id, subject_id])
            if section_id is not None:
                clauses.append("c.section_id = %s")
                params.append(section_id)
            if allowed_section_ids is not None:
                sec_list = list(allowed_section_ids)
                if not sec_list:
                    return []
                clauses.append("c.section_id = ANY(%s)")
                params.append(sec_list)
            params.extend([vec_lit, max(1, top_k)])
            sql = f"""
                SELECT
                    c.id AS chunk_id,
                    dv.document_id,
                    c.document_version_id,
                    c.subject_id,
                    c.parent_chunk_id,
                    c.section_id,
                    c.heading_path,
                    c.block_ids,
                    c.source_span_ids,
                    c.page_numbers,
                    c.content,
                    c.token_count,
                    (1.0 - (c.embedding <=> %s::vector)) AS cosine_similarity
                FROM v3_chunks AS c
                JOIN v3_document_versions AS dv ON dv.id = c.document_version_id
                WHERE {' AND '.join(clauses)}
                ORDER BY c.embedding <=> %s::vector ASC
                LIMIT %s
            """
            with self._connect() as conn:
                conn.execute("SET LOCAL hnsw.ef_search = 100")
                conn.execute("SET LOCAL hnsw.iterative_scan = strict_order")
                rows = conn.execute(sql, tuple(params)).fetchall()
                return [dict(row) for row in rows]

        # Legacy v3_document_chunks + v3_chunk_embeddings compatibility
        clauses = [
            "c.document_version_id = %s",
            "c.chunk_tier = 'CHILD'",
            "c.retrieval_eligible = TRUE",
        ]
        params = [vec_lit, document_version_id]
        if index_version_id is not None:
            clauses.append("c.index_version_id = %s")
            params.append(index_version_id)
        if subject_id is not None:
            clauses.append("c.subject_id = %s")
            params.append(subject_id)
        if section_id is not None:
            clauses.append("c.section_id = %s")
            params.append(section_id)
        params.extend([vec_lit, max(1, top_k)])
        sql = f"""
            SELECT
                c.id AS chunk_id,
                c.document_id,
                c.document_version_id,
                c.index_version_id,
                c.subject_id,
                c.parent_chunk_id,
                c.section_id,
                c.heading_path,
                c.block_ids,
                c.source_span_ids,
                c.page_start,
                c.page_end,
                c.content,
                c.content_hash,
                c.token_count,
                (1.0 - (e.embedding <=> %s::vector)) AS cosine_similarity
            FROM v3_chunk_embeddings AS e
            JOIN v3_document_chunks AS c ON c.id = e.chunk_id
            WHERE {' AND '.join(clauses)}
            ORDER BY e.embedding <=> %s::vector ASC
            LIMIT %s
        """
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(row) for row in rows]
