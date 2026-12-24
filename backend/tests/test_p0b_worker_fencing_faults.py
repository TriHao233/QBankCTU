"""P0-B Real-PostgreSQL Worker Fencing, Transactional Side-Effect & Fault-Injection Suite (QF-01 .. QF-08).

Executes against a real isolated PostgreSQL database (set via `TEST_DATABASE_URL`, e.g.,
`postgresql+psycopg://qbank:qbank_v3_local_dev@postgres:5432/qbankctu_fault_test`).
Proves:
- QF-01: Split-brain lease reclaim during generation (stale worker writes blocked in same DB tx).
- QF-02: Split-brain lease reclaim during evaluation (stale evaluation run blocked in same DB tx).
- QF-03: Cancel while running (renew_job_lease returns False, business writes abort with JOB_CANCELLED).
- QF-04: Source document revoked mid-flight (writes abort atomically with SOURCE_REVOKED).
- QF-05: Worker crash / OOM lease expiry -> safe reclaim -> max_attempts exhausted -> DEAD_LETTER.
- QF-06: Crash after business DB commit before job COMPLETED -> retry produces ZERO duplicates via DB idempotency keys.
- QF-07: Multi-worker contention (10 threads x 30 jobs) via FOR UPDATE SKIP LOCKED -> 0 double-claims, 0 lost jobs.
- QF-08: LeaseHeartbeatThread detects stolen fence via renew_job_lease() bool -> sets abort_event + SSE event sequence intact.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import time
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

from modules.evaluation.blind_solver import BlindComparisonOutcome, BlindSolverResult
from modules.evaluation.deterministic_validator import CriterionResult
from modules.evaluation.evidence_verifier import EvidenceVerificationReport
from modules.evaluation.scoring_engine import EvaluationReport
from modules.generation.question_types_v3 import ChoiceOption, ResolvedEvidenceRef, SingleBestAnswerQuestion
from v3_platform.models import (
    V3Document,
    V3DocumentVersion,
    V3EvaluationRun,
    V3Job,
    V3JobEvent,
    V3OutboxEvent,
    V3Question,
    V3QuestionVersion,
    V3RubricVersion,
    V3SourceSpan,
    V3Subject,
    V3User,
)
from v3_platform.queue_service import (
    JobExecutionContext,
    LeaseHeartbeatThread,
    StaleFenceError,
    claim_next_job,
    complete_job_fenced,
    emit_job_event,
    enqueue_job,
    renew_job_lease,
    request_job_cancel,
)
from v3_platform.services import (
    text_digest,
    insert_immutable_question_revision,
    persist_evaluation_run,
    persist_new_question_draft,
)

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
pytestmark = pytest.mark.skipif(not TEST_DB_URL, reason="Set TEST_DATABASE_URL to run real-PostgreSQL P0-B fault-injection tests")


@pytest.fixture(scope="module")
def pg_session_factory():
    engine = create_engine(TEST_DB_URL, pool_pre_ping=True, pool_size=15, max_overflow=10)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with SessionLocal() as db:
        # Ensure seed rows exist cleanly for isolated fault tests
        if db.get(V3User, "u_fault_teacher") is None:
            db.add(V3User(id="u_fault_teacher", email="fault_teacher@ctu.edu.vn", full_name="Fault Teacher", role="TEACHER"))
        if db.get(V3Subject, "subj_fault") is None:
            db.add(V3Subject(id="subj_fault", code="CT_FAULT", name="Fault Injection Subject", status="HOAT_DONG"))
        assert db.get(V3RubricVersion, "rubric-qqaf-v1.1.0").is_active
        db.flush()
        db.execute(text("""INSERT INTO v3_subject_memberships
            (id,subject_id,user_id,member_role,is_active,created_at)
            VALUES ('fault-membership','subj_fault','u_fault_teacher','PHU_TRACH',true,now())
            ON CONFLICT DO NOTHING"""))
        db.commit()
    yield SessionLocal
    engine.dispose()


def _seed_doc_version(db, *, tag: str) -> tuple[str, str]:
    doc_id = f"doc_f_{tag}_{uuid4().hex[:6]}"
    dver_id = f"dver_f_{tag}_{uuid4().hex[:6]}"
    span_id = f"span_f_{tag}_{uuid4().hex[:6]}"
    db.add(
        V3Document(
            id=doc_id,
            subject_id="subj_fault",
            owner_user_id="u_fault_teacher",
            title=f"Doc {tag}",
            file_name=f"{tag}.md",
            mime_type="text/markdown",
            current_version_id=dver_id,
            status="ACTIVE",
        )
    )
    db.flush()
    db.add(
        V3DocumentVersion(
            id=dver_id,
            document_id=doc_id,
            subject_id="subj_fault",
            version_number=1,
            sha256_hash=uuid4().hex.ljust(64, "0")[:64],
            object_key=f"documents/00/00/{dver_id}",
            byte_size=128,
            parse_status="READY",
            parser_engine="local_md_parser",
            is_revoked=False,
        )
    )
    db.flush()
    db.add(
        V3SourceSpan(
            id=span_id,
            document_version_id=dver_id,
            subject_id="subj_fault",
            block_id="blk-1",
            heading_path=["Sec 1"],
            exact_text="Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện.",
            content_hash=text_digest("Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện."),
        )
    )
    db.flush()
    return dver_id, span_id


def _sample_question(dver_id: str, span_id: str, *, suffix: str) -> SingleBestAnswerQuestion:
    return SingleBestAnswerQuestion(
        question_id=f"q_f_{suffix}_{uuid4().hex[:6]}",
        version_number=1,
        subject_id="subj_fault",
        document_version_id=dver_id,
        knowledge_unit_ids=["ku-fault-1"],
        language="vi",
        stem=f"[{suffix}] Cơ chế Transactional Outbox đảm bảo thuộc tính nào?",
        options=[
            ChoiceOption(option_id="A", text="Atomicity giữa ghi DB và phát sự kiện", rationale="Đúng"),
            ChoiceOption(option_id="B", text="Nén dữ liệu hình ảnh", rationale="Sai"),
            ChoiceOption(option_id="C", text="Tự động sao chép RAM", rationale="Sai"),
            ChoiceOption(option_id="D", text="Tắt giao dịch ACID", rationale="Sai"),
        ],
        correct_option_id="A",
        explanation="Theo nguồn, Transactional Outbox đảm bảo atomicity.",
        source_evidence_handles=["E1"],
        resolved_evidences=[
            ResolvedEvidenceRef(
                handle="E1",
                document_version_id=dver_id,
                block_id="blk-1",
                chunk_id="chk-1",
                source_span_ids=[span_id],
                exact_source_text="Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện.",
                content_hash=text_digest("Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện."),
            )
        ],
        requested_bloom_level=2,
        generated_bloom_level=2,
        generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
    )


def _sample_eval_report(q: SingleBestAnswerQuestion) -> EvaluationReport:
    return EvaluationReport(
        evaluation_id=f"eval_{q.question_id}",
        question_id=q.question_id,
        version_number=q.version_number,
        generator_model="qwen3.5:4b",
        generator_family="qwen3.5",
        evaluator_model="gemma3:4b",
        evaluator_family="gemma3",
        blind_solver_result=BlindSolverResult(
            question_id=q.question_id,
            version_number=q.version_number,
            evaluator_model="gemma3:4b",
            evaluator_family="gemma3",
            solvability_status="SOLVED",
            solved_response="A",
            reasoning="Agreed.",
        ),
        blind_comparison=BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED"),
        evidence_report=EvidenceVerificationReport(
            verdict="SUPPORTED",
            entailment="SUPPORTED",
            contradiction="NONE_DETECTED",
            sufficiency="SUFFICIENT",
            verifier_method="model_b_semantic_entailment",
            verifier_model="gemma3:4b",
            coverage_ratio=1.0,
            loops_executed=1,
        ),
        criterion_results=[
            CriterionResult(criterion_id="B02", group_id="B", verdict="PASS", ordinal_score=5.0, severity_if_failed="CRITICAL", stage="stage3_evidence")
        ],
        issues=[],
        group_scores={},
        weighted_score=95.0,
        hard_gate_passed=True,
        hard_gate_blockers=[],
        decision="AI_VERIFIED",
    )


def test_qf01_split_brain_lease_reclaim_blocks_stale_worker_generation_writes(pg_session_factory):
    """QF-01: Worker 1 lease expires -> Worker 2 reclaims -> Worker 1 late DRAFT/event/complete MUST ALL FAIL."""
    with pg_session_factory() as db:
        dver_id, span_id = _seed_doc_version(db, tag="qf01")
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"tag": "qf01"})
        job_id = job.id
        db.commit()

    # Worker 1 claims (token=1)
    with pg_session_factory() as db:
        j1, tok1 = claim_next_job(db, worker_id="worker-1", lease_seconds=60)
        assert j1.id == job_id and tok1 == 1
        # Simulate Worker 1 freeze -> expire lease in DB
        db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": job_id})
        db.commit()

    ctx1 = JobExecutionContext(job_id=job_id, fencing_token=tok1, worker_id="worker-1", subject_id="subj_fault")

    # Worker 2 reclaims (token=2)
    with pg_session_factory() as db:
        j2, tok2 = claim_next_job(db, worker_id="worker-2", lease_seconds=60)
        assert j2.id == job_id and tok2 == 2
        db.commit()

    ctx2 = JobExecutionContext(job_id=job_id, fencing_token=tok2, worker_id="worker-2", subject_id="subj_fault")

    # Stale Worker 1 wakes up and attempts business write + event + complete -> ALL REJECTED!
    q_stale = _sample_question(dver_id, span_id, suffix="qf01_stale")
    with pg_session_factory() as db:
        with pytest.raises(StaleFenceError):
            persist_new_question_draft(db, question=q_stale, author_user_id="u_fault_teacher", job_ctx=ctx1, idempotency_key=f"qf01:{job_id}:s1")
        db.rollback()

    with pg_session_factory() as db:
        with pytest.raises(StaleFenceError):
            emit_job_event(db, job_id=job_id, event_type="job.progress", stage="STALE_POLLUTION", progress_pct=50, ctx=ctx1)
        db.rollback()

    with pg_session_factory() as db:
        assert complete_job_fenced(db, worker_id="worker-1", job_id=job_id, fencing_token=tok1, result={"stale": True}) is False
        db.rollback()

    # Live Worker 2 succeeds cleanly
    q_live = _sample_question(dver_id, span_id, suffix="qf01_live")
    with pg_session_factory() as db:
        q_row, _ = persist_new_question_draft(db, question=q_live, author_user_id="u_fault_teacher", job_ctx=ctx2, idempotency_key=f"qf01:{job_id}:s1")
        assert complete_job_fenced(db, worker_id="worker-2", job_id=job_id, fencing_token=tok2, result={"question_id": q_row.id}) is True
        db.commit()

    # Verify ZERO stale questions and ZERO stale events persisted
    with pg_session_factory() as db:
        assert db.get(V3Question, q_stale.question_id) is None
        assert db.get(V3Question, q_live.question_id) is not None
        stale_evs = db.execute(select(V3JobEvent).where(V3JobEvent.job_id == job_id, V3JobEvent.stage == "STALE_POLLUTION")).scalars().all()
        assert len(stale_evs) == 0


def test_qf02_split_brain_lease_reclaim_blocks_stale_evaluation_writes(pg_session_factory):
    """QF-02: Stale Worker 1 cannot persist V3EvaluationRun or alter lifecycle_status after Worker 2 reclaims."""
    with pg_session_factory() as db:
        dver_id, span_id = _seed_doc_version(db, tag="qf02")
        q_obj = _sample_question(dver_id, span_id, suffix="qf02")
        q_row, qv_row = persist_new_question_draft(db, question=q_obj, author_user_id="u_fault_teacher")
        job = enqueue_job(db, job_type="QUESTION_EVALUATE", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"question_id": q_row.id})
        job_id, qid, qvid = job.id, q_row.id, qv_row.id
        db.commit()

    with pg_session_factory() as db:
        _, tok1 = claim_next_job(db, worker_id="eval-w1", lease_seconds=60)
        db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": job_id})
        db.commit()

    with pg_session_factory() as db:
        _, tok2 = claim_next_job(db, worker_id="eval-w2", lease_seconds=60)
        db.commit()

    ctx1 = JobExecutionContext(job_id=job_id, fencing_token=tok1, worker_id="eval-w1", subject_id="subj_fault")
    ctx2 = JobExecutionContext(job_id=job_id, fencing_token=tok2, worker_id="eval-w2", subject_id="subj_fault")
    rep = _sample_eval_report(q_obj)

    with pg_session_factory() as db:
        with pytest.raises(StaleFenceError):
            persist_evaluation_run(db, question_id=qid, question_version_id=qvid, report=rep, job_ctx=ctx1, idempotency_key=f"qf02:{job_id}")
        db.rollback()

    with pg_session_factory() as db:
        ev = persist_evaluation_run(db, question_id=qid, question_version_id=qvid, report=rep, job_ctx=ctx2, idempotency_key=f"qf02:{job_id}")
        assert ev.decision == "EVALUATION_ERROR" and ev.weighted_score is None and not ev.hard_gate_passed
        assert complete_job_fenced(db, worker_id="eval-w2", job_id=job_id, fencing_token=tok2, result={"eval_id": ev.id}) is True
        db.commit()

    with pg_session_factory() as db:
        cnt = db.execute(select(func.count()).select_from(V3EvaluationRun).where(V3EvaluationRun.question_version_id == qvid)).scalar_one()
        assert cnt == 1


def test_qf03_cancel_while_running_blocks_late_commits_and_heartbeat(pg_session_factory):
    """QF-03: Cancelling a RUNNING job rejects lease renewal and aborts business writes cleanly."""
    with pg_session_factory() as db:
        dver_id, span_id = _seed_doc_version(db, tag="qf03")
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"tag": "qf03"})
        job_id = job.id
        db.commit()

    with pg_session_factory() as db:
        _, tok1 = claim_next_job(db, worker_id="cancel-w1", lease_seconds=60)
        db.commit()

    # User requests cancellation while worker is running
    with pg_session_factory() as db:
        upd = request_job_cancel(db, job_id=job_id)
        assert upd is not None and upd.status == "CANCEL_REQUESTED"
        db.commit()

    # Lease renewal MUST return False
    with pg_session_factory() as db:
        assert renew_job_lease(db, job_id=job_id, fencing_token=tok1, worker_id="cancel-w1") is False

    # Late business write MUST raise StaleFenceError(reason="JOB_CANCELLED")
    ctx1 = JobExecutionContext(job_id=job_id, fencing_token=tok1, worker_id="cancel-w1", subject_id="subj_fault")
    q_late = _sample_question(dver_id, span_id, suffix="qf03_late")
    with pg_session_factory() as db:
        with pytest.raises(StaleFenceError) as exc_info:
            persist_new_question_draft(db, question=q_late, author_user_id="u_fault_teacher", job_ctx=ctx1)
        assert exc_info.value.reason == "JOB_CANCELLED"
        db.rollback()

    # Worker finalizes cleanly to CANCELLED
    with pg_session_factory() as db:
        assert complete_job_fenced(db, worker_id="cancel-w1", job_id=job_id, fencing_token=tok1, result={"cancelled": True}, final_status="CANCELLED") is True
        db.commit()

    with pg_session_factory() as db:
        assert db.get(V3Question, q_late.question_id) is None
        assert db.get(V3Job, job_id).status == "CANCELLED"


def test_qf04_source_document_revoked_mid_flight_aborts_atomically(pg_session_factory):
    """QF-04: Revoking source document_version while job runs causes atomic abort with SOURCE_REVOKED."""
    with pg_session_factory() as db:
        dver_id, span_id = _seed_doc_version(db, tag="qf04")
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"tag": "qf04"})
        job_id = job.id
        db.commit()

    with pg_session_factory() as db:
        _, tok1 = claim_next_job(db, worker_id="rev-w1", lease_seconds=60)
        db.commit()

    # Lecturer revokes document version mid-flight
    with pg_session_factory() as db:
        dv = db.get(V3DocumentVersion, dver_id)
        dv.is_revoked = True
        dv.revoked_reason = "Outdated syllabus"
        db.commit()

    ctx1 = JobExecutionContext(job_id=job_id, fencing_token=tok1, worker_id="rev-w1", subject_id="subj_fault")
    q_rev = _sample_question(dver_id, span_id, suffix="qf04_rev")
    with pg_session_factory() as db:
        with pytest.raises(StaleFenceError) as exc_info:
            persist_new_question_draft(db, question=q_rev, author_user_id="u_fault_teacher", job_ctx=ctx1)
        assert exc_info.value.reason == "SOURCE_REVOKED"
        db.rollback()

    with pg_session_factory() as db:
        assert db.get(V3Question, q_rev.question_id) is None


def test_qf05_worker_crash_reclaim_and_dead_letter_after_max_attempts(pg_session_factory):
    """QF-05: Crashed worker's expired lease is reclaimed until max_attempts, then cleanly moved to DEAD_LETTER."""
    with pg_session_factory() as db:
        job = enqueue_job(
            db,
            job_type="QUESTION_GENERATE",
            requested_by_user_id="u_fault_teacher",
            subject_id="subj_fault",
            payload={"tag": "qf05"},
            max_attempts=2,
        )
        job_id = job.id
        db.commit()

    # Attempt 1 -> crash (lease expires)
    with pg_session_factory() as db:
        j1, tok1 = claim_next_job(db, worker_id="crash-w1", lease_seconds=60)
        assert j1.id == job_id and j1.attempt_count == 1 and tok1 == 1
        db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": job_id})
        db.commit()

    # Attempt 2 -> reclaimed cleanly -> crash again (lease expires)
    with pg_session_factory() as db:
        j2, tok2 = claim_next_job(db, worker_id="crash-w2", lease_seconds=60)
        assert j2.id == job_id and j2.attempt_count == 2 and tok2 == 2
        db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": job_id})
        db.commit()

    # Attempt 3 MUST NOT reclaim -> reap moves it cleanly to DEAD_LETTER with terminal event + outbox!
    with pg_session_factory() as db:
        claimed_again = claim_next_job(db, worker_id="crash-w3", lease_seconds=60)
        assert claimed_again is None or claimed_again[0].id != job_id
        db.commit()

    with pg_session_factory() as db:
        final_j = db.get(V3Job, job_id)
        assert final_j.status == "DEAD_LETTER"
        assert final_j.attempt_count == 2
        dl_ev = db.execute(select(V3JobEvent).where(V3JobEvent.job_id == job_id, V3JobEvent.stage == "DEAD_LETTER", V3JobEvent.is_terminal.is_(True))).scalar_one_or_none()
        assert dl_ev is not None
        outbox = db.execute(select(V3OutboxEvent).where(V3OutboxEvent.aggregate_id == job_id, V3OutboxEvent.event_type == "job.dead_letter")).scalar_one_or_none()
        assert outbox is not None


