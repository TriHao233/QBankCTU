"""G01 Unit & Negative-Case Regression Suite — Resource Safety, Fail-Closed Unload,
Model Switching, Lease-Owned Cleanup, Retry Cancellation, Backpressure & Telemetry (T42).

NOTE: These are isolated unit/mock/fault-fixture tests. Live Docker/GPU/Ollama
measurements and EXP-14 strategy comparisons are executed separately in
`scripts/benchmarks/g01_resource_envelope_benchmark.py`.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import threading
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest

from modules.evaluation import ollama_v3_clients as clients
from modules.evaluation.gpu_scheduler import (
    ControlledRecoveryProof,
    CpuModelResidencyManager,
    FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS,
    GLOBAL_CPU_RESIDENCY_MANAGER,
    GLOBAL_GPU_HANDOFF_COORDINATOR,
    GpuHandoffUnsafeError,
    GpuLeaseContext,
    GpuLeaseOwnershipError,
    GpuModelResidencyError,
    INFEASIBLE_POLICIES,
    OllamaModelRuntimeController,
    OllamaRuntimeProbeError,
    ResourceEnvelopePolicy,
    SequentialStageGPUScheduler,
    UncertainGpuMutationError,
    UnloadVerificationError,
    assert_gpu_handoff_safe,
    assert_or_recover_gpu_handoff,
    bind_acquired_gpu_token,
    bind_execution_abort_check,
    bind_gpu_lease_context,
    bind_gpu_ownership_check,
    bind_standalone_benchmark_gpu_context,
    clear_pg_gpu_handoff_state,
    configure_cpu_threads,
    execute_controlled_gpu_recovery,
    mark_pg_gpu_handoff_state,
    parse_ollama_ps_payload,
    read_pg_gpu_handoff_state,
    renew_pg_gpu_lease_fenced,
    run_with_bounded_retry,
    set_official_worker_process,
    verify_pg_gpu_lease_owned,
)
from v3_platform import ai_pipeline, worker
from v3_platform.config import V3PlatformSettings
from v3_platform.queue_service import StaleFenceError


@pytest.fixture(autouse=True)
def _reset_gpu_handoff_coordinator() -> Any:
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    yield
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()


class _FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _DummyProvider:
    def __init__(self, name: str) -> None:
        self.name = name
        self._model = {"weights": name}


class _TrackingRuntimeController:
    def __init__(self, *, fail_unload_models: set[str] | None = None) -> None:
        self.loaded: list[str] = []
        self.events: list[tuple[str, str]] = []
        self.max_concurrent = 0
        self.fail_unload_models = set(fail_unload_models or set())

    def list_running_models(self) -> list[dict[str, Any]]:
        return [{"name": m} for m in self.loaded]

    def load_model(self, model_name: str, *, num_ctx: int = 4096) -> None:
        self.loaded.append(model_name)
        self.max_concurrent = max(self.max_concurrent, len(self.loaded))
        self.events.append(("load", model_name))

    def unload_model(self, model_name: str) -> None:
        if model_name not in self.fail_unload_models and model_name in self.loaded:
            self.loaded.remove(model_name)
        self.events.append(("unload", model_name))

    def unload_model_verified(self, model_name: str) -> tuple[bool, float, list[str]]:
        self.unload_model(model_name)
        ok = model_name not in self.loaded
        return ok, 1.25, list(self.loaded)


def test_g01_01_resource_envelope_policy_defaults_and_bounds() -> None:
    policy = ResourceEnvelopePolicy()
    assert policy.policy == "sequential_stage_unload"
    assert policy.max_loaded_gpu_models == 1
    assert policy.ollama_num_parallel == 1
    assert policy.ollama_num_ctx == 4096
    assert policy.ollama_keep_alive == "30s"
    assert policy.ollama_max_retries == 2
    assert policy.cpu_model_threads == 4
    assert policy.worker_max_concurrency == 1
    assert policy.release_cpu_models_after_stage is True

    bounded = ResourceEnvelopePolicy(
        policy="bounded_residency",
        ollama_keep_alive="120s",
        release_cpu_models_after_stage=False,
        cpu_model_ttl_seconds=90.0,
    )
    assert bounded.policy == "bounded_residency"

    with pytest.raises(ValueError, match="max_loaded_gpu_models"):
        ResourceEnvelopePolicy(max_loaded_gpu_models=2)
    with pytest.raises(ValueError, match="ollama_num_parallel"):
        ResourceEnvelopePolicy(ollama_num_parallel=2)
    with pytest.raises(ValueError, match="ollama_num_ctx"):
        ResourceEnvelopePolicy(ollama_num_ctx=16384)
    with pytest.raises(ValueError, match="ollama_max_retries"):
        ResourceEnvelopePolicy(ollama_max_retries=5)
    with pytest.raises(ValueError, match="worker_max_concurrency"):
        ResourceEnvelopePolicy(worker_max_concurrency=2)
    with pytest.raises(ValueError, match="release_cpu_models_after_stage"):
        ResourceEnvelopePolicy(policy="sequential_stage_unload", release_cpu_models_after_stage=False)


def test_g01_02_dual_resident_gpu_rejected_as_infeasible() -> None:
    assert "dual_resident_gpu" in INFEASIBLE_POLICIES
    with pytest.raises(ValueError, match="INFEASIBLE_BY_VRAM_BUDGET"):
        ResourceEnvelopePolicy(policy="dual_resident_gpu")  # type: ignore[arg-type]

    rt = _TrackingRuntimeController()
    with pytest.raises(ValueError, match="INFEASIBLE_BY_VRAM_BUDGET"):
        SequentialStageGPUScheduler(runtime=rt, policy="dual_resident_gpu")


def test_g01_03_sequential_scheduler_verifies_unload_between_stages_and_on_error() -> None:
    rt = _TrackingRuntimeController()
    cpu_mgr = CpuModelResidencyManager()
    cpu_mgr.acquire("embedder:bge-m3", lambda: _DummyProvider("bge-m3"), policy="sequential_stage_unload")
    assert cpu_mgr.active_keys() == ["embedder:bge-m3"]

    sched = SequentialStageGPUScheduler(
        runtime=rt,
        generator_model="qwen3.5:4b",
        evaluator_model="gemma3:4b",
        policy="sequential_stage_unload",
        cpu_residency=cpu_mgr,
    )
    gens, evals, summary = sched.run_staged_batch(
        generation_tasks=[lambda: "q1", lambda: "q2", lambda: "q3"],
        evaluation_factory=lambda items: [lambda x=it: f"eval:{x}" for it in items],
    )
    assert gens == ["q1", "q2", "q3"]
    assert evals == ["eval:q1", "eval:q2", "eval:q3"]
    assert rt.max_concurrent == 1
    assert rt.loaded == []
    assert cpu_mgr.active_keys() == []
    assert summary.model_swaps == 2
    assert summary.max_concurrent_models_observed == 1
    assert all(log.unloaded_cleanly and log.unload_status == "VERIFIED_UNLOADED" for log in summary.stage_logs)
    assert all(log.residual_models == [] for log in summary.stage_logs)

    # Error inside Stage A MUST still unload Model A cleanly!
    rt2 = _TrackingRuntimeController()
    sched2 = SequentialStageGPUScheduler(runtime=rt2, policy="sequential_stage_unload")
    with pytest.raises(RuntimeError, match="boom"):
        sched2.run_staged_batch(
            generation_tasks=[lambda: (_ for _ in ()).throw(RuntimeError("boom"))],
            evaluation_factory=lambda _: [],
        )
    assert rt2.loaded == []
    assert sched2.active_loaded_model is None
    assert rt2.events == [("load", "qwen3.5:4b"), ("unload", "qwen3.5:4b")]


def test_g01_04_bounded_residency_vs_sequential_cpu_model_lifecycle() -> None:
    clock = _FakeClock(start=1000.0)
    mgr = CpuModelResidencyManager(clock=clock)

    p1 = mgr.acquire("embedder:bge-m3", lambda: _DummyProvider("first"), policy="bounded_residency", ttl_seconds=60.0)
    clock.advance(30.0)
    p2 = mgr.acquire("embedder:bge-m3", lambda: _DummyProvider("second"), policy="bounded_residency", ttl_seconds=60.0)
    assert p1 is p2
    assert mgr.reuse_count == 1
    assert p1._model is not None

    clock.advance(65.0)
    evicted = mgr.evict_expired(ttl_seconds=60.0)
    assert evicted == 1
    assert p1._model is None
    assert mgr.active_keys() == []

    p3 = mgr.acquire("reranker:bge", lambda: _DummyProvider("third"), policy="sequential_stage_unload")
    assert mgr.active_keys() == ["reranker:bge"]
    rel = mgr.release_all(reason="test_stage_done")
    assert rel["released_keys"] == ["reranker:bge"]
    assert p3._model is None
    assert mgr.active_keys() == []


def test_g01_05_bounded_retry_retries_transient_500_and_disconnect_not_value_error() -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def flaky_op() -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        if calls["n"] == 2:
            req = httpx.Request("POST", "http://ollama:11434/api/chat")
            resp = httpx.Response(500, request=req)
            raise httpx.HTTPStatusError("HTTP 500", request=req, response=resp)
        return "recovered"

    val, retries = run_with_bounded_retry(flaky_op, max_retries=2, backoff_seconds=1.5, sleep_fn=sleeps.append)
    assert val == "recovered"
    assert retries == 2
    assert sleeps == [1.5, 3.0]

    non_transient_calls = {"n": 0}

    def bad_json_op() -> str:
        non_transient_calls["n"] += 1
        raise ValueError("Ollama context or output limit")

    with pytest.raises(ValueError, match="context or output limit"):
        run_with_bounded_retry(bad_json_op, max_retries=2, backoff_seconds=1.0, sleep_fn=lambda _: None)
    assert non_transient_calls["n"] == 1


def test_g01_06_ollama_chat_json_retries_transient_500_and_records_telemetry(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = {"n": 0}

    class _FakeResp:
        def __init__(self, status_code: int, body: dict[str, Any]) -> None:
            self.status_code = status_code
            self._body = body
            self.request = httpx.Request("POST", "http://ollama:11434/api/chat")

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise httpx.HTTPStatusError(f"HTTP {self.status_code}", request=self.request, response=httpx.Response(self.status_code, request=self.request))

        def json(self) -> dict[str, Any]:
            return self._body

    class _FakeClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_FakeClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> _FakeResp:
            attempts["n"] += 1
            if attempts["n"] == 1:
                return _FakeResp(500, {"error": "model runner reset"})
            return _FakeResp(
                200,
                {
                    "message": {"content": '{"answer": "A"}'},
                    "done_reason": "stop",
                    "prompt_eval_count": 42,
                    "eval_count": 12,
                    "eval_duration": 200_000_000,
                    "prompt_eval_duration": 50_000_000,
                    "load_duration": 100_000_000,
                },
            )

    monkeypatch.setenv("V3_OLLAMA_KEEP_ALIVE", "30s")
    monkeypatch.setenv("V3_OLLAMA_MAX_RETRIES", "2")
    monkeypatch.setenv("V3_OLLAMA_RETRY_BACKOFF_SECONDS", "0.0")
    monkeypatch.setattr(clients, "get_ollama_running_models", lambda _url, timeout_sec=10.0: [])
    monkeypatch.setattr(clients.httpx, "Client", _FakeClient)

    parsed, tel = clients._ollama_chat_json(
        model_name="qwen3.5:4b",
        system_prompt="sys",
        user_prompt="usr",
        base_url="http://ollama:11434",
    )
    assert parsed == {"answer": "A"}
    assert attempts["n"] == 2
    assert tel["retries_used"] == 1
    assert tel["keep_alive"] == "30s"
    assert tel["num_ctx"] == 4096
    assert tel["tokens_per_sec"] == 60.0
    assert tel["ttft_ms"] == 150.0


def test_g01_07_unload_ollama_model_verified_polls_ps_and_retries_transient_error(monkeypatch: pytest.MonkeyPatch) -> None:
    post_calls = {"n": 0}
    ps_seq = [[{"name": "qwen3.5:4b"}], []]

    class _FakeResp:
        def __init__(self, code: int) -> None:
            self.code = code
            self.request = httpx.Request("POST", "http://ollama:11434/api/generate")

        def raise_for_status(self) -> None:
            if self.code >= 400:
                raise httpx.HTTPStatusError("err", request=self.request, response=httpx.Response(self.code, request=self.request))

    class _FakeClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_FakeClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> _FakeResp:
            post_calls["n"] += 1
            return _FakeResp(503 if post_calls["n"] == 1 else 200)

    monkeypatch.setattr(clients.httpx, "Client", _FakeClient)
    monkeypatch.setattr(clients, "get_ollama_running_models", lambda _url, timeout_sec=10.0: ps_seq.pop(0) if ps_seq else [])
    monkeypatch.setattr(clients.time, "sleep", lambda _: None)

    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://ollama:11434", max_wait_sec=5.0) is True
    assert post_calls["n"] == 2


def test_g01_08_worker_post_job_cleanup_unloads_owned_gpu_lease_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    unloaded: list[str] = []
    released: list[tuple[str, int]] = []
    cfg = V3PlatformSettings()
    assert configure_cpu_threads(4) == 4

    GLOBAL_CPU_RESIDENCY_MANAGER.acquire("embedder:test", lambda: _DummyProvider("tmp"), policy="sequential_stage_unload")
    now = datetime.now(timezone.utc)
    owned_lease = SimpleNamespace(
        resource_name="gpu:ollama:0",
        holder_worker_id="w-owner",
        active_model="gemma3:4b",
        fencing_token=9,
        lease_expires_at=now + timedelta(seconds=120),
    )
    active_job = SimpleNamespace(
        id="job_err_1",
        status="RUNNING",
        worker_id="w-owner",
        fencing_token=1,
        lease_expires_at=now + timedelta(seconds=120),
    )

    class _DummyHB:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

    class _FakeDb:
        def get(self, model_cls: Any, key: Any) -> Any:
            if key == "gpu:ollama:0":
                return owned_lease
            if key == "job_err_1":
                return active_job
            return None

        def scalar(self, _stmt: Any) -> Any:
            return now

    class _DummyUow:
        def __enter__(self) -> _FakeDb:
            return _FakeDb()

        def __exit__(self, *args: Any) -> None:
            return None

    def _eval_acquires_then_fails(**_kwargs: Any) -> Any:
        bind_acquired_gpu_token(9, model_name="gemma3:4b")
        raise RuntimeError("eval_boom")

    monkeypatch.setattr(worker, "LeaseHeartbeatThread", _DummyHB)
    monkeypatch.setattr(worker, "get_session_factory", lambda: MagicMock())
    monkeypatch.setattr(worker, "unit_of_work", lambda: _DummyUow())
    monkeypatch.setattr(worker, "is_job_cancel_requested", lambda _db, *, job_id: False)
    monkeypatch.setattr(worker, "fail_job_fenced", lambda *args, **kwargs: "FAILED")
    monkeypatch.setattr(worker, "execute_evaluation_job", _eval_acquires_then_fails)
    monkeypatch.setattr(worker, "unload_ollama_model_verified", lambda name, _url, max_wait_sec=15.0, allow_cancelled_cleanup=False: unloaded.append(name) or True)
    monkeypatch.setattr(worker, "release_gpu_lease", lambda _db, *, worker_id, fencing_token: released.append((worker_id, fencing_token)) or True)

    fake_job = SimpleNamespace(id="job_err_1", job_type="QUESTION_EVALUATE", subject_id="subj_1", payload_json={})
    assert worker._execute_claimed_job("w-owner", fake_job, 1, cfg) is True
    assert GLOBAL_CPU_RESIDENCY_MANAGER.active_keys() == []
    assert unloaded == ["gemma3:4b"]
    assert released == [("w-owner", 9)]


def test_g01_09_ai_pipeline_wait_gpu_lease_releases_cpu_models_before_acquire(monkeypatch: pytest.MonkeyPatch) -> None:
    GLOBAL_CPU_RESIDENCY_MANAGER.acquire("embedder:pre-gpu", lambda: _DummyProvider("pre"), policy="sequential_stage_unload")
    observed_active_at_acquire: list[list[str]] = []
    calls = {"n": 0}

    class _DummyUow:
        def __enter__(self) -> MagicMock:
            return MagicMock()

        def __exit__(self, *args: Any) -> None:
            return None

    def fake_acquire(_db: Any, *, worker_id: str, model_name: str, lease_seconds: int) -> int | None:
        observed_active_at_acquire.append(GLOBAL_CPU_RESIDENCY_MANAGER.active_keys())
        calls["n"] += 1
        return 7 if calls["n"] >= 2 else None

    monkeypatch.setattr(ai_pipeline, "unit_of_work", lambda: _DummyUow())
    monkeypatch.setattr(ai_pipeline, "acquire_gpu_lease", fake_acquire)
    monkeypatch.setattr(ai_pipeline.time, "sleep", lambda _: None)

    tok = ai_pipeline._wait_and_acquire_gpu_lease("w-test", "qwen3.5:4b", max_wait_sec=10.0)
    assert tok == 7
    assert observed_active_at_acquire == [[], []]


def test_g01_10_config_settings_g01_defaults_and_override(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = V3PlatformSettings()
    assert cfg.resource_scheduling_policy == "sequential_stage_unload"
    assert cfg.ollama_keep_alive == "30s"
    assert cfg.ollama_max_retries == 2
    assert cfg.cpu_model_threads == 4
    assert cfg.worker_max_concurrency == 1
    assert cfg.max_batch_size == 5

    GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason="test_g01_10_reset")
    created: list[_DummyProvider] = []

    def fake_bge(model_name: str) -> _DummyProvider:
        inst = _DummyProvider(model_name)
        created.append(inst)
        return inst

    cfg_bnd = replace(cfg, resource_scheduling_policy="bounded_residency", release_cpu_models_after_stage=False, use_real_bge_m3=True)
    monkeypatch.setattr(ai_pipeline, "get_v3_settings", lambda: cfg_bnd)
    monkeypatch.setattr(ai_pipeline, "BgeM3CPUProvider", fake_bge)
    e1 = ai_pipeline._make_embedder()
    e2 = ai_pipeline._make_embedder()
    assert e1 is e2 and len(created) == 1
    GLOBAL_CPU_RESIDENCY_MANAGER.release_all(reason="test_g01_10_cleanup")


# ==============================================================================
# G01-P0-01 / P0-02 / P0-03 / P1-01 & Telemetry Negative Regression Tests
# ==============================================================================


def test_g01_11_p0_01_post_and_get_ps_offline_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reproduces audit finding: both POST unload & GET /api/ps offline MUST NEVER return [] or True!"""

    class _OfflineClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_OfflineClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            raise httpx.ConnectError("Connection refused")

        def post(self, url: str, json: dict[str, Any]) -> Any:
            raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(clients.httpx, "Client", _OfflineClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _OfflineClient)

    with pytest.raises(OllamaRuntimeProbeError):
        clients.get_ollama_running_models("http://127.0.0.1:11434")

    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=0.35) is False

    ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=0.35)
    with pytest.raises(OllamaRuntimeProbeError):
        ctrl.list_running_models()

    ok, elapsed_ms, residual = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=0.35)
    assert ok is False
    assert residual is None
    assert ctrl.last_unload_outcome is not None
    assert ctrl.last_unload_outcome.status == "PROBE_ERROR"
    assert elapsed_ms < 2000.0


