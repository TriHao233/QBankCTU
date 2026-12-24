"""G03 Final Resource Telemetry Supervisor, Independent Active-Request Watchdog & Safe GPU Unload Verifier (P0-02 Hardened).

Hard Fail-Closed Guarantees:
1. EVERY required telemetry probe MUST succeed for heartbeat to be ACTIVE:
   - Missing/failed VRAM probe -> STOPPED_PROBE_FAILURE (NEVER healthy!).
   - Failed/malformed Ollama /api/ps -> STOPPED_PROBE_FAILURE (NEVER healthy!).
   - Missing competing-worker query result (None) -> STOPPED_PROBE_FAILURE (NEVER treated as 0!).
   - Missing watched-container status -> STOPPED_PROBE_FAILURE (NEVER skipped!).
2. Monitors actual cgroup `oom` and `oom_kill` counters (`/sys/fs/cgroup/memory.events`) IN ADDITION TO
   Docker `RestartCount` and `State.OOMKilled` flag.
3. Safe unload (`verify_safe_gpu_quiescence_and_unload`) requires STRICT EMPTY model list `[]`
   (NOT merely absence of the requested model!) within total wall-clock deadline <= 15.0s.
4. Telemetry evaluator (`evaluate_telemetry_csv`) binds coverage and max gap strictly to actual
   benchmark `[start_epoch, end_epoch]` and active inference intervals `[t0, t1]`, enforcing
   `effective_valid_coverage >= 0.95`, `max_sampling_gap_sec <= 5.0`, `peak_vram_mib <= 5600`,
   `runtime <= 2400s`, and `zero_oom_or_cgroup_or_restart_delta`.
5. Independent `ActiveRequestWatchdog` monitors supervisor PID/heartbeat/stop-rule continuously during
   active HTTP inference, aborts socket immediately on failure, and strictly verifies empty GPU `/api/ps == []`.
"""
from __future__ import annotations

import argparse
import csv
import http.client
import json
import os
import signal
import socket
import statistics
import subprocess
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic, perf_counter
from typing import Any, Callable


class SupervisorLostError(RuntimeError):
    """Raised fail-closed when supervisor heartbeat is missing, stale, dead, or stop-rule/probe failed."""


class SafeUnloadUnverifiedError(RuntimeError):
    """Raised fail-closed when strict empty GPU quiescence/unload cannot be verified within deadline."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


MAX_HEARTBEAT_RETRY_DEADLINE_SEC = 2.5


def _is_transient_windows_file_lock_error(exc: BaseException) -> bool:
    """Return True for transient Windows file-sharing PermissionError (WinError 5 / 32)."""
    if isinstance(exc, PermissionError):
        return True
    winerr = getattr(exc, "winerror", None)
    return winerr in {5, 32}


def _atomic_write_json(
    path: Path,
    data: dict[str, Any],
    *,
    retry_deadline_sec: float = 1.5,
    replace_fn: Callable[[str, str], None] | None = None,
) -> None:
    """Atomically write JSON with bounded monotonic retry for transient Windows PermissionError (WinError 5/32).

    Fail-closed:
    - Retry deadline is strictly bounded (<= MAX_HEARTBEAT_RETRY_DEADLINE_SEC = 2.5s << 5.0s watchdog stale limit).
    - Cleans up temporary file and re-raises if publication cannot be completed within the deadline.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}.{threading.get_ident()}")
    raw = (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)

    _replace = replace_fn or os.replace
    bounded_budget = min(max(0.02, float(retry_deadline_sec)), MAX_HEARTBEAT_RETRY_DEADLINE_SEC)
    deadline = monotonic() + bounded_budget
    backoff = 0.01

    while True:
        try:
            _replace(str(tmp), str(path))
            return
        except OSError as exc:
            remaining = deadline - monotonic()
            if _is_transient_windows_file_lock_error(exc) and remaining > 0.005:
                time.sleep(min(backoff, remaining))
                backoff = min(backoff * 2.0, 0.1)
                continue
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            raise


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            SYNCHRONIZE = 0x00100000
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == 259  # STILL_ACTIVE
                return True
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            return False
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def parse_strict_ollama_ps_payload(payload: Any) -> tuple[bool, list[str], str | None]:
    """Strict /api/ps validator (rejects missing/malformed model identifiers or invalid structure)."""
    if not isinstance(payload, dict) or "models" not in payload or not isinstance(payload["models"], list):
        return False, [], "INVALID_PS_PAYLOAD_STRUCTURE"
    names: list[str] = []
    for idx, item in enumerate(payload["models"]):
        if not isinstance(item, dict):
            return False, [], f"MALFORMED_MODEL_ENTRY_NOT_DICT@{idx}"
        ident = item.get("name") or item.get("model")
        if not isinstance(ident, str) or not ident.strip():
            return False, [], f"MALFORMED_MODEL_ENTRY_MISSING_ID@{idx}"
        names.append(ident.strip())
    return True, names, None