def test_qf06_crash_after_business_commit_replays_idempotently_zero_duplicates(pg_session_factory):
    """QF-06: Crash after DB commit before COMPLETED -> Worker 2 retry replays exact idempotency keys with 0 duplicates."""
    with pg_session_factory() as db:
        dver_id, span_id = _seed_doc_version(db, tag="qf06")
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"tag": "qf06"})
        job_id = job.id
        db.commit()

    q_idem = f"gen:qf06:{job_id}:slot:1"
    rev_idem = f"ref:qf06:{job_id}:r1"
    eval_idem = f"eval:qf06:{job_id}:r0"

    # Worker 1 commits DRAFT + revision + evaluation run, then CRASHES before complete_job_fenced!
    with pg_session_factory() as db:
        _, tok1 = claim_next_job(db, worker_id="idem-w1", lease_seconds=60)
        db.commit()
    ctx1 = JobExecutionContext(job_id=job_id, fencing_token=tok1, worker_id="idem-w1", subject_id="subj_fault")
    q_obj = _sample_question(dver_id, span_id, suffix="qf06_a")
    with pg_session_factory() as db:
        q1, qv1 = persist_new_question_draft(db, question=q_obj, author_user_id="u_fault_teacher", job_ctx=ctx1, idempotency_key=q_idem)
        ev1 = persist_evaluation_run(db, question_id=q1.id, question_version_id=qv1.id, report=_sample_eval_report(q_obj), job_ctx=ctx1, idempotency_key=eval_idem)
        q_rev_obj = q_obj.model_copy(update={"stem": q_obj.stem + " (refined)"})
        _, qv2 = insert_immutable_question_revision(db, question_id=q1.id, updated_question=q_rev_obj, actor_user_id="u_fault_teacher", origin_type="REFINED", job_ctx=ctx1, idempotency_key=rev_idem)
        db.commit()  # The crash happens AFTER committing the effects, before completion.
        # Expire the lease in a separate transaction.
        db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": job_id})
        db.commit()

    # Worker 2 reclaims and replays the exact same idempotency keys
    with pg_session_factory() as db:
        _, tok2 = claim_next_job(db, worker_id="idem-w2", lease_seconds=60)
        db.commit()
    ctx2 = JobExecutionContext(job_id=job_id, fencing_token=tok2, worker_id="idem-w2", subject_id="subj_fault")
    q_obj_retry = _sample_question(dver_id, span_id, suffix="qf06_retry_diff_id")
    with pg_session_factory() as db:
        q1_again, qv1_again = persist_new_question_draft(db, question=q_obj_retry, author_user_id="u_fault_teacher", job_ctx=ctx2, idempotency_key=q_idem)
        ev1_again = persist_evaluation_run(db, question_id=q1_again.id, question_version_id=qv1_again.id, report=_sample_eval_report(q_obj), job_ctx=ctx2, idempotency_key=eval_idem)
        _, qv2_again = insert_immutable_question_revision(db, question_id=q1_again.id, updated_question=q_rev_obj, actor_user_id="u_fault_teacher", origin_type="REFINED", job_ctx=ctx2, idempotency_key=rev_idem)
        assert complete_job_fenced(db, worker_id="idem-w2", job_id=job_id, fencing_token=tok2, result={"idempotent": True}) is True
        db.commit()

    assert q1_again.id == q1.id
    assert qv1_again.id == qv1.id
    assert ev1_again.id == ev1.id
    assert qv2_again.id == qv2.id
    with pg_session_factory() as db:
        assert db.execute(select(func.count()).select_from(V3Question).where(V3Question.idempotency_key == q_idem)).scalar_one() == 1
        assert db.execute(select(func.count()).select_from(V3EvaluationRun).where(V3EvaluationRun.idempotency_key == eval_idem)).scalar_one() == 1
        assert db.execute(select(func.count()).select_from(V3QuestionVersion).where(V3QuestionVersion.question_id == q1.id)).scalar_one() == 2


