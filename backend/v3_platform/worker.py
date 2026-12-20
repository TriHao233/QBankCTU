"""QBankCTU V3 Dedicated Persistent AI Worker (`python -m v3_platform.worker`).

Key Reliability Invariants (Phase 4, FIX-04, FIX-05):
- Polls PostgreSQL `v3_jobs` via `FOR UPDATE SKIP LOCKED` + monotonic `fencing_token`.
- Every supported job type executes a REAL handler (`DOCUMENT_PROCESS`, `QUESTION_GENERATE`,
  `QUESTION_EVALUATE`, `QUESTION_REFINEMENT`); unknown job types fail typed (ZERO fake DISPATCHED).
- Per-job exception isolation: a bad payload never crashes the worker container.
- Writes live heartbeat file (`/tmp/qbankctu-worker.heartbeat`) verified by Docker HEALTHCHECK.
- Handles SIGTERM/SIGINT gracefully without leaving zombie processes or corrupted commits.
"""
from __future__ import annotations

import os
import signal
import socket
import sys
import time
from datetime import datetime, timezone
from typing import Any

import structlog
from opentelemetry import propagate
from v3_platform.telemetry import configure_logging, mark, provider
from sqlalchemy import select

from v3_platform.models import V3JobEvent

from v3_platform.ai_pipeline import (
    execute_document_process_job,
    execute_evaluation_job,
    execute_generation_job,
)
from v3_platform.config import get_v3_settings
from v3_platform.db import check_db_ready, get_session_factory, unit_of_work
from v3_platform.queue_service import (
    JobExecutionContext,
    LeaseHeartbeatThread,
    StaleFenceError,
    claim_next_job,
    complete_job_fenced,
    fail_job_fenced,
    is_job_cancel_requested,
)

tracer = provider.get_tracer("qbankctu.worker")
logger = structlog.get_logger("qbankctu.worker")

_SHUTDOWN_REQUESTED = False


def _handle_signal(signum: int, _frame: Any) -> None:
    global _SHUTDOWN_REQUESTED
    logger.info("worker_shutdown_signal_received", signum=signum)
    _SHUTDOWN_REQUESTED = True