def _http_json_request(
    base_url: str,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    timeout_sec: float = 4.0,
) -> tuple[int, Any]:
    """Perform HTTP JSON request directly OR via `docker-exec://<container>/<inner_url>` for internal Docker networks."""
    if base_url.startswith("docker-exec://"):
        rest = base_url[len("docker-exec://") :]
        container, sep, inner_base = rest.partition("/")
        if not container or not sep or not inner_base:
            raise ValueError(f"Malformed docker-exec URL: {base_url}")
        target_url = inner_base.rstrip("/") + path
        req_payload = {
            "method": method,
            "url": target_url,
            "body": body,
            "timeout": max(0.2, float(timeout_sec)),
        }
        helper_code = (
            "import json, sys, urllib.request, urllib.error; "
            "cfg = json.loads(sys.argv[1]); "
            "data = json.dumps(cfg['body']).encode('utf-8') if cfg['body'] is not None else None; "
            "hdrs = {'Accept': 'application/json'}; "
            "hdrs.update({'Content-Type': 'application/json'} if data is not None else {}); "
            "req = urllib.request.Request(cfg['url'], data=data, headers=hdrs, method=cfg['method']); "
            "\ntry:\n"
            "  resp = urllib.request.urlopen(req, timeout=cfg['timeout'])\n"
            "  print(json.dumps({'status': resp.status, 'raw': resp.read().decode('utf-8', 'replace')}))\n"
            "except urllib.error.HTTPError as e:\n"
            "  print(json.dumps({'status': e.code, 'raw': e.read().decode('utf-8', 'replace')}))\n"
        )
        cp = subprocess.run(
            ["docker", "exec", container, "python", "-c", helper_code, json.dumps(req_payload)],
            capture_output=True,
            text=True,
            timeout=max(1.0, float(timeout_sec) + 2.0),
        )
        if cp.returncode != 0 or not cp.stdout.strip():
            raise RuntimeError(f"docker-exec HTTP failed ({container}): {cp.stderr.strip()[:200]}")
        env = json.loads(cp.stdout.strip().splitlines()[-1])
        status = int(env["status"])
        raw = str(env.get("raw") or "")
        return status, (json.loads(raw) if raw.strip() else {})

    parsed = urllib.parse.urlparse(base_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(host, port, timeout=max(0.2, float(timeout_sec)))
    try:
        headers = {"Accept": "application/json"}
        payload_bytes: bytes | None = None
        if body is not None:
            payload_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=payload_bytes, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        status = int(resp.status)
        if not raw.strip():
            return status, {}
        return status, json.loads(raw)
    finally:
        try:
            conn.close()
        except Exception:
            pass


def probe_ollama_running_models_strict(base_url: str, *, timeout_sec: float = 3.0) -> tuple[bool, list[str], str | None]:
    """Probe GET /api/ps with strict payload validation. Returns (probe_ok, running_models, error_reason)."""
    try:
        status, payload = _http_json_request(base_url, "GET", "/api/ps", timeout_sec=timeout_sec)
        if status != 200:
            return False, [], f"HTTP_{status}"
        return parse_strict_ollama_ps_payload(payload)
    except Exception as exc:
        return False, [], f"{type(exc).__name__}:{exc}"


def verify_safe_gpu_quiescence_and_unload(
    model_name: str,
    *,
    base_url: str,
    max_wait_sec: float = 15.0,
    poll_interval_sec: float = 0.5,
) -> dict[str, Any]:
    """Explicitly unload model(s) and strictly verify GET /api/ps == [] (EMPTY model list) within deadline.

    P0-02 hard invariant:
    - NEVER accepts a non-empty /api/ps list (even if the requested model is absent while another model stays resident!).
    - NEVER assumes Ollama stopped just because an HTTP client closed.
    - Enforces total wall-clock deadline before EVERY network operation.
    """
    started = monotonic()
    deadline = started + float(max_wait_sec)
    attempts = 0
    unload_models_sent: list[str] = []
    unload_post_ok = False
    last_error: str | None = None
    last_running: list[str] | None = None

    while True:
        remaining = deadline - monotonic()
        if remaining <= 0.05:
            break
        attempts += 1

        # 1. Send keep_alive=0 for primary requested model (and any other resident models observed!)
        targets = [model_name]
        if last_running:
            for m in last_running:
                if m not in targets:
                    targets.append(m)
        for target_m in targets:
            remaining = deadline - monotonic()
            if remaining <= 0.05:
                break
            try:
                st, _ = _http_json_request(
                    base_url,
                    "POST",
                    "/api/generate",
                    body={"model": target_m, "prompt": "", "keep_alive": 0, "stream": False},
                    timeout_sec=min(4.0, remaining),
                )
                if st == 200:
                    if target_m not in unload_models_sent:
                        unload_models_sent.append(target_m)
                    if target_m == model_name:
                        unload_post_ok = True
                else:
                    last_error = f"UNLOAD_POST_HTTP_{st}:{target_m}"
            except Exception as exc:
                last_error = f"UNLOAD_POST_ERR:{target_m}:{type(exc).__name__}:{exc}"

        remaining = deadline - monotonic()
        if remaining <= 0.05:
            break

        # 2. Strictly probe GET /api/ps: MUST succeed AND return EXACT EMPTY LIST [] within deadline!
        ok, running, err = probe_ollama_running_models_strict(base_url, timeout_sec=min(3.0, remaining))
        if ok:
            last_running = running
            elapsed = round(monotonic() - started, 3)
            if len(running) == 0 and elapsed <= float(max_wait_sec):
                return {
                    "verified": True,
                    "strict_empty_ps_verified": True,
                    "model_name": model_name,
                    "unload_models_sent": unload_models_sent,
                    "elapsed_sec": elapsed,
                    "deadline_sec": float(max_wait_sec),
                    "attempts": attempts,
                    "unload_post_ok": unload_post_ok,
                    "observed_running_models": [],
                    "error": None,
                }
            last_error = f"NON_EMPTY_GPU_MODEL_LIST:{running}"
        else:
            last_error = f"PS_PROBE_FAILED:{err}"

        sleep_for = min(float(poll_interval_sec), max(0.0, deadline - monotonic() - 0.05))
        if sleep_for > 0:
            time.sleep(sleep_for)

    elapsed = round(monotonic() - started, 3)
    return {
        "verified": False,
        "strict_empty_ps_verified": False,
        "model_name": model_name,
        "unload_models_sent": unload_models_sent,
        "elapsed_sec": elapsed,
        "deadline_sec": float(max_wait_sec),
        "attempts": attempts,
        "unload_post_ok": unload_post_ok,
        "observed_running_models": last_running,
        "error": last_error or "DEADLINE_EXCEEDED",
    }


@dataclass
class HeartbeatCheckResult:
    healthy: bool
    reason: str
    age_sec: float | None = None
    heartbeat: dict[str, Any] | None = None


def check_supervisor_heartbeat(
    heartbeat_path: Path,
    *,
    max_stale_sec: float = 5.0,
    check_pid: bool = True,
) -> HeartbeatCheckResult:
    """Validate supervisor heartbeat file freshness, PID liveness, probe completeness, and stop-rule status."""
    if not heartbeat_path.exists():
        return HeartbeatCheckResult(healthy=False, reason="SUPERVISOR_HEARTBEAT_MISSING")
    read_deadline = monotonic() + 0.15
    raw_text: str | None = None
    last_read_exc: Exception | None = None
    while True:
        try:
            raw_text = heartbeat_path.read_text(encoding="utf-8")
            break
        except OSError as exc:
            last_read_exc = exc
            if _is_transient_windows_file_lock_error(exc) and monotonic() < read_deadline:
                time.sleep(0.01)
                continue
            return HeartbeatCheckResult(healthy=False, reason=f"SUPERVISOR_HEARTBEAT_CORRUPT:{exc}")
        except Exception as exc:
            return HeartbeatCheckResult(healthy=False, reason=f"SUPERVISOR_HEARTBEAT_CORRUPT:{exc}")
    try:
        hb = json.loads(raw_text if raw_text is not None else "")
    except Exception as exc:
        return HeartbeatCheckResult(healthy=False, reason=f"SUPERVISOR_HEARTBEAT_CORRUPT:{last_read_exc or exc}")
    if not isinstance(hb, dict):
        return HeartbeatCheckResult(healthy=False, reason="SUPERVISOR_HEARTBEAT_INVALID_TYPE")

    status = str(hb.get("status") or "")
    if status != "ACTIVE":
        return HeartbeatCheckResult(
            healthy=False,
            reason=f"SUPERVISOR_NOT_ACTIVE:{status}:{hb.get('stop_reason')}",
            heartbeat=hb,
        )
    if hb.get("stop_rule_triggered"):
        return HeartbeatCheckResult(
            healthy=False,
            reason=f"STOP_RULE_TRIGGERED:{hb.get('stop_reason')}",
            heartbeat=hb,
        )
    # Fail-closed check: mandatory probes MUST be reported healthy in heartbeat!
    if hb.get("all_required_probes_ok") is False:
        return HeartbeatCheckResult(
            healthy=False,
            reason=f"REQUIRED_PROBES_FAILED:{hb.get('stop_reason')}",
            heartbeat=hb,
        )

    now_epoch = time.time()
    hb_epoch = hb.get("epoch_sec")
    if not isinstance(hb_epoch, (int, float)):
        return HeartbeatCheckResult(healthy=False, reason="SUPERVISOR_HEARTBEAT_MISSING_EPOCH", heartbeat=hb)
    age = now_epoch - float(hb_epoch)
    if age > float(max_stale_sec):
        return HeartbeatCheckResult(
            healthy=False,
            reason=f"SUPERVISOR_HEARTBEAT_STALE:{age:.2f}s>{max_stale_sec:.2f}s",
            age_sec=round(age, 3),
            heartbeat=hb,
        )
    if age < -5.0:
        return HeartbeatCheckResult(
            healthy=False,
            reason=f"SUPERVISOR_CLOCK_SKEW:{age:.2f}s",
            age_sec=round(age, 3),
            heartbeat=hb,
        )

    if check_pid:
        hb_pid = hb.get("supervisor_pid")
        hb_host = hb.get("host_identifier")
        if isinstance(hb_pid, int) and hb_host == socket.gethostname():
            if not _is_pid_alive(hb_pid):
                return HeartbeatCheckResult(
                    healthy=False,
                    reason=f"SUPERVISOR_PROCESS_DEAD:pid={hb_pid}",
                    age_sec=round(age, 3),
                    heartbeat=hb,
                )

    return HeartbeatCheckResult(healthy=True, reason="OK", age_sec=round(age, 3), heartbeat=hb)


class ActiveRequestWatchdog:
    """Independent watchdog thread monitoring supervisor health BEFORE and DURING every active HTTP call."""

    def __init__(
        self,
        *,
        heartbeat_path: Path,
        ollama_base_url: str,
        model_name: str,
        max_stale_sec: float = 5.0,
        poll_interval_sec: float = 0.25,
        unload_deadline_sec: float = 15.0,
        check_pid: bool = True,
        unload_fn: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.heartbeat_path = Path(heartbeat_path)
        self.ollama_base_url = ollama_base_url
        self.model_name = model_name
        self.max_stale_sec = float(max_stale_sec)
        self.poll_interval_sec = float(poll_interval_sec)
        self.unload_deadline_sec = float(unload_deadline_sec)
        self.check_pid = bool(check_pid)
        self._unload_fn = unload_fn or verify_safe_gpu_quiescence_and_unload

        self._lock = threading.Lock()
        self._active_abort_cb: Callable[[], None] | None = None
        self._active_request_id: str | None = None
        self._stop_event = threading.Event()
        self._abort_triggered = threading.Event()
        self._abort_reason: str | None = None
        self._abort_ts_utc: str | None = None
        self._unload_verification: dict[str, Any] | None = None
        self._thread: threading.Thread | None = None

    def assert_healthy_before_dispatch(self) -> HeartbeatCheckResult:
        if self._abort_triggered.is_set():
            raise SupervisorLostError(f"Watchdog already aborted run: {self._abort_reason}")
        res = check_supervisor_heartbeat(
            self.heartbeat_path,
            max_stale_sec=self.max_stale_sec,
            check_pid=self.check_pid,
        )
        if not res.healthy:
            self._trip_abort(res.reason, perform_unload=False)
            raise SupervisorLostError(f"Pre-dispatch supervisor check failed: {res.reason}")
        return res

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="g03-active-request-watchdog", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)

    def register_active_request(self, request_id: str, abort_cb: Callable[[], None]) -> None:
        with self._lock:
            self._active_request_id = request_id
            self._active_abort_cb = abort_cb
        if self._abort_triggered.is_set():
            try:
                abort_cb()
            except Exception:
                pass

    def clear_active_request(self, request_id: str) -> None:
        with self._lock:
            if self._active_request_id == request_id:
                self._active_request_id = None
                self._active_abort_cb = None

    @property
    def aborted(self) -> bool:
        return self._abort_triggered.is_set()

    @property
    def abort_reason(self) -> str | None:
        return self._abort_reason

    @property
    def unload_verification(self) -> dict[str, Any] | None:
        return self._unload_verification

    def _trip_abort(self, reason: str, *, perform_unload: bool) -> None:
        with self._lock:
            if self._abort_triggered.is_set():
                return
            self._abort_triggered.set()
            self._abort_reason = reason
            self._abort_ts_utc = _utc_now()
            cb = self._active_abort_cb
        if cb is not None:
            try:
                cb()
            except Exception:
                pass
        if perform_unload:
            self._unload_verification = self._unload_fn(
                self.model_name,
                base_url=self.ollama_base_url,
                max_wait_sec=self.unload_deadline_sec,
            )

    def _run_loop(self) -> None:
        while not self._stop_event.is_set() and not self._abort_triggered.is_set():
            with self._lock:
                has_active = self._active_abort_cb is not None
            res = check_supervisor_heartbeat(
                self.heartbeat_path,
                max_stale_sec=self.max_stale_sec,
                check_pid=self.check_pid,
            )
            if not res.healthy:
                self._trip_abort(res.reason, perform_unload=has_active)
                return
            self._stop_event.wait(self.poll_interval_sec)

    def status_report(self) -> dict[str, Any]:
        return {
            "aborted": self._abort_triggered.is_set(),
            "abort_reason": self._abort_reason,
            "abort_ts_utc": self._abort_ts_utc,
            "unload_verification": self._unload_verification,
            "max_stale_sec": self.max_stale_sec,
            "unload_deadline_sec": self.unload_deadline_sec,
        }


# ---------------------------------------------------------------------------
# Live Host / Container / Cgroup Telemetry Probes (Fail-Closed)
# ---------------------------------------------------------------------------

def _probe_nvidia_vram() -> tuple[bool, float | None, float | None, float | None]:
    try:
        cp = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.free,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if cp.returncode != 0 or not cp.stdout.strip():
            return False, None, None, None
        first = cp.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in first.split(",")]
        return True, float(parts[0]), float(parts[1]), float(parts[2])
    except Exception:
        return False, None, None, None


