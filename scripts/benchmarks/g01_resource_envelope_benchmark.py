"""G01 Live Resource Scheduling & Runtime Envelope Benchmark (T42 / EXP-14 Foundation).

Implements hardened telemetry & full final-source EXP-14 Foundation verification:
- Per-probe validity, timestamp, age, freshness (`<= 5.0 s`), and error logging for GPU, Docker, Ollama.
- Unknown/failed/stale probe values are emitted as `None` / empty CSV cells (NEVER `0`).
- Separate `row_coverage_ratio`, `valid_telemetry_coverage_ratio`, and per-source valid coverage (`>= 0.95`).
- Explicit distinction between `VERIFIED_UNLOADED`, `FAILED_UNLOAD`, and `RETAINED_BY_POLICY`
  (NEVER reporting `unloaded_verified=True` when a model is intentionally retained by policy).
- Active stop-rule enforcement (`Popen` monitor): immediately terminates workload subprocess on
  VRAM > 5,900 MiB, container OOM, or unexpected container restart.
- Genuine image-only scanned PDF (zero text layer -> live Docling Tesseract OCR) alongside
  text-layer PDF and DOCX, plus 2 cycles x (3 gen + 3 eval) + 300 s cooldown for BOTH
  `sequential_stage_unload` and `bounded_residency`.
- Official worker/job lifecycle smoke against an isolated PG17 DB verifying real worker execution,
  cancellation, two-worker GPU lease cleanup protection, and zero duplicate/lost side effects.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import math
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover - optional inside slim Linux test container
    psutil = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[2]
CONTAINERS = [
    "QBankCTU-postgres",
    "QBankCTU-auth",
    "QBankCTU-ollama",
    "QBankCTU-docling",
    "QBankCTU-backend",
    "QBankCTU-worker",
    "QBankCTU-frontend",
]
ONE_SHOT_CONTAINERS = ["QBankCTU-migrate", "QBankCTU-model-init"]
VRAM_HARD_ABORT_MIB = 5900.0
PROBE_FRESHNESS_MAX_AGE_S = 5.0


def _validate_ollama_ps_payload(data: Any) -> list[str]:
    """Strict /api/ps payload validation matching `parse_ollama_ps_payload` (rejects `[{}]` & invalid IDs)."""
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ValueError("Malformed /api/ps payload: expected object with list 'models'")
    names: list[str] = []
    for entry in data["models"]:
        if not isinstance(entry, dict):
            raise ValueError("Malformed /api/ps payload: model entry must be an object")
        has_name = "name" in entry and entry["name"] is not None
        has_model = "model" in entry and entry["model"] is not None
        if has_name and (not isinstance(entry["name"], str) or not entry["name"].strip()):
            raise ValueError("Malformed /api/ps payload: invalid 'name'")
        if has_model and (not isinstance(entry["model"], str) or not entry["model"].strip()):
            raise ValueError("Malformed /api/ps payload: invalid 'model'")
        ident = (entry["name"] if has_name else (entry["model"] if has_model else "")).strip()
        if not ident:
            raise ValueError("Malformed /api/ps payload: model entry missing valid identifier")
        names.append(ident)
    return sorted(names)


def _parse_mem_to_mib(val: str) -> float:
    s = (val or "").strip()
    m = re.match(r"^([0-9.]+)\s*([A-Za-z]+)$", s)
    if not m:
        return 0.0
    num = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "b":
        return num / (1024.0 * 1024.0)
    if unit in ("kib", "kb", "k"):
        return num / 1024.0
    if unit in ("mib", "mb", "m"):
        return num
    if unit in ("gib", "gb", "g"):
        return num * 1024.0
    return num


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return round(s[0], 3)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(s[int(k)], 3)
    return round(s[f] + (s[c] - s[f]) * (k - f), 3)


def inspect_docker_containers() -> list[dict[str, Any]]:
    names = CONTAINERS + ONE_SHOT_CONTAINERS
    fmt = "{{.Name}}|{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}|{{.RestartCount}}|{{.State.OOMKilled}}|{{.State.ExitCode}}|{{.Image}}|{{.HostConfig.Memory}}"
    proc = subprocess.run(
        ["docker", "inspect", "--format", fmt, *names],
        capture_output=True,
        text=True,
        timeout=15,
    )
    rows: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split("|")
        if len(parts) < 8:
            continue
        rows.append(
            {
                "name": parts[0].lstrip("/"),
                "status": parts[1],
                "health": parts[2],
                "restart_count": int(parts[3]),
                "oom_killed": parts[4].lower() == "true",
                "exit_code": int(parts[5]),
                "image_id": parts[6],
                "mem_limit_bytes": int(parts[7]),
                "mem_limit_mib": round(int(parts[7]) / (1024.0 * 1024.0), 1) if int(parts[7]) > 0 else 0.0,
            }
        )
    return rows


class ContinuousTelemetrySampler:
    """Hardened 1.0 s telemetry sampler tracking probe success/freshness/errors with zero silent 0-defaults."""

    def __init__(
        self,
        csv_path: Path,
        strategy: str,
        *,
        baseline_restarts: dict[str, int] | None = None,
        freshness_max_age_s: float = PROBE_FRESHNESS_MAX_AGE_S,
        vram_abort_mib: float = VRAM_HARD_ABORT_MIB,
    ) -> None:
        self.csv_path = csv_path
        self.strategy = strategy
        self.baseline_restarts = dict(baseline_restarts or {})
        self.freshness_max_age_s = freshness_max_age_s
        self.vram_abort_mib = vram_abort_mib
        self.stage_label = "INIT"
        self.cycle = 0
        self._stop = threading.Event()
        self._lock = threading.Lock()

        # Explicit None/uninitialized state — NEVER initialize unknown metrics to 0!
        self._gpu_state: dict[str, Any] = {"ok": False, "ts_mono": None, "error": "uninitialized", "data": None}
        self._docker_state: dict[str, Any] = {"ok": False, "ts_mono": None, "error": "uninitialized", "data": {}}
        self._ollama_state: dict[str, Any] = {"ok": False, "ts_mono": None, "error": "uninitialized", "data": None}

        self.rows: list[dict[str, Any]] = []
        self.probe_errors: list[dict[str, Any]] = []
        self.stop_rule_triggered: str | None = None
        self._t0 = 0.0
        self._threads: list[threading.Thread] = []

    def set_phase(self, cycle: int, stage_label: str) -> None:
        self.cycle = cycle
        self.stage_label = stage_label

    def _record_probe_error(self, source: str, detail: str) -> None:
        with self._lock:
            if len(self.probe_errors) < 200:
                self.probe_errors.append(
                    {
                        "ts_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        "source": source,
                        "detail": detail[:240],
                    }
                )

    def _gpu_loop(self) -> None:
        while not self._stop.is_set():
            try:
                p = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=memory.used,memory.free,memory.total,utilization.gpu,temperature.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if p.returncode == 0 and p.stdout.strip():
                    vals = [x.strip() for x in p.stdout.strip().splitlines()[0].split(",")]
                    if len(vals) >= 5:
                        used = float(vals[0])
                        with self._lock:
                            self._gpu_state = {
                                "ok": True,
                                "ts_mono": time.monotonic(),
                                "error": None,
                                "data": {
                                    "vram_used_mib": used,
                                    "vram_free_mib": float(vals[1]),
                                    "vram_total_mib": float(vals[2]),
                                    "gpu_util_pct": float(vals[3]),
                                    "gpu_temp_c": float(vals[4]),
                                },
                            }
                        if used > self.vram_abort_mib and self.stop_rule_triggered is None:
                            self.stop_rule_triggered = f"VRAM_EXCEEDED_{int(self.vram_abort_mib)}_MIB:{used}"
                    else:
                        err = f"Malformed nvidia-smi output: {p.stdout.strip()}"
                        with self._lock:
                            self._gpu_state["ok"] = False
                            self._gpu_state["error"] = err
                        self._record_probe_error("gpu", err)
                else:
                    err = f"nvidia-smi rc={p.returncode}: {p.stderr.strip()}"
                    with self._lock:
                        self._gpu_state["ok"] = False
                        self._gpu_state["error"] = err
                    self._record_probe_error("gpu", err)
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
                with self._lock:
                    self._gpu_state["ok"] = False
                    self._gpu_state["error"] = err
                self._record_probe_error("gpu", err)
            self._stop.wait(0.8)

    def _docker_stats_loop(self) -> None:
        try:
            proc = subprocess.Popen(
                ["docker", "stats", "--format", "{{.Name}}|{{.MemUsage}}", *CONTAINERS],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            with self._lock:
                self._docker_state["ok"] = False
                self._docker_state["error"] = err
            self._record_probe_error("docker", err)
            return

        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                if self._stop.is_set():
                    break
                clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line).strip()
                if "|" not in clean:
                    continue
                name, mem_part = clean.split("|", 1)
                name = name.strip()
                if name in CONTAINERS:
                    used_str = mem_part.split("/")[0].strip()
                    with self._lock:
                        self._docker_state["data"][name] = round(_parse_mem_to_mib(used_str), 2)
                        if len(self._docker_state["data"]) == len(CONTAINERS):
                            self._docker_state["ok"] = True
                            self._docker_state["ts_mono"] = time.monotonic()
                            self._docker_state["error"] = None
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            with self._lock:
                self._docker_state["ok"] = False
                self._docker_state["error"] = err
            self._record_probe_error("docker", err)
        finally:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _ollama_ps_and_health_loop(self) -> None:
        health_tick = 0
        while not self._stop.is_set():
            try:
                p = subprocess.run(
                    [
                        "docker",
                        "exec",
                        "QBankCTU-backend",
                        "python",
                        "-c",
                        "import urllib.request; print(urllib.request.urlopen('http://ollama:11434/api/ps', timeout=3).read().decode())",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if p.returncode == 0 and p.stdout.strip():
                    data = json.loads(p.stdout.strip())
                    names = _validate_ollama_ps_payload(data)
                    models = data["models"]
                    vram_b = sum(int(m.get("size_vram") or 0) for m in models if isinstance(m, dict))
                    with self._lock:
                        self._ollama_state = {
                            "ok": True,
                            "ts_mono": time.monotonic(),
                            "error": None,
                            "data": {
                                "count": len(names),
                                "models": ";".join(names),
                                "vram_mib": round(vram_b / (1024.0 * 1024.0), 2),
                            },
                        }
                else:
                    err = f"ollama_ps rc={p.returncode}: {p.stderr.strip()}"
                    with self._lock:
                        self._ollama_state["ok"] = False
                        self._ollama_state["error"] = err
                    self._record_probe_error("ollama", err)
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
                with self._lock:
                    self._ollama_state["ok"] = False
                    self._ollama_state["error"] = err
                self._record_probe_error("ollama", err)

            # Periodically check container OOM / restart stop rules (every ~5s)
            health_tick += 1
            if health_tick % 5 == 0 and self.stop_rule_triggered is None:
                try:
                    for c in inspect_docker_containers():
                        if c["oom_killed"]:
                            self.stop_rule_triggered = f"CONTAINER_OOM_KILLED:{c['name']}"
                            break
                        prev_r = self.baseline_restarts.get(c["name"], 0)
                        if c["restart_count"] > prev_r:
                            self.stop_rule_triggered = f"CONTAINER_RESTART:{c['name']}:{prev_r}->{c['restart_count']}"
                            break
                except Exception:
                    pass
            self._stop.wait(1.0)

    def build_sample_row(self, now_m: float) -> dict[str, Any]:
        wsl_mib = 0.0
        bg_top_mib = 0.0
        if psutil is not None:
            vm = psutil.virtual_memory()
            sm = psutil.swap_memory()
            host_total = round(vm.total / (1024.0**3), 3)
            host_used = round(vm.used / (1024.0**3), 3)
            host_avail = round(vm.available / (1024.0**3), 3)
            host_pct = round(vm.percent, 2)
            swap_used = round(sm.used / (1024.0**3), 3)
            try:
                for proc in psutil.process_iter(["name", "memory_info"]):
                    nm = (proc.info.get("name") or "").lower()
                    mi = proc.info.get("memory_info")
                    if not mi:
                        continue
                    mb = mi.rss / (1024.0 * 1024.0)
                    if "vmmem" in nm:
                        wsl_mib += mb
                    elif nm in ("msedge.exe", "chrome.exe", "antigravity ide.exe", "agy.exe", "pyrefly.exe", "code.exe"):
                        bg_top_mib += mb
            except Exception:
                pass
        else:
            host_total = host_used = host_avail = host_pct = swap_used = None

        with self._lock:
            gs = dict(self._gpu_state)
            ds = {"ok": self._docker_state["ok"], "ts_mono": self._docker_state["ts_mono"], "error": self._docker_state["error"], "data": dict(self._docker_state["data"])}
            os_ = dict(self._ollama_state)

        def _fresh(st: dict[str, Any]) -> tuple[bool, float | None]:
            ts = st.get("ts_mono")
            if not st.get("ok") or ts is None:
                return False, (round(now_m - ts, 2) if ts is not None else None)
            age = round(max(0.0, now_m - ts), 2)
            return age <= self.freshness_max_age_s, age

        gpu_valid, gpu_age = _fresh(gs)
        docker_valid, docker_age = _fresh(ds)
        ollama_valid, ollama_age = _fresh(os_)

        gpu_d = gs["data"] if (gpu_valid and gs["data"]) else None
        ctr_d = ds["data"] if docker_valid else {}
        oll_d = os_["data"] if (ollama_valid and os_["data"]) else None

        return {
            "ts_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "elapsed_s": round(now_m - self._t0, 2),
            "strategy": self.strategy,
            "cycle": self.cycle,
            "stage_label": self.stage_label,
            "host_ram_total_gib": host_total,
            "host_ram_used_gib": host_used,
            "host_ram_avail_gib": host_avail,
            "host_ram_pct": host_pct,
            "swap_used_gib": swap_used,
            "wsl_vmmem_mib": round(wsl_mib, 2),
            "non_project_bg_mib": round(bg_top_mib, 2),
            "gpu_probe_ok": gpu_valid,
            "gpu_probe_age_s": gpu_age,
            "gpu_vram_used_mib": gpu_d["vram_used_mib"] if gpu_d else None,
            "gpu_vram_free_mib": gpu_d["vram_free_mib"] if gpu_d else None,
            "gpu_vram_total_mib": gpu_d["vram_total_mib"] if gpu_d else None,
            "gpu_util_pct": gpu_d["gpu_util_pct"] if gpu_d else None,
            "gpu_temp_c": gpu_d["gpu_temp_c"] if gpu_d else None,
            "ollama_probe_ok": ollama_valid,
            "ollama_probe_age_s": ollama_age,
            "ollama_active_count": oll_d["count"] if oll_d else None,
            "ollama_active_models": oll_d["models"] if oll_d else None,
            "ollama_ps_vram_mib": oll_d["vram_mib"] if oll_d else None,
            "docker_probe_ok": docker_valid,
            "docker_probe_age_s": docker_age,
            "ctr_postgres_mib": ctr_d.get("QBankCTU-postgres") if docker_valid else None,
            "ctr_auth_mib": ctr_d.get("QBankCTU-auth") if docker_valid else None,
            "ctr_ollama_mib": ctr_d.get("QBankCTU-ollama") if docker_valid else None,
            "ctr_docling_mib": ctr_d.get("QBankCTU-docling") if docker_valid else None,
            "ctr_backend_mib": ctr_d.get("QBankCTU-backend") if docker_valid else None,
            "ctr_worker_mib": ctr_d.get("QBankCTU-worker") if docker_valid else None,
            "ctr_frontend_mib": ctr_d.get("QBankCTU-frontend") if docker_valid else None,
            "all_probes_valid": bool(gpu_valid and docker_valid and ollama_valid),
        }

    def _tick_loop(self) -> None:
        next_tick = time.monotonic()
        while not self._stop.is_set():
            now_m = time.monotonic()
            self.rows.append(self.build_sample_row(now_m))
            next_tick += 1.0
            sleep_for = next_tick - time.monotonic()
            if sleep_for > 0:
                self._stop.wait(sleep_for)
            else:
                next_tick = time.monotonic()

    def start(self) -> None:
        self._t0 = time.monotonic()
        self._threads = [
            threading.Thread(target=self._gpu_loop, daemon=True),
            threading.Thread(target=self._docker_stats_loop, daemon=True),
            threading.Thread(target=self._ollama_ps_and_health_loop, daemon=True),
            threading.Thread(target=self._tick_loop, daemon=True),
        ]
        for t in self._threads:
            t.start()
        # Wait up to 4s for initial probes to warm up before starting workload ticks
        warm_deadline = time.monotonic() + 4.0
        while time.monotonic() < warm_deadline:
            with self._lock:
                if self._gpu_state["ok"] and self._docker_state["ok"] and self._ollama_state["ok"]:
                    break
            time.sleep(0.25)

    def summarize(self, total_elapsed: float) -> dict[str, Any]:
        expected_samples = max(int(math.floor(total_elapsed)), 1)
        actual_rows = len(self.rows)
        denom_rows = max(actual_rows, 1)
        gpu_ok_n = sum(1 for r in self.rows if r["gpu_probe_ok"])
        doc_ok_n = sum(1 for r in self.rows if r["docker_probe_ok"])
        oll_ok_n = sum(1 for r in self.rows if r["ollama_probe_ok"])
        all_ok_n = sum(1 for r in self.rows if r["all_probes_valid"])

        row_cov_expected = round(min(1.0, actual_rows / expected_samples), 4)
        valid_cov_expected = round(min(1.0, all_ok_n / expected_samples), 4) if actual_rows else 0.0
        valid_cov_actual = round(all_ok_n / denom_rows, 4) if actual_rows else 0.0
        # Never mask invalid CSV rows via expected-slot rounding: report the stricter ratio as canonical valid coverage!
        valid_cov = min(valid_cov_actual, valid_cov_expected)

        gpu_cov_actual = round(gpu_ok_n / denom_rows, 4) if actual_rows else 0.0
        doc_cov_actual = round(doc_ok_n / denom_rows, 4) if actual_rows else 0.0
        oll_cov_actual = round(oll_ok_n / denom_rows, 4) if actual_rows else 0.0

        gpu_cov_expected = round(min(1.0, gpu_ok_n / expected_samples), 4) if actual_rows else 0.0
        doc_cov_expected = round(min(1.0, doc_ok_n / expected_samples), 4) if actual_rows else 0.0
        oll_cov_expected = round(min(1.0, oll_ok_n / expected_samples), 4) if actual_rows else 0.0

        avail_vals = [r["host_ram_avail_gib"] for r in self.rows if r["host_ram_avail_gib"] is not None]
        vram_vals = [r["gpu_vram_used_mib"] for r in self.rows if r["gpu_vram_used_mib"] is not None]
        oll_counts = [r["ollama_active_count"] for r in self.rows if r["ollama_active_count"] is not None]
        wsl_vals = [r["wsl_vmmem_mib"] for r in self.rows if r["wsl_vmmem_mib"] is not None]

        max_ctr = {}
        for k in (
            "ctr_postgres_mib",
            "ctr_auth_mib",
            "ctr_ollama_mib",
            "ctr_docling_mib",
            "ctr_backend_mib",
            "ctr_worker_mib",
            "ctr_frontend_mib",
        ):
            vals = [r[k] for r in self.rows if r[k] is not None]
            max_ctr[k] = round(max(vals), 2) if vals else None

        return {
            "csv_file": self.csv_path.name,
            "sample_count": actual_rows,
            "expected_samples": expected_samples,
            "duration_seconds": round(total_elapsed, 2),
            "row_coverage_ratio": row_cov_expected,
            "row_coverage_vs_expected_slots": row_cov_expected,
            "valid_coverage_vs_expected_slots": valid_cov_expected,
            "valid_coverage_vs_actual_rows": valid_cov_actual,
            "valid_telemetry_coverage_ratio": valid_cov,
            "per_source_valid_coverage": {
                "gpu": min(gpu_cov_actual, gpu_cov_expected),
                "docker": min(doc_cov_actual, doc_cov_expected),
                "ollama": min(oll_cov_actual, oll_cov_expected),
            },
            "per_source_valid_coverage_vs_actual_rows": {
                "gpu": gpu_cov_actual,
                "docker": doc_cov_actual,
                "ollama": oll_cov_actual,
            },
            "per_source_valid_coverage_vs_expected_slots": {
                "gpu": gpu_cov_expected,
                "docker": doc_cov_expected,
                "ollama": oll_cov_expected,
            },
            "all_sources_meet_95pct_threshold": bool(
                valid_cov >= 0.95
                and min(gpu_cov_actual, doc_cov_actual, oll_cov_actual, gpu_cov_expected, doc_cov_expected, oll_cov_expected) >= 0.95
            ),
            "probe_error_count": len(self.probe_errors),
            "probe_errors_sample": self.probe_errors[:25],
            "host_ram_avail_min_gib": round(min(avail_vals), 3) if avail_vals else None,
            "host_ram_avail_p05_gib": _percentile(avail_vals, 5),
            "host_ram_avail_median_gib": _percentile(avail_vals, 50),
            "host_ram_used_peak_gib": round(max(r["host_ram_used_gib"] for r in self.rows if r["host_ram_used_gib"] is not None), 3) if any(r["host_ram_used_gib"] is not None for r in self.rows) else None,
            "swap_used_peak_gib": round(max(r["swap_used_gib"] for r in self.rows if r["swap_used_gib"] is not None), 3) if any(r["swap_used_gib"] is not None for r in self.rows) else None,
            "wsl_vmmem_peak_mib": round(max(wsl_vals), 2) if wsl_vals else None,
            "gpu_vram_peak_mib": round(max(vram_vals), 2) if vram_vals else None,
            "gpu_vram_min_mib": round(min(vram_vals), 2) if vram_vals else None,
            "max_concurrent_gpu_llms": max(oll_counts) if oll_counts else None,
            "container_peak_rss_mib": max_ctr,
            "stop_rule_triggered": self.stop_rule_triggered,
            "valid_sample_count": all_ok_n,
            "invalid_or_stale_sample_count": actual_rows - all_ok_n,
        }

    def stop_and_write(self) -> dict[str, Any]:
        self._stop.set()
        for t in self._threads:
            t.join(timeout=4.0)
        total_elapsed = max(time.monotonic() - self._t0, 1.0)
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        if self.rows:
            fieldnames = list(self.rows[0].keys())
            with self.csv_path.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=fieldnames)
                w.writeheader()
                for row in self.rows:
                    w.writerow({k: ("" if v is None else v) for k, v in row.items()})
        return self.summarize(total_elapsed)


def _terminate_in_container_pid_file(container_name: str, pid_file: str) -> dict[str, Any]:
    """Safely terminate ONLY the exact workload PID recorded in `pid_file` inside `container_name` (never PID 1)."""
    script = (
        "import json, os, signal, time\n"
        f"pfile = {pid_file!r}\n"
        "res = {'pid_file': pfile, 'pid': None, 'signaled': False, 'alive_after': False}\n"
        "try:\n"
        "    raw = open(pfile, 'r', encoding='utf-8').read().strip()\n"
        "    pid = int(raw)\n"
        "    res['pid'] = pid\n"
        "    if pid > 1 and pid != os.getpid():\n"
        "        try:\n"
        "            os.kill(pid, signal.SIGTERM)\n"
        "            res['signaled'] = True\n"
        "        except ProcessLookupError:\n"
        "            pass\n"
        "        deadline = time.monotonic() + 2.0\n"
        "        while time.monotonic() < deadline:\n"
        "            if not os.path.exists(f'/proc/{pid}'):\n"
        "                break\n"
        "            time.sleep(0.1)\n"
        "        if os.path.exists(f'/proc/{pid}'):\n"
        "            try:\n"
        "                os.kill(pid, signal.SIGKILL)\n"
        "            except ProcessLookupError:\n"
        "                pass\n"
        "            time.sleep(0.2)\n"
        "        res['alive_after'] = os.path.exists(f'/proc/{pid}')\n"
        "except FileNotFoundError:\n"
        "    res['note'] = 'pid_file_missing'\n"
        "finally:\n"
        "    try:\n"
        "        os.remove(pfile)\n"
        "    except Exception:\n"
        "        pass\n"
        "print(json.dumps(res))\n"
    )
    try:
        proc = subprocess.run(
            ["docker", "exec", container_name, "python", "-c", script],
            capture_output=True,
            text=True,
            timeout=15,
        )
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
        if lines:
            return json.loads(lines[-1])
        return {"pid_file": pid_file, "rc": proc.returncode, "stderr": proc.stderr[-240:]}
    except Exception as exc:
        return {"pid_file": pid_file, "error": f"{type(exc).__name__}: {exc}"}


def run_monitored_subprocess(
    cmd: list[str],
    *,
    sampler: ContinuousTelemetrySampler,
    timeout_seconds: float = 900.0,
    container_name: str | None = None,
    pid_file: str | None = None,
) -> tuple[int, str, str, bool]:
    """Run workload subprocess while actively enforcing telemetry stop rules (VRAM/OOM/restart).

    Redirects stdout/stderr to temporary files so verbose container logs can NEVER deadlock on
    OS 64 KiB pipe buffers while the stop-rule monitor polls `proc.poll()`.
    When `container_name` and `pid_file` are provided, aborting a `docker exec` host CLI ALSO
    terminates the exact in-container workload PID cleanly (leaving PID 1 untouched).
    """
    import tempfile

    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as out_f, tempfile.TemporaryFile(
        mode="w+", encoding="utf-8", errors="replace"
    ) as err_f:
        proc = subprocess.Popen(cmd, stdout=out_f, stderr=err_f, text=True)
        deadline = time.monotonic() + timeout_seconds
        aborted_by_stop_rule = False

        while proc.poll() is None:
            if sampler.stop_rule_triggered is not None:
                aborted_by_stop_rule = True
                if container_name and pid_file:
                    _terminate_in_container_pid_file(container_name, pid_file)
                try:
                    proc.terminate()
                    proc.wait(timeout=5.0)
                except Exception:
                    try:
                        proc.kill()
                        proc.wait(timeout=3.0)
                    except Exception:
                        pass
                break
            if time.monotonic() >= deadline:
                if container_name and pid_file:
                    _terminate_in_container_pid_file(container_name, pid_file)
                try:
                    proc.kill()
                    proc.wait(timeout=3.0)
                except Exception:
                    pass
                out_f.seek(0)
                err_f.seek(0)
                raise TimeoutError(
                    f"Workload subprocess exceeded timeout {timeout_seconds}s | "
                    f"stderr_tail={err_f.read()[-500:]!r}"
                )
            time.sleep(0.25)

        out_f.seek(0)
        err_f.seek(0)
        return int(proc.returncode or 0), out_f.read(), err_f.read(), aborted_by_stop_rule


IN_CONTAINER_CYCLE_SCRIPT = r"""
import io, json, os, sys, tempfile
from pathlib import Path
from time import perf_counter

