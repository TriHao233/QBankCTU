"""PostgreSQL Persistent Job Queue (EXP-02 Winner: FOR UPDATE SKIP LOCKED + Monotonic Fencing Tokens),
Persisted SSE Job Events (Last-Event-ID replay), Transactional Outbox, and Cross-Process Distributed GPU Lease.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import threading
from typing import Any
from uuid import uuid4

import structlog
from opentelemetry import propagate
from sqlalchemy import event, func, select, text, update
from sqlalchemy.orm import Session

from v3_platform.models import V3DocumentVersion, V3GpuLease, V3Job, V3JobEvent, V3OutboxEvent

logger = structlog.get_logger("qbankctu.queue")


class StaleFenceError(RuntimeError):
    """Raised whenever a worker loses job ownership (stale fencing token, cancellation, or revoked source)."""

    def __init__(self, job_id: str, fencing_token: int, reason: str = "STALE_FENCE") -> None:
        self.job_id = job_id
        self.fencing_token = fencing_token
        self.reason = reason
        super().__init__(f"Fencing violation on job {job_id} (token={fencing_token}): {reason}")


@dataclass(frozen=True)
class JobExecutionContext:
    """Authoritative fencing context threaded into every worker DB write and event emission (P0-B)."""

    job_id: str
    fencing_token: int
    worker_id: str
    subject_id: str | None = None
    abort_event: threading.Event = field(default_factory=threading.Event)

    def check_aborted(self) -> None:
        if self.abort_event.is_set():
            raise StaleFenceError(self.job_id, self.fencing_token, reason="HEARTBEAT_ABORTED")


def assert_fenced_job_ownership(
    db: Session,
    ctx: JobExecutionContext,
    *,
    require_document_version_id: str | None = None,
) -> V3Job:
    """Lock the owning `v3_jobs` row (`FOR UPDATE`) inside the caller's EXACT business write transaction.

    Guarantees that if the lease was stolen (higher fencing_token / different worker_id), cancelled,
    or if the source document version was revoked, the ENTIRE business transaction aborts atomically
    with zero partial side effects (QF-01, QF-02, QF-03, QF-04).
    """
    ctx.check_aborted()
    job = db.get(V3Job, ctx.job_id, with_for_update=True, populate_existing=True)
    if job is None:
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="JOB_NOT_FOUND")
    if job.status in {"CANCEL_REQUESTED", "CANCELLED"}:
        ctx.abort_event.set()
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="JOB_CANCELLED")
    if job.status != "RUNNING":
        ctx.abort_event.set()
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason=f"JOB_STATUS_{job.status}")
    if job.fencing_token != ctx.fencing_token:
        ctx.abort_event.set()
        raise StaleFenceError(
            ctx.job_id,
            ctx.fencing_token,
            reason=f"STALE_FENCE_EXPECTED_{ctx.fencing_token}_ACTUAL_{job.fencing_token}",
        )
    if job.lease_expires_at is None or job.lease_expires_at <= db.scalar(select(func.clock_timestamp())):
        ctx.abort_event.set()
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="LEASE_EXPIRED")
    if not ctx.worker_id or job.worker_id != ctx.worker_id:
        ctx.abort_event.set()
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason=f"STALE_WORKER_{job.worker_id}")

    if ctx.subject_id and job.subject_id != ctx.subject_id:
        raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="SUBJECT_MISMATCH")
    if job.subject_id:
        authorized = db.scalar(text("""
            SELECT 1 FROM v3_subject_memberships m
            JOIN v3_users u ON u.id=m.user_id
            JOIN v3_subjects s ON s.id=m.subject_id
            WHERE u.id=:uid AND u.is_active AND u.role='TEACHER' AND m.is_active
              AND m.subject_id=:sid AND s.status='HOAT_DONG'
            FOR SHARE OF m,u,s
        """), {"uid": job.requested_by_user_id, "sid": job.subject_id})
        if not authorized:
            raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="ACCESS_REVOKED")
    if require_document_version_id:
        dv = db.execute(
            select(V3DocumentVersion).where(V3DocumentVersion.id == require_document_version_id)
            .with_for_update(read=True).execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if (dv is None or dv.is_revoked or dv.subject_id != job.subject_id
                or job.payload_json.get("document_version_id", dv.id) != dv.id):
            ctx.abort_event.set()
            raise StaleFenceError(ctx.job_id, ctx.fencing_token, reason="SOURCE_REVOKED")

    db.info.setdefault("job_fences", {})[ctx.job_id] = ctx
    return job


@event.listens_for(Session, "before_commit")
def _check_commit_fences(db: Session) -> None:
    fences = db.info.get("job_fences")
    if fences:
        db.flush()
        for ctx in fences.values():
            ctx.check_aborted()
            if not db.scalar(select(V3Job.id).where(
                V3Job.id == ctx.job_id, V3Job.fencing_token == ctx.fencing_token,
                V3Job.worker_id == ctx.worker_id, V3Job.status == "RUNNING",
                V3Job.lease_expires_at > func.clock_timestamp(),
            )):
                raise StaleFenceError(ctx.job_id, ctx.fencing_token, "LEASE_LOST_BEFORE_COMMIT")


@event.listens_for(Session, "after_transaction_end")
def _clear_commit_fences(db: Session, transaction: Any) -> None:
    if transaction.parent is None:
        db.info.pop("job_fences", None)



class LeaseHeartbeatThread:
    """Background lease renewer that checks `renew_job_lease()` boolean return and aborts stale workers."""

    def __init__(
        self,
        *,
        job_ctx: JobExecutionContext,
        session_factory: Any,
        lease_seconds: int = 300,
        interval_seconds: float | None = None,
        on_renewed=None,
    ) -> None:
        self.job_ctx = job_ctx
        self.on_renewed = on_renewed
        self.session_factory = session_factory
        self.lease_seconds = lease_seconds
        self.interval_seconds = interval_seconds if interval_seconds is not None else max(5.0, lease_seconds / 3.0)
        self._stop_event = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name=f"hb-{job_ctx.job_id}",
            daemon=True,
        )
        self.renewal_count = 0
        self.fence_lost = False

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=3.0)

    def _run(self) -> None:
        while not self._stop_event.wait(self.interval_seconds):
            if self.job_ctx.abort_event.is_set():
                return
            try:
                with self.session_factory() as db:
                    ok = renew_job_lease(
                        db,
                        job_id=self.job_ctx.job_id,
                        fencing_token=self.job_ctx.fencing_token,
                        worker_id=self.job_ctx.worker_id,
                        lease_seconds=self.lease_seconds,
                    )
                    db.commit()
                if ok:
                    self.renewal_count += 1
                    if self.on_renewed:
                        self.on_renewed()
                else:
                    self.fence_lost = True
                    self.job_ctx.abort_event.set()
                    logger.warning(
                        "worker_heartbeat_fence_lost",
                        job_id=self.job_ctx.job_id,
                        fencing_token=self.job_ctx.fencing_token,
                        worker_id=self.job_ctx.worker_id,
                    )
                    return
            except Exception as exc:
                logger.warning("worker_heartbeat_db_error", job_id=self.job_ctx.job_id, error=str(exc))


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def enqueue_job(
    db: Session,
    *,
    job_type: str,
    requested_by_user_id: str,
    subject_id: str | None,
    payload: dict[str, Any],
    idempotency_key: str | None = None,
    max_attempts: int = 3,
) -> V3Job:
    """Persist a new job atomically inside the caller's Unit of Work (returns existing on idempotency match)."""
    if idempotency_key:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": idempotency_key})
        existing = db.execute(select(V3Job).where(V3Job.idempotency_key == idempotency_key)).scalar_one_or_none()
        if existing is not None:
            if (existing.requested_by_user_id != requested_by_user_id or existing.subject_id != subject_id
                    or existing.job_type != job_type or existing.payload_json != payload):
                from fastapi import HTTPException
                raise HTTPException(409, "Idempotency key already bound")
            return existing

    job = V3Job(
        id=f"job_{uuid4().hex[:12]}",
        job_type=job_type,
        subject_id=subject_id,
        requested_by_user_id=requested_by_user_id,
        idempotency_key=idempotency_key,
        status="QUEUED",
        payload_json=payload,
        max_attempts=max_attempts,
        next_run_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    emit_job_event(db, job_id=job.id, event_type="job.queued", stage="QUEUED", progress_pct=0,
                   payload={"job_type": job_type, "traceparent": carrier.get("traceparent")})
    db.add(
        V3OutboxEvent(
            aggregate_type="job",
            aggregate_id=job.id,
            event_type="job.queued",
            payload_json={"job_id": job.id, "job_type": job_type, "subject_id": subject_id},
        )
    )
    return job


def emit_job_event(
    db: Session,
    *,
    job_id: str,
    event_type: str,
    stage: str,
    progress_pct: int,
    payload: dict[str, Any] | None = None,
    is_terminal: bool = False,
    ctx: JobExecutionContext | None = None,
) -> V3JobEvent:
    if ctx is not None:
        assert_fenced_job_ownership(db, ctx)
    ev = V3JobEvent(
        job_id=job_id,
        event_type=event_type,
        stage=stage,
        progress_pct=max(0, min(100, int(progress_pct))),
        payload_json=payload or {},
        is_terminal=is_terminal,
    )
    db.add(ev)
    db.flush()
    return ev


def reap_expired_exhausted_jobs(db: Session) -> list[str]:
    """Move expired RUNNING jobs that already exhausted `max_attempts` cleanly to DEAD_LETTER (QF-05)."""
    now = db.scalar(select(func.clock_timestamp()))
    cancelled = db.execute(text("""
        UPDATE v3_jobs SET status='CANCELLED', completed_at=clock_timestamp(), lease_expires_at=NULL
        WHERE status='CANCEL_REQUESTED' AND lease_expires_at <= clock_timestamp() RETURNING id
    """)).scalars().all()
    for jid in cancelled:
        emit_job_event(db, job_id=jid, event_type="job.cancelled", stage="CANCELLED", progress_pct=100, is_terminal=True)
    rows = db.execute(
        text(
            """
            WITH expired AS (
                SELECT id
                FROM v3_jobs
                WHERE status = 'RUNNING'
                  AND lease_expires_at IS NOT NULL
                  AND lease_expires_at < :now
                  AND attempt_count >= max_attempts
                FOR UPDATE SKIP LOCKED
            )
            UPDATE v3_jobs j
            SET status = 'DEAD_LETTER',
                error_message = COALESCE(j.error_message, 'Lease expired after max_attempts exhausted (worker crash/OOM).'),
                lease_expires_at = NULL,
                completed_at = :now,
                updated_at = :now
            FROM expired
            WHERE j.id = expired.id
            RETURNING j.id
            """
        ),
        {"now": now},
    ).fetchall()
    dead_ids = [str(r[0]) for r in rows]
    for jid in dead_ids:
        emit_job_event(
            db,
            job_id=jid,
            event_type="job.dead_letter",
            stage="DEAD_LETTER",
            progress_pct=100,
            payload={"reason": "Lease expired after max_attempts exhausted"},
            is_terminal=True,
        )
        db.add(
            V3OutboxEvent(
                aggregate_type="job",
                aggregate_id=jid,
                event_type="job.dead_letter",
                payload_json={"job_id": jid, "status": "DEAD_LETTER"},
            )
        )
    return dead_ids


def claim_next_job(db: Session, *, worker_id: str, lease_seconds: int = 300) -> tuple[V3Job, int] | None:
    """Atomically reap exhausted leases, then claim the next runnable job using FOR UPDATE SKIP LOCKED."""
    reap_expired_exhausted_jobs(db)
    now = db.scalar(select(func.clock_timestamp()))
    lease_until = now + timedelta(seconds=lease_seconds)
    row = db.execute(
        text(
            """
            WITH candidate AS (
                SELECT id
                FROM v3_jobs
                WHERE (
                    status IN ('QUEUED', 'RETRYING')
                    AND next_run_at <= :now
                ) OR (
                    status = 'RUNNING'
                    AND lease_expires_at IS NOT NULL
                    AND lease_expires_at < :now
                    AND attempt_count < max_attempts
                )
                ORDER BY created_at ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE v3_jobs j
            SET status = 'RUNNING',
                worker_id = :worker_id,
                fencing_token = j.fencing_token + 1,
                attempt_count = j.attempt_count + 1,
                lease_expires_at = :lease_until,
                heartbeat_at = :now,
                updated_at = :now
            FROM candidate
            WHERE j.id = candidate.id
            RETURNING j.id, j.fencing_token
            """
        ),
        {"now": now, "worker_id": worker_id, "lease_until": lease_until},
    ).fetchone()
    if row is None:
        return None
    job_id, fencing_token = str(row[0]), int(row[1])
    job = db.get(V3Job, job_id)
    assert job is not None
    emit_job_event(
        db,
        job_id=job_id,
        event_type="job.started",
        stage="RUNNING",
        progress_pct=5,
        payload={"worker_id": worker_id, "fencing_token": fencing_token, "attempt": job.attempt_count},
    )
    return job, fencing_token


def renew_job_lease(
    db: Session,
    *,
    job_id: str,
    fencing_token: int,
    worker_id: str,
    lease_seconds: int = 300,
) -> bool:
    """Renew worker lease ONLY if fencing_token (and worker_id) still match and job is RUNNING."""
    if not worker_id or lease_seconds <= 0:
        return False
    now = func.clock_timestamp()
    stmt = (
        update(V3Job)
        .where(
            V3Job.id == job_id,
            V3Job.fencing_token == fencing_token,
            V3Job.status == "RUNNING",
            V3Job.lease_expires_at > func.clock_timestamp(),
        )
        .execution_options(synchronize_session=False)
        .values(lease_expires_at=now + timedelta(seconds=lease_seconds), heartbeat_at=now, updated_at=now)
    )
    if worker_id:
        stmt = stmt.where(V3Job.worker_id == worker_id)
    res = db.execute(stmt)
    return (res.rowcount or 0) == 1


def is_job_cancel_requested(db: Session, *, job_id: str) -> bool:
    status = db.execute(select(V3Job.status).where(V3Job.id == job_id)).scalar_one_or_none()
    return status in {"CANCEL_REQUESTED", "CANCELLED"}


def complete_job_fenced(
    db: Session,
    *,
    job_id: str,
    fencing_token: int,
    result: dict[str, Any],
    worker_id: str,
    final_status: str = "COMPLETED",
) -> bool:
    """Commit final job status & outbox ONLY if fencing_token matches (rejects stale workers!)."""
    if not worker_id or final_status not in {"COMPLETED", "CANCELLED", "PARTIALLY_COMPLETED"}:
        return False
    now = func.clock_timestamp()
    res = db.execute(
        update(V3Job).execution_options(synchronize_session=False)
        .where(
            V3Job.id == job_id,
            V3Job.fencing_token == fencing_token,
            V3Job.worker_id == worker_id,
            V3Job.status == ("CANCEL_REQUESTED" if final_status == "CANCELLED" else "RUNNING"),
            V3Job.lease_expires_at > func.clock_timestamp(),
        )
        .values(
            status=final_status,
            result_json=result,
            error_message=None,
            lease_expires_at=None,
            completed_at=now,
            updated_at=now,
        )
    )
    if (res.rowcount or 0) != 1:
        return False
    db.info.get("job_fences", {}).pop(job_id, None)
    emit_job_event(
        db,
        job_id=job_id,
        event_type=f"job.{final_status.lower()}",
        stage=final_status,
        progress_pct=100,
        payload={"result": result},
        is_terminal=True,
    )
    db.add(
        V3OutboxEvent(
            aggregate_type="job",
            aggregate_id=job_id,
            event_type=f"job.{final_status.lower()}",
            payload_json={"job_id": job_id, "status": final_status},
        )
    )
    return True


def fail_job_fenced(
    db: Session,
    *,
    job_id: str,
    fencing_token: int,
    error_message: str,
    worker_id: str,
    retryable: bool = True,
) -> str:
    """Transition failed job to RETRYING (exponential backoff) or FAILED / DEAD_LETTER if exhausted."""
    job = db.get(V3Job, job_id, with_for_update=True, populate_existing=True)
    if job is None or job.fencing_token != fencing_token or job.worker_id != worker_id or job.status != "RUNNING":
        return "STALE_FENCE_REJECTED"

    now = db.scalar(select(func.clock_timestamp()))
    if retryable and job.attempt_count < job.max_attempts:
        backoff_sec = min(300, 5 * (2 ** (job.attempt_count - 1)))
        next_status = "RETRYING"
        next_run = now + timedelta(seconds=backoff_sec)
        terminal = False
    else:
        next_status = "DEAD_LETTER" if retryable else "FAILED"
        next_run = now
        terminal = True

    res = db.execute(
        update(V3Job)
        .execution_options(synchronize_session=False)
        .where(V3Job.id == job_id, V3Job.fencing_token == fencing_token,
               V3Job.worker_id == worker_id, V3Job.status == "RUNNING",
               V3Job.lease_expires_at > func.clock_timestamp())
        .values(
            status=next_status,
            error_message=error_message[:2000],
            lease_expires_at=None,
            next_run_at=next_run,
            completed_at=now if terminal else None,
            updated_at=now,
        )
    )
    if (res.rowcount or 0) != 1:
        return "STALE_FENCE_REJECTED"

    emit_job_event(
        db,
        job_id=job_id,
        event_type=f"job.{next_status.lower()}",
        stage=next_status,
        progress_pct=100 if terminal else 0,
        payload={"error": error_message[:500], "attempt": job.attempt_count, "max_attempts": job.max_attempts},
        is_terminal=terminal,
    )
    return next_status


def request_job_cancel(db: Session, *, job_id: str) -> V3Job | None:
    job = db.get(V3Job, job_id, with_for_update=True, populate_existing=True)
    if job is None:
        return None
    now = _utcnow()
    if job.status in {"QUEUED", "RETRYING"}:
        job.status = "CANCELLED"
        job.completed_at = now
        job.updated_at = now
        emit_job_event(db, job_id=job.id, event_type="job.cancelled", stage="CANCELLED", progress_pct=100, is_terminal=True)
    elif job.status == "RUNNING":
        job.status = "CANCEL_REQUESTED"
        job.updated_at = now
        emit_job_event(db, job_id=job.id, event_type="job.cancel_requested", stage="CANCEL_REQUESTED", progress_pct=0)
    return job


# ==============================================================================
# CROSS-PROCESS DISTRIBUTED GPU LEASE IN POSTGRESQL
# ==============================================================================


def acquire_gpu_lease(
    db: Session,
    *,
    worker_id: str,
    model_name: str,
    resource_name: str = "gpu:ollama:0",
    lease_seconds: int = 300,
) -> int | None:
    """Acquire exclusive GPU lease across all worker containers; returns monotonic fencing_token or None."""
    now = db.scalar(select(func.clock_timestamp()))
    lease_until = now + timedelta(seconds=lease_seconds)
    # Ensure row exists
    db.execute(
        text(
            "INSERT INTO v3_gpu_leases (resource_name, fencing_token, updated_at) "
            "VALUES (:r, 0, :now) ON CONFLICT DO NOTHING"
        ),
        {"r": resource_name, "now": now},
    )
    row = db.execute(
        text(
            """
            UPDATE v3_gpu_leases
            SET holder_worker_id = :wid,
                active_model = :model,
                fencing_token = fencing_token + 1,
                lease_expires_at = :until,
                updated_at = :now
            WHERE resource_name = :r
              AND (
                  holder_worker_id IS NULL
                  OR holder_worker_id = :wid
                  OR lease_expires_at IS NULL
                  OR lease_expires_at < :now
              )
            RETURNING fencing_token
            """
        ),
        {"r": resource_name, "wid": worker_id, "model": model_name, "until": lease_until, "now": now},
    ).fetchone()
    return int(row[0]) if row else None


def release_gpu_lease(db: Session, *, worker_id: str, fencing_token: int, resource_name: str = "gpu:ollama:0") -> bool:
    now = _utcnow()
    res = db.execute(
        update(V3GpuLease)
        .where(
            V3GpuLease.resource_name == resource_name,
            V3GpuLease.holder_worker_id == worker_id,
            V3GpuLease.fencing_token == fencing_token,
        )
        .values(holder_worker_id=None, active_model=None, lease_expires_at=None, updated_at=now)
    )
    return (res.rowcount or 0) == 1