def _write_heartbeat(worker_id: str, status: str = "IDLE") -> None:
    cfg = get_v3_settings()
    try:
        cfg.worker_heartbeat_path.write_text(
            f"{datetime.now(timezone.utc).isoformat()}|{worker_id}|{status}\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def process_one_job(worker_id: str) -> bool:
    """Claim and process a single job from PostgreSQL. Returns True if a job was processed."""
    cfg = get_v3_settings()
    claimed = None
    with unit_of_work() as db:
        claimed = claim_next_job(db, worker_id=worker_id, lease_seconds=cfg.worker_lease_seconds)

    if claimed is None:
        return False

    job, fencing_token = claimed
    with unit_of_work() as db:
        origin = db.scalar(select(V3JobEvent.payload_json).where(
            V3JobEvent.job_id == job.id, V3JobEvent.event_type == "job.queued",
        ).order_by(V3JobEvent.id).limit(1)) or {}
    parent = propagate.extract({"traceparent": origin.get("traceparent") or ""})
    with tracer.start_as_current_span(job.job_type, context=parent) as span:
        span.set_attribute("worker.id", worker_id)
        span.set_attribute("job.id", job.id)
        span.set_attribute("job.attempt", job.attempt_count)
        trace_id = format(span.get_span_context().trace_id, "032x")
        with structlog.contextvars.bound_contextvars(trace_id=trace_id):
            return _execute_claimed_job(worker_id, job, fencing_token, cfg)


def _execute_claimed_job(worker_id: str, job: Any, fencing_token: int, cfg: Any) -> bool:
    job_id = job.id
    job_type = job.job_type
    subject_id = job.subject_id
    payload = dict(job.payload_json or {})
    job_ctx = JobExecutionContext(
        job_id=job_id,
        fencing_token=fencing_token,
        worker_id=worker_id,
        subject_id=subject_id,
    )
    hb = LeaseHeartbeatThread(
        job_ctx=job_ctx,
        session_factory=get_session_factory(),
        lease_seconds=cfg.worker_lease_seconds,
        interval_seconds=min(15, cfg.worker_lease_seconds / 3),
        on_renewed=lambda: _write_heartbeat(worker_id, f"RUNNING:{job_id}"),
    )
    hb.start()
    logger.info("worker_job_claimed", worker_id=worker_id, job_id=job_id, job_type=job_type, fencing_token=fencing_token)
    _write_heartbeat(worker_id, f"RUNNING:{job_id}")

    try:
        if job_type == "DOCUMENT_PROCESS":
            result = execute_document_process_job(
                job_id=job_id,
                fencing_token=fencing_token,
                worker_id=worker_id,
                payload=payload,
                job_ctx=job_ctx,
            )
        elif job_type == "QUESTION_GENERATE":
            result = execute_generation_job(
                job_id=job_id,
                fencing_token=fencing_token,
                worker_id=worker_id,
                payload=payload,
                job_ctx=job_ctx,
            )
        elif job_type in {"QUESTION_EVALUATE", "QUESTION_REFINEMENT"}:
            if job_type == "QUESTION_REFINEMENT":
                payload = {**payload, "enable_refinement": True}
            result = execute_evaluation_job(
                job_id=job_id,
                fencing_token=fencing_token,
                worker_id=worker_id,
                payload=payload,
                job_ctx=job_ctx,
            )
        else:
            # Explicit typed failure for unknown job_type (FIX-04: NEVER fake DISPATCHED -> COMPLETED!)
            with unit_of_work() as db:
                fail_job_fenced(
                    db, worker_id=worker_id,
                    job_id=job_id,
                    fencing_token=fencing_token,
                    error_message=f"Unknown or unsupported job_type: {job_type}",
                    retryable=False,
                )
            mark("UNSUPPORTED", error=True)
            logger.error("worker_unknown_job_type", job_id=job_id, job_type=job_type)
            return True

        with unit_of_work() as db:
            final_status = "CANCELLED" if is_job_cancel_requested(db, job_id=job_id) else "COMPLETED"
            committed = complete_job_fenced(
                db, worker_id=worker_id,
                job_id=job_id,
                fencing_token=fencing_token,
                result=result,
                final_status=final_status,
            )
            mark(final_status if committed else "STALE", error=not committed)
            if not committed:
                logger.warning("worker_stale_fence_commit_rejected", job_id=job_id, fencing_token=fencing_token)
            else:
                logger.info("worker_job_finished", job_id=job_id, status=final_status, fencing_token=fencing_token)
    except StaleFenceError as fence_exc:
        mark(fence_exc.reason, error=True)
        logger.warning(
            "worker_fenced_abort",
            job_id=job_id,
            fencing_token=fencing_token,
            reason=fence_exc.reason,
        )
        if fence_exc.reason == "JOB_CANCELLED":
            with unit_of_work() as db:
                complete_job_fenced(
                    db, worker_id=worker_id,
                    job_id=job_id,
                    fencing_token=fencing_token,
                    result={"cancelled": True},
                    final_status="CANCELLED",
                )
        elif fence_exc.reason in {"SOURCE_REVOKED", "ACCESS_REVOKED"}:
            with unit_of_work() as db:
                fail_job_fenced(
                    db, worker_id=worker_id,
                    job_id=job_id,
                    fencing_token=fencing_token,
                    error_message=f"Execution authorization invalidated ({fence_exc.reason}).",
                    retryable=False,
                )
    except Exception as exc:
        err = type(exc).__name__
        mark(err, error=True)
        logger.error("worker_job_exception", job_id=job_id, job_type=job_type, error=err)
        retryable = not isinstance(exc, (ValueError, KeyError))
        try:
            with unit_of_work() as db:
                fail_job_fenced(
                    db, worker_id=worker_id,
                    job_id=job_id,
                    fencing_token=fencing_token,
                    error_message=err,
                    retryable=retryable,
                )
        except Exception as inner_exc:
            logger.error("worker_fail_transition_error", job_id=job_id, error=type(inner_exc).__name__)
    finally:
        hb.stop()
        _write_heartbeat(worker_id, "IDLE")

    return True


def main() -> None:
    configure_logging()
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    cfg = get_v3_settings()
    worker_id = f"worker-{socket.gethostname()}-{os.getpid()}"
    logger.info("v3_worker_starting", worker_id=worker_id, poll_seconds=cfg.worker_poll_seconds)

    # Bounded startup DB wait with explicit reconnect
    for attempt in range(1, 31):
        if _SHUTDOWN_REQUESTED:
            sys.exit(0)
        try:
            status = check_db_ready()
            logger.info("v3_worker_db_ready", worker_id=worker_id, **status)
            break
        except Exception as exc:
            logger.warning("v3_worker_db_wait", attempt=attempt, error=type(exc).__name__)
            time.sleep(2.0)

    while not _SHUTDOWN_REQUESTED:
        _write_heartbeat(worker_id, "POLLING")
        try:
            worked = process_one_job(worker_id)
            if not worked:
                time.sleep(cfg.worker_poll_seconds)
        except Exception as exc:
            logger.error("v3_worker_loop_db_error", worker_id=worker_id, error=type(exc).__name__)
            time.sleep(max(2.0, cfg.worker_poll_seconds))

    logger.info("v3_worker_shutdown_clean", worker_id=worker_id)


if __name__ == "__main__":
    main()
