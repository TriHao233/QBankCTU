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

from modules.evaluation.gpu_scheduler import (
    GLOBAL_CPU_RESIDENCY_MANAGER,
    GpuLeaseContext,
    ResourceEnvelopePolicy,
    bind_execution_abort_check,
    bind_gpu_lease_context,
    clear_pg_gpu_handoff_state,
    configure_cpu_threads,
    mark_pg_gpu_handoff_state,
    process_rss_mib,
    read_pg_gpu_handoff_state,
    renew_pg_gpu_lease_fenced,
    set_official_worker_process,
    trim_process_memory,
    verify_pg_gpu_lease_owned,
)
from modules.evaluation.ollama_v3_clients import (
    unload_ollama_model_verified,
)
from sqlalchemy import func
from v3_platform.models import V3GpuLease, V3Job
from v3_platform.queue_service import release_gpu_lease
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
        rss = process_rss_mib()
        cfg.worker_heartbeat_path.write_text(
            f"{datetime.now(timezone.utc).isoformat()}|{worker_id}|{status}|rss_mib={rss:.1f}\n",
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


def _terminal_status(job_type: str, result: dict[str, Any], cancelled: bool) -> str:
    if cancelled:
        return "CANCELLED"
    if job_type == "QUESTION_GENERATE" and result["generated_count"] < result["requested_count"]:
        return "PARTIALLY_COMPLETED"
    return "COMPLETED"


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

    def _check_job_fence_active() -> None:
        job_ctx.check_aborted()
        with unit_of_work() as db:
            row = db.get(V3Job, job_id)
            now_db = db.scalar(select(func.clock_timestamp()))
            if row is None:
                job_ctx.abort_event.set()
                raise StaleFenceError(job_id, fencing_token, reason="JOB_NOT_FOUND")
            if row.status in {"CANCEL_REQUESTED", "CANCELLED"}:
                job_ctx.abort_event.set()
                raise StaleFenceError(job_id, fencing_token, reason="JOB_CANCELLED")
            if row.status != "RUNNING" or row.worker_id != worker_id or row.fencing_token != fencing_token:
                job_ctx.abort_event.set()
                raise StaleFenceError(job_id, fencing_token, reason="STALE_FENCE")
            if row.lease_expires_at is None or (now_db is not None and row.lease_expires_at <= now_db):
                job_ctx.abort_event.set()
                raise StaleFenceError(job_id, fencing_token, reason="LEASE_EXPIRED")

    def _verify_gpu_lease_owned(
        gctx: GpuLeaseContext,
        _operation: str,
        _model_name: str,
        allow_cancelled_cleanup: bool,
    ) -> tuple[bool, str]:
        if not allow_cancelled_cleanup and job_ctx.abort_event.is_set():
            return False, "JOB_ABORTED"
        gpu_tok, _, _, _ = gctx.snapshot()
        if gpu_tok is None:
            return False, "GPU_LEASE_NOT_ACQUIRED"
        try:
            with unit_of_work() as db:
                return verify_pg_gpu_lease_owned(
                    db,
                    resource_name=gctx.resource_name,
                    worker_id=worker_id,
                    fencing_token=gpu_tok,
                )
        except Exception as exc:
            return False, f"GPU_LEASE_VERIFY_DB_ERROR:{type(exc).__name__}"

    def _renew_gpu_lease_fenced(gctx: GpuLeaseContext) -> tuple[bool, str]:
        gpu_tok, _, _, _ = gctx.snapshot()
        if gpu_tok is None:
            return True, "NO_ACTIVE_TOKEN"
        try:
            with unit_of_work() as db:
                ok, reason = renew_pg_gpu_lease_fenced(
                    db,
                    resource_name=gctx.resource_name,
                    worker_id=worker_id,
                    fencing_token=gpu_tok,
                    lease_seconds=int(cfg.gpu_lease_seconds),
                )
            if ok:
                gctx.touch_renewed()
                return True, "RENEWED"
            if reason == "ALREADY_RELEASED":
                gctx.clear_token_if_matches(gpu_tok)
                return True, "ALREADY_RELEASED"
            gctx.mark_token_lost(gpu_tok, reason)
            return False, reason
        except Exception as exc:
            return False, f"GPU_LEASE_RENEW_DB_ERROR:{type(exc).__name__}"

    def _mark_pg_handoff(gctx: GpuLeaseContext, state: str, model_name: str, qsec: float) -> bool:
        gpu_tok, _, _, _ = gctx.snapshot()
        if gpu_tok is None:
            return False
        with unit_of_work() as db:
            return mark_pg_gpu_handoff_state(
                db,
                resource_name=gctx.resource_name,
                state=state,
                worker_id=worker_id,
                fencing_token=gpu_tok,
                active_model=model_name,
                quiesce_seconds=qsec,
            )

    def _read_pg_handoff(gctx: GpuLeaseContext) -> dict[str, Any] | None:
        with unit_of_work() as db:
            return read_pg_gpu_handoff_state(db, resource_name=gctx.resource_name)

    def _clear_pg_handoff(gctx: GpuLeaseContext, expected_tok: int, expected_state: str | None) -> bool:
        with unit_of_work() as db:
            return clear_pg_gpu_handoff_state(
                db,
                resource_name=gctx.resource_name,
                expected_fencing_token=expected_tok,
                expected_state=expected_state,
            )

    gpu_ctx = GpuLeaseContext(
        mode="official_worker",
        resource_name="gpu:ollama:0",
        worker_id=worker_id,
        job_id=job_id,
        job_fencing_token=fencing_token,
        lease_seconds=int(cfg.gpu_lease_seconds),
        verify_fn=_verify_gpu_lease_owned,
        renew_fn=_renew_gpu_lease_fenced,
        handoff_mark_fn=_mark_pg_handoff,
        handoff_read_fn=_read_pg_handoff,
        handoff_clear_fn=_clear_pg_handoff,
        require_durable_handoff=True,
    )

    def _on_heartbeat_renewed() -> None:
        _write_heartbeat(worker_id, f"RUNNING:{job_id}")
        gpu_tok, _, _, _ = gpu_ctx.snapshot()
        if gpu_tok is not None:
            ok, reason = _renew_gpu_lease_fenced(gpu_ctx)
            if not ok:
                logger.warning(
                    "worker_heartbeat_gpu_lease_lost",
                    worker_id=worker_id,
                    job_id=job_id,
                    gpu_fencing_token=gpu_tok,
                    reason=reason,
                )

    hb_interval = min(15.0, float(cfg.worker_lease_seconds) / 3.0, max(0.25, float(cfg.gpu_lease_seconds) / 3.0))
    hb = LeaseHeartbeatThread(
        job_ctx=job_ctx,
        session_factory=get_session_factory(),
        lease_seconds=cfg.worker_lease_seconds,
        interval_seconds=hb_interval,
        on_renewed=_on_heartbeat_renewed,
    )
    hb.start()
    logger.info("worker_job_claimed", worker_id=worker_id, job_id=job_id, job_type=job_type, fencing_token=fencing_token)
    _write_heartbeat(worker_id, f"RUNNING:{job_id}")
    had_error = False

    try:
        with bind_execution_abort_check(_check_job_fence_active), bind_gpu_lease_context(gpu_ctx):
            _check_job_fence_active()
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
            final_status = _terminal_status(job_type, result, is_job_cancel_requested(db, job_id=job_id))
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
        had_error = True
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
        had_error = True
        err = type(exc).__name__
        mark(err, error=True)
        logger.error("worker_job_exception", job_id=job_id, job_type=job_type, error=err)
        retryable = not isinstance(exc, (ValueError, KeyError))
        try:
            with unit_of_work() as db:
                if is_job_cancel_requested(db, job_id=job_id):
                    complete_job_fenced(
                        db, worker_id=worker_id,
                        job_id=job_id,
                        fencing_token=fencing_token,
                        result={"cancelled": True},
                        final_status="CANCELLED",
                    )
                else:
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
        if had_error or cfg.release_cpu_models_after_stage or cfg.resource_scheduling_policy == "sequential_stage_unload":
            GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason=f"post_job:{job_type}:err={had_error}")
        else:
            GLOBAL_CPU_RESIDENCY_MANAGER.evict_expired(ttl_seconds=cfg.cpu_model_ttl_seconds)
            trim_process_memory()
        owned_gpu_token, tracked_model, _, _ = gpu_ctx.snapshot()
        if owned_gpu_token is not None and (had_error or job_type in {"QUESTION_GENERATE", "QUESTION_EVALUATE", "QUESTION_REFINEMENT"}):
            owned_model: str | None = None
            verified_owner = False
            try:
                with unit_of_work() as db:
                    verified_owner, _reason = verify_pg_gpu_lease_owned(
                        db,
                        resource_name=gpu_ctx.resource_name,
                        worker_id=worker_id,
                        fencing_token=owned_gpu_token,
                    )
                    if verified_owner:
                        lease = db.get(V3GpuLease, gpu_ctx.resource_name)
                        owned_model = (lease.active_model if lease is not None else None) or tracked_model
            except Exception as lease_exc:
                logger.warning("worker_gpu_lease_check_error", worker_id=worker_id, error=type(lease_exc).__name__)
            if verified_owner:
                if owned_model:
                    with bind_gpu_lease_context(gpu_ctx):
                        unload_ollama_model_verified(
                            owned_model,
                            cfg.ollama_base_url,
                            max_wait_sec=cfg.ollama_unload_timeout_seconds,
                            allow_cancelled_cleanup=True,
                        )
                try:
                    with unit_of_work() as db:
                        release_gpu_lease(db, worker_id=worker_id, fencing_token=owned_gpu_token)
                except Exception:
                    pass
                gpu_ctx.clear_token_if_matches(owned_gpu_token)
            else:
                logger.info(
                    "worker_gpu_cleanup_skipped_not_owner",
                    worker_id=worker_id,
                    job_id=job_id,
                    gpu_fencing_token=owned_gpu_token,
                )
        _write_heartbeat(worker_id, "IDLE")

    return True


