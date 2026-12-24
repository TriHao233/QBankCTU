"""Authoritative V3 Application Service Layer (PostgreSQL + SQLAlchemy 2.x + Unit of Work).

Single authority for ALL state transitions, authorization checks (FIX-01), immutable versioning (FIX-06),
Zero-Bypass human review (FIX-11, BR-001..BR-032), strict Root V3 Bank Policy, immutable exam snapshots,
and transactional audit logs. Zero in-memory authoritative state (FIX-02).
"""
from __future__ import annotations

import hashlib
import unicodedata
import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from pydantic import TypeAdapter
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from modules.evaluation.qqaf_catalog import QQAF_CRITERIA, QQAF_VERSION, RUBRIC_ID, RUBRIC_HASH, QQAF_GROUP_WEIGHTS
from v3_platform.model_init import SELECTED
from modules.evaluation.scoring_engine import EvaluationReport, compute_qqaf_score
from modules.exams.blueprint_v3 import (
    ExamBlueprintRequest,
    assemble_exam_from_bank,
    export_exam,
    generate_multi_code_variants,
)
from modules.generation.blueprint import BlueprintRequest, BlueprintSolution, solve_question_blueprint
from modules.generation.pair_verification import check_pool, encode_pair
from modules.generation.question_types_v3 import (
    QuestionV3,
    ResolvedEvidenceRef,
)
from modules.knowledge.extractor import KnowledgeUnit, OfficialCLO
from v3_platform.auth import AuthenticatedActor
from v3_platform.config import get_v3_settings
from v3_platform.models import (
    V3AuditLog,
    V3BankEntry,
    V3CLO,
    V3Job,
    V3BlindAttempt,
    V3CriterionResult,
    V3Document,
    V3DocumentVersion,
    V3EvaluationRun,
    V3Exam,
    V3ExamExport,
    V3ExamItem,
    V3ExamVariant,
    V3GenerationPlan,
    V3HumanReview,
    V3KnowledgeUnit,
    V3Question,
    V3Chunk,
    V3QuestionEvidence,
    V3QuestionVersion,
    V3RubricVersion,
    V3SourceSpan,
    V3Subject,
    V3SubjectMembership,
)
from v3_platform.queue_service import (
    JobExecutionContext,
    assert_fenced_job_ownership,
    enqueue_job,
)
from v3_platform.storage import ContentAddressedStorage

_QUESTION_V3_ADAPTER = TypeAdapter(QuestionV3)

MANDATORY_CHECKLIST_KEYS: tuple[str, ...] = (
    "verified_correct_answer",
    "verified_source_evidence",
    "verified_unambiguous_stem",
    "verified_options_and_distractors",
    "verified_clo_alignment",
    "verified_bloom_and_predicted_difficulty",
    "approved_for_designated_scope",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def compute_question_content_sha256(question: QuestionV3) -> str:
    canonical = question.model_dump(
        exclude={"version_number", "evaluated_bloom_level", "approved_bloom_level", "evaluated_clo_id", "approved_clo_id", "generation_metadata"}
    )
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _extract_response_payload(question: QuestionV3) -> dict[str, Any]:
    full = question.model_dump()
    keep = {
        "blueprint_item_id",
        "question_type",
        "options",
        "correct_option_id",
        "correct_option_ids",
        "scoring_policy",
        "min_correct_policy",
        "correct_boolean",
        "false_basis_explanation",
        "interaction_mode",
        "accepted_answers",
        "normalization_policy",
        "word_bank",
        "left_items",
        "right_items",
        "correct_pairs",
        "allow_reuse",
        "items",
        "correct_order",
        "accepted_permutations",
        "precedence_constraints",
        "response_interaction",
        "source_evidence_handles",
    }
    return {k: v for k, v in full.items() if k in keep}


def hydrate_question_v3(db: Session, q: V3Question, qv: V3QuestionVersion) -> QuestionV3:
    """Reconstruct validated Pydantic QuestionV3 from immutable PostgreSQL rows."""
    evs = db.execute(
        select(V3QuestionEvidence).where(V3QuestionEvidence.question_version_id == qv.id).order_by(V3QuestionEvidence.handle, V3QuestionEvidence.source_span_id)
    ).scalars().all()
    resolved_refs: list[ResolvedEvidenceRef] = []
    handles: list[str] = list((qv.response_payload or {}).get("source_evidence_handles") or [])
    for ev in evs:
        span = db.get(V3SourceSpan, ev.source_span_id)
        if (not span or span.subject_id != q.subject_id or span.document_version_id != q.document_version_id
                or span.is_unreadable or ev.content_hash != span.content_hash
                or ev.exact_source_text != span.exact_text or text_digest(span.exact_text) != span.content_hash
                or span.char_start < 0 or (span.char_end and span.char_end - span.char_start != len(span.exact_text))):
            raise HTTPException(409, "Evidence location or content changed")
        resolved_refs.append(
            ResolvedEvidenceRef(
                handle=ev.handle,
                document_version_id=q.document_version_id,
                block_id=span.block_id,
                chunk_id=span.id,
                source_span_ids=[ev.source_span_id],
                exact_source_text=ev.exact_source_text,
                content_hash=ev.content_hash,
                page_numbers=[span.page_number] if (span and span.page_number is not None) else [],
            )
        )
    if (not handles or set(handles) != {ref.handle for ref in resolved_refs}
            or not qv.knowledge_unit_ids):
        raise HTTPException(409, "Incomplete evidence or knowledge lineage")

    data: dict[str, Any] = dict(qv.response_payload or {})
    data.update(
        {
            "question_id": q.id,
            "version_number": qv.version_number,
            "subject_id": q.subject_id,
            "document_version_id": q.document_version_id,
            "knowledge_unit_ids": list(qv.knowledge_unit_ids),
            "language": qv.language,
            "question_type": qv.question_type,
            "stem": qv.stem,
            "explanation": qv.explanation,
            "source_evidence_handles": handles,
            "resolved_evidences": [r.model_dump() for r in resolved_refs],
            "requested_bloom_level": qv.requested_bloom,
            "generated_bloom_level": qv.generated_bloom,
            "evaluated_bloom_level": qv.evaluated_bloom,
            "approved_bloom_level": qv.approved_bloom,
            "knowledge_dimension": qv.knowledge_dimension,
            "requested_clo_id": qv.requested_clo_id,
            "proposed_clo_id": qv.proposed_clo_id,
            "evaluated_clo_id": qv.evaluated_clo_id,
            "approved_clo_id": qv.approved_clo_id,
            "predicted_difficulty": qv.predicted_difficulty,
            "empirical_difficulty": qv.empirical_difficulty,
            "score_weight": qv.score_weight,
            "shuffle_locked": qv.shuffle_locked,
            "generation_metadata": {
                "generator_model": qv.model_name or get_v3_settings().generator_model,
                "generator_family": get_v3_settings().generator_family,
                "generator_digest": qv.model_digest or "",
                "prompt_version": qv.prompt_version,
                "origin_type": qv.origin_type,
            },
        }
    )
    if qv.stimulus is not None:
        data["stimulus"] = qv.stimulus
    return _QUESTION_V3_ADAPTER.validate_python(data)


def write_audit(
    db: Session,
    *,
    actor_user_id: str | None,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str,
    subject_id: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    db.add(
        V3AuditLog(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            subject_id=subject_id,
            before_state=before_state,
            after_state=after_state,
            metadata_json=metadata or {},
        )
    )


# ==============================================================================
# DOCUMENT UPLOAD & REVOCATION
# ==============================================================================


def validate_upload_content(ext: str, data: bytes) -> None:
    import io
    import zipfile

    if ext == "pdf" and not data.startswith(b"%PDF-"):
        raise HTTPException(422, "Invalid PDF header")
    if ext in {"txt", "md", "markdown"} and b"\0" in data:
        raise HTTPException(422, "Binary document supplied as text")
    if ext == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                names = {entry.filename for entry in entries}
                if (not {"word/document.xml", "[Content_Types].xml"} <= names
                        or len(entries) > 2000 or len(names) != len(entries)
                        or sum(entry.file_size for entry in entries) > 128 * 1024 * 1024
                        or any(entry.flag_bits & 1 or entry.file_size > 50 * 1024 * 1024
                               or entry.filename.startswith("/") or "\\" in entry.filename or ".." in entry.filename.split("/")
                               for entry in entries)):
                    raise HTTPException(422, "Unsafe or incomplete DOCX package")
                for name in names:
                    if name.endswith((".xml", ".rels")):
                        xml = archive.read(name).replace(b"\x00", b"").upper()
                        if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                            raise HTTPException(422, "Unsafe XML")
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
            raise HTTPException(422, "Invalid DOCX archive") from exc


def upload_document_and_enqueue(
    db: Session,
    *,
    actor: AuthenticatedActor,
    subject_id: str,
    file_name: str,
    mime_type: str,
    raw_bytes: bytes,
    title: str | None = None,
    idempotency_key: str | None = None,
    storage: ContentAddressedStorage | None = None,
) -> dict[str, Any]:
    actor.require_subject_access(subject_id)
    subj = db.get(V3Subject, subject_id)
    if subj is None or subj.status != "HOAT_DONG":
        raise HTTPException(status_code=400, detail="Subject does not exist or is not HOAT_DONG")
    if not raw_bytes or len(raw_bytes) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Invalid upload file size (must be 1B..50MB)")

    clean_name = file_name.replace("\\", "/").split("/")[-1].strip() or "document.txt"
    ext = clean_name.rsplit(".", 1)[-1].lower() if "." in clean_name else ""
    if ext not in {"pdf", "docx", "md", "markdown", "txt"}:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension: .{ext}")

    if len(clean_name.encode()) > 255 or any(ord(c) < 32 or c in ':"' for c in clean_name):
        raise HTTPException(422, "Unsafe file name")
    validate_upload_content(ext, raw_bytes)
    if idempotency_key:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": idempotency_key})
        prior = db.scalar(select(V3Job).where(V3Job.idempotency_key == idempotency_key))
        if prior:
            record = prior.payload_json
            if (prior.job_type != "DOCUMENT_PROCESS" or prior.requested_by_user_id != actor.user_id
                    or prior.subject_id != subject_id or record.get("file_name") != clean_name
                    or record.get("sha256_hash") != hashlib.sha256(raw_bytes).hexdigest()):
                raise HTTPException(409, "Idempotency key already bound")
            return {**{k: record[k] for k in ("document_id", "document_version_id", "sha256_hash")},
                    "job_id": prior.id, "status_url": f"/api/v3/jobs/{prior.id}",
                    "events_url": f"/api/v3/jobs/{prior.id}/events"}
    store = storage or ContentAddressedStorage()
    object_key, sha256_hex, byte_size = store.put_bytes(raw_bytes, namespace="documents")

    doc_id = f"doc_{uuid4().hex[:10]}"
    ver_id = f"dver_{uuid4().hex[:10]}"
    doc = V3Document(
        id=doc_id,
        subject_id=subject_id,
        owner_user_id=actor.user_id,
        title=(title or clean_name)[:512],
        file_name=clean_name[:512],
        mime_type=mime_type[:128],
        current_version_id=ver_id,
        status="ACTIVE",
    )
    ver = V3DocumentVersion(
        id=ver_id,
        document_id=doc_id,
        subject_id=subject_id,
        version_number=1,
        sha256_hash=sha256_hex,
        object_key=object_key,
        byte_size=byte_size,
        parse_status="QUEUED",
        parser_engine="pending",
    )
    db.add(doc)
    db.add(ver)
    db.flush()

    job = enqueue_job(
        db,
        job_type="DOCUMENT_PROCESS",
        requested_by_user_id=actor.user_id,
        subject_id=subject_id,
        payload={
            "document_id": doc_id,
            "document_version_id": ver_id,
            "subject_id": subject_id,
            "file_name": clean_name,
            "mime_type": mime_type,
            "object_key": object_key,
            "sha256_hash": sha256_hex,
        },
        idempotency_key=idempotency_key,
    )
    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action="document.uploaded",
        resource_type="document_version",
        resource_id=ver_id,
        subject_id=subject_id,
        after_state={"document_id": doc_id, "sha256": sha256_hex, "job_id": job.id},
    )
    return {
        "document_id": doc_id,
        "document_version_id": ver_id,
        "sha256_hash": sha256_hex,
        "job_id": job.id,
        "status_url": f"/api/v3/jobs/{job.id}",
        "events_url": f"/api/v3/jobs/{job.id}/events",
    }


def ocr_review_source(db: Session, actor: AuthenticatedActor, version_id: str) -> tuple[V3Document, V3DocumentVersion]:
    actor.require_teacher()
    source = db.get(V3DocumentVersion, version_id, with_for_update=True, populate_existing=True)
    if source is None:
        raise HTTPException(404, "Source not found")
    role = actor.require_subject_access(source.subject_id)
    doc = db.get(V3Document, source.document_id, with_for_update=True, populate_existing=True)
    if not doc or (doc.owner_user_id != actor.user_id and role != "PHU_TRACH"):
        raise HTTPException(403, "Only the owner or subject lead can verify OCR")
    if (source.is_revoked or source.parse_status != "NEEDS_REVIEW" or doc.status != "ACTIVE"
            or doc.current_version_id != version_id or not source.canonical_json):
        raise HTTPException(409, "Not a current quarantined source")
    return doc, source


def confirm_transcript(db: Session, actor: AuthenticatedActor, version_id: str, expected_sha256: str,
                       transcript: str, reason: str) -> dict[str, str]:
    doc, source = ocr_review_source(db, actor, version_id)
    if source.sha256_hash != expected_sha256:
        raise HTTPException(409, "Original source hash changed")
    raw = transcript.strip().encode()
    if not raw or len(reason.strip()) < 5:
        raise HTTPException(422, "Missing transcript or review reason")
    validate_upload_content("md", raw)
    key, digest, size = ContentAddressedStorage().put_bytes(raw, namespace="documents")
    version = V3DocumentVersion(
        id=f"dver_{uuid4().hex[:10]}", document_id=doc.id, subject_id=doc.subject_id,
        version_number=source.version_number + 1, sha256_hash=digest, object_key=key, byte_size=size,
        parse_status="QUEUED", parser_engine="lecturer_transcript",
    )
    db.add(version)
    db.flush()
    doc.current_version_id = version.id
    job = enqueue_job(
        db, job_type="DOCUMENT_PROCESS", requested_by_user_id=actor.user_id, subject_id=doc.subject_id,
        idempotency_key=f"transcript:{source.id}",
        payload={"document_id": doc.id, "document_version_id": version.id, "subject_id": doc.subject_id,
                 "file_name": f"{source.id}-verified.md", "mime_type": "text/markdown", "object_key": key,
                 "sha256_hash": digest, "original_version_id": source.id},
    )
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="document.transcript_verified",
                resource_type="document_version", resource_id=version.id, subject_id=doc.subject_id,
                before_state={"version_id": source.id, "sha256": source.sha256_hash},
                after_state={"sha256": digest, "job_id": job.id}, metadata={"reason": reason.strip()})
    return {"document_version_id": version.id, "job_id": job.id}