def test_g01_12_p0_01_post_ok_but_ps_timeout_and_malformed_json_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST succeeds, but GET /api/ps times out OR returns malformed JSON -> MUST fail closed (False / ProbeError)."""

    class _PostOkPsTimeoutClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_PostOkPsTimeoutClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

        def get(self, url: str) -> Any:
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(clients.httpx, "Client", _PostOkPsTimeoutClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _PostOkPsTimeoutClient)

    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=0.3) is False
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=0.3)
    ok, _, residual = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=0.3)
    assert ok is False and residual is None and ctrl.last_unload_outcome.status == "TIMEOUT"

    # Malformed JSON response from GET /api/ps -> distinctly classified as PROBE_ERROR (MALFORMED_RESPONSE)
    class _MalformedPsClient(_PostOkPsTimeoutClient):
        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"unexpected": "not-a-models-list"}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _MalformedPsClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _MalformedPsClient)
    with pytest.raises(OllamaRuntimeProbeError, match="Malformed"):
        clients.get_ollama_running_models("http://127.0.0.1:11434")
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=0.25) is False
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    ctrl_mal = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=0.25)
    ok_mal, _, res_mal = ctrl_mal.unload_model_verified("qwen3.5:4b", max_wait_sec=0.25)
    assert ok_mal is False and res_mal is None and ctrl_mal.last_unload_outcome.status == "PROBE_ERROR"
    assert ctrl_mal.last_unload_outcome.error_code == "MALFORMED_RESPONSE"


def test_g01_13_p0_01_model_still_resident_and_total_deadline_includes_post(monkeypatch: pytest.MonkeyPatch) -> None:
    """Model remains resident past total deadline; total elapsed time includes POST + polling."""

    class _StickyModelClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_StickyModelClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            time.sleep(0.15)
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": [{"name": "qwen3.5:4b"}]}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _StickyModelClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _StickyModelClient)

    t0 = time.perf_counter()
    ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=0.35)
    ok, elapsed_ms, residual = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=0.35)
    wall = time.perf_counter() - t0
    assert ok is False
    assert residual == ["qwen3.5:4b"]
    assert ctrl.last_unload_outcome.status == "STILL_RESIDENT"
    # Total wall time bounded tightly around 0.35s (proving POST did NOT reset the deadline!)
    assert wall < 1.0 and elapsed_ms >= 150.0


def test_g01_14_p0_02_failed_generator_unload_blocks_evaluator_load() -> None:
    """Reproduces audit finding: if Generator fails unload, Evaluator MUST NEVER be loaded!"""
    rt = _TrackingRuntimeController(fail_unload_models={"qwen3.5:4b"})
    sched = SequentialStageGPUScheduler(runtime=rt, generator_model="qwen3.5:4b", evaluator_model="gemma3:4b")
    eval_called = {"flag": False}

    def eval_factory(_items: list[Any]) -> list[Any]:
        eval_called["flag"] = True
        return [lambda: "eval"]

    with pytest.raises(GpuModelResidencyError, match="Blocked switch to evaluator"):
        sched.run_staged_batch([lambda: "gen1"], eval_factory)

    assert eval_called["flag"] is False
    assert "gemma3:4b" not in rt.loaded
    assert ("load", "gemma3:4b") not in rt.events
    assert rt.max_concurrent == 1

    # Also verify max_batch_size bound is actively enforced by SequentialStageGPUScheduler
    rt_ok = _TrackingRuntimeController()
    sched_bounded = SequentialStageGPUScheduler(runtime=rt_ok, max_batch_size=2)
    with pytest.raises(ValueError, match="exceeds bounded max_batch_size"):
        sched_bounded.run_staged_batch([lambda: 1, lambda: 2, lambda: 3], lambda _: [])


def test_g01_15_p0_02_ollama_chat_json_fail_closed_on_ps_error_or_stuck_conflict(monkeypatch: pytest.MonkeyPatch) -> None:
    """Official pipeline calls via _ollama_chat_json block inference when /api/ps fails or conflicting model won't unload."""
    # Case A: /api/ps offline -> raises OllamaRuntimeProbeError BEFORE calling /api/chat!
    monkeypatch.setattr(clients, "get_ollama_running_models", lambda _url, timeout_sec=10.0: (_ for _ in ()).throw(OllamaRuntimeProbeError("ps offline")))
    with pytest.raises(OllamaRuntimeProbeError, match="ps offline"):
        clients._ollama_chat_json(model_name="gemma3:4b", system_prompt="s", user_prompt="u", base_url="http://ollama:11434")

    # Case B: qwen3.5:4b still resident and unload fails -> raises GpuModelResidencyError BEFORE loading gemma3:4b!
    monkeypatch.setattr(clients, "get_ollama_running_models", lambda _url, timeout_sec=10.0: [{"name": "qwen3.5:4b"}])
    monkeypatch.setattr(clients, "unload_ollama_model_verified", lambda _m, _u, max_wait_sec=15.0: False)
    with pytest.raises(GpuModelResidencyError, match="conflicting model qwen3.5:4b"):
        clients._ollama_chat_json(model_name="gemma3:4b", system_prompt="s", user_prompt="u", base_url="http://ollama:11434")


def test_g01_16_p0_02_bounded_residency_retained_by_policy_not_marked_unloaded_true() -> None:
    """When bounded_residency intentionally retains Stage B model, unload_status=RETAINED_BY_POLICY & unloaded_cleanly=False."""
    rt = _TrackingRuntimeController()
    sched = SequentialStageGPUScheduler(runtime=rt, policy="bounded_residency")
    _, _, summary = sched.run_staged_batch(
        [lambda: "g1"],
        lambda items: [lambda: "e1"],
        unload_after_stage_b=False,
    )
    assert summary.stage_logs[0].unload_status == "VERIFIED_UNLOADED"
    assert summary.stage_logs[0].unloaded_cleanly is True
    assert summary.stage_logs[1].unload_status == "RETAINED_BY_POLICY"
    assert summary.stage_logs[1].unloaded_cleanly is False
    assert rt.loaded == ["gemma3:4b"]


def test_g01_17_p0_03_stale_worker_a_cleanup_cannot_unload_worker_b_active_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two-worker ownership test: Worker A loses lease -> Worker B owns GPU -> Worker A cleanup MUST NOT unload Worker B's model!"""
    unload_posts: list[str] = []
    cfg = V3PlatformSettings()
    now = datetime.now(timezone.utc)

    # Worker B currently holds the active GPU lease!
    worker_b_lease = SimpleNamespace(
        resource_name="gpu:ollama:0",
        holder_worker_id="worker-B",
        active_model="qwen3.5:4b",
        fencing_token=2,
        lease_expires_at=now + timedelta(seconds=200),
    )
    job_a_running = SimpleNamespace(
        id="job_shared_1",
        status="RUNNING",
        worker_id="worker-A",
        fencing_token=1,
        lease_expires_at=now + timedelta(seconds=200),
    )

    class _DummyHB:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

    class _FakeDb:
        def get(self, _model_cls: Any, key: Any) -> Any:
            if key == "gpu:ollama:0":
                return worker_b_lease
            if key == "job_shared_1":
                return job_a_running
            return None

        def scalar(self, _stmt: Any) -> Any:
            return now

    class _DummyUow:
        def __enter__(self) -> _FakeDb:
            return _FakeDb()

        def __exit__(self, *args: Any) -> None:
            return None

    def spy_post(url: str, json: dict[str, Any]) -> Any:
        unload_posts.append(str(json.get("model")))
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        return resp

    class _SpyClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SpyClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            return spy_post(url, json)

    monkeypatch.setattr(clients.httpx, "Client", _SpyClient)
    monkeypatch.setattr(worker, "LeaseHeartbeatThread", _DummyHB)
    monkeypatch.setattr(worker, "get_session_factory", lambda: MagicMock())
    monkeypatch.setattr(worker, "unit_of_work", lambda: _DummyUow())
    monkeypatch.setattr(worker, "fail_job_fenced", lambda *args, **kwargs: "STALE_FENCE_REJECTED")

    # Simulate Worker A previously acquired token 1, lost it to Worker B (token 2), then attempts unload + fails!
    def worker_a_eval_fails_after_losing_lease(**_kwargs: Any) -> None:
        bind_acquired_gpu_token(1, model_name="gemma3:4b")
        # Even if locked ai_pipeline finally calls unload_ollama_model_verified, ownership check blocks it!
        assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://ollama:11434") is False
        raise StaleFenceError("job_shared_1", 1, reason="STALE_FENCE")

    monkeypatch.setattr(worker, "execute_evaluation_job", worker_a_eval_fails_after_losing_lease)

    fake_job = SimpleNamespace(id="job_shared_1", job_type="QUESTION_EVALUATE", subject_id="subj_1", payload_json={})
    worker._execute_claimed_job("worker-A", fake_job, 1, cfg)

    # ZERO unload HTTP calls reached Ollama; Worker B's GPU lease untouched!
    assert unload_posts == []
    assert worker_b_lease.holder_worker_id == "worker-B"
    assert worker_b_lease.active_model == "qwen3.5:4b"