def _probe_host_ram_avail_gib() -> float | None:
    try:
        if os.name == "nt":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullAvailPhys / (1024 ** 3), 3)
            return None
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    kb = float(line.split()[1])
                    return round(kb / (1024 ** 2), 3)
    except Exception:
        return None
    return None


def _parse_cgroup_memory_events(raw_text: str) -> tuple[int | None, int | None]:
    oom_val: int | None = None
    oom_kill_val: int | None = None
    for line in raw_text.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1].isdigit():
            if parts[0] == "oom":
                oom_val = int(parts[1])
            elif parts[0] == "oom_kill":
                oom_kill_val = int(parts[1])
    return oom_val, oom_kill_val


def _probe_docker_container_counters(container_names: list[str]) -> dict[str, dict[str, Any]]:
    """Inspect RestartCount, State.OOMKilled, AND live cgroup v2 `oom` / `oom_kill` counters."""
    out: dict[str, dict[str, Any]] = {}
    if not container_names:
        return out
    # Single batched docker inspect for low latency & tight 1.0s cadence
    inspected: dict[str, tuple[str, int, bool]] = {}
    try:
        cp = subprocess.run(
            [
                "docker",
                "inspect",
                "--format",
                "{{.Name}}|{{.State.Status}}|{{.RestartCount}}|{{.State.OOMKilled}}",
                *container_names,
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        for line in cp.stdout.splitlines():
            line = line.strip()
            if line.count("|") < 3:
                continue
            raw_name, status_s, rc_s, oom_s = line.split("|", 3)
            cname = raw_name.lstrip("/")
            if status_s.strip().lower() == "running":
                inspected[cname] = (status_s.strip(), int(rc_s), oom_s.strip().lower() == "true")
    except Exception:
        return out

    def _read_cgroup_one(cname: str) -> tuple[str, dict[str, Any] | None]:
        status_s, rc_i, oom_b = inspected[cname]
        try:
            cg = subprocess.run(
                ["docker", "exec", cname, "cat", "/sys/fs/cgroup/memory.events"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            cg_oom: int | None = None
            cg_oom_kill: int | None = None
            if cg.returncode == 0 and cg.stdout.strip():
                cg_oom, cg_oom_kill = _parse_cgroup_memory_events(cg.stdout)
            return cname, {
                "status": status_s,
                "restart_count": rc_i,
                "oom_killed": oom_b,
                "cgroup_oom": cg_oom,
                "cgroup_oom_kill": cg_oom_kill,
            }
        except Exception:
            return cname, None

    targets = [n for n in container_names if n in inspected]
    if targets:
        with ThreadPoolExecutor(max_workers=min(4, len(targets))) as pool:
            for cname, info in pool.map(_read_cgroup_one, targets):
                if info is not None:
                    out[cname] = info
    return out


COMPETING_RUNNING_JOBS_SQL = "SELECT COUNT(*) FROM v3_jobs WHERE status = 'RUNNING';"


def _probe_competing_gpu_worker_jobs(pg_container: str = "QBankCTU-postgres") -> int | None:
    """Count ALL active RUNNING jobs in PostgreSQL v3_jobs (returns None on probe failure -> fail-closed!).

    Uses `SELECT COUNT(*) FROM v3_jobs WHERE status = 'RUNNING';` so real worker job types
    (`QUESTION_GENERATE`, `QUESTION_EVALUATE`, `QUESTION_REFINE`, `DOCUMENT_PROCESS`, etc.) are ALL detected.
    """
    try:
        cp = subprocess.run(
            [
                "docker",
                "exec",
                pg_container,
                "psql",
                "-U",
                "qbankctu",
                "-d",
                "qbankctu",
                "-tAc",
                COMPETING_RUNNING_JOBS_SQL,
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if cp.returncode == 0 and cp.stdout.strip().isdigit():
            return int(cp.stdout.strip())
    except Exception:
        pass
    return None


def acquire_benchmark_gpu_admission_lock(
    holder_worker_id: str,
    *,
    pg_container: str = "QBankCTU-postgres",
    resource_name: str = "gpu:ollama:0",
    lease_seconds: int = 120,
) -> int | None:
    """Acquire existing G01 PG17 `v3_gpu_leases` exclusive lock to block any new worker GPU job admission."""
    wid = holder_worker_id.replace("'", "")
    rname = resource_name.replace("'", "")
    sql = (
        f"INSERT INTO v3_gpu_leases (resource_name, fencing_token, updated_at) "
        f"VALUES ('{rname}', 0, clock_timestamp()) ON CONFLICT DO NOTHING; "
        f"UPDATE v3_gpu_leases "
        f"SET holder_worker_id = '{wid}', active_model = 'BENCHMARK_EXCLUSIVE_LOCK', "
        f"fencing_token = fencing_token + 1, "
        f"lease_expires_at = clock_timestamp() + INTERVAL '{int(lease_seconds)} seconds', "
        f"updated_at = clock_timestamp() "
        f"WHERE resource_name = '{rname}' "
        f"AND (holder_worker_id IS NULL OR holder_worker_id = '' OR holder_worker_id = '{wid}' "
        f"OR lease_expires_at IS NULL OR lease_expires_at < clock_timestamp()) "
        f"RETURNING fencing_token;"
    )
    try:
        cp = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "qbankctu", "-d", "qbankctu", "-tAc", sql],
            capture_output=True,
            text=True,
            timeout=4,
        )
        if cp.returncode == 0:
            lines = [ln.strip() for ln in cp.stdout.splitlines() if ln.strip().isdigit()]
            if lines:
                return int(lines[-1])
    except Exception:
        pass
    return None


def renew_benchmark_gpu_admission_lock(
    holder_worker_id: str,
    fencing_token: int,
    *,
    pg_container: str = "QBankCTU-postgres",
    resource_name: str = "gpu:ollama:0",
    lease_seconds: int = 120,
) -> bool:
    """Renew existing G01 PG17 `v3_gpu_leases` lock while fenced by holder_worker_id + fencing_token."""
    wid = holder_worker_id.replace("'", "")
    rname = resource_name.replace("'", "")
    sql = (
        f"UPDATE v3_gpu_leases "
        f"SET lease_expires_at = clock_timestamp() + INTERVAL '{int(lease_seconds)} seconds', "
        f"updated_at = clock_timestamp() "
        f"WHERE resource_name = '{rname}' AND holder_worker_id = '{wid}' "
        f"AND fencing_token = {int(fencing_token)} "
        f"RETURNING fencing_token;"
    )
    try:
        cp = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "qbankctu", "-d", "qbankctu", "-tAc", sql],
            capture_output=True,
            text=True,
            timeout=4,
        )
        return cp.returncode == 0 and any(ln.strip() == str(int(fencing_token)) for ln in cp.stdout.splitlines())
    except Exception:
        return False


def inspect_benchmark_gpu_lease_holder(
    *,
    pg_container: str = "QBankCTU-postgres",
    resource_name: str = "gpu:ollama:0",
) -> tuple[bool, str | None, int | None]:
    """Read-only inspect of current PG17 `v3_gpu_leases` holder and fencing token.

    Returns (probe_ok, holder_worker_id_or_None, fencing_token_or_None). Never mutates any lease!
    """
    rname = resource_name.replace("'", "")
    sql = (
        f"SELECT COALESCE(holder_worker_id, ''), fencing_token "
        f"FROM v3_gpu_leases WHERE resource_name = '{rname}';"
    )
    try:
        cp = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "qbankctu", "-d", "qbankctu", "-tAc", sql],
            capture_output=True,
            text=True,
            timeout=4,
        )
        if cp.returncode == 0:
            lines = [ln.strip() for ln in cp.stdout.splitlines() if ln.strip()]
            if not lines:
                return True, None, None
            parts = lines[-1].split("|", 1)
            holder = parts[0].strip() or None
            tok = int(parts[1].strip()) if len(parts) > 1 and parts[1].strip().isdigit() else None
            return True, holder, tok
    except Exception:
        pass
    return False, None, None


