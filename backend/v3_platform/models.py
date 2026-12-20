"""Complete QBankCTU V3 Final Relational + pgvector Data Model (SQLAlchemy 2.x + psycopg 3).

Enforces all Section 7 & BR-001..BR-032 invariants at the database level:
- Authoritative server-side RBAC & subject memberships (FIX-01).
- Single PostgreSQL + pgvector authoritative store (FIX-02, FIX-03).
- Immutable question version content + composite FKs binding evaluation, review, bank, and exam
  snapshots strictly to the exact `(question_version_id, question_id)` pair (FIX-06, BR-014, BR-024, BR-031).
- Durable jobs with monotonic fencing_token, lease, heartbeat, SSE job_events, outbox, and distributed GPU leases.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from v3_platform.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ==============================================================================
# 1. IDENTITY & ACADEMIC CATALOG
# ==============================================================================


class V3OrgUnit(Base):
    __tablename__ = "v3_org_units"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    unit_type: Mapped[str] = mapped_column(String(32), nullable=False, default="SCHOOL")
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("v3_org_units.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3User(Base):
    __tablename__ = "v3_users"
    __table_args__ = (CheckConstraint("role IN ('ADMIN', 'TEACHER')", name="ck_v3_users_role"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="TEACHER")
    staff_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    org_unit_id: Mapped[str | None] = mapped_column(ForeignKey("v3_org_units.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class V3ExternalIdentity(Base):
    __tablename__ = "v3_external_identities"
    __table_args__ = (UniqueConstraint("issuer", "subject_claim", name="uq_v3_ext_identity_iss_sub"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id", ondelete="CASCADE"), nullable=False, index=True)
    issuer: Mapped[str] = mapped_column(String(512), nullable=False)
    subject_claim: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3Program(Base):
    __tablename__ = "v3_programs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    org_unit_id: Mapped[str | None] = mapped_column(ForeignKey("v3_org_units.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3PLO(Base):
    __tablename__ = "v3_plos"
    __table_args__ = (UniqueConstraint("program_id", "code", name="uq_v3_plo_prog_code"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("v3_programs.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class V3Subject(Base):
    __tablename__ = "v3_subjects"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DE_XUAT', 'HOAT_DONG', 'NGUNG_HOAT_DONG', 'TU_CHOI')",
            name="ck_v3_subjects_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    program_id: Mapped[str | None] = mapped_column(ForeignKey("v3_programs.id"), nullable=True)
    org_unit_id: Mapped[str | None] = mapped_column(ForeignKey("v3_org_units.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="HOAT_DONG")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3SubjectMembership(Base):
    __tablename__ = "v3_subject_memberships"
    __table_args__ = (
        UniqueConstraint("subject_id", "user_id", name="uq_v3_subject_member"),
        CheckConstraint("member_role IN ('PHU_TRACH', 'THAM_GIA')", name="ck_v3_subject_member_role"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id", ondelete="CASCADE"), nullable=False, index=True)
    member_role: Mapped[str] = mapped_column(String(32), nullable=False, default="THAM_GIA")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3Chapter(Base):
    __tablename__ = "v3_chapters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(255), nullable=False)


class V3CLO(Base):
    __tablename__ = "v3_clos"
    __table_args__ = (
        UniqueConstraint("subject_id", "code", name="uq_v3_clo_subj_code"),
        CheckConstraint("bloom_target_min >= 1 AND bloom_target_max <= 6 AND bloom_target_min <= bloom_target_max", name="ck_v3_clo_bloom"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    bloom_target_min: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    bloom_target_max: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    keywords_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    is_official: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


# ==============================================================================
# 2. DOCUMENT INTELLIGENCE, KNOWLEDGE MAP & PGVECTOR RETRIEVAL
# ==============================================================================


class V3Document(Base):
    __tablename__ = "v3_documents"
    __table_args__ = (CheckConstraint("status IN ('ACTIVE', 'REVOKED', 'ARCHIVED')", name="ck_v3_documents_status"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    current_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3DocumentVersion(Base):
    __tablename__ = "v3_document_versions"
    __table_args__ = (UniqueConstraint("document_id", "version_number", name="uq_v3_doc_ver_num"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("v3_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    parser_engine: Mapped[str] = mapped_column(String(128), nullable=False, default="pending")
    canonical_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    section_coverage_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3SourceSpan(Base):
    __tablename__ = "v3_source_spans"

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(ForeignKey("v3_document_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    block_id: Mapped[str] = mapped_column(String(96), nullable=False)
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    exact_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_unreadable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class V3ExtractionIssue(Base):
    __tablename__ = "v3_extraction_issues"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(ForeignKey("v3_document_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    block_id: Mapped[str | None] = mapped_column(String(96), nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="WARNING")
    issue_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class V3KnowledgeUnit(Base):
    __tablename__ = "v3_knowledge_units"

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(ForeignKey("v3_document_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    section_id: Mapped[str] = mapped_column(String(96), nullable=False)
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    unit_type: Mapped[str] = mapped_column(String(64), nullable=False)
    concept: Mapped[str] = mapped_column(String(512), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    conditions_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    source_span_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    advisory_clo_proposals: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    estimated_question_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    importance: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)


class V3Chunk(Base):
    __tablename__ = "v3_chunks"
    __table_args__ = (
        CheckConstraint("chunk_level IN ('PARENT', 'CHILD')", name="ck_v3_chunks_level"),
        Index("ix_v3_chunks_scope", "subject_id", "document_version_id", "chunk_level"),
        Index(
            "ix_v3_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(ForeignKey("v3_document_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    parent_chunk_id: Mapped[str | None] = mapped_column(ForeignKey("v3_chunks.id", ondelete="CASCADE"), nullable=True, index=True)
    chunk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    section_id: Mapped[str] = mapped_column(String(96), nullable=False, default="sec-root")
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    block_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    source_span_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    page_numbers: Mapped[list[int]] = mapped_column(JSONB, nullable=False, default=list)
    embedding_profile: Mapped[str] = mapped_column(String(128), nullable=False, default="BAAI/bge-m3:1024")
    embedding: Mapped[Any] = mapped_column(Vector(1024), nullable=True)


# ==============================================================================
# 3. GENERATION PLANS, IMMUTABLE QUESTION VERSIONS & INDEPENDENT EVALUATION
# ==============================================================================


class V3GenerationPlan(Base):
    __tablename__ = "v3_generation_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    document_version_id: Mapped[str] = mapped_column(ForeignKey("v3_document_versions.id"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False)
    solver_backend: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    request_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    solution_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3Question(Base):
    __tablename__ = "v3_questions"
    __table_args__ = (
        CheckConstraint(
            "bank_status IN ('UNLISTED', 'ACTIVE', 'SUSPENDED', 'ARCHIVED', 'LEGACY_REQUIRES_V3_REVALIDATION')",
            name="ck_v3_questions_bank_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    document_version_id: Mapped[str] = mapped_column(ForeignKey("v3_document_versions.id"), nullable=False, index=True)
    author_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False, index=True)
    current_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bank_status: Mapped[str] = mapped_column(String(48), nullable=False, default="UNLISTED")
    share_scope: Mapped[str] = mapped_column(String(32), nullable=False, default="SUBJECT")
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class V3QuestionVersion(Base):
    """Append-only immutable question content version (BR-014, FIX-06).
    Protected by PostgreSQL trigger preventing content mutation or deletion when referenced by exams.
    """

    __tablename__ = "v3_question_versions"
    __table_args__ = (
        UniqueConstraint("question_id", "version_number", name="uq_v3_qv_q_vernum"),
        UniqueConstraint("id", "question_id", name="uq_v3_qv_id_qid"),
        CheckConstraint(
            "question_type IN ('TYPE-01','TYPE-02','TYPE-03','TYPE-04','TYPE-05','TYPE-06','TYPE-07')",
            name="ck_v3_qv_type",
        ),
        CheckConstraint(
            "lifecycle_status IN ('DRAFT','AI_EVALUATING','AI_FAILED','NEEDS_REVISION','AI_VERIFIED','HUMAN_REVIEWING','COMPLETE','REJECTED','ARCHIVED')",
            name="ck_v3_qv_lifecycle",
        ),
        CheckConstraint("language IN ('vi','en')", name="ck_v3_qv_lang"),
        CheckConstraint("predicted_difficulty IN ('EASY','MEDIUM','HARD')", name="ck_v3_qv_diff"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("v3_questions.id", ondelete="RESTRICT"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[str | None] = mapped_column(ForeignKey("v3_question_versions.id"), nullable=True)
    question_type: Mapped[str] = mapped_column(String(16), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="vi")
    lifecycle_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT", index=True)

    stem: Mapped[str] = mapped_column(Text, nullable=False)
    stimulus: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    requested_bloom: Mapped[int] = mapped_column(Integer, nullable=False)
    generated_bloom: Mapped[int] = mapped_column(Integer, nullable=False)
    evaluated_bloom: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_bloom: Mapped[int | None] = mapped_column(Integer, nullable=True)
    knowledge_dimension: Mapped[str] = mapped_column(String(32), nullable=False, default="CONCEPTUAL")

    requested_clo_id: Mapped[str | None] = mapped_column(ForeignKey("v3_clos.id"), nullable=True)
    proposed_clo_id: Mapped[str | None] = mapped_column(ForeignKey("v3_clos.id"), nullable=True)
    evaluated_clo_id: Mapped[str | None] = mapped_column(ForeignKey("v3_clos.id"), nullable=True)
    approved_clo_id: Mapped[str | None] = mapped_column(ForeignKey("v3_clos.id"), nullable=True)

    predicted_difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM")
    empirical_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    score_weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    shuffle_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    origin_type: Mapped[str] = mapped_column(String(32), nullable=False, default="AI_GENERATED")
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    knowledge_unit_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    claimed_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("v3_users.id"), nullable=True)
    latest_evaluation_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3QuestionEvidence(Base):
    __tablename__ = "v3_question_evidence"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_version_id: Mapped[str] = mapped_column(ForeignKey("v3_question_versions.id", ondelete="RESTRICT"), nullable=False, index=True)
    handle: Mapped[str] = mapped_column(String(16), nullable=False)
    source_span_id: Mapped[str] = mapped_column(ForeignKey("v3_source_spans.id", ondelete="RESTRICT"), nullable=False, index=True)
    exact_source_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class V3RubricVersion(Base):
    __tablename__ = "v3_rubric_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rubric_code: Mapped[str] = mapped_column(String(64), nullable=False)
    version_tag: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    weights_json: Mapped[dict[str, float]] = mapped_column(JSONB, nullable=False)
    thresholds_json: Mapped[dict[str, float]] = mapped_column(JSONB, nullable=False)
    rubric_hash: Mapped[str | None] = mapped_column(String(64))
    criteria_count: Mapped[int] = mapped_column(Integer, nullable=False, default=71)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3BlindAttempt(Base):
    __tablename__ = "v3_blind_attempts"

    evaluation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("v3_question_versions.id"), nullable=False)
    job_id: Mapped[str] = mapped_column(ForeignKey("v3_jobs.id"), nullable=False)
    input_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class V3EvaluationBatch(Base):
    __tablename__ = "v3_evaluation_batches"
    __table_args__ = (Index("ix_v3_batch_request", "request_sha256"),)

    evaluation_id: Mapped[str] = mapped_column(
        ForeignKey("v3_blind_attempts.evaluation_id", ondelete="RESTRICT"), primary_key=True)
    batch_index: Mapped[str] = mapped_column(String(48), primary_key=True)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    response_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    response_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class V3EvaluationRun(Base):
    """Immutable AI Evaluation Report bound via composite FK to exact (question_version_id, question_id)."""

    __tablename__ = "v3_evaluation_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["question_version_id", "question_id"],
            ["v3_question_versions.id", "v3_question_versions.question_id"],
            name="fk_v3_eval_qv_composite",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "technical_status IN ('COMPLETED', 'EVALUATION_INCOMPLETE', 'EVALUATION_ERROR')",
            name="ck_v3_eval_tech_status",
        ),
        CheckConstraint(
            "decision IN ('AI_VERIFIED', 'NEEDS_REVISION', 'AI_FAILED', 'EVALUATION_INCOMPLETE', 'EVALUATION_ERROR')",
            name="ck_v3_eval_decision",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    question_version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rubric_version_id: Mapped[str] = mapped_column(ForeignKey("v3_rubric_versions.id"), nullable=False)
    generator_model: Mapped[str] = mapped_column(String(128), nullable=False)
    generator_digest: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    evaluator_model: Mapped[str] = mapped_column(String(128), nullable=False)
    evaluator_digest: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    technical_status: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    weighted_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    hard_gate_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    hard_gate_blockers: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    blind_input_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    blind_result_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    blind_agrees: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    evidence_report_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    raw_telemetry_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3CriterionResult(Base):
    __tablename__ = "v3_criterion_results"
    __table_args__ = (
        CheckConstraint("verdict IN ('PASS','FAIL','UNKNOWN','NOT_APPLICABLE')", name="ck_v3_crit_verdict"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(ForeignKey("v3_evaluation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    criterion_id: Mapped[str] = mapped_column(String(16), nullable=False)
    group_id: Mapped[str] = mapped_column(String(4), nullable=False)
    verdict: Mapped[str] = mapped_column(String(20), nullable=False)
    ordinal_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    dedup_cluster: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_refs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    blocks_hard_gate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


# ==============================================================================
# 4. HUMAN REVIEW, OFFICIAL QUESTION BANK & IMMUTABLE EXAMS
# ==============================================================================


class V3HumanReview(Base):
    __tablename__ = "v3_human_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["question_version_id", "question_id"],
            ["v3_question_versions.id", "v3_question_versions.question_id"],
            name="fk_v3_review_qv_composite",
            ondelete="RESTRICT",
        ),
        CheckConstraint("decision IN ('APPROVE','REJECT','REQUEST_REVISION')", name="ck_v3_review_decision"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    question_version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    evaluation_run_id: Mapped[str] = mapped_column(ForeignKey("v3_evaluation_runs.id", ondelete="RESTRICT"), nullable=False)
    reviewer_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id", ondelete="RESTRICT"), nullable=False)
    reviewer_member_role: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    checklist_json: Mapped[dict[str, bool]] = mapped_column(JSONB, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3BankEntry(Base):
    __tablename__ = "v3_bank_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["approved_version_id", "question_id"],
            ["v3_question_versions.id", "v3_question_versions.question_id"],
            name="fk_v3_bank_qv_composite",
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('ACTIVE','SUSPENDED','ARCHIVED')", name="ck_v3_bank_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("v3_questions.id", ondelete="RESTRICT"), unique=True, nullable=False)
    approved_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluation_run_id: Mapped[str] = mapped_column(ForeignKey("v3_evaluation_runs.id", ondelete="RESTRICT"), nullable=False)
    human_review_id: Mapped[str] = mapped_column(ForeignKey("v3_human_reviews.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE", index=True)
    suspended_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class V3Exam(Base):
    __tablename__ = "v3_exams"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(ForeignKey("v3_subjects.id"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    blueprint_request_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ASSEMBLED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3ExamItem(Base):
    """Immutable exam question snapshot bound via ON DELETE RESTRICT to approved question_version_id (BR-024, BR-025)."""

    __tablename__ = "v3_exam_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["question_version_id", "question_id"],
            ["v3_question_versions.id", "v3_question_versions.question_id"],
            name="fk_v3_exam_item_qv_composite",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("v3_exams.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    question_id: Mapped[str] = mapped_column(String(64), nullable=False)
    question_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    score_weight: Mapped[float] = mapped_column(Float, nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class V3ExamVariant(Base):
    __tablename__ = "v3_exam_variants"
    __table_args__ = (UniqueConstraint("exam_id", "variant_code", name="uq_v3_exam_variant_code"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("v3_exams.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_code: Mapped[str] = mapped_column(String(32), nullable=False)
    variant_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    answer_key_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3ExamExport(Base):
    __tablename__ = "v3_exam_exports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exam_id: Mapped[str] = mapped_column(ForeignKey("v3_exams.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_id: Mapped[str | None] = mapped_column(ForeignKey("v3_exam_variants.id", ondelete="RESTRICT"), nullable=True, index=True)
    variant_code: Mapped[str] = mapped_column(String(32), nullable=False, default="BASE")
    export_format: Mapped[str] = mapped_column(String(32), nullable=False)
    compatibility_status: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    render_version: Mapped[str | None] = mapped_column(String(64), nullable=True, default="v3.1-binary")
    object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    warnings_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# ==============================================================================
# 5. PERSISTENT JOB QUEUE, SSE EVENTS, OUTBOX, DISTRIBUTED GPU LEASE & AUDIT
# ==============================================================================


class V3Job(Base):
    __tablename__ = "v3_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('QUEUED','RUNNING','RETRYING','PARTIALLY_COMPLETED','COMPLETED','FAILED','CANCEL_REQUESTED','CANCELLED','DEAD_LETTER')",
            name="ck_v3_jobs_status",
        ),
        Index("ix_v3_jobs_claim", "status", "next_run_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subject_id: Mapped[str | None] = mapped_column(ForeignKey("v3_subjects.id"), nullable=True, index=True)
    requested_by_user_id: Mapped[str] = mapped_column(ForeignKey("v3_users.id"), nullable=False, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED")
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class V3JobEvent(Base):
    """Persisted monotonic job events backing SSE Last-Event-ID replay (FIX-12)."""

    __tablename__ = "v3_job_events"
    __table_args__ = (Index("ix_v3_job_events_job_seq", "job_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("v3_jobs.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    is_terminal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3OutboxEvent(Base):
    __tablename__ = "v3_outbox_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class V3GpuLease(Base):
    """Cross-process distributed GPU lease in PostgreSQL preventing dual-model VRAM contention."""

    __tablename__ = "v3_gpu_leases"

    resource_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    holder_worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    active_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class V3AuditLog(Base):
    __tablename__ = "v3_audit_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[str | None] = mapped_column(ForeignKey("v3_users.id"), nullable=True, index=True)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subject_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