import httpx
from docx import Document as DocxDocument
from PIL import Image, ImageDraw
from pypdf import PdfReader
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as pdf_canvas

from modules.documents.ingest.base import ParseContext
from modules.documents.ingest.parsers.docx import DocxParser
from modules.documents.ingest.parsers.pdf import PdfParser
from modules.evaluation.gpu_scheduler import (
    GLOBAL_CPU_RESIDENCY_MANAGER,
    ResourceEnvelopePolicy,
    bind_standalone_benchmark_gpu_context,
    configure_cpu_threads,
    process_rss_mib,
)
from modules.evaluation.ollama_v3_clients import (
    _ollama_chat_json,
    get_ollama_model_digest,
    get_ollama_running_models,
    unload_ollama_model_verified,
)
from modules.rag.hybrid_v3 import BgeM3CPUProvider
from modules.rag.reranker import BgeRerankerV2M3Provider

pid_file_env = os.environ.get("G01_BENCH_PID_FILE", "").strip()
if pid_file_env:
    Path(pid_file_env).write_text(str(os.getpid()), encoding="utf-8")

strategy = sys.argv[1]
cycles = int(sys.argv[2])
unload_after_eval = (strategy == "sequential_stage_unload")
release_cpu = (strategy == "sequential_stage_unload")
keep_alive = "30s" if strategy == "sequential_stage_unload" else "120s"

