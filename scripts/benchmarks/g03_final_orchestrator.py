"""G03 Final Single-Entry Orchestrator (P0-02 & P0-03).

Links as ONE tested orchestration entry point:
1. Independent OS subprocess for `g03_final_resource_supervisor.py` (never solely an in-runner thread!).
2. Independent OS subprocess for `g03_final_acceptance_runner.py` (with durable fsync ledger, active-request
   watchdog, mandatory PG17 verifier, and 10 live PG17 security probes).
3. Continuous dual-process watchdog inside the orchestrator:
   - If the supervisor subprocess dies or trips a stop rule -> terminates runner if still alive, runs
     `verify_safe_gpu_quiescence_and_unload` (strict empty `/api/ps == []`, <= 15s), and aborts fail-closed.
   - If the runner subprocess dies/crashes/times out (> runtime budget) -> runs
     `verify_safe_gpu_quiescence_and_unload` (strict empty `/api/ps == []`, <= 15s), stops supervisor cleanly,
     and reports exact failure.
   - If safe GPU quiescence cannot be verified -> reports `SAFE_UNLOAD_UNVERIFIED_FAIL_CLOSED` and never
     dispatches another request.
4. Post-run binds `evaluate_telemetry_csv` strictly to the actual recorded `[benchmark_start_epoch, benchmark_end_epoch]`
   and active inference intervals from the durable call ledger!
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

_HERE = Path(__file__).resolve()
_BACKEND_DIR = (_HERE.parents[2] / "backend") if len(_HERE.parents) > 2 else Path("/app")
for _p in (_HERE.parent, _BACKEND_DIR, Path("/app")):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from g03_final_resource_supervisor import (  # noqa: E402
    check_supervisor_heartbeat,
    evaluate_telemetry_csv,
    inspect_benchmark_gpu_lease_holder,
    release_benchmark_gpu_admission_lock,
    verify_safe_gpu_quiescence_and_unload,
    write_run_stop_flag,
)


def _extract_active_inference_intervals_from_ledger(ledger_jsonl: Path) -> list[tuple[float, float]]:
    """Derive exact [pre_dispatch_epoch, post_dispatch_epoch] intervals from durable call ledger."""
    if not ledger_jsonl.exists():
        return []
    pre_ts: dict[str, float] = {}
    intervals: list[tuple[float, float]] = []
    for line in ledger_jsonl.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev = rec.get("event")
        rid = str(rec.get("request_id") or "")
        ts_str = rec.get("ts_utc")
        if not rid or not isinstance(ts_str, str):
            continue
        try:
            ep = datetime.fromisoformat(ts_str).timestamp()
        except Exception:
            continue
        if ev == "PRE_DISPATCH":
            pre_ts[rid] = ep
        elif ev == "POST_DISPATCH" and rid in pre_ts:
            t0 = pre_ts.pop(rid)
            intervals.append((t0, max(t0, ep)))
    return intervals


def _terminate_proc_safely(proc: subprocess.Popen[Any] | None, *, wait_sec: float = 5.0) -> int | None:
    if proc is None:
        return None
    if proc.poll() is not None:
        return proc.returncode
    try:
        proc.terminate()
        proc.wait(timeout=wait_sec)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=3.0)
        except Exception:
            pass
    return proc.poll()


def run_orchestrated_final_acceptance(
    *,
    supervisor_cmd: list[str],
    runner_cmd: list[str],
    out_dir: Path,
    supervisor_dir: Path,
    ollama_url: str,
    model_name: str = "qwen3.5:4b",
    runtime_budget_sec: float = 2400.0,
    heartbeat_startup_wait_sec: float = 15.0,
    heartbeat_stale_sec: float = 5.0,
    unload_deadline_sec: float = 15.0,
    supervisor_interval_sec: float = 1.0,
    vram_stop_mib: float = 5600.0,
    unload_fn: Any = None,
    docker_runner_container_name: str | None = None,
    stop_flag_path: Path | None = None,
    run_id: str | None = None,
    stop_token: str | None = None,
    gpu_lease_holder_id: str | None = None,
    graceful_shutdown_timeout_sec: float = 5.0,
) -> dict[str, Any]:
    """Orchestrate independent supervisor subprocess + runner subprocess with guaranteed fail-closed cleanup."""
    out_dir = Path(out_dir).resolve()
    supervisor_dir = Path(supervisor_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    supervisor_dir.mkdir(parents=True, exist_ok=True)

    hb_path = supervisor_dir / "supervisor_heartbeat.json"
    csv_path = supervisor_dir / "supervisor_telemetry.csv"
    ledger_jsonl = out_dir / "ledger" / "pre_dispatch_call_ledger.jsonl"
    _unload = unload_fn or verify_safe_gpu_quiescence_and_unload

    sup_proc: subprocess.Popen[str] | None = None
    run_proc: subprocess.Popen[str] | None = None
    sup_log_path = supervisor_dir / "supervisor_subprocess.log"
    run_log_path = out_dir / "runner_subprocess.log"

    bench_start_epoch: float | None = None
    bench_end_epoch: float | None = None
    abort_reason: str | None = None
    cleanup_unload_res: dict[str, Any] | None = None
    runner_rc: int | None = None
    supervisor_rc: int | None = None

    with sup_log_path.open("w", encoding="utf-8") as sup_log, run_log_path.open("w", encoding="utf-8") as run_log:
        try:
            # 1. Start independent supervisor subprocess FIRST
            sup_proc = subprocess.Popen(supervisor_cmd, stdout=sup_log, stderr=subprocess.STDOUT, text=True)

            # Wait until supervisor writes a genuinely ACTIVE, all-probes-ok heartbeat!
            t_wait = time.monotonic()
            hb_ready = False
            last_hb_reason = "SUPERVISOR_STARTUP_TIMEOUT"
            while (time.monotonic() - t_wait) < float(heartbeat_startup_wait_sec):
                if sup_proc.poll() is not None:
                    last_hb_reason = f"SUPERVISOR_EXITED_DURING_STARTUP:rc={sup_proc.returncode}"
                    break
                chk = check_supervisor_heartbeat(hb_path, max_stale_sec=heartbeat_stale_sec, check_pid=True)
                if chk.healthy:
                    hb_ready = True
                    break
                last_hb_reason = chk.reason
                time.sleep(0.15)

            if not hb_ready:
                abort_reason = f"SUPERVISOR_STARTUP_FAILED:{last_hb_reason}"
                return _finalize_orchestration(
                    out_dir=out_dir,
                    csv_path=csv_path,
                    ledger_jsonl=ledger_jsonl,
                    sup_proc=sup_proc,
                    run_proc=None,
                    ollama_url=ollama_url,
                    model_name=model_name,
                    unload_deadline_sec=unload_deadline_sec,
                    unload_fn=_unload,
                    bench_start_epoch=bench_start_epoch,
                    bench_end_epoch=bench_end_epoch,
                    abort_reason=abort_reason,
                    supervisor_interval_sec=supervisor_interval_sec,
                    vram_stop_mib=vram_stop_mib,
                    runtime_budget_sec=runtime_budget_sec,
                    force_unload=False,
                    docker_runner_container_name=docker_runner_container_name,
                    hb_path=hb_path,
                    stop_flag_path=stop_flag_path,
                    run_id=run_id,
                    stop_token=stop_token,
                    gpu_lease_holder_id=gpu_lease_holder_id,
                    graceful_shutdown_timeout_sec=graceful_shutdown_timeout_sec,
                )

            # 2. Launch independent runner subprocess and record exact benchmark_start_epoch
            bench_start_epoch = time.time()
            run_proc = subprocess.Popen(runner_cmd, stdout=run_log, stderr=subprocess.STDOUT, text=True)

            # 3. Monitor BOTH independent subprocesses until completion, failure, timeout, or supervisor loss!
            while True:
                r_poll = run_proc.poll()
                s_poll = sup_proc.poll()
                elapsed = time.time() - bench_start_epoch

                if r_poll is not None:
                    runner_rc = r_poll
                    bench_end_epoch = time.time()
                    if r_poll != 0:
                        abort_reason = f"RUNNER_EXITED_NONZERO:rc={r_poll}"
                    break

                if s_poll is not None:
                    supervisor_rc = s_poll
                    abort_reason = f"SUPERVISOR_PROCESS_EXITED_MID_RUN:rc={s_poll}"
                    break

                hb_chk = check_supervisor_heartbeat(hb_path, max_stale_sec=heartbeat_stale_sec, check_pid=True)
                if not hb_chk.healthy:
                    abort_reason = f"SUPERVISOR_UNHEALTHY_MID_RUN:{hb_chk.reason}"
                    break

                if elapsed > float(runtime_budget_sec):
                    abort_reason = f"RUNTIME_BUDGET_EXCEEDED:{elapsed:.2f}s>{runtime_budget_sec:.2f}s"
                    break

                time.sleep(0.2)

            if bench_end_epoch is None:
                bench_end_epoch = time.time()

            return _finalize_orchestration(
                out_dir=out_dir,
                csv_path=csv_path,
                ledger_jsonl=ledger_jsonl,
                sup_proc=sup_proc,
                run_proc=run_proc,
                ollama_url=ollama_url,
                model_name=model_name,
                unload_deadline_sec=unload_deadline_sec,
                unload_fn=_unload,
                bench_start_epoch=bench_start_epoch,
                bench_end_epoch=bench_end_epoch,
                abort_reason=abort_reason,
                supervisor_interval_sec=supervisor_interval_sec,
                vram_stop_mib=vram_stop_mib,
                runtime_budget_sec=runtime_budget_sec,
                force_unload=(abort_reason is not None or runner_rc != 0),
                docker_runner_container_name=docker_runner_container_name,
                hb_path=hb_path,
                stop_flag_path=stop_flag_path,
                run_id=run_id,
                stop_token=stop_token,
                gpu_lease_holder_id=gpu_lease_holder_id,
                graceful_shutdown_timeout_sec=graceful_shutdown_timeout_sec,
            )
        except BaseException as exc:
            if bench_end_epoch is None:
                bench_end_epoch = time.time()
            return _finalize_orchestration(
                out_dir=out_dir,
                csv_path=csv_path,
                ledger_jsonl=ledger_jsonl,
                sup_proc=sup_proc,
                run_proc=run_proc,
                ollama_url=ollama_url,
                model_name=model_name,
                unload_deadline_sec=unload_deadline_sec,
                unload_fn=_unload,
                bench_start_epoch=bench_start_epoch,
                bench_end_epoch=bench_end_epoch,
                abort_reason=f"ORCHESTRATOR_EXCEPTION:{type(exc).__name__}:{exc}",
                supervisor_interval_sec=supervisor_interval_sec,
                vram_stop_mib=vram_stop_mib,
                runtime_budget_sec=runtime_budget_sec,
                force_unload=True,
                docker_runner_container_name=docker_runner_container_name,
                hb_path=hb_path,
                stop_flag_path=stop_flag_path,
                run_id=run_id,
                stop_token=stop_token,
                gpu_lease_holder_id=gpu_lease_holder_id,
                graceful_shutdown_timeout_sec=graceful_shutdown_timeout_sec,
            )


def _read_observed_lease_token(hb_path: Path | None) -> int | None:
    if hb_path is None or not hb_path.exists():
        return None
    try:
        hb = json.loads(hb_path.read_text(encoding="utf-8"))
        tok = hb.get("gpu_admission_fencing_token")
        return int(tok) if isinstance(tok, int) and not isinstance(tok, bool) else None
    except Exception:
        return None


def _finalize_orchestration(
    *,
    out_dir: Path,
    csv_path: Path,
    ledger_jsonl: Path,
    sup_proc: subprocess.Popen[Any] | None,
    run_proc: subprocess.Popen[Any] | None,
    ollama_url: str,
    model_name: str,
    unload_deadline_sec: float,
    unload_fn: Any,
    bench_start_epoch: float | None,
    bench_end_epoch: float | None,
    abort_reason: str | None,
    supervisor_interval_sec: float,
    vram_stop_mib: float,
    runtime_budget_sec: float,
    force_unload: bool,
    docker_runner_container_name: str | None = None,
    hb_path: Path | None = None,
    stop_flag_path: Path | None = None,
    run_id: str | None = None,
    stop_token: str | None = None,
    gpu_lease_holder_id: str | None = None,
    graceful_shutdown_timeout_sec: float = 5.0,
) -> dict[str, Any]:
    # 1. Terminate runner first if still alive (and remove isolated Docker runner container if running!)
    if docker_runner_container_name and run_proc is not None and run_proc.poll() is None:
        try:
            subprocess.run(["docker", "rm", "-f", docker_runner_container_name], capture_output=True, timeout=8)
        except Exception:
            pass
    runner_rc = _terminate_proc_safely(run_proc, wait_sec=5.0)

    # 2. Keep supervisor ACTIVE until strict empty Ollama /api/ps == [] quiescence is verified!
    cleanup_unload: dict[str, Any] | None = None
    if force_unload or bench_start_epoch is not None:
        cleanup_unload = unload_fn(model_name, base_url=ollama_url, max_wait_sec=unload_deadline_sec)

    # 3. Capture exact benchmark-owned lease fencing token BEFORE requesting cooperative supervisor shutdown
    observed_lease_token = _read_observed_lease_token(hb_path)
    graceful_wait_cap = min(max(0.2, float(graceful_shutdown_timeout_sec)), 5.0)

    forced_supervisor_termination = False
    cooperative_shutdown_requested = False
    supervisor_rc: int | None = None

    if sup_proc is not None:
        if sup_proc.poll() is not None:
            supervisor_rc = sup_proc.returncode
        elif stop_flag_path is not None and run_id and stop_token:
            cooperative_shutdown_requested = True
            write_run_stop_flag(stop_flag_path, run_id=run_id, stop_token=stop_token)
            try:
                supervisor_rc = sup_proc.wait(timeout=graceful_wait_cap)
            except subprocess.TimeoutExpired:
                forced_supervisor_termination = True
                supervisor_rc = _terminate_proc_safely(sup_proc, wait_sec=2.0)
        else:
            supervisor_rc = _terminate_proc_safely(sup_proc, wait_sec=graceful_wait_cap)

    # 4. Verify benchmark-owned GPU lease cleanup (failsafe ONLY for our exact holder+token; NEVER releases foreign lease!)
    lease_cleanup_verified = True
    failsafe_lease_release_used = False
    lease_cleanup_detail = "NO_LEASE_CONFIGURED"

    if gpu_lease_holder_id:
        p_ok, cur_holder, cur_tok = inspect_benchmark_gpu_lease_holder()
        if not p_ok:
            lease_cleanup_verified = False
            lease_cleanup_detail = "PG17_LEASE_INSPECT_FAILED"
        elif cur_holder == gpu_lease_holder_id:
            # Supervisor failed to release our own lease (e.g. forced termination) -> run fenced failsafe!
            failsafe_lease_release_used = True
            tok_to_release = observed_lease_token if observed_lease_token is not None else cur_tok
            if tok_to_release is not None:
                rel_ok = release_benchmark_gpu_admission_lock(gpu_lease_holder_id, tok_to_release)
                p2_ok, after_holder, _ = inspect_benchmark_gpu_lease_holder()
                lease_cleanup_verified = bool(rel_ok and p2_ok and after_holder != gpu_lease_holder_id)
                lease_cleanup_detail = (
                    f"FAILSAFE_RELEASED:token={tok_to_release}"
                    if lease_cleanup_verified
                    else f"FAILSAFE_RELEASE_FAILED:token={tok_to_release}"
                )
            else:
                lease_cleanup_verified = False
                lease_cleanup_detail = "FAILSAFE_MISSING_FENCING_TOKEN"
        elif cur_holder is None:
            lease_cleanup_verified = True
            lease_cleanup_detail = "RELEASED_CLEANLY_BY_SUPERVISOR"
        else:
            # Foreign owner holds gpu:ollama:0 — NEVER touch it, and verify our holder does not own it!
            lease_cleanup_verified = True
            lease_cleanup_detail = f"FOREIGN_LEASE_UNTOUCHED:{cur_holder}"

    # 5. Check final supervisor heartbeat status (when cooperative shutdown was requested)
    final_hb_status: str | None = None
    if hb_path is not None and hb_path.exists():
        try:
            final_hb_status = str(json.loads(hb_path.read_text(encoding="utf-8")).get("status") or "")
        except Exception:
            final_hb_status = "UNREADABLE"

    # 6. Evaluate telemetry CSV bound strictly to actual benchmark start/end and active inference intervals!
    active_intervals = _extract_active_inference_intervals_from_ledger(ledger_jsonl)
    telemetry_eval = evaluate_telemetry_csv(
        csv_path,
        target_interval_sec=supervisor_interval_sec,
        max_vram_mib=vram_stop_mib,
        runtime_budget_sec=runtime_budget_sec,
        benchmark_start_epoch=bench_start_epoch,
        benchmark_end_epoch=bench_end_epoch,
        active_inference_intervals=active_intervals,
    )

    safe_unload_ok = bool(cleanup_unload and cleanup_unload.get("verified")) if cleanup_unload is not None else True

    # Strict Amendment 004 pass rules:
    # - Forced termination, unexpected supervisor exit, failsafe lease release, or lease cleanup failure MUST FAIL!
    # - Failsafe cleanup NEVER converts a failed run into PASS!
    graceful_shutdown_ok = True
    if cooperative_shutdown_requested:
        graceful_shutdown_ok = (
            not forced_supervisor_termination
            and supervisor_rc == 0
            and final_hb_status == "STOPPED_CLEAN"
            and not failsafe_lease_release_used
        )
    elif forced_supervisor_termination or failsafe_lease_release_used:
        graceful_shutdown_ok = False

    if not safe_unload_ok and abort_reason is None:
        abort_reason = "SAFE_UNLOAD_UNVERIFIED_FAIL_CLOSED"
    elif forced_supervisor_termination and abort_reason is None:
        abort_reason = f"SUPERVISOR_FORCED_TERMINATION_TIMEOUT:rc={supervisor_rc}"
    elif cooperative_shutdown_requested and supervisor_rc != 0 and abort_reason is None:
        abort_reason = f"SUPERVISOR_UNEXPECTED_EXIT_ON_SHUTDOWN:rc={supervisor_rc}"
    elif not lease_cleanup_verified and abort_reason is None:
        abort_reason = f"GPU_LEASE_CLEANUP_FAILED:{lease_cleanup_detail}"
    elif failsafe_lease_release_used and abort_reason is None:
        abort_reason = f"SUPERVISOR_MISSED_LEASE_RELEASE_FAILSAFE_USED:{lease_cleanup_detail}"

    final_passed = (
        abort_reason is None
        and runner_rc == 0
        and safe_unload_ok
        and graceful_shutdown_ok
        and lease_cleanup_verified
        and bool(telemetry_eval.get("passed"))
    )

    report = {
        "orchestrator": "g03_final_orchestrator.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "passed": final_passed,
        "abort_reason": abort_reason,
        "runner_exit_code": runner_rc,
        "supervisor_exit_code": supervisor_rc,
        "cooperative_shutdown_requested": cooperative_shutdown_requested,
        "graceful_shutdown_ok": graceful_shutdown_ok,
        "forced_supervisor_termination": forced_supervisor_termination,
        "final_supervisor_heartbeat_status": final_hb_status,
        "lease_cleanup_verified": lease_cleanup_verified,
        "failsafe_lease_release_used": failsafe_lease_release_used,
        "lease_cleanup_detail": lease_cleanup_detail,
        "safe_gpu_quiescence_cleanup": cleanup_unload,
        "safe_unload_verified": safe_unload_ok,
        "benchmark_window_epoch": {"start": bench_start_epoch, "end": bench_end_epoch},
        "active_inference_intervals_count": len(active_intervals),
        "telemetry_gate_evaluation": telemetry_eval,
    }
    (out_dir / "orchestrator_final_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def _read_backend_postgres_dsn_redacted() -> str:
    """Read existing POSTGRES_DSN from QBankCTU-backend env (never logged or written to disk!)."""
    cp = subprocess.run(
        ["docker", "exec", "QBankCTU-backend", "printenv", "POSTGRES_DSN"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if cp.returncode != 0 or not cp.stdout.strip():
        raise RuntimeError("Unable to obtain POSTGRES_DSN from QBankCTU-backend container")
    return cp.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser(description="G03 Final Single-Entry Orchestrator (Supervisor + Runner + PG17 + Telemetry Gate)")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--datasets-root", default=r"D:\NCKH_DATASETS\holdout_final_candidates")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--binding-registry", required=True, help="Fixed canonical single-run binding registry JSON path")
    ap.add_argument(
        "--runner-mode",
        choices=("docker_isolated", "host_direct"),
        default="docker_isolated",
        help="docker_isolated runs runner inside frozen qbankctu/backend:3.1.0 on internal PG17/Ollama network (default)",
    )
    ap.add_argument(
        "--ollama-url",
        default=os.environ.get("OLLAMA_BASE_URL", "docker-exec://QBankCTU-backend/http://ollama:11434"),
        help="Host supervisor Ollama probe URL (docker-exec://QBankCTU-backend/http://ollama:11434 for internal network)",
    )
    ap.add_argument("--interval-sec", type=float, default=1.0)
    ap.add_argument("--runtime-budget-sec", type=float, default=2400.0)
    args = ap.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    sup_dir = out_dir / "supervisor"
    sup_script = str(_HERE.parent / "g03_final_resource_supervisor.py")
    run_script = str(_HERE.parent / "g03_final_acceptance_runner.py")
    manifest_p = Path(args.manifest).resolve()
    datasets_p = Path(args.datasets_root).resolve()
    binding_p = Path(args.binding_registry).resolve()
    binding_p.parent.mkdir(parents=True, exist_ok=True)
    lease_holder = f"g03-bench-{args.run_id}"[:60]
    stop_token = uuid4().hex
    safe_rid = "".join(c if c.isalnum() or c in "-_" else "_" for c in args.run_id)[:40]
    stop_flag_path = sup_dir / f"stop_flag_{safe_rid}_{stop_token[:8]}.json"

    sup_cmd = [
        sys.executable,
        sup_script,
        "--out-dir",
        str(sup_dir),
        "--ollama-url",
        args.ollama_url,
        "--interval-sec",
        str(args.interval_sec),
        "--hold-gpu-lease-id",
        lease_holder,
        "--stop-flag-file",
        str(stop_flag_path),
        "--run-id",
        args.run_id,
        "--stop-token",
        stop_token,
    ]

    container_name: str | None = None
    if args.runner_mode == "docker_isolated":
        pg_dsn = _read_backend_postgres_dsn_redacted()
        container_name = f"g03-final-runner-{args.run_id}"[:60].replace(" ", "-")
        run_cmd = [
            "docker",
            "run",
            "--rm",
            "--name",
            container_name,
            "--network",
            "qbankctu_qbankctu_internal",
            "-e",
            f"POSTGRES_DSN={pg_dsn}",
            "-e",
            "OLLAMA_BASE_URL=http://ollama:11434",
            "-e",
            "HF_HOME=/app/.cache/huggingface",
            "-e",
            "SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface/hub",
            "-e",
            "HF_HUB_OFFLINE=1",
            "-e",
            "TRANSFORMERS_OFFLINE=1",
            "-v",
            f"{str(_HERE.parent)}:/benchmarks:ro",
            "-v",
            f"{str(manifest_p.parent)}:/manifests:ro",
            "-v",
            f"{str(datasets_p)}:/datasets:ro",
            "-v",
            "qbankctu_qbankctu_hf_cache:/app/.cache/huggingface:ro",
            "-v",
            f"{str(out_dir)}:/out:rw",
            "-v",
            f"{str(binding_p.parent)}:/binding:rw",
            "qbankctu/backend:3.1.0",
            "python",
            "/benchmarks/g03_final_acceptance_runner.py",
            "--manifest",
            f"/manifests/{manifest_p.name}",
            "--datasets-root",
            "/datasets",
            "--out-dir",
            "/out",
            "--heartbeat-path",
            "/out/supervisor/supervisor_heartbeat.json",
            "--binding-registry",
            f"/binding/{binding_p.name}",
            "--run-id",
            args.run_id,
            "--ollama-url",
            "http://ollama:11434",
            "--no-check-supervisor-pid",
        ]
    else:
        run_cmd = [
            sys.executable,
            run_script,
            "--manifest",
            str(manifest_p),
            "--datasets-root",
            str(datasets_p),
            "--out-dir",
            str(out_dir),
            "--heartbeat-path",
            str(sup_dir / "supervisor_heartbeat.json"),
            "--run-id",
            args.run_id,
            "--binding-registry",
            str(binding_p),
            "--ollama-url",
            args.ollama_url,
        ]

    res = run_orchestrated_final_acceptance(
        supervisor_cmd=sup_cmd,
        runner_cmd=run_cmd,
        out_dir=out_dir,
        supervisor_dir=sup_dir,
        ollama_url=args.ollama_url,
        runtime_budget_sec=args.runtime_budget_sec,
        supervisor_interval_sec=args.interval_sec,
        docker_runner_container_name=container_name,
        stop_flag_path=stop_flag_path,
        run_id=args.run_id,
        stop_token=stop_token,
        gpu_lease_holder_id=lease_holder,
        graceful_shutdown_timeout_sec=5.0,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