def test_qf07_multi_worker_skip_locked_contention_zero_double_claims(pg_session_factory):
    """QF-07: 10 concurrent worker threads claiming 30 queued jobs -> every job claimed strictly once, 0 deadlocks."""
    # Clear any stray queued jobs in isolated fault DB first
    with pg_session_factory() as db:
        db.execute(text("UPDATE v3_jobs SET status = 'CANCELLED' WHERE status IN ('QUEUED', 'RETRYING')"))
        seeded_ids = []
        for i in range(30):
            j = enqueue_job(db, job_type="QUESTION_EVALUATE", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"batch": "qf07", "idx": i})
            seeded_ids.append(j.id)
        db.commit()

    def _worker_loop(w_num: int) -> list[str]:
        claimed_ids: list[str] = []
        wid = f"pool-worker-{w_num}"
        while True:
            with pg_session_factory() as db:
                res = claim_next_job(db, worker_id=wid, lease_seconds=60)
                if res is None:
                    break
                j, tok = res
                complete_job_fenced(db, worker_id=wid, job_id=j.id, fencing_token=tok, result={"worker": wid})
                db.commit()
                claimed_ids.append(j.id)
        return claimed_ids

    with ThreadPoolExecutor(max_workers=10) as pool:
        per_worker = list(pool.map(_worker_loop, range(10)))

    all_claimed = [jid for sub in per_worker for jid in sub]
    assert len(all_claimed) == 30
    assert len(set(all_claimed)) == 30  # ZERO double-claims!
    assert set(all_claimed) == set(seeded_ids)


