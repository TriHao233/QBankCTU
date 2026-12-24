"""PostgreSQL + pgvector + Docling + Stage-Managed Dual-LLM AI Execution Pipeline.

Key invariants implemented:
- Zero in-memory authoritative persistence (FIX-02): all spans, KUs, chunks, vectors, DRAFTs,
  immutable versions, and evaluation reports are persisted directly in PostgreSQL + pgvector.
- Real pgvector HNSW SQL similarity search with strict server-side subject/version/revocation filters (EXP-01).
- Stage-based CPU model lifecycle (`release_cpu_models()` + glibc `malloc_trim(0)`) freeing ~4 GB RAM
  BEFORE acquiring the cross-process PostgreSQL `v3_gpu_leases` lock for Ollama Model A / Model B (FIX-13, EXP-14).
- Real Docling Serve HTTP OCR integration for scanned PDFs without re-OCR'ing clean text layers (FIX-14).
- Corrective refinement ALWAYS inserts a NEW immutable V3QuestionVersion row (FIX-06, BR-014).
"""
from __future__ import annotations

import ctypes
import gc
import tempfile
import time
import json
import hashlib
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import structlog
from v3_platform.telemetry import ai_tracer, mark
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from modules.documents.ingest.base import ParseContext
from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.parsers.docx import DocxParser
from modules.documents.ingest.parsers.markdown import MarkdownParser
from modules.documents.ingest.parsers.pdf import PdfParser
from modules.documents.ingest.parsers.text import TextParser
from modules.evaluation.blind_solver import build_blind_solver_input
from modules.evaluation.evidence_verifier import prepare_independent_evidence
from modules.evaluation.gpu_scheduler import (
    GLOBAL_CPU_RESIDENCY_MANAGER,
    GpuLeaseOwnershipError,
    bind_acquired_gpu_token,
    configure_cpu_threads,
    get_active_abort_check,
    get_active_gpu_lease_context,
    mark_pg_gpu_handoff_state,
    renew_pg_gpu_lease_fenced,
    trim_process_memory,
)
from modules.evaluation.ollama_v3_clients import (
    OllamaBlindSolverClient,
    OllamaGeneratorV3Client,
    OllamaGroupedPedagogicalEvaluator,
    OllamaSemanticEvidenceVerifier,
    OllamaTargetedRepairHandler,
    get_ollama_model_digest,
    unload_ollama_model_verified,
)
from modules.evaluation.refinement import repair_changes_content, select_remediation_plan
from modules.evaluation.scoring_engine import IndependentEvaluatorPipeline
from modules.generation.blueprint import BlueprintSolution
from modules.generation.generator_v3 import (
    EvidenceFirstGenerator,
    SemanticQuestionDeduplicator,
)
from modules.knowledge.extractor import OfficialCLO, build_global_knowledge_map
from modules.rag.bm25 import OkapiBM25Index
from modules.rag.hybrid_v3 import (
    BgeM3CPUProvider,
    HashDenseEmbeddingProvider,
    HybridRAGRetriever,
    RetrievalScope,
)
from modules.rag.parent_child import ChildChunk, ParentChunk, build_parent_child_chunks
from modules.rag.reranker import BgeRerankerV2M3Provider
from v3_platform.config import get_v3_settings
from v3_platform.db import unit_of_work
from v3_platform.models import (
    V3CLO,
    V3BlindAttempt,
    V3EvaluationBatch,
    V3EvaluationRun,
    V3Chunk,
    V3DocumentVersion,
    V3ExtractionIssue,
    V3GenerationPlan,
    V3KnowledgeUnit,
    V3Question,
    V3QuestionVersion,
    V3SourceSpan,
)
from v3_platform.queue_service import (
    JobExecutionContext,
    StaleFenceError,
    acquire_gpu_lease,
    assert_fenced_job_ownership,
    emit_job_event,
    is_job_cancel_requested,
    release_gpu_lease,
    renew_job_lease,
)
from v3_platform.services import (
    comparison_stems,
    subject_comparisons,
    text_digest,
    hydrate_question_v3,
    insert_immutable_question_revision,
    persist_evaluation_run,
    persist_new_question_draft,
)
from v3_platform.storage import ContentAddressedStorage

logger = structlog.get_logger("qbankctu.ai_pipeline")


def _malloc_trim() -> None:
    """Release tracked CPU models per scheduling policy and return freed pages via glibc `malloc_trim(0)` (T42)."""
    cfg = get_v3_settings()
    if cfg.release_cpu_models_after_stage or cfg.resource_scheduling_policy == "sequential_stage_unload":
        GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason="stage_malloc_trim")
        return
    GLOBAL_CPU_RESIDENCY_MANAGER.evict_expired(ttl_seconds=cfg.cpu_model_ttl_seconds)
    trim_process_memory()


from types import SimpleNamespace


