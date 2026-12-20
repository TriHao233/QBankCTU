"""PostgreSQL + pgvector HNSW Vector Store (ADR-003) with Document Version & Subject Isolation.

Provides:
  - `PgVectorChunkStore`: SQL queries against `v3_document_chunks` + `v3_chunk_embeddings` using `<=>` cosine distance.
  - `InMemoryVectorStore`: Exact cosine vector store with identical isolation semantics for offline unit tests and RAG ablations.
"""

from __future__ import annotations

import math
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


class InMemoryVectorStore:
    """Exact cosine store enforcing document_version_id, index_version_id, and subject_id isolation."""

    def __init__(self) -> None:
        self._chunks: dict[str, IndexedChunkRecord] = {}

    def upsert_chunks(self, records: Sequence[IndexedChunkRecord]) -> int:
        for rec in records:
            self._chunks[rec.chunk_id] = rec
        return len(records)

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
    ) -> list[IndexedChunkRecord]:
        results: list[IndexedChunkRecord] = []
        for rec in self._chunks.values():
            if not rec.retrieval_eligible:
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
        top_k: int = 20,
    ) -> list[tuple[IndexedChunkRecord, float]]:
        candidates = self.list_eligible_chunks(
            document_version_id=document_version_id,
            index_version_id=index_version_id,
            subject_id=subject_id,
            chunk_tier="CHILD",
            section_id=section_id,
        )
        scored = [
            (rec, cosine_similarity(query_vector, rec.embedding))
            for rec in candidates
            if rec.embedding
        ]
        scored.sort(key=lambda item: (-item[1], item[0].chunk_id))
        return scored[: max(1, top_k)]


class PgVectorChunkStore:
    """PostgreSQL + pgvector HNSW store with strict version & subject-level SQL isolation."""

    def __init__(self, connection_factory=None) -> None:
        if connection_factory is None:
            from core.postgres import postgres_connection
            connection_factory = postgres_connection
        self._connect = connection_factory

    def dense_search(
        self,
        *,
        query_vector: Sequence[float],
        document_version_id: str,
        index_version_id: str,
        subject_id: str | None = None,
        section_id: str | None = None,
        top_k: int = 20,
    ) -> list[dict[str, Any]]:
        vec_lit = format_pgvector_literal(query_vector)
        clauses = [
            "c.document_version_id = %s",
            "c.index_version_id = %s",
            "c.chunk_tier = 'CHILD'",
            "c.retrieval_eligible = TRUE",
        ]
        params: list[Any] = [vec_lit, document_version_id, index_version_id]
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