def test_qf08_heartbeat_thread_detects_stolen_fence_and_sse_replay_order(pg_session_factory):
    """QF-08: LeaseHeartbeatThread renews active lease, aborts immediately on stolen fence, and SSE sequence replays monotonically."""
    with pg_session_factory() as db:
        job = enqueue_job(db, job_type="DOCUMENT_PROCESS", requested_by_user_id="u_fault_teacher", subject_id="subj_fault", payload={"tag": "qf08"})
        job_id = job.id
        db.commit()

    with pg_session_factory() as db:
        _, tok1 = claim_next_job(db, worker_id="hb-w1", lease_seconds=60)
        db.commit()

    ctx1 = JobExecutionContext(job_id=job_id, fencing_token=tok1, worker_id="hb-w1", subject_id="subj_fault")
    hb = LeaseHeartbeatThread(job_ctx=ctx1, session_factory=pg_session_factory, lease_seconds=60, interval_seconds=0.12)
    hb.start()
    try:
        # Allow >= 1 successful renewal
        deadline = time.monotonic() + 2.0
        while hb.renewal_count < 1 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert hb.renewal_count >= 1
        assert not ctx1.abort_event.is_set()

        # Emit 2 progress events cleanly while owning fence
        with pg_session_factory() as db:
            ev1 = emit_job_event(db, job_id=job_id, event_type="job.progress", stage="S1", progress_pct=25, ctx=ctx1)
            ev2 = emit_job_event(db, job_id=job_id, event_type="job.progress", stage="S2", progress_pct=50, ctx=ctx1)
            db.commit()

        # Simulate lease expiry + steal by Worker 2 (token=2)
        with pg_session_factory() as db:
            db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": job_id})
            db.commit()
        with pg_session_factory() as db:
            _, tok2 = claim_next_job(db, worker_id="hb-w2", lease_seconds=60)
            assert tok2 == 2
            db.commit()

        # Wait for Worker 1's LeaseHeartbeatThread to detect renew_job_lease()==False and abort!
        deadline = time.monotonic() + 2.0
        while not ctx1.abort_event.is_set() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert hb.fence_lost is True
        assert ctx1.abort_event.is_set()
        with pytest.raises(StaleFenceError):
            ctx1.check_aborted()

        # Worker 2 completes job and emits terminal event
        with pg_session_factory() as db:
            assert complete_job_fenced(db, worker_id="hb-w2", job_id=job_id, fencing_token=tok2, result={"recovered": True}) is True
            db.commit()

        # Verify SSE Last-Event-ID replay from ev1.id strictly returns monotonic subsequent events ending in terminal!
        with pg_session_factory() as db:
            replayed = db.execute(
                select(V3JobEvent)
                .where(V3JobEvent.job_id == job_id, V3JobEvent.id > ev1.id)
                .order_by(V3JobEvent.id.asc())
            ).scalars().all()
            ids = [e.id for e in replayed]
            assert ids == sorted(ids) and len(ids) == len(set(ids))
            assert ev2.id in ids
            assert replayed[-1].is_terminal is True
            assert replayed[-1].stage == "COMPLETED"
    finally:
        hb.stop()