def revoke_document_version(
    db: Session,
    *,
    actor: AuthenticatedActor,
    document_version_id: str,
    reason: str,
) -> dict[str, Any]:
    dv = db.get(V3DocumentVersion, document_version_id)
    if dv is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    actor.require_subject_access(dv.subject_id)
    if not reason or len(reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="Revocation reason (>= 5 chars) is required")

    dv.is_revoked = True
    dv.revoked_at = _utcnow()
    dv.revoked_reason = reason.strip()

    # Auto-suspend all bank entries & questions grounded in this revoked source version (BR-016)
    affected_qs = db.execute(
        select(V3Question).where(V3Question.document_version_id == document_version_id)
    ).scalars().all()
    suspended_ids: list[str] = []
    for q in affected_qs:
        q.bank_status = "SUSPENDED"
        be = db.execute(select(V3BankEntry).where(V3BankEntry.question_id == q.id)).scalar_one_or_none()
        if be is not None and be.status == "ACTIVE":
            be.status = "SUSPENDED"
            be.suspended_reason = f"Source document_version {document_version_id} revoked: {reason.strip()}"
            suspended_ids.append(q.id)

    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action="document_version.revoked",
        resource_type="document_version",
        resource_id=document_version_id,
        subject_id=dv.subject_id,
        after_state={"is_revoked": True, "suspended_question_ids": suspended_ids},
    )
    return {
        "document_version_id": document_version_id,
        "is_revoked": True,
        "suspended_question_ids": suspended_ids,
    }


# ==============================================================================
# BLUEPRINT PLANNING (OR-TOOLS CP-SAT OVER POSTGRESQL KNOWLEDGE UNITS)
# ==============================================================================


