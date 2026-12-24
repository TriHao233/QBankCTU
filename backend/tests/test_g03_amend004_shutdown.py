"""Targeted Real Windows Subprocess Cooperative Shutdown & Real PG17 Lease Tests (Amendment 004).

ZERO real LLM calls. ZERO GPU inference runs. Mock Ollama ONLY.
Exercises the ACTUAL Windows host subprocess shutdown path (`g03_final_resource_supervisor.py` + `g03_final_orchestrator.py`)
with REAL PostgreSQL 17 `v3_gpu_leases` ownership!
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

_REPO = Path(__file__).resolve().parents[2]
for _p in (_REPO / "scripts" / "benchmarks", Path("/benchmarks")):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from g03_final_orchestrator import run_orchestrated_final_acceptance  # noqa: E402
from g03_final_resource_supervisor import (  # noqa: E402
    acquire_benchmark_gpu_admission_lock,
    inspect_benchmark_gpu_lease_holder,
    release_benchmark_gpu_admission_lock,
    verify_stop_flag_matches_run,
    write_run_stop_flag,
)


def _start_mock_ollama_with_timestamps() -> tuple[ThreadingHTTPServer, str, dict[str, Any]]:
    state: dict[str, Any] = {
        "running_models": [{"name": "qwen3.5:4b", "model": "qwen3.5:4b"}],
        "unload_calls": 0,
        "unload_done_epoch": None,
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return None

        def do_GET(self) -> None:
            if self.path == "/api/ps":
                raw = json.dumps({"models": list(state["running_models"])}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            if self.path == "/api/generate":
                state["unload_calls"] += 1
                if req.get("keep_alive") == 0:
                    state["running_models"] = []
                    state["unload_done_epoch"] = time.time()
                raw = b'{"done":true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{port}", state


def _make_quick_mock_runner(tmp_path: Path, *, exit_code: int = 0, sleep_sec: float = 2.5) -> Path:
    script = tmp_path / f"mock_runner_rc{exit_code}.py"
    bench_dir = str(_REPO / "scripts" / "benchmarks")
    script.write_text(
        f"import sys, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {bench_dir!r})\n"
        f"from g03_final_call_ledger import G03PreDispatchCallLedger\n"
        f"out_dir = Path(sys.argv[1])\n"
        f"led = G03PreDispatchCallLedger(out_dir / 'ledger', run_id='amend004')\n"
        f"led.record_pre_dispatch(request_id='r1', query_id='Q1', branch='dense_only', model_name='qwen3.5:4b', model_digest='d')\n"
        f"time.sleep({sleep_sec!r})\n"
        f"led.record_post_dispatch(request_id='r1', status='COMPLETED', http_status=200, elapsed_sec={sleep_sec!r}, raw_response_text='{{}}')\n"
        f"raise SystemExit({exit_code!r})\n",
        encoding="utf-8",
    )
    return script


def test_1_cooperative_windows_shutdown_real_pg17_lease_and_quiescence_order(tmp_path: Path) -> None:
    """Real Windows g03_final_resource_supervisor.py subprocess + real PG17 v3_gpu_leases + mock Ollama."""
    srv, mock_url, mstate = _start_mock_ollama_with_timestamps()
    out_dir = tmp_path / "t1_coop"
    sup_dir = out_dir / "supervisor"
    run_id = f"AMEND004-T1-{uuid4().hex[:6]}"
    stop_token = uuid4().hex
    lease_holder = f"g03-a004-{run_id}"[:60]
    stop_flag = sup_dir / f"stop_flag_{run_id}.json"
    runner_script = _make_quick_mock_runner(tmp_path, exit_code=0, sleep_sec=2.5)

    try:
        sup_cmd = [
            sys.executable,
            str(_REPO / "scripts" / "benchmarks" / "g03_final_resource_supervisor.py"),
            "--out-dir",
            str(sup_dir),
            "--ollama-url",
            mock_url,
            "--interval-sec",
            "1.0",
            "--container-check-every-n",
            "2",
            "--hold-gpu-lease-id",
            lease_holder,
            "--stop-flag-file",
            str(stop_flag),
            "--run-id",
            run_id,
            "--stop-token",
            stop_token,
        ]
        run_cmd = [sys.executable, str(runner_script), str(out_dir)]

        res = run_orchestrated_final_acceptance(
            supervisor_cmd=sup_cmd,
            runner_cmd=run_cmd,
            out_dir=out_dir,
            supervisor_dir=sup_dir,
            ollama_url=mock_url,
            supervisor_interval_sec=1.0,
            unload_deadline_sec=5.0,
            stop_flag_path=stop_flag,
            run_id=run_id,
            stop_token=stop_token,
            gpu_lease_holder_id=lease_holder,
            graceful_shutdown_timeout_sec=5.0,
        )

        assert res["passed"] is True, json.dumps(res, indent=2)
        assert res["runner_exit_code"] == 0
        assert res["supervisor_exit_code"] == 0
        assert res["cooperative_shutdown_requested"] is True
        assert res["graceful_shutdown_ok"] is True
        assert res["forced_supervisor_termination"] is False
        assert res["final_supervisor_heartbeat_status"] == "STOPPED_CLEAN"
        assert res["lease_cleanup_verified"] is True
        assert res["lease_cleanup_detail"] == "RELEASED_CLEANLY_BY_SUPERVISOR"
        assert res["failsafe_lease_release_used"] is False
        assert res["safe_unload_verified"] is True
        assert mstate["running_models"] == []

        # Supervisor stayed active until AFTER Ollama quiescence unload completed!
        assert mstate["unload_done_epoch"] is not None
        assert stop_flag.exists()
        assert stop_flag.stat().st_mtime >= mstate["unload_done_epoch"] - 0.05

        # Complete telemetry flush & summary verified
        sup_summary = json.loads((sup_dir / "supervisor_summary.json").read_text(encoding="utf-8"))
        assert sup_summary["lease_released_ok"] is True
        assert sup_summary["actual_samples"] >= 2

        # Live PG17 v3_gpu_leases MUST be cleanly released (holder is None)
        p_ok, holder_after, _tok = inspect_benchmark_gpu_lease_holder()
        assert p_ok is True
        assert holder_after is None
    finally:
        srv.shutdown()
        srv.server_close()


def test_2_stale_stop_flag_rejected_fail_closed(tmp_path: Path) -> None:
    """Pre-existing stop flag from an earlier run is rejected fail-closed at startup; wrong run_id/token rejected."""
    # Unit-check strict run_id/token binding
    f_flag = tmp_path / "flag_check.json"
    write_run_stop_flag(f_flag, run_id="RUN-OLD", stop_token="tok-old")
    ok_r, reason_r = verify_stop_flag_matches_run(f_flag, expected_run_id="RUN-NEW", expected_stop_token="tok-old")
    assert ok_r is False and "STALE_OR_FOREIGN_RUN_ID" in reason_r
    ok_t, reason_t = verify_stop_flag_matches_run(f_flag, expected_run_id="RUN-OLD", expected_stop_token="tok-new")
    assert ok_t is False and "STALE_OR_FOREIGN_STOP_TOKEN" in reason_t

    # Live Windows subprocess supervisor MUST fail closed (rc=2) if stale stop flag already exists at startup!
    sup_dir = tmp_path / "t2_stale_sup"
    sup_dir.mkdir(parents=True, exist_ok=True)
    stale_flag = sup_dir / "stop_flag_stale.json"
    write_run_stop_flag(stale_flag, run_id="OLD-RUN", stop_token="old-token")

    cp = subprocess.run(
        [
            sys.executable,
            str(_REPO / "scripts" / "benchmarks" / "g03_final_resource_supervisor.py"),
            "--out-dir",
            str(sup_dir),
            "--ollama-url",
            "http://127.0.0.1:1",
            "--hold-gpu-lease-id",
            "g03-a004-stale-should-not-acquire",
            "--stop-flag-file",
            str(stale_flag),
            "--run-id",
            "NEW-RUN",
            "--stop-token",
            "new-token",
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert cp.returncode == 2
    hb = json.loads((sup_dir / "supervisor_heartbeat.json").read_text(encoding="utf-8"))
    assert hb["status"] == "STOPPED_PROBE_FAILURE"
    assert "STALE_STOP_FLAG_REJECTED_AT_STARTUP" in (hb["stop_reason"] or "")

    # Lease must NOT have been acquired by rejected supervisor
    p_ok, holder_after, _ = inspect_benchmark_gpu_lease_holder()
    assert p_ok is True
    assert holder_after != "g03-a004-stale-should-not-acquire"


def test_3_supervisor_timeout_forced_termination_failsafe_lease_release_remains_fail(tmp_path: Path) -> None:
    """Hung supervisor ignores stop flag -> orchestrator forces termination after bounded timeout, releases
    ONLY this run's exact PG17 lease via failsafe, and STILL reports passed=False!"""
    srv, mock_url, _ = _start_mock_ollama_with_timestamps()
    out_dir = tmp_path / "t3_hung_sup"
    sup_dir = out_dir / "supervisor"
    run_id = f"AMEND004-T3-{uuid4().hex[:6]}"
    stop_token = uuid4().hex
    lease_holder = f"g03-a004-{run_id}"[:60]
    stop_flag = sup_dir / f"stop_flag_{run_id}.json"
    bench_dir = str(_REPO / "scripts" / "benchmarks")

    # Hung supervisor acquires real PG17 lease, writes ACTIVE heartbeats with real fencing_token, and IGNORES stop_flag!
    hung_sup = tmp_path / "hung_sup.py"
    hung_sup.write_text(
        f"import sys, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {bench_dir!r})\n"
        f"from g03_final_resource_supervisor import ResourceTelemetrySupervisor\n"
        f"out_d = Path(sys.argv[1]); url = sys.argv[2]; holder = sys.argv[3]\n"
        f"def _c(names): return {{c: {{'status':'running','restart_count':0,'oom_killed':False,'cgroup_oom':0,'cgroup_oom_kill':0}} for c in names}}\n"
        f"sup = ResourceTelemetrySupervisor(out_dir=out_d, ollama_base_url=url, interval_sec=0.2, watched_containers=['QBankCTU-ollama'], "
        f"vram_probe_fn=lambda: (True, 350.0, 5600.0, 2.0), ram_probe_fn=lambda: 3.0, docker_counter_fn=_c, competing_jobs_fn=lambda: 0, "
        f"gpu_lease_holder_id=holder)\n"
        f"sup.start_background()\n"
        f"time.sleep(60.0)\n",
        encoding="utf-8",
    )
    runner_script = _make_quick_mock_runner(tmp_path, exit_code=0, sleep_sec=0.8)

    try:
        t0 = time.monotonic()
        res = run_orchestrated_final_acceptance(
            supervisor_cmd=[sys.executable, str(hung_sup), str(sup_dir), mock_url, lease_holder],
            runner_cmd=[sys.executable, str(runner_script), str(out_dir)],
            out_dir=out_dir,
            supervisor_dir=sup_dir,
            ollama_url=mock_url,
            supervisor_interval_sec=0.2,
            unload_deadline_sec=3.0,
            stop_flag_path=stop_flag,
            run_id=run_id,
            stop_token=stop_token,
            gpu_lease_holder_id=lease_holder,
            graceful_shutdown_timeout_sec=1.5,
        )
        elapsed = time.monotonic() - t0
        assert elapsed < 12.0
        # Failsafe cleaned up PG17 lease cleanly, BUT run MUST remain FAIL!
        assert res["forced_supervisor_termination"] is True
        assert res["failsafe_lease_release_used"] is True
        assert res["lease_cleanup_verified"] is True
        assert res["graceful_shutdown_ok"] is False
        assert res["passed"] is False
        assert "SUPERVISOR_FORCED_TERMINATION_TIMEOUT" in (res["abort_reason"] or "")

        p_ok, holder_after, _ = inspect_benchmark_gpu_lease_holder()
        assert p_ok is True
        assert holder_after is None
    finally:
        srv.shutdown()
        srv.server_close()


