"""Resource Runtime Envelope & Sequential Stage-Based GPU/CPU Scheduler (T42 / EXP-14 / ADR-006).

On single-GPU 6 GiB VRAM Demo hosts (verified NVIDIA RTX 3060 Laptop 6,144 MiB, ~15.8 GiB host RAM),
loading Generator Model A (`qwen3.5:4b`, ~3.3 GiB) and Evaluator Model B (`gemma3:4b`, ~3.4 GiB)
simultaneously exceeds the 6 GiB VRAM envelope (`dual_resident_gpu` is INFEASIBLE_BY_VRAM_BUDGET).

Key G01 Safety Invariants:
1. `G01-P0-01` (Fail-Closed Verified Unload): Probe failures, timeouts, and malformed `/api/ps`
   JSON raise `OllamaRuntimeProbeError` (NEVER returning `[]`). Verified unload requires an actual
   valid `/api/ps` response proving absence within a single end-to-end deadline (POST + retries +
   backoff + GET polling <= 15s default).
2. `G01-P0-02` (Fail-Closed Model Switching): Never load Evaluator when Generator unload failed
   or residency is unknown; compute `max_concurrent_models_observed` from actual runtime state.
3. `G01-P0-03` (Lease-Owned GPU Cleanup): ContextVar-bound GPU ownership check prevents a stale
   worker from unloading another worker's active model.
4. `G01-P1-01` (Bounded Retry + Abort + Total Deadline): ContextVar-bound `abort_check` aborts
   immediately during retry backoff or lost lease without exceeding total timeout budget.
"""
from __future__ import annotations

import contextlib
import contextvars
import ctypes
from dataclasses import dataclass, field
import gc
import os
import threading
import time
from time import perf_counter
from typing import Any, Callable, Iterator, Literal, Protocol, TypeVar
from uuid import uuid4

import httpx
import structlog
from pydantic import BaseModel, Field, model_validator

logger = structlog.get_logger("qbankctu.gpu_scheduler")

SchedulingPolicy = Literal["sequential_stage_unload", "bounded_residency"]
GpuExecutionMode = Literal["official_worker", "standalone_benchmark"]
UnloadStatus = Literal[
    "VERIFIED_UNLOADED",
    "STILL_RESIDENT",
    "TIMEOUT",
    "PROBE_ERROR",
    "RETAINED_BY_POLICY",
    "BLOCKED_NOT_OWNER",
    "NOT_ATTEMPTED",
]

INFEASIBLE_POLICIES: dict[str, str] = {
    "dual_resident_gpu": (
        "INFEASIBLE_BY_VRAM_BUDGET: qwen3.5:4b (~3.3 GiB) + gemma3:4b (~3.4 GiB) + KV/runtime "
        "exceeds NVIDIA RTX 3060 Laptop 6,144 MiB VRAM envelope."
    ),
}

TRANSIENT_HTTP_STATUS_CODES: frozenset[int] = frozenset({500, 502, 503, 504})

_T = TypeVar("_T")

_OFFICIAL_WORKER_PROCESS: bool = False

_ACTIVE_ABORT_CHECK: contextvars.ContextVar[Callable[[], None] | None] = contextvars.ContextVar(
    "qbankctu_g01_abort_check",
    default=None,
)
_ACTIVE_GPU_OWNERSHIP_CHECK: contextvars.ContextVar[Callable[[str], bool] | None] = contextvars.ContextVar(
    "qbankctu_g01_gpu_ownership_check",
    default=None,
)
_ACTIVE_GPU_CONTEXT: contextvars.ContextVar["GpuLeaseContext | None"] = contextvars.ContextVar(
    "qbankctu_g01_gpu_lease_context",
    default=None,
)


def set_official_worker_process(enabled: bool) -> None:
    """Mark this process as an official worker so missing GPU ownership context always fails closed."""
    global _OFFICIAL_WORKER_PROCESS
    _OFFICIAL_WORKER_PROCESS = bool(enabled)


def is_official_worker_process() -> bool:
    return _OFFICIAL_WORKER_PROCESS


class OllamaRuntimeProbeError(RuntimeError):
    """Raised when Ollama `/api/ps` fails, times out, or returns malformed JSON (NEVER treated as empty)."""

    def __init__(self, message: str, *, error_code: str = "PROBE_ERROR") -> None:
        super().__init__(message)
        self.error_code = error_code