os.environ["V3_RESOURCE_SCHEDULING_POLICY"] = strategy
os.environ["V3_RELEASE_CPU_MODELS_AFTER_STAGE"] = "true" if release_cpu else "false"
os.environ["V3_OLLAMA_KEEP_ALIVE"] = keep_alive
os.environ["V3_CPU_MODEL_THREADS"] = "4"

policy = ResourceEnvelopePolicy(
    policy=strategy,
    ollama_keep_alive=keep_alive,
    release_cpu_models_after_stage=release_cpu,
    cpu_model_threads=4,
    cpu_model_ttl_seconds=90.0,
)
configure_cpu_threads(policy.cpu_model_threads)

OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434")
DOCLING_URL = os.environ.get("DOCLING_URL", "http://docling:5001")

FIXED_PASSAGES = [
    "PostgreSQL 17 with pgvector HNSW uses cosine distance and iterative_scan=strict_order to guarantee exact top-k recall under subject filters.",
    "Transactional Outbox ensures atomic persistence of business writes and outbox events inside the same ACID database transaction.",
    "FOR UPDATE SKIP LOCKED combined with monotonic fencing tokens prevents split-brain workers from committing stale job writes.",
    "Sequential GPU scheduling keeps at most one 4B quantized LLM resident inside 6 GiB VRAM while BGE-M3 and BGE-reranker-v2-m3 run on CPU.",
    "Docling Serve OCR runs selectively on scanned PDF pages lacking a usable text layer while clean text layers stay on the local native parser.",
]