def test_expired_without_reclaim_denies_all_effects(pg_session_factory):
    from v3_platform.queue_service import assert_fenced_job_ownership, fail_job_fenced
    with pg_session_factory() as db:
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher",
                          subject_id="subj_fault", payload={}, max_attempts=1)
        claimed, token = claim_next_job(db, worker_id="expiry-test")
        assert claimed.id == job.id
        db.commit()
        before = db.scalar(select(func.count()).select_from(V3JobEvent).where(V3JobEvent.job_id == job.id))
        db.execute(text("UPDATE v3_jobs SET lease_expires_at=clock_timestamp() WHERE id=:id"), {"id": job.id})
        db.commit()
        args = dict(job_id=job.id, worker_id="expiry-test", fencing_token=token)
        assert not renew_job_lease(db, **args)
        assert not complete_job_fenced(db, result={"late": True}, **args)
        assert fail_job_fenced(db, error_message="late", **args) == "STALE_FENCE_REJECTED"
        with pytest.raises(StaleFenceError, match="LEASE_EXPIRED"):
            assert_fenced_job_ownership(db, JobExecutionContext(**args))
        db.rollback()
        assert db.scalar(select(func.count()).select_from(V3JobEvent).where(V3JobEvent.job_id == job.id)) == before
        assert claim_next_job(db, worker_id="reaper") is None
        db.commit()

def test_expiry_after_flush_rolls_back_uncommitted_event(pg_session_factory):
    with pg_session_factory() as db:
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher",
                          subject_id="subj_fault", payload={}, max_attempts=1)
        claimed, token = claim_next_job(db, worker_id="expiry-flush")
        job_id = claimed.id
        assert job_id == job.id
        db.commit()
        ctx = JobExecutionContext(job_id=job_id, worker_id="expiry-flush", fencing_token=token)
        emit_job_event(db, job_id=job_id, event_type="job.progress", stage="NEVER_VISIBLE", progress_pct=62, ctx=ctx)
        db.flush()
        db.execute(text("UPDATE v3_jobs SET lease_expires_at=clock_timestamp() WHERE id=:id"), {"id": job_id})
        with pytest.raises(StaleFenceError, match="LEASE_LOST_BEFORE_COMMIT"):
            db.commit()
        db.rollback()
        assert not db.scalar(select(V3JobEvent.id).where(
            V3JobEvent.job_id == job_id, V3JobEvent.stage == "NEVER_VISIBLE"))
        assert complete_job_fenced(db, job_id=job_id, worker_id="expiry-flush", fencing_token=token, result={})
        db.commit()