def create_generation_plan(
    db: Session,
    *,
    actor: AuthenticatedActor,
    req: BlueprintRequest,
) -> dict[str, Any]:
    actor.require_subject_access(req.subject_id)
    dv = db.get(V3DocumentVersion, req.document_version_id)
    if dv is None or dv.subject_id != req.subject_id:
        raise HTTPException(status_code=404, detail="Document version not found in authorized subject")
    if dv.is_revoked or dv.parse_status != "READY":
        raise HTTPException(status_code=409, detail="Source version is revoked or requires review")

    ku_rows = db.execute(
        select(V3KnowledgeUnit).where(
            V3KnowledgeUnit.document_version_id == req.document_version_id,
            V3KnowledgeUnit.subject_id == req.subject_id,
        )
    ).scalars().all()
    kus = [
        KnowledgeUnit(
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
        for r in ku_rows if r.source_span_ids and all(s and s.strip() for s in r.source_span_ids)
    ]
    clo_rows = db.execute(select(V3CLO).where(V3CLO.subject_id == req.subject_id, V3CLO.is_official.is_(True))).scalars().all()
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

    solution: BlueprintSolution = solve_question_blueprint(req, kus, official_clos=clos)
    plan_id = f"plan_{uuid4().hex[:10]}"
    plan = V3GenerationPlan(
        id=plan_id,
        subject_id=req.subject_id,
        document_version_id=req.document_version_id,
        created_by_user_id=actor.user_id,
        solver_backend=solution.solver_backend,
        status=solution.status,
        request_json=req.model_dump(),
        solution_json=solution.model_dump(),
    )
    db.add(plan)
    db.flush()
    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action="generation_plan.created",
        resource_type="generation_plan",
        resource_id=plan_id,
        subject_id=req.subject_id,
        after_state={"status": solution.status, "solver_backend": solution.solver_backend, "allocated": solution.allocated_total},
    )
    return {"plan_id": plan_id, **solution.model_dump()}


# ==============================================================================
# IMMUTABLE QUESTION VERSION & EVALUATION PERSISTENCE (FIX-06, BR-001..BR-015)
# ==============================================================================


def text_digest(text: str) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", text).encode()).hexdigest()


def verified_sources(db: Session, question: QuestionV3) -> list[ResolvedEvidenceRef]:
    """Resolve every cited span against this exact READY non-revoked version before hashing a new question."""
    from modules.rag.hybrid_v3 import HANDLE_PATTERN

    doc = db.get(V3DocumentVersion, question.document_version_id, with_for_update={"read": True},
                 populate_existing=True)
    if not doc or doc.is_revoked or doc.subject_id != question.subject_id or doc.parse_status != "READY":
        raise HTTPException(409, "Source unavailable")
    refs: list[ResolvedEvidenceRef] = []
    handled = set()
    if (not question.resolved_evidences or len(set(question.source_evidence_handles)) != len(question.source_evidence_handles)
            or set(question.source_evidence_handles) != {
        e.handle for e in question.resolved_evidences
    }):
        raise HTTPException(422, "Unresolved evidence handles")
    for ev in question.resolved_evidences:
        if (not HANDLE_PATTERN.match(ev.handle)
                or not ev.source_span_ids
                or ev.document_version_id != doc.id
                or ev.content_hash != text_digest(ev.exact_source_text)
                or len(ev.handle) > 16):
            raise HTTPException(422, "Invalid evidence hash, handle, or version")
        chunk = db.get(V3Chunk, ev.chunk_id)
        if chunk and (chunk.document_version_id != doc.id or chunk.subject_id != question.subject_id
                      or chunk.content != ev.exact_source_text or list(chunk.source_span_ids) != ev.source_span_ids):
            raise HTTPException(422, "Invalid evidence chunk")
        if not chunk and len(ev.source_span_ids) != 1:
            raise HTTPException(422, "Invalid unbacked multi-span evidence reference")
        for sid in ev.source_span_ids:
            span = db.get(V3SourceSpan, sid)
            if (not span or span.is_unreadable or span.document_version_id != doc.id
                    or span.subject_id != question.subject_id or span.content_hash != text_digest(span.exact_text)
                    or span.char_start < 0 or (span.char_end and span.char_end-span.char_start != len(span.exact_text))
                    or (ev.page_numbers and span.page_number is not None and span.page_number not in ev.page_numbers)
                    or (not chunk and (span.exact_text != ev.exact_source_text or span.block_id != ev.block_id))):
                raise HTTPException(422, "Invalid evidence scope or text")
            if (ev.handle, sid) not in handled:
                refs.append(ResolvedEvidenceRef(
                    handle=ev.handle, document_version_id=doc.id, block_id=span.block_id,
                    chunk_id=sid, source_span_ids=[sid], exact_source_text=span.exact_text,
                    content_hash=span.content_hash, page_numbers=[span.page_number] if span.page_number else []))
                handled.add((ev.handle, sid))
    return sorted(refs, key=lambda e: (e.handle, e.source_span_ids[0]))


def persist_question_evidence(db: Session, qv_id: str, question: QuestionV3) -> None:
    for ev in question.resolved_evidences:
        db.add(V3QuestionEvidence(
            id=f"qev_{uuid4().hex[:12]}", question_version_id=qv_id, handle=ev.handle,
            source_span_id=ev.source_span_ids[0], exact_source_text=ev.exact_source_text, content_hash=ev.content_hash,
        ))
    db.flush()