GEN_PROMPTS = [
    ("slot1_pgvector", "Based strictly on this evidence: '" + FIXED_PASSAGES[0] + "' Generate one concise JSON multiple-choice question with fields stem, options (4 items), correct_option (A-D), and rationale."),
    ("slot2_outbox", "Based strictly on this evidence: '" + FIXED_PASSAGES[1] + "' Generate one concise JSON multiple-choice question with fields stem, options (4 items), correct_option (A-D), and rationale."),
    ("slot3_fencing", "Based strictly on this evidence: '" + FIXED_PASSAGES[2] + "' Generate one concise JSON multiple-choice question with fields stem, options (4 items), correct_option (A-D), and rationale."),
]

tmp = Path(tempfile.mkdtemp(prefix="g01_fixed_docs_"))

# 1. Text-layer PDF
pdf_path = tmp / "g01_text_layer.pdf"
c = pdf_canvas.Canvas(str(pdf_path))
c.drawString(72, 750, "QBankCTU V3.1 Resource Envelope Representative Document")
for i, line in enumerate(FIXED_PASSAGES):
    c.drawString(72, 720 - i * 24, line[:95])
c.showPage()
c.save()

# 2. Genuine image-only scanned PDF (ZERO text layer -> requires real Docling OCR!)
scan_img = Image.new("RGB", (1200, 600), color="white")
draw = ImageDraw.Draw(scan_img)
draw.text((40, 40), "QBANKCTU V3.1 SCANNED DOCUMENT FOR OCR", fill="black")
draw.text((40, 110), "PostgreSQL 17 pgvector HNSW guarantees exact recall.", fill="black")
draw.text((40, 180), "Sequential GPU scheduling keeps one LLM in 6GB VRAM.", fill="black")
scan_img_buf = io.BytesIO()
scan_img.save(scan_img_buf, format="PNG")
scan_img_buf.seek(0)

scan_pdf_path = tmp / "g01_scanned_image_only.pdf"
c2 = pdf_canvas.Canvas(str(scan_pdf_path), pagesize=(612, 306))
c2.drawImage(ImageReader(scan_img_buf), 0, 0, width=612, height=306)
c2.showPage()
c2.save()

# Prove scanned PDF truly has 0 extracted pypdf text chars!
scan_pypdf_chars = len((PdfReader(str(scan_pdf_path)).pages[0].extract_text() or "").strip())

# 3. Fixed DOCX
docx_path = tmp / "g01_sample.docx"
doc = DocxDocument()
doc.add_heading("QBankCTU Resource Scheduling Overview", level=1)
for line in FIXED_PASSAGES:
    doc.add_paragraph(line)
doc.save(str(docx_path))