def test_db_gate_claim_concurrency_review_and_revocation(pg_session_factory):
    """AUTOMATED_WORKFLOW_TEST only. Controlled verdicts exercise database and server checks."""
    import concurrent.futures
    from fastapi import HTTPException
    from modules.evaluation.blind_solver import build_blind_solver_input
    from modules.evaluation.deterministic_validator import run_deterministic_validation
    from modules.evaluation.evidence_verifier import ClaimVerificationDetail, decompose_question_claims
    from modules.evaluation.qqaf_catalog import QQAF_CRITERIA
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.model_init import SELECTED
    from v3_platform.models import V3BlindAttempt, V3CriterionResult, V3HumanReview
    from v3_platform.services import (
        MANDATORY_CHECKLIST_KEYS, claim_question_for_review, comparison_stems, hydrate_question_v3,
        query_official_bank, revoke_document_version, submit_human_review_decision,
    )
    actor = AuthenticatedActor("u_fault_teacher", "test@example.invalid", "Test", "TEACHER",
                               {"subj_fault": "PHU_TRACH"})
    a, b = SELECTED["qwen3.5:4b"][1], SELECTED["gemma3:4b"][1]
    with pg_session_factory.begin() as db:
        version, sid = _seed_doc_version(db, tag="gate")
        question = _sample_question(version, sid, suffix="controlled")
        question.stem = "Đánh dấu một thuộc tính phù hợp với nội dung học liệu về giao dịch."
        row, qv = persist_new_question_draft(db, question=question, author_user_id=actor.user_id,
                                             model_name="qwen3.5:4b", model_digest=a)
        qid, vid = row.id, qv.id
        job = enqueue_job(db, job_type="QUESTION_EVALUATE", requested_by_user_id=actor.user_id,
                          subject_id="subj_fault", payload={"question_version_id": vid})
        claimed, token = claim_next_job(db, worker_id="gate")
        assert job.id == claimed.id
        ctx = JobExecutionContext(job_id=job.id, worker_id="gate", fencing_token=token)
    for defect in ("duplicate", "unknown", "wrong_quote", "wrong_digest", None):
        with pg_session_factory.begin() as db:
            row, qv = db.get(V3Question, qid), db.get(V3QuestionVersion, vid)
            q = hydrate_question_v3(db, row, qv)
            report = _sample_eval_report(q)
            report.evaluation_id = "eval_" + uuid4().hex
            source = q.resolved_evidences[0].exact_source_text
            report.evidence_report.relevance = "HIGH"
            report.evidence_report.independent_span_ids = [sid]
            report.evidence_report.independent_evidences = [source]
            report.evidence_report.passage_spans = [[sid]]
            report.evidence_report.claim_verdicts = [
                ClaimVerificationDetail(claim_id=c.claim_id, role=c.role, evidence_span_ids=[sid], evidence_indices=[1],
                                        verdict="CONTRADICTED" if c.role == "DISTRACTOR" else "SUPPORTED",
                                        rationale="AUTOMATED_WORKFLOW_TEST", source_quote=source)
                for c in decompose_question_claims(q)
            ]
            records, _ = run_deterministic_validation(q, comparison_pool=comparison_stems(db,row))
            report.criterion_results = records + [
                CriterionResult(criterion_id=c.criterion_id, group_id=c.group_id, ordinal_score=5.0,
                                verdict="PASS", reason="AUTOMATED_WORKFLOW_TEST", evidence_refs=[sid])
                for c in QQAF_CRITERIA if c.criterion_id not in {r.criterion_id for r in records}]
            if defect == "duplicate":
                report.criterion_results.append(records[0])
            if defect == "unknown":
                item = next(r for r in report.criterion_results if r.criterion_id=="B02")
                item.verdict, item.ordinal_score = "UNKNOWN", None
            if defect == "wrong_quote":
                report.evidence_report.claim_verdicts[0].source_quote = "unrelated quote"
            dto = build_blind_solver_input(q, independent_evidences=[source])
            db.add(V3BlindAttempt(evaluation_id=report.evaluation_id, job_id=job.id, version_id=vid,
                                  input_json=dto.model_dump(), result_json=report.blind_solver_result.model_dump()))
        with pg_session_factory.begin() as db:
            run = persist_evaluation_run(db, question_id=qid, question_version_id=vid,
                                         job_ctx=ctx, report=report, generator_digest=a,
                                         evaluator_digest="bad" if defect=="wrong_digest" else b)
            assert db.scalar(select(func.count()).select_from(V3CriterionResult).where(
                V3CriterionResult.evaluation_run_id == run.id)) == 71
            if defect:
                assert run.decision in ("EVALUATION_INCOMPLETE", "EVALUATION_ERROR")
                assert not run.hard_gate_passed and run.weighted_score is None
                assert db.get(V3QuestionVersion,vid).lifecycle_status == "DRAFT"
            else:
                assert run.decision == "AI_VERIFIED", run.hard_gate_blockers
                assert complete_job_fenced(db, job_id=job.id, worker_id="gate", fencing_token=token, result={})

    def claim(_):
        try:
            with pg_session_factory.begin() as db:
                claim_question_for_review(db, actor=actor, question_id=qid, expected_lock_version=1)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(claim, range(2))) == [200,409]
    with pg_session_factory.begin() as db:
        args = dict(actor=actor, question_id=qid, expected_lock_version=2, expected_version_number=1,
                    decision="APPROVE", comment="AUTOMATED_WORKFLOW_TEST")
        with pytest.raises(HTTPException):
            submit_human_review_decision(db, checklist={}, **args)
        submit_human_review_decision(db, checklist=dict.fromkeys(MANDATORY_CHECKLIST_KEYS,True), **args)
    with pg_session_factory.begin() as db:
        assert db.scalar(select(func.count()).select_from(V3HumanReview).where(V3HumanReview.question_id==qid)) == 1
        from sqlalchemy import text
        from sqlalchemy.exc import IntegrityError
        from modules.exams.blueprint_v3 import ExamBlueprintRequest
        from v3_platform.models import V3ExamItem, V3ExamVariant
        from v3_platform.services import assemble_and_persist_exam, current_verification

        assert any(r["question_id"]==qid for r in query_official_bank(db,actor=actor))
        qv = db.get(V3QuestionVersion, vid)
        report_row = db.get(V3EvaluationRun, qv.latest_evaluation_run_id)
        for attr in ("evidence_report_json", "blind_result_json", "raw_telemetry_json"):
            # In-memory corruption only. No update to a persisted report, even inside the test.
            original = getattr(report_row, attr)
            try:
                setattr(report_row, attr, {} if attr != "raw_telemetry_json" else {**original, "criteria": {}})
                assert not current_verification(db, qv, report_row)
            finally:
                setattr(report_row, attr, original)
        request = ExamBlueprintRequest(exam_id="ex_" + uuid4().hex, subject_id="subj_fault",
                                       title="AUTOMATED_WORKFLOW_TEST", total_questions=1)
        result = assemble_and_persist_exam(db, actor=actor, request=request, variant_codes=["101", "102"])
        assert result["snapshot_count"] == 1
        item = db.scalar(select(V3ExamItem).where(V3ExamItem.exam_id == request.exam_id))
        assert item.question_version_id == vid and item.content_sha256 == qv.content_sha256
        snapshot = item.snapshot_json
        assert set(db.scalars(select(V3ExamVariant.variant_code).where(
            V3ExamVariant.exam_id == request.exam_id))) == {"101", "102"}
        assert db.scalar(text("SELECT confdeltype='r' AND convalidated FROM pg_constraint "
                              "WHERE conname='fk_v3_exam_item_qv_composite' "
                              "AND conrelid='v3_exam_items'::regclass AND confrelid='v3_question_versions'::regclass"))
        with pytest.raises(IntegrityError) as forbidden:
            with db.begin_nested():
                db.execute(text("DELETE FROM v3_question_versions WHERE id=:vid"), {"vid": vid})
        assert forbidden.value.orig.sqlstate == "23503"
        revoke_document_version(db,actor=actor,document_version_id=version,reason="AUTOMATED_WORKFLOW_TEST")
    with pg_session_factory.begin() as db:
        assert not any(r["question_id"]==qid for r in query_official_bank(db,actor=actor))
        assert db.scalar(select(V3ExamItem.snapshot_json).where(V3ExamItem.exam_id==request.exam_id)) == snapshot
        with pytest.raises(HTTPException) as blocked:
            assemble_and_persist_exam(db, actor=actor, request=request.model_copy(update={"exam_id":"revoked"}))
        assert blocked.value.status_code == 409