def persist_new_question_draft(
    db: Session,
    *,
    question: QuestionV3,
    author_user_id: str,
    model_name: str | None = None,
    model_digest: str | None = None,
    prompt_version: str | None = "v3-final-1.0",
    origin_type: str = "AI_GENERATED",
    job_ctx: JobExecutionContext | None = None,
    idempotency_key: str | None = None,
) -> tuple[V3Question, V3QuestionVersion]:
    """Persist a brand-new Question + immutable Version 1 in DRAFT state (BR-001, P0-B fenced & idempotent)."""
    if job_ctx is not None:
        assert_fenced_job_ownership(db, job_ctx, require_document_version_id=question.document_version_id)

    if idempotency_key:
        existing_q = db.execute(
            select(V3Question).where(V3Question.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing_q is not None:
            existing_v1 = db.execute(
                select(V3QuestionVersion).where(
                    V3QuestionVersion.question_id == existing_q.id,
                    V3QuestionVersion.version_number == 1,
                )
            ).scalar_one_or_none()
            if existing_v1 is not None:
                return existing_q, existing_v1

    q_id = question.question_id or f"q_{uuid4().hex[:10]}"
    qv_id = f"qv_{uuid4().hex[:12]}"
    question = question.model_copy(update={"resolved_evidences": verified_sources(db, question)})
    _guard_pair(db, question, draft=True)
    content_hash = compute_question_content_sha256(question)

    q = V3Question(
        id=q_id,
        subject_id=question.subject_id,
        document_version_id=question.document_version_id,
        author_user_id=author_user_id,
        current_version_id=qv_id,
        approved_version_id=None,
        bank_status="UNLISTED",
        idempotency_key=idempotency_key,
        lock_version=1,
    )
    qv = V3QuestionVersion(
        id=qv_id,
        question_id=q_id,
        version_number=1,
        parent_version_id=None,
        question_type=question.question_type,
        language=question.language,
        lifecycle_status="DRAFT",
        stem=question.stem,
        stimulus=getattr(question, "stimulus", None),
        response_payload=_extract_response_payload(question),
        explanation=question.explanation,
        requested_bloom=question.requested_bloom_level,
        generated_bloom=question.generated_bloom_level,
        knowledge_dimension=question.knowledge_dimension,
        requested_clo_id=question.requested_clo_id,
        proposed_clo_id=question.proposed_clo_id,
        predicted_difficulty=question.predicted_difficulty,
        empirical_difficulty=None,  # BR-026: NEVER fabricate empirical difficulty
        score_weight=question.score_weight,
        shuffle_locked=question.shuffle_locked,
        content_sha256=content_hash,
        origin_type=origin_type,
        model_name=model_name,
        model_digest=model_digest,
        prompt_version=prompt_version,
        knowledge_unit_ids=list(question.knowledge_unit_ids),
        idempotency_key=f"{idempotency_key}:v1" if idempotency_key else None,
        created_by_user_id=author_user_id,
    )
    db.add(q)
    db.flush()
    db.add(qv)
    db.flush()

    persist_question_evidence(db, qv_id, question)
    return q, qv


def insert_immutable_question_revision(
    db: Session,
    *,
    question_id: str,
    updated_question: QuestionV3,
    actor_user_id: str,
    origin_type: str,  # 'REFINED' | 'HUMAN_EDITED'
    model_name: str | None = None,
    model_digest: str | None = None,
    expected_lock_version: int | None = None,
    job_ctx: JobExecutionContext | None = None,
    idempotency_key: str | None = None,
) -> tuple[V3Question, V3QuestionVersion]:
    """FIX-06 & BR-012/BR-014 & P0-B: ALWAYS INSERT a new immutable V3QuestionVersion row in DRAFT.
    NEVER mutates previous version rows. Enforces job fencing inside same DB transaction when called by a worker!
    """
    if job_ctx is not None:
        assert_fenced_job_ownership(db, job_ctx, require_document_version_id=updated_question.document_version_id)

    if idempotency_key:
        existing_qv = db.execute(
            select(V3QuestionVersion).where(V3QuestionVersion.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing_qv is not None:
            existing_q = db.get(V3Question, existing_qv.question_id)
            if existing_q is not None:
                return existing_q, existing_qv

    q = db.execute(select(V3Question).where(V3Question.id == question_id).with_for_update()).scalar_one_or_none()
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    if expected_lock_version is not None and q.lock_version != expected_lock_version:
        raise HTTPException(status_code=409, detail=f"Optimistic concurrency conflict: expected lock_version={expected_lock_version}, actual={q.lock_version}")

    if (updated_question.subject_id != q.subject_id or updated_question.document_version_id != q.document_version_id
            or updated_question.question_id != q.id):
        raise HTTPException(409, "Question scope mismatch")
    prev_qv = db.get(V3QuestionVersion, q.current_version_id) if q.current_version_id else None
    next_ver_num = (prev_qv.version_number + 1) if prev_qv else 1
    new_qv_id = f"qv_{uuid4().hex[:12]}"
    if not prev_qv or prev_qv.lifecycle_status == "ARCHIVED":
        raise HTTPException(409, "Cannot revise an unavailable version")
    if not updated_question.resolved_evidences:
        original = hydrate_question_v3(db, q, prev_qv)
        updated_question = updated_question.model_copy(update={
            "resolved_evidences": original.resolved_evidences, "source_evidence_handles": original.source_evidence_handles,
        })
    if origin_type == "HUMAN_EDITED":
        # Preserve AI lineage while recording the human actor and origin on the new revision.
        model_name, model_digest = prev_qv.model_name, prev_qv.model_digest
    updated_question = updated_question.model_copy(update={"resolved_evidences": verified_sources(db, updated_question)})
    previous = hydrate_question_v3(db, q, prev_qv)
    locked = ("language", "question_type", "requested_clo_id", "requested_bloom_level",
              "score_weight", "scoring_policy", "blueprint_item_id", "shuffle_locked")
    if any(getattr(previous, k, None) != getattr(updated_question, k, None) for k in locked):
        raise HTTPException(409, "Revision changes locked blueprint fields")
    if (encode_pair(previous.model_dump()) == encode_pair(updated_question.model_dump())
            and previous.explanation.strip() == updated_question.explanation.strip()
            and getattr(previous, "options", None) == getattr(updated_question, "options", None)):
        raise HTTPException(409, "No content change")
    _guard_pair(db, updated_question, exclude=q.id)
    content_hash = compute_question_content_sha256(updated_question)

    new_qv = V3QuestionVersion(
        id=new_qv_id,
        question_id=q.id,
        version_number=next_ver_num,
        parent_version_id=prev_qv.id if prev_qv else None,
        question_type=updated_question.question_type,
        language=updated_question.language,
        lifecycle_status="DRAFT",
        stem=updated_question.stem,
        stimulus=getattr(updated_question, "stimulus", None),
        response_payload=_extract_response_payload(updated_question),
        explanation=updated_question.explanation,
        requested_bloom=updated_question.requested_bloom_level,
        generated_bloom=updated_question.generated_bloom_level,
        knowledge_dimension=updated_question.knowledge_dimension,
        requested_clo_id=updated_question.requested_clo_id,
        proposed_clo_id=updated_question.proposed_clo_id,
        predicted_difficulty=updated_question.predicted_difficulty,
        empirical_difficulty=None,
        score_weight=updated_question.score_weight,
        shuffle_locked=updated_question.shuffle_locked,
        content_sha256=content_hash,
        origin_type=origin_type,
        model_name=model_name,
        model_digest=model_digest,
        prompt_version="v3-final-1.0",
        knowledge_unit_ids=list(updated_question.knowledge_unit_ids),
        idempotency_key=idempotency_key,
        created_by_user_id=actor_user_id,
    )
    db.add(new_qv)
    db.flush()

    persist_question_evidence(db, new_qv_id, updated_question)

    q.current_version_id = new_qv_id
    q.lock_version += 1
    q.updated_at = _utcnow()
    # Strict Root V3 Bank Policy: while a new revision is pending approval, suspend active bank entry for NEW exams
    # (existing exams keep their immutable V3ExamItem snapshot!).
    be = db.execute(select(V3BankEntry).where(V3BankEntry.question_id == q.id)).scalar_one_or_none()
    if be is not None and be.status == "ACTIVE":
        be.status = "SUSPENDED"
        be.suspended_reason = f"Pending approval of new revision v{next_ver_num} (Root V3 strict bank policy)"
        q.bank_status = "SUSPENDED"

    db.flush()
    write_audit(
        db,
        actor_user_id=actor_user_id,
        actor_role="SYSTEM" if origin_type == "REFINED" else "TEACHER",
        action="question_version.created",
        resource_type="question_version",
        resource_id=new_qv_id,
        subject_id=q.subject_id,
        before_state={"previous_version_id": prev_qv.id if prev_qv else None},
        after_state={"version_number": next_ver_num, "content_sha256": content_hash, "origin_type": origin_type},
    )
    return q, new_qv


def subject_comparisons(db: Session, subject_id: str, exclude: str = "") -> tuple[str, ...]:
    rows = db.scalars(
        select(V3QuestionVersion)
        .join(V3Question, V3Question.current_version_id == V3QuestionVersion.id)
        .where(V3Question.subject_id == subject_id, V3Question.id != exclude,
               V3QuestionVersion.lifecycle_status != "ARCHIVED")
        .order_by(V3Question.id)
    )
    return tuple(encode_pair(dict(
        **v.response_payload, stem=v.stem, stimulus=v.stimulus, generated_bloom_level=v.generated_bloom,
        score_weight=v.score_weight, shuffle_locked=v.shuffle_locked, knowledge_dimension=v.knowledge_dimension,
        proposed_clo_id=v.proposed_clo_id, requested_clo_id=v.requested_clo_id,
    )) for v in rows)


def comparison_stems(db: Session, current: V3Question) -> tuple[str, ...]:
    return subject_comparisons(db, current.subject_id, current.id)


def _guard_pair(db: Session, question: QuestionV3, *, exclude: str = "", draft: bool = False) -> None:
    # Serialize concurrent admissions in one subject. No global lock and no cross-subject comparison.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:subject, 31))"),
               {"subject": question.subject_id})
    decision = check_pool(question.model_dump(), subject_comparisons(db, question.subject_id, exclude))
    # A concurrent unresolved candidate can remain a draft. G05 is recomputed at evaluation and approval.
    if decision == "DUPLICATE" or (decision == "REVIEW" and not draft):
        raise HTTPException(409, f"Subject pair verification: {decision}")


def persist_evaluation_run(
    db: Session,
    *,
    question_id: str,
    question_version_id: str,
    report: EvaluationReport,
    generator_digest: str = "",
    evaluator_digest: str = "",
    blind_input_dict: dict[str, Any] | None = None,
    raw_telemetry: dict[str, Any] | None = None,
    job_ctx: JobExecutionContext | None = None,
    idempotency_key: str | None = None,
) -> V3EvaluationRun:
    """Persist immutable EvaluationReport + CriterionResults and transition version lifecycle strictly (P0-B fenced)."""
    if job_ctx is not None:
        q_check = db.get(V3Question, question_id)
        assert_fenced_job_ownership(
            db,
            job_ctx,
            require_document_version_id=q_check.document_version_id if q_check else None,
        )

    if idempotency_key:
        existing_run = db.execute(
            select(V3EvaluationRun).where(V3EvaluationRun.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing_run is not None:
            return existing_run

    qv = db.execute(
        select(V3QuestionVersion)
        .where(V3QuestionVersion.id == question_version_id, V3QuestionVersion.question_id == question_id)
        .with_for_update()
    ).scalar_one_or_none()
    if qv is None:
        raise HTTPException(status_code=404, detail="Question version not found for evaluation persistence")

    rubric = db.get(V3RubricVersion, RUBRIC_ID)
    if (not rubric or not rubric.is_active or report.rubric_version != QQAF_VERSION
            or report.rubric_hash != RUBRIC_HASH or rubric.rubric_hash != RUBRIC_HASH
            or rubric.weights_json != QQAF_GROUP_WEIGHTS
            or rubric.thresholds_json != {"ai_verified_min": 90, "needs_revision_min": 75}):
        raise HTTPException(409, "Invalid rubric binding")
    rubric_id = RUBRIC_ID
    current = db.get(V3Question, question_id, with_for_update=True, populate_existing=True)
    if (not current or current.current_version_id != qv.id or report.question_id != current.id
            or report.version_number != qv.version_number
            or qv.lifecycle_status in {"COMPLETE", "HUMAN_REVIEWING", "ARCHIVED"}):
        raise HTTPException(409, "Stale or protected evaluation target")
    dv = db.get(V3DocumentVersion, current.document_version_id, with_for_update={"read": True}, populate_existing=True)
    if not dv or dv.is_revoked or dv.parse_status != "READY" or dv.subject_id != current.subject_id:
        raise HTTPException(409, "Invalid current evidence source")
    snapshot = hydrate_question_v3(db, current, qv)
    blind = db.get(V3BlindAttempt, report.evaluation_id)
    # Recompute the decision at the write boundary. Discard external scores and gate flags.
    full, groups, score, gate, reasons, decision = compute_qqaf_score(
        snapshot, report.criterion_results, report.issues, report.blind_comparison, report.evidence_report,
        comparison_pool=comparison_stems(db, current))
    if report.decision == "EVALUATION_ERROR":
        decision, gate, score = "EVALUATION_ERROR", False, None
    elif report.decision == "AI_FAILED" and decision == "NEEDS_REVISION" and report.retry_eligible is False:
        decision = "AI_FAILED"
    if (not blind or blind.version_id != qv.id or (job_ctx and blind.job_id != job_ctx.job_id)
            or blind.result_json != report.blind_solver_result.model_dump(mode="json")
            or report.generator_model != qv.model_name or qv.model_digest != generator_digest
            or report.generator_model != get_v3_settings().generator_model
            or report.evaluator_model != get_v3_settings().evaluator_model
            or generator_digest != SELECTED.get(report.generator_model, ("", ""))[1]
            or evaluator_digest != SELECTED.get(report.evaluator_model, ("", ""))[1]
            or not evaluator_digest or not generator_digest or evaluator_digest == generator_digest
            or report.generator_family.casefold() == report.evaluator_family.casefold()
            or not report.evaluator_family or not report.generator_family):
        decision, gate, score = "EVALUATION_ERROR", False, None
        reasons.append("INVALID_BLIND_OR_MODEL_BINDING")
    from modules.evaluation.blind_solver import build_blind_solver_input, compare_blind_solution_with_key
    expected_dto = build_blind_solver_input(snapshot, independent_evidences=report.evidence_report.independent_evidences)
    if blind and report.decision not in {"EVALUATION_ERROR", "EVALUATION_INCOMPLETE"} and (
        blind.input_json != expected_dto.model_dump(mode="json") or not qv.prompt_version
    ):
        decision, gate, score = "EVALUATION_ERROR", False, None
        reasons.append("INVALID_ANSWER_FREE_INPUT")
    if report.blind_solver_result and (
        report.blind_solver_result.question_id != current.id
        or report.blind_solver_result.version_number != qv.version_number
        or report.blind_solver_result.evaluator_model != report.evaluator_model
        or compare_blind_solution_with_key(snapshot, report.blind_solver_result).agrees_with_key
        != report.blind_comparison.agrees_with_key
    ):
        decision, gate, score = "EVALUATION_ERROR", False, None
        reasons.append("INVALID_BLIND_COMPARISON")
    for detail in report.evidence_report.claim_verdicts:
        if detail.verdict in {"SUPPORTED", "CONTRADICTED"} and not any(
            (source := db.get(V3SourceSpan, sid)) and detail.source_quote and detail.source_quote in source.exact_text
            for sid in detail.evidence_span_ids
        ):
            decision, gate, score = "EVALUATION_ERROR", False, None
            reasons.append("UNRESOLVED_QUOTE")
    for sid in set(report.evidence_report.independent_span_ids):
        span = db.get(V3SourceSpan, sid)
        if (not span or span.is_unreadable or span.document_version_id != current.document_version_id
                or span.content_hash != text_digest(span.exact_text) or span.subject_id != current.subject_id):
            decision, gate, score = "EVALUATION_ERROR", False, None
            reasons.append("INVALID_SOURCE_SPAN")
    if decision == "AI_VERIFIED" and report.decision != decision:
        decision, gate, score = "EVALUATION_ERROR", False, None
        reasons.append("INCONSISTENT_DECISION")
    report.decision, report.weighted_score, report.hard_gate_passed = decision, score, gate
    report.criterion_results = full
    report.hard_gate_blockers = list(dict.fromkeys(report.hard_gate_blockers + reasons))

    tech_status = (
        report.decision
        if report.decision in {"EVALUATION_INCOMPLETE", "EVALUATION_ERROR"}
        else "COMPLETED"
    )
    run_id = report.evaluation_id
    ev_run = V3EvaluationRun(
        id=run_id,
        question_id=question_id,
        question_version_id=question_version_id,
        rubric_version_id=rubric_id,
        generator_model=report.generator_model,
        generator_digest=generator_digest,
        evaluator_model=report.evaluator_model,
        evaluator_digest=evaluator_digest,
        technical_status=tech_status,
        decision=report.decision,
        weighted_score=None if tech_status != "COMPLETED" else report.weighted_score,
        hard_gate_passed=bool(report.hard_gate_passed and tech_status == "COMPLETED"),
        hard_gate_blockers=list(report.hard_gate_blockers),
        blind_input_json=blind.input_json if blind else {},
        blind_result_json=report.blind_solver_result.model_dump() if report.blind_solver_result else {},
        blind_agrees=report.blind_comparison.agrees_with_key if report.blind_comparison else None,
        evidence_report_json=report.evidence_report.model_dump() if report.evidence_report else {},
        raw_telemetry_json={**(raw_telemetry or {}), "rubric_hash": RUBRIC_HASH, "content_hash": qv.content_sha256,
                            "question_version_id": qv.id, "prompt_version": "qqaf.assessment.1",
                            "criteria": {r.criterion_id: r.model_dump(mode="json") for r in full},
                            "generator_family": report.generator_family,
                            "evaluator_family": report.evaluator_family,
                            "group_scores": {gid: item.model_dump(mode="json") for gid, item in groups.items()},
                            "issues": [item.model_dump(mode="json") for item in report.issues],
                            "evaluated_bloom_level": report.evaluated_bloom_level,
                            "bloom_reason": report.bloom_evaluation_reason},
        idempotency_key=idempotency_key,
    )
    db.add(ev_run)
    db.flush()

    for cr in report.criterion_results:
        db.add(
            V3CriterionResult(
                id=f"cr_{uuid4().hex[:12]}",
                evaluation_run_id=run_id,
                criterion_id=cr.criterion_id,
                group_id=cr.group_id,
                verdict=cr.verdict,
                ordinal_score=cr.ordinal_score,
                severity=cr.severity_if_failed,
                dedup_cluster=cr.dedup_cluster,
                stage=cr.stage,
                evidence_refs=cr.evidence_refs,
                reason=cr.reason,
                blocks_hard_gate=cr.blocks_hard_gate,
            )
        )

    # Strict State Machine Transition (BR-007, BR-008, BR-009): AI NEVER transitions to COMPLETE!
    qv.latest_evaluation_run_id = run_id
    if report.evaluated_bloom_level is not None:
        qv.evaluated_bloom = report.evaluated_bloom_level
    if report.decision == "AI_VERIFIED" and ev_run.hard_gate_passed:
        qv.lifecycle_status = "AI_VERIFIED"
    elif report.decision == "NEEDS_REVISION":
        qv.lifecycle_status = "NEEDS_REVISION"
    elif report.decision == "AI_FAILED":
        qv.lifecycle_status = "AI_FAILED"
    else:
        # EVALUATION_INCOMPLETE or EVALUATION_ERROR -> return safely to DRAFT for retry (never mislabeled AI_FAILED!)
        qv.lifecycle_status = "DRAFT"

    db.flush()
    return ev_run


# ==============================================================================
# HUMAN REVIEW WORKFLOW (ZERO-BYPASS, SERVER-SIDE RBAC, OPTIMISTIC LOCK)
# ==============================================================================


def current_verification(db: Session, qv: V3QuestionVersion, run: V3EvaluationRun | None) -> bool:
    rubric = db.get(V3RubricVersion, RUBRIC_ID)
    if not (rubric and rubric.is_active and rubric.rubric_hash == RUBRIC_HASH and run
            and rubric.weights_json == QQAF_GROUP_WEIGHTS
            and rubric.thresholds_json == {"ai_verified_min": 90, "needs_revision_min": 75}
            and run.question_id == qv.question_id and not run.hard_gate_blockers
            and run.id == qv.latest_evaluation_run_id and run.question_version_id == qv.id
            and run.rubric_version_id == RUBRIC_ID and run.decision == "AI_VERIFIED"
            and run.technical_status == "COMPLETED" and run.hard_gate_passed and run.blind_agrees
            and run.weighted_score is not None and run.weighted_score >= 90
            and run.raw_telemetry_json.get("rubric_hash") == RUBRIC_HASH
            and run.raw_telemetry_json.get("content_hash") == qv.content_sha256):
        return False
    from modules.evaluation.blind_solver import BlindSolverResult
    from modules.evaluation.evidence_verifier import EvidenceVerificationReport

    try:
        blind = BlindSolverResult.model_validate(run.blind_result_json)
        proof = EvidenceVerificationReport.model_validate(run.evidence_report_json)
    except ValueError:
        return False
    attempt = db.get(V3BlindAttempt, run.id)
    if (not attempt or attempt.version_id != qv.id or attempt.result_json != run.blind_result_json
            or attempt.input_json != run.blind_input_json or blind.question_id != qv.question_id
            or blind.version_number != qv.version_number or blind.solvability_status != "SOLVED"
            or blind.evaluator_model != run.evaluator_model or proof.verdict != "SUPPORTED"
            or proof.entailment != "SUPPORTED" or proof.contradiction != "NONE_DETECTED"
            or proof.sufficiency != "SUFFICIENT" or proof.relevance == "NONE"
            or not proof.independent_span_ids or not proof.claim_verdicts
            or proof.citation_validity != "VALID" or proof.source_integrity != "VALID"):
        return False
    records = db.scalars(select(V3CriterionResult).where(V3CriterionResult.evaluation_run_id == run.id)).all()
    matrix = run.raw_telemetry_json.get("criteria")
    canonical = {c.criterion_id: c.severity for c in QQAF_CRITERIA}
    if (not isinstance(matrix, dict) or set(matrix) != set(canonical) or len(records) != 71
            or {r.criterion_id for r in records} != set(canonical)):
        return False
    for row in records:
        item = matrix[row.criterion_id]
        if (not isinstance(item, dict) or item.get("criterion_id") != row.criterion_id
                or row.severity != canonical[row.criterion_id] or item.get("severity_if_failed") != row.severity
                or item.get("verdict") != row.verdict or item.get("ordinal_score") != row.ordinal_score
                or row.verdict == "UNKNOWN" or row.blocks_hard_gate
                or (row.verdict == "FAIL" and row.severity in {"CRITICAL", "MAJOR"})):
            return False
    return True


def claim_question_for_review(
    db: Session,
    *,
    actor: AuthenticatedActor,
    question_id: str,
    expected_lock_version: int,
) -> dict[str, Any]:
    actor.require_teacher()  # Admin strictly prohibited (BR-010)
    q = db.execute(select(V3Question).where(V3Question.id == question_id).with_for_update()).scalar_one_or_none()
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    member_role = actor.require_subject_access(q.subject_id)

    if q.lock_version != expected_lock_version:
        raise HTTPException(status_code=409, detail=f"Version conflict: expected {expected_lock_version}, actual {q.lock_version}")

    # Separation of Duties check (author cannot self-review unless sole lecturer policy explicitly verified)
    if q.author_user_id == actor.user_id:
        active_teachers = db.execute(
            select(V3SubjectMembership).where(
                V3SubjectMembership.subject_id == q.subject_id,
                V3SubjectMembership.is_active.is_(True),
            )
        ).scalars().all()
        if len(active_teachers) > 1 or member_role != "PHU_TRACH":
            raise HTTPException(status_code=403, detail="Separation of Duties violation: author cannot self-review when peer lecturers exist")

    qv = db.get(V3QuestionVersion, q.current_version_id) if q.current_version_id else None
    if qv is None or qv.lifecycle_status != "AI_VERIFIED":
        raise HTTPException(
            status_code=409,
            detail=f"Zero-Bypass Policy (BR-011): only AI_VERIFIED questions can enter HUMAN_REVIEWING (current={qv.lifecycle_status if qv else None})",
        )

    # Verify latest evaluation run strictly matches this exact version and passed Hard Quality Gate
    ev_run = db.get(V3EvaluationRun, qv.latest_evaluation_run_id) if qv.latest_evaluation_run_id else None
    if not current_verification(db, qv, ev_run):
        raise HTTPException(status_code=409, detail="Zero-Bypass Policy (BR-031): missing valid AI_VERIFIED evaluation for current version")

    dv = db.get(V3DocumentVersion, q.document_version_id, with_for_update={"read": True}, populate_existing=True)
    if dv is None or dv.is_revoked or dv.parse_status != "READY":
        raise HTTPException(status_code=409, detail="Source document version is revoked; cannot review for approval")

    qv.lifecycle_status = "HUMAN_REVIEWING"
    qv.claimed_by_user_id = actor.user_id
    q.lock_version += 1
    q.updated_at = _utcnow()
    db.flush()

    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action="question.claimed_for_review",
        resource_type="question_version",
        resource_id=qv.id,
        subject_id=q.subject_id,
        after_state={"lifecycle_status": "HUMAN_REVIEWING", "lock_version": q.lock_version},
    )
    return {
        "question_id": q.id,
        "question_version_id": qv.id,
        "version_number": qv.version_number,
        "lifecycle_status": qv.lifecycle_status,
        "lock_version": q.lock_version,
    }


def submit_human_review_decision(
    db: Session,
    *,
    actor: AuthenticatedActor,
    question_id: str,
    expected_lock_version: int,
    expected_version_number: int,
    decision: str,  # 'APPROVE' | 'REJECT' | 'REQUEST_REVISION'
    checklist: dict[str, bool],
    comment: str = "",
    rejection_reason: str | None = None,
) -> dict[str, Any]:
    actor.require_teacher()  # Admin strictly prohibited (BR-010)
    if decision not in {"APPROVE", "REJECT", "REQUEST_REVISION"}:
        raise HTTPException(status_code=400, detail=f"Invalid review decision: {decision}")

    q = db.execute(select(V3Question).where(V3Question.id == question_id).with_for_update()).scalar_one_or_none()
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    member_role = actor.require_subject_access(q.subject_id)

    # Optimistic locking (BR-032)
    if q.lock_version != expected_lock_version:
        raise HTTPException(status_code=409, detail=f"Optimistic lock mismatch: expected {expected_lock_version}, actual {q.lock_version}")

    # Re-verify SoD at commit time
    if q.author_user_id == actor.user_id:
        active_teachers = db.execute(
            select(V3SubjectMembership).where(
                V3SubjectMembership.subject_id == q.subject_id,
                V3SubjectMembership.is_active.is_(True),
            )
        ).scalars().all()
        if len(active_teachers) > 1 or member_role != "PHU_TRACH":
            raise HTTPException(status_code=403, detail="Separation of Duties violation: author cannot self-approve")

    qv = db.get(V3QuestionVersion, q.current_version_id) if q.current_version_id else None
    if qv is None or qv.version_number != expected_version_number:
        raise HTTPException(status_code=409, detail="Exact question version mismatch (BR-031)")
    if qv.lifecycle_status != "HUMAN_REVIEWING":
        raise HTTPException(status_code=409, detail=f"Question must be in HUMAN_REVIEWING state (current={qv.lifecycle_status})")
    if qv.claimed_by_user_id != actor.user_id:
        raise HTTPException(status_code=409, detail="Question is currently claimed by another reviewer")

    # Re-verify exact evaluation run & source validity (ZERO-BYPASS!)
    ev_run = db.get(V3EvaluationRun, qv.latest_evaluation_run_id) if qv.latest_evaluation_run_id else None
    if not current_verification(db, qv, ev_run):
        raise HTTPException(status_code=409, detail="Zero-Bypass Policy (BR-011/BR-031): valid AI_VERIFIED evaluation missing for exact version")

    dv = db.get(V3DocumentVersion, q.document_version_id, with_for_update={"read": True}, populate_existing=True)
    if dv is None or dv.is_revoked or dv.parse_status != "READY" or dv.subject_id != q.subject_id:
        raise HTTPException(status_code=409, detail="Source document unavailable for approval")

    if decision == "APPROVE":
        _guard_pair(db, hydrate_question_v3(db, q, qv), exclude=q.id)
        missing = [k for k in MANDATORY_CHECKLIST_KEYS if checklist.get(k) is not True]
        if missing:
            raise HTTPException(status_code=400, detail=f"All 7 mandatory lecturer checklist items must be explicitly confirmed (missing: {missing})")
    elif decision in {"REJECT", "REQUEST_REVISION"}:
        if not (rejection_reason or comment).strip():
            raise HTTPException(status_code=400, detail="BR-021: rejection/revision reason is mandatory")

    review = V3HumanReview(
        id=f"rev_{uuid4().hex[:12]}",
        question_id=q.id,
        question_version_id=qv.id,
        evaluation_run_id=ev_run.id,
        reviewer_user_id=actor.user_id,
        reviewer_member_role=member_role,
        decision=decision,
        checklist_json={k: bool(checklist.get(k, False)) for k in MANDATORY_CHECKLIST_KEYS},
        comment=comment.strip(),
        rejection_reason=(rejection_reason or "").strip() or None,
    )
    db.add(review)
    db.flush()

    if decision == "APPROVE":
        qv.lifecycle_status = "COMPLETE"
        qv.approved_bloom = qv.evaluated_bloom or qv.generated_bloom
        qv.approved_clo_id = qv.evaluated_clo_id or qv.proposed_clo_id or qv.requested_clo_id
        q.approved_version_id = qv.id
        q.bank_status = "ACTIVE"
        existing_bank = db.execute(select(V3BankEntry).where(V3BankEntry.question_id == q.id)).scalar_one_or_none()
        if existing_bank is None:
            db.add(
                V3BankEntry(
                    id=f"bank_{uuid4().hex[:10]}",
                    subject_id=q.subject_id,
                    question_id=q.id,
                    approved_version_id=qv.id,
                    evaluation_run_id=ev_run.id,
                    human_review_id=review.id,
                    status="ACTIVE",
                )
            )
        else:
            existing_bank.approved_version_id = qv.id
            existing_bank.evaluation_run_id = ev_run.id
            existing_bank.human_review_id = review.id
            existing_bank.status = "ACTIVE"
            existing_bank.suspended_reason = None
            existing_bank.updated_at = _utcnow()
    elif decision == "REJECT":
        qv.lifecycle_status = "REJECTED"
    else:
        qv.lifecycle_status = "NEEDS_REVISION"

    qv.claimed_by_user_id = None
    q.lock_version += 1
    q.updated_at = _utcnow()
    db.flush()

    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action=f"question.review_{decision.lower()}",
        resource_type="question_version",
        resource_id=qv.id,
        subject_id=q.subject_id,
        after_state={
            "lifecycle_status": qv.lifecycle_status,
            "bank_status": q.bank_status,
            "review_id": review.id,
            "evaluation_run_id": ev_run.id,
        },
    )
    return {
        "review_id": review.id,
        "question_id": q.id,
        "question_version_id": qv.id,
        "version_number": qv.version_number,
        "lifecycle_status": qv.lifecycle_status,
        "bank_status": q.bank_status,
        "lock_version": q.lock_version,
    }


# ==============================================================================
# OFFICIAL QUESTION BANK & IMMUTABLE EXAM ASSEMBLY / EXPORT
# ==============================================================================


def query_official_bank(
    db: Session,
    *,
    actor: AuthenticatedActor,
    subject_id: str | None = None,
) -> list[dict[str, Any]]:
    """Strict Root V3 Bank Eligibility (FINAL_DESIGN Section 7, BR-023):
    current_version_id == approved_version_id, COMPLETE, bank ACTIVE, source NOT revoked, authorized subject.
    """
    if subject_id:
        actor.require_subject_access(subject_id, allow_admin_read=True)
        allowed = [subject_id]
    elif actor.is_admin:
        allowed = None
    else:
        allowed = sorted(actor.authorized_subject_ids)
        if not allowed:
            return []

    stmt = (
        select(V3BankEntry, V3Question, V3QuestionVersion, V3DocumentVersion)
        .join(V3Question, V3Question.id == V3BankEntry.question_id)
        .join(V3QuestionVersion, V3QuestionVersion.id == V3BankEntry.approved_version_id)
        .join(V3DocumentVersion, V3DocumentVersion.id == V3Question.document_version_id)
        .where(
            V3BankEntry.status == "ACTIVE",
            V3Question.bank_status == "ACTIVE",
            V3Question.subject_id == V3BankEntry.subject_id,
            V3QuestionVersion.question_id == V3Question.id,
            V3DocumentVersion.subject_id == V3Question.subject_id,
            V3Question.current_version_id == V3Question.approved_version_id,
            V3Question.approved_version_id == V3BankEntry.approved_version_id,
            V3QuestionVersion.lifecycle_status == "COMPLETE",
            V3DocumentVersion.is_revoked.is_(False),
        )
    )
    if allowed is not None:
        stmt = stmt.where(V3BankEntry.subject_id.in_(allowed))

    rows = db.execute(stmt.order_by(V3BankEntry.activated_at.desc()).with_for_update(read=True)).all()
    results = []
    for be, q, qv, _dv in rows:
        review = db.get(V3HumanReview, be.human_review_id)
        if (not current_verification(db, qv, db.get(V3EvaluationRun, be.evaluation_run_id))
                or not review or review.question_version_id != qv.id or review.decision != "APPROVE"
                or review.evaluation_run_id != be.evaluation_run_id or _dv.parse_status != "READY"
                or (q.share_scope == "PRIVATE" and actor.user_id != q.author_user_id)):
            continue
        q_obj = hydrate_question_v3(db, q, qv)
        results.append(
            {
                "bank_entry_id": be.id,
                "question_id": q.id,
                "approved_version_id": qv.id,
                "version_number": qv.version_number,
                "content_sha256": qv.content_sha256,
                "subject_id": q.subject_id,
                "evaluation_run_id": be.evaluation_run_id,
                "human_review_id": be.human_review_id,
                "question": q_obj.model_dump(),
            }
        )
    return results


def assemble_and_persist_exam(
    db: Session,
    *,
    actor: AuthenticatedActor,
    request: ExamBlueprintRequest,
    variant_codes: list[str] | None = None,
) -> dict[str, Any]:
    actor.require_subject_access(request.subject_id)
    eligible_rows = query_official_bank(db, actor=actor, subject_id=request.subject_id)
    if not eligible_rows:
        raise HTTPException(status_code=409, detail="No COMPLETE & ACTIVE official bank questions available in this subject")

    from modules.evaluation.blind_solver import BlindComparisonOutcome, BlindSolverResult
    from modules.evaluation.evidence_verifier import EvidenceVerificationReport
    from modules.exams.blueprint_v3 import AssembledExam
    from modules.questions.state_machine_v3 import (
        HumanReviewChecklist,
        HumanReviewRecord,
        QuestionBankAggregate,
        QuestionVersionRecord,
    )

    bank_aggregates: list[QuestionBankAggregate] = []
    meta_by_qid: dict[str, dict[str, Any]] = {}
    for r in eligible_rows:
        q_obj = _QUESTION_V3_ADAPTER.validate_python(r["question"])
        ev_row = db.get(V3EvaluationRun, r["evaluation_run_id"])
        hr_row = db.get(V3HumanReview, r["human_review_id"])
        q_row = db.get(V3Question, r["question_id"])
        if ev_row is None or hr_row is None or q_row is None:
            continue

        telemetry = ev_row.raw_telemetry_json
        blind = BlindSolverResult.model_validate(ev_row.blind_result_json)
        proof = EvidenceVerificationReport.model_validate(ev_row.evidence_report_json)
        eval_report = EvaluationReport(
            evaluation_id=ev_row.id,
            question_id=r["question_id"],
            version_number=int(r["version_number"]),
            generator_model=ev_row.generator_model,
            generator_family=telemetry.get("generator_family", get_v3_settings().generator_family),
            evaluator_model=ev_row.evaluator_model,
            evaluator_family=blind.evaluator_family,
            evaluated_at=ev_row.created_at.isoformat(),
            blind_solver_result=blind,
            blind_comparison=BlindComparisonOutcome(
                agrees_with_key=ev_row.blind_agrees,
                solvability_status=blind.solvability_status,
                blocks_hard_gate=not ev_row.blind_agrees,
            ),
            evidence_report=proof,
            criterion_results=list(telemetry["criteria"].values()),
            issues=telemetry.get("issues", []),
            group_scores=telemetry.get("group_scores", {}),
            evaluated_bloom_level=telemetry.get("evaluated_bloom_level"),
            bloom_evaluation_reason=telemetry.get("bloom_reason", ""),
            weighted_score=ev_row.weighted_score,
            hard_gate_passed=bool(ev_row.hard_gate_passed),
            hard_gate_blockers=list(ev_row.hard_gate_blockers or []),
            decision=ev_row.decision,  # type: ignore[arg-type]
        )
        hr_rec = HumanReviewRecord(
            review_id=hr_row.id,
            reviewer_id=hr_row.reviewer_user_id,
            question_id=r["question_id"],
            question_version_id=r["approved_version_id"],
            version_number=int(r["version_number"]),
            evaluation_run_id=ev_row.id,
            decision=hr_row.decision,  # type: ignore[arg-type]
            checklist=HumanReviewChecklist.model_validate(hr_row.checklist_json or {}),
            comment=hr_row.comment or "",
            role_at_review=hr_row.reviewer_member_role,
            applicable_policy_version="sod_policy_v3.0",
        )
        ver_rec = QuestionVersionRecord(
            question_version_id=r["approved_version_id"],
            question_id=r["question_id"],
            version_number=int(r["version_number"]),
            status="COMPLETE",
            payload=q_obj,
            author_id=q_row.author_user_id,
            evaluation_report=eval_report,
            human_review=hr_rec,
        )
        agg = QuestionBankAggregate(
            question_id=r["question_id"],
            subject_id=r["subject_id"],
            author_id=q_row.author_user_id,
            current_version_number=int(r["version_number"]),
            approved_version_number=int(r["version_number"]),
            approved_version_id=r["approved_version_id"],
            bank_availability="ACTIVE",
            versions={int(r["version_number"]): ver_rec},
        )
        bank_aggregates.append(agg)
        meta_by_qid[r["question_id"]] = r

    assembly: AssembledExam = assemble_exam_from_bank(
        request,
        bank_aggregates,
        authorized_subject_ids={request.subject_id},
    )
    if assembly.status != "FEASIBLE" or not assembly.items:
        raise HTTPException(
            status_code=409,
            detail={
                "status": assembly.status,
                "conflicts": assembly.conflicting_constraints,
            },
        )

    codes = variant_codes or ["101", "102"]
    variants = generate_multi_code_variants(assembly, variant_codes=codes)

    exam_id = request.exam_id or f"exam_{uuid4().hex[:10]}"
    exam = V3Exam(
        id=exam_id,
        subject_id=request.subject_id,
        created_by_user_id=actor.user_id,
        title=request.title,
        blueprint_request_json=request.model_dump(mode="json"),
        total_score=float(assembly.total_score),
        status="ASSEMBLED",
    )
    db.add(exam)
    db.flush()

    for idx, snap in enumerate(assembly.items, start=1):
        m = meta_by_qid[snap.question_id]
        db.add(
            V3ExamItem(
                id=f"exi_{uuid4().hex[:10]}",
                exam_id=exam_id,
                order_index=idx,
                question_id=snap.question_id,
                question_version_id=m["approved_version_id"],
                content_sha256=m["content_sha256"],
                score_weight=snap.score_weight,
                snapshot_json=snap.model_dump(mode="json"),
            )
        )

    for v in variants:
        v_key = {str(it.position): it.remapped_answer_key for it in v.items}
        db.add(
            V3ExamVariant(
                id=f"exv_{uuid4().hex[:10]}",
                exam_id=exam_id,
                variant_code=v.variant_code,
                variant_json=v.model_dump(mode="json"),
                answer_key_json=v_key,
            )
        )
    db.flush()

    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action="exam.assembled",
        resource_type="exam",
        resource_id=exam_id,
        subject_id=request.subject_id,
        after_state={"question_count": len(assembly.items), "variant_codes": codes},
    )
    return {
        "exam_id": exam_id,
        "status": "ASSEMBLED",
        "snapshot_count": len(assembly.items),
        "variants": [v.model_dump() for v in variants],
    }


def require_exam_content(actor: AuthenticatedActor, exam: V3Exam) -> None:
    """Exam snapshots/variants contain keys. Catalog admin visibility covers metadata only."""
    actor.require_teacher()
    role = actor.require_subject_access(exam.subject_id)
    if role != "PHU_TRACH" and actor.user_id != exam.created_by_user_id:
        raise HTTPException(status_code=403, detail="Only the exam owner or subject lead may access exam content")


def export_persisted_exam(
    db: Session,
    *,
    actor: AuthenticatedActor,
    exam_id: str,
    export_format: str,
    variant_code: str | None = None,
    variant_id: str | None = None,
    idempotency_key: str | None = None,
    storage: ContentAddressedStorage | None = None,
) -> dict[str, Any]:
    """Export a SPECIFIC persisted V3ExamVariant (or BASE) into real binary PDF/DOCX or spec Moodle XML/GIFT/Answer Key (P0-C)."""
    exam = db.get(V3Exam, exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    require_exam_content(actor, exam)

    valid_formats = {"PDF", "DOCX", "ANSWER_KEY", "MOODLE_XML", "MOODLE_GIFT"}
    fmt = (export_format or "").strip().upper()
    if fmt not in valid_formats:
        raise HTTPException(status_code=400, detail=f"Unsupported export_format: {export_format!r}. Allowed: {sorted(valid_formats)}")

    if variant_id and variant_code:
        pair = db.get(V3ExamVariant, variant_id)
        if not pair or pair.exam_id != exam.id or pair.variant_code != variant_code:
            raise HTTPException(409, "Exam variant mismatch")
    if idempotency_key:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": idempotency_key})
        existing_rec = db.execute(
            select(V3ExamExport).where(V3ExamExport.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing_rec is not None:
            if (existing_rec.exam_id != exam_id or existing_rec.created_by_user_id != actor.user_id
                    or existing_rec.export_format != fmt
                    or (variant_id and existing_rec.variant_id != variant_id)
                    or (variant_code and existing_rec.variant_code != variant_code)):
                raise HTTPException(409, "Idempotency key belongs to another export")
            return {
                "export_id": existing_rec.id,
                "exam_id": exam_id,
                "variant_id": existing_rec.variant_id,
                "variant_code": existing_rec.variant_code,
                "format": existing_rec.export_format,
                "status": existing_rec.compatibility_status,
                "error_code": "EXPORT_INCOMPATIBLE" if existing_rec.compatibility_status == "BLOCKED_INCOMPATIBLE" else None,
                "filename": existing_rec.filename,
                "mime_type": existing_rec.mime_type,
                "byte_size": existing_rec.byte_size,
                "render_version": existing_rec.render_version,
                "sha256_hash": existing_rec.sha256_hash,
                "warnings": list(existing_rec.warnings_json or []),
                "incompatible_items": [],
                "download_url": f"/api/v3/exams/{exam_id}/exports/{existing_rec.id}/download" if existing_rec.object_key else None,
                "content": "",
            }

    from modules.exams.blueprint_v3 import AssembledExam, ExamSnapshotItem

    # Resolve the exact persisted V3ExamVariant (NEVER re-shuffle on export, NEVER ignore requested variant!)
    selected_variant: V3ExamVariant | None = None
    if variant_id:
        selected_variant = db.execute(
            select(V3ExamVariant).where(V3ExamVariant.id == variant_id, V3ExamVariant.exam_id == exam_id)
        ).scalar_one_or_none()
        if selected_variant is None:
            raise HTTPException(status_code=404, detail=f"Exam variant_id not found: {variant_id}")
    elif variant_code and variant_code.upper() != "BASE":
        selected_variant = db.execute(
            select(V3ExamVariant).where(V3ExamVariant.exam_id == exam_id, V3ExamVariant.variant_code == variant_code)
        ).scalar_one_or_none()
        if selected_variant is None:
            raise HTTPException(status_code=404, detail=f"Exam variant_code not found: {variant_code}")
    elif variant_code is None:
        # Default to first persisted variant (e.g., "101") if variants exist; fall back to BASE only when none exist
        selected_variant = db.execute(
            select(V3ExamVariant).where(V3ExamVariant.exam_id == exam_id).order_by(V3ExamVariant.variant_code.asc())
        ).scalars().first()

    if selected_variant is not None:
        assembly = AssembledExam.model_validate(selected_variant.variant_json)
        resolved_variant_id: str | None = selected_variant.id
        resolved_variant_code = selected_variant.variant_code
    else:
        items = db.execute(select(V3ExamItem).where(V3ExamItem.exam_id == exam_id).order_by(V3ExamItem.order_index)).scalars().all()
        if not items:
            raise HTTPException(status_code=409, detail="Exam has no immutable items")
        snapshots = [ExamSnapshotItem.model_validate(it.snapshot_json) for it in items]
        assembly = AssembledExam(
            exam_id=exam.id,
            variant_code="BASE",
            variant_kind="BASE_EXAM",
            subject_id=exam.subject_id,
            title=exam.title,
            status="FEASIBLE",
            items=snapshots,
            total_score=float(exam.total_score),
        )
        resolved_variant_id = None
        resolved_variant_code = "BASE"

    exp = export_exam(assembly, export_format=fmt)  # type: ignore[arg-type]

    object_key = None
    sha_hex = None
    byte_size = 0
    if exp.status != "BLOCKED_INCOMPATIBLE" and exp.content_bytes:
        store = storage or ContentAddressedStorage()
        object_key, sha_hex, byte_size = store.put_bytes(exp.content_bytes, namespace="exports")

    rec = V3ExamExport(
        id=f"exp_{uuid4().hex[:10]}",
        exam_id=exam_id,
        variant_id=resolved_variant_id,
        variant_code=resolved_variant_code,
        export_format=fmt,
        compatibility_status=exp.status,
        filename=exp.filename or None,
        mime_type=exp.mime_type or None,
        byte_size=byte_size if object_key else 0,
        render_version=exp.render_version,
        object_key=object_key,
        sha256_hash=sha_hex,
        idempotency_key=idempotency_key,
        warnings_json=list(exp.warnings),
        created_by_user_id=actor.user_id,
    )
    db.add(rec)
    db.flush()

    write_audit(
        db,
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        action="exam.exported",
        resource_type="exam_export",
        resource_id=rec.id,
        subject_id=exam.subject_id,
        after_state={
            "exam_id": exam_id,
            "variant_id": resolved_variant_id,
            "variant_code": resolved_variant_code,
            "format": fmt,
            "status": exp.status,
            "byte_size": byte_size,
            "sha256_hash": sha_hex,
        },
    )
    return {
        "export_id": rec.id,
        "exam_id": exam_id,
        "variant_id": resolved_variant_id,
        "variant_code": resolved_variant_code,
        "format": fmt,
        "status": exp.status,
        "error_code": exp.error_code,
        "filename": exp.filename,
        "mime_type": exp.mime_type,
        "byte_size": byte_size,
        "render_version": exp.render_version,
        "sha256_hash": sha_hex,
        "warnings": list(exp.warnings),
        "incompatible_items": list(exp.incompatible_items),
        "download_url": f"/api/v3/exams/{exam_id}/exports/{rec.id}/download" if object_key else None,
        "content": "" if exp.is_binary else exp.content,
    }