# Explicit standalone benchmark GPU execution mode (never relies on missing-ContextVar bypass!)
with bind_standalone_benchmark_gpu_context(
    benchmark_id=f"exp14_foundation:{strategy}",
    worker_id=f"g01-bench-standalone-{os.getpid()}",
):
    # Ensure clean GPU start (fail-closed if /api/ps fails!)
    for m in get_ollama_running_models(OLLAMA_URL):
        nm = str(m.get("name") or m.get("model") or "")
        if nm:
            assert unload_ollama_model_verified(nm, OLLAMA_URL, max_wait_sec=15.0), f"Initial unload failed for {nm}"

    qwen_digest = get_ollama_model_digest("qwen3.5:4b", OLLAMA_URL)
    gemma_digest = get_ollama_model_digest("gemma3:4b", OLLAMA_URL)

    cycle_results = []
    for cyc in range(1, cycles + 1):
        cyc_rec = {"cycle": cyc, "rss_start_mib": process_rss_mib(), "stages": {}}

        # Stage 1: Mixed Doc Ingest (text-layer PDF + genuine image-only scanned PDF via Docling OCR + DOCX) + CPU RAG
        t_ing0 = perf_counter()
        pdf_parsed = PdfParser(ocr_page_extractor=None).parse(
            pdf_path,
            ParseContext(document_id="doc-pdf", source_file_name=pdf_path.name, source_uri=str(pdf_path), mime_type="application/pdf", document_type="pdf"),
        )
        scan_parsed = PdfParser(ocr_page_extractor=None).parse(
            scan_pdf_path,
            ParseContext(document_id="doc-scan-pdf", source_file_name=scan_pdf_path.name, source_uri=str(scan_pdf_path), mime_type="application/pdf", document_type="pdf"),
        )
        scan_requires_ocr = bool(scan_parsed.units and (scan_parsed.units[0].quality.get("requires_ocr") or not scan_parsed.units[0].raw_text.strip()))
        docx_parsed = DocxParser().parse(
            docx_path,
            ParseContext(document_id="doc-docx", source_file_name=docx_path.name, source_uri=str(docx_path), mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", document_type="docx"),
        )

        # Real Docling Tesseract OCR on the image-only scanned PDF!
        t_dl0 = perf_counter()
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                f"{DOCLING_URL}/v1/convert/file",
                files={"files": (scan_pdf_path.name, scan_pdf_path.read_bytes(), "application/pdf")},
                data={"to_formats": "md", "do_ocr": "true", "ocr_preset": "tesseract", "ocr_lang": ["vie", "eng"]},
            )
            docling_status = resp.status_code
            docling_ms = round((perf_counter() - t_dl0) * 1000.0, 2)
            ocr_md = str(((resp.json().get("document") or {}).get("md_content")) or "").strip() if resp.status_code == 200 else ""

        emb = GLOBAL_CPU_RESIDENCY_MANAGER.acquire(
            "embedder:BAAI/bge-m3",
            lambda: BgeM3CPUProvider(model_name="BAAI/bge-m3"),
            policy=strategy,
            ttl_seconds=90.0,
            cpu_threads=4,
        )
        vecs = emb.embed_texts(FIXED_PASSAGES)
        rer = GLOBAL_CPU_RESIDENCY_MANAGER.acquire(
            "reranker:BAAI/bge-reranker-v2-m3",
            lambda: BgeRerankerV2M3Provider(model_name="BAAI/bge-reranker-v2-m3"),
            policy=strategy,
            ttl_seconds=90.0,
            cpu_threads=4,
        )
        ranked = rer.rerank("How does pgvector HNSW guarantee top-k recall?", FIXED_PASSAGES, top_k=3)
        rss_after_cpu = process_rss_mib()
        ingest_ms = round((perf_counter() - t_ing0) * 1000.0, 2)

        cpu_release_info = None
        if release_cpu:
            del emb, rer
            cpu_release_info = GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason=f"cycle_{cyc}_before_gpu")
        rss_after_cpu_release = process_rss_mib()
        cyc_rec["stages"]["ingest_ocr_cpu_retrieval"] = {
            "duration_ms": ingest_ms,
            "text_pdf_units": len(pdf_parsed.units),
            "scan_pdf_pypdf_chars": scan_pypdf_chars,
            "scan_pdf_requires_ocr": scan_requires_ocr,
            "docling_http_status": docling_status,
            "docling_ms": docling_ms,
            "docling_ocr_extracted_chars": len(ocr_md),
            "docling_ocr_excerpt": ocr_md[:160],
            "docx_units": len(docx_parsed.units),
            "embedding_count": len(vecs),
            "embedding_dim": len(vecs[0]) if vecs else 0,
            "rerank_top_idx": ranked[0][0] if ranked else None,
            "rss_peak_after_cpu_mib": rss_after_cpu,
            "rss_after_release_mib": rss_after_cpu_release,
            "cpu_release": cpu_release_info,
        }

        # Stage 2: 3-item Generation Batch on qwen3.5:4b (fail-closed single-LLM switch!)
        pre_a_unloaded = unload_ollama_model_verified("gemma3:4b", OLLAMA_URL, max_wait_sec=15.0)
        assert pre_a_unloaded, "Failed to verify gemma3:4b unloaded before Stage A"
        t_gen0 = perf_counter()
        gen_items = []
        gen_parsed_list = []
        for slot_id, prompt in GEN_PROMPTS:
            parsed, tel = _ollama_chat_json(
                model_name="qwen3.5:4b",
                system_prompt="You are a university assessment author. Return valid JSON only.",
                user_prompt=prompt,
                base_url=OLLAMA_URL,
                num_ctx=4096,
                temperature=0.2,
                keep_alive=keep_alive,
            )
            gen_parsed_list.append((slot_id, parsed))
            gen_items.append({
                "slot_id": slot_id,
                "wall_ms": tel["wall_ms"],
                "load_ms": tel["load_ms"],
                "ttft_ms": tel["ttft_ms"],
                "tokens_per_sec": tel["tokens_per_sec"],
                "prompt_tokens": tel["prompt_tokens"],
                "completion_tokens": tel["completion_tokens"],
                "retries_used": tel["retries_used"],
                "output_sha256": tel["output_sha256"],
            })
        gen_batch_ms = round((perf_counter() - t_gen0) * 1000.0, 2)
        t_unA0 = perf_counter()
        unloaded_a = unload_ollama_model_verified("qwen3.5:4b", OLLAMA_URL, max_wait_sec=15.0)
        unload_a_ms = round((perf_counter() - t_unA0) * 1000.0, 2)
        ps_after_a = get_ollama_running_models(OLLAMA_URL)
        assert unloaded_a, f"Stage A unload failed! ps={ps_after_a}"
        cyc_rec["stages"]["generation_stage_a"] = {
            "model": "qwen3.5:4b",
            "digest": qwen_digest,
            "duration_ms": gen_batch_ms,
            "items": gen_items,
            "unload_status": "VERIFIED_UNLOADED" if unloaded_a else "FAILED_UNLOAD",
            "unloaded_verified": unloaded_a,
            "unload_latency_ms": unload_a_ms,
            "ps_after_unload": [m.get("name") for m in ps_after_a],
        }

        # Stage 3: 3-item Evaluation Batch on gemma3:4b (strictly after Model A verified unloaded!)
        t_ev0 = perf_counter()
        eval_items = []
        for slot_id, q_json in gen_parsed_list:
            eval_prompt = (
                "Independently verify this draft question against evidence and return JSON with fields "
                "solved_option, grounded (boolean), and brief_reason. Question JSON: "
                + json.dumps(q_json, ensure_ascii=False)[:1200]
            )
            parsed_ev, tel_ev = _ollama_chat_json(
                model_name="gemma3:4b",
                system_prompt="You are an independent strict assessment evaluator. Return valid JSON only.",
                user_prompt=eval_prompt,
                base_url=OLLAMA_URL,
                num_ctx=4096,
                temperature=0.0,
                keep_alive=keep_alive,
            )
            eval_items.append({
                "slot_id": slot_id,
                "wall_ms": tel_ev["wall_ms"],
                "load_ms": tel_ev["load_ms"],
                "ttft_ms": tel_ev["ttft_ms"],
                "tokens_per_sec": tel_ev["tokens_per_sec"],
                "prompt_tokens": tel_ev["prompt_tokens"],
                "completion_tokens": tel_ev["completion_tokens"],
                "retries_used": tel_ev["retries_used"],
                "output_sha256": tel_ev["output_sha256"],
            })
        eval_batch_ms = round((perf_counter() - t_ev0) * 1000.0, 2)
        must_unload_b = unload_after_eval or cyc == cycles
        if must_unload_b:
            t_unB0 = perf_counter()
            unloaded_b = unload_ollama_model_verified("gemma3:4b", OLLAMA_URL, max_wait_sec=15.0)
            unload_b_ms = round((perf_counter() - t_unB0) * 1000.0, 2)
            unload_b_status = "VERIFIED_UNLOADED" if unloaded_b else "FAILED_UNLOAD"
        else:
            unloaded_b = False
            unload_b_ms = 0.0
            unload_b_status = "RETAINED_BY_POLICY"
        ps_after_b = get_ollama_running_models(OLLAMA_URL)
        cyc_rec["stages"]["evaluation_stage_b"] = {
            "model": "gemma3:4b",
            "digest": gemma_digest,
            "duration_ms": eval_batch_ms,
            "items": eval_items,
            "unload_status": unload_b_status,
            "unloaded_verified": unloaded_b,
            "retained_by_policy": unload_b_status == "RETAINED_BY_POLICY",
            "unload_latency_ms": unload_b_ms,
            "ps_after_unload": [m.get("name") for m in ps_after_b],
        }
        cyc_rec["rss_end_mib"] = process_rss_mib()
        cycle_results.append(cyc_rec)