def test_competing_admin_demotion_and_removal_cannot_orphan_subject(pg_session_factory):
    from threading import Barrier

    from fastapi import HTTPException
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.models import V3SubjectMembership
    from v3_platform.router import UpsertSubjectMemberPayload, remove_subject_member, upsert_subject_member

    tag = uuid4().hex[:10]
    teacher_ids = ["t1_" + tag, "t2_" + tag]
    actor = AuthenticatedActor("a_" + tag, tag+"@example.org", "Test", "ADMIN", {})
    with pg_session_factory() as db:
        db.add(V3Subject(id=tag, name="Concurrent assignment", code=tag))
        for uid in [*teacher_ids, actor.user_id]:
            db.add(V3User(id=uid, email=uid+"@example.org", full_name="Test",
                          role="ADMIN" if uid == actor.user_id else "TEACHER"))
        db.flush()
        for uid in teacher_ids:
            db.add(V3SubjectMembership(id="m_"+uid, user_id=uid, subject_id=tag, member_role="PHU_TRACH"))
        db.commit()

    start = Barrier(2)
    def change(uid):
        with pg_session_factory() as db:
            start.wait(timeout=10)
            try:
                if uid == teacher_ids[0]:
                    upsert_subject_member(tag, UpsertSubjectMemberPayload(user_id=uid, member_role="THAM_GIA"), actor, db)
                else:
                    remove_subject_member(tag, uid, actor, db)
                return 200
            except HTTPException as exc:
                db.rollback()
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(change, teacher_ids)) == [200, 409]
    with pg_session_factory() as db:
        assert db.scalar(select(func.count()).select_from(V3SubjectMembership).where(
            V3SubjectMembership.subject_id == tag, V3SubjectMembership.is_active.is_(True),
            V3SubjectMembership.member_role == "PHU_TRACH")) == 1


