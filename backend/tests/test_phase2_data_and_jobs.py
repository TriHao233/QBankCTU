"""Phase 2 Data Architecture, SQL Migrations, pgvector Store, and Fenced Job Queue tests."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest

from core import interfaces
from core.pg_queue import FencingTokenError, InMemoryJobQueue, utc_now
from modules.rag.pgvector_store import IndexedChunkRecord, InMemoryVectorStore, format_pgvector_literal

ALEMBIC_VERSIONS_DIR = Path(__file__).resolve().parents[1] / "v3_alembic" / "versions"


def test_v3_alembic_migrations_exist_and_contain_required_ddl():
    files = sorted(p.name for p in ALEMBIC_VERSIONS_DIR.glob("*.py"))
    assert "0001_v3_final_initial_schema.py" in files
    assert "0002_v3_fencing_and_exports.py" in files

    m1 = (ALEMBIC_VERSIONS_DIR / "0001_v3_final_initial_schema.py").read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector" in m1
    assert "fn_v3_question_version_immutable_content" in m1

    m2 = (ALEMBIC_VERSIONS_DIR / "0002_v3_fencing_and_exports.py").read_text(encoding="utf-8")
    assert "uq_v3_questions_idem_key" in m2
    assert "uq_v3_eval_idem_key" in m2
    assert "fk_v3_exam_exports_variant_id" in m2


def test_hexagonal_adapter_protocols_declared():
    for name in (
        "DocumentParser",
        "OCREngine",
        "EmbeddingProvider",
        "RerankingProvider",
        "RetrievalProvider",
        "GeneratorProvider",
        "EvaluatorProvider",
        "ObjectStorageProvider",
        "IdentityProvider",
    ):
        assert hasattr(interfaces, name), f"Missing protocol {name}"


def test_fenced_job_queue_idempotency_takeover_and_dead_letter():
    q = InMemoryJobQueue()
    j1 = q.enqueue(job_type="QUESTION_GENERATE", payload={"n": 2}, idempotency_key="req-1", max_attempts=2)
    j1_dup = q.enqueue(job_type="QUESTION_GENERATE", payload={"n": 2}, idempotency_key="req-1", max_attempts=2)
    assert j1.id == j1_dup.id

    t0 = utc_now()
    claimed_w1 = q.claim_next(worker_id="worker-1", lease_seconds=30, now=t0)
    assert claimed_w1 is not None
    assert claimed_w1.fencing_token == 1
    assert claimed_w1.attempts == 1

    # Lease expires -> worker-2 takes over with fencing_token=2
    t1 = t0 + timedelta(seconds=60)
    claimed_w2 = q.claim_next(worker_id="worker-2", lease_seconds=30, now=t1)
    assert claimed_w2 is not None
    assert claimed_w2.id == j1.id
    assert claimed_w2.fencing_token == 2

    # Stale worker-1 cannot commit or heartbeat!
    assert q.heartbeat(job_id=j1.id, worker_id="worker-1", fencing_token=1, now=t1) is False
    with pytest.raises(FencingTokenError):
        q.complete(job_id=j1.id, worker_id="worker-1", fencing_token=1, result={"ok": True})

    # Attempt 2 fails with retryable technical error -> DEAD_LETTER (max_attempts=2)
    failed = q.fail_or_retry(
        job_id=j1.id,
        worker_id="worker-2",
        fencing_token=2,
        error_code="LLM_TIMEOUT",
        error_message="Ollama timed out",
        retryable=True,
        now=t1,
    )
    assert failed.status == "DEAD_LETTER"


def test_pgvector_store_version_and_subject_isolation():
    store = InMemoryVectorStore()
    store.upsert_chunks([
        IndexedChunkRecord(
            chunk_id="c1", document_id="d1", document_version_id="dv1", index_version_id="iv1",
            subject_id="subj-A", chunk_tier="CHILD", parent_chunk_id="p1", section_id="s1",
            heading_path=["Ch1"], block_ids=["b1"], source_span_ids=["sp1"],
            page_start=1, page_end=1, content="Stack LIFO", content_hash="h1", token_count=5,
            embedding=[1.0, 0.0],
        ),
        IndexedChunkRecord(
            chunk_id="c2", document_id="d1", document_version_id="dv2", index_version_id="iv2",
            subject_id="subj-A", chunk_tier="CHILD", parent_chunk_id="p2", section_id="s1",
            heading_path=["Ch1"], block_ids=["b2"], source_span_ids=["sp2"],
            page_start=1, page_end=1, content="Stack LIFO v2", content_hash="h2", token_count=5,
            embedding=[1.0, 0.0],
        ),
        IndexedChunkRecord(
            chunk_id="c3", document_id="d2", document_version_id="dv1", index_version_id="iv1",
            subject_id="subj-B", chunk_tier="CHILD", parent_chunk_id="p3", section_id="s2",
            heading_path=["Ch1"], block_ids=["b3"], source_span_ids=["sp3"],
            page_start=1, page_end=1, content="Other subject secret", content_hash="h3", token_count=5,
            embedding=[1.0, 0.0],
        ),
    ])
    hits = store.dense_search(
        query_vector=[1.0, 0.0],
        document_version_id="dv1",
        index_version_id="iv1",
        subject_id="subj-A",
        top_k=5,
    )
    assert [c.chunk_id for c, _ in hits] == ["c1"]
    assert format_pgvector_literal([0.5, -0.25]) == "[0.50000000,-0.25000000]"