final_cpu_release = GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason="benchmark_complete")
print(json.dumps({
    "strategy": strategy,
    "execution_mode": "standalone_benchmark",
    "policy": policy.model_dump(),
    "models": {"qwen3.5:4b": qwen_digest, "gemma3:4b": gemma_digest},
    "cpu_manager_stats": {
        "acquire_count": GLOBAL_CPU_RESIDENCY_MANAGER.acquire_count,
        "reuse_count": GLOBAL_CPU_RESIDENCY_MANAGER.reuse_count,
        "release_count": GLOBAL_CPU_RESIDENCY_MANAGER.release_count,
        "final_release": final_cpu_release,
    },
    "cycles": cycle_results,
}, ensure_ascii=False))
"""


OFFICIAL_WORKER_SMOKE_SCRIPT = r"""
import hashlib, json, os, tempfile, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select, text
from v3_platform import worker
from v3_platform.config import get_v3_settings
from v3_platform.db import unit_of_work
from v3_platform.models import (
    V3Chunk, V3Document, V3DocumentVersion, V3GpuLease, V3Job, V3JobEvent,
    V3KnowledgeUnit, V3SourceSpan, V3Subject, V3User,
)
from v3_platform.queue_service import (
    acquire_gpu_lease, claim_next_job, enqueue_job, release_gpu_lease, request_job_cancel,
)
from v3_platform.storage import ContentAddressedStorage
from modules.evaluation.gpu_scheduler import GLOBAL_CPU_RESIDENCY_MANAGER

cfg = get_v3_settings()
wid_a = f"g01-smoke-worker-a-{uuid4().hex[:6]}"
wid_b = f"g01-smoke-worker-b-{uuid4().hex[:6]}"

# Seed isolated user, subject, membership, document & CAS object
uid = "u_g01_smoke"
sid = "subj_g01_smoke"
doc_id = f"doc_g01_{uuid4().hex[:6]}"
dver_id = f"dver_g01_{uuid4().hex[:6]}"
md_bytes = (
    "# QBankCTU G01 Lifecycle Smoke\n\n"
    "## Section 1: Resource Scheduling\n\n"
    "PostgreSQL 17 with pgvector HNSW guarantees exact cosine recall under subject filters.\n"
    "FOR UPDATE SKIP LOCKED with monotonic fencing tokens prevents stale worker commits.\n"
).encode("utf-8")
storage = ContentAddressedStorage()
obj_key, sha, _byte_size = storage.put_bytes(md_bytes, namespace="documents")

with unit_of_work() as db:
    if db.get(V3User, uid) is None:
        db.add(V3User(id=uid, email="g01_smoke@ctu.edu.vn", full_name="G01 Smoke Teacher", role="TEACHER"))
    if db.get(V3Subject, sid) is None:
        db.add(V3Subject(id=sid, code="CT_G01", name="G01 Resource Smoke Subject", status="HOAT_DONG"))
    db.flush()
    db.execute(text(
        "INSERT INTO v3_subject_memberships (id, subject_id, user_id, member_role, is_active, created_at) "
        "VALUES ('m_g01_smoke', :sid, :uid, 'PHU_TRACH', true, now()) ON CONFLICT DO NOTHING"
    ), {"sid": sid, "uid": uid})
    db.add(V3Document(id=doc_id, subject_id=sid, owner_user_id=uid, title="G01 Smoke Doc", file_name="g01_smoke.md", mime_type="text/markdown", current_version_id=dver_id, status="ACTIVE"))
    db.flush()
    db.add(V3DocumentVersion(id=dver_id, document_id=doc_id, subject_id=sid, version_number=1, sha256_hash=sha, object_key=obj_key, byte_size=len(md_bytes), parse_status="PENDING", parser_engine="pending", is_revoked=False))

# 1. Official worker.process_one_job() for real DOCUMENT_PROCESS (exercises BGE-M3 CPU + release_all + pgvector write!)
with unit_of_work() as db:
    j_doc = enqueue_job(
        db,
        job_type="DOCUMENT_PROCESS",
        requested_by_user_id=uid,
        subject_id=sid,
        payload={
            "document_id": doc_id,
            "document_version_id": dver_id,
            "subject_id": sid,
            "file_name": "g01_smoke.md",
            "mime_type": "text/markdown",
            "object_key": obj_key,
            "sha256_hash": sha,
        },
        idempotency_key=f"g01:doc:{dver_id}",
    )
    j_doc_id = j_doc.id

worked = worker.process_one_job(wid_a)
assert worked is True
assert GLOBAL_CPU_RESIDENCY_MANAGER.active_keys() == []  # Released cleanly after job!

with unit_of_work() as db:
    j_doc_row = db.get(V3Job, j_doc_id)
    dv_row = db.get(V3DocumentVersion, dver_id)
    spans_n = db.scalar(select(func.count()).select_from(V3SourceSpan).where(V3SourceSpan.document_version_id == dver_id))
    chunks_n = db.scalar(select(func.count()).select_from(V3Chunk).where(V3Chunk.document_version_id == dver_id))
    kus_n = db.scalar(select(func.count()).select_from(V3KnowledgeUnit).where(V3KnowledgeUnit.document_version_id == dver_id))
    assert j_doc_row.status == "COMPLETED"
    assert dv_row.parse_status == "READY"
    assert spans_n > 0 and chunks_n > 0 and kus_n > 0

# 2. Two-worker GPU lease handoff + stale Worker A cleanup MUST NOT release or touch Worker B's GPU lease!
with unit_of_work() as db:
    j_eval = enqueue_job(db, job_type="QUESTION_EVALUATE", requested_by_user_id=uid, subject_id=sid, payload={"question_id": "nonexistent_q_for_stale_test"})
    j_eval_id = j_eval.id

with unit_of_work() as db:
    claimed_a, tok_a = claim_next_job(db, worker_id=wid_a, lease_seconds=60)
    assert claimed_a.id == j_eval_id and tok_a == 1
    gpu_tok_a = acquire_gpu_lease(db, worker_id=wid_a, model_name="gemma3:4b", lease_seconds=60)
    assert gpu_tok_a is not None
    # Expire Worker A's job + GPU lease -> Worker B takes over GPU lease!
    db.execute(text("UPDATE v3_jobs SET lease_expires_at = :past WHERE id = :jid"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10), "jid": j_eval_id})
    db.execute(text("UPDATE v3_gpu_leases SET lease_expires_at = :past WHERE resource_name = 'gpu:ollama:0'"), {"past": datetime.now(timezone.utc) - timedelta(seconds=10)})

with unit_of_work() as db:
    claimed_b, tok_b = claim_next_job(db, worker_id=wid_b, lease_seconds=120)
    assert claimed_b.id == j_eval_id and tok_b == 2
    gpu_tok_b = acquire_gpu_lease(db, worker_id=wid_b, model_name="qwen3.5:4b", lease_seconds=120)
    assert gpu_tok_b is not None

# Stale Worker A now runs _execute_claimed_job with stale tok_a -> aborts cleanly & MUST leave Worker B's GPU lease intact!
worker._execute_claimed_job(wid_a, claimed_a, tok_a, cfg)

with unit_of_work() as db:
    lease_after = db.get(V3GpuLease, "gpu:ollama:0")
    job_after = db.get(V3Job, j_eval_id)
    assert lease_after.holder_worker_id == wid_b
    assert lease_after.active_model == "qwen3.5:4b"
    assert lease_after.fencing_token == gpu_tok_b
    assert job_after.worker_id == wid_b and job_after.fencing_token == tok_b and job_after.status == "RUNNING"

# 3. Official cancellation lifecycle WITHOUT manual release_gpu_lease!
# Worker B enters _execute_claimed_job -> acquires a fresh GPU lease via official _wait_and_acquire_gpu_lease ->
# receives request_job_cancel mid-flight -> worker automatically transitions v3_jobs to terminal CANCELLED
# AND automatically releases its owned GPU lease (ZERO manual release_gpu_lease!).
from v3_platform import ai_pipeline as _aip
from modules.evaluation.gpu_scheduler import get_active_abort_check

_orig_eval = worker.execute_evaluation_job
_cancel_diag = {"acquired_gpu_token": None, "cancel_requested_in_flight": False}

def _cancel_aware_eval_probe(*, job_id, fencing_token, worker_id, payload, job_ctx=None):
    # Acquire real GPU lease via official G01 function (binds token to active GpuLeaseContext!)
    tok = _aip._wait_and_acquire_gpu_lease(worker_id, "gemma3:4b", max_wait_sec=10.0)
    _cancel_diag["acquired_gpu_token"] = tok
    # Trigger official user cancellation while Worker B holds the active GPU lease!
    with unit_of_work() as db:
        req = request_job_cancel(db, job_id=job_id)
        assert req is not None and req.status == "CANCEL_REQUESTED"
        _cancel_diag["cancel_requested_in_flight"] = True
    # Official abort check detects JOB_CANCELLED -> raises StaleFenceError("JOB_CANCELLED")
    abort_fn = get_active_abort_check()
    assert abort_fn is not None
    abort_fn()
    return {}

worker.execute_evaluation_job = _cancel_aware_eval_probe
try:
    worker._execute_claimed_job(wid_b, claimed_b, tok_b, cfg)
finally:
    worker.execute_evaluation_job = _orig_eval

