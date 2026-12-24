"""QBankCTU V3 Final REST + Persistent SSE Router — Single Authoritative `/api/v3/*` Namespace (FIX-09, FIX-12).

Covers ALL resource groups required by FINAL_DESIGN Section 8:
- auth / me, users, organizations, programs, subjects, clos
- documents (upload -> 202 persistent job, list, download, revoke)
- knowledge (knowledge-map), rag (retrieve)
- generation-plans (CP-SAT), generation-jobs (202 persistent job)
- questions, question-versions (immutable history + revise), evaluations (202 job + report)
- reviews (claim + submit with 7-item checklist, SoD, Admin ban, optimistic lock 409)
- question-bank (strict Root V3 eligibility)
- exams (assemble, list, get, exports)
- jobs (list, status, cancel, persistent SSE `/api/v3/jobs/{job_id}/events` with Last-Event-ID replay + heartbeat!)
- audit-logs, admin/system
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Literal
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.evaluation.qqaf_catalog import RUBRIC_ID, RUBRIC_HASH, get_criterion, rubric_snapshot
from modules.evaluation.ollama_v3_clients import get_ollama_model_digest, get_ollama_running_models
from modules.exams.blueprint_v3 import ExamBlueprintRequest
from modules.generation.blueprint import BlueprintRequest
from modules.generation.question_types_v3 import QuestionV3
from modules.rag.hybrid_v3 import RetrievalScope
from v3_platform.ai_pipeline import _make_embedder, _make_reranker, build_pg_hybrid_retriever
from v3_platform.auth import AuthenticatedActor, get_current_actor, verify_oidc_token
from v3_platform.config import get_v3_settings
from v3_platform.db import check_db_ready, get_db_session, get_session_factory
from v3_platform.models import (
    V3AuditLog,
    V3BankEntry,
    V3CLO,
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
    V3Job,
    V3JobEvent,
    V3KnowledgeUnit,
    V3OrgUnit,
    V3PLO,
    V3Program,
    V3Question,
    V3QuestionVersion,
    V3Subject,
    V3SubjectMembership,
    V3User,
)
from v3_platform.queue_service import enqueue_job, request_job_cancel
from v3_platform.services import (
    assemble_and_persist_exam,
    claim_question_for_review,
    confirm_transcript,
    ocr_review_source,
    create_generation_plan,
    export_persisted_exam,
    require_exam_content,
    hydrate_question_v3,
    insert_immutable_question_revision,
    query_official_bank,
    revoke_document_version,
    submit_human_review_decision,
    upload_document_and_enqueue,
    write_audit,
)
from v3_platform.storage import ContentAddressedStorage

router = APIRouter(tags=["QBankCTU V3 Final"])


# ==============================================================================
# AUTH / IDENTITY / ACADEMIC CATALOG
# ==============================================================================


@router.get("/auth/me")
def get_me(actor: AuthenticatedActor = Depends(get_current_actor), db: Session = Depends(get_db_session)) -> dict[str, Any]:
    profile = db.get(V3User, actor.user_id)
    if profile is None or not profile.is_active:
        raise HTTPException(403, "Inactive user")
    return {
        "user_id": actor.user_id,
        "email": actor.email,
        "full_name": actor.full_name,
        "role": actor.role,
        "subject_memberships": actor.subject_memberships,
        "staff_code": profile.staff_code,
        "created_at": profile.created_at.isoformat(),
    }


@router.get("/users")
def list_users(
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    rows = db.execute(select(V3User).order_by(V3User.email)).scalars().all()
    return {
        "items": [
            {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "staff_code": u.staff_code,
             "is_active": u.is_active, "created_at": u.created_at.isoformat()}
            for u in rows
        ]
    }


def _visible_programs(actor: AuthenticatedActor):
    """Catalog access follows assigned subjects. There is no institutional public directory."""
    return select(V3Subject.program_id).where(
        V3Subject.id.in_(actor.authorized_subject_ids), V3Subject.program_id.is_not(None),
        V3Subject.status == "HOAT_DONG",
    )


@router.get("/organizations")
def list_organizations(
    _actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    stmt = select(V3OrgUnit).order_by(V3OrgUnit.code)
    if not _actor.is_admin:
        direct = select(V3Subject.org_unit_id).where(
            V3Subject.id.in_(_actor.authorized_subject_ids), V3Subject.status == "HOAT_DONG")
        associated = select(V3Program.org_unit_id).where(
            V3Program.id.in_(_visible_programs(_actor)), V3Program.is_active.is_(True))
        stmt = stmt.where(V3OrgUnit.id.in_(direct.union(associated)), V3OrgUnit.is_active.is_(True))
    rows = db.scalars(stmt).all()
    visible = {org.id for org in rows}
    return {"items": [{"id": o.id, "code": o.code, "name": o.name, "unit_type": o.unit_type, "parent_id": o.parent_id if o.parent_id in visible else None, "is_active": o.is_active} for o in rows]}


class CreateOrgUnitPayload(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=255)
    unit_type: str = Field(default="DEPARTMENT")
    parent_id: str | None = None


@router.post("/organizations", status_code=201)
def create_organization(
    payload: CreateOrgUnitPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    if payload.parent_id and not db.get(V3OrgUnit, payload.parent_id):
        raise HTTPException(422, "Unknown parent")
    org = V3OrgUnit(
        id=f"org_{uuid4().hex[:8]}",
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        unit_type=payload.unit_type.strip().upper(),
        parent_id=payload.parent_id,
        is_active=True,
    )
    db.add(org)
    db.flush()
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="org_unit.created", resource_type="org_unit", resource_id=org.id, after_state={"code": org.code, "name": org.name})
    db.commit()
    return {"id": org.id, "code": org.code, "name": org.name, "unit_type": org.unit_type, "is_active": org.is_active}


@router.get("/programs")
def list_programs(
    _actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    stmt = select(V3Program).order_by(V3Program.code)
    if not _actor.is_admin:
        stmt = stmt.where(V3Program.id.in_(_visible_programs(_actor)), V3Program.is_active.is_(True))
    rows = db.scalars(stmt).all()
    return {"items": [{"id": p.id, "code": p.code, "name": p.name, "org_unit_id": p.org_unit_id, "is_active": p.is_active} for p in rows]}


class CreateProgramPayload(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=255)
    org_unit_id: str | None = None


@router.post("/programs", status_code=201)
def create_program(
    payload: CreateProgramPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    if payload.org_unit_id and not db.get(V3OrgUnit, payload.org_unit_id):
        raise HTTPException(422, "Unknown organization")
    prog = V3Program(id=f"prog_{uuid4().hex[:8]}", code=payload.code.strip().upper(), name=payload.name.strip(), org_unit_id=payload.org_unit_id, is_active=True)
    db.add(prog)
    db.flush()
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="program.created", resource_type="program", resource_id=prog.id, after_state={"code": prog.code})
    db.commit()
    return {"id": prog.id, "code": prog.code, "name": prog.name, "org_unit_id": prog.org_unit_id}


@router.get("/programs/{program_id}/plos")
def list_program_plos(
    program_id: str,
    _actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    if not _actor.is_admin and not db.scalar(select(V3Program.id).where(
            V3Program.id == program_id, V3Program.is_active.is_(True),
            V3Program.id.in_(_visible_programs(_actor)))):
        raise HTTPException(403, "Program outside assigned subjects")
    rows = db.execute(select(V3PLO).where(V3PLO.program_id == program_id).order_by(V3PLO.code)).scalars().all()
    return {"items": [{"id": r.id, "program_id": r.program_id, "code": r.code, "description": r.description} for r in rows]}


class CreatePLOPayload(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    description: str = Field(min_length=5)


@router.post("/programs/{program_id}/plos", status_code=201)
def create_program_plo(
    program_id: str,
    payload: CreatePLOPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    if db.get(V3Program, program_id) is None:
        raise HTTPException(status_code=404, detail="Program not found")
    plo = V3PLO(id=f"plo_{uuid4().hex[:8]}", program_id=program_id, code=payload.code.strip().upper(), description=payload.description.strip())
    db.add(plo)
    db.flush()
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="plo.created", resource_type="plo", resource_id=plo.id, after_state={"code": plo.code, "program_id": program_id})
    db.commit()
    return {"id": plo.id, "program_id": plo.program_id, "code": plo.code, "description": plo.description}


@router.get("/subjects")
def list_subjects(
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    stmt = select(V3Subject).order_by(V3Subject.code)
    if not actor.is_admin:
        if not actor.authorized_subject_ids:
            return {"items": []}
        stmt = stmt.where(V3Subject.id.in_(sorted(actor.authorized_subject_ids)))
    rows = db.execute(stmt).scalars().all()
    return {
        "items": [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "status": s.status,
                "member_role": actor.subject_memberships.get(s.id, "ADMIN" if actor.is_admin else None),
            }
            for s in rows
        ]
    }


class CreateSubjectPayload(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=255)
    program_id: str | None = None
    org_unit_id: str | None = None


@router.post("/subjects", status_code=201)
def create_subject(
    payload: CreateSubjectPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    if payload.org_unit_id and not db.get(V3OrgUnit, payload.org_unit_id):
        raise HTTPException(422, "Unknown organization")
    if payload.program_id:
        program = db.get(V3Program, payload.program_id)
        if not program or not program.is_active:
            raise HTTPException(422, "Unknown or inactive program")
        if payload.org_unit_id and program.org_unit_id and program.org_unit_id != payload.org_unit_id:
            raise HTTPException(422, "Organization does not match program")
    sid = f"subj_{uuid4().hex[:8]}"
    s = V3Subject(id=sid, code=payload.code.strip().upper(), name=payload.name.strip(), program_id=payload.program_id, org_unit_id=payload.org_unit_id, status="HOAT_DONG")
    db.add(s)
    db.commit()
    return {"id": s.id, "code": s.code, "name": s.name, "status": s.status}


@router.get("/subjects/{subject_id}/clos")
def list_subject_clos(
    subject_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_subject_access(subject_id, allow_admin_read=True)
    rows = db.execute(select(V3CLO).where(V3CLO.subject_id == subject_id).order_by(V3CLO.code)).scalars().all()
    return {
        "items": [
            {
                "id": c.id,
                "code": c.code,
                "description": c.description,
                "bloom_target_min": c.bloom_target_min,
                "bloom_target_max": c.bloom_target_max,
                "keywords": c.keywords_json,
                "is_official": c.is_official,
            }
            for c in rows
        ]
    }


class UpdateSubjectPayload(BaseModel):
    name: str | None = None
    status: str | None = None  # DE_XUAT | HOAT_DONG | NGUNG_HOAT_DONG | TU_CHOI


@router.patch("/subjects/{subject_id}")
def update_subject(
    subject_id: str,
    payload: UpdateSubjectPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    subj = db.get(V3Subject, subject_id)
    if subj is None:
        raise HTTPException(status_code=404, detail="Subject not found")
    before = {"name": subj.name, "status": subj.status}
    if payload.name:
        subj.name = payload.name.strip()
    if payload.status:
        st = payload.status.strip().upper()
        if st not in {"DE_XUAT", "HOAT_DONG", "NGUNG_HOAT_DONG", "TU_CHOI"}:
            raise HTTPException(status_code=400, detail=f"Invalid subject status: {st}")
        subj.status = st
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="subject.updated", resource_type="subject", resource_id=subj.id, subject_id=subj.id, before_state=before, after_state={"name": subj.name, "status": subj.status})
    db.commit()
    return {"id": subj.id, "code": subj.code, "name": subj.name, "status": subj.status}


class CreateCLOPayload(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    description: str = Field(min_length=5)
    bloom_target_min: int = Field(default=1, ge=1, le=6)
    bloom_target_max: int = Field(default=4, ge=1, le=6)
    keywords: list[str] = Field(default_factory=list)


@router.post("/subjects/{subject_id}/clos", status_code=201)
def create_subject_clo(
    subject_id: str,
    payload: CreateCLOPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    if not actor.is_admin:
        role = actor.require_subject_access(subject_id)
        if role != "PHU_TRACH":
            raise HTTPException(status_code=403, detail="Only Admin or PHU_TRACH subject lead can manage official CLOs")
    if payload.bloom_target_min > payload.bloom_target_max:
        raise HTTPException(status_code=400, detail="bloom_target_min must be <= bloom_target_max")
    clo = V3CLO(
        id=f"clo_{uuid4().hex[:8]}",
        subject_id=subject_id,
        code=payload.code.strip().upper(),
        description=payload.description.strip(),
        bloom_target_min=payload.bloom_target_min,
        bloom_target_max=payload.bloom_target_max,
        keywords_json=list(payload.keywords),
        is_official=True,
    )
    db.add(clo)
    db.flush()
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="clo.created", resource_type="clo", resource_id=clo.id, subject_id=subject_id, after_state={"code": clo.code})
    db.commit()
    return {"id": clo.id, "code": clo.code, "description": clo.description, "bloom_target_min": clo.bloom_target_min, "bloom_target_max": clo.bloom_target_max}


@router.get("/subjects/{subject_id}/members")
def list_subject_members(
    subject_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_subject_access(subject_id, allow_admin_read=True)
    rows = db.execute(
        select(V3SubjectMembership, V3User)
        .join(V3User, V3User.id == V3SubjectMembership.user_id)
        .where(V3SubjectMembership.subject_id == subject_id, V3SubjectMembership.is_active.is_(True))
    ).all()
    return {
        "items": [
            {"membership_id": m.id, "user_id": u.id, "email": u.email, "full_name": u.full_name, "member_role": m.member_role}
            for m, u in rows
        ]
    }


class UpsertSubjectMemberPayload(BaseModel):
    user_id: str
    member_role: str = Field(default="THAM_GIA")  # PHU_TRACH | THAM_GIA


def _lock_subject_for_membership(db: Session, subject_id: str) -> None:
    # Serialize demotions and removals, including writes to two different member rows.
    if db.get(V3Subject, subject_id, with_for_update=True, populate_existing=True) is None:
        raise HTTPException(404, "Subject not found")


def _require_another_lead(db: Session, subject_id: str, user_id: str) -> None:
    other_lead = db.scalar(
        select(V3SubjectMembership.id)
        .join(V3User, V3User.id == V3SubjectMembership.user_id)
        .where(
            V3SubjectMembership.subject_id == subject_id,
            V3SubjectMembership.member_role == "PHU_TRACH",
            V3SubjectMembership.is_active.is_(True),
            V3SubjectMembership.user_id != user_id,
            V3User.role == "TEACHER",
            V3User.is_active.is_(True),
        ).limit(1)
    )
    if other_lead is None:
        raise HTTPException(409, "A subject must retain at least one active PHU_TRACH lead")


@router.post("/subjects/{subject_id}/members", status_code=201)
def upsert_subject_member(
    subject_id: str,
    payload: UpsertSubjectMemberPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    role = payload.member_role.strip().upper()
    if role not in {"PHU_TRACH", "THAM_GIA"}:
        raise HTTPException(status_code=400, detail="member_role must be PHU_TRACH or THAM_GIA")
    _lock_subject_for_membership(db, subject_id)
    target_u = db.get(V3User, payload.user_id)
    if target_u is None or not target_u.is_active or target_u.role != "TEACHER":
        raise HTTPException(status_code=400, detail="Only active TEACHER accounts can hold subject membership")
    existing = db.execute(
        select(V3SubjectMembership).where(
            V3SubjectMembership.subject_id == subject_id,
            V3SubjectMembership.user_id == payload.user_id,
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = V3SubjectMembership(id=f"mem_{uuid4().hex[:8]}", subject_id=subject_id, user_id=payload.user_id, member_role=role, is_active=True)
        db.add(existing)
    else:
        if existing.is_active and existing.member_role == "PHU_TRACH" and role != "PHU_TRACH":
            _require_another_lead(db, subject_id, payload.user_id)
        existing.member_role = role
        existing.is_active = True
    db.flush()
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="subject_member.upserted", resource_type="subject_membership", resource_id=existing.id, subject_id=subject_id, after_state={"user_id": payload.user_id, "member_role": role})
    db.commit()
    return {"membership_id": existing.id, "subject_id": subject_id, "user_id": payload.user_id, "member_role": role}


@router.delete("/subjects/{subject_id}/members/{user_id}")
def remove_subject_member(
    subject_id: str,
    user_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    _lock_subject_for_membership(db, subject_id)
    mem = db.execute(
        select(V3SubjectMembership).where(
            V3SubjectMembership.subject_id == subject_id,
            V3SubjectMembership.user_id == user_id,
            V3SubjectMembership.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if mem is None:
        raise HTTPException(status_code=404, detail="Active subject membership not found")
    if mem.member_role == "PHU_TRACH":
        _require_another_lead(db, subject_id, user_id)
    mem.is_active = False
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="subject_member.removed", resource_type="subject_membership", resource_id=mem.id, subject_id=subject_id, after_state={"user_id": user_id, "is_active": False})
    db.commit()
    return {"removed": True, "subject_id": subject_id, "user_id": user_id}


# ==============================================================================
# DOCUMENTS, KNOWLEDGE MAP & AUTHORIZED HYBRID RAG
# ==============================================================================


@router.post("/documents", status_code=202)
async def upload_document(
    subject_id: str = Form(...),
    title: str | None = Form(default=None),
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    raw_bytes = await file.read(50 * 1024 * 1024 + 1)
    res = upload_document_and_enqueue(
        db,
        actor=actor,
        subject_id=subject_id,
        file_name=file.filename or "upload.txt",
        mime_type=file.content_type or "application/octet-stream",
        raw_bytes=raw_bytes,
        title=title,
        idempotency_key=idempotency_key,
    )
    db.commit()
    return res


@router.get("/documents")
def list_documents(
    subject_id: str | None = Query(default=None),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    if subject_id:
        actor.require_subject_access(subject_id, allow_admin_read=True)
        allowed = [subject_id]
    elif actor.is_admin:
        allowed = None
    else:
        allowed = sorted(actor.authorized_subject_ids)
        if not allowed:
            return {"items": []}

    stmt = select(V3Document, V3DocumentVersion).join(V3DocumentVersion, V3DocumentVersion.id == V3Document.current_version_id)
    if allowed is not None:
        stmt = stmt.where(V3Document.subject_id.in_(allowed))
    rows = db.execute(stmt.order_by(V3Document.created_at.desc())).all()
    return {
        "items": [
            {
                "document_id": d.id,
                "document_version_id": dv.id,
                "subject_id": d.subject_id,
                "title": d.title,
                "file_name": d.file_name,
                "parse_status": dv.parse_status,
                "parser_engine": dv.parser_engine,
                "sha256_hash": dv.sha256_hash,
                "section_coverage_ratio": dv.section_coverage_ratio,
                "is_revoked": dv.is_revoked,
                "created_at": d.created_at.isoformat(),
            }
            for d, dv in rows
        ]
    }


@router.get("/documents/{document_version_id}/download")
def download_document(
    document_version_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> Response:
    dv = db.get(V3DocumentVersion, document_version_id)
    if dv is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    actor.require_subject_access(dv.subject_id, allow_admin_read=True)
    if dv.is_revoked:
        raise HTTPException(409, "Document revoked")
    doc = db.get(V3Document, dv.document_id)
    data = ContentAddressedStorage().get_bytes(dv.object_key, expected_sha256=dv.sha256_hash)
    transcript = dv.version_number > 1 and (dv.canonical_json or {}).get("document_type") == "md"
    fname = f"{dv.id}.md" if transcript else (doc.file_name if doc else f"{document_version_id}.bin")
    return Response(
        content=data,
        media_type="text/markdown" if transcript else (doc.mime_type if doc else "application/octet-stream"),
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname, safe='')}", "X-Content-SHA256": dv.sha256_hash},
    )


@router.get("/documents/{document_version_id}/transcript")
def preview_transcript(document_version_id: str, actor: AuthenticatedActor = Depends(get_current_actor),
                       db: Session = Depends(get_db_session)) -> dict[str, Any]:
    _, source = ocr_review_source(db, actor, document_version_id)
    data = source.canonical_json or {}
    blocks = sorted(data.get("blocks", []), key=lambda b: b["reading_order"])
    meta = data.get("metadata", {})
    return {
        "sha256": source.sha256_hash,
        "pages": meta.get("pages_for_review", []),
        "quarantine_reasons": meta.get("quarantine_reasons", {}),
        "transcript": "\n\n".join(b["content"] for b in blocks),
    }


class TranscriptConfirmation(BaseModel):
    expected_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    transcript: str = Field(min_length=1, max_length=2_000_000)
    reason: str = Field(min_length=5, max_length=500)
    confirmed: Literal[True]


@router.post("/documents/{document_version_id}/transcript", status_code=202)
def verify_transcript(document_version_id: str, payload: TranscriptConfirmation,
                      actor: AuthenticatedActor = Depends(get_current_actor),
                      db: Session = Depends(get_db_session)) -> dict[str, str]:
    result = confirm_transcript(db, actor, document_version_id, payload.expected_sha256, payload.transcript, payload.reason)
    db.commit()
    return result


class RevokePayload(BaseModel):
    reason: str = Field(min_length=5)


@router.post("/documents/{document_version_id}/revoke")
def revoke_document(
    document_version_id: str,
    payload: RevokePayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    res = revoke_document_version(db, actor=actor, document_version_id=document_version_id, reason=payload.reason)
    db.commit()
    return res


@router.get("/knowledge/{document_version_id}")
def get_knowledge_map(
    document_version_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    dv = db.get(V3DocumentVersion, document_version_id)
    if dv is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    actor.require_subject_access(dv.subject_id, allow_admin_read=True)
    kus = db.execute(
        select(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == document_version_id)
    ).scalars().all()
    return {
        "document_version_id": document_version_id,
        "parse_status": dv.parse_status,
        "is_revoked": bool(dv.is_revoked),
        "evidence_eligible": bool(dv.parse_status == "READY" and not dv.is_revoked),
        "section_coverage_ratio": dv.section_coverage_ratio,
        "count": len(kus),
        "knowledge_units": [
            {
                "id": k.id,
                "section_id": k.section_id,
                "heading_path": k.heading_path,
                "knowledge_type": k.unit_type,
                "concept": k.concept,
                "definition": k.statement,
                "atomic_facts": k.conditions_json,
                "source_span_ids": k.source_span_ids,
                "advisory_clo_proposals": k.advisory_clo_proposals,
                "estimated_question_capacity": k.estimated_question_capacity,
                "importance": k.importance,
            }
            for k in kus
        ],
    }


class RetrievePayload(BaseModel):
    subject_id: str
    document_version_ids: list[str] = Field(min_length=1)
    query: str = Field(min_length=2)
    top_k: int = Field(default=5, ge=1, le=20)
    mode: str = "hierarchical_hybrid"


@router.post("/rag/retrieve")
def retrieve_evidence(
    payload: RetrievePayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    from modules.rag.corrective import CorrectiveEvidenceRetriever
    from modules.rag.hybrid_v3 import verify_evidence_references
    from v3_platform.models import V3SourceSpan
    from v3_platform.services import text_digest

    allowed_modes = {
        "dense_only",
        "bm25_only",
        "hybrid_rrf",
        "hybrid_rerank",
        "hierarchical_hybrid",
        "corrective",
        "hierarchical_hybrid_crag",
    }
    if payload.mode not in allowed_modes:
        raise HTTPException(status_code=422, detail=f"Unsupported retrieval mode: {payload.mode}")

    actor.require_subject_access(payload.subject_id, allow_admin_read=True)
    # Verify every requested document_version_id belongs strictly to payload.subject_id, non-revoked, READY (FIX-01 / G03)
    dvs = db.execute(
        select(V3DocumentVersion).where(
            V3DocumentVersion.id.in_(payload.document_version_ids),
            V3DocumentVersion.subject_id == payload.subject_id,
            V3DocumentVersion.is_revoked.is_(False),
        )
    ).scalars().all()
    valid_ids = [d.id for d in dvs]
    if not valid_ids or set(valid_ids) != set(payload.document_version_ids) or any(d.parse_status != "READY" for d in dvs):
        raise HTTPException(status_code=403, detail="No authorized non-revoked document versions in requested scope")

    embedder = _make_embedder()
    reranker = _make_reranker()
    retriever = build_pg_hybrid_retriever(
        db,
        subject_id=payload.subject_id,
        document_version_ids=valid_ids,
        embedder=embedder,
        reranker=reranker,
    )
    db.rollback()  # release the read transaction before CPU model inference

    scope = RetrievalScope(allowed_document_version_ids=valid_ids, subject_id=payload.subject_id)
    if payload.mode in {"corrective", "hierarchical_hybrid_crag"}:
        crag = CorrectiveEvidenceRetriever(retriever, max_loops=2)
        crag_res = crag.retrieve_with_correction(
            payload.query,
            scope=scope,
            top_k=payload.top_k,
        )
        ev_list = crag_res.evidences
        out_payload: dict[str, Any] = {
            "query": payload.query,
            "mode": payload.mode,
            "status": crag_res.status,
            "loops_executed": crag_res.loops_executed,
            "queries_issued": crag_res.queries_issued,
            "coverage_ratio": crag_res.coverage_ratio,
            "missing_terms": crag_res.missing_terms,
            "contradiction_notes": crag_res.contradiction_notes,
            "evidences": [e.model_dump() for e in ev_list],
            "ranked_chunk_ids": crag_res.ranked_chunk_ids,
            "total_context_tokens": crag_res.total_context_tokens,
            "context_budget_tokens": 2400,
            "insufficiency_reasons": crag_res.insufficiency_reasons,
            "diagnostics": crag_res.diagnostics,
        }
    else:
        res = retriever.retrieve(
            payload.query,
            scope=scope,
            top_k=payload.top_k,
            mode=payload.mode,  # type: ignore[arg-type]
        )
        ev_list = res.evidences
        out_payload = res.model_dump()

    # Re-verify source versions and exact DB span provenance after inference (fail-closed)
    if set(db.scalars(select(V3DocumentVersion.id).where(
            V3DocumentVersion.id.in_(valid_ids), V3DocumentVersion.subject_id == payload.subject_id,
            V3DocumentVersion.is_revoked.is_(False), V3DocumentVersion.parse_status == "READY"
    ))) != set(valid_ids):
        raise HTTPException(409, "Source changed during retrieval")

    handles_ok, handle_errors = verify_evidence_references(
        ev_list,
        scope=scope,
        known_chunks=retriever._children,
        known_parents=retriever._parents,
        known_subjects=retriever._chunk_subject,
        revoked_version_ids=retriever._revoked_versions,
        quarantined_version_ids=retriever._quarantined_versions,
    )
    if not handles_ok:
        raise HTTPException(status_code=409, detail=f"Evidence handle verification failed: {handle_errors}")

    all_span_ids = list({
        sid
        for ev in ev_list
        for sid in (list(ev.source_span_ids) + list(ev.parent_source_span_ids))
    })
    verified_spans: dict[str, dict[str, Any]] = {}
    if all_span_ids:
        db_spans = db.execute(
            select(V3SourceSpan).where(
                V3SourceSpan.id.in_(all_span_ids),
                V3SourceSpan.subject_id == payload.subject_id,
                V3SourceSpan.document_version_id.in_(valid_ids),
                V3SourceSpan.is_unreadable.is_(False),
            )
        ).scalars().all()
        for sp in db_spans:
            if sp.content_hash == text_digest(sp.exact_text):
                verified_spans[sp.id] = {
                    "span_id": sp.id,
                    "document_version_id": sp.document_version_id,
                    "block_id": sp.block_id,
                    "page_number": sp.page_number,
                    "heading_path": list(sp.heading_path or []),
                    "content_hash": sp.content_hash,
                    "exact_text": sp.exact_text,
                }
        if len(verified_spans) != len(all_span_ids):
            raise HTTPException(status_code=409, detail="Source span provenance changed or failed hash verification during retrieval")

    out_payload["source_eligibility"] = {
        "verified": True,
        "subject_id": payload.subject_id,
        "authorized_document_version_ids": valid_ids,
        "verified_span_count": len(verified_spans),
        "verified_spans": verified_spans,
    }
    return out_payload


# ==============================================================================
# GENERATION PLANS (CP-SAT) & DURABLE GENERATION JOBS (HTTP 202)
# ==============================================================================


@router.post("/generation-plans", status_code=201)
def create_plan(
    payload: BlueprintRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    res = create_generation_plan(db, actor=actor, req=payload)
    db.commit()
    return res


class EnqueueGenerationPayload(BaseModel):
    plan_id: str
    language: Literal["vi", "en"] = "vi"
    auto_evaluate: bool = True
    enable_refinement: bool = True


@router.post("/generation-jobs", status_code=202)
def enqueue_generation(
    payload: EnqueueGenerationPayload,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_teacher()
    plan = db.get(V3GenerationPlan, payload.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Generation plan not found")
    actor.require_subject_access(plan.subject_id)
    if plan.created_by_user_id != actor.user_id:
        raise HTTPException(403, "Use your own generation plan")
    if plan.status == "INFEASIBLE":
        raise HTTPException(status_code=409, detail="Cannot execute an INFEASIBLE generation plan")

    job = enqueue_job(
        db,
        job_type="QUESTION_GENERATE",
        requested_by_user_id=actor.user_id,
        subject_id=plan.subject_id,
        payload={
            "plan_id": plan.id,
            "subject_id": plan.subject_id,
            "requested_by_user_id": actor.user_id,
            "language": payload.language,
            "auto_evaluate": payload.auto_evaluate,
            "enable_refinement": payload.enable_refinement,
        },
        idempotency_key=idempotency_key,
    )
    db.commit()
    return {
        "job_id": job.id,
        "status": job.status,
        "status_url": f"/api/v3/jobs/{job.id}",
        "events_url": f"/api/v3/jobs/{job.id}/events",
    }


# ==============================================================================
# QUESTIONS, IMMUTABLE VERSIONS, EVALUATIONS & HUMAN REVIEW
# ==============================================================================


@router.get("/rubrics/active")
def active_rubric(actor: AuthenticatedActor = Depends(get_current_actor)) -> dict[str, Any]:
    return {**rubric_snapshot(), "id": RUBRIC_ID, "hash": RUBRIC_HASH}


@router.get("/questions")
def list_questions(
    subject_id: str | None = Query(default=None),
    lifecycle_status: str | None = Query(default=None),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    if subject_id:
        actor.require_subject_access(subject_id, allow_admin_read=True)
        allowed = [subject_id]
    elif actor.is_admin:
        allowed = None
    else:
        allowed = sorted(actor.authorized_subject_ids)
        if not allowed:
            return {"items": []}

    stmt = select(V3Question, V3QuestionVersion).join(V3QuestionVersion, V3QuestionVersion.id == V3Question.current_version_id)
    if allowed is not None:
        stmt = stmt.where(V3Question.subject_id.in_(allowed))
    if not actor.is_admin:
        leads = [sid for sid, role in actor.subject_memberships.items() if role == "PHU_TRACH"]
        stmt = stmt.where((V3Question.share_scope != "PRIVATE") | (V3Question.author_user_id == actor.user_id)
                          | V3Question.subject_id.in_(leads))
    if lifecycle_status:
        stmt = stmt.where(V3QuestionVersion.lifecycle_status == lifecycle_status)
    rows = db.execute(stmt.order_by(V3Question.updated_at.desc())).all()
    items = []
    for q, qv in rows:
        ev = db.get(V3EvaluationRun, qv.latest_evaluation_run_id) if qv.latest_evaluation_run_id else None
        items.append(
            {
                "question_id": q.id,
                "subject_id": q.subject_id,
                "document_version_id": q.document_version_id,
                "author_user_id": q.author_user_id,
                "current_version_id": qv.id,
                "approved_version_id": q.approved_version_id,
                "version_number": qv.version_number,
                "lock_version": q.lock_version,
                "question_type": qv.question_type,
                "language": qv.language,
                "stem": qv.stem,
                "created_at": q.created_at.isoformat(),
                "origin_type": qv.origin_type,
                "updated_at": q.updated_at.isoformat(),
                "share_scope": q.share_scope,
                "clo_id": qv.approved_clo_id or qv.evaluated_clo_id or qv.proposed_clo_id or qv.requested_clo_id,
                "bloom": qv.approved_bloom or qv.evaluated_bloom or qv.generated_bloom,
                "lifecycle_status": qv.lifecycle_status,
                "bank_status": q.bank_status,
                "content_sha256": qv.content_sha256,
                "weighted_score": ev.weighted_score if ev else None,
                "hard_gate_passed": ev.hard_gate_passed if ev else None,
                "evaluation_decision": ev.decision if ev else None,
            }
        )
    return {"count": len(items), "items": items}


@router.get("/questions/{question_id}")
def get_question_detail(
    question_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    q = db.get(V3Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    role = actor.require_subject_access(q.subject_id, allow_admin_read=True)
    if q.share_scope == "PRIVATE" and actor.user_id != q.author_user_id and role not in {"PHU_TRACH", "ADMIN"}:
        raise HTTPException(403, "Private draft")

    versions = db.execute(
        select(V3QuestionVersion).where(V3QuestionVersion.question_id == q.id).order_by(V3QuestionVersion.version_number.asc())
    ).scalars().all()
    evals = db.execute(
        select(V3EvaluationRun).where(V3EvaluationRun.question_id == q.id).order_by(V3EvaluationRun.created_at.desc())
    ).scalars().all()
    reviews = db.execute(
        select(V3HumanReview).where(V3HumanReview.question_id == q.id).order_by(V3HumanReview.created_at.desc())
    ).scalars().all()
    cur_qv = db.get(V3QuestionVersion, q.current_version_id) if q.current_version_id else None
    cur_payload = hydrate_question_v3(db, q, cur_qv).model_dump() if cur_qv else None

    eval_items = []
    for ev in evals:
        crits = db.execute(select(V3CriterionResult).where(V3CriterionResult.evaluation_run_id == ev.id)).scalars().all()
        eval_items.append(
            {
                "evaluation_run_id": ev.id,
                "question_version_id": ev.question_version_id,
                "generator_model": ev.generator_model,
                "evaluator_model": ev.evaluator_model,
                "rubric_version_id": ev.rubric_version_id,
                "rubric_hash": ev.raw_telemetry_json.get("rubric_hash"),
                "technical_status": ev.technical_status,
                "decision": ev.decision,
                "weighted_score": ev.weighted_score,
                "hard_gate_passed": ev.hard_gate_passed,
                "hard_gate_blockers": ev.hard_gate_blockers,
                "blind_agrees": ev.blind_agrees,
                "blind_result": ev.blind_result_json,
                "evidence_report": ev.evidence_report_json,
                "criteria": [
                    {
                        "criterion_id": c.criterion_id,
                        "name": get_criterion(c.criterion_id).criterion_name if ev.rubric_version_id == RUBRIC_ID else None,
                        "validator": (ev.raw_telemetry_json or {}).get("criteria", {}).get(c.criterion_id, {}).get("validator"),
                        "group_id": c.group_id,
                        "verdict": c.verdict,
                        "ordinal_score": c.ordinal_score,
                        "severity": c.severity,
                        "stage": c.stage,
                        "reason": c.reason,
                        "evidence_refs": c.evidence_refs,
                        "remediation": ev.raw_telemetry_json.get("criteria", {}).get(c.criterion_id, {}).get("remediation"),
                        "blocks_hard_gate": c.blocks_hard_gate,
                    }
                    for c in crits
                ],
                "created_at": ev.created_at.isoformat(),
            }
        )

    return {
        "question_id": q.id,
        "subject_id": q.subject_id,
        "document_version_id": q.document_version_id,
        "author_user_id": q.author_user_id,
        "current_version_id": q.current_version_id,
        "approved_version_id": q.approved_version_id,
        "bank_status": q.bank_status,
        "lock_version": q.lock_version,
        "current_payload": cur_payload,
        "versions": [
            {
                "version_id": v.id,
                "version_number": v.version_number,
                "parent_version_id": v.parent_version_id,
                "lifecycle_status": v.lifecycle_status,
                "origin_type": v.origin_type,
                "content_sha256": v.content_sha256,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
        "evaluations": eval_items,
        "reviews": [
            {
                "review_id": r.id,
                "question_version_id": r.question_version_id,
                "evaluation_run_id": r.evaluation_run_id,
                "reviewer_user_id": r.reviewer_user_id,
                "decision": r.decision,
                "checklist": r.checklist_json,
                "comment": r.comment,
                "rejection_reason": r.rejection_reason,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
    }


class EvaluateTriggerPayload(BaseModel):
    enable_refinement: bool = True


@router.post("/questions/{question_id}/evaluations", status_code=202)
def enqueue_evaluation(
    question_id: str,
    payload: EvaluateTriggerPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_teacher()
    q = db.get(V3Question, question_id)
    if q is None or not q.current_version_id:
        raise HTTPException(status_code=404, detail="Question not found")
    role = actor.require_subject_access(q.subject_id)
    if q.author_user_id != actor.user_id and role != "PHU_TRACH":
        raise HTTPException(403, "Only author or lead may revalidate")
    version = db.get(V3QuestionVersion, q.current_version_id, with_for_update=True, populate_existing=True)
    if db.scalar(select(V3Job.id).where(
            V3Job.status.in_(["QUEUED", "RETRYING", "RUNNING", "CANCEL_REQUESTED"]),
            V3Job.payload_json["question_version_id"].astext == q.current_version_id)):
        raise HTTPException(409, "Evaluation already queued")
    if not version or version.lifecycle_status in {"COMPLETE", "HUMAN_REVIEWING", "ARCHIVED"}:
        raise HTTPException(409, "Create a new revision before evaluation")

    job = enqueue_job(
        db,
        job_type="QUESTION_REFINEMENT" if payload.enable_refinement else "QUESTION_EVALUATE",
        requested_by_user_id=actor.user_id,
        subject_id=q.subject_id,
        payload={
            "question_id": q.id,
            "question_version_id": q.current_version_id,
            "enable_refinement": payload.enable_refinement,
        },
    )
    db.commit()
    return {
        "job_id": job.id,
        "status": job.status,
        "status_url": f"/api/v3/jobs/{job.id}",
        "events_url": f"/api/v3/jobs/{job.id}/events",
    }


class ReviseQuestionPayload(BaseModel):
    expected_lock_version: int = Field(ge=1)
    updated_question: QuestionV3


@router.post("/questions/{question_id}/versions", status_code=201)
def create_human_revision_endpoint(
    question_id: str,
    payload: ReviseQuestionPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_teacher()
    q = db.get(V3Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    role = actor.require_subject_access(q.subject_id)
    if q.author_user_id != actor.user_id and role != "PHU_TRACH":
        raise HTTPException(403, "Only the author or subject lead can revise a question")
    q_upd, new_qv = insert_immutable_question_revision(
        db,
        question_id=question_id,
        updated_question=payload.updated_question,
        actor_user_id=actor.user_id,
        origin_type="HUMAN_EDITED",
        expected_lock_version=payload.expected_lock_version,
    )
    db.commit()
    return {
        "question_id": q_upd.id,
        "new_version_id": new_qv.id,
        "version_number": new_qv.version_number,
        "lifecycle_status": new_qv.lifecycle_status,
        "bank_status": q_upd.bank_status,
        "content_sha256": new_qv.content_sha256,
        "lock_version": q_upd.lock_version,
    }


class ShareScopePayload(BaseModel):
    share_scope: str  # PRIVATE | SUBJECT | PROGRAM


@router.patch("/questions/{question_id}/share-scope")
def update_question_share_scope(
    question_id: str,
    payload: ShareScopePayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_teacher()
    scope = payload.share_scope.strip().upper()
    if scope not in {"PRIVATE", "SUBJECT", "PROGRAM"}:
        raise HTTPException(status_code=400, detail="share_scope must be PRIVATE, SUBJECT, or PROGRAM")
    q = db.get(V3Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    role = actor.require_subject_access(q.subject_id)
    if q.author_user_id != actor.user_id and role != "PHU_TRACH":
        raise HTTPException(status_code=403, detail="Only author or PHU_TRACH lead can change question share_scope")
    before = q.share_scope
    q.share_scope = scope
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="question.share_scope_updated", resource_type="question", resource_id=q.id, subject_id=q.subject_id, before_state={"share_scope": before}, after_state={"share_scope": scope})
    db.commit()
    return {"question_id": q.id, "share_scope": q.share_scope}


@router.post("/questions/{question_id}/archive")
def archive_question(
    question_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_teacher()
    q = db.execute(select(V3Question).where(V3Question.id == question_id).with_for_update()).scalar_one_or_none()
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    role = actor.require_subject_access(q.subject_id)
    if q.author_user_id != actor.user_id and role != "PHU_TRACH":
        raise HTTPException(status_code=403, detail="Only author or PHU_TRACH lead can archive question")
    qv = db.get(V3QuestionVersion, q.current_version_id) if q.current_version_id else None
    if qv is not None:
        qv.lifecycle_status = "ARCHIVED"
    q.bank_status = "ARCHIVED"
    q.lock_version += 1
    be = db.execute(select(V3BankEntry).where(V3BankEntry.question_id == q.id)).scalar_one_or_none()
    if be is not None:
        be.status = "ARCHIVED"
        be.suspended_reason = f"Archived by {actor.user_id}"
    write_audit(db, actor_user_id=actor.user_id, actor_role=actor.role, action="question.archived", resource_type="question", resource_id=q.id, subject_id=q.subject_id, after_state={"bank_status": "ARCHIVED"})
    db.commit()
    return {"question_id": q.id, "bank_status": q.bank_status, "lifecycle_status": qv.lifecycle_status if qv else "ARCHIVED"}


class ClaimReviewPayload(BaseModel):
    expected_lock_version: int = Field(ge=1)


@router.post("/reviews/{question_id}/claim")
def claim_review_endpoint(
    question_id: str,
    payload: ClaimReviewPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    res = claim_question_for_review(
        db,
        actor=actor,
        question_id=question_id,
        expected_lock_version=payload.expected_lock_version,
    )
    db.commit()
    return res


class SubmitReviewPayload(BaseModel):
    expected_lock_version: int = Field(ge=1)
    expected_version_number: int = Field(ge=1)
    decision: str  # 'APPROVE' | 'REJECT' | 'REQUEST_REVISION'
    checklist: dict[str, bool] = Field(default_factory=dict)
    comment: str = ""
    rejection_reason: str | None = None


@router.post("/reviews/{question_id}/decision")
def submit_review_endpoint(
    question_id: str,
    payload: SubmitReviewPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    res = submit_human_review_decision(
        db,
        actor=actor,
        question_id=question_id,
        expected_lock_version=payload.expected_lock_version,
        expected_version_number=payload.expected_version_number,
        decision=payload.decision,
        checklist=payload.checklist,
        comment=payload.comment,
        rejection_reason=payload.rejection_reason,
    )
    db.commit()
    return res


# ==============================================================================
# OFFICIAL QUESTION BANK, EXAMS & EXPORTS
# ==============================================================================


@router.get("/question-bank")
def get_official_bank(
    subject_id: str | None = Query(default=None),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    items = query_official_bank(db, actor=actor, subject_id=subject_id)
    return {"count": len(items), "items": items}


class AssembleExamPayload(BaseModel):
    request: ExamBlueprintRequest
    variant_codes: list[str] = Field(default_factory=lambda: ["101", "102"])


@router.post("/exams", status_code=201)
def create_exam(
    payload: AssembleExamPayload,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    res = assemble_and_persist_exam(db, actor=actor, request=payload.request, variant_codes=payload.variant_codes)
    db.commit()
    return res


@router.get("/exams")
def list_exams(
    subject_id: str | None = Query(default=None),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    if subject_id:
        actor.require_subject_access(subject_id, allow_admin_read=True)
        allowed = [subject_id]
    elif actor.is_admin:
        allowed = None
    else:
        allowed = sorted(actor.authorized_subject_ids)
        if not allowed:
            return {"items": []}

    stmt = select(V3Exam).order_by(V3Exam.created_at.desc())
    if allowed is not None:
        leads = [sid for sid in allowed if actor.subject_memberships.get(sid) == "PHU_TRACH"]
        stmt = stmt.where(V3Exam.subject_id.in_(allowed),
                          (V3Exam.created_by_user_id == actor.user_id) | V3Exam.subject_id.in_(leads))
    rows = db.execute(stmt).scalars().all()
    return {
        "items": [
            {
                "exam_id": e.id,
                "can_access_content": not actor.is_admin,
                "variant_codes": list(db.scalars(select(V3ExamVariant.variant_code).where(
                    V3ExamVariant.exam_id == e.id).order_by(V3ExamVariant.variant_code))),
                "subject_id": e.subject_id,
                "title": e.title,
                "total_score": e.total_score,
                "status": e.status,
                "created_at": e.created_at.isoformat(),
            }
            for e in rows
        ]
    }


@router.get("/exams/{exam_id}")
def get_exam_detail(
    exam_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    exam = db.get(V3Exam, exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    require_exam_content(actor, exam)
    items = db.execute(select(V3ExamItem).where(V3ExamItem.exam_id == exam_id).order_by(V3ExamItem.order_index)).scalars().all()
    variants = db.execute(select(V3ExamVariant).where(V3ExamVariant.exam_id == exam_id)).scalars().all()
    return {
        "exam_id": exam.id,
        "subject_id": exam.subject_id,
        "title": exam.title,
        "total_score": exam.total_score,
        "status": exam.status,
        "items": [
            {
                "order_index": it.order_index,
                "question_id": it.question_id,
                "question_version_id": it.question_version_id,
                "content_sha256": it.content_sha256,
                "score_weight": it.score_weight,
                "snapshot": it.snapshot_json,
            }
            for it in items
        ],
        "variants": [v.variant_json for v in variants],
    }


class ExportExamPayload(BaseModel):
    export_format: str = "PDF"
    variant_code: str | None = None
    variant_id: str | None = None


@router.post("/exams/{exam_id}/exports")
def export_exam_endpoint(
    exam_id: str,
    payload: ExportExamPayload,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    res = export_persisted_exam(
        db,
        actor=actor,
        exam_id=exam_id,
        export_format=payload.export_format,
        variant_code=payload.variant_code,
        variant_id=payload.variant_id,
        idempotency_key=idempotency_key,
    )
    db.commit()
    if res.get("status") == "BLOCKED_INCOMPATIBLE":
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "EXPORT_INCOMPATIBLE",
                "status": "BLOCKED_INCOMPATIBLE",
                "export_id": res["export_id"],
                "variant_code": res["variant_code"],
                "format": res["format"],
                "incompatible_items": res["incompatible_items"],
                "warnings": res["warnings"],
            },
        )
    return res


@router.get("/exams/{exam_id}/exports")
def list_exam_exports(
    exam_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    exam = db.get(V3Exam, exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    require_exam_content(actor, exam)
    rows = db.execute(
        select(V3ExamExport).where(V3ExamExport.exam_id == exam_id).order_by(V3ExamExport.created_at.desc())
    ).scalars().all()
    return {
        "items": [
            {
                "export_id": r.id,
                "exam_id": r.exam_id,
                "variant_id": r.variant_id,
                "variant_code": r.variant_code,
                "format": r.export_format,
                "status": r.compatibility_status,
                "filename": r.filename,
                "mime_type": r.mime_type,
                "byte_size": r.byte_size,
                "sha256_hash": r.sha256_hash,
                "warnings": list(r.warnings_json or []),
                "download_url": f"/api/v3/exams/{exam_id}/exports/{r.id}/download" if r.object_key else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/exams/{exam_id}/exports/{export_id}/download")
def download_exam_export(
    exam_id: str,
    export_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> Response:
    exam = db.get(V3Exam, exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    require_exam_content(actor, exam)
    rec = db.execute(
        select(V3ExamExport).where(V3ExamExport.id == export_id, V3ExamExport.exam_id == exam_id)
    ).scalar_one_or_none()
    if rec is None or not rec.object_key:
        raise HTTPException(status_code=404, detail="Export artifact not found or blocked")

    raw_bytes = ContentAddressedStorage().get_bytes(rec.object_key, expected_sha256=rec.sha256_hash)
    safe_fn = (rec.filename or f"{export_id}.bin").replace('"', "").replace("\r", "").replace("\n", "")
    return Response(
        content=raw_bytes,
        media_type=rec.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_fn}"',
            "X-Content-SHA256": rec.sha256_hash or "",
            "X-Exam-Variant": rec.variant_code or "BASE",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ==============================================================================
# PERSISTENT JOBS & REAL SSE STREAMING WITH Last-Event-ID REPLAY (FIX-12)
# ==============================================================================


def _authorize_job(actor: AuthenticatedActor, job: V3Job) -> None:
    if actor.is_admin:
        return
    if job.subject_id is not None:
        actor.require_subject_access(job.subject_id)
    elif actor.user_id != job.requested_by_user_id:
        raise HTTPException(403, "Job outside account scope")


@router.get("/jobs")
def list_jobs(
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    stmt = select(V3Job).order_by(V3Job.created_at.desc()).limit(50)
    if not actor.is_admin:
        allowed = sorted(actor.authorized_subject_ids)
        stmt = stmt.where(V3Job.subject_id.in_(allowed) | (
            V3Job.subject_id.is_(None) & (V3Job.requested_by_user_id == actor.user_id)))
    rows = db.execute(stmt).scalars().all()
    return {
        "items": [
            {
                "job_id": j.id,
                "job_type": j.job_type,
                **({"requested_by_user_id": j.requested_by_user_id,
                    "lease_expires_at": j.lease_expires_at.isoformat() if j.lease_expires_at else None}
                   if actor.is_admin else {}),
                "subject_id": j.subject_id,
                "status": j.status,
                "attempt_count": j.attempt_count,
                "fencing_token": j.fencing_token,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat(),
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            }
            for j in rows
        ]
    }


@router.get("/jobs/{job_id}")
def get_job_status(
    job_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    job = db.get(V3Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    _authorize_job(actor, job)
    event = db.scalar(
        select(V3JobEvent).where(V3JobEvent.job_id == job_id).order_by(V3JobEvent.id.desc()).limit(1)
    )
    return {
        "job_id": job.id,
        "last_event": {
            "event_id": event.id, "job_id": job.id, "event_type": event.event_type, "stage": event.stage,
            "progress_pct": event.progress_pct, "payload": event.payload_json, "is_terminal": event.is_terminal,
        } if event is not None else None,
        "job_type": job.job_type,
        "subject_id": job.subject_id,
        "status": job.status,
        "attempt_count": job.attempt_count,
        "max_attempts": job.max_attempts,
        "fencing_token": job.fencing_token,
        "result": job.result_json,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.post("/jobs/{job_id}/cancel")
def cancel_job_endpoint(
    job_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    job = db.get(V3Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    _authorize_job(actor, job)
    if not actor.is_admin and job.requested_by_user_id != actor.user_id:
        raise HTTPException(status_code=403, detail="Forbidden: only job owner or Admin can cancel")
    upd = request_job_cancel(db, job_id=job_id)
    db.commit()
    return {"job_id": job_id, "status": upd.status if upd else "UNKNOWN"}


@router.get("/jobs/{job_id}/events")
async def stream_job_events(
    job_id: str,
    authorization: str = Header(default=""),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    after_id: int = Query(default=0, ge=0),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> StreamingResponse:
    """Real Persistent SSE endpoint streaming PostgreSQL `v3_job_events` with Last-Event-ID replay & heartbeats (FIX-12)."""
    job = db.get(V3Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    _authorize_job(actor, job)

    cursor_id = after_id
    if last_event_id and last_event_id.isdigit():
        cursor_id = max(cursor_id, int(last_event_id))

    session_factory = get_session_factory()
    token = authorization.removeprefix("Bearer ").strip()
    subject_id = job.subject_id
    db.rollback()  # do not hold the request connection throughout the stream

    async def _gen():
        nonlocal cursor_id
        last_hb = time.monotonic()
        next_check = 0.0
        expires = 0.0
        while True:
            if time.monotonic() >= next_check or time.time() >= expires:
                try:
                    claims = await asyncio.to_thread(verify_oidc_token, token)
                except HTTPException:
                    return
                expires = float(claims["exp"])
                next_check = time.monotonic() + 5.0
            events_batch: list[tuple[int, str, str, int, dict[str, Any], bool]] = []
            with session_factory() as s:
                user = s.get(V3User, actor.user_id)
                if not user or not user.is_active or user.role != actor.role:
                    return
                if subject_id and not actor.is_admin and not s.scalar(select(V3SubjectMembership.id).where(
                        V3SubjectMembership.subject_id == subject_id,
                        V3SubjectMembership.user_id == actor.user_id, V3SubjectMembership.is_active.is_(True))):
                    return
                rows = s.execute(
                    select(V3JobEvent)
                    .where(V3JobEvent.job_id == job_id, V3JobEvent.id > cursor_id)
                    .order_by(V3JobEvent.id.asc())
                    .limit(50)
                ).scalars().all()
                for ev in rows:
                    events_batch.append((ev.id, ev.event_type, ev.stage, ev.progress_pct, ev.payload_json, ev.is_terminal))

            for ev_id, ev_type, stage, pct, pjson, is_term in events_batch:
                cursor_id = ev_id
                data_str = json.dumps(
                    {"event_id": ev_id, "job_id": job_id, "event_type": ev_type, "stage": stage, "progress_pct": pct, "payload": pjson, "is_terminal": is_term},
                    ensure_ascii=False,
                )
                yield f"id: {ev_id}\nevent: {ev_type}\ndata: {data_str}\n\n"
                last_hb = time.monotonic()
                if is_term:
                    return

            if time.monotonic() - last_hb >= 10.0:
                yield f": heartbeat {int(time.time())}\n\n"
                last_hb = time.monotonic()

            await asyncio.sleep(0.6)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


# ==============================================================================
# AUDIT LOGS & ADMIN SYSTEM CAPABILITIES
# ==============================================================================


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    actor.require_admin()
    rows = db.execute(select(V3AuditLog).order_by(V3AuditLog.id.desc()).limit(limit)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "actor_user_id": r.actor_user_id,
                "actor_role": r.actor_role,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "subject_id": r.subject_id,
                "before_state": r.before_state,
                "after_state": r.after_state,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/admin/system")
def get_system_capabilities(
    _actor: AuthenticatedActor = Depends(get_current_actor),
) -> dict[str, Any]:
    cfg = get_v3_settings()
    db_info = check_db_ready()
    return {
        "version": cfg.app_version,
        "api_prefix": cfg.api_prefix,
        "database": db_info,
        "generator_model": cfg.generator_model,
        "generator_digest": get_ollama_model_digest(cfg.generator_model, cfg.ollama_base_url),
        "evaluator_model": cfg.evaluator_model,
        "evaluator_digest": get_ollama_model_digest(cfg.evaluator_model, cfg.ollama_base_url),
        "ollama_running_models": get_ollama_running_models(cfg.ollama_base_url),
        "embedding_model": cfg.embedding_model,
        "reranker_model": cfg.reranker_model,
        "oidc_issuer": cfg.oidc_public_issuer,
        "zero_bypass_enforced": True,
        "in_memory_fallback_enabled": False,
    }