class _PgVectorBackedStore:
    """Adapter exposing PostgreSQL + pgvector HNSW SQL cosine search to HybridRAGRetriever (EXP-01 winner)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self._last_mode = "pgvector_hnsw"

    def upsert_chunks(self, _records: list[Any]) -> None:
        return None

    def dense_search(
        self,
        *,
        query_vector: list[float],
        document_version_id: str,
        subject_id: str | None = None,
        top_k: int = 20,
    ) -> list[tuple[Any, float]]:
        if not document_version_id:
            return []
        vec_lit = "[" + ",".join(f"{float(x):.6f}" for x in query_vector) + "]"
        params: dict[str, Any] = {
            "qvec": vec_lit,
            "doc_ver": document_version_id,
            "top_k": int(top_k),
        }
        subj_clause = ""
        if subject_id:
            subj_clause = "AND c.subject_id = :subj_id AND dv.subject_id = :subj_id"
            params["subj_id"] = subject_id

        with unit_of_work() as lookup:
            lookup.execute(text("SET LOCAL hnsw.ef_search = 100"))
            lookup.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
            rows = lookup.execute(
                text(
                    f"""
                    SELECT c.id, 1.0 - (c.embedding <=> CAST(:qvec AS vector)) AS sim
                    FROM v3_chunks c
                    JOIN v3_document_versions dv ON dv.id = c.document_version_id
                    WHERE c.chunk_level = 'CHILD'
                      AND c.embedding IS NOT NULL
                      AND dv.is_revoked = FALSE
                      AND dv.parse_status = 'READY'
                      AND jsonb_array_length(c.source_span_ids) > 0
                      AND NOT EXISTS (
                          SELECT 1
                          FROM jsonb_array_elements_text(c.source_span_ids) AS sid(val)
                          LEFT JOIN v3_source_spans s ON s.id = sid.val
                          WHERE s.id IS NULL
                             OR s.is_unreadable = TRUE
                             OR s.document_version_id <> c.document_version_id
                             OR s.subject_id <> c.subject_id
                      )
                      AND c.document_version_id = :doc_ver
                      {subj_clause}
                    ORDER BY c.embedding <=> CAST(:qvec AS vector)
                    LIMIT :top_k
                    """
                ),
                params,
            ).fetchall()
        return [(SimpleNamespace(chunk_id=str(r[0])), float(r[1])) for r in rows]


def build_pg_hybrid_retriever(
    db: Session,
    *,
    subject_id: str,
    document_version_ids: list[str],
    embedder: Any,
    reranker: Any,
) -> HybridRAGRetriever:
    """Hydrate authorized READY non-revoked parent/child metadata & Okapi BM25 over PostgreSQL rows + live pgvector dense SQL."""
    retriever = HybridRAGRetriever(
        embedding_provider=embedder,
        reranker=reranker,
        vector_store=_PgVectorBackedStore(db),
    )
    if not document_version_ids:
        return retriever

    # Strict fail-closed version eligibility: ONLY READY, non-revoked versions in exact subject_id
    ready_ver_rows = db.execute(
        select(V3DocumentVersion.id, V3DocumentVersion.document_id, V3DocumentVersion.parse_status, V3DocumentVersion.is_revoked)
        .where(
            V3DocumentVersion.id.in_(document_version_ids),
            V3DocumentVersion.subject_id == subject_id,
        )
    ).all()
    eligible_ver_ids: list[str] = []
    for vid, _did, pstatus, is_rev in ready_ver_rows:
        if is_rev:
            retriever.mark_version_revoked(str(vid))
        elif pstatus != "READY":
            retriever.mark_version_quarantined(str(vid), parse_status=str(pstatus))
        else:
            eligible_ver_ids.append(str(vid))

    if not eligible_ver_ids:
        return retriever

    # Verify DB source spans fail-closed: exact version, subject, readable, and exact NFC content_hash
    span_rows = db.execute(
        select(V3SourceSpan).where(
            V3SourceSpan.subject_id == subject_id,
            V3SourceSpan.document_version_id.in_(eligible_ver_ids),
            V3SourceSpan.is_unreadable.is_(False),
        )
    ).scalars().all()
    valid_spans_by_ver: dict[str, set[str]] = {}
    span_texts_by_ver: dict[str, dict[str, tuple[str, str]]] = {}
    for sp in span_rows:
        if sp.content_hash == text_digest(sp.exact_text):
            ver_key = str(sp.document_version_id)
            valid_spans_by_ver.setdefault(ver_key, set()).add(str(sp.id))
            span_texts_by_ver.setdefault(ver_key, {})[str(sp.id)] = (sp.exact_text, sp.content_hash)
    for ver_key, sp_map in span_texts_by_ver.items():
        retriever.register_canonical_spans(ver_key, sp_map)

    rows = db.execute(
        select(V3Chunk, V3DocumentVersion.document_id)
        .join(V3DocumentVersion, V3DocumentVersion.id == V3Chunk.document_version_id)
        .where(
            V3Chunk.subject_id == subject_id,
            V3Chunk.document_version_id.in_(eligible_ver_ids),
            V3DocumentVersion.subject_id == subject_id,
            V3DocumentVersion.is_revoked.is_(False),
            V3DocumentVersion.parse_status == "READY",
        )
    ).all()

    bm25_payload: list[tuple[str, str, dict[str, Any]]] = []
    child_idx = 0
    for r, doc_id in rows:
        span_ids = list(r.source_span_ids or [])
        if not span_ids:
            continue
        ver_valid_spans = valid_spans_by_ver.get(str(r.document_version_id), set())
        if any(str(sid) not in ver_valid_spans for sid in span_ids):
            continue
        if r.chunk_level == "PARENT":
            retriever._parents[r.id] = ParentChunk(
                parent_chunk_id=r.id,
                document_id=str(doc_id),
                document_version_id=r.document_version_id,
                section_id=r.section_id,
                heading_path=list(r.heading_path or []),
                content=r.content,
                content_hash=text_digest(r.content),
                token_count=r.token_count,
                block_ids=list(r.block_ids or []),
                source_span_ids=span_ids,
                page_numbers=list(r.page_numbers or []),
            )
        else:
            ch = ChildChunk(
                chunk_id=r.id,
                parent_chunk_id=r.parent_chunk_id or "",
                document_id=str(doc_id),
                document_version_id=r.document_version_id,
                section_id=r.section_id,
                heading_path=list(r.heading_path or []),
                chunk_index=child_idx,
                content=r.content,
                content_hash=text_digest(r.content),
                token_count=r.token_count,
                block_ids=list(r.block_ids or []),
                source_span_ids=span_ids,
                page_numbers=list(r.page_numbers or []),
            )
            child_idx += 1
            retriever._children[r.id] = ch
            retriever._chunk_subject[r.id] = subject_id
            bm25_payload.append(
                (
                    r.id,
                    r.content,
                    {
                        "document_id": str(doc_id),
                        "document_version_id": r.document_version_id,
                        "section_id": r.section_id,
                        "parent_chunk_id": r.parent_chunk_id or "",
                        "subject_id": subject_id,
                    },
                )
            )
    if bm25_payload:
        retriever.bm25.add_documents(bm25_payload)
    return retriever


def _call_docling_ocr_if_needed(raw_bytes: bytes, file_name: str, parsed_text_len: int) -> tuple[str | None, str]:
    """Invoke live Docling Serve container for scanned/image PDFs when local text layer is inadequate (G02 / EXP-03)."""
    if parsed_text_len >= 80:
        return None, "pypdf_text_layer"
    cfg = get_v3_settings()
    try:
        with httpx.Client(timeout=180.0) as client:
            resp = client.post(
                f"{cfg.docling_url}/v1/convert/file",
                files={"files": (file_name, raw_bytes, "application/pdf")},
                data={
                    "to_formats": ["md", "json"],
                    "do_ocr": "true",
                    "force_ocr": "true",
                    "images_scale": "2.0",
                    "do_table_structure": "true",
                    "ocr_preset": "tesseract",
                    "ocr_lang": ["vie", "eng"],
                },
            )
            if resp.status_code == 200:
                body = resp.json()
                md_text = str(((body.get("document") or {}).get("md_content")) or "")
                if md_text.strip():
                    return md_text, "docling_tesseract_ocr"
    except Exception as exc:
        logger.warning("docling_ocr_call_failed", file_name=file_name, error=str(exc))
    return None, "pypdf_fallback_low_text"


def _make_embedder():
    cfg = get_v3_settings()
    if cfg.use_real_bge_m3:
        policy = (
            "bounded_residency"
            if cfg.resource_scheduling_policy == "bounded_residency" and not cfg.release_cpu_models_after_stage
            else "sequential_stage_unload"
        )
        return GLOBAL_CPU_RESIDENCY_MANAGER.acquire(
            f"embedder:{cfg.embedding_model}",
            lambda: BgeM3CPUProvider(model_name=cfg.embedding_model),
            policy=policy,  # type: ignore[arg-type]
            ttl_seconds=cfg.cpu_model_ttl_seconds,
            cpu_threads=cfg.cpu_model_threads,
        )
    configure_cpu_threads(cfg.cpu_model_threads)
    return HashDenseEmbeddingProvider(dim=cfg.embedding_dim)


def _make_reranker():
    cfg = get_v3_settings()
    if cfg.use_real_reranker:
        policy = (
            "bounded_residency"
            if cfg.resource_scheduling_policy == "bounded_residency" and not cfg.release_cpu_models_after_stage
            else "sequential_stage_unload"
        )
        return GLOBAL_CPU_RESIDENCY_MANAGER.acquire(
            f"reranker:{cfg.reranker_model}",
            lambda: BgeRerankerV2M3Provider(model_name=cfg.reranker_model),
            policy=policy,  # type: ignore[arg-type]
            ttl_seconds=cfg.cpu_model_ttl_seconds,
            cpu_threads=cfg.cpu_model_threads,
        )
    configure_cpu_threads(cfg.cpu_model_threads)
    return BgeRerankerV2M3Provider(model_name="disabled-offline")


def _wait_and_acquire_gpu_lease(worker_id: str, model_name: str, max_wait_sec: float | None = None) -> int:
    cfg = get_v3_settings()
    abort_check = get_active_abort_check()
    if abort_check is not None:
        abort_check()
    if cfg.release_cpu_models_after_stage or cfg.resource_scheduling_policy == "sequential_stage_unload":
        GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason=f"before_gpu_lease:{model_name}")
    wait_limit = float(cfg.gpu_lease_wait_seconds) if max_wait_sec is None else float(max_wait_sec)
    deadline = time.monotonic() + wait_limit
    t0 = time.monotonic()
    poll_sleep = 1.0
    while time.monotonic() < deadline:
        if abort_check is not None:
            abort_check()
        with unit_of_work() as db:
            # Detect dirty expired-lease takeover BEFORE acquire_gpu_lease overwrites the previous holder row!
            dirty_prev: tuple[str, int, str | None] | None = None
            gctx_cur = get_active_gpu_lease_context()
            strict_pg = gctx_cur is not None and gctx_cur.mode == "official_worker" and gctx_cur.require_durable_handoff
            try:
                from sqlalchemy import func
                from v3_platform.models import V3GpuLease

                prev_row = db.get(V3GpuLease, "gpu:ollama:0")
                now_db = db.scalar(select(func.clock_timestamp()))
                if (
                    prev_row is not None
                    and getattr(prev_row, "holder_worker_id", None) is not None
                    and getattr(prev_row, "lease_expires_at", None) is not None
                    and now_db is not None
                    and prev_row.lease_expires_at <= now_db
                ):
                    dirty_prev = (
                        str(prev_row.holder_worker_id),
                        int(prev_row.fencing_token),
                        prev_row.active_model,
                    )
            except Exception:
                if strict_pg:
                    raise
                dirty_prev = None
            tok = acquire_gpu_lease(
                db,
                worker_id=worker_id,
                model_name=model_name,
                lease_seconds=int(cfg.gpu_lease_seconds),
            )
            if tok is not None:
                if dirty_prev is not None:
                    mark_pg_gpu_handoff_state(
                        db,
                        resource_name="gpu:ollama:0",
                        state="UNCERTAIN_TAKEOVER",
                        worker_id=dirty_prev[0],
                        fencing_token=dirty_prev[1],
                        active_model=dirty_prev[2],
                    )
                bind_acquired_gpu_token(tok, model_name=model_name)
                if abort_check is not None:
                    try:
                        abort_check()
                    except Exception:
                        release_gpu_lease(db, worker_id=worker_id, fencing_token=tok)
                        gctx = get_active_gpu_lease_context()
                        if gctx is not None:
                            gctx.clear_token_if_matches(tok)
                        raise
                waited_ms = round((time.monotonic() - t0) * 1000.0, 2)
                if waited_ms > 50.0:
                    logger.info("gpu_lease_acquired", worker_id=worker_id, model=model_name, fencing_token=tok, waited_ms=waited_ms)
                return tok
        rem = deadline - time.monotonic()
        if rem <= 0.0:
            break
        time.sleep(min(poll_sleep, rem))
        poll_sleep = min(2.5, poll_sleep + 0.5)
    raise TimeoutError(f"Timed out waiting for distributed GPU lease for model {model_name}")


def _renew_or_abort(db: Session, ctx: JobExecutionContext) -> None:
    ctx.check_aborted()
    cfg = get_v3_settings()
    if not renew_job_lease(
        db,
        job_id=ctx.job_id,
        fencing_token=ctx.fencing_token,
        worker_id=ctx.worker_id,
        lease_seconds=int(cfg.worker_lease_seconds),
    ):
        ctx.abort_event.set()
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="LEASE_RENEWAL_REJECTED")
    gctx = get_active_gpu_lease_context()
    if gctx is not None and gctx.mode == "official_worker":
        gpu_tok, active_model, _, _ = gctx.snapshot()
        if gpu_tok is not None:
            ok, reason = renew_pg_gpu_lease_fenced(
                db,
                resource_name=gctx.resource_name,
                worker_id=gctx.worker_id,
                fencing_token=gpu_tok,
                lease_seconds=int(cfg.gpu_lease_seconds),
            )
            if ok:
                gctx.touch_renewed()
            elif reason == "ALREADY_RELEASED":
                gctx.clear_token_if_matches(gpu_tok)
            else:
                gctx.mark_token_lost(gpu_tok, reason)
                raise GpuLeaseOwnershipError(
                    f"GPU lease renewal rejected for worker={gctx.worker_id} token={gpu_tok}: {reason}",
                    reason=reason,
                    operation="gpu_lease_renew",
                    model_name=active_model or "",
                    resource_name=gctx.resource_name,
                    worker_id=gctx.worker_id,
                    gpu_fencing_token=gpu_tok,
                    job_id=ctx.job_id,
                    execution_id=gctx.execution_id,
                )


def _extract_scan_pages(path: Path, parsed: Any, context: ParseContext, ctx: JobExecutionContext) -> list[int]:
    """Preserve page numbers, never re-OCR good pages of mixed PDFs, and apply fail-closed G02 OCR usability/quarantine gate."""
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter

    from modules.documents.ingest.parsers.common import make_block
    from modules.documents.ingest.parsers.pdf import _blocks_from_text
    from modules.documents.ingest.quality import assess_ocr_page_usability
    from modules.ocr.docling_engine import ocr_pdf_pages_with_metadata

    pages = [i for i, u in enumerate(parsed.units, 1) if u.quality.get("requires_ocr") or not u.raw_text.strip()]
    if not pages:
        return []

    cfg = get_v3_settings()
    reader = PdfReader(path)
    quarantined_pages: list[int] = []
    ocr_assessments: dict[int, dict[str, Any]] = {}
    ocr_pages_attempted: list[int] = []

    for number in pages:
        ctx.check_aborted()
        ocr_pages_attempted.append(number)
        writer = PdfWriter()
        writer.add_page(reader.pages[number - 1])
        page_bytes = BytesIO()
        writer.write(page_bytes)
        raw_page_bytes = page_bytes.getvalue()

        text = ""
        structured_blocks: list[dict[str, Any]] = []
        diagnostics: dict[str, Any] = {}
        try:
            ocr_map = ocr_pdf_pages_with_metadata(
                str(path),
                [number],
                docling_url=cfg.docling_url,
                ocr_preset="tesseract",
                ocr_langs=("vie", "eng"),
                images_scale=2.0,
            )
            page_res = ocr_map.get(number) or {}
            text = str(page_res.get("text") or "").strip()
            structured_blocks = list(page_res.get("structured_blocks") or [])
            diagnostics = dict(page_res.get("diagnostics") or {})
        except Exception as exc:
            logger.warning("docling_selective_ocr_page_failed", page=number, error=str(exc)[:240])
            fallback_text, _ = _call_docling_ocr_if_needed(raw_page_bytes, f"page-{number}.pdf", 0)
            text = str(fallback_text or "").strip()
            structured_blocks = []
            diagnostics = {
                "engine": "docling_text_only_fallback",
                "structured_metadata_verified": False,
                "docling_status_ok": False,
                "json_structure_valid": False,
                "fallback_text_only": True,
                "error": str(exc)[:240],
                "table_count": None,
                "picture_count": None,
                "formula_count": None,
                "code_count": None,
            }

        assessment = assess_ocr_page_usability(
            text=text,
            structured_blocks=structured_blocks,
            diagnostics=diagnostics,
            raw_pdf_bytes=raw_page_bytes,
            page_index=0,
        )
        ocr_assessments[number] = assessment
        unit = parsed.units[number - 1]
        unit.quality["ocr_usability"] = assessment

        if text and assessment["auto_usable"]:
            unit.raw_text = text
            typed_blocks = _blocks_from_text(
                text,
                context,
                page_number=number,
                extractor="docling",
                extraction_method="docling_tesseract_selective_ocr",
                confidence=float(assessment["quality_score"]),
            )
            unit.content_blocks = typed_blocks or [make_block(
                context, location_key=f"ocr-page-{number}", index=number, block_type="prose",
                content=text, source_location={"page": number}, page_number=number,
                extractor="docling", extraction_method="docling_tesseract_selective_ocr",
                validation_status="passed", confidence=float(assessment["quality_score"]),
            )]
            unit.quality["status"] = "passed"
            unit.quality["requires_ocr"] = False
        else:
            quarantined_pages.append(number)
            unit.raw_text = text
            unit.content_blocks = [make_block(
                context, location_key=f"ocr-page-{number}", index=number, block_type="prose",
                content=text, source_location={"page": number}, page_number=number,
                extractor="docling", extraction_method="page_selective_ocr_quarantined",
                validation_status="needs_review" if text else "failed",
                confidence=min(0.35, float(assessment["quality_score"])) if text else 0.0,
            )]
            unit.quality["status"] = "needs_review"

    if isinstance(parsed.stats, dict):
        parsed.stats["ocr_pages_attempted"] = ocr_pages_attempted
        parsed.stats["ocr_pages_auto_usable"] = [p for p in ocr_pages_attempted if p not in quarantined_pages]
        parsed.stats["ocr_pages_quarantined"] = quarantined_pages
        parsed.stats["ocr_page_assessments"] = {str(k): v for k, v in ocr_assessments.items()}
    return quarantined_pages


def execute_document_process_job(
    *,
    job_id: str,
    fencing_token: int,
    payload: dict[str, Any],
    worker_id: str = "",
    job_ctx: JobExecutionContext | None = None,
) -> dict[str, Any]:
    """Full persistent document ingestion: ObjectStore -> Parse/Docling OCR -> Canonical -> KUs -> Chunks -> pgvector."""
    doc_ver_id = str(payload["document_version_id"])
    subject_id = str(payload["subject_id"])
    file_name = str(payload["file_name"])
    mime_type = str(payload.get("mime_type") or "application/octet-stream")
    object_key = str(payload["object_key"])
    sha256_hash = str(payload["sha256_hash"])
    ctx = job_ctx or JobExecutionContext(
        job_id=job_id, fencing_token=fencing_token, worker_id=worker_id, subject_id=subject_id
    )

    storage = ContentAddressedStorage()
    raw_bytes = storage.get_bytes(object_key, expected_sha256=sha256_hash)

    with unit_of_work() as db:
        assert_fenced_job_ownership(db, ctx, require_document_version_id=doc_ver_id)
        emit_job_event(db, job_id=job_id, event_type="job.progress", stage="PARSING", progress_pct=15, ctx=ctx)

    ext = Path(file_name).suffix.lstrip(".").lower()
    parser_map = {
        "pdf": PdfParser(ocr_page_extractor=None),
        "docx": DocxParser(),
        "md": MarkdownParser(),
        "markdown": MarkdownParser(),
        "txt": TextParser(),
    }
    if ext not in parser_map:
        raise ValueError(f"Unsupported document extension: {ext}")

    parser_engine = f"local_{ext}_parser"
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / Path(file_name).name
        p.write_bytes(raw_bytes)
        context = ParseContext(document_id=str(payload["document_id"]), source_file_name=p.name,
                               source_uri=object_key, mime_type=mime_type, document_type=ext)
        parsed = parser_map[ext].parse(p, context)
        pages_for_review = []
        if ext == "pdf":
            pages_for_review = _extract_scan_pages(p, parsed, context, ctx)
            attempted_ocr = list((parsed.stats or {}).get("ocr_pages_attempted") or [])
            if pages_for_review:
                parser_engine = "docling_selective_ocr_quarantined"
            elif attempted_ocr:
                parser_engine = "docling_selective_ocr_auto_usable"
            else:
                parser_engine = "pypdf_text_layer"

    canonical = build_canonical_document(parsed, document_version_id=doc_ver_id)
    if pages_for_review or any(issue.blocks_evidence_use for issue in canonical.extraction_issues):
        canonical.metadata["pages_for_review"] = pages_for_review
        ocr_assess = (parsed.stats or {}).get("ocr_page_assessments") or {}
        canonical.metadata["quarantine_reasons"] = {
            str(pg): (ocr_assess.get(str(pg)) or {}).get("reasons") or ["UNRELIABLE_OR_UNREADABLE_OCR"]
            for pg in pages_for_review
        }
        with unit_of_work() as db:
            assert_fenced_job_ownership(db, ctx, require_document_version_id=doc_ver_id)
            dv = db.get(V3DocumentVersion, doc_ver_id)
            for span in canonical.source_spans:
                span.evidence_eligible = False
            for block in canonical.blocks:
                block.evidence_eligible = False
                block.review_status = "NEEDS_REVIEW"
            canonical.metadata["eligible_block_count"] = 0
            dv.parse_status = "NEEDS_REVIEW"
            dv.canonical_json = canonical.model_dump()
            dv.parser_engine = parser_engine
            return {
                "document_version_id": doc_ver_id,
                "needs_review": True,
                "pages_for_review": pages_for_review,
                "quarantine_reasons": canonical.metadata["quarantine_reasons"],
            }

    with unit_of_work() as db:
        assert_fenced_job_ownership(db, ctx, require_document_version_id=doc_ver_id)
        emit_job_event(db, job_id=job_id, event_type="job.progress", stage="KNOWLEDGE_EXTRACTION", progress_pct=40, ctx=ctx)
        clo_rows = db.execute(select(V3CLO).where(V3CLO.subject_id == subject_id, V3CLO.is_official.is_(True))).scalars().all()
        clos = [
            OfficialCLO(
                clo_id=c.id,
                clo_code=c.code,
                description=c.description,
                bloom_target_min=c.bloom_target_min,
                bloom_target_max=c.bloom_target_max,
                keywords=list(c.keywords_json or []),
            )
            for c in clo_rows
        ]

    kmap = build_global_knowledge_map(canonical, official_clos=clos)
    chunk_set = build_parent_child_chunks(canonical)
    parents, children = chunk_set.parents, chunk_set.children

    with unit_of_work() as db:
        assert_fenced_job_ownership(db, ctx, require_document_version_id=doc_ver_id)
        emit_job_event(db, job_id=job_id, event_type="job.progress", stage="EMBEDDING_PGVECTOR", progress_pct=65, ctx=ctx)
        _renew_or_abort(db, ctx)

    ctx.check_aborted()
    # Embed children on CPU, then immediately free model memory (FIX-13 / EXP-14)!
    embedder = _make_embedder()
    child_vecs: list[list[float]] = embedder.embed_texts([c.content for c in children]) if children else []
    emb_profile = getattr(embedder, "provider_name", "BAAI/bge-m3:cpu")
    if get_v3_settings().release_cpu_models_after_stage:
        del embedder
        _malloc_trim()

    # Persist ALL spans, issues, knowledge units, parent/child chunks + pgvector embeddings atomically
    # FENCED INSIDE THE EXACT SAME DB TRANSACTION (P0-B QF-01..QF-04)!
    with unit_of_work() as db:
        assert_fenced_job_ownership(db, ctx, require_document_version_id=doc_ver_id)
        dv = db.get(V3DocumentVersion, doc_ver_id)
        if dv is None:
            raise ValueError(f"DocumentVersion disappeared: {doc_ver_id}")
        if dv.parse_status == "READY":
            return {"document_version_id": dv.id, "idempotent": True}
        dv.parse_status = "READY"
        dv.parser_engine = parser_engine
        dv.canonical_json = canonical.model_dump()
        dv.section_coverage_ratio = kmap.section_coverage_ratio

        for sp in canonical.source_spans:
            if db.get(V3SourceSpan, sp.span_id) is None:
                db.add(
                    V3SourceSpan(
                        id=sp.span_id,
                        document_version_id=doc_ver_id,
                        subject_id=subject_id,
                        block_id=sp.block_id,
                        heading_path=list(sp.heading_path),
                        page_number=sp.page_number,
                        bbox_json=sp.bounding_box,
                        char_start=sp.char_start,
                        char_end=sp.char_end,
                        exact_text=sp.exact_text,
                        content_hash=sp.content_hash,
                        is_unreadable=not bool(sp.evidence_eligible),
                    )
                )

        for iss in canonical.extraction_issues:
            db.add(
                V3ExtractionIssue(
                    id=f"exiss_{uuid4().hex[:10]}",
                    document_version_id=doc_ver_id,
                    block_id=getattr(iss, "block_id", None),
                    severity=str(getattr(iss, "severity", "WARNING")),
                    issue_type=str(getattr(iss, "code", "PARSE_WARNING")),
                    message=str(getattr(iss, "message", str(iss))),
                )
            )

        for ku in kmap.knowledge_units:
            if db.get(V3KnowledgeUnit, ku.knowledge_unit_id) is None:
                db.add(
                    V3KnowledgeUnit(
                        id=ku.knowledge_unit_id,
                        document_version_id=doc_ver_id,
                        subject_id=subject_id,
                        section_id=ku.section_id,
                        heading_path=list(ku.heading_path),
                        unit_type=ku.knowledge_type,
                        concept=ku.concept[:512],
                        statement=ku.definition,
                        conditions_json=list(ku.atomic_facts),
                        source_span_ids=list(ku.source_span_ids),
                        advisory_clo_proposals=[p.model_dump() for p in ku.associated_clos],
                        estimated_question_capacity=ku.estimated_question_capacity,
                        importance=ku.importance,
                    )
                )

        for par in parents:
            if db.get(V3Chunk, par.parent_chunk_id) is None:
                db.add(
                    V3Chunk(
                        id=par.parent_chunk_id,
                        document_version_id=doc_ver_id,
                        subject_id=subject_id,
                        parent_chunk_id=None,
                        chunk_level="PARENT",
                        section_id=par.section_id,
                        heading_path=list(par.heading_path),
                        content=par.content,
                        token_count=par.token_count,
                        block_ids=list(par.block_ids),
                        source_span_ids=list(par.source_span_ids),
                        page_numbers=list(par.page_numbers),
                        embedding_profile=emb_profile,
                        embedding=None,
                    )
                )
        db.flush()

        for ch, vec in zip(children, child_vecs):
            if db.get(V3Chunk, ch.chunk_id) is None:
                db.add(
                    V3Chunk(
                        id=ch.chunk_id,
                        document_version_id=doc_ver_id,
                        subject_id=subject_id,
                        parent_chunk_id=ch.parent_chunk_id if ch.parent_chunk_id else None,
                        chunk_level="CHILD",
                        section_id=ch.section_id,
                        heading_path=list(ch.heading_path),
                        content=ch.content,
                        token_count=ch.token_count,
                        block_ids=list(ch.block_ids),
                        source_span_ids=list(ch.source_span_ids),
                        page_numbers=list(ch.page_numbers),
                        embedding_profile=emb_profile,
                        embedding=vec,
                    )
                )

    return {
        "document_version_id": doc_ver_id,
        "parser_engine": parser_engine,
        "source_spans_count": len(canonical.source_spans),
        "knowledge_units_count": len(kmap.knowledge_units),
        "parent_chunks_count": len(parents),
        "child_chunks_count": len(children),
        "embedding_profile": emb_profile,
        "section_coverage_ratio": kmap.section_coverage_ratio,
    }


def execute_generation_job(
    *,
    job_id: str,
    fencing_token: int,
    worker_id: str,
    payload: dict[str, Any],
    job_ctx: JobExecutionContext | None = None,
) -> dict[str, Any]:
    """Stage A: Authorized Retrieval (CPU -> release) -> Distributed GPU Lease -> Model A -> Persist DRAFTs -> Unload."""
    cfg = get_v3_settings()
    plan_id = str(payload["plan_id"])
    subject_id = str(payload["subject_id"])
    author_user_id = str(payload["requested_by_user_id"])
    language = str(payload.get("language") or "vi")
    auto_evaluate = bool(payload.get("auto_evaluate", True))
    ctx = job_ctx or JobExecutionContext(
        job_id=job_id, fencing_token=fencing_token, worker_id=worker_id, subject_id=subject_id
    )

    with unit_of_work() as db:
        assert_fenced_job_ownership(db, ctx)
        plan_row = db.get(V3GenerationPlan, plan_id)
        if plan_row is None:
            raise ValueError(f"GenerationPlan not found: {plan_id}")
        doc_ver_id = plan_row.document_version_id
        dv = db.get(V3DocumentVersion, doc_ver_id)
        if dv is None or dv.is_revoked or dv.parse_status != "READY" or dv.subject_id != subject_id:
            raise StaleFenceError(job_id, fencing_token, reason="SOURCE_REVOKED")
        bp = BlueprintSolution.model_validate(plan_row.solution_json)
        existing = subject_comparisons(db, subject_id)
        emit_job_event(db, job_id=job_id, event_type="job.progress", stage="RETRIEVAL_CPU", progress_pct=15, ctx=ctx)

    from modules.knowledge.extractor import KnowledgeUnit

    # 1. CPU Retrieval Stage (retrieve evidence for ALL blueprint slots upfront, then RELEASE CPU models!)
    embedder = _make_embedder()
    reranker = _make_reranker()
    slot_bundles: list[tuple[Any, KnowledgeUnit, Any]] = []
    scope = RetrievalScope(allowed_document_version_ids=[doc_ver_id], subject_id=subject_id)
    with unit_of_work() as db:
        ku_map = {
            r.id: KnowledgeUnit(
                knowledge_unit_id=r.id,
                document_version_id=r.document_version_id,
                section_id=r.section_id,
                heading_path=list(r.heading_path or []),
                knowledge_type=r.unit_type,  # type: ignore[arg-type]
                concept=r.concept,
                definition=r.statement,
                atomic_facts=list(r.conditions_json or []),
                source_span_ids=list(r.source_span_ids),
                estimated_question_capacity=max(1, int(r.estimated_question_capacity)),
                importance=float(r.importance),
            )
            for r in db.scalars(select(V3KnowledgeUnit).where(
                V3KnowledgeUnit.document_version_id == doc_ver_id, V3KnowledgeUnit.subject_id == subject_id
            )) if r.source_span_ids
        }
        retriever = build_pg_hybrid_retriever(
            db,
            subject_id=subject_id,
            document_version_ids=[doc_ver_id],
            embedder=embedder,
            reranker=reranker,
        )
    for item in bp.items:
        if item.knowledge_unit_id not in ku_map:
            raise StaleFenceError(job_id, fencing_token, reason="SOURCE_REVOKED")
        ku = ku_map[item.knowledge_unit_id]
        q_txt = f"{ku.concept} {ku.definition} {' '.join(ku.atomic_facts[:2])}".strip()
        bundle = retriever.retrieve(q_txt, scope=scope, top_k=4, mode="hierarchical_hybrid")
        slot_bundles.append((item, ku, bundle))

    if cfg.release_cpu_models_after_stage:
        del retriever, reranker
        _malloc_trim()

    # 2. GPU Stage A: Model A Generation under distributed PostgreSQL GPU Lease
    with unit_of_work() as db:
        emit_job_event(db, job_id=job_id, event_type="job.progress", stage="MODEL_A_GENERATION", progress_pct=35, ctx=ctx)
        _renew_or_abort(db, ctx)

    class _PreFetchedRetriever:
        def __init__(self, current_bundle: Any) -> None:
            self._bundle = current_bundle

        def retrieve(self, *_args: Any, **_kwargs: Any) -> Any:
            return self._bundle

    gpu_tok = _wait_and_acquire_gpu_lease(worker_id, cfg.generator_model)
    generated_q_ids: list[str] = []
    outcomes: list[dict[str, Any]] = []
    gen_digest = ""
    try:
        unload_ollama_model_verified(cfg.evaluator_model, cfg.ollama_base_url)
        gen_digest = get_ollama_model_digest(cfg.generator_model, cfg.ollama_base_url)
        gen_client = OllamaGeneratorV3Client(
            model_name=cfg.generator_model,
            model_family=cfg.generator_family,
            base_url=cfg.ollama_base_url,
            num_ctx=cfg.ollama_num_ctx,
        )
        dedup = SemanticQuestionDeduplicator(embedding_provider=embedder)
        dedup.register_existing([json.loads(item) for item in existing])

        total_slots = max(len(slot_bundles), 1)
        for idx, (bp_item, ku, bundle) in enumerate(slot_bundles, start=1):
            ctx.check_aborted()
            slot_idem_key = f"gen:{plan_id}:slot:{idx}"
            with unit_of_work() as db:
                if is_job_cancel_requested(db, job_id=job_id):
                    raise StaleFenceError(job_id, fencing_token, reason="JOB_CANCELLED")
                _renew_or_abort(db, ctx)
                already_q = db.execute(
                    select(V3Question).where(V3Question.idempotency_key == slot_idem_key)
                ).scalar_one_or_none()
                if already_q is not None:
                    generated_q_ids.append(already_q.id)
                    outcomes.append({"slot_index": idx, "question_type": bp_item.question_type, "status": "IDEMPOTENT_SKIP_EXISTING", "reason": None})
                    continue

            gen = EvidenceFirstGenerator(
                retriever=_PreFetchedRetriever(bundle),  # type: ignore[arg-type]
                llm_client=gen_client,
                deduplicator=dedup,
                prompt_version="v3.1-language-1.1",
            )
            with ai_tracer.start_as_current_span("generate") as span:
                span.set_attribute("job.id", job_id)
                span.set_attribute("slot", idx)
                span.set_attribute("model.name", cfg.generator_model)
                outcome = gen.generate_for_blueprint_item(
                    bp_item,
                    ku,
                    scope=scope,
                    language=language,  # type: ignore[arg-type]
                )
                mark(outcome.status, error=outcome.status == "LLM_ERROR")
            del gen
            outcomes.append({"slot_index": idx, "question_type": bp_item.question_type, "status": outcome.status, "reason": outcome.rejection_reason})
            if outcome.status == "GENERATED_DRAFT" and outcome.question is not None:
                with unit_of_work() as db:
                    q_row, qv_row = persist_new_question_draft(
                        db,
                        question=outcome.question,
                        author_user_id=author_user_id,
                        model_name=cfg.generator_model,
                        model_digest=gen_digest,
                        origin_type="AI_GENERATED",
                        job_ctx=ctx,
                        idempotency_key=slot_idem_key,
                    )
                    generated_q_ids.append(q_row.id)
                    pct = 35 + int(35 * (idx / total_slots))
                    emit_job_event(
                        db,
                        job_id=job_id,
                        event_type="job.progress",
                        stage="DRAFT_PERSISTED",
                        progress_pct=pct,
                        payload={"question_id": q_row.id, "question_version_id": qv_row.id, "slot": idx, "total": total_slots},
                        ctx=ctx,
                    )
    finally:
        unloaded_a = unload_ollama_model_verified(cfg.generator_model, cfg.ollama_base_url)
        with unit_of_work() as db:
            release_gpu_lease(db, worker_id=worker_id, fencing_token=gpu_tok)

    del dedup, embedder
    _malloc_trim()
    # 3. Optional Stage B: Run Independent Model B Evaluation for each persisted DRAFT
    # Release both CPU encoders before each GPU inference on the 6 GiB demo profile.
    eval_summaries: list[dict[str, Any]] = []
    if auto_evaluate and generated_q_ids:
        with unit_of_work() as db:
            emit_job_event(db, job_id=job_id, event_type="job.progress", stage="MODEL_B_EVALUATION", progress_pct=75, ctx=ctx)
        try:
            total_eval = max(len(generated_q_ids), 1)
            for ev_idx, qid in enumerate(generated_q_ids, start=1):
                ctx.check_aborted()
                with unit_of_work() as db:
                    if is_job_cancel_requested(db, job_id=job_id):
                        raise StaleFenceError(job_id, fencing_token, reason="JOB_CANCELLED")
                    _renew_or_abort(db, ctx)
                    q = db.get(V3Question, qid)
                    assert q and q.current_version_id
                    qv_id = q.current_version_id
                ev_res = execute_evaluation_job(
                    job_id=job_id,
                    fencing_token=fencing_token,
                    worker_id=worker_id,
                    payload={
                        "question_id": qid,
                        "question_version_id": qv_id,
                        "enable_refinement": bool(payload.get("enable_refinement", False)),
                    },
                    emit_sub_progress=False,
                    job_ctx=ctx,
                )
                eval_summaries.append(ev_res)
                with unit_of_work() as db:
                    pct = 75 + int(22 * (ev_idx / total_eval))
                    emit_job_event(
                        db,
                        job_id=job_id,
                        event_type="job.progress",
                        stage="QUESTION_EVALUATED",
                        progress_pct=pct,
                        payload={
                            "question_id": qid,
                            "decision": ev_res.get("decision"),
                            "weighted_score": ev_res.get("weighted_score"),
                            "index": ev_idx,
                            "total": total_eval,
                        },
                        ctx=ctx,
                    )
        finally:
            unload_ollama_model_verified(cfg.evaluator_model, cfg.ollama_base_url)

    return {
        "plan_id": plan_id,
        "generator_model": cfg.generator_model,
        "generator_digest": gen_digest,
        "model_a_unloaded_verified": unloaded_a,
        "requested_count": bp.requested_total,
        "allocated_count": bp.allocated_total,
        "generated_count": len(generated_q_ids),
        "question_ids": generated_q_ids,
        "outcomes": outcomes,
        "evaluations": eval_summaries,
    }


def _refinement_depth(db: Any, version: V3QuestionVersion) -> int:
    """A reclaimed job or another recheck cannot reset the consecutive AI repair limit."""
    depth = 0
    while version.origin_type == "REFINED" and depth < 2:
        parent = db.get(V3QuestionVersion, version.parent_version_id) if version.parent_version_id else None
        if parent is None or parent.question_id != version.question_id or parent.version_number != version.version_number - 1:
            raise ValueError("Invalid refinement ancestry")
        depth += 1
        version = parent
    return depth


def execute_evaluation_job(
    *,
    job_id: str,
    fencing_token: int,
    worker_id: str,
    payload: dict[str, Any],
    emit_sub_progress: bool = True,
    job_ctx: JobExecutionContext | None = None,
) -> dict[str, Any]:
    """Stage B: Independent Answer-Free Retrieval (CPU -> release) -> GPU Lease -> Model B -> QQAF Gate -> Persist Report.
    If `enable_refinement=True` and repairable, inserts NEW immutable version (FIX-06) and re-evaluates bounded <= 2 rounds.
    """
    cfg = get_v3_settings()
    question_id = str(payload["question_id"])
    qv_id = str(payload.get("question_version_id") or "")
    enable_refinement = bool(payload.get("enable_refinement", False))
    max_rounds = min(2, cfg.max_refinement_rounds) if enable_refinement else 0
    ctx = job_ctx or JobExecutionContext(job_id=job_id, fencing_token=fencing_token, worker_id=worker_id)

    current_qv_id = qv_id
    last_summary: dict[str, Any] = {}
    refinement_history: list[dict[str, Any]] = []

    for local_round in range(max_rounds + 1):
        ctx.check_aborted()
        with unit_of_work() as db:
            q = db.get(V3Question, question_id)
            if q is None:
                raise ValueError(f"Question not found: {question_id}")
            assert_fenced_job_ownership(db, ctx, require_document_version_id=q.document_version_id)
            target_qv_id = current_qv_id or (q.current_version_id or "")
            qv = db.get(V3QuestionVersion, target_qv_id)
            if qv is None or qv.question_id != q.id:
                raise ValueError(f"QuestionVersion not found: {target_qv_id}")
            round_idx = _refinement_depth(db, qv)
            if q.current_version_id != qv.id or qv.lifecycle_status in {"COMPLETE", "HUMAN_REVIEWING", "ARCHIVED"}:
                raise ValueError("Question is stale or protected")
            dv = db.get(V3DocumentVersion, q.document_version_id)
            if not dv or not dv.canonical_json or dv.parse_status != "READY":
                raise ValueError("Source not ready for evaluation")
            from modules.documents.ingest.canonical import CanonicalDocument
            canonical_doc = CanonicalDocument.model_validate(dv.canonical_json)
            expected_lock = q.lock_version
            q_obj = hydrate_question_v3(db, q, qv)
            pool = comparison_stems(db, q)
            clo_row = db.get(V3CLO, qv.requested_clo_id) if qv.requested_clo_id else None
            if qv.requested_clo_id and (not clo_row or not clo_row.is_official or clo_row.subject_id != q.subject_id):
                raise ValueError("Invalid official CLO")
            official_clo = (
                OfficialCLO(
                    clo_id=clo_row.id,
                    clo_code=clo_row.code,
                    description=clo_row.description,
                    bloom_target_min=clo_row.bloom_target_min,
                    bloom_target_max=clo_row.bloom_target_max,
                    keywords=list(clo_row.keywords_json or []),
                )
                if clo_row
                else None
            )
            gen_digest = qv.model_digest or ""
            subject_id = q.subject_id
            doc_ver_id = q.document_version_id
            author_uid = q.author_user_id
            # A blueprint item ID is opaque. Resolve its topics only from this version's scoped units.
            eligible_spans = {s.span_id for s in canonical_doc.source_spans if s.evidence_eligible}
            topics = {
                ku.id: {"section": ku.section_id, "headings": ku.heading_path, "concept": ku.concept}
                for ku in db.scalars(select(V3KnowledgeUnit).where(
                    V3KnowledgeUnit.subject_id == subject_id,
                    V3KnowledgeUnit.document_version_id == doc_ver_id,
                    V3KnowledgeUnit.id.in_(qv.knowledge_unit_ids),
                ))
                if ku.source_span_ids and set(ku.source_span_ids) <= eligible_spans
            }
            if emit_sub_progress:
                emit_job_event(
                    db,
                    job_id=job_id,
                    event_type="job.progress",
                    stage=f"EVAL_ROUND_{round_idx}_RETRIEVAL",
                    progress_pct=20 + round_idx * 25,
                    ctx=ctx,
                )

        # Build independent pgvector retriever (CPU) and run full 6-stage pipeline with real Model B under GPU lease
        scope = RetrievalScope(allowed_document_version_ids=[doc_ver_id], subject_id=subject_id)

        gpu_tok = _wait_and_acquire_gpu_lease(worker_id, cfg.evaluator_model)
        unloaded_b = False
        try:
            unload_ollama_model_verified(cfg.generator_model, cfg.ollama_base_url)
            eval_digest = get_ollama_model_digest(cfg.evaluator_model, cfg.ollama_base_url)
            bs_client = OllamaBlindSolverClient(
                model_name=cfg.evaluator_model,
                model_family=cfg.evaluator_family,
                base_url=cfg.ollama_base_url,
                num_ctx=cfg.ollama_num_ctx,
            )
            sem_verifier = OllamaSemanticEvidenceVerifier(
                model_name=cfg.evaluator_model,
                model_family=cfg.evaluator_family,
                base_url=cfg.ollama_base_url,
                num_ctx=cfg.ollama_num_ctx,
            )
            ped_client = OllamaGroupedPedagogicalEvaluator(
                model_name=cfg.evaluator_model,
                model_family=cfg.evaluator_family,
                base_url=cfg.ollama_base_url,
                num_ctx=cfg.ollama_num_ctx,
            )

            if topics and set(topics) == set(qv.knowledge_unit_ids):
                ped_client.requested_topics = [topics[uid] for uid in qv.knowledge_unit_ids]

            # Execute answer-free blind input preview for auditability & run 6-stage Independent Evaluator
            with unit_of_work() as db:
                _renew_or_abort(db, ctx)
                retriever = build_pg_hybrid_retriever(
                    db,
                    subject_id=subject_id,
                    document_version_ids=[doc_ver_id],
                    embedder=_make_embedder(),
                    reranker=_make_reranker(),
                )
            prepared = prepare_independent_evidence(build_blind_solver_input(q_obj), retriever, scope)
            del retriever
            _malloc_trim()
            with unit_of_work() as db:
                assert_fenced_job_ownership(db, ctx, require_document_version_id=doc_ver_id)

            def store_blind(eid, dto, result):
                def digest(value):
                    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
                    return hashlib.sha256(raw.encode()).hexdigest()

                def signature(binding):
                    return digest([job_id, target_qv_id, gen_digest, eval_digest, q_obj.model_dump(mode="json"),
                                   dto.model_dump(mode="json"), result.model_dump(mode="json"), binding])

                def read_batch(label, binding):
                    # Only recover interrupted work in this job, never reuse a completed evaluation.
                    if not eval_digest:
                        return None
                    with unit_of_work() as audit:
                        assert_fenced_job_ownership(audit, ctx, require_document_version_id=doc_ver_id)
                        batch = audit.scalar(select(V3EvaluationBatch).join(V3BlindAttempt)
                            .outerjoin(V3EvaluationRun, V3EvaluationRun.id == V3EvaluationBatch.evaluation_id)
                            .where(V3BlindAttempt.job_id == job_id, V3BlindAttempt.version_id == target_qv_id,
                                   V3EvaluationRun.id.is_(None), V3EvaluationBatch.batch_index == label,
                                   V3EvaluationBatch.request_sha256 == signature(binding))
                            .order_by(V3EvaluationBatch.created_at.desc()).limit(1))
                        if not batch:
                            return None
                        if batch.response_sha256 != digest(batch.response_json):
                            raise ValueError("Corrupted evaluation checkpoint")
                        return batch.response_json["raw"], dict(batch.response_json["telemetry"],
                                                               resumed_from=batch.evaluation_id)

                def save_batch(label, binding, raw, tel):
                    data = dict(raw=raw, telemetry=tel)
                    with unit_of_work() as audit:
                        assert_fenced_job_ownership(audit, ctx, require_document_version_id=doc_ver_id)
                        current = audit.get(V3Question, question_id, with_for_update=True)
                        if not current or current.current_version_id != target_qv_id:
                            raise ValueError("Stale evaluation batch")
                        audit.add(V3EvaluationBatch(evaluation_id=eid, batch_index=label,
                            request_sha256=signature(binding), response_sha256=digest(data), response_json=data))

                ped_client.read_batch = read_batch
                ped_client.save_batch = save_batch
                with unit_of_work() as audit:
                    assert_fenced_job_ownership(audit, ctx, require_document_version_id=doc_ver_id)
                    current = audit.get(V3Question, question_id, with_for_update=True)
                    if not current or current.current_version_id != target_qv_id:
                        raise ValueError("Stale blind attempt")
                    audit.add(V3BlindAttempt(evaluation_id=eid, job_id=ctx.job_id, version_id=target_qv_id,
                                             input_json=dto.model_dump(), result_json=result.model_dump()))

            pipeline = IndependentEvaluatorPipeline(
                blind_solver=bs_client,
                pedagogical_evaluator=ped_client,
                semantic_verifier=sem_verifier,
                retriever=None,
                strict_cross_family=True,
            )
            with ai_tracer.start_as_current_span("evaluate") as span:
                span.set_attribute("job.id", job_id)
                span.set_attribute("version.id", target_qv_id)
                span.set_attribute("model.name", cfg.evaluator_model)
                report = pipeline.evaluate(
                    q_obj,
                    scope=scope,
                    official_clo=official_clo,
                    canonical_doc=canonical_doc,
                    persist_blind=store_blind,
                    prepared_evidence=prepared,
                    comparison_pool=pool,
                    expected_version_number=q_obj.version_number,
                )
                span.set_attribute("evaluation.id", report.evaluation_id)
                mark(report.decision, error=report.decision == "EVALUATION_ERROR")
            if round_idx == 2 and report.decision == "NEEDS_REVISION":
                report.decision = "AI_FAILED"
                report.retry_eligible = False
            logger.info("evaluation_finished", job_id=job_id, version_id=target_qv_id,
                        rubric_hash=report.rubric_hash, model=cfg.evaluator_model, digest=eval_digest,
                        evaluation_id=report.evaluation_id, decision=report.decision)
            raw_tel = {
                "blind_solver_telemetry": bs_client.last_telemetry,
                "semantic_verifier_telemetry": sem_verifier.last_telemetry,
                "pedagogical_batches_telemetry": ped_client.last_telemetry,
            }
            with unit_of_work() as db:
                ev_run = persist_evaluation_run(
                    db,
                    question_id=question_id,
                    question_version_id=target_qv_id,
                    report=report,
                    generator_digest=gen_digest,
                    evaluator_digest=eval_digest,

                    raw_telemetry=raw_tel,
                    job_ctx=ctx,
                    idempotency_key=f"eval:{target_qv_id}:j:{job_id}:r{round_idx}",
                )
                ev_run_id = ev_run.id
                _renew_or_abort(db, ctx)
        finally:
            unloaded_b = unload_ollama_model_verified(cfg.evaluator_model, cfg.ollama_base_url)
            with unit_of_work() as db:
                release_gpu_lease(db, worker_id=worker_id, fencing_token=gpu_tok)

        last_summary = {
            "question_id": question_id,
            "question_version_id": target_qv_id,
            "evaluation_run_id": ev_run_id,
            "decision": report.decision,
            "weighted_score": report.weighted_score,
            "hard_gate_passed": report.hard_gate_passed,
            "hard_gate_blockers": list(report.hard_gate_blockers),
            "evaluator_model": cfg.evaluator_model,
            "evaluator_digest": eval_digest,
            "model_b_unloaded_verified": unloaded_b,
            "refinement_round": round_idx,
            "refinement_history": refinement_history,
        }

        if report.decision != "NEEDS_REVISION" or round_idx >= max_rounds or local_round >= max_rounds:
            break

        # Bounded Corrective Refinement -> acquires GPU for Model A -> INSERTS NEW IMMUTABLE VERSION (FIX-06!)
        plan = select_remediation_plan(report, round_number=round_idx + 1)
        if "REJECT" in plan.actions or plan.actions == ["REQUEST_HUMAN_ATTENTION"]:
            last_summary["refinement_stop"] = "REJECT" if "REJECT" in plan.actions else "REQUEST_HUMAN_ATTENTION"
            break
        gpu_tok_a = _wait_and_acquire_gpu_lease(worker_id, cfg.generator_model)
        try:
            gen_client = OllamaGeneratorV3Client(
                model_name=cfg.generator_model,
                model_family=cfg.generator_family,
                base_url=cfg.ollama_base_url,
                num_ctx=cfg.ollama_num_ctx,
            )
            repair_handler = OllamaTargetedRepairHandler(gen_client)
            repaired_q = repair_handler.apply_repair(q_obj, plan)
            if not repair_changes_content(q_obj, repaired_q):
                last_summary["refinement_stop"] = "NO_CONTENT_CHANGE"
                break
            rep_digest = get_ollama_model_digest(cfg.generator_model, cfg.ollama_base_url)
            with unit_of_work() as db:
                _q_upd, new_qv = insert_immutable_question_revision(
                    db,
                    question_id=question_id,
                    updated_question=repaired_q,
                    expected_lock_version=expected_lock,
                    actor_user_id=author_uid,
                    origin_type="REFINED",
                    model_name=cfg.generator_model,
                    model_digest=rep_digest,
                    job_ctx=ctx,
                    idempotency_key=f"ref:{question_id}:{target_qv_id}:r{round_idx + 1}",
                )
                current_qv_id = new_qv.id
                refinement_history.append(
                    {
                        "round": round_idx + 1,
                        "previous_version_id": target_qv_id,
                        "new_version_id": new_qv.id,
                        "new_version_number": new_qv.version_number,
                        "new_content_sha256": new_qv.content_sha256,
                        "actions": list(plan.actions),
                    }
                )
        finally:
            unload_ollama_model_verified(cfg.generator_model, cfg.ollama_base_url)
            with unit_of_work() as db:
                release_gpu_lease(db, worker_id=worker_id, fencing_token=gpu_tok_a)

    return last_summary