def test_g01_18_p1_01_cancellation_and_lease_loss_abort_inside_ollama_chat_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify _ollama_chat_json aborts immediately on cancel/lease loss before retry, during backoff, and after late inference."""
    state = {"cancelled": False, "attempts": 0}

    def abort_check() -> None:
        if state["cancelled"]:
            raise StaleFenceError("job_c1", 1, reason="JOB_CANCELLED")

    class _FlakyChatClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_FlakyChatClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            state["attempts"] += 1
            # Job gets cancelled right after transient disconnect on attempt 1!
            state["cancelled"] = True
            raise httpx.RemoteProtocolError("disconnect")

    monkeypatch.setenv("V3_OLLAMA_MAX_RETRIES", "2")
    monkeypatch.setenv("V3_OLLAMA_RETRY_BACKOFF_SECONDS", "2.0")
    monkeypatch.setattr(clients, "get_ollama_running_models", lambda _url, timeout_sec=10.0: [])
    monkeypatch.setattr(clients.httpx, "Client", _FlakyChatClient)

    t0 = time.perf_counter()
    with bind_execution_abort_check(abort_check), bind_gpu_ownership_check(lambda _m: True):
        with pytest.raises(StaleFenceError, match="JOB_CANCELLED"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://ollama:11434")
    # Aborted immediately without running retry 2 or waiting 2.0s backoff!
    assert state["attempts"] == 1
    assert (time.perf_counter() - t0) < 0.5

    # Case B: Lease lost DURING inference -> late response blocked before returning!
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    state2 = {"lost": False}

    def abort_after_infer() -> None:
        if state2["lost"]:
            raise StaleFenceError("job_c2", 1, reason="LEASE_LOST_DURING_INFER")

    class _LateInferClient(_FlakyChatClient):
        def post(self, url: str, json: dict[str, Any]) -> Any:
            state2["lost"] = True
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 5}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _LateInferClient)
    with bind_execution_abort_check(abort_after_infer), bind_gpu_ownership_check(lambda _m: True):
        with pytest.raises(StaleFenceError, match="LEASE_LOST_DURING_INFER"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://ollama:11434")


def test_g01_19_p1_01_backpressure_recheck_skips_claim_when_rss_stays_high(monkeypatch: pytest.MonkeyPatch) -> None:
    """When backpressure_rss_mib is enabled and RSS remains above limit after release+pause, worker MUST NOT claim a job."""
    claimed_calls = {"n": 0}
    heartbeats: list[str] = []
    loop_iter = {"n": 0}

    cfg_bp = replace(V3PlatformSettings(), backpressure_rss_mib=500, worker_poll_seconds=0.01)

    def fake_sleep(_sec: float) -> None:
        loop_iter["n"] += 1
        if loop_iter["n"] >= 2:
            worker._SHUTDOWN_REQUESTED = True

    monkeypatch.setattr(worker, "_SHUTDOWN_REQUESTED", False)
    monkeypatch.setattr(worker, "configure_logging", lambda: None)
    monkeypatch.setattr(worker.signal, "signal", lambda *_: None)
    monkeypatch.setattr(worker, "get_v3_settings", lambda: cfg_bp)
    monkeypatch.setattr(worker, "check_db_ready", lambda: {"database": "ready"})
    monkeypatch.setattr(worker, "process_rss_mib", lambda: 900.0)  # Stays > 500 MiB even after trim!
    monkeypatch.setattr(worker, "_write_heartbeat", lambda _wid, st="IDLE": heartbeats.append(st))
    monkeypatch.setattr(worker, "process_one_job", lambda _wid: claimed_calls.__setitem__("n", claimed_calls["n"] + 1) or False)
    monkeypatch.setattr(worker.time, "sleep", fake_sleep)

    try:
        worker.main()
    finally:
        worker._SHUTDOWN_REQUESTED = False
        set_official_worker_process(False)

    assert claimed_calls["n"] == 0
    assert "BACKPRESSURE" in heartbeats


def test_g01_20_telemetry_probe_disconnect_stale_unknown_and_stop_rule_aborts(tmp_path: Path) -> None:
    """Safe unit/fault fixture for benchmark telemetry: failed/stale probes emit None (NOT 0) and stop rule aborts subprocess."""
    bench_path = Path(__file__).resolve().parents[2] / "scripts/benchmarks/g01_resource_envelope_benchmark.py"
    spec = importlib.util.spec_from_file_location("g01_bench_mod", bench_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    sampler = mod.ContinuousTelemetrySampler(tmp_path / "tel.csv", "sequential_stage_unload", freshness_max_age_s=2.0)
    sampler._t0 = time.monotonic() - 10.0

    # Row 1: All probes failed/uninitialized -> MUST emit None (NOT 0!), all_probes_valid=False
    r1 = sampler.build_sample_row(time.monotonic())
    assert r1["gpu_probe_ok"] is False and r1["gpu_vram_used_mib"] is None
    assert r1["ollama_probe_ok"] is False and r1["ollama_active_count"] is None
    assert r1["docker_probe_ok"] is False and r1["ctr_worker_mib"] is None
    assert r1["all_probes_valid"] is False

    # Row 2: Probes stale (age 5.0s > 2.0s freshness window) -> MUST emit None!
    stale_ts = time.monotonic() - 5.0
    sampler._gpu_state = {"ok": True, "ts_mono": stale_ts, "error": None, "data": {"vram_used_mib": 1200.0, "vram_free_mib": 4944.0, "vram_total_mib": 6144.0, "gpu_util_pct": 1.0, "gpu_temp_c": 45.0}}
    sampler._ollama_state = {"ok": True, "ts_mono": stale_ts, "error": None, "data": {"count": 0, "models": "", "vram_mib": 0.0}}
    sampler._docker_state = {"ok": True, "ts_mono": stale_ts, "error": None, "data": {c: 100.0 for c in mod.CONTAINERS}}
    r2 = sampler.build_sample_row(time.monotonic())
    assert r2["gpu_probe_ok"] is False and r2["gpu_vram_used_mib"] is None
    assert r2["ollama_probe_ok"] is False and r2["ollama_active_count"] is None
    assert r2["docker_probe_ok"] is False and r2["ctr_worker_mib"] is None

    sampler.rows = [r1, r2]
    summary = sampler.summarize(total_elapsed=2.0)
    assert summary["row_coverage_ratio"] == 1.0
    assert summary["valid_telemetry_coverage_ratio"] == 0.0
    assert summary["all_sources_meet_95pct_threshold"] is False

    # Safe stop-rule test: trigger stop_rule_triggered on a harmless sleeping Python subprocess -> aborted cleanly!
    sampler.stop_rule_triggered = "VRAM_EXCEEDED_5900_MIB:5950.0"
    rc, _, _, aborted = mod.run_monitored_subprocess(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        sampler=sampler,
        timeout_seconds=10.0,
    )
    assert aborted is True


# ==============================================================================
# G01 Run 3 Mandatory Negative & Lifecycle Tests (G01-T21 .. G01-T28 + PG17)
# ==============================================================================


def test_g01_21_malformed_model_entries_rejected_uniformly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """G01-T21: `models=[{}]` or invalid/blank/non-string identifiers MUST be rejected uniformly across controller, adapter & telemetry."""
    bad_payloads = [
        {"models": [{}]},
        {"models": [{"name": ""}]},
        {"models": [{"name": "   ", "model": ""}]},
        {"models": [{"name": 123}]},
        {"models": [{"model": None}]},
        {"models": ["not-a-dict"]},
    ]
    for bad in bad_payloads:
        with pytest.raises(OllamaRuntimeProbeError) as exc_info:
            parse_ollama_ps_payload(bad)
        assert exc_info.value.error_code == "MALFORMED_RESPONSE"

    class _MalformedEntryClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_MalformedEntryClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": [{}]}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _MalformedEntryClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _MalformedEntryClient)

    # Runtime controller rejects [{}] on both list_running_models and unload_model_verified (NEVER True!)
    ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=0.25)
    with pytest.raises(OllamaRuntimeProbeError):
        ctrl.list_running_models()
    ok, _, res = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=0.25)
    assert ok is False and res is None
    assert ctrl.last_unload_outcome is not None
    assert ctrl.last_unload_outcome.status == "PROBE_ERROR"
    assert ctrl.last_unload_outcome.error_code == "MALFORMED_RESPONSE"

    # Official adapter rejects [{}] on both get_ollama_running_models and unload_ollama_model_verified (NEVER True!)
    with pytest.raises(OllamaRuntimeProbeError):
        clients.get_ollama_running_models("http://127.0.0.1:11434")
    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=0.25) is False

    # Benchmark telemetry validator also rejects [{}] and reports separate expected vs actual coverage!
    bench_path = Path(__file__).resolve().parents[2] / "scripts/benchmarks/g01_resource_envelope_benchmark.py"
    spec = importlib.util.spec_from_file_location("g01_bench_mod_t21", bench_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for bad in bad_payloads:
        with pytest.raises(ValueError, match="Malformed /api/ps"):
            mod._validate_ollama_ps_payload(bad)

    # Verify rounding/expected-slots never masks an invalid CSV row (e.g. 369 valid / 370 rows = 0.9973, NOT 1.0!)
    sampler = mod.ContinuousTelemetrySampler(tmp_path / "cov.csv", "bounded_residency")
    valid_row = {
        "gpu_probe_ok": True, "docker_probe_ok": True, "ollama_probe_ok": True, "all_probes_valid": True,
        "host_ram_avail_gib": 1.2, "host_ram_used_gib": 14.0, "swap_used_gib": 0.5, "wsl_vmmem_mib": 7000.0,
        "gpu_vram_used_mib": 1200.0, "ollama_active_count": 0,
        "ctr_postgres_mib": 50.0, "ctr_auth_mib": 40.0, "ctr_ollama_mib": 100.0, "ctr_docling_mib": 200.0,
        "ctr_backend_mib": 150.0, "ctr_worker_mib": 400.0, "ctr_frontend_mib": 20.0,
    }
    invalid_row = {**valid_row, "docker_probe_ok": False, "all_probes_valid": False}
    sampler.rows = [invalid_row] + [valid_row] * 369
    s = sampler.summarize(total_elapsed=369.8)
    assert s["sample_count"] == 370
    assert s["expected_samples"] == 369
    assert s["valid_sample_count"] == 369
    assert s["invalid_or_stale_sample_count"] == 1
    assert s["valid_coverage_vs_actual_rows"] == 0.9973
    assert s["valid_telemetry_coverage_ratio"] == 0.9973


def test_g01_22_unload_total_deadline_rejects_late_post_or_get(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T22: Simulated clock — POST or GET finishing after 15.0s total deadline MUST NEVER report VERIFIED_UNLOADED."""
    # Case A: POST completes at 15.01s -> NO GET /api/ps should be dispatched; returns False / TIMEOUT!
    clock_a = _FakeClock(start=1000.0)
    calls_a = {"post": 0, "get": 0}

    class _SlowPostClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SlowPostClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            calls_a["post"] += 1
            clock_a.advance(15.01)
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

        def get(self, url: str) -> Any:
            calls_a["get"] += 1
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _SlowPostClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _SlowPostClient)
    monkeypatch.setattr(clients.time, "monotonic", clock_a)
    monkeypatch.setattr(clients.time, "sleep", clock_a.advance)

    ctrl_a = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=15.0)
    ok_a, elapsed_a, _ = ctrl_a.unload_model_verified("qwen3.5:4b", max_wait_sec=15.0, clock_fn=clock_a, sleep_fn=clock_a.advance)
    assert ok_a is False
    assert calls_a["post"] == 1
    assert calls_a["get"] == 0  # NEVER starts GET after deadline!
    assert elapsed_a == 15010.0
    assert ctrl_a.last_unload_outcome is not None and ctrl_a.last_unload_outcome.status == "TIMEOUT"

    # Same check on official adapter unload_ollama_model_verified
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    calls_a["post"] = calls_a["get"] = 0
    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=15.0) is False
    assert calls_a["post"] == 1 and calls_a["get"] == 0

    # Case B: POST finishes at 14.5s, GET starts at 14.5s, valid empty response arrives at 15.01s -> MUST BE REJECTED!
    clock_b = _FakeClock(start=2000.0)
    calls_b = {"post": 0, "get": 0}

    class _LateGetClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_LateGetClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            calls_b["post"] += 1
            clock_b.advance(14.5)
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

        def get(self, url: str) -> Any:
            calls_b["get"] += 1
            clock_b.advance(0.51)  # Arrives at 15.01s > 15.0s!
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _LateGetClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _LateGetClient)
    monkeypatch.setattr(clients.time, "monotonic", clock_b)
    monkeypatch.setattr(clients.time, "sleep", clock_b.advance)

    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    ctrl_b = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=15.0)
    ok_b, elapsed_b, _ = ctrl_b.unload_model_verified("qwen3.5:4b", max_wait_sec=15.0, clock_fn=clock_b, sleep_fn=clock_b.advance)
    assert ok_b is False
    assert calls_b["get"] == 1
    assert elapsed_b == 15010.0
    assert ctrl_b.last_unload_outcome is not None
    assert ctrl_b.last_unload_outcome.status == "TIMEOUT"
    assert ctrl_b.last_unload_outcome.error_code == "DEADLINE_EXCEEDED_LATE_RESPONSE"

    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    calls_b["post"] = calls_b["get"] = 0
    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=15.0) is False
    assert calls_b["get"] == 1