class GpuLeaseOwnershipError(RuntimeError):
    """Raised when a GPU operation (load, chat, retry, unload) is attempted without valid GPU lease ownership."""

    def __init__(
        self,
        message: str,
        *,
        reason: str = "GPU_OWNERSHIP_DENIED",
        operation: str = "gpu_operation",
        model_name: str = "",
        resource_name: str = "gpu:ollama:0",
        worker_id: str | None = None,
        gpu_fencing_token: int | None = None,
        job_id: str | None = None,
        execution_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.operation = operation
        self.model_name = model_name
        self.resource_name = resource_name
        self.worker_id = worker_id
        self.gpu_fencing_token = gpu_fencing_token
        self.job_id = job_id
        self.execution_id = execution_id


class UnloadVerificationError(RuntimeError):
    """Raised when a required GPU model unload fails verification or exceeds deadline."""

    def __init__(self, message: str, *, outcome: "UnloadOutcome | None" = None, stage_logs: list[Any] | None = None) -> None:
        super().__init__(message)
        self.outcome = outcome
        self.stage_logs = list(stage_logs or [])


class GpuModelResidencyError(RuntimeError):
    """Raised when switching/loading an LLM is blocked because another LLM is still resident or state is unknown."""

    def __init__(self, message: str, *, stage_logs: list[Any] | None = None, residual_models: list[str] | None = None) -> None:
        super().__init__(message)
        self.stage_logs = list(stage_logs or [])
        self.residual_models = residual_models


class GpuHandoffUnsafeError(RuntimeError):
    """Raised fail-closed when a prior owner's GPU mutation is still in-flight, uncertain, or barrier DB access fails."""

    def __init__(
        self,
        message: str,
        *,
        reason: str = "GPU_HANDOFF_UNSAFE",
        operation: str = "gpu_handoff",
        model_name: str = "",
        pending_owner_id: str | None = None,
        pending_model: str | None = None,
        barrier_remaining_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.operation = operation
        self.model_name = model_name
        self.pending_owner_id = pending_owner_id
        self.pending_model = pending_model
        self.barrier_remaining_seconds = barrier_remaining_seconds


class UncertainGpuMutationError(GpuHandoffUnsafeError):
    """Raised when a GPU request disconnected/timed out AFTER dispatch (server state unknown; MUST NOT retry)."""


FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS: dict[str, str] = {
    "qwen3.5:4b": "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04",
    "gemma3:4b": "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7",
}


class ControlledRecoveryProof(BaseModel):
    """Explicit operator proof required to clear a durable GPU handoff barrier via Controlled Recovery."""

    operator_id: str = Field(min_length=1)
    reason: str = Field(min_length=3)
    old_workers_quiesced: bool
    ollama_runtime_reset_verified: bool
    previous_ollama_instance_id: str | None = None
    current_ollama_instance_id: str = Field(min_length=1)
    ollama_healthy: bool
    verified_model_digests: dict[str, str] = Field(default_factory=dict)
    expected_model_digests: dict[str, str] = Field(default_factory=dict)
    expected_barrier_token: int = Field(ge=0)
    expected_barrier_state: str = Field(min_length=1)


class ControlledRecoveryResult(BaseModel):
    recovered: bool
    resource_name: str
    cleared_barrier_token: int
    cleared_barrier_state: str
    current_ollama_instance_id: str
    verified_empty_ps: bool
    operator_id: str
    reason: str


class OllamaProbeResult(BaseModel):
    status: Literal["OK", "ERROR"]
    models: list[dict[str, Any]] | None = None
    error_type: str | None = None
    error_code: str | None = None
    error_detail: str | None = None
    latency_ms: float = 0.0


class UnloadOutcome(BaseModel):
    status: UnloadStatus
    model_name: str
    verified: bool
    elapsed_ms: float
    residual_models: list[str] | None = None
    error_code: str | None = None
    error_detail: str | None = None


@dataclass
class GpuLeaseContext:
    """Thread-safe unified GPU ownership & fencing-token context bound to a single execution."""

    mode: GpuExecutionMode
    worker_id: str
    resource_name: str = "gpu:ollama:0"
    job_id: str | None = None
    job_fencing_token: int | None = None
    execution_id: str = field(default_factory=lambda: f"exec_{uuid4().hex[:12]}")
    gpu_fencing_token: int | None = None
    active_model: str | None = None
    lease_seconds: int = 300
    benchmark_id: str | None = None
    verify_fn: Callable[["GpuLeaseContext", str, str, bool], tuple[bool, str]] | None = None
    renew_fn: Callable[["GpuLeaseContext"], tuple[bool, str]] | None = None
    handoff_mark_fn: Callable[["GpuLeaseContext", str, str, float], bool] | None = None
    handoff_read_fn: Callable[["GpuLeaseContext"], dict[str, Any] | None] | None = None
    handoff_clear_fn: Callable[["GpuLeaseContext", int, str | None], bool] | None = None
    require_durable_handoff: bool = False
    last_renewed_mono: float = field(default_factory=time.monotonic)
    lost_tokens: dict[int, str] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def bind_acquired_token(self, token: int, *, model_name: str | None = None, now_mono: float | None = None) -> None:
        tok = int(token)
        now_val = time.monotonic() if now_mono is None else float(now_mono)
        with self._lock:
            self.gpu_fencing_token = tok
            if model_name is not None:
                self.active_model = model_name
            self.last_renewed_mono = now_val
            self.lost_tokens.pop(tok, None)

    def clear_token_if_matches(self, token: int) -> None:
        tok = int(token)
        with self._lock:
            if self.gpu_fencing_token == tok:
                self.gpu_fencing_token = None
                self.active_model = None

    def mark_token_lost(self, token: int, reason: str) -> None:
        tok = int(token)
        with self._lock:
            self.lost_tokens[tok] = reason

    def snapshot(self) -> tuple[int | None, str | None, float, str | None]:
        with self._lock:
            tok = self.gpu_fencing_token
            lost_reason = self.lost_tokens.get(tok) if tok is not None else None
            return tok, self.active_model, self.last_renewed_mono, lost_reason

    def touch_renewed(self, now_mono: float | None = None) -> None:
        now_val = time.monotonic() if now_mono is None else float(now_mono)
        with self._lock:
            self.last_renewed_mono = now_val


@contextlib.contextmanager
def bind_execution_abort_check(abort_check: Callable[[], None] | None) -> Iterator[None]:
    """Bind a per-execution cancellation/lease-fencing callback for downstream retries and inference."""
    token = _ACTIVE_ABORT_CHECK.set(abort_check)
    try:
        yield
    finally:
        _ACTIVE_ABORT_CHECK.reset(token)


def get_active_abort_check() -> Callable[[], None] | None:
    return _ACTIVE_ABORT_CHECK.get()


@contextlib.contextmanager
def bind_gpu_ownership_check(ownership_check: Callable[[str], bool] | None) -> Iterator[None]:
    """Bind a per-execution GPU lease ownership predicate so stale workers never touch another worker's model."""
    token = _ACTIVE_GPU_OWNERSHIP_CHECK.set(ownership_check)
    try:
        yield
    finally:
        _ACTIVE_GPU_OWNERSHIP_CHECK.reset(token)


def get_active_gpu_ownership_check() -> Callable[[str], bool] | None:
    return _ACTIVE_GPU_OWNERSHIP_CHECK.get()


@contextlib.contextmanager
def bind_gpu_lease_context(ctx: GpuLeaseContext | None) -> Iterator[None]:
    """Bind a unified GpuLeaseContext (resource_name, worker_id, gpu_fencing_token, execution_id, verify/renew)."""
    token = _ACTIVE_GPU_CONTEXT.set(ctx)
    try:
        yield
    finally:
        _ACTIVE_GPU_CONTEXT.reset(token)


def get_active_gpu_lease_context() -> GpuLeaseContext | None:
    return _ACTIVE_GPU_CONTEXT.get()


@contextlib.contextmanager
def bind_standalone_benchmark_gpu_context(
    *,
    benchmark_id: str,
    worker_id: str = "standalone-benchmark",
    resource_name: str = "gpu:ollama:0",
    verify_fn: Callable[[GpuLeaseContext, str, str, bool], tuple[bool, str]] | None = None,
) -> Iterator[GpuLeaseContext]:
    """Explicit execution mode & GPU grant for standalone benchmarks (never bypasses official worker mode)."""
    if _OFFICIAL_WORKER_PROCESS:
        raise GpuLeaseOwnershipError(
            "Standalone benchmark GPU context cannot be used inside an official worker process.",
            reason="STANDALONE_FORBIDDEN_IN_OFFICIAL_WORKER",
            operation="bind_standalone_benchmark",
            resource_name=resource_name,
            worker_id=worker_id,
        )
    if not benchmark_id or not benchmark_id.strip():
        raise ValueError("benchmark_id must be a non-empty string for standalone benchmark GPU execution.")
    ctx = GpuLeaseContext(
        mode="standalone_benchmark",
        worker_id=worker_id,
        resource_name=resource_name,
        benchmark_id=benchmark_id.strip(),
        verify_fn=verify_fn,
    )
    with bind_gpu_lease_context(ctx):
        yield ctx


def bind_acquired_gpu_token(token: int, *, model_name: str | None = None) -> None:
    """Bind a newly acquired GPU fencing token onto the active GpuLeaseContext immediately after acquire."""
    ctx = _ACTIVE_GPU_CONTEXT.get()
    if ctx is not None:
        ctx.bind_acquired_token(token, model_name=model_name)


def verify_pg_gpu_lease_owned(
    db: Any,
    *,
    resource_name: str = "gpu:ollama:0",
    worker_id: str,
    fencing_token: int,
) -> tuple[bool, str]:
    """Verify in PostgreSQL that `(resource_name, worker_id, fencing_token)` currently holds an unexpired GPU lease."""
    from sqlalchemy import func, select
    from v3_platform.models import V3GpuLease

    lease = db.get(V3GpuLease, resource_name)
    now_db = db.scalar(select(func.clock_timestamp()))
    if lease is None:
        return False, "GPU_LEASE_ROW_MISSING"
    if lease.holder_worker_id is None:
        return False, "GPU_LEASE_RELEASED"
    if lease.holder_worker_id != worker_id:
        return False, f"GPU_LEASE_HOLDER_MISMATCH:{lease.holder_worker_id}"
    if int(lease.fencing_token) != int(fencing_token):
        return False, f"GPU_LEASE_TOKEN_MISMATCH:expected={fencing_token},actual={lease.fencing_token}"
    if lease.lease_expires_at is None or (now_db is not None and lease.lease_expires_at <= now_db):
        return False, "GPU_LEASE_EXPIRED"
    return True, "OK"


def renew_pg_gpu_lease_fenced(
    db: Any,
    *,
    resource_name: str = "gpu:ollama:0",
    worker_id: str,
    fencing_token: int,
    lease_seconds: int = 300,
) -> tuple[bool, str]:
    """Atomically renew PostgreSQL GPU lease ONLY if `(resource_name, worker_id, fencing_token)` still holds it unexpired."""
    from sqlalchemy import text
    from v3_platform.models import V3GpuLease

    if not worker_id or int(lease_seconds) <= 0:
        return False, "INVALID_RENEW_ARGS"
    row = db.execute(
        text(
            """
            UPDATE v3_gpu_leases
            SET lease_expires_at = clock_timestamp() + make_interval(secs => :secs),
                updated_at = clock_timestamp()
            WHERE resource_name = :r
              AND holder_worker_id = :wid
              AND fencing_token = :tok
              AND lease_expires_at IS NOT NULL
              AND lease_expires_at > clock_timestamp()
            RETURNING fencing_token
            """
        ),
        {
            "r": resource_name,
            "wid": worker_id,
            "tok": int(fencing_token),
            "secs": float(lease_seconds),
        },
    ).fetchone()
    if row is not None:
        return True, "RENEWED"

    # Distinguish cleanly released lease from stolen/expired lease!
    lease = db.get(V3GpuLease, resource_name)
    if lease is not None and lease.holder_worker_id is None and int(lease.fencing_token) == int(fencing_token):
        return False, "ALREADY_RELEASED"
    return False, "GPU_LEASE_RENEWAL_REJECTED"


def gpu_handoff_resource_name(resource_name: str = "gpu:ollama:0") -> str:
    return f"{resource_name}:handoff"


def default_gpu_handoff_quiesce_seconds() -> float:
    try:
        return max(0.05, min(float(os.environ.get("V3_GPU_HANDOFF_QUIESCE_SECONDS", "15.0")), 120.0))
    except ValueError:
        return 15.0


def mark_pg_gpu_handoff_state(
    db: Any,
    *,
    resource_name: str = "gpu:ollama:0",
    state: str,
    worker_id: str,
    fencing_token: int,
    active_model: str | None,
    quiesce_seconds: float | None = None,
) -> bool:
    """Atomically persist cross-process GPU handoff barrier in PostgreSQL `v3_gpu_leases` (`<resource>:handoff`).

    Monotonic fencing invariants (zero DDL):
    - A stale writer (`fencing_token < existing.fencing_token`) is REJECTED (`returns False`) and NEVER overwrites a newer barrier.
    - A new `PENDING_*` operation is ONLY permitted when `holder_worker_id IS NULL` (NO active barrier). Even the
      same fencing token CANNOT overwrite an existing `PENDING_*` or `UNCERTAIN_*` barrier with another `PENDING_*` op.
    - Escalation to `UNCERTAIN_*` is permitted when the row is empty, when a strictly newer token escalates an older
      barrier (dirty takeover), or when the same token escalates its active `PENDING_*` barrier (or idempotently
      re-records the identical `UNCERTAIN_*` holder tag). It can NEVER downgrade `UNCERTAIN_* -> PENDING_*`.
    """
    from sqlalchemy import text

    hr = gpu_handoff_resource_name(resource_name)
    qsec = default_gpu_handoff_quiesce_seconds() if quiesce_seconds is None else max(0.05, float(quiesce_seconds))
    holder_tag = f"{state}:{worker_id}"[:128]
    row = db.execute(
        text(
            """
            INSERT INTO v3_gpu_leases (resource_name, holder_worker_id, active_model, fencing_token, lease_expires_at, updated_at)
            VALUES (:r, :holder, :model, :tok, clock_timestamp() + make_interval(secs => :secs), clock_timestamp())
            ON CONFLICT (resource_name) DO UPDATE
            SET holder_worker_id = EXCLUDED.holder_worker_id,
                active_model = EXCLUDED.active_model,
                fencing_token = EXCLUDED.fencing_token,
                lease_expires_at = GREATEST(
                    COALESCE(v3_gpu_leases.lease_expires_at, clock_timestamp()),
                    clock_timestamp() + make_interval(secs => :secs)
                ),
                updated_at = clock_timestamp()
            WHERE v3_gpu_leases.fencing_token <= EXCLUDED.fencing_token
              AND (
                  (EXCLUDED.holder_worker_id LIKE 'PENDING%' AND v3_gpu_leases.holder_worker_id IS NULL)
                  OR (
                      EXCLUDED.holder_worker_id LIKE 'UNCERTAIN%'
                      AND (
                          v3_gpu_leases.holder_worker_id IS NULL
                          OR v3_gpu_leases.fencing_token < EXCLUDED.fencing_token
                          OR (
                              v3_gpu_leases.fencing_token = EXCLUDED.fencing_token
                              AND (
                                  v3_gpu_leases.holder_worker_id LIKE 'PENDING%'
                                  OR v3_gpu_leases.holder_worker_id = EXCLUDED.holder_worker_id
                              )
                          )
                      )
                  )
              )
            RETURNING fencing_token
            """
        ),
        {
            "r": hr,
            "holder": holder_tag,
            "model": (active_model or "")[:128] or None,
            "tok": int(fencing_token),
            "secs": qsec,
        },
    ).fetchone()
    return row is not None


def clear_pg_gpu_handoff_state(
    db: Any,
    *,
    resource_name: str = "gpu:ollama:0",
    expected_fencing_token: int,
    expected_state: str | None = None,
) -> bool:
    """Conditionally clear PostgreSQL GPU handoff barrier strictly by `expected_fencing_token` (and optional state prefix).

    NEVER performs an unconditional clear and NEVER resets `fencing_token` so stale tokens remain rejected forever.
    """
    from sqlalchemy import text

    if expected_fencing_token is None:
        raise ValueError("clear_pg_gpu_handoff_state requires an explicit expected_fencing_token (unconditional clear forbidden).")
    hr = gpu_handoff_resource_name(resource_name)
    state_like = f"{expected_state}%" if expected_state else ""
    row = db.execute(
        text(
            """
            UPDATE v3_gpu_leases
            SET holder_worker_id = NULL,
                active_model = NULL,
                lease_expires_at = NULL,
                updated_at = clock_timestamp()
            WHERE resource_name = :r
              AND holder_worker_id IS NOT NULL
              AND fencing_token = :tok
              AND (:state_like = '' OR holder_worker_id LIKE :state_like)
            RETURNING fencing_token
            """
        ),
        {"r": hr, "tok": int(expected_fencing_token), "state_like": state_like},
    ).fetchone()
    return row is not None


def read_pg_gpu_handoff_state(
    db: Any,
    *,
    resource_name: str = "gpu:ollama:0",
) -> dict[str, Any] | None:
    """Read cross-process PostgreSQL GPU handoff barrier row.

    Returns `None` ONLY when the DB query succeeds and no active barrier exists (`row is None` or `holder_worker_id IS NULL`).
    Any DB error propagates so callers MUST fail closed (never equating DB error with clean state).
    """
    from sqlalchemy import func, select
    from v3_platform.models import V3GpuLease

    hr = gpu_handoff_resource_name(resource_name)
    row = db.get(V3GpuLease, hr)
    if row is None or not row.holder_worker_id:
        return None
    now_db = db.scalar(select(func.clock_timestamp()))
    remaining_s = 0.0
    if row.lease_expires_at is not None and now_db is not None:
        remaining_s = max(0.0, (row.lease_expires_at - now_db).total_seconds())
    parts = row.holder_worker_id.split(":", 1)
    state = parts[0]
    owner = parts[1] if len(parts) > 1 else row.holder_worker_id
    return {
        "state": state,
        "owner_id": owner,
        "fencing_token": int(row.fencing_token),
        "model_name": row.active_model,
        "remaining_seconds": round(remaining_s, 3),
        "source": "postgres",
    }


def is_pre_dispatch_safe_retry_error(exc: Exception) -> bool:
    """True ONLY for errors that clearly occurred before server execution OR returned an explicit server 5xx response."""
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        return True
    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        return exc.response.status_code in TRANSIENT_HTTP_STATUS_CODES
    return False


def is_post_dispatch_uncertain_error(exc: Exception) -> bool:
    """True for disconnect/timeout/IO failures after dispatch where server-side completion is UNKNOWN (NEVER retry)."""
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        return False
    return isinstance(
        exc,
        (
            httpx.RemoteProtocolError,
            httpx.ReadTimeout,
            httpx.ReadError,
            httpx.WriteTimeout,
            httpx.WriteError,
            httpx.CloseError,
            httpx.TimeoutException,
            ConnectionError,
        ),
    )


def _current_execution_identity() -> tuple[str, int | None, str]:
    """Return `(owner_id, gpu_fencing_token, resource_name)` for the active thread/context."""
    ctx = _ACTIVE_GPU_CONTEXT.get()
    if ctx is not None:
        tok, _, _, _ = ctx.snapshot()
        return f"{ctx.worker_id}:{ctx.execution_id}", tok, ctx.resource_name
    return f"thread:{threading.get_ident()}", None, "gpu:ollama:0"


class GpuHandoffCoordinator:
    """Fail-closed GPU handoff barrier coordinator (in-process + durable PostgreSQL sentinel row).

    Strict Fail-Closed Invariants (Run 5):
    - Durable PG barrier MUST succeed BEFORE returning `op_id` / dispatching any GPU mutation (fail-closed on DB error or stale token).
    - DB read failure MUST fail closed (never returning None as clean).
    - Uncertain barriers NEVER auto-clear based on elapsed time (15s) or empty `/api/ps`; ONLY explicit
      `execute_controlled_gpu_recovery()` with verified recovery proof and conditional CAS clear can open them.
    - DB clear failures NEVER silently report recovery/clean success.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._inflight: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        self._uncertain: dict[tuple[str, str], dict[str, Any]] = {}

    @staticmethod
    def _key(base_url: str, resource_name: str = "gpu:ollama:0") -> tuple[str, str]:
        return (base_url.rstrip("/").lower(), resource_name)

    def reset_for_testing(self) -> None:
        with self._lock:
            self._inflight.clear()
            self._uncertain.clear()

    def begin_operation(
        self,
        *,
        base_url: str,
        kind: Literal["IN_FLIGHT_UNLOAD", "IN_FLIGHT_INFERENCE"],
        model_name: str,
        quiesce_seconds: float | None = None,
    ) -> str:
        owner_id, tok, res_name = _current_execution_identity()
        key = self._key(base_url, res_name)
        op_id = f"op_{uuid4().hex[:12]}"
        qsec = default_gpu_handoff_quiesce_seconds() if quiesce_seconds is None else max(0.05, float(quiesce_seconds))
        pg_pending_state = "PENDING_UNLOAD" if kind == "IN_FLIGHT_UNLOAD" else "PENDING_INFERENCE"

        # Block starting ANY new operation when an active in-process or durable barrier already exists (G01-R5-P0-01).
        existing_barrier = self.inspect_barrier(base_url=base_url, requested_model=model_name)
        if existing_barrier is not None:
            raise GpuHandoffUnsafeError(
                f"Blocked {kind} for {model_name!r}: existing active handoff barrier must be resolved via Controlled Recovery first "
                f"(state={existing_barrier['state']}, pending_model={existing_barrier['model_name']!r}, "
                f"pending_owner={existing_barrier['owner_id']!r}, token={existing_barrier['fencing_token']}, "
                f"source={existing_barrier['source']}).",
                reason=f"HANDOFF_BARRIER_ACTIVE:{existing_barrier['state']}",
                operation=kind,
                model_name=model_name,
                pending_owner_id=str(existing_barrier.get("owner_id") or ""),
                pending_model=existing_barrier.get("model_name"),
                barrier_remaining_seconds=float(existing_barrier.get("remaining_seconds") or 0.0),
            )

        # Durable PG mark MUST succeed BEFORE registering op_id or dispatching HTTP mutation!
        ctx = _ACTIVE_GPU_CONTEXT.get()
        if ctx is not None:
            if ctx.handoff_mark_fn is None and ctx.require_durable_handoff:
                raise GpuHandoffUnsafeError(
                    f"Blocked {kind} for {model_name!r}: durable PostgreSQL handoff mark callback is missing.",
                    reason="OFFICIAL_HANDOFF_MARK_CALLBACK_MISSING",
                    operation=kind,
                    model_name=model_name,
                )
            if ctx.handoff_mark_fn is not None:
                try:
                    marked = ctx.handoff_mark_fn(ctx, pg_pending_state, model_name, qsec)
                except Exception as exc:
                    raise GpuHandoffUnsafeError(
                        f"Blocked {kind} for {model_name!r}: durable PostgreSQL barrier mark failed ({type(exc).__name__}: {exc}).",
                        reason="HANDOFF_BARRIER_MARK_FAILED",
                        operation=kind,
                        model_name=model_name,
                    ) from exc
                if marked is False:
                    raise GpuHandoffUnsafeError(
                        f"Blocked {kind} for {model_name!r}: durable PostgreSQL barrier mark rejected (stale token or active uncertain barrier).",
                        reason="HANDOFF_BARRIER_MARK_REJECTED",
                        operation=kind,
                        model_name=model_name,
                    )

        rec = {
            "op_id": op_id,
            "kind": kind,
            "pg_pending_state": pg_pending_state,
            "model_name": model_name,
            "owner_id": owner_id,
            "fencing_token": tok,
            "started_mono": time.monotonic(),
            "quiesce_seconds": qsec,
        }
        with self._lock:
            self._inflight.setdefault(key, {})[op_id] = rec
        return op_id

    def end_operation_clean(
        self,
        *,
        base_url: str,
        op_id: str,
        clear_pg: bool = True,
        expected_state_prefix: str | None = None,
    ) -> None:
        owner_id, tok, res_name = _current_execution_identity()
        key = self._key(base_url, res_name)
        popped_rec: dict[str, Any] | None = None
        with self._lock:
            bucket = self._inflight.get(key)
            if bucket is not None:
                popped_rec = bucket.pop(op_id, None)
                if not bucket:
                    self._inflight.pop(key, None)

        effective_state_prefix = expected_state_prefix or (
            str(popped_rec.get("pg_pending_state")) if popped_rec and popped_rec.get("pg_pending_state") else "PENDING_"
        )

        if clear_pg:
            ctx = _ACTIVE_GPU_CONTEXT.get()
            if ctx is not None:
                if ctx.handoff_clear_fn is None and ctx.require_durable_handoff:
                    raise GpuHandoffUnsafeError(
                        "Failed to clear durable PostgreSQL handoff barrier: clear callback missing.",
                        reason="OFFICIAL_HANDOFF_CLEAR_CALLBACK_MISSING",
                        operation="end_operation_clean",
                    )
                if ctx.handoff_clear_fn is not None and tok is not None:
                    try:
                        cleared = ctx.handoff_clear_fn(ctx, tok, effective_state_prefix)
                    except Exception as exc:
                        raise GpuHandoffUnsafeError(
                            f"Failed to clear durable PostgreSQL handoff barrier ({type(exc).__name__}: {exc}).",
                            reason="HANDOFF_BARRIER_CLEAR_FAILED",
                            operation="end_operation_clean",
                        ) from exc
                    if cleared is False:
                        raise GpuHandoffUnsafeError(
                            f"Durable PostgreSQL handoff barrier clear rejected for token={tok}, expected_state={effective_state_prefix} (stale or mismatched/escalated).",
                            reason="HANDOFF_BARRIER_CLEAR_REJECTED",
                            operation="end_operation_clean",
                        )

    def end_operation_uncertain(
        self,
        *,
        base_url: str,
        op_id: str,
        state: str,
        model_name: str,
        reason: str,
        quiesce_seconds: float | None = None,
    ) -> None:
        owner_id, tok, res_name = _current_execution_identity()
        key = self._key(base_url, res_name)
        qsec = default_gpu_handoff_quiesce_seconds() if quiesce_seconds is None else max(0.05, float(quiesce_seconds))
        now_m = time.monotonic()
        with self._lock:
            bucket = self._inflight.get(key)
            if bucket is not None:
                bucket.pop(op_id, None)
                if not bucket:
                    self._inflight.pop(key, None)
            prev = self._uncertain.get(key)
            until = now_m + qsec
            if prev is not None and prev.get("barrier_until_mono", 0.0) > until:
                until = float(prev["barrier_until_mono"])
            self._uncertain[key] = {
                "state": state,
                "model_name": model_name,
                "owner_id": owner_id,
                "fencing_token": tok,
                "reason": reason[:240],
                "barrier_until_mono": until,
                "source": "in_process",
            }
        ctx = _ACTIVE_GPU_CONTEXT.get()
        if ctx is not None and ctx.handoff_mark_fn is not None:
            try:
                ctx.handoff_mark_fn(ctx, state, model_name, qsec)
            except Exception as exc:
                logger.error(
                    "gpu_handoff_uncertain_pg_escalate_failed",
                    state=state,
                    model=model_name,
                    error=f"{type(exc).__name__}: {exc}"[:240],
                )
                # Note: pre-dispatch PENDING_* row is ALREADY durable in PostgreSQL and stays blocking!

    def clear_controlled_in_process(
        self,
        *,
        base_url: str,
        resource_name: str = "gpu:ollama:0",
        expected_fencing_token: int | None = None,
        expected_state: str | None = None,
    ) -> None:
        """Clear ONLY the matching in-process uncertain barrier after verified Controlled Recovery + PG CAS clear."""
        key = self._key(base_url, resource_name)
        with self._lock:
            unc = self._uncertain.get(key)
            if unc is not None:
                if expected_fencing_token is not None and unc.get("fencing_token") is not None:
                    if int(unc["fencing_token"]) != int(expected_fencing_token):
                        raise GpuHandoffUnsafeError(
                            f"Controlled recovery CAS mismatch on in-process barrier token: expected={expected_fencing_token}, actual={unc['fencing_token']}.",
                            reason="CONTROLLED_RECOVERY_TOKEN_MISMATCH",
                        )
                if expected_state and not str(unc.get("state") or "").startswith(expected_state):
                    raise GpuHandoffUnsafeError(
                        f"Controlled recovery CAS mismatch on in-process barrier state: expected={expected_state}, actual={unc.get('state')}.",
                        reason="CONTROLLED_RECOVERY_STATE_MISMATCH",
                    )
                self._uncertain.pop(key, None)

    def inspect_barrier(self, *, base_url: str, requested_model: str) -> dict[str, Any] | None:
        """Inspect in-process AND PostgreSQL barriers; fails closed on DB read error or missing official callback."""
        owner_id, tok, res_name = _current_execution_identity()
        key = self._key(base_url, res_name)
        now_m = time.monotonic()

        with self._lock:
            bucket = self._inflight.get(key) or {}
            for rec in bucket.values():
                same_owner = rec["owner_id"] == owner_id and rec["fencing_token"] == tok
                if same_owner:
                    continue
                if rec["kind"] == "IN_FLIGHT_UNLOAD":
                    return {
                        "blocking": True,
                        "state": "IN_FLIGHT_UNLOAD",
                        "owner_id": rec["owner_id"],
                        "fencing_token": rec["fencing_token"],
                        "model_name": rec["model_name"],
                        "remaining_seconds": round(max(0.0, rec["quiesce_seconds"] - (now_m - rec["started_mono"])), 3),
                        "source": "in_process",
                    }
                if rec["kind"] == "IN_FLIGHT_INFERENCE" and rec["model_name"] == requested_model:
                    return {
                        "blocking": True,
                        "state": "IN_FLIGHT_SAME_MODEL_INFERENCE",
                        "owner_id": rec["owner_id"],
                        "fencing_token": rec["fencing_token"],
                        "model_name": rec["model_name"],
                        "remaining_seconds": round(max(0.0, rec["quiesce_seconds"] - (now_m - rec["started_mono"])), 3),
                        "source": "in_process",
                    }

            unc = self._uncertain.get(key)
            if unc is not None:
                rem = max(0.0, float(unc["barrier_until_mono"]) - now_m)
                return {
                    "blocking": True,  # NEVER auto-clears on elapsed time! Requires Controlled Recovery!
                    "state": unc["state"],
                    "owner_id": unc["owner_id"],
                    "fencing_token": unc["fencing_token"],
                    "model_name": unc["model_name"],
                    "remaining_seconds": round(rem, 3),
                    "source": "in_process",
                }

        ctx = _ACTIVE_GPU_CONTEXT.get()
        if ctx is not None:
            if ctx.handoff_read_fn is None and ctx.require_durable_handoff:
                raise GpuHandoffUnsafeError(
                    f"Blocked GPU operation for {requested_model!r}: durable PostgreSQL handoff read callback is missing.",
                    reason="OFFICIAL_HANDOFF_READ_CALLBACK_MISSING",
                    model_name=requested_model,
                )
            if ctx.handoff_read_fn is not None:
                try:
                    pg_state = ctx.handoff_read_fn(ctx)
                except Exception as exc:
                    raise GpuHandoffUnsafeError(
                        f"Blocked GPU operation for {requested_model!r}: PostgreSQL handoff barrier read failed ({type(exc).__name__}: {exc}).",
                        reason="HANDOFF_BARRIER_READ_FAILED",
                        model_name=requested_model,
                    ) from exc
                if pg_state is not None:
                    pg_tok = pg_state.get("fencing_token")
                    pg_st = str(pg_state.get("state") or "UNCERTAIN")
                    # Even if quiescence elapsed (remaining_seconds == 0.0), barrier remains STRICTLY BLOCKING until Controlled Recovery!
                    return {
                        "blocking": True,
                        "state": pg_st,
                        "owner_id": pg_state.get("owner_id"),
                        "fencing_token": pg_tok,
                        "model_name": pg_state.get("model_name"),
                        "remaining_seconds": round(float(pg_state.get("remaining_seconds") or 0.0), 3),
                        "source": "postgres",
                    }
        return None


GLOBAL_GPU_HANDOFF_COORDINATOR = GpuHandoffCoordinator()


def assert_gpu_handoff_safe(
    *,
    base_url: str,
    requested_model: str,
    operation: str,
) -> None:
    """Strictly fail-closed GPU handoff guard (Run 5).

    Blocks ANY GPU operation (same-model OR different-model) whenever:
    - Another execution has an active `IN_FLIGHT_UNLOAD` or `IN_FLIGHT_SAME_MODEL_INFERENCE`, OR
    - Any `UNCERTAIN_*` or unresolved `PENDING_*` barrier exists (EVEN IF 15s elapsed and `/api/ps` is empty!), OR
    - PostgreSQL barrier read fails.
    NEVER performs automatic recovery; requires explicit `execute_controlled_gpu_recovery()`.
    """
    barrier = GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url=base_url, requested_model=requested_model)
    if barrier is None:
        return
    raise GpuHandoffUnsafeError(
        f"Blocked GPU {operation} for {requested_model!r}: durable handoff barrier active — Controlled Manual Recovery required "
        f"(state={barrier['state']}, pending_model={barrier['model_name']!r}, "
        f"pending_owner={barrier['owner_id']!r}, token={barrier['fencing_token']}, "
        f"quiesce_hint_remaining_s={barrier['remaining_seconds']}, source={barrier['source']}).",
        reason=f"HANDOFF_BARRIER_ACTIVE:{barrier['state']}",
        operation=operation,
        model_name=requested_model,
        pending_owner_id=str(barrier.get("owner_id") or ""),
        pending_model=barrier.get("model_name"),
        barrier_remaining_seconds=float(barrier.get("remaining_seconds") or 0.0),
    )


def assert_or_recover_gpu_handoff(
    *,
    base_url: str,
    requested_model: str,
    operation: str,
    probe_models_fn: Callable[[], list[dict[str, Any]]] | None = None,
    unload_model_fn: Callable[[str], bool] | None = None,
) -> bool:
    """Fail-closed alias retained for API compatibility: NEVER auto-recovers on elapsed time or empty `/api/ps`."""
    assert_gpu_handoff_safe(base_url=base_url, requested_model=requested_model, operation=operation)
    return False


def execute_controlled_gpu_recovery(
    *,
    proof: ControlledRecoveryProof,
    base_url: str,
    probe_models_fn: Callable[[], list[dict[str, Any]]],
    resource_name: str = "gpu:ollama:0",
    db: Any | None = None,
    clear_pg_fn: Callable[[int, str], bool] | None = None,
    check_active_lease_free_fn: Callable[[], bool] | None = None,
) -> ControlledRecoveryResult:
    """Controlled manual recovery procedure to conditionally clear a durable GPU handoff barrier.

    Verifies ALL operator preconditions BEFORE clearing:
    1. Old workers quiesced (`old_workers_quiesced=True`) and main GPU lease has no active holder.
    2. Controlled runtime reset verified (`ollama_runtime_reset_verified=True`, `current_ollama_instance_id != previous_ollama_instance_id`).
    3. New Ollama instance healthy (`ollama_healthy=True`) and model digests match expected baseline.
    4. Live `/api/ps` probe succeeds and confirms empty residency (`[]`).
    5. Conditional PostgreSQL CAS clear (`expected_fencing_token` + `expected_state`) succeeds (NEVER swallows failure!).
    """
    if not proof.old_workers_quiesced:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: old workers must be quiesced/stopped first.",
            reason="CONTROLLED_RECOVERY_WORKERS_NOT_QUIESCED",
            operation="controlled_recovery",
        )
    if not proof.ollama_runtime_reset_verified:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: Ollama runtime reset/isolation has not been verified.",
            reason="CONTROLLED_RECOVERY_RESET_NOT_VERIFIED",
            operation="controlled_recovery",
        )
    prev_instance_id = (proof.previous_ollama_instance_id or "").strip()
    curr_instance_id = (proof.current_ollama_instance_id or "").strip()
    if not prev_instance_id:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: previous_ollama_instance_id is required and must be non-empty.",
            reason="CONTROLLED_RECOVERY_MISSING_PREVIOUS_INSTANCE",
            operation="controlled_recovery",
        )
    if not curr_instance_id:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: current_ollama_instance_id is required and must be non-empty.",
            reason="CONTROLLED_RECOVERY_MISSING_CURRENT_INSTANCE",
            operation="controlled_recovery",
        )
    if prev_instance_id == curr_instance_id:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: current_ollama_instance_id matches previous_ollama_instance_id (old runtime still running).",
            reason="CONTROLLED_RECOVERY_SAME_OLLAMA_INSTANCE",
            operation="controlled_recovery",
        )
    if not proof.ollama_healthy:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: Ollama health check has not passed.",
            reason="CONTROLLED_RECOVERY_OLLAMA_UNHEALTHY",
            operation="controlled_recovery",
        )
    if not proof.expected_model_digests:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: expected_model_digests must not be empty; both frozen baseline models are required.",
            reason="CONTROLLED_RECOVERY_EMPTY_EXPECTED_DIGESTS",
            operation="controlled_recovery",
        )
    missing_expected = sorted(set(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS) - set(proof.expected_model_digests))
    if missing_expected:
        raise GpuHandoffUnsafeError(
            f"Controlled recovery rejected: expected_model_digests missing required baseline model(s): {missing_expected}.",
            reason="CONTROLLED_RECOVERY_MISSING_BASELINE_MODEL",
            operation="controlled_recovery",
            model_name=missing_expected[0],
        )
    extra_expected = sorted(set(proof.expected_model_digests) - set(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS))
    if extra_expected:
        raise GpuHandoffUnsafeError(
            f"Controlled recovery rejected: expected_model_digests contains unexpected model(s) outside frozen baseline: {extra_expected}.",
            reason="CONTROLLED_RECOVERY_EXPECTED_DIGEST_NOT_BASELINE",
            operation="controlled_recovery",
            model_name=extra_expected[0],
        )
    for model_name, baseline_digest in FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS.items():
        supplied_expected = (proof.expected_model_digests.get(model_name) or "").strip()
        if supplied_expected != baseline_digest:
            raise GpuHandoffUnsafeError(
                f"Controlled recovery rejected: expected digest for {model_name!r} does not match frozen baseline "
                f"(baseline={baseline_digest}, expected={supplied_expected}).",
                reason="CONTROLLED_RECOVERY_EXPECTED_DIGEST_NOT_BASELINE",
                operation="controlled_recovery",
                model_name=model_name,
            )
        actual_digest = (proof.verified_model_digests.get(model_name) or "").strip()
        if actual_digest != baseline_digest:
            raise GpuHandoffUnsafeError(
                f"Controlled recovery rejected: model digest mismatch for {model_name!r} (expected={baseline_digest}, actual={actual_digest}).",
                reason="CONTROLLED_RECOVERY_DIGEST_MISMATCH",
                operation="controlled_recovery",
                model_name=model_name,
            )

    # Verify main GPU lease row has no active unexpired holder!
    if check_active_lease_free_fn is not None:
        if not check_active_lease_free_fn():
            raise GpuHandoffUnsafeError(
                "Controlled recovery rejected: active GPU lease is still held by a worker.",
                reason="CONTROLLED_RECOVERY_LEASE_STILL_HELD",
                operation="controlled_recovery",
            )
    elif db is not None:
        from sqlalchemy import func, select
        from v3_platform.models import V3GpuLease

        active_row = db.get(V3GpuLease, resource_name)
        now_db = db.scalar(select(func.clock_timestamp()))
        if (
            active_row is not None
            and active_row.holder_worker_id is not None
            and active_row.lease_expires_at is not None
            and (now_db is None or active_row.lease_expires_at > now_db)
        ):
            raise GpuHandoffUnsafeError(
                f"Controlled recovery rejected: GPU lease {resource_name!r} is still actively held by {active_row.holder_worker_id!r}.",
                reason="CONTROLLED_RECOVERY_LEASE_STILL_HELD",
                operation="controlled_recovery",
            )

    # Verify live /api/ps is healthy and empty (`[]`)
    try:
        running = probe_models_fn()
        resident = sorted({extract_ollama_model_name(m) for m in running})
    except Exception as exc:
        raise GpuHandoffUnsafeError(
            f"Controlled recovery rejected: live /api/ps verification failed ({type(exc).__name__}: {exc}).",
            reason="CONTROLLED_RECOVERY_PS_PROBE_FAILED",
            operation="controlled_recovery",
        ) from exc
    if resident:
        raise GpuHandoffUnsafeError(
            f"Controlled recovery rejected: Ollama still reports resident models: {resident}.",
            reason="CONTROLLED_RECOVERY_MODELS_STILL_RESIDENT",
            operation="controlled_recovery",
            pending_model=resident[0],
        )

    # Conditional durable PG clear (MUST succeed — NEVER swallow error or False!)
    if clear_pg_fn is not None:
        try:
            ok = clear_pg_fn(proof.expected_barrier_token, proof.expected_barrier_state)
        except Exception as exc:
            raise GpuHandoffUnsafeError(
                f"Controlled recovery failed: durable PostgreSQL barrier clear raised {type(exc).__name__}: {exc}",
                reason="CONTROLLED_RECOVERY_CLEAR_FAILED",
                operation="controlled_recovery",
            ) from exc
        if not ok:
            raise GpuHandoffUnsafeError(
                f"Controlled recovery failed: conditional PostgreSQL barrier clear matched 0 rows (expected token={proof.expected_barrier_token}, state={proof.expected_barrier_state}).",
                reason="CONTROLLED_RECOVERY_CLEAR_CAS_MISMATCH",
                operation="controlled_recovery",
            )
    elif db is not None:
        try:
            ok = clear_pg_gpu_handoff_state(
                db,
                resource_name=resource_name,
                expected_fencing_token=proof.expected_barrier_token,
                expected_state=proof.expected_barrier_state,
            )
        except Exception as exc:
            raise GpuHandoffUnsafeError(
                f"Controlled recovery failed: durable PostgreSQL barrier clear raised {type(exc).__name__}: {exc}",
                reason="CONTROLLED_RECOVERY_CLEAR_FAILED",
                operation="controlled_recovery",
            ) from exc
        if not ok:
            raise GpuHandoffUnsafeError(
                f"Controlled recovery failed: conditional PostgreSQL barrier clear matched 0 rows (expected token={proof.expected_barrier_token}, state={proof.expected_barrier_state}).",
                reason="CONTROLLED_RECOVERY_CLEAR_CAS_MISMATCH",
                operation="controlled_recovery",
            )

    # Clear matching in-process barrier ONLY AFTER durable PG clear succeeded!
    GLOBAL_GPU_HANDOFF_COORDINATOR.clear_controlled_in_process(
        base_url=base_url,
        resource_name=resource_name,
        expected_fencing_token=proof.expected_barrier_token,
        expected_state=proof.expected_barrier_state,
    )
    logger.info(
        "gpu_handoff_controlled_recovery_completed",
        resource_name=resource_name,
        operator_id=proof.operator_id,
        cleared_barrier_token=proof.expected_barrier_token,
        cleared_barrier_state=proof.expected_barrier_state,
        current_ollama_instance_id=proof.current_ollama_instance_id,
    )
    return ControlledRecoveryResult(
        recovered=True,
        resource_name=resource_name,
        cleared_barrier_token=proof.expected_barrier_token,
        cleared_barrier_state=proof.expected_barrier_state,
        current_ollama_instance_id=proof.current_ollama_instance_id,
        verified_empty_ps=True,
        operator_id=proof.operator_id,
        reason=proof.reason,
    )


def check_gpu_ownership(
    operation: str,
    model_name: str,
    *,
    allow_cancelled_cleanup: bool = False,
    renew_if_needed: bool = False,
) -> tuple[bool, str]:
    """Unified fail-closed GPU ownership check for load, inference, unload, retry, error & cancel cleanup."""
    owner_pred = _ACTIVE_GPU_OWNERSHIP_CHECK.get()
    if owner_pred is not None:
        try:
            if not owner_pred(model_name):
                return False, "GPU_OWNERSHIP_PREDICATE_DENIED"
        except Exception as exc:
            return False, f"GPU_OWNERSHIP_PREDICATE_ERROR:{type(exc).__name__}"

    ctx = _ACTIVE_GPU_CONTEXT.get()
    if ctx is not None:
        if ctx.mode == "official_worker":
            tok, _active_model, last_renewed, lost_reason = ctx.snapshot()
            if tok is None:
                return False, "GPU_LEASE_NOT_ACQUIRED"
            if lost_reason is not None:
                return False, lost_reason
            if ctx.verify_fn is None:
                return False, "OFFICIAL_GPU_VERIFIER_MISSING"
            try:
                ok, reason = ctx.verify_fn(ctx, operation, model_name, allow_cancelled_cleanup)
            except Exception as exc:
                return False, f"GPU_VERIFY_ERROR:{type(exc).__name__}"
            if not ok:
                if reason != "JOB_CANCELLED":
                    ctx.mark_token_lost(tok, reason)
                return False, reason
            if renew_if_needed and ctx.renew_fn is not None:
                renew_every = max(0.25, float(ctx.lease_seconds) / 3.0)
                if (time.monotonic() - last_renewed) >= renew_every:
                    try:
                        rok, rreason = ctx.renew_fn(ctx)
                    except Exception as exc:
                        return False, f"GPU_RENEW_ERROR:{type(exc).__name__}"
                    if not rok:
                        ctx.mark_token_lost(tok, rreason)
                        return False, rreason
                    ctx.touch_renewed()
            return True, "OK"

        # Explicit standalone_benchmark execution mode
        if _OFFICIAL_WORKER_PROCESS:
            return False, "STANDALONE_FORBIDDEN_IN_OFFICIAL_WORKER"
        if ctx.verify_fn is not None:
            try:
                return ctx.verify_fn(ctx, operation, model_name, allow_cancelled_cleanup)
            except Exception as exc:
                return False, f"BENCHMARK_VERIFY_ERROR:{type(exc).__name__}"
        return True, "STANDALONE_BENCHMARK_GRANT"

    # No GpuLeaseContext bound: fail closed inside official worker execution or when job abort_check / strict env is active!
    if owner_pred is None:
        require_env = os.environ.get("V3_REQUIRE_GPU_LEASE_OWNERSHIP", "").strip().lower() in ("1", "true", "yes")
        if _OFFICIAL_WORKER_PROCESS or _ACTIVE_ABORT_CHECK.get() is not None or require_env:
            return False, "MISSING_OFFICIAL_GPU_OWNERSHIP_CONTEXT"
    return True, "OK"


def assert_gpu_ownership(
    operation: str,
    model_name: str,
    *,
    allow_cancelled_cleanup: bool = False,
    renew_if_needed: bool = False,
) -> None:
    """Assert unified GPU ownership or raise typed GpuLeaseOwnershipError."""
    ok, reason = check_gpu_ownership(
        operation,
        model_name,
        allow_cancelled_cleanup=allow_cancelled_cleanup,
        renew_if_needed=renew_if_needed,
    )
    if not ok:
        ctx = _ACTIVE_GPU_CONTEXT.get()
        tok = ctx.snapshot()[0] if ctx is not None else None
        raise GpuLeaseOwnershipError(
            f"GPU ownership check failed during {operation} for model {model_name!r}: {reason}",
            reason=reason,
            operation=operation,
            model_name=model_name,
            resource_name=ctx.resource_name if ctx is not None else "gpu:ollama:0",
            worker_id=ctx.worker_id if ctx is not None else None,
            gpu_fencing_token=tok,
            job_id=ctx.job_id if ctx is not None else None,
            execution_id=ctx.execution_id if ctx is not None else None,
        )


def extract_ollama_model_name(entry: Any) -> str:
    """Strictly extract and validate an Ollama `/api/ps` model entry identifier; raise on missing/blank/non-string."""
    if not isinstance(entry, dict):
        raise OllamaRuntimeProbeError(
            "Malformed Ollama /api/ps JSON: each entry in 'models' must be an object.",
            error_code="MALFORMED_RESPONSE",
        )
    has_name = "name" in entry and entry["name"] is not None
    has_model = "model" in entry and entry["model"] is not None
    if has_name and (not isinstance(entry["name"], str) or not entry["name"].strip()):
        raise OllamaRuntimeProbeError(
            "Malformed Ollama /api/ps JSON: model entry field 'name' must be a non-empty string.",
            error_code="MALFORMED_RESPONSE",
        )
    if has_model and (not isinstance(entry["model"], str) or not entry["model"].strip()):
        raise OllamaRuntimeProbeError(
            "Malformed Ollama /api/ps JSON: model entry field 'model' must be a non-empty string.",
            error_code="MALFORMED_RESPONSE",
        )
    ident = (entry["name"] if has_name else (entry["model"] if has_model else "")).strip()
    if not ident:
        raise OllamaRuntimeProbeError(
            "Malformed Ollama /api/ps JSON: model entry missing valid identifier ('name' or 'model').",
            error_code="MALFORMED_RESPONSE",
        )
    return ident


def parse_ollama_ps_payload(payload: Any) -> list[dict[str, Any]]:
    """Strictly validate Ollama `/api/ps` JSON response; reject missing/malformed entries with OllamaRuntimeProbeError."""
    if not isinstance(payload, dict) or "models" not in payload or not isinstance(payload["models"], list):
        raise OllamaRuntimeProbeError(
            "Malformed Ollama /api/ps JSON: expected object with list field 'models'.",
            error_code="MALFORMED_RESPONSE",
        )
    validated: list[dict[str, Any]] = []
    for item in payload["models"]:
        extract_ollama_model_name(item)
        validated.append(item)
    return validated


def process_rss_mib() -> float:
    """Return current process resident set size (MiB) without external dependencies."""
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return round(int(parts[1]) / 1024.0, 2)
    except Exception:
        pass
    try:
        import psutil  # type: ignore

        return round(psutil.Process(os.getpid()).memory_info().rss / (1024.0 * 1024.0), 2)
    except Exception:
        return 0.0


def trim_process_memory() -> tuple[float, float]:
    """Run garbage collection and Linux glibc `malloc_trim(0)`; returns `(rss_before_mib, rss_after_mib)`."""
    before = process_rss_mib()
    gc.collect()
    try:
        libc = ctypes.CDLL("libc.so.6")
        libc.malloc_trim(0)
    except Exception:
        pass
    after = process_rss_mib()
    return before, after


def configure_cpu_threads(num_threads: int = 4) -> int:
    """Cap BLAS/OpenMP/PyTorch CPU thread pools to prevent per-thread glibc malloc arena bloat."""
    bounded = max(1, min(int(num_threads), 8))
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ["OMP_NUM_THREADS"] = str(bounded)
    os.environ["OPENBLAS_NUM_THREADS"] = str(bounded)
    os.environ["MKL_NUM_THREADS"] = str(bounded)
    os.environ["NUMEXPR_NUM_THREADS"] = str(bounded)
    try:
        import torch  # type: ignore

        if torch.get_num_threads() != bounded:
            torch.set_num_threads(bounded)
        try:
            if torch.get_num_interop_threads() > min(2, bounded):
                torch.set_num_interop_threads(min(2, bounded))
        except RuntimeError:
            pass
    except Exception:
        pass
    return bounded


class ResourceEnvelopePolicy(BaseModel):
    """Authoritative G01 resource runtime envelope contract for 6 GiB VRAM / ~16 GiB RAM Demo hosts."""

    policy: SchedulingPolicy = "sequential_stage_unload"
    max_loaded_gpu_models: int = 1
    ollama_num_parallel: int = 1
    ollama_num_ctx: int = 4096
    ollama_keep_alive: str = "30s"
    ollama_timeout_seconds: float = 180.0
    ollama_unload_timeout_seconds: float = 15.0
    ollama_max_retries: int = 2
    ollama_retry_backoff_seconds: float = 2.0
    cpu_model_threads: int = 4
    cpu_model_ttl_seconds: float = 90.0
    release_cpu_models_after_stage: bool = True
    worker_max_concurrency: int = 1
    max_batch_size: int = 5
    gpu_lease_seconds: int = 300
    gpu_lease_wait_seconds: float = 180.0
    backpressure_rss_mib: int = 0

    @model_validator(mode="before")
    @classmethod
    def _reject_infeasible_policies(cls, data: Any) -> Any:
        if isinstance(data, dict):
            raw_policy = str(data.get("policy") or "sequential_stage_unload")
            if raw_policy in INFEASIBLE_POLICIES:
                raise ValueError(INFEASIBLE_POLICIES[raw_policy])
        return data

    @model_validator(mode="after")
    def _validate_envelope_bounds(self) -> "ResourceEnvelopePolicy":
        if self.max_loaded_gpu_models != 1:
            raise ValueError("Demo 6 GiB VRAM envelope requires max_loaded_gpu_models == 1.")
        if self.ollama_num_parallel != 1:
            raise ValueError("Demo 6 GiB VRAM envelope requires ollama_num_parallel == 1.")
        if not (2048 <= self.ollama_num_ctx <= 8192):
            raise ValueError("ollama_num_ctx must remain bounded within [2048, 8192].")
        if not (0 <= self.ollama_max_retries <= 3):
            raise ValueError("ollama_max_retries must remain bounded within [0, 3].")
        if not (0.0 <= self.ollama_retry_backoff_seconds <= 30.0):
            raise ValueError("ollama_retry_backoff_seconds must remain bounded within [0, 30].")
        if not (10.0 <= self.ollama_timeout_seconds <= 600.0):
            raise ValueError("ollama_timeout_seconds must remain bounded within [10, 600].")
        if not (1.0 <= self.ollama_unload_timeout_seconds <= 60.0):
            raise ValueError("ollama_unload_timeout_seconds must remain bounded within [1, 60].")
        if not (1 <= self.cpu_model_threads <= 8):
            raise ValueError("cpu_model_threads must remain bounded within [1, 8].")
        if self.worker_max_concurrency != 1:
            raise ValueError("Demo profile requires worker_max_concurrency == 1 (serial GPU/CPU stages).")
        if not (1 <= self.max_batch_size <= 20):
            raise ValueError("max_batch_size must remain bounded within [1, 20].")
        if self.policy == "sequential_stage_unload" and not self.release_cpu_models_after_stage:
            raise ValueError("sequential_stage_unload policy requires release_cpu_models_after_stage=True.")
        return self


def is_transient_transport_error(exc: Exception) -> bool:
    """Return True strictly for transient network/disconnect/5xx errors eligible for bounded retry."""
    if isinstance(
        exc,
        (
            httpx.TimeoutException,
            httpx.ConnectError,
            httpx.ReadError,
            httpx.WriteError,
            httpx.RemoteProtocolError,
            httpx.CloseError,
            ConnectionError,
        ),
    ):
        return True
    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        return exc.response.status_code in TRANSIENT_HTTP_STATUS_CODES
    return False


def run_with_bounded_retry(
    operation: Callable[[], _T],
    *,
    max_retries: int = 2,
    backoff_seconds: float = 2.0,
    total_timeout_seconds: float | None = None,
    abort_check: Callable[[], None] | None = None,
    operation_name: str = "ollama_call",
    sleep_fn: Callable[[float], None] | None = None,
    clock_fn: Callable[[], float] | None = None,
) -> tuple[_T, int]:
    """Execute `operation` with bounded exponential backoff on transient errors only.

    Enforces:
    - Non-transient errors (ValueError, JSON errors, HTTP 4xx, residency/ownership/fencing errors) never retry.
    - `total_timeout_seconds` caps cumulative elapsed time across attempts and backoff sleeps.
    - `abort_check` is polled before every attempt and in <=0.1s slices during backoff sleep.
    """
    now_fn = (lambda: time.monotonic()) if clock_fn is None else clock_fn
    wait_fn = (lambda s: time.sleep(s)) if sleep_fn is None else sleep_fn
    use_sliced_sleep = sleep_fn is None or sleep_fn is time.sleep
    bounded_retries = max(0, min(int(max_retries), 3))
    base_delay = max(0.0, float(backoff_seconds))
    deadline = (now_fn() + max(0.0, float(total_timeout_seconds))) if total_timeout_seconds is not None else None
    attempt = 0
    while True:
        if abort_check is not None:
            abort_check()
        if deadline is not None and now_fn() >= deadline:
            raise httpx.TimeoutException(f"Total timeout budget exhausted before {operation_name} attempt {attempt + 1}.")
        try:
            return operation(), attempt
        except Exception as exc:
            if attempt >= bounded_retries or not is_transient_transport_error(exc):
                raise
            if deadline is not None:
                remaining = deadline - now_fn()
                if remaining <= 0.0:
                    raise
                delay = round(min(base_delay * (2**attempt), max(0.0, remaining)), 3)
            else:
                delay = round(base_delay * (2**attempt), 3)
            attempt += 1
            logger.warning(
                "bounded_retry_scheduled",
                operation=operation_name,
                retry_attempt=attempt,
                max_retries=bounded_retries,
                delay_seconds=delay,
                error_type=type(exc).__name__,
                error=str(exc)[:240],
            )
            if abort_check is not None:
                abort_check()
            if delay > 0:
                if abort_check is not None and use_sliced_sleep:
                    end_sleep = now_fn() + delay
                    while True:
                        abort_check()
                        if deadline is not None and now_fn() >= deadline:
                            raise
                        rem = end_sleep - now_fn()
                        if rem <= 0.0:
                            break
                        wait_fn(min(0.1, rem))
                else:
                    wait_fn(delay)
            if abort_check is not None:
                abort_check()
            if deadline is not None and now_fn() >= deadline:
                raise


class CpuModelResidencyManager:
    """Thread-safe lazy/bounded CPU model residency controller for BGE-M3 and BGE-reranker-v2-m3."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._lock = threading.Lock()
        self._clock = clock
        self._entries: dict[str, tuple[Any, float]] = {}
        self.acquire_count: int = 0
        self.reuse_count: int = 0
        self.release_count: int = 0

    def acquire(
        self,
        key: str,
        factory: Callable[[], Any],
        *,
        policy: SchedulingPolicy = "sequential_stage_unload",
        ttl_seconds: float = 90.0,
        cpu_threads: int = 4,
    ) -> Any:
        configure_cpu_threads(cpu_threads)
        now = self._clock()
        with self._lock:
            self.acquire_count += 1
            if policy == "bounded_residency" and ttl_seconds > 0 and key in self._entries:
                instance, loaded_at = self._entries[key]
                if (now - loaded_at) < ttl_seconds:
                    self.reuse_count += 1
                    self._entries[key] = (instance, now)
                    return instance
                self._clear_model_ref(instance)
                self._entries.pop(key, None)

            instance = factory()
            self._entries[key] = (instance, now)
            return instance

    @staticmethod
    def _clear_model_ref(instance: Any) -> None:
        if instance is None:
            return
        if hasattr(instance, "_model"):
            try:
                setattr(instance, "_model", None)
            except Exception:
                pass

    def evict_expired(self, *, ttl_seconds: float = 90.0) -> int:
        now = self._clock()
        evicted = 0
        with self._lock:
            for key in list(self._entries.keys()):
                instance, loaded_at = self._entries[key]
                if ttl_seconds <= 0 or (now - loaded_at) >= ttl_seconds:
                    self._clear_model_ref(instance)
                    self._entries.pop(key, None)
                    evicted += 1
            if evicted:
                self.release_count += evicted
        if evicted:
            before, after = trim_process_memory()
            logger.info(
                "cpu_models_expired_evicted",
                evicted=evicted,
                rss_before_mib=before,
                rss_after_mib=after,
            )
        return evicted

    def release_all(self, *, reason: str = "stage_complete") -> dict[str, Any]:
        released_keys: list[str] = []
        with self._lock:
            for key, (instance, _loaded_at) in list(self._entries.items()):
                self._clear_model_ref(instance)
                released_keys.append(key)
            self._entries.clear()
            self.release_count += len(released_keys)
        before, after = trim_process_memory()
        if released_keys:
            logger.info(
                "cpu_models_released",
                reason=reason,
                released_keys=released_keys,
                rss_before_mib=before,
                rss_after_mib=after,
            )
        return {
            "reason": reason,
            "released_keys": released_keys,
            "rss_before_mib": before,
            "rss_after_mib": after,
        }

    def active_keys(self) -> list[str]:
        with self._lock:
            return sorted(self._entries.keys())


GLOBAL_CPU_RESIDENCY_MANAGER = CpuModelResidencyManager()


class ModelRuntimeController(Protocol):
    def load_model(self, model_name: str, *, num_ctx: int = 4096) -> None: ...

    def unload_model(self, model_name: str) -> None: ...


class StageExecutionLog(BaseModel):
    stage: str  # "GENERATION_STAGE_A" | "EVALUATION_STAGE_B"
    model_name: str
    items_processed: int
    duration_ms: float
    unloaded_cleanly: bool = True
    unload_status: UnloadStatus = "VERIFIED_UNLOADED"
    unload_latency_ms: float = 0.0
    residual_models: list[str] | None = Field(default_factory=list)
    policy: str = "sequential_stage_unload"


class SequentialBatchResult(BaseModel):
    generated_count: int
    evaluated_count: int
    model_swaps: int
    stage_logs: list[StageExecutionLog] = Field(default_factory=list)
    policy: str = "sequential_stage_unload"
    max_concurrent_models_observed: int = 0


class OllamaModelRuntimeController:
    """Real Ollama HTTP runtime controller with fail-closed `/api/ps` verification and total deadline."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: float = 30.0,
        unload_timeout_seconds: float = 15.0,
        keep_alive: str = "30s",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.unload_timeout_seconds = unload_timeout_seconds
        self.keep_alive = keep_alive
        self.last_unload_outcome: UnloadOutcome | None = None

    def probe_running_models(self, *, timeout_sec: float | None = None) -> OllamaProbeResult:
        t0 = perf_counter()
        eff_timeout = min(10.0, self.timeout_seconds) if timeout_sec is None else max(0.05, float(timeout_sec))
        try:
            with httpx.Client(timeout=eff_timeout) as client:
                resp = client.get(f"{self.base_url}/api/ps")
                resp.raise_for_status()
                models = parse_ollama_ps_payload(resp.json())
            return OllamaProbeResult(
                status="OK",
                models=models,
                latency_ms=round((perf_counter() - t0) * 1000.0, 2),
            )
        except OllamaRuntimeProbeError as exc:
            return OllamaProbeResult(
                status="ERROR",
                models=None,
                error_type=type(exc).__name__,
                error_code=exc.error_code,
                error_detail=str(exc)[:240],
                latency_ms=round((perf_counter() - t0) * 1000.0, 2),
            )
        except httpx.TimeoutException as exc:
            return OllamaProbeResult(
                status="ERROR",
                models=None,
                error_type=type(exc).__name__,
                error_code="PROBE_TIMEOUT",
                error_detail=str(exc)[:240],
                latency_ms=round((perf_counter() - t0) * 1000.0, 2),
            )
        except Exception as exc:
            return OllamaProbeResult(
                status="ERROR",
                models=None,
                error_type=type(exc).__name__,
                error_code="TRANSPORT_ERROR",
                error_detail=str(exc)[:240],
                latency_ms=round((perf_counter() - t0) * 1000.0, 2),
            )

    def list_running_models(self, *, timeout_sec: float | None = None) -> list[dict[str, Any]]:
        probe = self.probe_running_models(timeout_sec=timeout_sec)
        if probe.status != "OK" or probe.models is None:
            raise OllamaRuntimeProbeError(
                f"Ollama /api/ps probe failed ({probe.error_type}): {probe.error_detail}",
                error_code=probe.error_code or "PROBE_ERROR",
            )
        return probe.models

    def load_model(self, model_name: str, *, num_ctx: int = 4096) -> None:
        abort_check = get_active_abort_check()

        def _guard_load() -> None:
            if abort_check is not None:
                abort_check()
            assert_gpu_ownership("model_load", model_name, renew_if_needed=True)
            assert_gpu_handoff_safe(
                base_url=self.base_url,
                requested_model=model_name,
                operation="model_load",
            )

        _guard_load()
        deadline = time.monotonic() + self.timeout_seconds

        def _do_load() -> None:
            _guard_load()
            rem = deadline - time.monotonic()
            if rem <= 0.0:
                raise httpx.TimeoutException(f"Model load total deadline ({self.timeout_seconds}s) exhausted before POST.")
            op_id = GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(
                base_url=self.base_url,
                kind="IN_FLIGHT_INFERENCE",
                model_name=model_name,
                quiesce_seconds=default_gpu_handoff_quiesce_seconds(),
            )
            try:
                with httpx.Client(timeout=max(0.1, rem)) as client:
                    client.post(
                        f"{self.base_url}/api/generate",
                        json={
                            "model": model_name,
                            "prompt": "",
                            "keep_alive": self.keep_alive,
                            "options": {"num_ctx": num_ctx},
                        },
                    ).raise_for_status()
            except Exception as exc:
                if is_post_dispatch_uncertain_error(exc):
                    GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_uncertain(
                        base_url=self.base_url,
                        op_id=op_id,
                        state="UNCERTAIN_LOAD",
                        model_name=model_name,
                        reason=f"{type(exc).__name__}: {exc}",
                    )
                    if abort_check is not None:
                        abort_check()
                    raise UncertainGpuMutationError(
                        f"Model load for {model_name!r} failed after dispatch with unknown server state ({type(exc).__name__}: {exc}); retry blocked.",
                        reason="UNCERTAIN_POST_DISPATCH_LOAD",
                        operation="model_load",
                        model_name=model_name,
                    ) from exc
                GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_clean(base_url=self.base_url, op_id=op_id, clear_pg=True)
                raise
            try:
                if abort_check is not None:
                    abort_check()
                assert_gpu_ownership("model_load_post_response", model_name)
                if time.monotonic() > deadline:
                    raise httpx.TimeoutException(f"Model load response for {model_name} arrived after total deadline.")
            except Exception as exc:
                GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_uncertain(
                    base_url=self.base_url,
                    op_id=op_id,
                    state="UNCERTAIN_LOAD",
                    model_name=model_name,
                    reason=f"post_response_aborted:{type(exc).__name__}",
                )
                raise
            GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_clean(base_url=self.base_url, op_id=op_id, clear_pg=True)

        run_with_bounded_retry(
            _do_load,
            max_retries=1,
            backoff_seconds=1.5,
            total_timeout_seconds=self.timeout_seconds,
            abort_check=_guard_load,
            operation_name=f"load:{model_name}",
        )

    def unload_model_verified(
        self,
        model_name: str,
        *,
        max_wait_sec: float | None = None,
        allow_cancelled_cleanup: bool = False,
        clock_fn: Callable[[], float] | None = None,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> tuple[bool, float, list[str] | None]:
        now_fn = (lambda: time.monotonic()) if clock_fn is None else clock_fn
        wait_fn = (lambda s: time.sleep(s)) if sleep_fn is None else sleep_fn
        start_mono = now_fn()
        wait_limit = self.unload_timeout_seconds if max_wait_sec is None else max(0.05, float(max_wait_sec))
        deadline = start_mono + wait_limit

        def _elapsed_ms() -> float:
            return round(max(0.0, (now_fn() - start_mono) * 1000.0), 2)

        def _check_owner(stage: str) -> tuple[bool, str]:
            return check_gpu_ownership(
                stage,
                model_name,
                allow_cancelled_cleanup=allow_cancelled_cleanup,
            )

        owned, owner_reason = _check_owner("model_unload_preflight")
        if not owned:
            elapsed = _elapsed_ms()
            self.last_unload_outcome = UnloadOutcome(
                status="BLOCKED_NOT_OWNER",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=None,
                error_code="NOT_OWNER",
                error_detail=f"Worker does not hold active GPU lease ownership for unload ({owner_reason}).",
            )
            logger.warning("ollama_controller_unload_blocked_not_owner", model=model_name, reason=owner_reason)
            return False, elapsed, None

        post_error: str | None = None
        post_timed_out = False
        post_dispatched = False
        ownership_lost_reason: str | None = None
        try:
            assert_gpu_handoff_safe(
                base_url=self.base_url,
                requested_model=model_name,
                operation="model_unload",
            )
            op_id = GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(
                base_url=self.base_url,
                kind="IN_FLIGHT_UNLOAD",
                model_name=model_name,
                quiesce_seconds=max(wait_limit, default_gpu_handoff_quiesce_seconds()),
            )
        except GpuHandoffUnsafeError as exc:
            elapsed = _elapsed_ms()
            self.last_unload_outcome = UnloadOutcome(
                status="PROBE_ERROR",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=None,
                error_code=exc.reason,
                error_detail=str(exc)[:240],
            )
            logger.error("ollama_controller_unload_barrier_mark_failed", model=model_name, reason=exc.reason)
            return False, elapsed, None

        def _finalize_unload_barrier(*, verified_clean: bool, state: str, reason: str) -> None:
            if verified_clean:
                GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_clean(
                    base_url=self.base_url,
                    op_id=op_id,
                    clear_pg=True,
                )
            elif post_dispatched:
                GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_uncertain(
                    base_url=self.base_url,
                    op_id=op_id,
                    state=state,
                    model_name=model_name,
                    reason=reason,
                )
            else:
                GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_clean(
                    base_url=self.base_url,
                    op_id=op_id,
                    clear_pg=True,
                )

        def _abort_on_ownership_loss() -> None:
            nonlocal ownership_lost_reason
            still_owned, reason = _check_owner("model_unload_retry")
            if not still_owned:
                ownership_lost_reason = reason
                raise GpuLeaseOwnershipError(
                    f"Lost GPU lease ownership before/during unload retry for {model_name}: {reason}",
                    reason=reason,
                    operation="model_unload_retry",
                    model_name=model_name,
                )

        def _do_unload() -> None:
            nonlocal post_dispatched
            _abort_on_ownership_loss()
            rem = deadline - now_fn()
            if rem <= 0.0:
                raise httpx.TimeoutException("Unload total deadline exhausted before POST.")
            post_dispatched = True
            try:
                with httpx.Client(timeout=min(self.timeout_seconds, max(0.05, rem))) as client:
                    client.post(
                        f"{self.base_url}/api/generate",
                        json={"model": model_name, "prompt": "", "keep_alive": 0},
                    ).raise_for_status()
            except Exception as exc:
                if is_post_dispatch_uncertain_error(exc):
                    _abort_on_ownership_loss()
                    raise UncertainGpuMutationError(
                        f"Unload POST for {model_name!r} failed after dispatch with unknown server state ({type(exc).__name__}: {exc}); retry blocked.",
                        reason="UNCERTAIN_POST_DISPATCH_UNLOAD",
                        operation="model_unload",
                        model_name=model_name,
                    ) from exc
                raise

        try:
            post_budget = deadline - now_fn()
            if post_budget <= 0.0:
                post_timed_out = True
            else:
                run_with_bounded_retry(
                    _do_unload,
                    max_retries=1,
                    backoff_seconds=min(1.0, post_budget / 3.0),
                    total_timeout_seconds=post_budget,
                    abort_check=_abort_on_ownership_loss,
                    operation_name=f"unload:{model_name}",
                    sleep_fn=wait_fn,
                    clock_fn=now_fn,
                )
        except GpuLeaseOwnershipError as exc:
            elapsed = _elapsed_ms()
            _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=str(exc))
            self.last_unload_outcome = UnloadOutcome(
                status="BLOCKED_NOT_OWNER",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=None,
                error_code="NOT_OWNER",
                error_detail=str(exc)[:240],
            )
            logger.warning("ollama_controller_unload_aborted_ownership_lost", model=model_name, reason=exc.reason)
            return False, elapsed, None
        except UncertainGpuMutationError as exc:
            elapsed = _elapsed_ms()
            _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=str(exc))
            self.last_unload_outcome = UnloadOutcome(
                status="PROBE_ERROR",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=None,
                error_code=exc.reason,
                error_detail=str(exc)[:240],
            )
            logger.warning("ollama_controller_unload_uncertain_post_dispatch", model=model_name, reason=exc.reason, error=str(exc)[:240])
            return False, elapsed, None
        except httpx.TimeoutException as exc:
            post_timed_out = True
            post_error = f"{type(exc).__name__}: {exc}"
            logger.warning("ollama_controller_unload_timeout", model=model_name, error=post_error[:240])
        except Exception as exc:
            post_error = f"{type(exc).__name__}: {exc}"
            logger.warning("ollama_controller_unload_error", model=model_name, error=post_error[:240])

        # Re-check ownership after POST before any GET polling!
        still_owned, owner_reason = _check_owner("model_unload_post_response")
        if not still_owned:
            elapsed = _elapsed_ms()
            _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=owner_reason)
            self.last_unload_outcome = UnloadOutcome(
                status="BLOCKED_NOT_OWNER",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=None,
                error_code="NOT_OWNER",
                error_detail=f"Lost GPU lease ownership after unload POST ({owner_reason}).",
            )
            logger.warning("ollama_controller_unload_blocked_after_post", model=model_name, reason=owner_reason)
            return False, elapsed, None

        last_probe: OllamaProbeResult | None = None
        last_residual: list[str] | None = None
        late_response_after_deadline = False
        while True:
            still_owned, owner_reason = _check_owner("model_unload_poll")
            if not still_owned:
                elapsed = _elapsed_ms()
                _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=owner_reason)
                self.last_unload_outcome = UnloadOutcome(
                    status="BLOCKED_NOT_OWNER",
                    model_name=model_name,
                    verified=False,
                    elapsed_ms=elapsed,
                    residual_models=None,
                    error_code="NOT_OWNER",
                    error_detail=f"Lost GPU lease ownership during unload polling ({owner_reason}).",
                )
                return False, elapsed, None

            rem = deadline - now_fn()
            if rem <= 0.0:
                break

            probe_timeout = max(0.05, min(5.0, rem))
            probe = self.probe_running_models(timeout_sec=probe_timeout)
            after_probe_mono = now_fn()
            last_probe = probe

            still_owned_after, owner_reason_after = _check_owner("model_unload_poll_response")
            if not still_owned_after:
                elapsed = round(max(0.0, (after_probe_mono - start_mono) * 1000.0), 2)
                _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=owner_reason_after)
                self.last_unload_outcome = UnloadOutcome(
                    status="BLOCKED_NOT_OWNER",
                    model_name=model_name,
                    verified=False,
                    elapsed_ms=elapsed,
                    residual_models=None,
                    error_code="NOT_OWNER",
                    error_detail=f"Lost GPU lease ownership before accepting /api/ps response ({owner_reason_after}).",
                )
                return False, elapsed, None

            if after_probe_mono > deadline:
                late_response_after_deadline = True
                break

            if probe.status == "OK" and probe.models is not None:
                residual = sorted(extract_ollama_model_name(m) for m in probe.models)
                last_residual = residual
                if model_name not in residual:
                    elapsed = round(max(0.0, (after_probe_mono - start_mono) * 1000.0), 2)
                    try:
                        _finalize_unload_barrier(verified_clean=True, state="CLEAN", reason="VERIFIED_UNLOADED")
                    except GpuHandoffUnsafeError as clear_exc:
                        self.last_unload_outcome = UnloadOutcome(
                            status="PROBE_ERROR",
                            model_name=model_name,
                            verified=False,
                            elapsed_ms=elapsed,
                            residual_models=residual,
                            error_code=clear_exc.reason,
                            error_detail=str(clear_exc)[:240],
                        )
                        return False, elapsed, residual
                    self.last_unload_outcome = UnloadOutcome(
                        status="VERIFIED_UNLOADED",
                        model_name=model_name,
                        verified=True,
                        elapsed_ms=elapsed,
                        residual_models=residual,
                        error_code=None,
                    )
                    return True, elapsed, residual

            rem_after = deadline - now_fn()
            if rem_after <= 0.0:
                break
            sleep_slice = min(0.5, rem_after)
            if sleep_fn is None or sleep_fn is time.sleep:
                end_sleep = now_fn() + sleep_slice
                while True:
                    still_owned_s, owner_reason_s = _check_owner("model_unload_poll_backoff")
                    if not still_owned_s:
                        elapsed = _elapsed_ms()
                        _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=owner_reason_s)
                        self.last_unload_outcome = UnloadOutcome(
                            status="BLOCKED_NOT_OWNER",
                            model_name=model_name,
                            verified=False,
                            elapsed_ms=elapsed,
                            residual_models=None,
                            error_code="NOT_OWNER",
                            error_detail=f"Lost GPU lease ownership during poll wait ({owner_reason_s}).",
                        )
                        return False, elapsed, None
                    rem_s = min(end_sleep, deadline) - now_fn()
                    if rem_s <= 0.0:
                        break
                    wait_fn(min(0.1, rem_s))
            else:
                wait_fn(sleep_slice)

        elapsed = _elapsed_ms()
        if late_response_after_deadline:
            _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason="DEADLINE_EXCEEDED_LATE_RESPONSE")
            self.last_unload_outcome = UnloadOutcome(
                status="TIMEOUT",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=last_residual,
                error_code="DEADLINE_EXCEEDED_LATE_RESPONSE",
                error_detail=f"Ollama /api/ps response arrived after total unload deadline ({wait_limit}s).",
            )
            return False, elapsed, last_residual

        if last_probe is not None and last_probe.status == "OK":
            _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason="STILL_RESIDENT")
            self.last_unload_outcome = UnloadOutcome(
                status="STILL_RESIDENT",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=last_residual,
                error_code="STILL_RESIDENT",
                error_detail=f"Model {model_name} remained resident after {wait_limit}s total unload deadline.",
            )
            return False, elapsed, last_residual

        if (last_probe is None and (post_timed_out or (now_fn() >= deadline))) or (
            last_probe is not None and last_probe.error_code == "PROBE_TIMEOUT"
        ):
            err_msg = (last_probe.error_detail if last_probe else None) or post_error or f"Total unload deadline ({wait_limit}s) exceeded."
            _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=err_msg)
            self.last_unload_outcome = UnloadOutcome(
                status="TIMEOUT",
                model_name=model_name,
                verified=False,
                elapsed_ms=elapsed,
                residual_models=None,
                error_code=(last_probe.error_code if last_probe else "DEADLINE_EXCEEDED"),
                error_detail=err_msg,
            )
            return False, elapsed, None

        err_msg = (last_probe.error_detail if last_probe else None) or post_error or "Ollama /api/ps unreachable."
        _finalize_unload_barrier(verified_clean=False, state="UNCERTAIN_UNLOAD", reason=err_msg)
        self.last_unload_outcome = UnloadOutcome(
            status="PROBE_ERROR",
            model_name=model_name,
            verified=False,
            elapsed_ms=elapsed,
            residual_models=None,
            error_code=(last_probe.error_code if last_probe else "TRANSPORT_ERROR"),
            error_detail=err_msg,
        )
        return False, elapsed, None

    def unload_model(self, model_name: str) -> None:
        ok, _, _ = self.unload_model_verified(model_name)
        if not ok:
            raise UnloadVerificationError(
                f"Failed to verify unload of model {model_name}: {self.last_unload_outcome}",
                outcome=self.last_unload_outcome,
            )


class SequentialStageGPUScheduler:
    """Fail-closed mutual exclusion scheduler between Model A and Model B on 6 GiB VRAM hosts."""

    def __init__(
        self,
        *,
        runtime: ModelRuntimeController,
        generator_model: str = "qwen3.5:4b",
        evaluator_model: str = "gemma3:4b",
        num_ctx: int = 4096,
        policy: str = "sequential_stage_unload",
        cpu_residency: CpuModelResidencyManager | None = None,
        max_batch_size: int = 5,
    ) -> None:
        if policy in INFEASIBLE_POLICIES:
            raise ValueError(INFEASIBLE_POLICIES[policy])
        if policy not in ("sequential_stage_unload", "bounded_residency"):
            raise ValueError(f"Unsupported scheduling policy: {policy!r}")
        if not (1 <= int(max_batch_size) <= 20):
            raise ValueError("max_batch_size must remain bounded within [1, 20].")
        self.runtime = runtime
        self.generator_model = generator_model
        self.evaluator_model = evaluator_model
        self.num_ctx = num_ctx
        self.policy: SchedulingPolicy = policy  # type: ignore[assignment]
        self.cpu_residency = cpu_residency
        self.max_batch_size = int(max_batch_size)
        self.active_loaded_model: str | None = None
        self.max_concurrent_models_observed: int = 0

    def _observe_resident_models(self, *, expected_loaded: str | None = None) -> list[str]:
        """Observe actual resident models from runtime controller (fail-closed if probe fails or malformed)."""
        if hasattr(self.runtime, "list_running_models"):
            raw = self.runtime.list_running_models()  # type: ignore[attr-defined]
            names = sorted(extract_ollama_model_name(m) for m in raw)
            self.max_concurrent_models_observed = max(self.max_concurrent_models_observed, len(names))
            return names
        # Fallback only for minimal Protocol test doubles without list_running_models()
        if hasattr(self.runtime, "loaded") and isinstance(getattr(self.runtime, "loaded"), list):
            names = sorted(str(x) for x in getattr(self.runtime, "loaded"))
            self.max_concurrent_models_observed = max(self.max_concurrent_models_observed, len(names))
            return names
        inferred = [expected_loaded] if expected_loaded else []
        self.max_concurrent_models_observed = max(self.max_concurrent_models_observed, len(inferred))
        return inferred

    def _unload_and_verify(self, model_name: str) -> tuple[bool, UnloadStatus, float, list[str] | None]:
        t0 = perf_counter()
        if hasattr(self.runtime, "unload_model_verified"):
            ok, lat_ms, residual = self.runtime.unload_model_verified(model_name)  # type: ignore[attr-defined]
            outcome = getattr(self.runtime, "last_unload_outcome", None)
            if outcome is not None and isinstance(outcome, UnloadOutcome):
                status: UnloadStatus = outcome.status
            elif ok:
                status = "VERIFIED_UNLOADED"
            elif residual is None:
                status = "PROBE_ERROR"
            else:
                status = "STILL_RESIDENT"
            if isinstance(residual, list):
                self.max_concurrent_models_observed = max(self.max_concurrent_models_observed, len(residual))
            return bool(ok), status, float(lat_ms), residual
        self.runtime.unload_model(model_name)
        after = self._observe_resident_models(expected_loaded=None)
        if model_name in after:
            return False, "STILL_RESIDENT", round((perf_counter() - t0) * 1000.0, 2), after
        return True, "VERIFIED_UNLOADED", round((perf_counter() - t0) * 1000.0, 2), after

    def run_staged_batch(
        self,
        generation_tasks: list[Callable[[], Any]],
        evaluation_factory: Callable[[list[Any]], list[Callable[[], Any]]],
        *,
        unload_after_stage_b: bool = True,
    ) -> tuple[list[Any], list[Any], SequentialBatchResult]:
        if len(generation_tasks) > self.max_batch_size:
            raise ValueError(
                f"Generation batch size {len(generation_tasks)} exceeds bounded max_batch_size={self.max_batch_size}."
            )

        logs: list[StageExecutionLog] = []
        swaps = 0

        if self.cpu_residency is not None and self.policy == "sequential_stage_unload":
            self.cpu_residency.release_all(reason="before_generation_stage_a")

        # Pre-Stage A fail-closed residency check
        pre_a = self._observe_resident_models(expected_loaded=None)
        conflicts_a = [m for m in pre_a if m != self.generator_model]
        if conflicts_a:
            raise GpuModelResidencyError(
                f"Cannot load generator {self.generator_model}: conflicting models still resident: {conflicts_a}.",
                stage_logs=logs,
                residual_models=conflicts_a,
            )

        # Stage A: Batch Generation on Model A
        t0 = perf_counter()
        self.runtime.load_model(self.generator_model, num_ctx=self.num_ctx)
        self.active_loaded_model = self.generator_model
        self._observe_resident_models(expected_loaded=self.generator_model)
        gen_outputs: list[Any] = []
        unloaded_a = False
        status_a: UnloadStatus = "NOT_ATTEMPTED"
        unload_a_ms = 0.0
        residual_a: list[str] | None = None
        stage_a_exc: Exception | None = None
        try:
            for task in generation_tasks:
                gen_outputs.append(task())
        except Exception as exc:
            stage_a_exc = exc
            raise
        finally:
            unloaded_a, status_a, unload_a_ms, residual_a = self._unload_and_verify(self.generator_model)
            self.active_loaded_model = None if unloaded_a else self.generator_model
            swaps += 1
            logs.append(
                StageExecutionLog(
                    stage="GENERATION_STAGE_A",
                    model_name=self.generator_model,
                    items_processed=len(gen_outputs),
                    duration_ms=round((perf_counter() - t0) * 1000.0, 2),
                    unloaded_cleanly=unloaded_a,
                    unload_status=status_a,
                    unload_latency_ms=unload_a_ms,
                    residual_models=residual_a,
                    policy=self.policy,
                )
            )
            if stage_a_exc is None and not unloaded_a:
                # Fail-closed (G01-P0-02): NEVER load Evaluator if Generator unload was not verified!
                raise GpuModelResidencyError(
                    f"Blocked switch to evaluator {self.evaluator_model}: generator {self.generator_model} "
                    f"unload failed (status={status_a}, residual={residual_a}).",
                    stage_logs=logs,
                    residual_models=residual_a,
                )

        # Pre-Stage B fail-closed residency verification
        pre_b = self._observe_resident_models(expected_loaded=None)
        conflicts_b = [m for m in pre_b if m != self.evaluator_model]
        if conflicts_b:
            raise GpuModelResidencyError(
                f"Blocked loading evaluator {self.evaluator_model}: conflicting resident models detected: {conflicts_b}.",
                stage_logs=logs,
                residual_models=conflicts_b,
            )

        # Stage B: Batch Evaluation on Model B (strictly AFTER Model A verified unloaded!)
        eval_tasks = evaluation_factory(gen_outputs)
        t1 = perf_counter()
        self.runtime.load_model(self.evaluator_model, num_ctx=self.num_ctx)
        self.active_loaded_model = self.evaluator_model
        self._observe_resident_models(expected_loaded=self.evaluator_model)
        eval_outputs: list[Any] = []
        must_unload_b = unload_after_stage_b or self.policy == "sequential_stage_unload"
        unloaded_b = False
        status_b: UnloadStatus = "RETAINED_BY_POLICY" if not must_unload_b else "NOT_ATTEMPTED"
        unload_b_ms = 0.0
        residual_b: list[str] | None = [self.evaluator_model] if not must_unload_b else None
        stage_b_exc: Exception | None = None
        try:
            for task in eval_tasks:
                eval_outputs.append(task())
        except Exception as exc:
            stage_b_exc = exc
            raise
        finally:
            if must_unload_b:
                unloaded_b, status_b, unload_b_ms, residual_b = self._unload_and_verify(self.evaluator_model)
                self.active_loaded_model = None if unloaded_b else self.evaluator_model
                swaps += 1
            logs.append(
                StageExecutionLog(
                    stage="EVALUATION_STAGE_B",
                    model_name=self.evaluator_model,
                    items_processed=len(eval_outputs),
                    duration_ms=round((perf_counter() - t1) * 1000.0, 2),
                    unloaded_cleanly=unloaded_b,
                    unload_status=status_b,
                    unload_latency_ms=unload_b_ms,
                    residual_models=residual_b,
                    policy=self.policy,
                )
            )
            if stage_b_exc is None and must_unload_b and not unloaded_b:
                raise UnloadVerificationError(
                    f"Evaluator {self.evaluator_model} unload verification failed (status={status_b}, residual={residual_b}).",
                    stage_logs=logs,
                )

        return (
            gen_outputs,
            eval_outputs,
            SequentialBatchResult(
                generated_count=len(gen_outputs),
                evaluated_count=len(eval_outputs),
                model_swaps=swaps,
                stage_logs=logs,
                policy=self.policy,
                max_concurrent_models_observed=self.max_concurrent_models_observed,
            ),
        )


def _controlled_recovery_cli(argv: list[str] | None = None) -> int:
    """Auditable operator CLI for inspecting and conditionally clearing durable GPU handoff barriers (no manual SQL)."""
    import argparse
    import json
    from v3_platform.config import get_v3_settings
    from v3_platform.db import unit_of_work

    parser = argparse.ArgumentParser(description="QBankCTU G01 GPU Handoff Barrier Inspector & Controlled Recovery CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect-barrier", help="Read current PostgreSQL GPU lease & handoff barrier state")
    p_ins.add_argument("--resource", default="gpu:ollama:0")

    p_rec = sub.add_parser("controlled-recovery", help="Conditionally clear durable GPU handoff barrier with verified proof")
    p_rec.add_argument("--resource", default="gpu:ollama:0")
    p_rec.add_argument("--operator-id", required=True)
    p_rec.add_argument("--reason", required=True)
    p_rec.add_argument("--previous-ollama-instance-id", required=True)
    p_rec.add_argument("--current-ollama-instance-id", required=True)
    p_rec.add_argument("--expected-barrier-token", type=int, required=True)
    p_rec.add_argument("--expected-barrier-state", required=True)
    p_rec.add_argument("--workers-quiesced", action="store_true")
    p_rec.add_argument("--runtime-reset-verified", action="store_true")
    p_rec.add_argument("--ollama-url", default=None)
    p_rec.add_argument("--expected-digest", action="append", default=[], help="model=sha256_digest pair")

    args = parser.parse_args(argv)
    cfg = get_v3_settings()
    ollama_url = (getattr(args, "ollama_url", None) or cfg.ollama_base_url).rstrip("/")

    if args.cmd == "inspect-barrier":
        from v3_platform.models import V3GpuLease

        with unit_of_work() as db:
            lease = db.get(V3GpuLease, args.resource)
            barrier = read_pg_gpu_handoff_state(db, resource_name=args.resource)
            out = {
                "resource": args.resource,
                "active_lease": None if lease is None else {
                    "holder_worker_id": lease.holder_worker_id,
                    "active_model": lease.active_model,
                    "fencing_token": int(lease.fencing_token),
                    "lease_expires_at": lease.lease_expires_at.isoformat() if lease.lease_expires_at else None,
                },
                "handoff_barrier": barrier,
            }
        print(json.dumps(out, indent=2))
        return 0

    expected_digests: dict[str, str] = {}
    for pair in args.expected_digest:
        if "=" in pair:
            m, d = pair.split("=", 1)
            expected_digests[m.strip()] = d.strip()
    if not (args.previous_ollama_instance_id or "").strip():
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: --previous-ollama-instance-id must be non-empty.",
            reason="CONTROLLED_RECOVERY_MISSING_PREVIOUS_INSTANCE",
            operation="controlled_recovery",
        )
    if not (args.current_ollama_instance_id or "").strip():
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: --current-ollama-instance-id must be non-empty.",
            reason="CONTROLLED_RECOVERY_MISSING_CURRENT_INSTANCE",
            operation="controlled_recovery",
        )
    if args.previous_ollama_instance_id.strip() == args.current_ollama_instance_id.strip():
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: --current-ollama-instance-id matches --previous-ollama-instance-id.",
            reason="CONTROLLED_RECOVERY_SAME_OLLAMA_INSTANCE",
            operation="controlled_recovery",
        )
    if not expected_digests or expected_digests != FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS:
        raise GpuHandoffUnsafeError(
            "Controlled recovery rejected: --expected-digest must supply both official models matching frozen baseline digests.",
            reason="CONTROLLED_RECOVERY_EXPECTED_DIGEST_NOT_BASELINE",
            operation="controlled_recovery",
        )

    ctrl = OllamaModelRuntimeController(ollama_url, timeout_seconds=10.0)
    verified_digests: dict[str, str] = {}
    ollama_healthy = False
    try:
        with httpx.Client(timeout=10.0) as client:
            ver_r = client.get(f"{ollama_url}/api/version")
            ver_r.raise_for_status()
            tags_r = client.get(f"{ollama_url}/api/tags")
            tags_r.raise_for_status()
            for m in tags_r.json().get("models", []):
                nm = str(m.get("name") or m.get("model") or "")
                dg = str(m.get("digest") or "")
                if nm and dg:
                    verified_digests[nm] = dg
            ollama_healthy = True
    except Exception:
        ollama_healthy = False

    proof = ControlledRecoveryProof(
        operator_id=args.operator_id,
        reason=args.reason,
        old_workers_quiesced=bool(args.workers_quiesced),
        ollama_runtime_reset_verified=bool(args.runtime_reset_verified),
        previous_ollama_instance_id=args.previous_ollama_instance_id,
        current_ollama_instance_id=args.current_ollama_instance_id,
        ollama_healthy=ollama_healthy,
        verified_model_digests=verified_digests,
        expected_model_digests=expected_digests,
        expected_barrier_token=args.expected_barrier_token,
        expected_barrier_state=args.expected_barrier_state,
    )
    with unit_of_work() as db:
        res = execute_controlled_gpu_recovery(
            proof=proof,
            base_url=ollama_url,
            probe_models_fn=ctrl.list_running_models,
            resource_name=args.resource,
            db=db,
        )
    print(json.dumps(res.model_dump(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_controlled_recovery_cli())
