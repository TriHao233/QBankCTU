"""G03 Final Durable Pre-Dispatch Call Ledger & Per-Invocation Checkpoint Store.

Guarantees (Fail-Closed):
- Append-only JSONL pre-dispatch ledger flushed + fsynced BEFORE every physical Ollama /api/chat call.
- Deterministic unique `request_id` enforcement (rejects duplicate request_ids even across restarts).
- Hard cumulative physical chat cap (default <= 280) and logical invocation cap (default <= 280).
- NEVER resets budget on runner restart, crash, or aborted in-flight request.
- Per-invocation durable checkpoint (`invocation_checkpoints.jsonl`), ensuring completed logical
  invocations are NEVER re-called on resume and all raw responses + intermediate evidence are preserved.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class CallLedgerError(RuntimeError):
    """Base error for fail-closed call ledger violations."""


class DuplicateRequestIdError(CallLedgerError):
    """Raised when a request_id has already been recorded in the durable ledger."""


class CallBudgetExhaustedError(CallLedgerError):
    """Raised when a physical or logical call would exceed the hard frozen cap."""


class CompletedInvocationReplayError(CallLedgerError):
    """Raised if code attempts to dispatch an LLM call for an already-completed logical invocation."""


class LedgerIntegrityError(CallLedgerError):
    """Raised if ledger file contains corrupted JSON or inconsistent state."""


class ConcurrentRunnerError(CallLedgerError):
    """Raised fail-closed if another official runner instance already holds the OS process lock."""


class RunBindingViolationError(CallLedgerError):
    """Raised fail-closed if execution attempts to alter run_id, dataset, harness hashes, or output/ledger dirs."""


_INPROC_LOCK_GUARD = threading.Lock()
_ACTIVE_INPROC_LOCKS: set[str] = set()


class SingleInstanceProcessLock:
    """OS-level non-blocking exclusive process lock preventing concurrent runner instances (Windows + POSIX)."""

    def __init__(self, lock_path: Path) -> None:
        self.lock_path = Path(lock_path).resolve()
        self._fd: int | None = None
        self._key = str(self.lock_path).lower() if os.name == "nt" else str(self.lock_path)

    def acquire(self) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with _INPROC_LOCK_GUARD:
            if self._key in _ACTIVE_INPROC_LOCKS:
                raise ConcurrentRunnerError(f"Concurrent runner blocked (already locked in-process): {self.lock_path}")
            _ACTIVE_INPROC_LOCKS.add(self._key)

        fd: int | None = None
        try:
            fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT, 0o644)
            if os.name == "nt":
                import msvcrt

                # Ensure at least 1 byte exists for msvcrt byte-range locking
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"0")
                os.lseek(fd, 0, os.SEEK_SET)
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                except OSError as exc:
                    raise ConcurrentRunnerError(
                        f"Concurrent runner instance detected via OS lockfile {self.lock_path}: {exc}"
                    ) from exc
            else:
                import fcntl

                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError as exc:
                    raise ConcurrentRunnerError(
                        f"Concurrent runner instance detected via OS lockfile {self.lock_path}: {exc}"
                    ) from exc

            # Record holder metadata after lock byte (byte 0 stays locked)
            meta = json.dumps({"pid": os.getpid(), "acquired_utc": _utc_now()}).encode("utf-8")
            os.lseek(fd, 1, os.SEEK_SET)
            os.write(fd, meta + b"\n")
            os.fsync(fd)
            self._fd = fd
        except Exception:
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
            with _INPROC_LOCK_GUARD:
                _ACTIVE_INPROC_LOCKS.discard(self._key)
            raise

    def release(self) -> None:
        fd = self._fd
        self._fd = None
        if fd is not None:
            try:
                if os.name == "nt":
                    import msvcrt

                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fd, fcntl.LOCK_UN)
            except Exception:
                pass
            try:
                os.close(fd)
            except Exception:
                pass
        with _INPROC_LOCK_GUARD:
            _ACTIVE_INPROC_LOCKS.discard(self._key)

    def __enter__(self) -> SingleInstanceProcessLock:
        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


def _canonical_binding_hash(payload: dict[str, Any]) -> str:
    clean = {k: v for k, v in payload.items() if k != "binding_sha256"}
    raw = json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def bind_or_verify_official_run(
    binding_registry_path: Path,
    *,
    run_id: str,
    dataset_canonical_sha256: str,
    harness_hashes: dict[str, str],
    fixed_output_dir: Path,
    fixed_ledger_dir: Path,
    max_logical_invocations: int = 280,
    max_physical_chat_calls: int = 280,
) -> dict[str, Any]:
    """Bind ONE official execution to immutable run_id, dataset hash, harness hashes, and fixed output/ledger dirs.

    Fail-closed on ANY attempt to:
    - Switch to an alternate output directory or alternate ledger directory (prevents budget reset!).
    - Alter run_id, dataset_canonical_sha256, harness file hashes, or budget caps.
    - Tamper with the persisted binding registry file.
    """
    reg_path = Path(binding_registry_path).resolve()
    norm_out = str(Path(fixed_output_dir).resolve())
    norm_ledger = str(Path(fixed_ledger_dir).resolve())
    norm_harness = {str(k): str(v) for k, v in sorted(harness_hashes.items())}

    expected_fields = {
        "schema_version": "1.0.0",
        "status": "BOUND_SINGLE_OFFICIAL_RUN",
        "run_id": str(run_id),
        "dataset_canonical_sha256": str(dataset_canonical_sha256),
        "harness_hashes": norm_harness,
        "fixed_output_dir": norm_out,
        "fixed_ledger_dir": norm_ledger,
        "max_logical_invocations": int(max_logical_invocations),
        "max_physical_chat_calls": int(max_physical_chat_calls),
    }

    if not reg_path.exists():
        record = {
            **expected_fields,
            "bound_at_utc": _utc_now(),
        }
        record["binding_sha256"] = _canonical_binding_hash(record)
        _fsync_write_json(reg_path, record)
        return record

    try:
        existing = json.loads(reg_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RunBindingViolationError(f"Corrupted official run binding registry {reg_path}: {exc}") from exc
    if not isinstance(existing, dict):
        raise RunBindingViolationError(f"Invalid binding registry type in {reg_path}")

    declared_sha = str(existing.get("binding_sha256") or "")
    computed_sha = _canonical_binding_hash(existing)
    if not declared_sha or declared_sha != computed_sha:
        raise RunBindingViolationError(
            f"Official run binding registry TAMPERED: declared={declared_sha}, computed={computed_sha}"
        )

    mismatches: list[str] = []
    for key, exp_val in expected_fields.items():
        act_val = existing.get(key)
        if act_val != exp_val:
            mismatches.append(f"{key}:bound={act_val!r}!=requested={exp_val!r}")
    if mismatches:
        raise RunBindingViolationError(
            "Single official run binding violated (alternate dir / run_id / dataset / harness drift blocked): "
            + "; ".join(mismatches)
        )
    return existing


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fsync_append_line(path: Path, payload: dict[str, Any]) -> None:
    """Append one compact JSONL record with flush + os.fsync (fail-closed)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, encoded)
        os.fsync(fd)
    finally:
        os.close(fd)