def verify_stop_flag_matches_run(
    stop_flag_path: Path,
    *,
    expected_run_id: str,
    expected_stop_token: str,
) -> tuple[bool, str]:
    """Verify stop flag file exists and matches exact (run_id, stop_token). Rejects stale/foreign flags!"""
    if not stop_flag_path.exists():
        return False, "NOT_PRESENT"
    try:
        payload = json.loads(stop_flag_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"CORRUPT_STOP_FLAG:{type(exc).__name__}"
    if not isinstance(payload, dict):
        return False, "INVALID_STOP_FLAG_TYPE"
    got_run = str(payload.get("run_id") or "")
    got_tok = str(payload.get("stop_token") or "")
    if got_run != str(expected_run_id):
        return False, f"STALE_OR_FOREIGN_RUN_ID:{got_run}!={expected_run_id}"
    if got_tok != str(expected_stop_token):
        return False, f"STALE_OR_FOREIGN_STOP_TOKEN"
    return True, "MATCHED"


def write_run_stop_flag(
    stop_flag_path: Path,
    *,
    run_id: str,
    stop_token: str,
) -> None:
    """Atomically write run-bound cooperative shutdown flag."""
    _atomic_write_json(
        stop_flag_path,
        {
            "run_id": str(run_id),
            "stop_token": str(stop_token),
            "requested_utc": _utc_now(),
        },
        retry_deadline_sec=1.0,
    )


def release_benchmark_gpu_admission_lock(
    holder_worker_id: str,
    fencing_token: int,
    *,
    pg_container: str = "QBankCTU-postgres",
    resource_name: str = "gpu:ollama:0",
) -> bool:
    """Release existing G01 PG17 `v3_gpu_leases` lock cleanly on shutdown."""
    wid = holder_worker_id.replace("'", "")
    rname = resource_name.replace("'", "")
    sql = (
        f"UPDATE v3_gpu_leases "
        f"SET holder_worker_id = NULL, active_model = NULL, lease_expires_at = NULL, updated_at = clock_timestamp() "
        f"WHERE resource_name = '{rname}' AND holder_worker_id = '{wid}' "
        f"AND fencing_token = {int(fencing_token)} "
        f"RETURNING fencing_token;"
    )
    try:
        cp = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "qbankctu", "-d", "qbankctu", "-tAc", sql],
            capture_output=True,
            text=True,
            timeout=4,
        )
        return cp.returncode == 0 and any(ln.strip() == str(int(fencing_token)) for ln in cp.stdout.splitlines())
    except Exception:
        return False


TELEMETRY_CSV_FIELDS = [
    "sample_index",
    "ts_utc",
    "epoch_sec",
    "monotonic_sec",
    "gap_from_prev_sec",
    "all_required_probes_ok",
    "vram_probe_ok",
    "gpu_vram_used_mib",
    "gpu_vram_free_mib",
    "gpu_util_pct",
    "host_ram_avail_gib",
    "ollama_ps_ok",
    "ollama_ps_models",
    "competing_jobs_probe_ok",
    "competing_gpu_jobs",
    "containers_probe_ok",
    "oom_or_restart_delta",
    "cgroup_oom_delta",
    "cgroup_oom_kill_delta",
    "stop_rule_triggered",
    "stop_reason",
]