def test_g01_23_valid_job_lease_but_non_owner_gpu_blocks_chat_and_load(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T23: Job lease valid + Ollama empty, but GPU ownership False OR missing in official mode -> ZERO /api/chat or load POSTs!"""
    http_posts: list[str] = []

    class _SpyHttpClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SpyHttpClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            http_posts.append(url)
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _SpyHttpClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _SpyHttpClient)

    # Case A: Valid job fence (returns None), GPU ownership predicate returns False, Ollama has NO model conflict!
    with bind_execution_abort_check(lambda: None), bind_gpu_ownership_check(lambda _m: False):
        with pytest.raises(GpuLeaseOwnershipError):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434")
        with pytest.raises(GpuLeaseOwnershipError):
            ctrl.load_model("qwen3.5:4b")
    assert http_posts == []

    # Case B: Official worker execution (abort_check bound OR official process flag) with MISSING GPU ownership context -> MUST fail closed!
    with bind_execution_abort_check(lambda: None):
        with pytest.raises(GpuLeaseOwnershipError, match="MISSING_OFFICIAL_GPU_OWNERSHIP_CONTEXT"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
    assert http_posts == []

    # Case C: Standalone benchmark mode is forbidden inside an official worker process!
    set_official_worker_process(True)
    try:
        with pytest.raises(GpuLeaseOwnershipError) as exc_c:
            with bind_standalone_benchmark_gpu_context(benchmark_id="attempt-bypass"):
                pass
        assert exc_c.value.reason == "STANDALONE_FORBIDDEN_IN_OFFICIAL_WORKER"
    finally:
        set_official_worker_process(False)


def test_g01_24_unload_retry_aborts_when_gpu_ownership_lost_after_disconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T24: Initial POST /api/generate hits disconnect, GPU ownership flips to False -> ZERO retry POST sent!"""
    state = {"owner": True, "posts": 0, "gets": 0}

    class _DisconnectThenStealClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_DisconnectThenStealClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            state["posts"] += 1
            # Ownership flips to False immediately during/after first POST disconnect!
            state["owner"] = False
            raise httpx.RemoteProtocolError("Server disconnected")

        def get(self, url: str) -> Any:
            state["gets"] += 1
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _DisconnectThenStealClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _DisconnectThenStealClient)

    # 1. Runtime controller
    ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434", unload_timeout_seconds=5.0)
    with bind_gpu_ownership_check(lambda _m: state["owner"]):
        ok, _, residual = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=5.0, sleep_fn=lambda _: None)
    assert ok is False and residual is None
    assert state["posts"] == 1  # ZERO second retry POST!
    assert state["gets"] == 0
    assert ctrl.last_unload_outcome is not None and ctrl.last_unload_outcome.status == "BLOCKED_NOT_OWNER"

    # 2. Official adapter
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    state["owner"] = True
    state["posts"] = 0
    state["gets"] = 0
    with bind_gpu_ownership_check(lambda _m: state["owner"]):
        ok_ad = clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=5.0)
    assert ok_ad is False
    assert state["posts"] == 1  # ZERO second retry POST!
    assert state["gets"] == 0

    # 3. Ownership lost AFTER valid GET response -> MUST NOT report verified success!
    state2 = {"owner": True}

    class _LoseOwnerDuringGetClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_LoseOwnerDuringGetClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, json: dict[str, Any]) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

        def get(self, url: str) -> Any:
            state2["owner"] = False
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _LoseOwnerDuringGetClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _LoseOwnerDuringGetClient)
    with bind_gpu_ownership_check(lambda _m: state2["owner"]):
        GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
        ok2, _, _ = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=5.0, sleep_fn=lambda _: None)
        assert ok2 is False and ctrl.last_unload_outcome.status == "BLOCKED_NOT_OWNER"
        GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
        state2["owner"] = True
        assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=5.0) is False


def test_g01_25_same_worker_id_different_gpu_fencing_token_blocks_old_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T25: Same worker_id, Execution 1 holds token=1, Execution 2 holds token=2 -> Execution 1 CANNOT load, chat, or unload!"""
    now = datetime.now(timezone.utc)
    # DB row belongs to SAME worker_id='worker-same', but token was incremented to 2!
    lease_row = SimpleNamespace(
        resource_name="gpu:ollama:0",
        holder_worker_id="worker-same",
        active_model="gemma3:4b",
        fencing_token=2,
        lease_expires_at=now + timedelta(seconds=120),
    )
    http_calls: list[str] = []

    class _FakeDb:
        def get(self, _cls: Any, key: Any) -> Any:
            return lease_row if key == "gpu:ollama:0" else None

        def scalar(self, _stmt: Any) -> Any:
            return now

    def _verify(gctx: GpuLeaseContext, _op: str, _model: str, _allow_cancel: bool) -> tuple[bool, str]:
        tok, _, _, _ = gctx.snapshot()
        assert tok is not None
        return verify_pg_gpu_lease_owned(_FakeDb(), resource_name=gctx.resource_name, worker_id=gctx.worker_id, fencing_token=tok)

    class _SpyClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SpyClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            http_calls.append(f"GET:{url}")
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            http_calls.append(f"POST:{url}")
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _SpyClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _SpyClient)

    old_exec_ctx = GpuLeaseContext(
        mode="official_worker",
        worker_id="worker-same",
        job_id="job-old",
        job_fencing_token=1,
        verify_fn=_verify,
    )
    old_exec_ctx.bind_acquired_token(1, model_name="qwen3.5:4b")

    with bind_gpu_lease_context(old_exec_ctx):
        ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434")
        with pytest.raises(GpuLeaseOwnershipError, match="TOKEN_MISMATCH"):
            ctrl.load_model("qwen3.5:4b")
        with pytest.raises(GpuLeaseOwnershipError, match="TOKEN_MISMATCH"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434") is False
        ok_u, _, _ = ctrl.unload_model_verified("qwen3.5:4b")
        assert ok_u is False and ctrl.last_unload_outcome.status == "BLOCKED_NOT_OWNER"

    assert http_calls == []  # ZERO HTTP calls from stale token=1 execution!

    # Execution 2 (same worker_id, token=2) succeeds cleanly!
    new_exec_ctx = GpuLeaseContext(
        mode="official_worker",
        worker_id="worker-same",
        job_id="job-new",
        job_fencing_token=2,
        verify_fn=_verify,
    )
    new_exec_ctx.bind_acquired_token(2, model_name="gemma3:4b")
    with bind_gpu_lease_context(new_exec_ctx):
        parsed, _ = clients._ollama_chat_json(model_name="gemma3:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert parsed == {"ok": True}


def test_g01_26_long_job_exceeding_initial_gpu_lease_renews_or_aborts_by_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T26: Multi-inference job longer than initial GPU lease renews strictly by token; stolen token aborts cleanly."""
    clock = _FakeClock(start=5000.0)
    lease_state = {
        "holder": "worker-long",
        "token": 5,
        "expires_at": 5002.0,  # Short 2.0s initial GPU lease!
        "renew_calls": [],
    }

    def _verify(gctx: GpuLeaseContext, _op: str, _model: str, _allow_cancel: bool) -> tuple[bool, str]:
        tok, _, _, _ = gctx.snapshot()
        if lease_state["holder"] != gctx.worker_id:
            return False, "GPU_LEASE_HOLDER_MISMATCH"
        if lease_state["token"] != tok:
            return False, "GPU_LEASE_TOKEN_MISMATCH"
        if lease_state["expires_at"] <= clock():
            return False, "GPU_LEASE_EXPIRED"
        return True, "OK"

    def _renew(gctx: GpuLeaseContext) -> tuple[bool, str]:
        tok, _, _, _ = gctx.snapshot()
        lease_state["renew_calls"].append(tok)
        if lease_state["holder"] == gctx.worker_id and lease_state["token"] == tok and lease_state["expires_at"] > clock():
            lease_state["expires_at"] = clock() + gctx.lease_seconds
            return True, "RENEWED"
        return False, "GPU_LEASE_RENEWAL_REJECTED"

    class _TimedChatClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_TimedChatClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            clock.advance(0.9)  # Each inference takes 0.9s -> 4 inferences = 3.6s > 2.0s initial GPU lease!
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"step": "ok"}'}, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 5}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _TimedChatClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.time.monotonic", clock)
    monkeypatch.setattr(clients.time, "monotonic", clock)

    gctx = GpuLeaseContext(
        mode="official_worker",
        worker_id="worker-long",
        job_id="job-long-1",
        job_fencing_token=1,
        lease_seconds=2,
        verify_fn=_verify,
        renew_fn=_renew,
    )
    gctx.bind_acquired_token(5, model_name="qwen3.5:4b", now_mono=clock())

    # 4 inferences totaling 3.6s (> initial 2.0s GPU lease) succeed because token=5 is renewed!
    with bind_gpu_lease_context(gctx):
        for _ in range(4):
            res, _ = clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
            assert res == {"step": "ok"}
    assert clock() > 5003.0
    assert len(lease_state["renew_calls"]) >= 2
    assert all(tok == 5 for tok in lease_state["renew_calls"])

    # Now another worker steals GPU lease (token=6) -> next inference MUST abort cleanly and NEVER renew token=5!
    lease_state["holder"] = "worker-other"
    lease_state["token"] = 6
    lease_state["expires_at"] = clock() + 300.0
    with bind_gpu_lease_context(gctx):
        with pytest.raises(GpuLeaseOwnershipError):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
    assert lease_state["holder"] == "worker-other" and lease_state["token"] == 6


