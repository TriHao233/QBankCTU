"""PostgreSQL-backed persistent job queue with FOR UPDATE SKIP LOCKED, lease,
heartbeat, monotonic fencing tokens, exponential retry backoff, and DEAD_LETTER.

Provides both `PostgresPersistentJobQueue` (production/SQL) and
`InMemoryJobQueue` (deterministic unit test double with identical state-machine semantics).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

VALID_JOB_TYPES = frozenset({
    "DOCUMENT_INGEST",
    "KNOWLEDGE_EXTRACT",
    "INDEX_BUILD",
    "QUESTION_GENERATE",
    "QUESTION_EVALUATE",
    "QUESTION_REFINE",
    "EXAM_EXPORT",
})

TERMINAL_JOB_STATUSES = frozenset({"COMPLETED", "PARTIALLY_COMPLETED", "FAILED", "CANCELLED", "DEAD_LETTER"})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class PersistentJob:
    id: str
    job_type: str
    lane: str
    status: str
    payload: dict[str, Any]
    attempts: int = 0
    max_attempts: int = 3
    fencing_token: int = 0
    lease_owner: str | None = None
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None
    next_attempt_at: datetime = field(default_factory=utc_now)
    idempotency_key: str | None = None
    priority: int = 100
    result: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None
    requested_by_user_id: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime = field(default_factory=utc_now)


class FencingTokenError(RuntimeError):
    """Raised when a stale worker attempts to update a job after losing its lease."""


class InMemoryJobQueue:
    """In-memory exact reference implementation of the V3 job state machine for testing."""

    def __init__(self) -> None:
        self._jobs: dict[str, PersistentJob] = {}

    def enqueue(
        self,
        *,
        job_type: str,
        payload: dict[str, Any],
        lane: str = "default",
        idempotency_key: str | None = None,
        max_attempts: int = 3,
        priority: int = 100,
        requested_by_user_id: str | None = None,
    ) -> PersistentJob:
        if job_type not in VALID_JOB_TYPES:
            raise ValueError(f"Unsupported job_type: {job_type}")
        if idempotency_key:
            for existing in self._jobs.values():
                if (
                    existing.job_type == job_type
                    and existing.idempotency_key == idempotency_key
                    and existing.status in {"QUEUED", "RUNNING", "RETRYING"}
                ):
                    return existing
        now = utc_now()
        job = PersistentJob(
            id=uuid4().hex[:24],
            job_type=job_type,
            lane=lane,
            status="QUEUED",
            payload=dict(payload),
            max_attempts=max(1, max_attempts),
            priority=priority,
            idempotency_key=idempotency_key,
            requested_by_user_id=requested_by_user_id,
            next_attempt_at=now,
            created_at=now,
            updated_at=now,
        )
        self._jobs[job.id] = job
        return job

    def claim_next(
        self,
        *,
        worker_id: str,
        lane: str = "default",
        lease_seconds: int = 120,
        now: datetime | None = None,
    ) -> PersistentJob | None:
        ts = now or utc_now()
        eligible = [
            j for j in self._jobs.values()
            if j.lane == lane
            and (
                (j.status in {"QUEUED", "RETRYING"} and j.next_attempt_at <= ts)
                or (j.status == "RUNNING" and j.lease_expires_at is not None and j.lease_expires_at <= ts)
            )
        ]
        if not eligible:
            return None
        eligible.sort(key=lambda j: (j.priority, j.created_at, j.id))
        job = eligible[0]
        job.status = "RUNNING"
        job.attempts += 1
        job.fencing_token += 1
        job.lease_owner = worker_id
        job.lease_expires_at = ts + timedelta(seconds=max(5, lease_seconds))
        job.heartbeat_at = ts
        job.started_at = job.started_at or ts
        job.updated_at = ts
        return job

    def heartbeat(
        self,
        *,
        job_id: str,
        worker_id: str,
        fencing_token: int,
        lease_seconds: int = 120,
        now: datetime | None = None,
    ) -> bool:
        job = self._jobs.get(job_id)
        if not job or job.status != "RUNNING":
            return False
        if job.lease_owner != worker_id or job.fencing_token != fencing_token:
            return False
        ts = now or utc_now()
        job.heartbeat_at = ts
        job.lease_expires_at = ts + timedelta(seconds=max(5, lease_seconds))
        job.updated_at = ts
        return True

    def complete(
        self,
        *,
        job_id: str,
        worker_id: str,
        fencing_token: int,
        result: dict[str, Any],
        partial: bool = False,
        now: datetime | None = None,
    ) -> PersistentJob:
        job = self._jobs.get(job_id)
        if not job or job.status != "RUNNING" or job.lease_owner != worker_id or job.fencing_token != fencing_token:
            raise FencingTokenError("Worker lease or fencing token is no longer valid")
        ts = now or utc_now()
        job.status = "PARTIALLY_COMPLETED" if partial else "COMPLETED"
        job.result = dict(result)
        job.lease_owner = None
        job.lease_expires_at = None
        job.finished_at = ts
        job.updated_at = ts
        return job

    def fail_or_retry(
        self,
        *,
        job_id: str,
        worker_id: str,
        fencing_token: int,
        error_code: str,
        error_message: str,
        retryable: bool = True,
        base_backoff_seconds: int = 5,
        max_backoff_seconds: int = 300,
        now: datetime | None = None,
    ) -> PersistentJob:
        """Record technical job error without corrupting question domain quality state."""
        job = self._jobs.get(job_id)
        if not job or job.status != "RUNNING" or job.lease_owner != worker_id or job.fencing_token != fencing_token:
            raise FencingTokenError("Worker lease or fencing token is no longer valid")
        ts = now or utc_now()
        job.error_code = error_code
        job.error_message = error_message
        job.lease_owner = None
        job.lease_expires_at = None
        job.updated_at = ts
        if retryable and job.attempts < job.max_attempts:
            delay = min(max_backoff_seconds, base_backoff_seconds * (2 ** max(0, job.attempts - 1)))
            job.status = "RETRYING"
            job.next_attempt_at = ts + timedelta(seconds=delay)
        elif retryable:
            job.status = "DEAD_LETTER"
            job.finished_at = ts
        else:
            job.status = "FAILED"
            job.finished_at = ts
        return job

    def request_cancel(self, job_id: str, now: datetime | None = None) -> PersistentJob:
        job = self._jobs.get(job_id)
        if not job:
            raise LookupError("Không tìm thấy tác vụ")
        ts = now or utc_now()
        if job.status in {"QUEUED", "RETRYING"}:
            job.status = "CANCELLED"
            job.finished_at = ts
        elif job.status == "RUNNING":
            job.status = "CANCEL_REQUESTED"
        job.updated_at = ts
        return job

    def get(self, job_id: str) -> PersistentJob | None:
        return self._jobs.get(job_id)


class PostgresPersistentJobQueue:
    """Production PostgreSQL job queue using FOR UPDATE SKIP LOCKED + fencing_token."""

    def __init__(self, connection_factory=None) -> None:
        if connection_factory is None:
            from core.postgres import postgres_connection
            connection_factory = postgres_connection
        self._connect = connection_factory

    def enqueue(
        self,
        *,
        job_type: str,
        payload: dict[str, Any],
        lane: str = "default",
        idempotency_key: str | None = None,
        max_attempts: int = 3,
        priority: int = 100,
        requested_by_user_id: str | None = None,
    ) -> dict[str, Any]:
        if job_type not in VALID_JOB_TYPES:
            raise ValueError(f"Unsupported job_type: {job_type}")
        job_id = uuid4().hex[:24]
        with self._connect() as conn:
            if idempotency_key:
                existing = conn.execute(
                    """SELECT * FROM v3_jobs
                       WHERE job_type=%s AND idempotency_key=%s
                         AND status IN ('QUEUED', 'RUNNING', 'RETRYING')
                       LIMIT 1""",
                    (job_type, idempotency_key),
                ).fetchone()
                if existing:
                    return dict(existing)
            row = conn.execute(
                """INSERT INTO v3_jobs (
                       id, job_type, lane, status, idempotency_key, priority,
                       payload, max_attempts, requested_by_user_id
                   ) VALUES (%s, %s, %s, 'QUEUED', %s, %s, %s::jsonb, %s, %s)
                   RETURNING *""",
                (
                    job_id, job_type, lane, idempotency_key, priority,
                    json.dumps(payload, ensure_ascii=False), max(1, max_attempts),
                    requested_by_user_id,
                ),
            ).fetchone()
            return dict(row)

    def claim_next(self, *, worker_id: str, lane: str = "default", lease_seconds: int = 120) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """WITH candidate AS (
                       SELECT id FROM v3_jobs
                       WHERE lane=%s
                         AND (
                             (status IN ('QUEUED', 'RETRYING') AND next_attempt_at <= now())
                             OR (status = 'RUNNING' AND lease_expires_at <= now())
                         )
                       ORDER BY priority ASC, created_at ASC, id ASC
                       LIMIT 1
                       FOR UPDATE SKIP LOCKED
                   )
                   UPDATE v3_jobs AS j
                   SET status='RUNNING',
                       attempts = j.attempts + 1,
                       fencing_token = j.fencing_token + 1,
                       lease_owner = %s,
                       lease_expires_at = now() + (%s * interval '1 second'),
                       heartbeat_at = now(),
                       started_at = COALESCE(j.started_at, now()),
                       updated_at = now()
                   FROM candidate
                   WHERE j.id = candidate.id
                   RETURNING j.*""",
                (lane, worker_id, max(5, lease_seconds)),
            ).fetchone()
            return dict(row) if row else None

    def heartbeat(self, *, job_id: str, worker_id: str, fencing_token: int, lease_seconds: int = 120) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                """UPDATE v3_jobs
                   SET heartbeat_at = now(),
                       lease_expires_at = now() + (%s * interval '1 second'),
                       updated_at = now()
                   WHERE id=%s AND status='RUNNING' AND lease_owner=%s AND fencing_token=%s""",
                (max(5, lease_seconds), job_id, worker_id, fencing_token),
            )
            return cursor.rowcount > 0

    def complete(
        self,
        *,
        job_id: str,
        worker_id: str,
        fencing_token: int,
        result: dict[str, Any],
        partial: bool = False,
    ) -> dict[str, Any]:
        final_status = "PARTIALLY_COMPLETED" if partial else "COMPLETED"
        with self._connect() as conn:
            row = conn.execute(
                """UPDATE v3_jobs
                   SET status=%s, result=%s::jsonb, lease_owner=NULL, lease_expires_at=NULL,
                       finished_at=now(), updated_at=now()
                   WHERE id=%s AND status='RUNNING' AND lease_owner=%s AND fencing_token=%s
                   RETURNING *""",
                (final_status, json.dumps(result, ensure_ascii=False), job_id, worker_id, fencing_token),
            ).fetchone()
            if not row:
                raise FencingTokenError("Worker lease or fencing token is no longer valid")
            return dict(row)