def evaluate_telemetry_csv(
    csv_path: Path,
    *,
    target_interval_sec: float = 1.0,
    min_coverage: float = 0.95,
    max_gap_sec: float = 5.0,
    max_vram_mib: float = 5600.0,
    runtime_budget_sec: float = 2400.0,
    benchmark_start_epoch: float | None = None,
    benchmark_end_epoch: float | None = None,
    active_inference_intervals: list[tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """Compute exact measured sampling coverage, max sampling gap, VRAM peak, and stop-rule verdict.

    Binds coverage and max sampling gap strictly to actual `[benchmark_start_epoch, benchmark_end_epoch]`
    and all `[t_start, t_end]` active GPU inference intervals!
    """
    rows: list[dict[str, Any]] = []
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rows.append(r)

    if not rows:
        return {
            "passed": False,
            "reason": "EMPTY_TELEMETRY_CSV",
            "actual_samples": 0,
            "expected_slots": 0,
            "effective_valid_coverage": 0.0,
            "max_sampling_gap_sec": None,
        }

    # Filter to benchmark window if provided (keeping exact boundary gaps!)
    all_epochs = [float(r["epoch_sec"]) for r in rows]
    win_start = float(benchmark_start_epoch) if benchmark_start_epoch is not None else all_epochs[0]
    win_end = float(benchmark_end_epoch) if benchmark_end_epoch is not None else all_epochs[-1]
    tol = min(0.5, 0.5 * float(target_interval_sec))

    window_rows = [
        r for r in rows if (win_start - tol) <= float(r["epoch_sec"]) <= (win_end + tol)
    ]
    if not window_rows:
        return {
            "passed": False,
            "reason": "NO_TELEMETRY_SAMPLES_IN_BENCHMARK_WINDOW",
            "actual_samples": 0,
            "expected_slots": max(1, int(max(0.0, win_end - win_start) // float(target_interval_sec))),
            "effective_valid_coverage": 0.0,
            "max_sampling_gap_sec": round(max(0.0, win_end - win_start), 4),
        }

    win_epochs = [float(r["epoch_sec"]) for r in window_rows]
    duration = max(0.0, win_end - win_start)
    expected_slots = max(1, int(duration // float(target_interval_sec)))

    # Include leading gap (win_start -> first sample) and trailing gap (last sample -> win_end)!
    gaps: list[float] = []
    if benchmark_start_epoch is not None:
        gaps.append(max(0.0, win_epochs[0] - win_start))
    for i in range(1, len(win_epochs)):
        gaps.append(max(0.0, win_epochs[i] - win_epochs[i - 1]))
    if benchmark_end_epoch is not None:
        gaps.append(max(0.0, win_end - win_epochs[-1]))
    max_gap = max(gaps) if gaps else 0.0

    valid_all_samples = sum(1 for r in window_rows if r.get("all_required_probes_ok") == "True")
    valid_vram_samples = [
        float(r["gpu_vram_used_mib"])
        for r in window_rows
        if r.get("vram_probe_ok") == "True" and r.get("gpu_vram_used_mib") not in ("", None)
    ]
    valid_ps_samples = sum(1 for r in window_rows if r.get("ollama_ps_ok") == "True")
    ram_vals = sorted(
        float(r["host_ram_avail_gib"])
        for r in window_rows
        if r.get("host_ram_avail_gib") not in ("", None)
    )
    peak_vram = max(valid_vram_samples) if valid_vram_samples else None
    max_models = max(
        (len(json.loads(r["ollama_ps_models"])) for r in window_rows if r.get("ollama_ps_ok") == "True"),
        default=0,
    )
    any_stop = any(r.get("stop_rule_triggered") == "True" for r in window_rows)
    oom_deltas = sum(int(r.get("oom_or_restart_delta") or 0) for r in window_rows)
    cg_oom_deltas = sum(int(r.get("cgroup_oom_delta") or 0) for r in window_rows)
    cg_oom_kill_deltas = sum(int(r.get("cgroup_oom_kill_delta") or 0) for r in window_rows)

    cov_vs_expected = min(1.0, valid_all_samples / float(expected_slots)) if expected_slots > 0 else 0.0
    cov_vs_actual = valid_all_samples / float(len(window_rows))
    effective_coverage = min(cov_vs_expected, cov_vs_actual)

    # Evaluate coverage specifically across active GPU inference intervals (if provided)
    active_cov_info: dict[str, Any] = {"intervals_count": 0, "effective_coverage": 1.0, "max_gap_sec": 0.0, "passed": True}
    if active_inference_intervals:
        act_expected = 0
        act_valid = 0
        act_max_gap = 0.0
        for t0, t1 in active_inference_intervals:
            dur_i = max(0.0, float(t1) - float(t0))
            if dur_i < float(target_interval_sec):
                # Short interval (<1s): verify nearest valid sample is within max_gap_sec
                nearest = min(
                    (abs(float(r["epoch_sec"]) - float(t0)) for r in window_rows if r.get("all_required_probes_ok") == "True"),
                    default=9999.0,
                )
                act_max_gap = max(act_max_gap, nearest)
                act_expected += 1
                if nearest <= float(max_gap_sec):
                    act_valid += 1
            else:
                iv_rows = [r for r in window_rows if (t0 - tol) <= float(r["epoch_sec"]) <= (t1 + tol)]
                iv_valid = [r for r in iv_rows if r.get("all_required_probes_ok") == "True"]
                exp_i = max(1, int(dur_i // float(target_interval_sec)))
                act_expected += exp_i
                act_valid += min(exp_i, len(iv_valid))
                if not iv_valid:
                    act_max_gap = max(act_max_gap, dur_i)
                else:
                    ep_i = [float(r["epoch_sec"]) for r in iv_valid]
                    act_max_gap = max(act_max_gap, max(0.0, ep_i[0] - t0), max(0.0, t1 - ep_i[-1]))
                    for k in range(1, len(ep_i)):
                        act_max_gap = max(act_max_gap, max(0.0, ep_i[k] - ep_i[k - 1]))
        act_cov = (act_valid / float(act_expected)) if act_expected > 0 else 0.0
        active_cov_info = {
            "intervals_count": len(active_inference_intervals),
            "expected_slots": act_expected,
            "valid_samples": act_valid,
            "effective_coverage": round(act_cov, 4),
            "max_gap_sec": round(act_max_gap, 4),
            "passed": (act_cov >= float(min_coverage) and act_max_gap <= float(max_gap_sec)),
        }

    p05_idx = max(0, int(len(ram_vals) * 0.05) - 1) if ram_vals else 0
    gates = {
        "coverage_ge_95pct": effective_coverage >= float(min_coverage),
        "max_gap_le_5s": max_gap <= float(max_gap_sec),
        "active_inference_coverage_ok": bool(active_cov_info["passed"]),
        "within_runtime_budget_2400s": duration <= float(runtime_budget_sec),
        "peak_vram_le_5600": (peak_vram is not None and peak_vram <= float(max_vram_mib)),
        "max_concurrent_gpu_models_le_1": max_models <= 1,
        "zero_oom_or_cgroup_or_restart_delta": (oom_deltas == 0 and cg_oom_deltas == 0 and cg_oom_kill_deltas == 0),
        "zero_stop_rule_triggered": not any_stop,
    }
    return {
        "passed": all(gates.values()),
        "gates": gates,
        "benchmark_window_epoch": {"start": win_start, "end": win_end},
        "duration_sec": round(duration, 3),
        "target_interval_sec": float(target_interval_sec),
        "actual_samples": len(window_rows),
        "expected_slots": expected_slots,
        "valid_all_probes_samples": valid_all_samples,
        "valid_ps_samples": valid_ps_samples,
        "valid_vram_samples": len(valid_vram_samples),
        "coverage_vs_actual_rows": round(cov_vs_actual, 4),
        "coverage_vs_expected_slots": round(cov_vs_expected, 4),
        "effective_valid_coverage": round(effective_coverage, 4),
        "max_sampling_gap_sec": round(max_gap, 4),
        "active_inference_coverage": active_cov_info,
        "peak_vram_mib": peak_vram,
        "max_concurrent_gpu_models": max_models,
        "oom_or_restart_delta_total": oom_deltas,
        "cgroup_oom_delta_total": cg_oom_deltas,
        "cgroup_oom_kill_delta_total": cg_oom_kill_deltas,
        "stop_rule_triggered": any_stop,
        "host_ram_avail_gib": {
            "min": ram_vals[0] if ram_vals else None,
            "p05": ram_vals[p05_idx] if ram_vals else None,
            "median": round(statistics.median(ram_vals), 3) if ram_vals else None,
        },
    }


class ResourceTelemetrySupervisor:
    """1.0s fail-closed telemetry sampler + atomic heartbeat writer (runs as independent OS process or thread)."""

    def __init__(
        self,
        *,
        out_dir: Path,
        ollama_base_url: str,
        interval_sec: float = 1.0,
        vram_stop_mib: float = 5600.0,
        watched_containers: list[str] | None = None,
        container_check_every_n: int = 1,
        vram_probe_fn: Callable[[], tuple[bool, float | None, float | None, float | None]] | None = None,
        ps_probe_fn: Callable[[str], tuple[bool, list[str], str | None]] | None = None,
        ram_probe_fn: Callable[[], float | None] | None = None,
        docker_counter_fn: Callable[[list[str]], dict[str, dict[str, Any]]] | None = None,
        competing_jobs_fn: Callable[[], int | None] | None = None,
        gpu_lease_holder_id: str | None = None,
        heartbeat_retry_deadline_sec: float = 1.5,
        heartbeat_replace_fn: Callable[[str, str], None] | None = None,
    ) -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.csv_path = self.out_dir / "supervisor_telemetry.csv"
        self.heartbeat_path = self.out_dir / "supervisor_heartbeat.json"
        self.summary_path = self.out_dir / "supervisor_summary.json"

        self.ollama_base_url = ollama_base_url
        self.interval_sec = float(interval_sec)
        self.vram_stop_mib = float(vram_stop_mib)
        self.watched_containers = list(
            watched_containers
            if watched_containers is not None
            else ["QBankCTU-ollama", "QBankCTU-backend", "QBankCTU-worker", "QBankCTU-postgres"]
        )
        self.container_check_every_n = max(1, int(container_check_every_n))
        self._vram_probe = vram_probe_fn or _probe_nvidia_vram
        self._ps_probe = ps_probe_fn or (lambda url: probe_ollama_running_models_strict(url, timeout_sec=2.0))
        self._ram_probe = ram_probe_fn or _probe_host_ram_avail_gib
        self._docker_counters = docker_counter_fn or _probe_docker_container_counters
        self._competing_jobs = competing_jobs_fn or _probe_competing_gpu_worker_jobs
        self.gpu_lease_holder_id = gpu_lease_holder_id
        self._gpu_lease_fencing_token: int | None = None
        self._gpu_lease_lock_held: bool = False
        self._heartbeat_retry_deadline_sec = min(max(0.02, float(heartbeat_retry_deadline_sec)), MAX_HEARTBEAT_RETRY_DEADLINE_SEC)
        self._heartbeat_replace_fn = heartbeat_replace_fn
        self._probe_executor: ThreadPoolExecutor | None = None

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._baseline_counters: dict[str, dict[str, Any]] = {}
        self._sample_index = 0
        self._last_mono: float | None = None
        self._last_hb_status: str = "INIT"
        self._last_stop_triggered: bool = False
        self._last_stop_reason: str | None = None
        self._lease_released_ok: bool = True

    def _publish_heartbeat(self, payload: dict[str, Any]) -> None:
        _atomic_write_json(
            self.heartbeat_path,
            payload,
            retry_deadline_sec=self._heartbeat_retry_deadline_sec,
            replace_fn=self._heartbeat_replace_fn,
        )

    def start_background(self) -> None:
        self._stop_event.clear()
        self._probe_executor = ThreadPoolExecutor(max_workers=5, thread_name_prefix="g03-probe")
        if self.gpu_lease_holder_id:
            tok = acquire_benchmark_gpu_admission_lock(self.gpu_lease_holder_id)
            if tok is None:
                self._last_hb_status = "STOPPED_STOP_RULE"
                self._last_stop_triggered = True
                self._last_stop_reason = "GPU_ADMISSION_LEASE_ACQUIRE_FAILED"
                self._write_initial_csv()
                self._publish_heartbeat(
                    {
                        "status": self._last_hb_status,
                        "ts_utc": _utc_now(),
                        "epoch_sec": time.time(),
                        "supervisor_pid": os.getpid(),
                        "host_identifier": socket.gethostname(),
                        "sample_index": 0,
                        "all_required_probes_ok": False,
                        "gpu_admission_lock_held": False,
                        "stop_rule_triggered": True,
                        "stop_reason": self._last_stop_reason,
                    }
                )
                return
            self._gpu_lease_fencing_token = tok
            self._gpu_lease_lock_held = True
        self._baseline_counters = self._docker_counters(self.watched_containers)
        self._write_initial_csv()
        # Synchronous first sample: heartbeat reflects actual live probe health BEFORE caller proceeds!
        try:
            tripped = self._sample_once()
        except Exception as exc:
            self._last_hb_status = "STOPPED_PROBE_FAILURE"
            self._last_stop_triggered = True
            self._last_stop_reason = f"HEARTBEAT_PUBLISH_FAILED:{type(exc).__name__}:{exc}"
            tripped = True
        if not tripped:
            self._thread = threading.Thread(target=self._loop, name="g03-telemetry-supervisor", daemon=True)
            self._thread.start()

    def stop_background(self, *, status: str = "STOPPED_CLEAN") -> dict[str, Any]:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        if self._probe_executor is not None:
            self._probe_executor.shutdown(wait=False, cancel_futures=True)
            self._probe_executor = None

        # 1. Flush telemetry CSV durably to disk & write summary BEFORE releasing lease / publishing STOPPED_CLEAN
        if self.csv_path.exists():
            try:
                with self.csv_path.open("rb+") as f:
                    f.flush()
                    os.fsync(f.fileno())
            except Exception:
                pass
        summary = evaluate_telemetry_csv(
            self.csv_path,
            target_interval_sec=self.interval_sec,
            max_vram_mib=self.vram_stop_mib,
        )

        # 2. Release EXACT benchmark-owned GPU lease using its fencing token (NEVER releases a foreign lease!)
        lease_released_ok = True
        if self.gpu_lease_holder_id and self._gpu_lease_fencing_token is not None:
            lease_released_ok = release_benchmark_gpu_admission_lock(
                self.gpu_lease_holder_id,
                self._gpu_lease_fencing_token,
            )
            if lease_released_ok:
                self._gpu_lease_lock_held = False
                self._gpu_lease_fencing_token = None
            else:
                self._last_hb_status = "STOPPED_PROBE_FAILURE"
                self._last_stop_triggered = True
                self._last_stop_reason = (
                    self._last_stop_reason
                    or f"GPU_LEASE_RELEASE_FAILED_FAIL_CLOSED:holder={self.gpu_lease_holder_id},token={self._gpu_lease_fencing_token}"
                )
        self._lease_released_ok = lease_released_ok
        summary["lease_released_ok"] = lease_released_ok
        _atomic_write_json(self.summary_path, summary, retry_deadline_sec=self._heartbeat_retry_deadline_sec)

        # 3. Publish STOPPED_CLEAN ONLY after CSV flush + summary write + exact lease release ALL succeeded!
        final_status = self._last_hb_status if (self._last_stop_triggered or not lease_released_ok) else status
        try:
            self._publish_heartbeat(
                {
                    "status": final_status,
                    "ts_utc": _utc_now(),
                    "epoch_sec": time.time(),
                    "supervisor_pid": os.getpid(),
                    "host_identifier": socket.gethostname(),
                    "sample_index": self._sample_index,
                    "all_required_probes_ok": False,
                    "gpu_admission_lock_held": self._gpu_lease_lock_held,
                    "gpu_admission_fencing_token": self._gpu_lease_fencing_token,
                    "lease_released_ok": lease_released_ok,
                    "stop_rule_triggered": self._last_stop_triggered,
                    "stop_reason": self._last_stop_reason,
                }
            )
        except OSError:
            if not self._last_stop_triggered:
                self._last_hb_status = "STOPPED_PROBE_FAILURE"
                self._last_stop_triggered = True
                self._last_stop_reason = "HEARTBEAT_PUBLISH_FAILED_ON_SHUTDOWN"
        return summary

    def _write_initial_csv(self) -> None:
        with self.csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=TELEMETRY_CSV_FIELDS)
            writer.writeheader()
            f.flush()
            os.fsync(f.fileno())

    def _sample_once(self) -> bool:
        now_mono = monotonic()
        now_epoch = time.time()
        gap = round(now_mono - self._last_mono, 4) if self._last_mono is not None else 0.0
        self._last_mono = now_mono
        self._sample_index += 1

        # Run independent read-only probes in parallel so sample latency stays well under 1.0s cadence!
        check_containers_now = bool(
            self.watched_containers and (self._sample_index == 1 or self._sample_index % self.container_check_every_n == 0)
        )
        renew_lease_now = bool(
            self.gpu_lease_holder_id and self._gpu_lease_fencing_token is not None and (self._sample_index % 15 == 0)
        )

        pool = self._probe_executor
        if pool is not None:
            f_vram = pool.submit(self._vram_probe)
            f_ps = pool.submit(self._ps_probe, self.ollama_base_url)
            f_ram = pool.submit(self._ram_probe)
            f_comp = pool.submit(self._competing_jobs)
            f_cont = pool.submit(self._docker_counters, self.watched_containers) if check_containers_now else None
            f_lease = (
                pool.submit(
                    renew_benchmark_gpu_admission_lock,
                    self.gpu_lease_holder_id,
                    self._gpu_lease_fencing_token,
                )
                if renew_lease_now and self.gpu_lease_holder_id and self._gpu_lease_fencing_token is not None
                else None
            )
            try:
                v_ok, v_used, v_free, v_util = f_vram.result(timeout=4.0)
            except Exception:
                v_ok, v_used, v_free, v_util = False, None, None, None
            try:
                ps_ok, ps_models, ps_err = f_ps.result(timeout=4.0)
            except Exception as exc:
                ps_ok, ps_models, ps_err = False, [], f"PROBE_EXC:{type(exc).__name__}"
            try:
                ram_gib = f_ram.result(timeout=2.0)
            except Exception:
                ram_gib = None
            try:
                comp_jobs = f_comp.result(timeout=4.0)
            except Exception:
                comp_jobs = None
            try:
                curr_containers = f_cont.result(timeout=4.5) if f_cont is not None else None
            except Exception:
                curr_containers = {}
            try:
                gpu_lease_ok = bool(f_lease.result(timeout=4.5)) if f_lease is not None else True
            except Exception:
                gpu_lease_ok = False
        else:
            v_ok, v_used, v_free, v_util = self._vram_probe()
            ps_ok, ps_models, ps_err = self._ps_probe(self.ollama_base_url)
            ram_gib = self._ram_probe()
            comp_jobs = self._competing_jobs()
            curr_containers = self._docker_counters(self.watched_containers) if check_containers_now else None
            gpu_lease_ok = (
                renew_benchmark_gpu_admission_lock(self.gpu_lease_holder_id, self._gpu_lease_fencing_token)
                if renew_lease_now and self.gpu_lease_holder_id and self._gpu_lease_fencing_token is not None
                else True
            )

        vram_valid = bool(v_ok and v_used is not None)
        comp_ok = comp_jobs is not None

        # Check watched containers & cgroup oom/oom_kill counters (FAIL-CLOSED on missing container!)
        containers_ok = True
        missing_containers: list[str] = []
        oom_delta = 0
        cg_oom_delta = 0
        cg_oom_kill_delta = 0

        if check_containers_now:
            curr = curr_containers if isinstance(curr_containers, dict) else {}
            missing_containers = [c for c in self.watched_containers if c not in curr]
            if missing_containers:
                containers_ok = False
            else:
                for cname in self.watched_containers:
                    cur_info = curr[cname]
                    base_info = self._baseline_counters.get(cname)
                    if base_info is None:
                        self._baseline_counters[cname] = cur_info
                        base_info = cur_info

                    cur_rc = int(cur_info.get("restart_count", 0))
                    base_rc = int(base_info.get("restart_count", 0))
                    if cur_rc > base_rc:
                        oom_delta += cur_rc - base_rc

                    if bool(cur_info.get("oom_killed")) and not bool(base_info.get("oom_killed")):
                        oom_delta += 1

                    # Actual cgroup oom & oom_kill counters (FAIL-CLOSED if unavailable or incremented!)
                    cur_cg_oom = cur_info.get("cgroup_oom")
                    base_cg_oom = base_info.get("cgroup_oom")
                    cur_cg_kill = cur_info.get("cgroup_oom_kill")
                    base_cg_kill = base_info.get("cgroup_oom_kill")
                    if cur_cg_oom is None or cur_cg_kill is None or base_cg_oom is None or base_cg_kill is None:
                        containers_ok = False
                        missing_containers.append(f"{cname}:cgroup_memory_events_unavailable")
                        continue
                    if int(cur_cg_oom) > int(base_cg_oom):
                        cg_oom_delta += int(cur_cg_oom) - int(base_cg_oom)
                    if int(cur_cg_kill) > int(base_cg_kill):
                        cg_oom_kill_delta += int(cur_cg_kill) - int(base_cg_kill)

        if not gpu_lease_ok:
            self._gpu_lease_lock_held = False

        all_probes_ok = vram_valid and ps_ok and comp_ok and containers_ok and gpu_lease_ok

        # Fail-closed stop rules: ANY missing/failed mandatory probe OR resource violation stops immediately!
        stop_triggered = False
        stop_reason: str | None = None
        hb_status = "ACTIVE"

        if not gpu_lease_ok:
            stop_triggered = True
            stop_reason = "GPU_ADMISSION_LEASE_LOST_FAIL_CLOSED"
            hb_status = "STOPPED_STOP_RULE"
        elif not vram_valid:
            stop_triggered = True
            stop_reason = "VRAM_PROBE_MISSING_FAIL_CLOSED"
            hb_status = "STOPPED_PROBE_FAILURE"
        elif not ps_ok:
            stop_triggered = True
            stop_reason = f"OLLAMA_PS_PROBE_FAILED:{ps_err}"
            hb_status = "STOPPED_PROBE_FAILURE"
        elif not comp_ok:
            stop_triggered = True
            stop_reason = "COMPETING_JOBS_PROBE_MISSING_FAIL_CLOSED"
            hb_status = "STOPPED_PROBE_FAILURE"
        elif not containers_ok:
            stop_triggered = True
            stop_reason = f"WATCHED_CONTAINER_STATUS_MISSING:{missing_containers}"
            hb_status = "STOPPED_PROBE_FAILURE"
        elif v_used is not None and v_used > self.vram_stop_mib:
            stop_triggered = True
            stop_reason = f"VRAM_EXCEEDED_{int(self.vram_stop_mib)}:{v_used}"
            hb_status = "STOPPED_STOP_RULE"
        elif len(ps_models) > 1:
            stop_triggered = True
            stop_reason = f"MULTI_GPU_MODEL_VIOLATION:{ps_models}"
            hb_status = "STOPPED_STOP_RULE"
        elif comp_jobs is not None and comp_jobs > 0:
            stop_triggered = True
            stop_reason = f"COMPETING_GPU_WORKER_JOBS:{comp_jobs}"
            hb_status = "STOPPED_STOP_RULE"
        elif oom_delta > 0 or cg_oom_delta > 0 or cg_oom_kill_delta > 0:
            stop_triggered = True
            stop_reason = (
                f"UNEXPECTED_OOM_OR_CGROUP_OR_RESTART_DELTA:"
                f"docker_delta={oom_delta},cgroup_oom_delta={cg_oom_delta},cgroup_oom_kill_delta={cg_oom_kill_delta}"
            )
            hb_status = "STOPPED_STOP_RULE"

        row = {
            "sample_index": self._sample_index,
            "ts_utc": _utc_now(),
            "epoch_sec": round(now_epoch, 3),
            "monotonic_sec": round(now_mono, 4),
            "gap_from_prev_sec": gap,
            "all_required_probes_ok": all_probes_ok,
            "vram_probe_ok": vram_valid,
            "gpu_vram_used_mib": v_used if v_used is not None else "",
            "gpu_vram_free_mib": v_free if v_free is not None else "",
            "gpu_util_pct": v_util if v_util is not None else "",
            "host_ram_avail_gib": ram_gib if ram_gib is not None else "",
            "ollama_ps_ok": ps_ok,
            "ollama_ps_models": json.dumps(ps_models, ensure_ascii=False),
            "competing_jobs_probe_ok": comp_ok,
            "competing_gpu_jobs": comp_jobs if comp_jobs is not None else "",
            "containers_probe_ok": containers_ok,
            "oom_or_restart_delta": oom_delta,
            "cgroup_oom_delta": cg_oom_delta,
            "cgroup_oom_kill_delta": cg_oom_kill_delta,
            "stop_rule_triggered": stop_triggered,
            "stop_reason": stop_reason or "",
        }
        with self.csv_path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=TELEMETRY_CSV_FIELDS)
            writer.writerow(row)
            f.flush()

        self._last_hb_status = hb_status
        self._last_stop_triggered = stop_triggered
        self._last_stop_reason = stop_reason

        self._publish_heartbeat(
            {
                "status": hb_status,
                "ts_utc": row["ts_utc"],
                "epoch_sec": now_epoch,
                "monotonic_sec": row["monotonic_sec"],
                "supervisor_pid": os.getpid(),
                "host_identifier": socket.gethostname(),
                "sample_index": self._sample_index,
                "all_required_probes_ok": all_probes_ok,
                "gpu_vram_used_mib": v_used,
                "ollama_ps_ok": ps_ok,
                "ollama_ps_models": ps_models,
                "competing_jobs_probe_ok": comp_ok,
                "containers_probe_ok": containers_ok,
                "gpu_admission_lock_held": self._gpu_lease_lock_held,
                "gpu_admission_fencing_token": self._gpu_lease_fencing_token,
                "cgroup_oom_delta": cg_oom_delta,
                "cgroup_oom_kill_delta": cg_oom_kill_delta,
                "stop_rule_triggered": stop_triggered,
                "stop_reason": stop_reason,
            }
        )
        return stop_triggered

    def _loop(self) -> None:
        # True monotonic deadline-based sampling: never accumulate probe duration into interval!
        next_tick = (self._last_mono + self.interval_sec) if self._last_mono is not None else (monotonic() + self.interval_sec)
        while not self._stop_event.is_set():
            wait_s = next_tick - monotonic()
            if wait_s > 0:
                if self._stop_event.wait(wait_s):
                    break
            next_tick += self.interval_sec
            now_m = monotonic()
            if next_tick < now_m - self.interval_sec:
                next_tick = now_m
            try:
                if self._sample_once():
                    break
            except Exception as exc:
                # Fail-closed on ANY unhandled supervisor error (e.g. persistent PermissionError past retry deadline!)
                self._last_hb_status = "STOPPED_PROBE_FAILURE"
                self._last_stop_triggered = True
                self._last_stop_reason = f"HEARTBEAT_PUBLISH_FAILED:{type(exc).__name__}:{exc}"
                break


def main() -> None:
    ap = argparse.ArgumentParser(description="G03 Final 1.0s Fail-Closed Resource Telemetry Supervisor")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_BASE_URL", "docker-exec://QBankCTU-backend/http://ollama:11434"))
    ap.add_argument("--interval-sec", type=float, default=1.0)
    ap.add_argument("--vram-stop-mib", type=float, default=5600.0)
    ap.add_argument("--max-duration-sec", type=float, default=2600.0)
    ap.add_argument("--container-check-every-n", type=int, default=2)
    ap.add_argument("--hold-gpu-lease-id", default=None, help="Acquire & renew PG17 v3_gpu_leases exclusive lock to block worker GPU admission")
    ap.add_argument("--stop-flag-file", default=None, help="Run-specific cooperative shutdown JSON flag file")
    ap.add_argument("--run-id", default=None, help="Exact run_id bound to --stop-flag-file")
    ap.add_argument("--stop-token", default=None, help="Exact per-run stop_token nonce bound to --stop-flag-file")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stop_flag_path = Path(args.stop_flag_file) if args.stop_flag_file else None

    # Fail-closed at startup if stop-flag file is misconfigured OR a stale flag already exists from a prior run!
    if stop_flag_path is not None:
        if not args.run_id or not args.stop_token:
            _atomic_write_json(
                out_dir / "supervisor_heartbeat.json",
                {
                    "status": "STOPPED_PROBE_FAILURE",
                    "ts_utc": _utc_now(),
                    "epoch_sec": time.time(),
                    "supervisor_pid": os.getpid(),
                    "host_identifier": socket.gethostname(),
                    "sample_index": 0,
                    "all_required_probes_ok": False,
                    "stop_rule_triggered": True,
                    "stop_reason": "STOP_FLAG_MISSING_RUN_ID_OR_TOKEN",
                },
            )
            raise SystemExit(2)
        if stop_flag_path.exists():
            _atomic_write_json(
                out_dir / "supervisor_heartbeat.json",
                {
                    "status": "STOPPED_PROBE_FAILURE",
                    "ts_utc": _utc_now(),
                    "epoch_sec": time.time(),
                    "supervisor_pid": os.getpid(),
                    "host_identifier": socket.gethostname(),
                    "sample_index": 0,
                    "all_required_probes_ok": False,
                    "stop_rule_triggered": True,
                    "stop_reason": f"STALE_STOP_FLAG_REJECTED_AT_STARTUP:{stop_flag_path.name}",
                },
            )
            raise SystemExit(2)

    sup = ResourceTelemetrySupervisor(
        out_dir=out_dir,
        ollama_base_url=args.ollama_url,
        interval_sec=args.interval_sec,
        vram_stop_mib=args.vram_stop_mib,
        container_check_every_n=args.container_check_every_n,
        gpu_lease_holder_id=args.hold_gpu_lease_id,
    )

    stop_flag = threading.Event()

    def _handle_sig(_sig: int, _frame: Any) -> None:
        stop_flag.set()

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    sup.start_background()
    t0 = perf_counter()
    try:
        while not stop_flag.is_set() and (perf_counter() - t0) < float(args.max_duration_sec):
            if sup._thread is None or not sup._thread.is_alive():
                break
            if stop_flag_path is not None and stop_flag_path.exists():
                matched, _reason = verify_stop_flag_matches_run(
                    stop_flag_path,
                    expected_run_id=str(args.run_id),
                    expected_stop_token=str(args.stop_token),
                )
                if matched:
                    stop_flag.set()
                    break
            time.sleep(0.1)
    finally:
        summary = sup.stop_background()
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    if sup._last_stop_triggered or not sup._lease_released_ok:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