def test_g01_27_gpu_lease_lost_during_inference_blocks_late_result_and_side_effects(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T27: Job lease stays VALID, ONLY GPU lease is lost DURING /api/chat -> late result rejected, 0 side effects, 0 follow-up calls."""
    gpu_owned = {"flag": True}
    persisted_side_effects: list[dict[str, Any]] = []
    chat_posts = {"n": 0}

    class _LoseGpuInFlightClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_LoseGpuInFlightClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            chat_posts["n"] += 1
            # GPU lease expires/is taken over WHILE Ollama is computing (job lease still valid!)
            gpu_owned["flag"] = False
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"draft": "late_result"}'}, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 5}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _LoseGpuInFlightClient)

    def _run_two_inferences() -> None:
        r1, _ = clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u1", base_url="http://127.0.0.1:11434")
        persisted_side_effects.append(r1)
        r2, _ = clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u2", base_url="http://127.0.0.1:11434")
        persisted_side_effects.append(r2)

    # Job lease stays completely valid (abort_check is no-op), ONLY GPU ownership drops mid-inference!
    with bind_execution_abort_check(lambda: None), bind_gpu_ownership_check(lambda _m: gpu_owned["flag"]):
        with pytest.raises(GpuLeaseOwnershipError):
            _run_two_inferences()

    assert chat_posts["n"] == 1  # Never dispatched follow-up request!
    assert persisted_side_effects == []  # Late result never persisted!


def test_g01_28_two_worker_handoff_with_inflight_old_request_and_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T28: Worker A has in-flight chat + cleanup while Worker B takes over GPU; Worker B drains old model cleanly and is unaffected by Worker A."""
    shared_gpu = {"holder": "worker-A", "token": 1, "active_model": "gemma3:4b"}
    ollama_state = {
        "resident": ["gemma3:4b"],
        "drain_polls_remaining": 2,  # Simulates Worker A's old inference draining on Ollama before gemma3:4b unloads
        "events": [],
    }
    a_dispatched = threading.Event()
    b_took_over = threading.Event()

    def _make_ctx(wid: str, tok: int, model: str) -> GpuLeaseContext:
        def _verify(gctx: GpuLeaseContext, _op: str, _m: str, _allow_cancel: bool) -> tuple[bool, str]:
            t, _, _, _ = gctx.snapshot()
            if shared_gpu["holder"] == wid and shared_gpu["token"] == t:
                return True, "OK"
            return False, f"STOLEN_BY_{shared_gpu['holder']}_TOK_{shared_gpu['token']}"

        ctx = GpuLeaseContext(mode="official_worker", worker_id=wid, job_id=f"job-{wid}", job_fencing_token=1, verify_fn=_verify)
        ctx.bind_acquired_token(tok, model_name=model)
        return ctx

    class _HandoffOllamaClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_HandoffOllamaClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            if ollama_state["drain_polls_remaining"] > 0 and "gemma3:4b" in ollama_state["resident"] and ("unload_req", "gemma3:4b") in ollama_state["events"]:
                ollama_state["drain_polls_remaining"] -= 1
                if ollama_state["drain_polls_remaining"] == 0:
                    ollama_state["resident"] = [m for m in ollama_state["resident"] if m != "gemma3:4b"]
            resp.json.return_value = {"models": [{"name": m} for m in ollama_state["resident"]]}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            model = str(json.get("model") or "")
            if url.endswith("/api/generate") and json.get("keep_alive") == 0:
                ollama_state["events"].append(("unload_req", model))
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                return resp
            if url.endswith("/api/chat"):
                ollama_state["events"].append(("chat", model))
                if model == "gemma3:4b":
                    # Worker A's in-flight request pauses while Worker B takes over GPU lease!
                    a_dispatched.set()
                    b_took_over.wait(timeout=5.0)
                else:
                    if model not in ollama_state["resident"]:
                        ollama_state["resident"].append(model)
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                resp.json.return_value = {"message": {"content": f'{{"from": "{model}"}}'}, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 5}
                return resp
            raise AssertionError(f"Unexpected POST {url}")

    monkeypatch.setattr(clients.httpx, "Client", _HandoffOllamaClient)
    monkeypatch.setattr(clients.time, "sleep", lambda _: None)

    ctx_a = _make_ctx("worker-A", 1, "gemma3:4b")
    ctx_b = _make_ctx("worker-B", 2, "qwen3.5:4b")
    a_outcome: dict[str, Any] = {"error": None, "cleanup_unload_ok": None}

    def _worker_a_thread() -> None:
        with bind_gpu_lease_context(ctx_a):
            try:
                clients._ollama_chat_json(model_name="gemma3:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
            except Exception as exc:
                a_outcome["error"] = exc
            finally:
                # Worker A's cleanup runs AFTER Worker B owns token=2 -> MUST be blocked and send ZERO unload POSTs!
                a_outcome["cleanup_unload_ok"] = clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434")

    t_a = threading.Thread(target=_worker_a_thread)
    t_a.start()
    assert a_dispatched.wait(timeout=5.0)

    # Worker B takes over GPU lease (token=2) for qwen3.5:4b while A's request is still in-flight!
    shared_gpu.update({"holder": "worker-B", "token": 2, "active_model": "qwen3.5:4b"})
    with bind_gpu_lease_context(ctx_b):
        # Under G01-R5-P0-01 fail-closed rule, Worker B MUST be blocked from unloading gemma3:4b while A's request is in-flight!
        with pytest.raises(GpuModelResidencyError, match="gemma3:4b"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")

    # Release Worker A's delayed HTTP response & let Worker A run finally cleanup
    b_took_over.set()
    t_a.join(timeout=5.0)

    assert isinstance(a_outcome["error"], GpuLeaseOwnershipError)
    assert a_outcome["cleanup_unload_ok"] is False
    # Worker B's qwen3.5:4b was NEVER unloaded by Worker A!
    assert ("unload_req", "qwen3.5:4b") not in ollama_state["events"]

    # After Controlled Recovery clears A's uncertain barrier with full baseline proof, Worker B drains gemma3:4b and runs qwen3.5:4b!
    rec = execute_controlled_gpu_recovery(
        proof=ControlledRecoveryProof(
            operator_id="owner-op",
            reason="Verified Ollama reset after A delayed chat",
            old_workers_quiesced=True,
            ollama_runtime_reset_verified=True,
            previous_ollama_instance_id="ollama-t28-old-1",
            current_ollama_instance_id="ollama-t28-new-2",
            ollama_healthy=True,
            verified_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
            expected_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
            expected_barrier_token=1,
            expected_barrier_state="UNCERTAIN_INFERENCE",
        ),
        base_url="http://127.0.0.1:11434",
        probe_models_fn=lambda: [],
    )
    assert rec.recovered is True
    with bind_gpu_lease_context(ctx_b):
        b_res, _ = clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert b_res == {"from": "qwen3.5:4b"}
    assert ollama_state["resident"] == ["qwen3.5:4b"]


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL", "").strip(),
    reason="Requires isolated PostgreSQL 17 via TEST_DATABASE_URL",
)
def test_g01_29_pg17_gpu_lease_token_renewal_same_worker_and_handoff() -> None:
    """Real PG17 verification of G01-T25/T26/T28: same-worker different token, fenced renewal, and clean release distinction."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from v3_platform.queue_service import acquire_gpu_lease, release_gpu_lease

    engine = create_engine(os.environ["TEST_DATABASE_URL"], pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    res_name = f"gpu:g01test:{uuid4().hex[:8]}"
    try:
        # 1. Execution 1 acquires token 1 on worker-same with short 2s lease -> renews cleanly -> token 1 stays valid
        with SessionLocal() as db:
            tok1 = acquire_gpu_lease(db, worker_id="worker-same", model_name="qwen3.5:4b", resource_name=res_name, lease_seconds=2)
            assert tok1 == 1
            db.commit()

        with SessionLocal() as db:
            ok_v, r_v = verify_pg_gpu_lease_owned(db, resource_name=res_name, worker_id="worker-same", fencing_token=tok1)
            assert ok_v is True and r_v == "OK"
            ok_r, r_r = renew_pg_gpu_lease_fenced(db, resource_name=res_name, worker_id="worker-same", fencing_token=tok1, lease_seconds=30)
            assert ok_r is True and r_r == "RENEWED"
            db.commit()

        # 2. Execution 2 on SAME worker_id acquires token 2 -> Execution 1 (token 1) is IMMEDIATELY rejected for verify, renew, and release!
        with SessionLocal() as db:
            tok2 = acquire_gpu_lease(db, worker_id="worker-same", model_name="gemma3:4b", resource_name=res_name, lease_seconds=30)
            assert tok2 == 2
            db.commit()

        with SessionLocal() as db:
            ok_v1, r_v1 = verify_pg_gpu_lease_owned(db, resource_name=res_name, worker_id="worker-same", fencing_token=tok1)
            assert ok_v1 is False and "TOKEN_MISMATCH" in r_v1
            ok_r1, r_r1 = renew_pg_gpu_lease_fenced(db, resource_name=res_name, worker_id="worker-same", fencing_token=tok1, lease_seconds=30)
            assert ok_r1 is False and r_r1 == "GPU_LEASE_RENEWAL_REJECTED"
            assert release_gpu_lease(db, worker_id="worker-same", fencing_token=tok1, resource_name=res_name) is False
            db.commit()

        # 3. Execution 2 cleanly releases token 2 -> renew_pg_gpu_lease_fenced distinguishes ALREADY_RELEASED from stolen!
        with SessionLocal() as db:
            assert release_gpu_lease(db, worker_id="worker-same", fencing_token=tok2, resource_name=res_name) is True
            db.commit()

        with SessionLocal() as db:
            ok_rel, r_rel = renew_pg_gpu_lease_fenced(db, resource_name=res_name, worker_id="worker-same", fencing_token=tok2, lease_seconds=30)
            assert ok_rel is False and r_rel == "ALREADY_RELEASED"
    finally:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM v3_gpu_leases WHERE resource_name = :r"), {"r": res_name})
            db.commit()
        engine.dispose()


# ==============================================================================
# G01 Run 4 Safe Handoff Verification Tests (G01-T30, G01-T31, Real-PG17 T32)
# ==============================================================================


def test_g01_30_same_model_inflight_unload_blocks_takeover_worker_until_verified_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T30: Reproduces exact audit scenario — Worker A has in-flight unload on qwen3.5:4b,
    Worker B takes over token=2 for the SAME model qwen3.5:4b while /api/ps still reports qwen3.5:4b resident.
    Worker B MUST BE BLOCKED fail-closed (0 /api/chat dispatched) while Worker A's unload is in-flight or unquiesced;
    ONLY after settling + quiescence + clean-slate `/api/ps == []` verification can Worker B proceed!
    """
    clock = _FakeClock(start=8000.0)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.time.monotonic", clock)
    monkeypatch.setattr(clients.time, "monotonic", clock)
    monkeypatch.setattr(clients.time, "sleep", lambda _: None)
    monkeypatch.setenv("V3_GPU_HANDOFF_QUIESCE_SECONDS", "5.0")

    shared_gpu = {"holder": "worker-A", "token": 1}
    server_state = {"resident": ["qwen3.5:4b"], "events": [], "chat_count": 0}
    a_unload_entered = threading.Event()
    release_a_unload = threading.Event()

    def _make_ctx(wid: str, tok: int) -> GpuLeaseContext:
        def _verify(gctx: GpuLeaseContext, _op: str, _m: str, _allow_cancel: bool) -> tuple[bool, str]:
            t, _, _, _ = gctx.snapshot()
            if shared_gpu["holder"] == wid and shared_gpu["token"] == t:
                return True, "OK"
            return False, f"STOLEN_BY_{shared_gpu['holder']}"

        ctx = GpuLeaseContext(mode="official_worker", worker_id=wid, job_id=f"job-{wid}", job_fencing_token=1, verify_fn=_verify)
        ctx.bind_acquired_token(tok, model_name="qwen3.5:4b")
        return ctx

    class _SameModelRaceOllamaClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SameModelRaceOllamaClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": [{"name": m} for m in server_state["resident"]]}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            model = str(json.get("model") or "")
            if url.endswith("/api/generate") and json.get("keep_alive") == 0:
                if not a_unload_entered.is_set():
                    server_state["events"].append("A_UNLOAD_SENT")
                    a_unload_entered.set()
                    release_a_unload.wait(timeout=5.0)
                    # Simulate Worker A's delayed unload applying on server!
                    server_state["resident"] = [m for m in server_state["resident"] if m != model]
                    server_state["events"].append("A_UNLOAD_APPLIED")
                else:
                    server_state["events"].append(f"B_CLEAN_SLATE_UNLOAD:{model}")
                    server_state["resident"] = [m for m in server_state["resident"] if m != model]
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                return resp
            if url.endswith("/api/chat"):
                server_state["chat_count"] += 1
                server_state["events"].append("B_CHAT")
                if model not in server_state["resident"]:
                    server_state["resident"].append(model)
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                resp.json.return_value = {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 5}
                return resp
            raise AssertionError(f"Unexpected POST {url}")

    monkeypatch.setattr(clients.httpx, "Client", _SameModelRaceOllamaClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _SameModelRaceOllamaClient)

    ctx_a = _make_ctx("worker-A", 1)
    ctx_b = _make_ctx("worker-B", 2)
    a_result: dict[str, Any] = {"ok": None}

    def _run_a_unload() -> None:
        with bind_gpu_lease_context(ctx_a):
            a_result["ok"] = clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=15.0)

    t_a = threading.Thread(target=_run_a_unload)
    t_a.start()
    assert a_unload_entered.wait(timeout=5.0)

    # Step 4-7: Worker A's lease expires -> Worker B acquires token=2 for SAME model qwen3.5:4b while /api/ps still has qwen3.5:4b!
    shared_gpu.update({"holder": "worker-B", "token": 2})

    with bind_gpu_lease_context(ctx_b):
        # Phase 1: While A's unload is STILL IN-FLIGHT -> B MUST BE BLOCKED fail-closed (0 /api/chat sent!)
        with pytest.raises(GpuHandoffUnsafeError) as exc_inflight:
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert "IN_FLIGHT_UNLOAD" in exc_inflight.value.reason
        assert server_state["chat_count"] == 0

        # Also blocked on OllamaModelRuntimeController.load_model!
        ctrl_b = OllamaModelRuntimeController("http://127.0.0.1:11434")
        with pytest.raises(GpuHandoffUnsafeError):
            ctrl_b.load_model("qwen3.5:4b")

    # Release Worker A's delayed unload -> A detects lost ownership -> returns False AND leaves UNCERTAIN_UNLOAD barrier!
    release_a_unload.set()
    t_a.join(timeout=5.0)
    assert a_result["ok"] is False

    # Phase 2: Before quiescence barrier expires (t + 1.0s < 5.0s) -> B MUST STILL BE BLOCKED fail-closed!
    clock.advance(1.0)
    with bind_gpu_lease_context(ctx_b):
        with pytest.raises(GpuHandoffUnsafeError) as exc_uncertain:
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert "UNCERTAIN_UNLOAD" in exc_uncertain.value.reason
        assert server_state["chat_count"] == 0

    # Phase 3 (Stricter Run 5 fail-closed policy): Advancing clock past 5s STILL BLOCKS Worker B!
    # Only explicit Controlled Manual Recovery with verified runtime reset can clear UNCERTAIN_UNLOAD.
    clock.advance(20.0)
    with bind_gpu_lease_context(ctx_b):
        with pytest.raises(GpuHandoffUnsafeError, match="UNCERTAIN_UNLOAD"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
    assert server_state["chat_count"] == 0

    # Controlled recovery clears barrier ONLY after verified reset + empty /api/ps -> then Worker B proceeds safely!
    rec = execute_controlled_gpu_recovery(
        proof=ControlledRecoveryProof(
            operator_id="owner-op",
            reason="Verified Ollama reset after A delayed unload",
            old_workers_quiesced=True,
            ollama_runtime_reset_verified=True,
            previous_ollama_instance_id="ollama-old-1",
            current_ollama_instance_id="ollama-new-2",
            ollama_healthy=True,
            verified_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
            expected_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
            expected_barrier_token=1,
            expected_barrier_state="UNCERTAIN_UNLOAD",
        ),
        base_url="http://127.0.0.1:11434",
        probe_models_fn=lambda: [{"name": m} for m in server_state["resident"]],
    )
    assert rec.recovered is True
    with bind_gpu_lease_context(ctx_b):
        res_b, _ = clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert res_b == {"ok": True}
    assert server_state["chat_count"] == 1
    assert server_state["resident"] == ["qwen3.5:4b"]  # NEVER evicted out from under Worker B!
    assert server_state["events"].index("A_UNLOAD_APPLIED") < server_state["events"].index("B_CHAT")


def test_g01_31_disconnect_or_timeout_uncertain_state_enforces_handoff_barrier(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T31: Worker A's GPU request disconnects/times out (unknown server state) -> Worker B takes over.
    Proves Worker B NEVER assumes old request finished:
    - Blocked fail-closed before quiescence (for BOTH same-model and different-model).
    - After quiescence, forces clean-slate verified unload of ALL resident models (INCLUDING same-model!) before proceeding.
    - If clean-slate `/api/ps` or unload fails, stays fail-closed (GpuHandoffUnsafeError).
    """
    clock = _FakeClock(start=9000.0)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.time.monotonic", clock)
    monkeypatch.setattr(clients.time, "monotonic", clock)
    monkeypatch.setattr(clients.time, "sleep", lambda _: None)
    monkeypatch.setenv("V3_OLLAMA_MAX_RETRIES", "0")
    monkeypatch.setenv("V3_GPU_HANDOFF_QUIESCE_SECONDS", "4.0")

    shared_gpu = {"holder": "worker-A", "token": 1}
    server = {"resident": ["qwen3.5:4b"], "mode": "disconnect_chat", "unloads": [], "chats": 0}

    def _make_ctx(wid: str, tok: int, model: str) -> GpuLeaseContext:
        def _verify(gctx: GpuLeaseContext, _op: str, _m: str, _allow_cancel: bool) -> tuple[bool, str]:
            t, _, _, _ = gctx.snapshot()
            return (True, "OK") if (shared_gpu["holder"] == wid and shared_gpu["token"] == t) else (False, "NOT_OWNER")

        ctx = GpuLeaseContext(mode="official_worker", worker_id=wid, job_id=f"job-{wid}", job_fencing_token=1, verify_fn=_verify)
        ctx.bind_acquired_token(tok, model_name=model)
        return ctx

    class _DisconnectAndRecoveryClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_DisconnectAndRecoveryClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            if server["mode"] == "ps_offline":
                raise httpx.ConnectError("ps offline during recovery")
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": [{"name": m} for m in server["resident"]]}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            model = str(json.get("model") or "")
            if url.endswith("/api/generate") and json.get("keep_alive") == 0:
                server["unloads"].append(model)
                server["resident"] = [m for m in server["resident"] if m != model]
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                return resp
            if url.endswith("/api/chat"):
                if server["mode"] == "disconnect_chat":
                    raise httpx.RemoteProtocolError("Server disconnected mid-inference (server state unknown!)")
                server["chats"] += 1
                if model not in server["resident"]:
                    server["resident"].append(model)
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                resp.json.return_value = {"message": {"content": f'{{"recovered": "{model}"}}'}, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 5}
                return resp
            raise AssertionError(f"Unexpected POST {url}")

    monkeypatch.setattr(clients.httpx, "Client", _DisconnectAndRecoveryClient)

    # 1. Worker A sends /api/chat -> hits HTTP disconnect -> marks UNCERTAIN_INFERENCE & raises UncertainGpuMutationError (NO retry)!
    ctx_a = _make_ctx("worker-A", 1, "qwen3.5:4b")
    with bind_gpu_lease_context(ctx_a):
        with pytest.raises(UncertainGpuMutationError):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")

    # 2. Worker B takes over token=2 for SAME or DIFFERENT model -> blocked fail-closed!
    shared_gpu.update({"holder": "worker-B", "token": 2})
    server["mode"] = "normal"
    ctx_b = _make_ctx("worker-B", 2, "qwen3.5:4b")
    with bind_gpu_lease_context(ctx_b):
        with pytest.raises(GpuHandoffUnsafeError, match="UNCERTAIN_INFERENCE"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        with pytest.raises(GpuHandoffUnsafeError, match="UNCERTAIN_INFERENCE"):
            clients._ollama_chat_json(model_name="gemma3:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
    assert server["chats"] == 0

    # 3. Stricter Run 5 fail-closed policy: even AFTER 20s elapsed AND healthy /api/ps == [], STILL BLOCKED (NO auto-recovery)!
    clock.advance(20.0)
    server["resident"] = []
    with bind_gpu_lease_context(ctx_b):
        with pytest.raises(GpuHandoffUnsafeError, match="UNCERTAIN_INFERENCE"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
    assert server["chats"] == 0

    # 4. ONLY explicit Controlled Recovery on verified reset runtime opens the barrier -> then Worker B succeeds!
    rec = execute_controlled_gpu_recovery(
        proof=ControlledRecoveryProof(
            operator_id="owner-op",
            reason="Controlled Ollama reset after A disconnect",
            old_workers_quiesced=True,
            ollama_runtime_reset_verified=True,
            previous_ollama_instance_id="ollama-inst-1",
            current_ollama_instance_id="ollama-inst-2",
            ollama_healthy=True,
            verified_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
            expected_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
            expected_barrier_token=1,
            expected_barrier_state="UNCERTAIN_INFERENCE",
        ),
        base_url="http://127.0.0.1:11434",
        probe_models_fn=lambda: [],
    )
    assert rec.recovered is True
    with bind_gpu_lease_context(ctx_b):
        res, _ = clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert res == {"recovered": "qwen3.5:4b"}
    assert server["chats"] == 1


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL", "").strip(),
    reason="Requires isolated PostgreSQL 17 via TEST_DATABASE_URL",
)
def test_g01_32_pg17_cross_process_handoff_barrier_survives_release_and_dirty_takeover() -> None:
    """Real PG17 proof of cross-process `v3_gpu_leases` handoff barrier (`<resource>:handoff`):
    1. PENDING_MUTATION / UNCERTAIN_UNLOAD persists in PostgreSQL even after `release_gpu_lease` clears the main lease!
    2. Dirty expired-lease takeover is detected and recorded in PostgreSQL, blocking Worker B until quiescence + clean-slate recovery.
    """
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from v3_platform.queue_service import acquire_gpu_lease, release_gpu_lease

    engine = create_engine(os.environ["TEST_DATABASE_URL"], pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    res_name = f"gpu:g01ho:{uuid4().hex[:8]}"
    ho_name = f"{res_name}:handoff"
    try:
        # 1. Worker A acquires token=1, marks UNCERTAIN_UNLOAD, then releases main GPU lease -> barrier MUST SURVIVE release!
        with SessionLocal() as db:
            tok_a = acquire_gpu_lease(db, worker_id="worker-A", model_name="qwen3.5:4b", resource_name=res_name, lease_seconds=60)
            assert tok_a == 1
            mark_pg_gpu_handoff_state(
                db,
                resource_name=res_name,
                state="UNCERTAIN_UNLOAD",
                worker_id="worker-A",
                fencing_token=tok_a,
                active_model="qwen3.5:4b",
                quiesce_seconds=10.0,
            )
            assert release_gpu_lease(db, worker_id="worker-A", fencing_token=tok_a, resource_name=res_name) is True
            db.commit()

        # 2. Worker B (different process / fresh coordinator!) acquires token=2 -> PG barrier is STILL ACTIVE & BLOCKS Worker B!
        with SessionLocal() as db:
            tok_b = acquire_gpu_lease(db, worker_id="worker-B", model_name="qwen3.5:4b", resource_name=res_name, lease_seconds=60)
            assert tok_b == 2
            pg_state = read_pg_gpu_handoff_state(db, resource_name=res_name)
            assert pg_state is not None
            assert pg_state["state"] == "UNCERTAIN_UNLOAD"
            assert pg_state["model_name"] == "qwen3.5:4b"
            assert pg_state["fencing_token"] == 1
            assert pg_state["remaining_seconds"] > 0.0
            db.commit()

        # Wire Worker B's GpuLeaseContext to PG handoff read/clear (with empty in-process coordinator to prove cross-process PG enforcement!)
        GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()

        def _pg_verify(gctx: GpuLeaseContext, _op: str, _m: str, _ac: bool) -> tuple[bool, str]:
            t, _, _, _ = gctx.snapshot()
            with SessionLocal() as db:
                return verify_pg_gpu_lease_owned(db, resource_name=res_name, worker_id="worker-B", fencing_token=int(t or 0))

        def _pg_read(_gctx: GpuLeaseContext) -> dict[str, Any] | None:
            with SessionLocal() as db:
                return read_pg_gpu_handoff_state(db, resource_name=res_name)

        def _pg_clear(_gctx: GpuLeaseContext, exp_tok: int, exp_state: str | None) -> bool:
            with SessionLocal() as db:
                ok = clear_pg_gpu_handoff_state(db, resource_name=res_name, expected_fencing_token=exp_tok, expected_state=exp_state)
                db.commit()
                return ok

        ctx_b = GpuLeaseContext(
            mode="official_worker",
            worker_id="worker-B",
            resource_name=res_name,
            job_id="job-B",
            job_fencing_token=1,
            verify_fn=_pg_verify,
            handoff_read_fn=_pg_read,
            handoff_clear_fn=_pg_clear,
        )
        ctx_b.bind_acquired_token(tok_b, model_name="qwen3.5:4b")

        with bind_gpu_lease_context(ctx_b):
            with pytest.raises(GpuHandoffUnsafeError, match="UNCERTAIN_UNLOAD"):
                clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")

        # 3. Expire barrier timestamp in PG -> MUST STAY BLOCKED until conditional Controlled Recovery!
        with SessionLocal() as db:
            db.execute(text("UPDATE v3_gpu_leases SET lease_expires_at = clock_timestamp() - interval '20 seconds' WHERE resource_name = :r"), {"r": ho_name})
            db.commit()

        with bind_gpu_lease_context(ctx_b):
            with pytest.raises(GpuHandoffUnsafeError, match="UNCERTAIN_UNLOAD"):
                clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")

        # Release Worker B lease first, then run conditional Controlled Recovery on PG17!
        with SessionLocal() as db:
            assert release_gpu_lease(db, worker_id="worker-B", fencing_token=tok_b, resource_name=res_name) is True
            db.commit()

        with SessionLocal() as db:
            res = execute_controlled_gpu_recovery(
                proof=ControlledRecoveryProof(
                    operator_id="owner-pg17",
                    reason="Controlled reset verified on PG17",
                    old_workers_quiesced=True,
                    ollama_runtime_reset_verified=True,
                    previous_ollama_instance_id="old-inst",
                    current_ollama_instance_id="new-inst",
                    ollama_healthy=True,
                    verified_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
                    expected_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
                    expected_barrier_token=tok_a,
                    expected_barrier_state="UNCERTAIN_UNLOAD",
                ),
                base_url="http://127.0.0.1:11434",
                probe_models_fn=lambda: [],
                resource_name=res_name,
                db=db,
            )
            assert res.recovered is True
            db.commit()

        with SessionLocal() as db:
            assert read_pg_gpu_handoff_state(db, resource_name=res_name) is None
    finally:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM v3_gpu_leases WHERE resource_name IN (:r1, :r2)"), {"r1": res_name, "r2": ho_name})
            db.commit()
        engine.dispose()


# ==============================================================================
# G01 Run 5 Strict Fail-Closed & Controlled Recovery Tests (G01-T33 .. G01-T38)
# ==============================================================================


def test_g01_33_pg_barrier_mark_failure_blocks_mutation_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T33: Durable PG barrier mark failure MUST raise and dispatch ZERO HTTP mutations (chat, load, unload)."""
    http_calls: list[str] = []

    class _SpyClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SpyClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            http_calls.append(url)
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _SpyClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _SpyClient)

    def _failing_mark(_gctx: GpuLeaseContext, _state: str, _model: str, _qsec: float) -> bool:
        raise RuntimeError("PG connection lost during durable barrier mark")

    ctx = GpuLeaseContext(
        mode="official_worker",
        worker_id="w-mark-fail",
        job_id="job-33",
        job_fencing_token=1,
        verify_fn=lambda *_a: (True, "OK"),
        handoff_mark_fn=_failing_mark,
        handoff_read_fn=lambda _g: None,
        handoff_clear_fn=lambda *_a: True,
        require_durable_handoff=True,
    )
    ctx.bind_acquired_token(1, model_name="qwen3.5:4b")

    with bind_gpu_lease_context(ctx):
        # 1. Direct coordinator begin_operation MUST raise (NEVER return op_id!)
        with pytest.raises(GpuHandoffUnsafeError) as exc_bo:
            GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(base_url="http://127.0.0.1:11434", kind="IN_FLIGHT_UNLOAD", model_name="qwen3.5:4b")
        assert exc_bo.value.reason == "HANDOFF_BARRIER_MARK_FAILED"

        # 2. Adapter _ollama_chat_json & unload_ollama_model_verified dispatch ZERO POSTs!
        with pytest.raises(GpuHandoffUnsafeError, match="durable PostgreSQL barrier mark failed"):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434") is False

        # 3. Runtime controller load_model & unload_model_verified dispatch ZERO POSTs!
        ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434")
        with pytest.raises(GpuHandoffUnsafeError):
            ctrl.load_model("qwen3.5:4b")
        ok_u, _, _ = ctrl.unload_model_verified("qwen3.5:4b")
        assert ok_u is False and ctrl.last_unload_outcome.error_code == "HANDOFF_BARRIER_MARK_FAILED"

    assert http_calls == []


def test_g01_34_pg_barrier_read_failure_blocks_gpu_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T34: DB read failure MUST fail closed (NEVER returning None as clean) and dispatch ZERO GPU requests."""
    http_calls: list[str] = []

    class _SpyClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_SpyClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            http_calls.append(f"GET:{url}")
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            http_calls.append(f"POST:{url}")
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _SpyClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _SpyClient)

    def _failing_read(_gctx: GpuLeaseContext) -> dict[str, Any] | None:
        raise RuntimeError("PG read timeout on v3_gpu_leases")

    ctx = GpuLeaseContext(
        mode="official_worker",
        worker_id="w-read-fail",
        job_id="job-34",
        job_fencing_token=1,
        verify_fn=lambda *_a: (True, "OK"),
        handoff_mark_fn=lambda *_a: True,
        handoff_read_fn=_failing_read,
        handoff_clear_fn=lambda *_a: True,
        require_durable_handoff=True,
    )
    ctx.bind_acquired_token(1, model_name="qwen3.5:4b")

    with bind_gpu_lease_context(ctx):
        with pytest.raises(GpuHandoffUnsafeError) as exc_chat:
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert exc_chat.value.reason == "HANDOFF_BARRIER_READ_FAILED"

        ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434")
        with pytest.raises(GpuHandoffUnsafeError) as exc_load:
            ctrl.load_model("qwen3.5:4b")
        assert exc_load.value.reason == "HANDOFF_BARRIER_READ_FAILED"

    assert http_calls == []


def test_g01_35_uncertain_barrier_past_15s_with_empty_ps_stays_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T35: Uncertain barrier past 15s AND empty /api/ps MUST STAY BLOCKED without Controlled Recovery."""
    clock = _FakeClock(start=10000.0)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.time.monotonic", clock)
    monkeypatch.setattr(clients.time, "monotonic", clock)

    # 1. In-process UNCERTAIN_UNLOAD past 15s + empty /api/ps -> MUST stay BLOCKED!
    op = GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(base_url="http://127.0.0.1:11434", kind="IN_FLIGHT_UNLOAD", model_name="qwen3.5:4b", quiesce_seconds=15.0)
    GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_uncertain(
        base_url="http://127.0.0.1:11434",
        op_id=op,
        state="UNCERTAIN_UNLOAD",
        model_name="qwen3.5:4b",
        reason="timeout",
        quiesce_seconds=15.0,
    )
    clock.advance(60.0)  # Far beyond 15s!

    with pytest.raises(GpuHandoffUnsafeError, match="Controlled Manual Recovery required"):
        assert_or_recover_gpu_handoff(
            base_url="http://127.0.0.1:11434",
            requested_model="qwen3.5:4b",
            operation="inference_chat",
            probe_models_fn=lambda: [],
            unload_model_fn=lambda _m: True,
        )

    # 2. PostgreSQL expired PENDING_UNLOAD (remaining_seconds=0.0) + empty /api/ps -> MUST stay BLOCKED!
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    ctx_pg = GpuLeaseContext(
        mode="official_worker",
        worker_id="worker-B",
        job_id="job-35",
        job_fencing_token=2,
        verify_fn=lambda *_a: (True, "OK"),
        handoff_mark_fn=lambda *_a: True,
        handoff_read_fn=lambda _g: {
            "state": "PENDING_UNLOAD",
            "owner_id": "worker-A",
            "fencing_token": 1,
            "model_name": "qwen3.5:4b",
            "remaining_seconds": 0.0,
            "source": "postgres",
        },
        handoff_clear_fn=lambda *_a: True,
        require_durable_handoff=True,
    )
    ctx_pg.bind_acquired_token(2, model_name="qwen3.5:4b")
    with bind_gpu_lease_context(ctx_pg):
        with pytest.raises(GpuHandoffUnsafeError, match="PENDING_UNLOAD"):
            assert_gpu_handoff_safe(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b", operation="inference_chat")


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL", "").strip(),
    reason="Requires isolated PostgreSQL 17 via TEST_DATABASE_URL",
)
def test_g01_36_pg17_stale_token_cannot_overwrite_or_clear_newer_barrier() -> None:
    """G01-T36 (Real PG17): Stale token cannot overwrite or clear newer barrier; unconditional clear rejected."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(os.environ["TEST_DATABASE_URL"], pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    res_name = f"gpu:g01t36:{uuid4().hex[:8]}"
    ho_name = f"{res_name}:handoff"
    try:
        # 1. Token 2 writes PENDING_UNLOAD -> succeeds
        with SessionLocal() as db:
            assert mark_pg_gpu_handoff_state(db, resource_name=res_name, state="PENDING_UNLOAD", worker_id="worker-B", fencing_token=2, active_model="gemma3:4b", quiesce_seconds=15.0) is True
            db.commit()

        # 2. Stale token 1 attempts to overwrite token 2's barrier -> REJECTED (False)!
        with SessionLocal() as db:
            assert mark_pg_gpu_handoff_state(db, resource_name=res_name, state="UNCERTAIN_UNLOAD", worker_id="worker-A", fencing_token=1, active_model="qwen3.5:4b", quiesce_seconds=30.0) is False
            st = read_pg_gpu_handoff_state(db, resource_name=res_name)
            assert st is not None and st["fencing_token"] == 2 and st["model_name"] == "gemma3:4b"
            db.commit()

        # 3. Token 2 escalates PENDING_UNLOAD -> UNCERTAIN_UNLOAD -> succeeds; downgrade back to PENDING_UNLOAD -> REJECTED!
        with SessionLocal() as db:
            assert mark_pg_gpu_handoff_state(db, resource_name=res_name, state="UNCERTAIN_UNLOAD", worker_id="worker-B", fencing_token=2, active_model="gemma3:4b", quiesce_seconds=15.0) is True
            assert mark_pg_gpu_handoff_state(db, resource_name=res_name, state="PENDING_UNLOAD", worker_id="worker-B", fencing_token=2, active_model="gemma3:4b", quiesce_seconds=15.0) is False
            # Token 3 attempting PENDING_INFERENCE over unrecovered UNCERTAIN_UNLOAD -> REJECTED!
            assert mark_pg_gpu_handoff_state(db, resource_name=res_name, state="PENDING_INFERENCE", worker_id="worker-C", fencing_token=3, active_model="qwen3.5:4b", quiesce_seconds=15.0) is False
            db.commit()

        # 4. Stale token 1 clear -> REJECTED; unconditional clear (None) -> ValueError!
        with SessionLocal() as db:
            assert clear_pg_gpu_handoff_state(db, resource_name=res_name, expected_fencing_token=1) is False
            with pytest.raises(ValueError, match="unconditional clear forbidden"):
                clear_pg_gpu_handoff_state(db, resource_name=res_name, expected_fencing_token=None)  # type: ignore[arg-type]
            # Wrong state prefix -> REJECTED!
            assert clear_pg_gpu_handoff_state(db, resource_name=res_name, expected_fencing_token=2, expected_state="PENDING_") is False
            # Exact CAS match (token=2, UNCERTAIN_UNLOAD) -> succeeds!
            assert clear_pg_gpu_handoff_state(db, resource_name=res_name, expected_fencing_token=2, expected_state="UNCERTAIN_UNLOAD") is True
            db.commit()

        # 5. Even AFTER clear, fencing_token remains 2 monotonically -> stale token 1 STILL cannot write!
        with SessionLocal() as db:
            assert read_pg_gpu_handoff_state(db, resource_name=res_name) is None
            assert mark_pg_gpu_handoff_state(db, resource_name=res_name, state="PENDING_UNLOAD", worker_id="worker-A", fencing_token=1, active_model="qwen3.5:4b", quiesce_seconds=15.0) is False
            db.commit()
    finally:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM v3_gpu_leases WHERE resource_name IN (:r1, :r2)"), {"r1": res_name, "r2": ho_name})
            db.commit()
        engine.dispose()


def test_g01_37_disconnect_after_dispatch_never_retries_chat_load_or_unload(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T37: Post-dispatch disconnect/timeout leaves unknown server state -> MUST NOT retry (only 1 POST sent!)."""
    counts = {"chat": 0, "load": 0, "unload": 0}

    class _DisconnectClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_DisconnectClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            if url.endswith("/api/chat"):
                counts["chat"] += 1
                raise httpx.RemoteProtocolError("Server disconnected after chat dispatch")
            if json.get("keep_alive") == 0:
                counts["unload"] += 1
                raise httpx.RemoteProtocolError("Server disconnected after unload dispatch")
            counts["load"] += 1
            raise httpx.ReadTimeout("Timed out after load dispatch")

    monkeypatch.setenv("V3_OLLAMA_MAX_RETRIES", "2")
    monkeypatch.setenv("V3_OLLAMA_RETRY_BACKOFF_SECONDS", "0.0")
    monkeypatch.setattr(clients.httpx, "Client", _DisconnectClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _DisconnectClient)

    # 1. _ollama_chat_json: ONLY 1 POST sent (NO 2nd retry POST!) + barrier stays active!
    with pytest.raises(UncertainGpuMutationError):
        clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
    assert counts["chat"] == 1
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is not None

    # 2. OllamaModelRuntimeController.load_model: ONLY 1 POST sent!
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434")
    with pytest.raises(UncertainGpuMutationError):
        ctrl.load_model("qwen3.5:4b")
    assert counts["load"] == 1
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is not None

    # 3. unload_ollama_model_verified: ONLY 1 POST sent (NO retry POST!) + barrier stays active (empty /ps does NOT clear)!
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    assert clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=0.2) is False
    assert counts["unload"] == 1
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is not None

    # 4. OllamaModelRuntimeController.unload_model_verified: ONLY 1 POST sent + barrier stays active!
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    counts["unload"] = 0
    ok_cu, _, res_cu = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=0.2)
    assert ok_cu is False and res_cu is None
    assert counts["unload"] == 1
    assert ctrl.last_unload_outcome is not None and ctrl.last_unload_outcome.error_code == "UNCERTAIN_POST_DISPATCH_UNLOAD"
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is not None