def _fsync_write_json(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON via temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}.{threading.get_ident()}")
    data = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(str(tmp), str(path))


def make_invocation_key(query_id: str, branch: str) -> str:
    return f"{query_id}::{branch}"


def make_request_id(run_id: str, query_id: str, branch: str, attempt_seq: int = 1) -> str:
    return f"{run_id}:{query_id}:{branch}:attempt{attempt_seq}"


class G03PreDispatchCallLedger:
    """Thread-safe, crash-resilient, fsync-backed pre-dispatch call ledger."""

    def __init__(
        self,
        ledger_dir: Path,
        *,
        run_id: str,
        max_logical_invocations: int = 280,
        max_physical_chat_calls: int = 280,
    ) -> None:
        self.ledger_dir = Path(ledger_dir)
        self.ledger_dir.mkdir(parents=True, exist_ok=True)
        self.run_id = str(run_id)
        self.max_logical_invocations = int(max_logical_invocations)
        self.max_physical_chat_calls = int(max_physical_chat_calls)

        self.ledger_path = self.ledger_dir / "pre_dispatch_call_ledger.jsonl"
        self.checkpoint_path = self.ledger_dir / "invocation_checkpoints.jsonl"
        self.state_path = self.ledger_dir / "call_ledger_state.json"

        self._lock = threading.RLock()
        self._pre_dispatches: dict[str, dict[str, Any]] = {}
        self._post_dispatches: dict[str, dict[str, Any]] = {}
        self._completed_invocations: dict[str, dict[str, Any]] = {}
        self._invocation_rows: dict[str, dict[str, Any]] = {}
        self._reloaded_unclosed_inflight: list[dict[str, Any]] = []
        self._load_existing()

    def _load_existing(self) -> None:
        with self._lock:
            if self.ledger_path.exists():
                raw_lines = self.ledger_path.read_text(encoding="utf-8").splitlines()
                for lineno, line in enumerate(raw_lines, start=1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise LedgerIntegrityError(
                            f"Corrupted JSON in call ledger {self.ledger_path} line {lineno}: {exc}"
                        ) from exc
                    if not isinstance(rec, dict) or "event" not in rec:
                        raise LedgerIntegrityError(f"Malformed ledger entry at line {lineno}")
                    rec_run_id = str(rec.get("run_id") or "")
                    if rec_run_id and rec_run_id != self.run_id:
                        raise LedgerIntegrityError(
                            f"Ledger run_id mismatch at line {lineno}: ledger={rec_run_id}, requested={self.run_id}"
                        )

                    ev = rec["event"]
                    if ev == "PRE_DISPATCH":
                        req_id = str(rec.get("request_id") or "")
                        if not req_id:
                            raise LedgerIntegrityError(f"PRE_DISPATCH missing request_id at line {lineno}")
                        if req_id in self._pre_dispatches:
                            raise LedgerIntegrityError(f"Duplicate PRE_DISPATCH request_id in ledger: {req_id}")
                        self._pre_dispatches[req_id] = rec
                    elif ev == "POST_DISPATCH":
                        req_id = str(rec.get("request_id") or "")
                        if not req_id or req_id not in self._pre_dispatches:
                            raise LedgerIntegrityError(f"POST_DISPATCH without matching PRE_DISPATCH: {req_id}")
                        self._post_dispatches[req_id] = rec
                    elif ev == "INVOCATION_COMPLETE":
                        inv_key = str(rec.get("invocation_key") or "")
                        if not inv_key:
                            raise LedgerIntegrityError(f"INVOCATION_COMPLETE missing invocation_key at line {lineno}")
                        self._completed_invocations[inv_key] = rec
                    else:
                        raise LedgerIntegrityError(f"Unknown ledger event '{ev}' at line {lineno}")

            if self.checkpoint_path.exists():
                raw_cp = self.checkpoint_path.read_text(encoding="utf-8").splitlines()
                for lineno, line in enumerate(raw_cp, start=1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise LedgerIntegrityError(
                            f"Corrupted JSON in invocation checkpoint {self.checkpoint_path} line {lineno}: {exc}"
                        ) from exc
                    inv_key = make_invocation_key(str(row.get("query_id", "")), str(row.get("branch", "")))
                    if inv_key in self._completed_invocations:
                        self._invocation_rows[inv_key] = row

            # Identify any prior PRE_DISPATCH records that crashed before POST_DISPATCH
            self._reloaded_unclosed_inflight = [
                rec for req_id, rec in self._pre_dispatches.items() if req_id not in self._post_dispatches
            ]
            self._persist_state_snapshot()

    @property
    def cumulative_physical_calls(self) -> int:
        with self._lock:
            return len(self._pre_dispatches)

    @property
    def completed_logical_count(self) -> int:
        with self._lock:
            return len(self._completed_invocations)

    @property
    def reloaded_unclosed_inflight(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._reloaded_unclosed_inflight)

    def is_invocation_completed(self, query_id: str, branch: str) -> bool:
        with self._lock:
            key = make_invocation_key(query_id, branch)
            return key in self._completed_invocations and key in self._invocation_rows

    def get_completed_row(self, query_id: str, branch: str) -> dict[str, Any] | None:
        with self._lock:
            key = make_invocation_key(query_id, branch)
            return self._invocation_rows.get(key)

    def get_all_completed_rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._invocation_rows.values())

    def record_pre_dispatch(
        self,
        *,
        request_id: str,
        query_id: str,
        branch: str,
        model_name: str,
        model_digest: str,
        attempt_seq: int = 1,
        prompt_sha256: str = "",
    ) -> dict[str, Any]:
        """Durably reserve one physical chat call BEFORE any bytes are sent to Ollama.

        Fail-closed on:
        - Duplicate `request_id`.
        - Replaying an already-completed logical invocation.
        - Exceeding `max_physical_chat_calls` (default 280).
        """
        with self._lock:
            req_id = str(request_id).strip()
            if not req_id:
                raise CallLedgerError("Empty request_id is forbidden")
            inv_key = make_invocation_key(query_id, branch)

            if req_id in self._pre_dispatches:
                raise DuplicateRequestIdError(f"Duplicate request_id rejected fail-closed: {req_id}")

            if inv_key in self._completed_invocations:
                raise CompletedInvocationReplayError(
                    f"Logical invocation already completed; re-dispatch forbidden: {inv_key}"
                )

            next_count = len(self._pre_dispatches) + 1
            if next_count > self.max_physical_chat_calls:
                raise CallBudgetExhaustedError(
                    f"Physical chat budget exhausted fail-closed: attempted={next_count} > cap={self.max_physical_chat_calls}"
                )

            if len(self._completed_invocations) >= self.max_logical_invocations:
                raise CallBudgetExhaustedError(
                    f"Logical invocation cap reached: completed={len(self._completed_invocations)} >= cap={self.max_logical_invocations}"
                )

            rec = {
                "event": "PRE_DISPATCH",
                "ts_utc": _utc_now(),
                "run_id": self.run_id,
                "request_id": req_id,
                "invocation_key": inv_key,
                "query_id": query_id,
                "branch": branch,
                "attempt_seq": int(attempt_seq),
                "cumulative_physical_calls": next_count,
                "max_physical_chat_calls": self.max_physical_chat_calls,
                "model_name": model_name,
                "model_digest": model_digest,
                "prompt_sha256": prompt_sha256,
            }
            _fsync_append_line(self.ledger_path, rec)
            self._pre_dispatches[req_id] = rec
            self._persist_state_snapshot()
            return rec

    def record_post_dispatch(
        self,
        *,
        request_id: str,
        status: str,
        http_status: int | None = None,
        elapsed_sec: float = 0.0,
        raw_response_text: str | None = None,
        error_detail: str | None = None,
        safe_unload_verified: bool | None = None,
    ) -> dict[str, Any]:
        """Durably record outcome of a previously reserved PRE_DISPATCH."""
        with self._lock:
            req_id = str(request_id).strip()
            if req_id not in self._pre_dispatches:
                raise LedgerIntegrityError(f"Cannot record POST_DISPATCH for unknown request_id: {req_id}")
            raw_sha = (
                hashlib.sha256(raw_response_text.encode("utf-8")).hexdigest()
                if isinstance(raw_response_text, str)
                else None
            )
            rec = {
                "event": "POST_DISPATCH",
                "ts_utc": _utc_now(),
                "run_id": self.run_id,
                "request_id": req_id,
                "status": status,
                "http_status": http_status,
                "elapsed_sec": round(float(elapsed_sec), 4),
                "raw_response_sha256": raw_sha,
                "error_detail": error_detail,
                "safe_unload_verified": safe_unload_verified,
            }
            _fsync_append_line(self.ledger_path, rec)
            self._post_dispatches[req_id] = rec
            self._persist_state_snapshot()
            return rec

    def record_invocation_complete(
        self,
        *,
        row: dict[str, Any],
        request_id: str | None,
        short_circuited: bool,
    ) -> dict[str, Any]:
        """Durably checkpoint one completed logical invocation (row + INVOCATION_COMPLETE marker)."""
        with self._lock:
            query_id = str(row.get("query_id") or "")
            branch = str(row.get("branch") or "")
            inv_key = make_invocation_key(query_id, branch)
            if inv_key in self._completed_invocations:
                raise CompletedInvocationReplayError(f"Duplicate INVOCATION_COMPLETE rejected: {inv_key}")
            if len(self._completed_invocations) + 1 > self.max_logical_invocations:
                raise CallBudgetExhaustedError(
                    f"Logical invocation cap exceeded: {len(self._completed_invocations) + 1} > {self.max_logical_invocations}"
                )

            # Write full row checkpoint FIRST (fsync), then INVOCATION_COMPLETE marker (fsync)
            _fsync_append_line(self.checkpoint_path, row)
            row_sha = hashlib.sha256(
                json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
            rec = {
                "event": "INVOCATION_COMPLETE",
                "ts_utc": _utc_now(),
                "run_id": self.run_id,
                "invocation_key": inv_key,
                "query_id": query_id,
                "branch": branch,
                "request_id": request_id,
                "short_circuited": bool(short_circuited),
                "completed_logical_count": len(self._completed_invocations) + 1,
                "cumulative_physical_calls": len(self._pre_dispatches),
                "row_sha256": row_sha,
            }
            _fsync_append_line(self.ledger_path, rec)
            self._completed_invocations[inv_key] = rec
            self._invocation_rows[inv_key] = row
            self._persist_state_snapshot()
            return rec

    def _persist_state_snapshot(self) -> None:
        summary = self.summary()
        _fsync_write_json(self.state_path, summary)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            unclosed = [
                req_id for req_id in self._pre_dispatches if req_id not in self._post_dispatches
            ]
            short_circuited = sum(
                1 for rec in self._completed_invocations.values() if rec.get("short_circuited")
            )
            aborted = sum(
                1 for rec in self._post_dispatches.values() if str(rec.get("status", "")).startswith("ABORTED")
            )
            errors = sum(
                1 for rec in self._post_dispatches.values() if rec.get("status") == "ERROR"
            )
            return {
                "run_id": self.run_id,
                "ledger_path": str(self.ledger_path),
                "checkpoint_path": str(self.checkpoint_path),
                "max_logical_invocations": self.max_logical_invocations,
                "max_physical_chat_calls": self.max_physical_chat_calls,
                "cumulative_physical_calls": len(self._pre_dispatches),
                "remaining_physical_budget": max(0, self.max_physical_chat_calls - len(self._pre_dispatches)),
                "completed_logical_invocations": len(self._completed_invocations),
                "short_circuited_logical_invocations": short_circuited,
                "post_dispatch_count": len(self._post_dispatches),
                "aborted_dispatch_count": aborted,
                "error_dispatch_count": errors,
                "unclosed_inflight_request_ids": unclosed,
                "reloaded_unclosed_inflight_count": len(self._reloaded_unclosed_inflight),
                "budget_never_reset": True,
            }