def test_org_program_plo_and_job_scope_matrix(pg_session_factory):
    from fastapi import HTTPException
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.models import V3OrgUnit, V3PLO, V3Program
    from v3_platform.router import (
        CreateSubjectPayload, create_subject, get_job_status, list_jobs, list_organizations, list_program_plos, list_programs,
    )

    with pg_session_factory() as db:
        for suffix in ("east", "west"):
            db.add(V3OrgUnit(id=suffix, code=suffix, name=suffix))
            db.flush()
            db.add(V3Program(id=suffix, code=suffix, name=suffix, org_unit_id=suffix))
            db.flush()
            db.add(V3PLO(id=suffix, code=suffix, description=suffix, program_id=suffix))
            for idx in (1, 2):
                sid = suffix + str(idx)
                db.add(V3Subject(id=sid, code=sid, name=sid, program_id=suffix, org_unit_id=suffix))
        db.flush()
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher",
                          subject_id="east1", payload={})
        db.flush()
        for role, members, allowed in (
            ("TEACHER", {}, set()), ("TEACHER", {"east1": "THAM_GIA"}, {"east"}),
            ("TEACHER", {"west1": "PHU_TRACH"}, {"west"}),
            ("TEACHER", {"east2": "THAM_GIA", "west2": "PHU_TRACH"}, {"east", "west"}),
            ("ADMIN", {}, {"east", "west"}),
        ):
            actor = AuthenticatedActor("u_fault_teacher", "", "", role, members)
            for catalog in (list_organizations, list_programs):
                ids = {i["id"] for i in catalog(actor, db)["items"]}
                assert ids & {"east", "west"} == allowed
            for unit in ("east", "west"):
                if unit in allowed:
                    assert list_program_plos(unit, actor, db)["items"][0]["program_id"] == unit
                else:
                    with pytest.raises(HTTPException) as denied:
                        list_program_plos(unit, actor, db)
                    assert denied.value.status_code == 403
            sees_job = role == "ADMIN" or "east1" in members
            assert any(j["job_id"] == job.id for j in list_jobs(actor, db)["items"]) is sees_job
            if sees_job:
                assert get_job_status(job.id, actor, db)["job_id"] == job.id
            else:
                with pytest.raises(HTTPException) as denied:
                    get_job_status(job.id, actor, db)
                assert denied.value.status_code == 403
        with pytest.raises(HTTPException) as rejected:
            create_subject(CreateSubjectPayload(code="XX", name="Mismatch", program_id="east", org_unit_id="west"), actor, db)
        assert rejected.value.status_code == 422
        db.rollback()


@pytest.mark.parametrize("mutation", ["disabled", "membership_removed", "role_downgraded"])
def test_active_worker_rechecks_access_in_write_transaction(pg_session_factory, mutation):
    from v3_platform.queue_service import assert_fenced_job_ownership

    with pg_session_factory() as db:
        job = enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher",
                          subject_id="subj_fault", payload={"case": mutation})
        db.flush()
        claimed = db.execute(text(
            "UPDATE v3_jobs SET status='RUNNING',worker_id='scope-check',fencing_token=10,"
            "lease_expires_at=now()+interval '1 minute' WHERE id=:id RETURNING id"), {"id": job.id}).scalar_one()
        ctx = JobExecutionContext(job_id=claimed, fencing_token=10, worker_id="scope-check", subject_id="subj_fault")
        assert_fenced_job_ownership(db, ctx)
        db.execute(text({
            "disabled": "UPDATE v3_users SET is_active=false WHERE id='u_fault_teacher'",
            "membership_removed": "UPDATE v3_subject_memberships SET is_active=false WHERE id='fault-membership'",
            "role_downgraded": "UPDATE v3_users SET role='ADMIN' WHERE id='u_fault_teacher'",
        }[mutation]))
        with pytest.raises(StaleFenceError) as failure:
            assert_fenced_job_ownership(db, ctx)
        assert failure.value.reason == "ACCESS_REVOKED"
        db.rollback()

def test_exam_snapshot_export_and_download_require_current_owner_or_lead(pg_session_factory):
    from fastapi import HTTPException
    from v3_platform.auth import AuthenticatedActor
    from v3_platform.models import V3Exam
    from v3_platform.router import download_exam_export, get_exam_detail, list_exam_exports, list_exams
    from v3_platform.services import export_persisted_exam

    with pg_session_factory() as db:
        key = "access_test_exam"
        subject = "subj_fault"
        owner = "u_fault_teacher"
        db.add(V3Exam(id=key, subject_id=subject, created_by_user_id=owner,
                      title="Access control", blueprint_request_json={}))
        db.flush()
        for uid, role, membership, authorized in [
            (owner, "TEACHER", {subject: "THAM_GIA"}, True),
            ("lead", "TEACHER", {subject: "PHU_TRACH"}, True),
            ("peer", "TEACHER", {subject: "THAM_GIA"}, False),
            (owner, "TEACHER", {}, False),
            ("other", "TEACHER", {"other_subject": "PHU_TRACH"}, False),
            ("admin", "ADMIN", {}, False),
        ]:
            actor = AuthenticatedActor(uid, "", "", role, membership)
            rows = [r for r in list_exams(None, actor, db)["items"] if r["exam_id"] == key]
            assert bool(rows) == (authorized or actor.is_admin)
            if rows:
                assert rows[0]["can_access_content"] == authorized
            if authorized:
                assert get_exam_detail(key, actor, db)["exam_id"] == key
                continue
            for call in [lambda: get_exam_detail(key, actor, db), lambda: list_exam_exports(key, actor, db),
                         lambda: download_exam_export(key, "unknown", actor, db),
                         lambda: export_persisted_exam(db, actor=actor, exam_id=key, export_format="ANSWER_KEY")]:
                with pytest.raises(HTTPException) as exc:
                    call()
                assert exc.value.status_code == 403
        db.rollback()

def test_generation_shortfall_has_matching_persisted_terminal_event(pg_session_factory):
    from v3_platform.worker import _terminal_status

    result = {"requested_count": 7, "allocated_count": 7, "generated_count": 6}
    kind = "QUESTION_GENERATE"
    assert _terminal_status(kind, result, True) == "CANCELLED"
    assert _terminal_status(kind, {**result, "generated_count": 7}, False) == "COMPLETED"
    assert _terminal_status("DOCUMENT_PROCESS", {}, False) == "COMPLETED"
    with pg_session_factory() as db:
        job = enqueue_job(db, job_type=kind, requested_by_user_id="u_fault_teacher",
                          subject_id="subj_fault", payload={"tag": "partial"})
        jid = job.id
        db.commit()
    with pg_session_factory() as db:
        claimed, token = claim_next_job(db, worker_id="worker-1", lease_seconds=60)
        assert claimed.id == jid
        assert complete_job_fenced(db, job_id=jid, worker_id="worker-1", fencing_token=token,
                                   result=result, final_status=_terminal_status(kind, result, False))
        db.commit()
    with pg_session_factory() as db:
        event = db.execute(select(V3JobEvent).where(
            V3JobEvent.job_id == jid, V3JobEvent.is_terminal.is_(True))).scalar_one()
        assert db.get(V3Job, jid).status == event.stage == "PARTIALLY_COMPLETED"
        assert event.payload_json["result"] == result