def test_g01_38_controlled_recovery_preconditions_clear_failure_and_success() -> None:
    """G01-T38: Controlled recovery enforces all preconditions, stays BLOCKED on PG clear failure, and succeeds on valid reset."""
    op = GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(base_url="http://127.0.0.1:11434", kind="IN_FLIGHT_UNLOAD", model_name="qwen3.5:4b")
    GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_uncertain(
        base_url="http://127.0.0.1:11434",
        op_id=op,
        state="UNCERTAIN_UNLOAD",
        model_name="qwen3.5:4b",
        reason="disconnect",
    )

    base_proof = ControlledRecoveryProof(
        operator_id="owner-admin",
        reason="Verified controlled Ollama container restart",
        old_workers_quiesced=True,
        ollama_runtime_reset_verified=True,
        previous_ollama_instance_id="inst-before-1",
        current_ollama_instance_id="inst-after-2",
        ollama_healthy=True,
        verified_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
        expected_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
        expected_barrier_token=1,
        expected_barrier_state="UNCERTAIN_UNLOAD",
    )

    # 1. Rejects missing preconditions (same Ollama instance, digest mismatch, active lease held, non-empty /api/ps)
    with pytest.raises(GpuHandoffUnsafeError, match="SAME_OLLAMA_INSTANCE|matches previous"):
        execute_controlled_gpu_recovery(
            proof=base_proof.model_copy(update={"current_ollama_instance_id": "inst-before-1"}),
            base_url="http://127.0.0.1:11434",
            probe_models_fn=lambda: [],
        )
    with pytest.raises(GpuHandoffUnsafeError, match="digest mismatch"):
        execute_controlled_gpu_recovery(
            proof=base_proof.model_copy(update={"verified_model_digests": {"qwen3.5:4b": "sha256:wrong", "gemma3:4b": FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS["gemma3:4b"]}}),
            base_url="http://127.0.0.1:11434",
            probe_models_fn=lambda: [],
        )
    with pytest.raises(GpuHandoffUnsafeError, match="still held"):
        execute_controlled_gpu_recovery(
            proof=base_proof,
            base_url="http://127.0.0.1:11434",
            probe_models_fn=lambda: [],
            check_active_lease_free_fn=lambda: False,
        )
    with pytest.raises(GpuHandoffUnsafeError, match="still reports resident"):
        execute_controlled_gpu_recovery(
            proof=base_proof,
            base_url="http://127.0.0.1:11434",
            probe_models_fn=lambda: [{"name": "qwen3.5:4b"}],
            check_active_lease_free_fn=lambda: True,
        )

    # 2. PG clear failure (raises OR returns False) -> MUST raise and LEAVE in-process barrier BLOCKED!
    with pytest.raises(GpuHandoffUnsafeError, match="durable PostgreSQL barrier clear raised"):
        execute_controlled_gpu_recovery(
            proof=base_proof,
            base_url="http://127.0.0.1:11434",
            probe_models_fn=lambda: [],
            check_active_lease_free_fn=lambda: True,
            clear_pg_fn=lambda _t, _s: (_ for _ in ()).throw(RuntimeError("PG write failed")),
        )
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is not None

    with pytest.raises(GpuHandoffUnsafeError, match="matched 0 rows"):
        execute_controlled_gpu_recovery(
            proof=base_proof,
            base_url="http://127.0.0.1:11434",
            probe_models_fn=lambda: [],
            check_active_lease_free_fn=lambda: True,
            clear_pg_fn=lambda _t, _s: False,
        )
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is not None

    # 3. Valid proof + conditional PG clear returns True -> recovers cleanly and unblocks operations!
    cas_seen: list[tuple[int, str]] = []

    def _ok_clear(tok: int, st: str) -> bool:
        cas_seen.append((tok, st))
        return True

    res = execute_controlled_gpu_recovery(
        proof=base_proof,
        base_url="http://127.0.0.1:11434",
        probe_models_fn=lambda: [],
        check_active_lease_free_fn=lambda: True,
        clear_pg_fn=_ok_clear,
    )
    assert res.recovered is True and res.verified_empty_ps is True
    assert cas_seen == [(1, "UNCERTAIN_UNLOAD")]
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is None