def test_4_foreign_lease_never_stolen_or_released(tmp_path: Path) -> None:
    """Benchmark supervisor and failsafe MUST NEVER steal or release another owner's PG17 GPU lease!"""
    foreign_holder = f"foreign-worker-{uuid4().hex[:8]}"
    foreign_tok = acquire_benchmark_gpu_admission_lock(foreign_holder, lease_seconds=60)
    assert foreign_tok is not None
    try:
        # 1. Supervisor startup fails closed without disturbing foreign lease
        sup_dir = tmp_path / "t4_foreign"
        cp = subprocess.run(
            [
                sys.executable,
                str(_REPO / "scripts" / "benchmarks" / "g03_final_resource_supervisor.py"),
                "--out-dir",
                str(sup_dir),
                "--ollama-url",
                "http://127.0.0.1:1",
                "--hold-gpu-lease-id",
                "g03-a004-should-fail",
                "--max-duration-sec",
                "5",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert cp.returncode == 2
        hb = json.loads((sup_dir / "supervisor_heartbeat.json").read_text(encoding="utf-8"))
        assert hb["stop_reason"] == "GPU_ADMISSION_LEASE_ACQUIRE_FAILED"

        # 2. Direct release attempt with wrong holder MUST return False and leave foreign lease intact
        assert release_benchmark_gpu_admission_lock("g03-a004-should-fail", foreign_tok) is False
        p_ok, cur_holder, cur_tok = inspect_benchmark_gpu_lease_holder()
        assert p_ok is True
        assert cur_holder == foreign_holder
        assert cur_tok == foreign_tok
    finally:
        assert release_benchmark_gpu_admission_lock(foreign_holder, foreign_tok) is True


def test_5_runner_failure_remains_fail_after_clean_cooperative_shutdown_and_lease_release(tmp_path: Path) -> None:
    """Runner fails (rc=7) -> cooperative shutdown & PG17 lease release succeed, BUT overall verdict remains FAIL!"""
    srv, mock_url, mstate = _start_mock_ollama_with_timestamps()
    out_dir = tmp_path / "t5_runner_fail"
    sup_dir = out_dir / "supervisor"
    run_id = f"AMEND004-T5-{uuid4().hex[:6]}"
    stop_token = uuid4().hex
    lease_holder = f"g03-a004-{run_id}"[:60]
    stop_flag = sup_dir / f"stop_flag_{run_id}.json"
    runner_script = _make_quick_mock_runner(tmp_path, exit_code=7, sleep_sec=2.0)

    try:
        sup_cmd = [
            sys.executable,
            str(_REPO / "scripts" / "benchmarks" / "g03_final_resource_supervisor.py"),
            "--out-dir",
            str(sup_dir),
            "--ollama-url",
            mock_url,
            "--interval-sec",
            "1.0",
            "--container-check-every-n",
            "2",
            "--hold-gpu-lease-id",
            lease_holder,
            "--stop-flag-file",
            str(stop_flag),
            "--run-id",
            run_id,
            "--stop-token",
            stop_token,
        ]
        res = run_orchestrated_final_acceptance(
            supervisor_cmd=sup_cmd,
            runner_cmd=[sys.executable, str(runner_script), str(out_dir)],
            out_dir=out_dir,
            supervisor_dir=sup_dir,
            ollama_url=mock_url,
            supervisor_interval_sec=1.0,
            unload_deadline_sec=5.0,
            stop_flag_path=stop_flag,
            run_id=run_id,
            stop_token=stop_token,
            gpu_lease_holder_id=lease_holder,
            graceful_shutdown_timeout_sec=5.0,
        )

        assert res["passed"] is False
        assert res["abort_reason"] == "RUNNER_EXITED_NONZERO:rc=7"
        assert res["supervisor_exit_code"] == 0
        assert res["graceful_shutdown_ok"] is True
        assert res["forced_supervisor_termination"] is False
        assert res["final_supervisor_heartbeat_status"] == "STOPPED_CLEAN"
        assert res["lease_cleanup_verified"] is True
        assert res["safe_unload_verified"] is True
        assert mstate["running_models"] == []

        p_ok, holder_after, _ = inspect_benchmark_gpu_lease_holder()
        assert p_ok is True
        assert holder_after is None
    finally:
        srv.shutdown()
        srv.server_close()