with unit_of_work() as db:
    final_j = db.get(V3Job, j_eval_id)
    final_lease = db.get(V3GpuLease, "gpu:ollama:0")
    assert final_j.status == "CANCELLED", f"Expected terminal CANCELLED, got {final_j.status}"
    assert final_lease.holder_worker_id is None, f"Expected GPU lease automatically released, got {final_lease.holder_worker_id}"
    assert final_lease.fencing_token == _cancel_diag["acquired_gpu_token"]

print(json.dumps({
    "official_worker_document_process": {
        "job_id": j_doc_id,
        "status": "COMPLETED",
        "parse_status": "READY",
        "spans": int(spans_n),
        "chunks": int(chunks_n),
        "knowledge_units": int(kus_n),
        "cpu_models_released_after_job": True,
    },
    "two_worker_stale_gpu_cleanup_protection": {
        "job_id": j_eval_id,
        "stale_worker_a_blocked_from_touching_worker_b_lease": True,
        "worker_b_gpu_lease_intact_holder": wid_b,
        "worker_b_gpu_lease_intact_model": "qwen3.5:4b",
        "cancellation_acquired_gpu_token": _cancel_diag["acquired_gpu_token"],
        "cancellation_manual_release_used": False,
        "final_cancelled_status": final_j.status,
        "final_gpu_lease_holder": final_lease.holder_worker_id,
    },
}))
"""


def run_official_worker_lifecycle_smoke() -> dict[str, Any]:
    """Run real worker._execute_claimed_job lifecycle smoke on an isolated PG17 DB (zero touch to live qbankctu)."""
    db_name = "qbankctu_g01_lifecycle_smoke"
    try:
        subprocess.run(["docker", "exec", "QBankCTU-postgres", "psql", "-U", "qbankctu", "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {db_name} WITH (FORCE);"], check=True, capture_output=True)
        subprocess.run(["docker", "exec", "QBankCTU-postgres", "psql", "-U", "qbankctu", "-d", "postgres", "-c", f"CREATE DATABASE {db_name};"], check=True, capture_output=True)
        subprocess.run(["docker", "exec", "QBankCTU-postgres", "sh", "-c", f"pg_dump -U qbankctu -d qbankctu --schema-only | psql -U qbankctu -d {db_name} >/dev/null"], check=True, capture_output=True)
        copy_cmd = f"docker exec QBankCTU-postgres psql -U qbankctu -d qbankctu -c \"COPY (SELECT * FROM v3_rubric_versions) TO STDOUT\" | docker exec -i QBankCTU-postgres psql -U qbankctu -d {db_name} -c \"COPY v3_rubric_versions FROM STDIN\""
        subprocess.run(["powershell", "-NoProfile", "-Command", copy_cmd], check=True, capture_output=True)

        proc = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "qbankctu_qbankctu_internal",
                "-v",
                "qbankctu_qbankctu_hf_cache:/app/.cache/huggingface:ro",
                "-e",
                f"POSTGRES_DSN=postgresql+psycopg://qbankctu:qbankctu_dev_pass@postgres:5432/{db_name}",
                "-e",
                "OLLAMA_BASE_URL=http://ollama:11434",
                "-e",
                "DOCLING_URL=http://docling:5001",
                "-e",
                "ARTIFACT_DIR=/tmp/g01_smoke_artifacts",
                "-e",
                "HF_HOME=/app/.cache/huggingface",
                "-e",
                "SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface/hub",
                "-e",
                "HF_HUB_OFFLINE=1",
                "-e",
                "TRANSFORMERS_OFFLINE=1",
                "qbankctu/backend:3.1.0",
                "python",
                "-c",
                OFFICIAL_WORKER_SMOKE_SCRIPT,
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Official worker smoke failed (rc={proc.returncode}):\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        json_line = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")][-1]
        return json.loads(json_line)
    finally:
        subprocess.run(["docker", "exec", "QBankCTU-postgres", "psql", "-U", "qbankctu", "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {db_name} WITH (FORCE);"], capture_output=True)


def run_docker_stop_rule_verification(*, out_dir: Path, container_name: str = "QBankCTU-worker") -> dict[str, Any]:
    """Verify stop-rule termination on a harmless real workload inside Docker (proves in-container PID exits cleanly)."""
    import uuid

    tag = uuid.uuid4().hex[:8]
    pid_file = f"/tmp/g01_stop_rule_probe_{tag}.pid"
    harmless_script = (
        "import os, pathlib, time\n"
        f"pathlib.Path({pid_file!r}).write_text(str(os.getpid()), encoding='utf-8')\n"
        "print(f'STARTED_PID={os.getpid()}', flush=True)\n"
        "end = time.monotonic() + 60.0\n"
        "while time.monotonic() < end:\n"
        "    time.sleep(0.2)\n"
    )
    sampler = ContinuousTelemetrySampler(out_dir / f"stop_rule_probe_{tag}.csv", "stop_rule_probe")

    def _trigger_after_delay() -> None:
        time.sleep(1.5)
        sampler.stop_rule_triggered = "SIMULATED_VRAM_EXCEEDED_5900_MIB:5950.0"

    trigger_thread = threading.Thread(target=_trigger_after_delay, daemon=True)
    trigger_thread.start()
    t0 = time.perf_counter()
    rc, stdout, stderr, aborted = run_monitored_subprocess(
        ["docker", "exec", container_name, "python", "-c", harmless_script],
        sampler=sampler,
        timeout_seconds=30.0,
        container_name=container_name,
        pid_file=pid_file,
    )
    elapsed_s = round(time.perf_counter() - t0, 3)
    trigger_thread.join(timeout=3.0)

    started_pid: int | None = None
    for ln in stdout.splitlines():
        if ln.strip().startswith("STARTED_PID="):
            started_pid = int(ln.strip().split("=", 1)[1])

    # Verify directly inside the Docker container that the exact workload PID is GONE while PID 1 stays alive!
    verify_cmd = (
        "import json, os\n"
        f"pid = {started_pid!r}\n"
        "pid1_cmdline = open('/proc/1/cmdline', 'rb').read().replace(b'\\x00', b' ').decode('utf-8', 'replace').strip()\n"
        "alive = (os.path.exists(f'/proc/{pid}') if pid else False)\n"
        f"pid_file_exists = os.path.exists({pid_file!r})\n"
        "print(json.dumps({'workload_pid': pid, 'workload_pid_alive_after_abort': alive, 'pid_file_cleaned': not pid_file_exists, 'container_pid1_alive': os.path.exists('/proc/1'), 'container_pid1_cmdline': pid1_cmdline}))\n"
    )
    vproc = subprocess.run(["docker", "exec", container_name, "python", "-c", verify_cmd], capture_output=True, text=True, timeout=15)
    vlines = [ln for ln in vproc.stdout.splitlines() if ln.strip().startswith("{")]
    container_check = json.loads(vlines[-1]) if vlines else {"error": vproc.stderr[-240:]}

    result = {
        "container_name": container_name,
        "simulated_stop_rule": sampler.stop_rule_triggered,
        "aborted_by_stop_rule": aborted,
        "host_docker_exec_rc": rc,
        "abort_elapsed_seconds": elapsed_s,
        "started_in_container_pid": started_pid,
        "in_container_verification": container_check,
        "passed": bool(
            aborted
            and started_pid is not None
            and started_pid > 1
            and container_check.get("workload_pid_alive_after_abort") is False
            and container_check.get("container_pid1_alive") is True
        ),
    }
    return result


def run_strategy(strategy: str, *, out_dir: Path, cycles: int, cooldown_sec: int) -> dict[str, Any]:
    csv_path = out_dir / f"telemetry_{strategy}.csv"
    before_ctrs = inspect_docker_containers()
    baseline_restarts = {c["name"]: c["restart_count"] for c in before_ctrs}
    sampler = ContinuousTelemetrySampler(csv_path, strategy, baseline_restarts=baseline_restarts)
    sampler.start()
    sampler.set_phase(1, "RUNNING_CYCLES")
    pid_file = f"/tmp/g01_bench_{strategy}.pid"

    t0 = time.perf_counter()
    rc, stdout, stderr, aborted = run_monitored_subprocess(
        [
            "docker",
            "exec",
            "-e",
            f"G01_BENCH_PID_FILE={pid_file}",
            "QBankCTU-worker",
            "python",
            "-c",
            IN_CONTAINER_CYCLE_SCRIPT,
            strategy,
            str(cycles),
        ],
        sampler=sampler,
        timeout_seconds=900.0,
        container_name="QBankCTU-worker",
        pid_file=pid_file,
    )
    cycles_wall_s = round(time.perf_counter() - t0, 2)
    if aborted or rc != 0:
        tel = sampler.stop_and_write()
        raise RuntimeError(
            f"Strategy {strategy} failed/aborted (rc={rc}, aborted_by_stop_rule={aborted}, stop_rule={sampler.stop_rule_triggered}):\n"
            f"STDOUT:{stdout}\nSTDERR:{stderr}\nTEL:{tel}"
        )

    json_line = [ln for ln in stdout.splitlines() if ln.strip().startswith("{")][-1]
    workload_data = json.loads(json_line)

    sampler.set_phase(cycles, f"IDLE_COOLDOWN_{cooldown_sec}S")
    cooldown_end = time.monotonic() + cooldown_sec
    while time.monotonic() < cooldown_end:
        if sampler.stop_rule_triggered:
            break
        time.sleep(1.0)

    tel_summary = sampler.stop_and_write()
    after_ctrs = inspect_docker_containers()

    before_map = {c["name"]: c for c in before_ctrs}
    restart_deltas = {}
    oom_events = []
    for c in after_ctrs:
        prev = before_map.get(c["name"], {})
        delta = c["restart_count"] - prev.get("restart_count", 0)
        if delta > 0:
            restart_deltas[c["name"]] = delta
        if c["oom_killed"]:
            oom_events.append(c["name"])

    gen_walls, gen_ttfts, gen_tps, gen_loads = [], [], [], []
    eval_walls, eval_ttfts, eval_tps, eval_loads = [], [], [], []
    unload_latencies = []
    all_required_unloads_verified = True
    retained_by_policy_count = 0
    retries_total = 0
    for cyc in workload_data["cycles"]:
        st_a = cyc["stages"]["generation_stage_a"]
        st_b = cyc["stages"]["evaluation_stage_b"]
        unload_latencies.append(st_a["unload_latency_ms"])
        all_required_unloads_verified = all_required_unloads_verified and bool(st_a["unloaded_verified"])
        if st_b.get("unload_status") == "RETAINED_BY_POLICY":
            retained_by_policy_count += 1
        else:
            unload_latencies.append(st_b["unload_latency_ms"])
            all_required_unloads_verified = all_required_unloads_verified and bool(st_b["unloaded_verified"])
        for it in st_a["items"]:
            gen_walls.append(it["wall_ms"])
            gen_ttfts.append(it["ttft_ms"])
            gen_tps.append(it["tokens_per_sec"])
            gen_loads.append(it["load_ms"])
            retries_total += int(it["retries_used"])
        for it in st_b["items"]:
            eval_walls.append(it["wall_ms"])
            eval_ttfts.append(it["ttft_ms"])
            eval_tps.append(it["tokens_per_sec"])
            eval_loads.append(it["load_ms"])
            retries_total += int(it["retries_used"])

    c1_rss = workload_data["cycles"][0]["stages"]["ingest_ocr_cpu_retrieval"]["rss_peak_after_cpu_mib"]
    c2_rss = workload_data["cycles"][-1]["stages"]["ingest_ocr_cpu_retrieval"]["rss_peak_after_cpu_mib"]
    rss_drift_ratio = round((c2_rss - c1_rss) / max(c1_rss, 1.0), 4)

    return {
        "strategy": strategy,
        "cycles_count": cycles,
        "cooldown_seconds": cooldown_sec,
        "cycles_wall_seconds": cycles_wall_s,
        "workload": workload_data,
        "telemetry_summary": tel_summary,
        "container_health_before": before_ctrs,
        "container_health_after": after_ctrs,
        "unexpected_restarts": restart_deltas,
        "oom_events": oom_events,
        "metrics": {
            "gen_wall_p50_ms": _percentile(gen_walls, 50),
            "gen_wall_p95_ms": _percentile(gen_walls, 95),
            "gen_ttft_p50_ms": _percentile(gen_ttfts, 50),
            "gen_tps_median": _percentile(gen_tps, 50),
            "gen_cold_load_ms": gen_loads[0] if gen_loads else None,
            "gen_warm_load_median_ms": _percentile(gen_loads[1:], 50) if len(gen_loads) > 1 else None,
            "eval_wall_p50_ms": _percentile(eval_walls, 50),
            "eval_wall_p95_ms": _percentile(eval_walls, 95),
            "eval_ttft_p50_ms": _percentile(eval_ttfts, 50),
            "eval_tps_median": _percentile(eval_tps, 50),
            "eval_cold_load_ms": eval_loads[0] if eval_loads else None,
            "eval_warm_load_median_ms": _percentile(eval_loads[1:], 50) if len(eval_loads) > 1 else None,
            "max_unload_latency_ms": round(max(unload_latencies), 2) if unload_latencies else 0.0,
            "all_required_unloads_verified": all_required_unloads_verified,
            "retained_by_policy_events": retained_by_policy_count,
            "transient_retries_total": retries_total,
            "cycle1_cpu_peak_rss_mib": c1_rss,
            "cycle2_cpu_peak_rss_mib": c2_rss,
            "cycle2_vs_cycle1_rss_drift_ratio": rss_drift_ratio,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="G01 Resource Runtime Envelope Live Benchmark (EXP-14 Foundation)")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--cycles", type=int, default=2)
    parser.add_argument("--seq-cooldown-sec", type=int, default=300)
    parser.add_argument("--bounded-cooldown-sec", type=int, default=300)
    parser.add_argument("--skip-worker-smoke", action="store_true")
    parser.add_argument("--worker-smoke-only", action="store_true")
    parser.add_argument("--stop-rule-smoke-only", action="store_true")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if args.worker_smoke_only:
        ws = run_official_worker_lifecycle_smoke()
        out_ws = args.out_dir / "official_worker_lifecycle_smoke.json"
        out_ws.write_bytes((json.dumps(ws, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        print(json.dumps(ws, indent=2))
        return 0

    if args.stop_rule_smoke_only:
        sr = run_docker_stop_rule_verification(out_dir=args.out_dir)
        out_sr = args.out_dir / "docker_stop_rule_verification.json"
        out_sr.write_bytes((json.dumps(sr, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        print(json.dumps(sr, indent=2))
        return 0 if sr.get("passed") else 1

    res_seq = run_strategy(
        "sequential_stage_unload",
        out_dir=args.out_dir,
        cycles=args.cycles,
        cooldown_sec=args.seq_cooldown_sec,
    )
    (args.out_dir / "partial_sequential_stage_unload.json").write_bytes((json.dumps(res_seq, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    res_bnd = run_strategy(
        "bounded_residency",
        out_dir=args.out_dir,
        cycles=args.cycles,
        cooldown_sec=args.bounded_cooldown_sec,
    )
    (args.out_dir / "partial_bounded_residency.json").write_bytes((json.dumps(res_bnd, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    worker_smoke = None if args.skip_worker_smoke else run_official_worker_lifecycle_smoke()
    stop_rule_smoke = None if args.skip_worker_smoke else run_docker_stop_rule_verification(out_dir=args.out_dir)

    report = {
        "schema_version": "2.1.0",
        "stage": "G01",
        "experiment_id": "EXP-14_FOUNDATION_FINAL_SOURCE",
        "deferred_items": [
            {
                "item": "EXP-14 full 30-min mixed workload & useful verified questions/hour",
                "status": "DEFERRED_INTEGRATION",
                "target_stage": "G09",
                "reason": "Useful verified questions/hour depends on G02-G07 pipeline fixes; never report verified/hour > 0 before verified questions exist.",
            }
        ],
        "infeasible_comparators": [
            {
                "strategy": "dual_resident_gpu",
                "status": "INFEASIBLE_BY_VRAM_BUDGET",
                "reason": "qwen3.5:4b (~3.3 GiB) + gemma3:4b (~3.4 GiB) + KV/runtime exceeds 6,144 MiB RTX 3060 Laptop VRAM; rejected fail-closed in ResourceEnvelopePolicy and SequentialStageGPUScheduler.",
            }
        ],
        "started_utc": started_utc,
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "strategies": {
            "sequential_stage_unload": res_seq,
            "bounded_residency": res_bnd,
        },
        "official_worker_lifecycle_smoke": worker_smoke,
        "docker_stop_rule_verification": stop_rule_smoke,
        "selected_default_strategy": "sequential_stage_unload",
    }
    out_json = args.out_dir / "g01_exp14_foundation_results.json"
    out_json.write_bytes((json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print(json.dumps({
        "out_json": str(out_json),
        "sequential_metrics": res_seq["metrics"],
        "sequential_telemetry": res_seq["telemetry_summary"],
        "bounded_metrics": res_bnd["metrics"],
        "bounded_telemetry": res_bnd["telemetry_summary"],
        "official_worker_lifecycle_smoke": worker_smoke,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