def test_g01_39_r5_p0_01_cleanup_unload_cannot_overwrite_pending_barrier_after_escalation_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """G01-T39 (R5-P0-01): Reproduces exact Run 5 audit finding and proves fail-closed protection.

    Sequence:
      1. Inference writes durable PENDING_INFERENCE (token=7).
      2. HTTP disconnect occurs on /api/chat.
      3. Escalation mark UNCERTAIN_INFERENCE raises DB error -> durable row remains PENDING_INFERENCE (token=7).
      4. Same execution still holds GPU ownership and enters cleanup (both controller & official adapter unload).
      5. Neither controller unload nor adapter unload dispatches POST /api/generate, marks PENDING_UNLOAD, or clears barrier.
      6. Durable PENDING_INFERENCE stays intact and blocks successor worker (token=8).
    """
    pg_row: dict[str, Any] = {"holder": None, "token": 0, "model": None}
    events: list[str] = []
    http_posts: list[str] = []

    def _mark(_ctx: GpuLeaseContext, state: str, model: str, _q: float) -> bool:
        events.append(f"PG_MARK:{state}")
        if state == "UNCERTAIN_INFERENCE":
            raise RuntimeError("Injected escalation DB failure")
        if pg_row["holder"] is not None:
            # Mirror hardened PG SQL WHERE: PENDING* can NEVER overwrite active barrier (even same token!)
            if state.startswith("PENDING"):
                return False
            if int(_ctx.snapshot()[0] or 0) < int(pg_row["token"]):
                return False
        pg_row["holder"] = f"{state}:{_ctx.worker_id}"
        pg_row["token"] = int(_ctx.snapshot()[0] or 0)
        pg_row["model"] = model
        return True

    def _read(_ctx: GpuLeaseContext) -> dict[str, Any] | None:
        if pg_row["holder"] is None:
            return None
        st, owner = pg_row["holder"].split(":", 1)
        return {
            "state": st,
            "owner_id": owner,
            "fencing_token": pg_row["token"],
            "model_name": pg_row["model"],
            "remaining_seconds": 15.0,
            "source": "postgres",
        }

    def _clear(_ctx: GpuLeaseContext, expected_tok: int, expected_state: str | None) -> bool:
        events.append(f"PG_CLEAR:{expected_tok}:{expected_state}")
        if pg_row["holder"] is None or int(pg_row["token"]) != int(expected_tok):
            return False
        if expected_state and not str(pg_row["holder"]).startswith(expected_state):
            return False
        pg_row["holder"] = None
        pg_row["model"] = None
        return True

    class _DisconnectChatSpyClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "_DisconnectChatSpyClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def get(self, url: str) -> Any:
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            resp.json.return_value = {"models": []}
            return resp

        def post(self, url: str, json: dict[str, Any]) -> Any:
            http_posts.append(url)
            if url.endswith("/api/chat"):
                raise httpx.RemoteProtocolError("Server disconnected mid-chat")
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            return resp

    monkeypatch.setattr(clients.httpx, "Client", _DisconnectChatSpyClient)
    monkeypatch.setattr("modules.evaluation.gpu_scheduler.httpx.Client", _DisconnectChatSpyClient)

    ctx_a = GpuLeaseContext(
        mode="official_worker",
        worker_id="worker-a",
        job_id="job-a",
        job_fencing_token=7,
        verify_fn=lambda _c, _o, _m, _a: (True, "OK"),
        handoff_mark_fn=_mark,
        handoff_read_fn=_read,
        handoff_clear_fn=_clear,
        require_durable_handoff=True,
    )
    ctx_a.bind_acquired_token(7, model_name="qwen3.5:4b")

    with bind_gpu_lease_context(ctx_a):
        with pytest.raises(UncertainGpuMutationError):
            clients._ollama_chat_json(model_name="qwen3.5:4b", system_prompt="s", user_prompt="u", base_url="http://127.0.0.1:11434")
        assert pg_row["holder"] == "PENDING_INFERENCE:worker-a"
        assert pg_row["token"] == 7

        # Same worker STILL owns GPU lease and tries BOTH controller unload & official adapter unload cleanup
        ctrl = OllamaModelRuntimeController("http://127.0.0.1:11434")
        ok_ctrl, _, res_ctrl = ctrl.unload_model_verified("qwen3.5:4b", max_wait_sec=1.0)
        assert ok_ctrl is False and res_ctrl is None
        assert ctrl.last_unload_outcome is not None and "HANDOFF_BARRIER_ACTIVE" in (ctrl.last_unload_outcome.error_code or "")

        ok_adapter = clients.unload_ollama_model_verified("qwen3.5:4b", "http://127.0.0.1:11434", max_wait_sec=1.0)
        assert ok_adapter is False

        # Direct begin_operation must also fail closed WITHOUT calling PG_MARK!
        with pytest.raises(GpuHandoffUnsafeError, match="HANDOFF_BARRIER_ACTIVE|existing active handoff barrier"):
            GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(base_url="http://127.0.0.1:11434", kind="IN_FLIGHT_UNLOAD", model_name="qwen3.5:4b")

    # ZERO unload HTTP POSTs, ZERO PG_MARK:PENDING_UNLOAD, ZERO PG_CLEAR!
    assert len(http_posts) == 1 and http_posts[0].endswith("/api/chat")
    assert events == ["PG_MARK:PENDING_INFERENCE", "PG_MARK:UNCERTAIN_INFERENCE"]
    assert pg_row["holder"] == "PENDING_INFERENCE:worker-a"
    assert pg_row["token"] == 7

    # Successor worker (token=8, even with clean in-process coordinator!) MUST remain BLOCKED by durable PENDING_INFERENCE!
    GLOBAL_GPU_HANDOFF_COORDINATOR.reset_for_testing()
    ctx_b = GpuLeaseContext(
        mode="official_worker",
        worker_id="worker-b",
        job_id="job-b",
        job_fencing_token=8,
        verify_fn=lambda _c, _o, _m, _a: (True, "OK"),
        handoff_mark_fn=_mark,
        handoff_read_fn=_read,
        handoff_clear_fn=_clear,
        require_durable_handoff=True,
    )
    ctx_b.bind_acquired_token(8, model_name="qwen3.5:4b")
    with bind_gpu_lease_context(ctx_b):
        with pytest.raises(GpuHandoffUnsafeError, match="PENDING_INFERENCE"):
            assert_gpu_handoff_safe(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b", operation="chat")


def test_g01_40_pg17_same_token_cannot_overwrite_pending_barrier_or_cross_clear() -> None:
    """G01-T40 (R5-P0-01 on isolated PG17): Same token CANNOT overwrite PENDING_INFERENCE with PENDING_UNLOAD,
    wrong state/token CANNOT clear it, escalation PENDING->UNCERTAIN succeeds, and normal path stays clean."""
    test_db_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL not configured (executed on isolated Docker PG17).")

    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    res = f"gpu:g01t40:{uuid4().hex[:6]}"
    engine = create_engine(test_db_url, future=True)
    Session = sessionmaker(bind=engine, future=True)
    try:
        with Session() as db:
            # 1. Fresh mark PENDING_INFERENCE token=10 succeeds
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="PENDING_INFERENCE", worker_id="w1", fencing_token=10, active_model="qwen3.5:4b") is True
            db.commit()
            # 2. Same token=10 CANNOT overwrite PENDING_INFERENCE with PENDING_UNLOAD!
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="PENDING_UNLOAD", worker_id="w1", fencing_token=10, active_model="qwen3.5:4b") is False
            db.commit()
            st = read_pg_gpu_handoff_state(db, resource_name=res)
            assert st is not None and st["state"] == "PENDING_INFERENCE" and st["fencing_token"] == 10
            # 3. Wrong state / stale token / different token CANNOT clear PENDING_INFERENCE!
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=10, expected_state="PENDING_UNLOAD") is False
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=9, expected_state="PENDING_INFERENCE") is False
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=11, expected_state="PENDING_INFERENCE") is False
            db.commit()
            assert read_pg_gpu_handoff_state(db, resource_name=res)["state"] == "PENDING_INFERENCE"
            # 4. Normal-path exact clear succeeds and allows subsequent PENDING_UNLOAD operation!
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=10, expected_state="PENDING_INFERENCE") is True
            db.commit()
            assert read_pg_gpu_handoff_state(db, resource_name=res) is None
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="PENDING_UNLOAD", worker_id="w1", fencing_token=10, active_model="qwen3.5:4b") is True
            db.commit()
            # 5. Same token escalation PENDING_UNLOAD -> UNCERTAIN_UNLOAD succeeds; downgrade back to PENDING_* blocked!
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="UNCERTAIN_UNLOAD", worker_id="w1", fencing_token=10, active_model="qwen3.5:4b") is True
            db.commit()
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="PENDING_UNLOAD", worker_id="w1", fencing_token=10, active_model="qwen3.5:4b") is False
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=10, expected_state="PENDING_UNLOAD") is False
            db.commit()
            st2 = read_pg_gpu_handoff_state(db, resource_name=res)
            assert st2 is not None and st2["state"] == "UNCERTAIN_UNLOAD" and st2["fencing_token"] == 10
            # 6. Controlled clear with exact token+state succeeds
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=10, expected_state="UNCERTAIN_UNLOAD") is True
            db.commit()
            assert read_pg_gpu_handoff_state(db, resource_name=res) is None
            # 7. Even after clear, newer token=11 works while stale token=10 is permanently rejected!
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="PENDING_INFERENCE", worker_id="w2", fencing_token=11, active_model="gemma3:4b") is True
            db.commit()
            assert clear_pg_gpu_handoff_state(db, resource_name=res, expected_fencing_token=11, expected_state="PENDING_INFERENCE") is True
            db.commit()
            assert mark_pg_gpu_handoff_state(db, resource_name=res, state="PENDING_INFERENCE", worker_id="w1-stale", fencing_token=10, active_model="qwen3.5:4b") is False
            db.commit()
    finally:
        with Session() as db:
            db.execute(text("DELETE FROM v3_gpu_leases WHERE resource_name = :r"), {"r": f"{res}:handoff"})
            db.commit()
        engine.dispose()