def main() -> None:
    configure_logging()
    set_official_worker_process(True)
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    cfg = get_v3_settings()
    envelope = ResourceEnvelopePolicy(
        policy=cfg.resource_scheduling_policy,
        ollama_num_ctx=cfg.ollama_num_ctx,
        ollama_keep_alive=cfg.ollama_keep_alive,
        ollama_timeout_seconds=cfg.ollama_timeout_seconds,
        ollama_unload_timeout_seconds=cfg.ollama_unload_timeout_seconds,
        ollama_max_retries=cfg.ollama_max_retries,
        ollama_retry_backoff_seconds=cfg.ollama_retry_backoff_seconds,
        cpu_model_threads=cfg.cpu_model_threads,
        cpu_model_ttl_seconds=cfg.cpu_model_ttl_seconds,
        release_cpu_models_after_stage=cfg.release_cpu_models_after_stage,
        worker_max_concurrency=cfg.worker_max_concurrency,
        max_batch_size=cfg.max_batch_size,
        gpu_lease_seconds=cfg.gpu_lease_seconds,
        gpu_lease_wait_seconds=cfg.gpu_lease_wait_seconds,
        backpressure_rss_mib=cfg.backpressure_rss_mib,
    )
    configure_cpu_threads(envelope.cpu_model_threads)
    worker_id = f"worker-{socket.gethostname()}-{os.getpid()}"
    logger.info(
        "v3_worker_starting",
        worker_id=worker_id,
        poll_seconds=cfg.worker_poll_seconds,
        scheduling_policy=envelope.policy,
        cpu_model_threads=envelope.cpu_model_threads,
        ollama_keep_alive=envelope.ollama_keep_alive,
        ollama_max_retries=envelope.ollama_max_retries,
    )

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
        if cfg.resource_scheduling_policy == "bounded_residency":
            GLOBAL_CPU_RESIDENCY_MANAGER.evict_expired(ttl_seconds=cfg.cpu_model_ttl_seconds)
        if cfg.backpressure_rss_mib > 0:
            rss = process_rss_mib()
            if rss > cfg.backpressure_rss_mib:
                GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason=f"backpressure_rss:{rss}")
                logger.warning("worker_rss_backpressure_pause", worker_id=worker_id, rss_mib=rss, limit_mib=cfg.backpressure_rss_mib)
                time.sleep(max(1.0, cfg.worker_poll_seconds))
                rss_after = process_rss_mib()
                if rss_after > cfg.backpressure_rss_mib:
                    logger.warning(
                        "worker_rss_backpressure_claim_skipped",
                        worker_id=worker_id,
                        rss_after_mib=rss_after,
                        limit_mib=cfg.backpressure_rss_mib,
                    )
                    _write_heartbeat(worker_id, "BACKPRESSURE")
                    continue
        _write_heartbeat(worker_id, "POLLING")
        try:
            worked = process_one_job(worker_id)
            if not worked:
                time.sleep(cfg.worker_poll_seconds)
        except Exception as exc:
            logger.error("v3_worker_loop_db_error", worker_id=worker_id, error=type(exc).__name__)
            time.sleep(max(2.0, cfg.worker_poll_seconds))

    GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason="worker_shutdown")
    logger.info("v3_worker_shutdown_clean", worker_id=worker_id)


if __name__ == "__main__":
    main()