def test_g01_41_r5_p1_01_controlled_recovery_mandatory_proof_and_baseline_digests() -> None:
    """G01-T41 (R5-P1-01): Rejects incomplete/non-baseline proof WITHOUT calling conditional clear; full baseline proof succeeds."""
    clear_calls: list[tuple[int, str]] = []

    def _spy_clear(tok: int, st: str) -> bool:
        clear_calls.append((tok, st))
        return True

    op = GLOBAL_GPU_HANDOFF_COORDINATOR.begin_operation(base_url="http://127.0.0.1:11434", kind="IN_FLIGHT_UNLOAD", model_name="qwen3.5:4b")
    GLOBAL_GPU_HANDOFF_COORDINATOR.end_operation_uncertain(
        base_url="http://127.0.0.1:11434",
        op_id=op,
        state="UNCERTAIN_UNLOAD",
        model_name="qwen3.5:4b",
        reason="disconnect",
    )

    valid_proof = ControlledRecoveryProof(
        operator_id="owner-admin",
        reason="Verified real Ollama container restart",
        old_workers_quiesced=True,
        ollama_runtime_reset_verified=True,
        previous_ollama_instance_id="cid12@2026-12-21T05:00:00Z",
        current_ollama_instance_id="cid12@2026-12-21T10:33:07Z",
        ollama_healthy=True,
        verified_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
        expected_model_digests=dict(FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS),
        expected_barrier_token=1,
        expected_barrier_state="UNCERTAIN_UNLOAD",
    )

    bad_cases: list[tuple[str, dict[str, Any], str]] = [
        ("missing_prev_none", {"previous_ollama_instance_id": None}, "MISSING_PREVIOUS_INSTANCE|required"),
        ("empty_prev", {"previous_ollama_instance_id": "   "}, "MISSING_PREVIOUS_INSTANCE|required"),
        ("empty_curr", {"current_ollama_instance_id": "   "}, "MISSING_CURRENT_INSTANCE|required"),
        ("same_instance", {"current_ollama_instance_id": "cid12@2026-12-21T05:00:00Z"}, "SAME_OLLAMA_INSTANCE|matches"),
        ("empty_expected_digests", {"expected_model_digests": {}, "verified_model_digests": {}}, "EMPTY_EXPECTED_DIGESTS|empty"),
        ("missing_gemma", {"expected_model_digests": {"qwen3.5:4b": FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS["qwen3.5:4b"]}}, "MISSING_BASELINE_MODEL|gemma3:4b"),
        ("missing_qwen", {"expected_model_digests": {"gemma3:4b": FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS["gemma3:4b"]}}, "MISSING_BASELINE_MODEL|qwen3.5:4b"),
        (
            "expected_not_baseline",
            {
                "expected_model_digests": {"qwen3.5:4b": "sha256:custom", "gemma3:4b": FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS["gemma3:4b"]},
                "verified_model_digests": {"qwen3.5:4b": "sha256:custom", "gemma3:4b": FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS["gemma3:4b"]},
            },
            "EXPECTED_DIGEST_NOT_BASELINE|baseline",
        ),
        (
            "actual_mismatch_baseline",
            {"verified_model_digests": {"qwen3.5:4b": FROZEN_BASELINE_OLLAMA_MODEL_DIGESTS["qwen3.5:4b"], "gemma3:4b": "sha256:badactual"}},
            "DIGEST_MISMATCH|mismatch",
        ),
    ]

    for label, patch, pattern in bad_cases:
        with pytest.raises(GpuHandoffUnsafeError, match=pattern):
            execute_controlled_gpu_recovery(
                proof=valid_proof.model_copy(update=patch),
                base_url="http://127.0.0.1:11434",
                probe_models_fn=lambda: [],
                check_active_lease_free_fn=lambda: True,
                clear_pg_fn=_spy_clear,
            )
        assert clear_calls == [], f"clear_pg_fn was unexpectedly called for negative case {label}!"

    # Positive proof with both frozen baseline digests & distinct non-empty instance IDs succeeds!
    res = execute_controlled_gpu_recovery(
        proof=valid_proof,
        base_url="http://127.0.0.1:11434",
        probe_models_fn=lambda: [],
        check_active_lease_free_fn=lambda: True,
        clear_pg_fn=_spy_clear,
    )
    assert res.recovered is True and clear_calls == [(1, "UNCERTAIN_UNLOAD")]
    assert GLOBAL_GPU_HANDOFF_COORDINATOR.inspect_barrier(base_url="http://127.0.0.1:11434", requested_model="qwen3.5:4b") is None
