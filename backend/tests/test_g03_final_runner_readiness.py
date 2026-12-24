"""Mock HTTP, Subprocess Orchestrator & Live PostgreSQL 17 Readiness Tests for G03 Final Acceptance Stack (P0-01/02/03).

ZERO LLM calls. ZERO GPU inference runs. ZERO edits to frozen application sources.
Tests:
1. P0-01 Real Output-Contract & Live PG17 Integration:
   Actual CanonicalDocument -> ParentChildChunkSet -> HybridRAGRetriever -> run_grounded_answer_probe (mock LLM)
   -> actual issued_snippets (BackendVerbatimSnippet) & verified_quote_resolutions -> verify_benchmark_evidence_against_pg17!
   Covers positive single-span, positive multi-span, positive parent-expanded/truncated context, and negative
   tampering cases (obsolete EXACT_SINGLE_SPAN, invalid offsets, wrong source, tampered bindings, tampered span hash)
   PLUS all 10 live PG17 security probes (SEC-01..SEC-10).
2. P0-02 Fail-Closed Supervisor & Single-Entry Subprocess Orchestrator:
   - Missing VRAM, failed/malformed /api/ps, missing competing-jobs (None), missing watched container / cgroup events.
   - Cgroup oom / oom_kill counter delta detection even when Docker OOMKilled=False & RestartCount=0.
   - Strict empty /api/ps == [] safe unload (rejects another resident model even if requested model is absent).
   - Bound telemetry coverage/gap/runtime evaluation against actual benchmark [start, end] & active inference intervals.
   - Active-request watchdog abort + strict empty unload on supervisor loss mid-request.
   - Real subprocess orchestrator (`run_orchestrated_final_acceptance`): clean run, runner crash cleanup, supervisor
     killed mid-run cleanup, and unverifiable unload fail-closed.
3. P0-03 Single-Run Binding, OS Lock, Exact 280 Combinations, Mandatory PG17 CLI & Durable Budget:
   - Immutable run binding blocks alternate output dir, alternate ledger dir, altered run_id/dataset/harness hashes.
   - OS-level SingleInstanceProcessLock blocks concurrent runner instances (same process & second OS process).
   - Exact 280 (query_id, branch) combination verifier (40 queries x 7 branches).
   - `--skip-pg17-verify` removed from production CLI; `--binding-registry` mandatory.
   - Durable fsync ledger: duplicate request_id, exhausted 280 cap, crash recovery preserving unclosed reservation,
     and 0-call resume skip.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
for _p in (_REPO_ROOT / "scripts" / "benchmarks", _REPO_ROOT / "backend", Path("/app"), Path("/benchmarks")):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from g03_final_acceptance_runner import (  # noqa: E402
    BRANCHES,
    FROZEN_CONFIG,
    build_cli_parser,
    compute_harness_hashes,
    execute_bounded_gpu_stage,
    stage_cpu_retrieval_7_branches,
    verify_expected_280_combinations,
)
from g03_final_call_ledger import (  # noqa: E402
    CallBudgetExhaustedError,
    CompletedInvocationReplayError,
    ConcurrentRunnerError,
    DuplicateRequestIdError,
    G03PreDispatchCallLedger,
    LedgerIntegrityError,
    RunBindingViolationError,
    SingleInstanceProcessLock,
    bind_or_verify_official_run,
    make_request_id,
)
from g03_final_orchestrator import run_orchestrated_final_acceptance  # noqa: E402
from g03_final_resource_supervisor import (  # noqa: E402
    COMPETING_RUNNING_JOBS_SQL,
    ActiveRequestWatchdog,
    ResourceTelemetrySupervisor,
    SupervisorLostError,
    check_supervisor_heartbeat,
    evaluate_telemetry_csv,
    verify_safe_gpu_quiescence_and_unload,
)
from modules.documents.ingest.canonical import (  # noqa: E402
    CanonicalDocument,
    build_canonical_document,
)
from modules.documents.ingest.models import (  # noqa: E402
    ContentBlock,
    DocumentUnit,
    ParsedDocument,
    SourceProvenance,
)
from modules.rag.hybrid_v3 import (  # noqa: E402
    HybridRAGRetriever,
    RetrievalScope,
    run_grounded_answer_probe,
)
from modules.rag.parent_child import build_parent_child_chunks  # noqa: E402
from modules.rag.pgvector_store import compute_nfc_sha256  # noqa: E402


class _MockOllamaState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.chat_calls = 0
        self.unload_calls = 0
        self.unload_models_seen: list[str] = []
        self.ps_calls = 0
        self.running_models: list[dict[str, Any]] = []
        self.chat_delay_sec: float = 0.0
        self.chat_started_event = threading.Event()
        self.release_slow_chat_event = threading.Event()
        self.keep_resident_on_unload: bool = False
        self.sticky_models: set[str] = set()
        self.malformed_ps: bool = False
        self.model_name: str = "qwen3.5:4b"


def _start_mock_ollama_server(state: _MockOllamaState) -> tuple[ThreadingHTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return None

        def do_GET(self) -> None:
            if self.path == "/api/ps":
                with state.lock:
                    state.ps_calls += 1
                    if state.malformed_ps:
                        body = {"models": [{}]}
                    else:
                        body = {"models": list(state.running_models)}
                raw = json.dumps(body).encode("utf-8")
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
            raw_req = self.rfile.read(length)
            req_json = json.loads(raw_req.decode("utf-8")) if raw_req else {}

            if self.path == "/api/generate":
                with state.lock:
                    state.unload_calls += 1
                    m_req = str(req_json.get("model") or "")
                    state.unload_models_seen.append(m_req)
                    if req_json.get("keep_alive") == 0 and not state.keep_resident_on_unload:
                        state.running_models = [
                            m
                            for m in state.running_models
                            if (m.get("name") or m.get("model")) != m_req
                            or (m.get("name") or m.get("model")) in state.sticky_models
                        ]
                raw = json.dumps({"done": True}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path == "/api/chat":
                with state.lock:
                    state.chat_calls += 1
                    state.running_models = [{"name": state.model_name, "model": state.model_name}]
                    delay = state.chat_delay_sec
                state.chat_started_event.set()
                if delay > 0:
                    state.release_slow_chat_event.wait(timeout=delay)

                msgs = req_json.get("messages") or []
                user_msg = msgs[-1].get("content", "") if msgs else ""
                real_sids = re.findall(r'"id"\s*:\s*"(E\d+_S\d+)"', user_msg)
                if real_sids:
                    payload_obj: dict[str, Any] = {
                        "decision": "ANSWER",
                        "answer": "Do phuc tap trung binh cua tim kiem tren BST la O(log n).",
                        "supporting_snippet_ids": [real_sids[0]],
                        "insufficiency_reason": None,
                    }
                else:
                    payload_obj = {
                        "decision": "INSUFFICIENT_EVIDENCE",
                        "answer": None,
                        "insufficiency_reason": "Mock insufficient evidence",
                    }
                    if "supporting_snippet_ids" in json.dumps(req_json.get("format", {})):
                        payload_obj["supporting_snippet_ids"] = []
                envelope = {
                    "model": state.model_name,
                    "message": {"role": "assistant", "content": json.dumps(payload_obj, ensure_ascii=False)},
                    "done": True,
                }
                raw = json.dumps(envelope, ensure_ascii=False).encode("utf-8")
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                return

            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{port}"


def _write_heartbeat(
    path: Path,
    *,
    status: str = "ACTIVE",
    age_offset_sec: float = 0.0,
    stop_rule: bool = False,
    stop_reason: str | None = None,
    all_probes_ok: bool = True,
    pid: int | None = None,
) -> None:
    hb = {
        "status": status,
        "ts_utc": "2026-12-23T06:00:00+00:00",
        "epoch_sec": time.time() - age_offset_sec,
        "supervisor_pid": os.getpid() if pid is None else pid,
        "host_identifier": socket.gethostname(),
        "sample_index": 1,
        "all_required_probes_ok": all_probes_ok,
        "stop_rule_triggered": stop_rule,
        "stop_reason": stop_reason,
    }
    path.write_text(json.dumps(hb), encoding="utf-8")


def _healthy_containers(names: list[str], *, cg_oom: int = 0, cg_kill: int = 0) -> dict[str, dict[str, Any]]:
    return {
        c: {
            "status": "running",
            "restart_count": 0,
            "oom_killed": False,
            "cgroup_oom": cg_oom,
            "cgroup_oom_kill": cg_kill,
        }
        for c in names
    }


class _TinyEmbedder:
    provider_name = "mock_tiny_embedder"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            h = hashlib.sha256(t.encode("utf-8")).digest()
            vec = [(b / 255.0) + 0.05 for b in h]
            norm = sum(x * x for x in vec) ** 0.5 or 1.0
            out.append([x / norm for x in vec])
        return out


class _TinyReranker:
    active_provider = "mock_tiny_reranker"
    provider_name = "mock_tiny_reranker"

    def rerank(self, query: str, passages: list[str], top_k: int = 5) -> list[tuple[int, float]]:
        q_toks = set(query.lower().split())
        scored = []
        for i, p in enumerate(passages):
            p_toks = set(p.lower().split())
            scored.append((i, len(q_toks & p_toks) / float(max(1, len(q_toks)))))
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored[:top_k]


def _make_sample_canonical_doc(doc_id: str = "doc_mock_01", ver_id: str = "dver_mock_01") -> CanonicalDocument:
    """Create a realistic CanonicalDocument producing single-span, multi-span, AND parent-expanded chunks!"""
    # Block 1 & 2 share NO sentence terminator at end of Block 1 so parent_child joins them with "\n"
    # and build_backend_verbatim_snippets produces a genuine MULTI-SPAN snippet spanning BOTH spans!
    part_a = "Cay nhi phan tim kiem BST luu tru khoa sao cho cay con trai nho hon nut goc"
    part_b = "va do phuc tap tim kiem trung binh la O(log n) con xau nhat la O(n)."
    # Block 3 is a standalone sentence inside one canonical span (SINGLE-SPAN snippet)
    single_txt = "Thuat toan duyet trung thu tu Inorder tren BST luon cho day khoa tang dan."
    # Longer companion blocks under the same section to force multiple child chunks inside one parent chunk!
    filler_sentences = " ".join(
        f"Chi tiet bo sung thu {i} ve can bang cay AVL va he so can bang trong cau truc du lieu."
        for i in range(1, 28)
    )
    parent_tail = "Hang doi uu tien Binary Heap ho tro chen O(log n) va xoa phan tu lon nhat O(log n)."

    prov1 = SourceProvenance(
        source_file_name="mock_ctdl.pdf",
        source_uri="mock://mock_ctdl.pdf",
        document_id=doc_id,
        document_type="pdf",
        page_number=1,
        extractor="mock",
        extraction_method="native_text",
    )
    prov2 = SourceProvenance(
        source_file_name="mock_ctdl.pdf",
        source_uri="mock://mock_ctdl.pdf",
        document_id=doc_id,
        document_type="pdf",
        page_number=2,
        extractor="mock",
        extraction_method="native_text",
    )
    u1 = DocumentUnit(
        unit_number=1,
        page_number=1,
        raw_text=f"{part_a}\n{part_b}\n{single_txt}",
        content_blocks=[
            ContentBlock(block_id=f"{ver_id}_h1", block_type="heading", content="Chuong 1: Cay BST", provenance=prov1),
            ContentBlock(block_id=f"{ver_id}_b1a", block_type="prose", content=part_a, provenance=prov1),
            ContentBlock(block_id=f"{ver_id}_b1b", block_type="prose", content=part_b, provenance=prov1),
            ContentBlock(block_id=f"{ver_id}_b1c", block_type="prose", content=single_txt, provenance=prov1),
        ],
    )
    u2 = DocumentUnit(
        unit_number=2,
        page_number=2,
        raw_text=f"{filler_sentences}\n{parent_tail}",
        content_blocks=[
            ContentBlock(block_id=f"{ver_id}_b2a", block_type="prose", content=filler_sentences, provenance=prov2),
            ContentBlock(block_id=f"{ver_id}_b2b", block_type="prose", content=parent_tail, provenance=prov2),
        ],
    )
    parsed = ParsedDocument(
        document_id=doc_id,
        document_type="pdf",
        source_file_name="mock_ctdl.pdf",
        source_uri="mock://mock_ctdl.pdf",
        units=[u1, u2],
    )
    return build_canonical_document(parsed, document_version_id=ver_id)


# ---------------------------------------------------------------------------
# P0-03 Tests: Ledger, Immutable Single-Run Binding, OS Lock, 280 Combos, CLI
# ---------------------------------------------------------------------------

def test_ledger_duplicate_request_id_and_exhausted_280_cap(tmp_path: Path) -> None:
    ledger = G03PreDispatchCallLedger(tmp_path / "ledger", run_id="run1", max_logical_invocations=280, max_physical_chat_calls=280)
    req1 = make_request_id("run1", "Q01", "dense_only", 1)
    ledger.record_pre_dispatch(request_id=req1, query_id="Q01", branch="dense_only", model_name="qwen3.5:4b", model_digest="abc")

    with pytest.raises(DuplicateRequestIdError):
        ledger.record_pre_dispatch(request_id=req1, query_id="Q01", branch="dense_only", model_name="qwen3.5:4b", model_digest="abc")

    for i in range(2, 281):
        rid = make_request_id("run1", f"Q{i:03d}", "dense_only", 1)
        ledger.record_pre_dispatch(request_id=rid, query_id=f"Q{i:03d}", branch="dense_only", model_name="qwen3.5:4b", model_digest="abc")
    assert ledger.cumulative_physical_calls == 280

    with pytest.raises(CallBudgetExhaustedError):
        ledger.record_pre_dispatch(
            request_id=make_request_id("run1", "Q281", "dense_only", 1),
            query_id="Q281",
            branch="dense_only",
            model_name="qwen3.5:4b",
            model_digest="abc",
        )

    # Reload with different run_id MUST fail closed!
    with pytest.raises(LedgerIntegrityError):
        G03PreDispatchCallLedger(tmp_path / "ledger", run_id="different_run_id", max_logical_invocations=280, max_physical_chat_calls=280)

    # Reload after restart: budget MUST NOT reset!
    reloaded = G03PreDispatchCallLedger(tmp_path / "ledger", run_id="run1", max_logical_invocations=280, max_physical_chat_calls=280)
    assert reloaded.cumulative_physical_calls == 280
    with pytest.raises(CallBudgetExhaustedError):
        reloaded.record_pre_dispatch(
            request_id=make_request_id("run1", "Q282", "dense_only", 1),
            query_id="Q282",
            branch="dense_only",
            model_name="qwen3.5:4b",
            model_digest="abc",
        )


def test_ledger_crash_recovery_preserves_inflight_budget_and_blocks_completed_replay(tmp_path: Path) -> None:
    ldir = tmp_path / "ledger_crash"
    l1 = G03PreDispatchCallLedger(ldir, run_id="run_crash", max_logical_invocations=5, max_physical_chat_calls=3)

    r1 = make_request_id("run_crash", "Q01", "dense_only", 1)
    l1.record_pre_dispatch(request_id=r1, query_id="Q01", branch="dense_only", model_name="qwen3.5:4b", model_digest="d")
    l1.record_post_dispatch(request_id=r1, status="COMPLETED", http_status=200, elapsed_sec=0.2, raw_response_text="{}")
    l1.record_invocation_complete(row={"query_id": "Q01", "branch": "dense_only", "answer": "ok"}, request_id=r1, short_circuited=False)

    r2 = make_request_id("run_crash", "Q02", "dense_only", 1)
    l1.record_pre_dispatch(request_id=r2, query_id="Q02", branch="dense_only", model_name="qwen3.5:4b", model_digest="d")

    l2 = G03PreDispatchCallLedger(ldir, run_id="run_crash", max_logical_invocations=5, max_physical_chat_calls=3)
    assert l2.cumulative_physical_calls == 2
    assert len(l2.reloaded_unclosed_inflight) == 1
    assert l2.reloaded_unclosed_inflight[0]["request_id"] == r2
    assert l2.is_invocation_completed("Q01", "dense_only") is True
    assert l2.is_invocation_completed("Q02", "dense_only") is False

    with pytest.raises(CompletedInvocationReplayError):
        l2.record_pre_dispatch(
            request_id=make_request_id("run_crash", "Q01", "dense_only", 2),
            query_id="Q01",
            branch="dense_only",
            model_name="qwen3.5:4b",
            model_digest="d",
        )
    with pytest.raises(DuplicateRequestIdError):
        l2.record_pre_dispatch(request_id=r2, query_id="Q02", branch="dense_only", model_name="qwen3.5:4b", model_digest="d")


def test_immutable_single_run_binding_blocks_alternate_dir_and_drift(tmp_path: Path) -> None:
    reg_path = tmp_path / "official_run_binding.json"
    out_dir = tmp_path / "official_out"
    ledger_dir = out_dir / "ledger"
    h_hashes = compute_harness_hashes()

    # 1. Initial bind succeeds
    rec = bind_or_verify_official_run(
        reg_path,
        run_id="G03-FINAL-001",
        dataset_canonical_sha256="85be4eb7" * 8,
        harness_hashes=h_hashes,
        fixed_output_dir=out_dir,
        fixed_ledger_dir=ledger_dir,
    )
    assert rec["status"] == "BOUND_SINGLE_OFFICIAL_RUN"

    # 2. Exact identical resume bind succeeds
    rec2 = bind_or_verify_official_run(
        reg_path,
        run_id="G03-FINAL-001",
        dataset_canonical_sha256="85be4eb7" * 8,
        harness_hashes=h_hashes,
        fixed_output_dir=out_dir,
        fixed_ledger_dir=ledger_dir,
    )
    assert rec2["binding_sha256"] == rec["binding_sha256"]

    # 3. Alternate output directory (budget reset attempt) -> BLOCKED!
    with pytest.raises(RunBindingViolationError, match="fixed_output_dir"):
        bind_or_verify_official_run(
            reg_path,
            run_id="G03-FINAL-001",
            dataset_canonical_sha256="85be4eb7" * 8,
            harness_hashes=h_hashes,
            fixed_output_dir=tmp_path / "alternate_out_reset_attempt",
            fixed_ledger_dir=ledger_dir,
        )

    # 4. Alternate ledger directory -> BLOCKED!
    with pytest.raises(RunBindingViolationError, match="fixed_ledger_dir"):
        bind_or_verify_official_run(
            reg_path,
            run_id="G03-FINAL-001",
            dataset_canonical_sha256="85be4eb7" * 8,
            harness_hashes=h_hashes,
            fixed_output_dir=out_dir,
            fixed_ledger_dir=tmp_path / "alternate_ledger",
        )

    # 5. Altered run_id, dataset hash, or harness hash -> BLOCKED!
    with pytest.raises(RunBindingViolationError, match="run_id"):
        bind_or_verify_official_run(
            reg_path,
            run_id="G03-FINAL-002",
            dataset_canonical_sha256="85be4eb7" * 8,
            harness_hashes=h_hashes,
            fixed_output_dir=out_dir,
            fixed_ledger_dir=ledger_dir,
        )
    with pytest.raises(RunBindingViolationError, match="dataset_canonical_sha256"):
        bind_or_verify_official_run(
            reg_path,
            run_id="G03-FINAL-001",
            dataset_canonical_sha256="0" * 64,
            harness_hashes=h_hashes,
            fixed_output_dir=out_dir,
            fixed_ledger_dir=ledger_dir,
        )
    tampered_h = dict(h_hashes)
    tampered_h["g03_final_pg17_verifier.py"] = "f" * 64
    with pytest.raises(RunBindingViolationError, match="harness_hashes"):
        bind_or_verify_official_run(
            reg_path,
            run_id="G03-FINAL-001",
            dataset_canonical_sha256="85be4eb7" * 8,
            harness_hashes=tampered_h,
            fixed_output_dir=out_dir,
            fixed_ledger_dir=ledger_dir,
        )

    # 6. Tampered registry file on disk -> BLOCKED!
    raw_reg = json.loads(reg_path.read_text(encoding="utf-8"))
    raw_reg["max_physical_chat_calls"] = 999
    reg_path.write_text(json.dumps(raw_reg), encoding="utf-8")
    with pytest.raises(RunBindingViolationError, match="TAMPERED"):
        bind_or_verify_official_run(
            reg_path,
            run_id="G03-FINAL-001",
            dataset_canonical_sha256="85be4eb7" * 8,
            harness_hashes=h_hashes,
            fixed_output_dir=out_dir,
            fixed_ledger_dir=ledger_dir,
        )


def test_single_instance_os_lock_blocks_concurrent_runner(tmp_path: Path) -> None:
    lock_path = tmp_path / "official.lock"
    bench_dir = str(Path(__file__).resolve().parents[2] / "scripts" / "benchmarks")
    if not Path(bench_dir).exists():
        bench_dir = "/benchmarks"

    probe_script = tmp_path / "try_lock.py"
    probe_script.write_text(
        f"import sys\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {bench_dir!r})\n"
        f"from g03_final_call_ledger import SingleInstanceProcessLock, ConcurrentRunnerError\n"
        f"try:\n"
        f"    with SingleInstanceProcessLock(Path({str(lock_path)!r})):\n"
        f"        print('ACQUIRED')\n"
        f"        raise SystemExit(0)\n"
        f"except ConcurrentRunnerError as exc:\n"
        f"    print('BLOCKED:' + str(exc))\n"
        f"    raise SystemExit(42)\n",
        encoding="utf-8",
    )

    with SingleInstanceProcessLock(lock_path):
        # Same-process second lock blocked
        with pytest.raises(ConcurrentRunnerError):
            with SingleInstanceProcessLock(lock_path):
                pass
        # Separate OS subprocess trying to acquire same lock MUST be blocked fail-closed!
        cp = subprocess.run([sys.executable, str(probe_script)], capture_output=True, text=True, timeout=10)
        assert cp.returncode == 42
        assert "BLOCKED:" in cp.stdout

    # After release, another process CAN acquire cleanly!
    cp_after = subprocess.run([sys.executable, str(probe_script)], capture_output=True, text=True, timeout=10)
    assert cp_after.returncode == 0
    assert "ACQUIRED" in cp_after.stdout


def test_verify_expected_280_combinations_and_no_skip_pg17_cli() -> None:
    # CLI MUST NOT expose --skip-pg17-verify and MUST require --binding-registry!
    parser = build_cli_parser()
    opt_strings = {s for act in parser._actions for s in act.option_strings}
    assert "--skip-pg17-verify" not in opt_strings
    assert "--binding-registry" in opt_strings

    queries = [
        {"query_id": f"H-ANS-{i:02d}", "answerability": "ANSWERABLE"} for i in range(1, 29)
    ] + [
        {"query_id": f"H-UNANS-{i:02d}", "answerability": "UNANSWERABLE"} for i in range(1, 13)
    ]
    manifest = {"fresh_holdout_queries": queries}
    items = [{"query_id": q["query_id"], "branch": b} for q in queries for b in BRANCHES]

    res = verify_expected_280_combinations(items, manifest)
    assert res["verified"] is True
    assert res["expected_total"] == 280
    assert res["unique_pairs"] == 280

    # Missing 1 pair fails closed
    with pytest.raises(ValueError, match="Expected exactly 280"):
        verify_expected_280_combinations(items[:-1], manifest)

    # Duplicate pair replacing another pair fails closed
    dup_items = list(items)
    dup_items[-1] = dict(items[0])
    with pytest.raises(ValueError, match="Duplicate"):
        verify_expected_280_combinations(dup_items, manifest)

    # Unexpected query_id fails closed
    bad_items = list(items)
    bad_items[-1] = {"query_id": "UNEXPECTED-Q99", "branch": BRANCHES[0]}
    with pytest.raises(ValueError, match="Combination mismatch"):
        verify_expected_280_combinations(bad_items, manifest)


# ---------------------------------------------------------------------------
# P0-02 Tests: Fail-Closed Probes, Cgroup OOM, Strict Empty Unload, Bound Eval, Orchestrator
# ---------------------------------------------------------------------------

def test_supervisor_fail_closed_on_missing_probes_and_preserves_failure_status(tmp_path: Path) -> None:
    watched = ["QBankCTU-ollama", "QBankCTU-postgres"]

    # 1. Missing VRAM probe -> STOPPED_PROBE_FAILURE (NEVER healthy!)
    s_vram = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "miss_vram",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.1,
        watched_containers=watched,
        vram_probe_fn=lambda: (False, None, None, None),
        ps_probe_fn=lambda _u: (True, [], None),
        ram_probe_fn=lambda: 5.0,
        docker_counter_fn=_healthy_containers,
        competing_jobs_fn=lambda: 0,
    )
    s_vram.start_background()
    chk_v = check_supervisor_heartbeat(tmp_path / "miss_vram" / "supervisor_heartbeat.json")
    assert chk_v.healthy is False
    assert "STOPPED_PROBE_FAILURE" in chk_v.reason
    assert "VRAM_PROBE_MISSING_FAIL_CLOSED" in chk_v.reason
    # Calling stop_background MUST NOT overwrite STOPPED_PROBE_FAILURE with STOPPED_CLEAN!
    res_v = s_vram.stop_background()
    assert res_v["passed"] is False
    hb_after = json.loads((tmp_path / "miss_vram" / "supervisor_heartbeat.json").read_text(encoding="utf-8"))
    assert hb_after["status"] == "STOPPED_PROBE_FAILURE"
    assert hb_after["stop_rule_triggered"] is True

    # 2. Failed / malformed /api/ps -> STOPPED_PROBE_FAILURE
    s_ps = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "miss_ps",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.1,
        watched_containers=watched,
        vram_probe_fn=lambda: (True, 1000.0, 5000.0, 1.0),
        ps_probe_fn=lambda _u: (False, [], "MALFORMED_MODEL_ENTRY_MISSING_ID@0"),
        ram_probe_fn=lambda: 5.0,
        docker_counter_fn=_healthy_containers,
        competing_jobs_fn=lambda: 0,
    )
    s_ps.start_background()
    chk_ps = check_supervisor_heartbeat(tmp_path / "miss_ps" / "supervisor_heartbeat.json")
    assert chk_ps.healthy is False
    assert "OLLAMA_PS_PROBE_FAILED" in chk_ps.reason
    s_ps.stop_background()

    # 3. Missing competing-worker query (None) -> STOPPED_PROBE_FAILURE (NEVER treated as 0!)
    s_comp = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "miss_comp",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.1,
        watched_containers=watched,
        vram_probe_fn=lambda: (True, 1000.0, 5000.0, 1.0),
        ps_probe_fn=lambda _u: (True, [], None),
        ram_probe_fn=lambda: 5.0,
        docker_counter_fn=_healthy_containers,
        competing_jobs_fn=lambda: None,
    )
    s_comp.start_background()
    chk_c = check_supervisor_heartbeat(tmp_path / "miss_comp" / "supervisor_heartbeat.json")
    assert chk_c.healthy is False
    assert "COMPETING_JOBS_PROBE_MISSING_FAIL_CLOSED" in chk_c.reason
    s_comp.stop_background()

    # 4. Missing watched container -> STOPPED_PROBE_FAILURE
    s_cont = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "miss_cont",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.1,
        watched_containers=watched,
        vram_probe_fn=lambda: (True, 1000.0, 5000.0, 1.0),
        ps_probe_fn=lambda _u: (True, [], None),
        ram_probe_fn=lambda: 5.0,
        docker_counter_fn=lambda _names: {"QBankCTU-ollama": _healthy_containers(["QBankCTU-ollama"])["QBankCTU-ollama"]},
        competing_jobs_fn=lambda: 0,
    )
    s_cont.start_background()
    chk_ct = check_supervisor_heartbeat(tmp_path / "miss_cont" / "supervisor_heartbeat.json")
    assert chk_ct.healthy is False
    assert "WATCHED_CONTAINER_STATUS_MISSING" in chk_ct.reason
    s_cont.stop_background()


def test_supervisor_detects_cgroup_oom_and_oom_kill_deltas(tmp_path: Path) -> None:
    watched = ["QBankCTU-ollama"]
    calls = {"n": 0}

    def _cgroup_spike_probe(names: list[str]) -> dict[str, dict[str, Any]]:
        calls["n"] += 1
        # Call 1 = baseline (0, 0), Call 2 = sample 1 (0, 0), Call 3+ = cgroup oom/oom_kill jumps to 1
        # even though Docker RestartCount=0 and OOMKilled=False!
        if calls["n"] <= 2:
            return _healthy_containers(names, cg_oom=0, cg_kill=0)
        return _healthy_containers(names, cg_oom=1, cg_kill=1)

    sup = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "sup_cgroup_oom",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.1,
        watched_containers=watched,
        container_check_every_n=1,
        vram_probe_fn=lambda: (True, 2200.0, 3900.0, 20.0),
        ps_probe_fn=lambda _u: (True, ["qwen3.5:4b"], None),
        ram_probe_fn=lambda: 4.2,
        docker_counter_fn=_cgroup_spike_probe,
        competing_jobs_fn=lambda: 0,
    )
    sup.start_background()
    time.sleep(0.35)
    summary = sup.stop_background()
    hb = json.loads((tmp_path / "sup_cgroup_oom" / "supervisor_heartbeat.json").read_text(encoding="utf-8"))
    assert hb["status"] == "STOPPED_STOP_RULE"
    assert hb["stop_rule_triggered"] is True
    assert "UNEXPECTED_OOM_OR_CGROUP_OR_RESTART_DELTA" in (hb["stop_reason"] or "")
    assert summary["passed"] is False
    assert summary["cgroup_oom_delta_total"] >= 1
    assert summary["cgroup_oom_kill_delta_total"] >= 1
    assert summary["gates"]["zero_oom_or_cgroup_or_restart_delta"] is False


def test_safe_unload_requires_strict_empty_ps_not_just_requested_model_absent() -> None:
    state = _MockOllamaState()
    # Requested model qwen3.5:4b is NOT loaded, BUT another model gemma3:4b stays sticky!
    state.running_models = [{"name": "gemma3:4b", "model": "gemma3:4b"}]
    state.sticky_models = {"gemma3:4b"}
    srv, base_url = _start_mock_ollama_server(state)
    try:
        res_non_empty = verify_safe_gpu_quiescence_and_unload(
            "qwen3.5:4b", base_url=base_url, max_wait_sec=0.8, poll_interval_sec=0.15
        )
        assert res_non_empty["verified"] is False
        assert res_non_empty["strict_empty_ps_verified"] is False
        assert "NON_EMPTY_GPU_MODEL_LIST" in (res_non_empty["error"] or "")
        assert res_non_empty["observed_running_models"] == ["gemma3:4b"]

        # Once gemma3:4b is allowed to unload, verifier unloads it too and achieves strict empty []!
        state.sticky_models.clear()
        res_empty = verify_safe_gpu_quiescence_and_unload(
            "qwen3.5:4b", base_url=base_url, max_wait_sec=2.0, poll_interval_sec=0.15
        )
        assert res_empty["verified"] is True
        assert res_empty["strict_empty_ps_verified"] is True
        assert res_empty["observed_running_models"] == []

        # Malformed /api/ps -> fails closed!
        state.malformed_ps = True
        res_mal = verify_safe_gpu_quiescence_and_unload(
            "qwen3.5:4b", base_url=base_url, max_wait_sec=0.6, poll_interval_sec=0.15
        )
        assert res_mal["verified"] is False
        assert "MALFORMED_MODEL_ENTRY" in (res_mal["error"] or "")
    finally:
        srv.shutdown()
        srv.server_close()


def test_telemetry_evaluator_binds_coverage_gap_and_runtime_to_benchmark_window(tmp_path: Path) -> None:
    sup = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "sup_bound",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.15,
        watched_containers=["QBankCTU-ollama"],
        vram_probe_fn=lambda: (True, 2200.0, 3944.0, 12.0),
        ps_probe_fn=lambda _u: (True, ["qwen3.5:4b"], None),
        ram_probe_fn=lambda: 4.5,
        docker_counter_fn=_healthy_containers,
        competing_jobs_fn=lambda: 0,
    )
    t_start = time.time()
    sup.start_background()
    time.sleep(0.75)
    t_end = time.time()
    sup.stop_background()
    csv_path = tmp_path / "sup_bound" / "supervisor_telemetry.csv"

    # A. Bound cleanly to actual [t_start, t_end] & active inference interval -> PASS!
    res_ok = evaluate_telemetry_csv(
        csv_path,
        target_interval_sec=0.15,
        benchmark_start_epoch=t_start,
        benchmark_end_epoch=t_end,
        active_inference_intervals=[(t_start + 0.1, t_end - 0.1)],
    )
    assert res_ok["passed"] is True
    assert res_ok["gates"]["coverage_ge_95pct"] is True
    assert res_ok["gates"]["max_gap_le_5s"] is True
    assert res_ok["gates"]["active_inference_coverage_ok"] is True

    # B. Leading gap > 5s (benchmark started 8s BEFORE supervisor began sampling) -> FAIL!
    res_lead_gap = evaluate_telemetry_csv(
        csv_path,
        target_interval_sec=0.15,
        benchmark_start_epoch=t_start - 8.0,
        benchmark_end_epoch=t_end,
    )
    assert res_lead_gap["passed"] is False
    assert res_lead_gap["gates"]["max_gap_le_5s"] is False
    assert res_lead_gap["gates"]["coverage_ge_95pct"] is False

    # C. Runtime budget > 2400s -> FAIL!
    res_budget = evaluate_telemetry_csv(
        csv_path,
        target_interval_sec=0.15,
        runtime_budget_sec=0.2,
        benchmark_start_epoch=t_start,
        benchmark_end_epoch=t_end,
    )
    assert res_budget["passed"] is False
    assert res_budget["gates"]["within_runtime_budget_2400s"] is False


def test_supervisor_loss_during_active_mock_http_request_aborts_and_verifies_unload(tmp_path: Path) -> None:
    state = _MockOllamaState()
    state.chat_delay_sec = 8.0
    srv, base_url = _start_mock_ollama_server(state)
    try:
        hb_path = tmp_path / "heartbeat.json"
        _write_heartbeat(hb_path, status="ACTIVE", age_offset_sec=0.0)

        doc = _make_sample_canonical_doc()
        cset = build_parent_child_chunks(doc)
        ret = HybridRAGRetriever(embedding_provider=_TinyEmbedder(), reranker=_TinyReranker(), rrf_k=60)
        ret.index_chunk_set(cset, subject_id="subj-mock", parse_status="READY", is_revoked=False, canonical_doc=doc)
        q_spec = {
            "query_id": "Q_SLOW_01",
            "split": "holdout",
            "query": "Do phuc tap tim kiem trung binh cua cay BST la bao nhieu?",
            "answerability": "ANSWERABLE",
            "required_source_span_ids": [doc.source_spans[0].span_id],
            "claims": [],
        }
        staged = stage_cpu_retrieval_7_branches(
            queries=[q_spec],
            retriever=ret,
            ver_ids=[doc.document_version_id],
            subject_id="subj-mock",
            branches=("hierarchical_hybrid_corrective_full",),
        )
        ledger = G03PreDispatchCallLedger(tmp_path / "ledger", run_id="run_sup_loss", max_logical_invocations=280, max_physical_chat_calls=280)
        watchdog = ActiveRequestWatchdog(
            heartbeat_path=hb_path,
            ollama_base_url=base_url,
            model_name="qwen3.5:4b",
            max_stale_sec=1.0,
            poll_interval_sec=0.1,
            unload_deadline_sec=5.0,
        )

        def _kill_supervisor_mid_request() -> None:
            assert state.chat_started_event.wait(timeout=3.0)
            _write_heartbeat(hb_path, status="ACTIVE", age_offset_sec=10.0)

        killer = threading.Thread(target=_kill_supervisor_mid_request, daemon=True)
        killer.start()

        t0 = time.monotonic()
        with pytest.raises(SupervisorLostError):
            execute_bounded_gpu_stage(
                staged=staged,
                run_id="run_sup_loss",
                ollama_url=base_url,
                model_name="qwen3.5:4b",
                model_digest="d8b0",
                ledger=ledger,
                watchdog=watchdog,
                canonical_spans_by_version={ver: dict(m) for ver, m in ret.get_canonical_spans().items()},
                subject_id="subj-mock",
                allowed_document_version_ids={doc.document_version_id},
            )
        elapsed = time.monotonic() - t0
        state.release_slow_chat_event.set()
        killer.join(timeout=2.0)

        assert elapsed < 3.5
        assert watchdog.aborted is True
        assert "SUPERVISOR_HEARTBEAT_STALE" in (watchdog.abort_reason or "")
        assert state.unload_calls >= 1
        assert state.ps_calls >= 1
        assert state.running_models == []
        assert watchdog.unload_verification is not None
        assert watchdog.unload_verification["verified"] is True
        assert watchdog.unload_verification["strict_empty_ps_verified"] is True

        summary = ledger.summary()
        assert summary["cumulative_physical_calls"] == 1
        assert summary["aborted_dispatch_count"] == 1
        assert summary["completed_logical_invocations"] == 0

        calls_before = state.chat_calls
        watchdog2 = ActiveRequestWatchdog(heartbeat_path=hb_path, ollama_base_url=base_url, model_name="qwen3.5:4b", max_stale_sec=1.0)
        with pytest.raises(SupervisorLostError):
            execute_bounded_gpu_stage(
                staged=staged,
                run_id="run_sup_loss_2",
                ollama_url=base_url,
                model_name="qwen3.5:4b",
                model_digest="d8b0",
                ledger=ledger,
                watchdog=watchdog2,
                canonical_spans_by_version={ver: dict(m) for ver, m in ret.get_canonical_spans().items()},
            )
        assert state.chat_calls == calls_before
    finally:
        state.release_slow_chat_event.set()
        srv.shutdown()
        srv.server_close()


def test_single_entry_orchestrator_clean_crash_supervisor_kill_and_unload_failure(tmp_path: Path) -> None:
    """Real independent OS subprocess test of `g03_final_orchestrator.py` (0 LLM / 0 GPU)."""
    state = _MockOllamaState()
    srv, base_url = _start_mock_ollama_server(state)
    bench_dir = str(Path(__file__).resolve().parents[2] / "scripts" / "benchmarks")
    if not Path(bench_dir).exists():
        bench_dir = "/benchmarks"

    # Tiny mock independent supervisor subprocess using REAL ResourceTelemetrySupervisor!
    sup_script = tmp_path / "mock_sup_proc.py"
    sup_script.write_text(
        f"import sys, time, signal, threading\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {bench_dir!r})\n"
        f"from g03_final_resource_supervisor import ResourceTelemetrySupervisor\n"
        f"out_dir = Path(sys.argv[1]); url = sys.argv[2]; exit_after = float(sys.argv[3])\n"
        f"stop = threading.Event()\n"
        f"signal.signal(signal.SIGTERM, lambda *_: stop.set())\n"
        f"def _c(names): return {{c: {{'status':'running','restart_count':0,'oom_killed':False,'cgroup_oom':0,'cgroup_oom_kill':0}} for c in names}}\n"
        f"sup = ResourceTelemetrySupervisor(out_dir=out_dir, ollama_base_url=url, interval_sec=0.15, watched_containers=['QBankCTU-ollama'], "
        f"vram_probe_fn=lambda: (True, 1500.0, 4500.0, 5.0), ram_probe_fn=lambda: 5.0, docker_counter_fn=_c, competing_jobs_fn=lambda: 0)\n"
        f"sup.start_background()\n"
        f"t0 = time.monotonic()\n"
        f"while not stop.is_set():\n"
        f"    if exit_after > 0 and (time.monotonic() - t0) >= exit_after:\n"
        f"        import os; os._exit(9)\n"
        f"    time.sleep(0.05)\n"
        f"sup.stop_background()\n",
        encoding="utf-8",
    )

    # Tiny mock independent runner subprocess
    run_script = tmp_path / "mock_run_proc.py"
    run_script.write_text(
        f"import sys, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {bench_dir!r})\n"
        f"from g03_final_call_ledger import G03PreDispatchCallLedger\n"
        f"out_dir = Path(sys.argv[1]); mode = sys.argv[2]\n"
        f"led = G03PreDispatchCallLedger(out_dir / 'ledger', run_id='orch1')\n"
        f"led.record_pre_dispatch(request_id='r1', query_id='Q1', branch='dense_only', model_name='qwen3.5:4b', model_digest='d')\n"
        f"time.sleep(0.5)\n"
        f"if mode == 'crash':\n"
        f"    raise SystemExit(7)\n"
        f"if mode == 'hang':\n"
        f"    time.sleep(15.0)\n"
        f"led.record_post_dispatch(request_id='r1', status='COMPLETED', http_status=200, elapsed_sec=0.5, raw_response_text='{{}}')\n",
        encoding="utf-8",
    )

    try:
        # 1. Clean orchestrated run -> PASS + strict empty GPU unload + bound telemetry PASS!
        state.running_models = [{"name": "qwen3.5:4b"}]
        out1 = tmp_path / "orch_clean"
        res1 = run_orchestrated_final_acceptance(
            supervisor_cmd=[sys.executable, str(sup_script), str(out1 / "supervisor"), base_url, "0"],
            runner_cmd=[sys.executable, str(run_script), str(out1), "ok"],
            out_dir=out1,
            supervisor_dir=out1 / "supervisor",
            ollama_url=base_url,
            supervisor_interval_sec=0.15,
            unload_deadline_sec=3.0,
        )
        assert res1["passed"] is True
        assert res1["safe_unload_verified"] is True
        assert res1["telemetry_gate_evaluation"]["passed"] is True
        assert res1["active_inference_intervals_count"] == 1
        assert state.running_models == []

        # 2. Runner crashes mid-run -> orchestrator performs strict empty GPU unload cleanup & fails closed!
        state.running_models = [{"name": "qwen3.5:4b"}]
        out2 = tmp_path / "orch_crash"
        res2 = run_orchestrated_final_acceptance(
            supervisor_cmd=[sys.executable, str(sup_script), str(out2 / "supervisor"), base_url, "0"],
            runner_cmd=[sys.executable, str(run_script), str(out2), "crash"],
            out_dir=out2,
            supervisor_dir=out2 / "supervisor",
            ollama_url=base_url,
            supervisor_interval_sec=0.15,
            unload_deadline_sec=3.0,
        )
        assert res2["passed"] is False
        assert res2["abort_reason"] == "RUNNER_EXITED_NONZERO:rc=7"
        assert res2["safe_unload_verified"] is True
        assert state.running_models == []

        # 3. Independent supervisor dies abruptly mid-run -> orchestrator kills hanging runner + unloads GPU!
        state.running_models = [{"name": "qwen3.5:4b"}]
        out3 = tmp_path / "orch_sup_die"
        t0 = time.monotonic()
        res3 = run_orchestrated_final_acceptance(
            supervisor_cmd=[sys.executable, str(sup_script), str(out3 / "supervisor"), base_url, "0.6"],
            runner_cmd=[sys.executable, str(run_script), str(out3), "hang"],
            out_dir=out3,
            supervisor_dir=out3 / "supervisor",
            ollama_url=base_url,
            supervisor_interval_sec=0.15,
            unload_deadline_sec=3.0,
        )
        assert (time.monotonic() - t0) < 6.0
        assert res3["passed"] is False
        assert "SUPERVISOR" in (res3["abort_reason"] or "")
        assert res3["safe_unload_verified"] is True
        assert state.running_models == []

        # 4. Unverifiable GPU unload -> orchestrator fails closed with SAFE_UNLOAD_UNVERIFIED_FAIL_CLOSED!
        state.running_models = [{"name": "qwen3.5:4b"}]
        state.keep_resident_on_unload = True
        out4 = tmp_path / "orch_unload_fail"
        res4 = run_orchestrated_final_acceptance(
            supervisor_cmd=[sys.executable, str(sup_script), str(out4 / "supervisor"), base_url, "0"],
            runner_cmd=[sys.executable, str(run_script), str(out4), "ok"],
            out_dir=out4,
            supervisor_dir=out4 / "supervisor",
            ollama_url=base_url,
            supervisor_interval_sec=0.15,
            unload_deadline_sec=0.7,
        )
        assert res4["passed"] is False
        assert res4["safe_unload_verified"] is False
        assert res4["abort_reason"] == "SAFE_UNLOAD_UNVERIFIED_FAIL_CLOSED"
    finally:
        state.keep_resident_on_unload = False
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------
# Hardened 7-Branch Runner E2E with Mock HTTP + Resume Zero-Re-Call Proof
# ---------------------------------------------------------------------------

def test_7_branch_runner_mock_e2e_selective_minimal_parent_and_resume_skip(tmp_path: Path) -> None:
    state = _MockOllamaState()
    srv, base_url = _start_mock_ollama_server(state)
    try:
        hb_path = tmp_path / "hb.json"
        _write_heartbeat(hb_path, status="ACTIVE", age_offset_sec=0.0)

        doc = _make_sample_canonical_doc()
        cset = build_parent_child_chunks(doc)
        ret = HybridRAGRetriever(embedding_provider=_TinyEmbedder(), reranker=_TinyReranker(), rrf_k=60)
        ret.index_chunk_set(cset, subject_id="subj-e2e", parse_status="READY", is_revoked=False, canonical_doc=doc)
        q_spec = {
            "query_id": "Q_E2E_01",
            "split": "holdout",
            "query": "Do phuc tap tim kiem trung binh cua cay BST la bao nhieu?",
            "answerability": "ANSWERABLE",
            "required_source_span_ids": [doc.source_spans[0].span_id],
            "claims": [],
        }
        staged = stage_cpu_retrieval_7_branches(
            queries=[q_spec],
            retriever=ret,
            ver_ids=[doc.document_version_id],
            subject_id="subj-e2e",
            branches=BRANCHES,
        )
        assert len(staged) == 7
        full_item = next(x for x in staged if x["branch"] == "hierarchical_hybrid_corrective_full")
        assert full_item["resolved_context_policy"] == "SELECTIVE_MINIMAL_PARENT"
        assert full_item["corrective_rounds"] <= FROZEN_CONFIG["max_retrieval_rounds"]

        ledger = G03PreDispatchCallLedger(tmp_path / "ledger_e2e", run_id="run_e2e", max_logical_invocations=280, max_physical_chat_calls=280)
        watchdog = ActiveRequestWatchdog(heartbeat_path=hb_path, ollama_base_url=base_url, model_name="qwen3.5:4b", max_stale_sec=5.0)
        canon_spans = {ver: dict(m) for ver, m in ret.get_canonical_spans().items()}

        rows, unload_events = execute_bounded_gpu_stage(
            staged=staged,
            run_id="run_e2e",
            ollama_url=base_url,
            model_name="qwen3.5:4b",
            model_digest="d8b0",
            ledger=ledger,
            watchdog=watchdog,
            canonical_spans_by_version=canon_spans,
            subject_id="subj-e2e",
            allowed_document_version_ids={doc.document_version_id},
            gpu_group_size=10,
        )
        assert len(rows) == 7
        assert len(unload_events) >= 1
        assert all(u["verified"] is True and u["strict_empty_ps_verified"] is True for u in unload_events)
        full_row = next(r for r in rows if r["branch"] == "hierarchical_hybrid_corrective_full")
        assert full_row["resolved_context_policy"] == "SELECTIVE_MINIMAL_PARENT"
        assert full_row["source_backed_adjudication"] is None
        assert "automated_scoring" in full_row
        assert "evidence_admission_accounting" in full_row

        # Resume against the SAME ledger: MUST make ZERO new HTTP calls!
        calls_after_first = state.chat_calls
        reloaded_ledger = G03PreDispatchCallLedger(tmp_path / "ledger_e2e", run_id="run_e2e", max_logical_invocations=280, max_physical_chat_calls=280)
        watchdog2 = ActiveRequestWatchdog(heartbeat_path=hb_path, ollama_base_url=base_url, model_name="qwen3.5:4b", max_stale_sec=5.0)
        rows_resumed, _ = execute_bounded_gpu_stage(
            staged=staged,
            run_id="run_e2e",
            ollama_url=base_url,
            model_name="qwen3.5:4b",
            model_digest="d8b0",
            ledger=reloaded_ledger,
            watchdog=watchdog2,
            canonical_spans_by_version=canon_spans,
            subject_id="subj-e2e",
            allowed_document_version_ids={doc.document_version_id},
            gpu_group_size=10,
        )
        assert len(rows_resumed) == 7
        assert state.chat_calls == calls_after_first
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------
# P0-01 Live PG17 Integration Test Using ACTUAL Frozen hybrid_v3.py Output Contracts
# ---------------------------------------------------------------------------

def _pg17_available() -> bool:
    return bool(
        os.environ.get("POSTGRES_DSN", "").startswith("postgresql")
        or os.environ.get("DATABASE_URL", "").startswith("postgresql")
    )


@pytest.mark.skipif(not _pg17_available(), reason="Live PostgreSQL 17 POSTGRES_DSN not configured on host; runs inside Docker PG17")
def test_live_pg17_actual_frozen_contract_single_span_multi_span_parent_and_negatives() -> None:
    """Mandatory P0-01 end-to-end integration test against LIVE PG17 using REAL frozen hybrid_v3.py outputs!

    Pipeline tested with ZERO legacy synthetic fixtures:
      CanonicalDocument -> build_parent_child_chunks -> HybridRAGRetriever (SELECTIVE_MINIMAL_PARENT)
      -> run_grounded_answer_probe (mock LLM selecting real single-span, multi-span, and parent-scope snippet IDs)
      -> actual issued_snippets (BackendVerbatimSnippet) & verified_quote_resolutions
      -> verify_benchmark_evidence_against_pg17 (LIVE PG17!)
    """
    from g03_final_pg17_verifier import (
        ensure_pg17_benchmark_scope,
        materialize_canonical_doc_in_pg17,
        run_10_live_pg17_security_probes,
        verify_benchmark_evidence_against_pg17,
    )
    from sqlalchemy import delete
    from v3_platform.db import unit_of_work
    from v3_platform.models import (
        V3Chunk,
        V3Document,
        V3DocumentVersion,
        V3SourceSpan,
        V3Subject,
        V3SubjectMembership,
        V3User,
    )

    ns = "g03p001live"
    subj_id = f"{ns}-subj"
    user_id = f"{ns}-user"
    doc = _make_sample_canonical_doc(doc_id=f"{ns}-doc-1", ver_id=f"{ns}-ver-1")
    cset = build_parent_child_chunks(doc, child_target_tokens=110, child_max_tokens=160, parent_max_tokens=1200)
    fsha = compute_nfc_sha256("mock-real-contract-pdf-bytes")

    # 1. Run REAL HybridRAGRetriever with SELECTIVE_MINIMAL_PARENT (and parent_window_tokens forcing truncation!)
    ret = HybridRAGRetriever(
        embedding_provider=_TinyEmbedder(),
        reranker=_TinyReranker(),
        rrf_k=60,
        parent_window_tokens=180,  # Forces real parent context truncation under SELECTIVE_MINIMAL_PARENT!
    )
    ret.index_chunk_set(cset, subject_id=subj_id, parse_status="READY", is_revoked=False, canonical_doc=doc)
    scope = RetrievalScope(allowed_document_version_ids=[doc.document_version_id], subject_id=subj_id)
    r_res = ret.retrieve(
        "Cay nhi phan tim kiem BST do phuc tap tim kiem trung binh O(log n) va Inorder",
        scope=scope,
        mode="hybrid_rerank",
        top_k=5,
        candidate_k=12,
        context_budget_tokens=1600,
        selective_parent_expansion=True,
        selective_expand_max_tokens=420,
        context_policy="SELECTIVE_MINIMAL_PARENT",
    )
    assert len(r_res.evidences) >= 1
    assert any(ev.parent_expanded and ev.parent_context_text for ev in r_res.evidences)
    canon_spans = {ver: dict(m) for ver, m in ret.get_canonical_spans().items()}

    # 2. Run REAL run_grounded_answer_probe with mock LLM selecting ACTUAL backend-issued snippet IDs!
    captured_snippet_ids: list[str] = []

    def _mock_llm_select_all_snippet_types(
        *,
        model_name: str,
        base_url: str,
        temperature: float,
        num_ctx: int,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        # Extract real backend-issued snippet IDs from user_prompt (format: {"id": "E1_S1", "text": ...})
        found_ids = re.findall(r'"id"\s*:\s*"(E\d+_S\d+)"', user_prompt)
        selected = list(dict.fromkeys(found_ids))[:3]
        captured_snippet_ids.extend(selected)
        return (
            {
                "decision": "ANSWER",
                "answer": "BST co do phuc tap tim kiem trung binh O(log n) va duyet Inorder cho day tang dan.",
                "supporting_snippet_ids": selected,
                "insufficiency_reason": None,
            },
            {"wall_ms": 1.0, "attempts": 1},
        )

    probe = run_grounded_answer_probe(
        query="Cay nhi phan tim kiem BST co do phuc tap tim kiem trung binh bao nhieu va duyet Inorder cho ket qua gi?",
        evidences=r_res.evidences,
        model_name="qwen3.5:4b",
        base_url="http://mock-unused",
        allow_unaided_direct=False,
        llm_call_fn=_mock_llm_select_all_snippet_types,
        subject_id=subj_id,
        allowed_document_version_ids={doc.document_version_id},
        canonical_spans_by_version=canon_spans,
    )

    assert probe.accepted_as_answer is True
    assert len(probe.issued_snippets) >= 2
    assert len(probe.verified_quote_resolutions) >= 1

    # Verify our real pipeline actually produced single-span, multi-span, AND parent-scope snippets!
    single_span_snips = [s for s in probe.issued_snippets if len(s.get("source_span_ids") or []) == 1]
    multi_span_snips = [s for s in probe.issued_snippets if len(s.get("source_span_ids") or []) >= 2]
    parent_scope_snips = [s for s in probe.issued_snippets if s.get("resolution_scope") == "parent"]
    assert len(single_span_snips) >= 1, f"Expected >=1 single-span snippet, got {probe.issued_snippets}"
    assert len(multi_span_snips) >= 1, f"Expected >=1 multi-span snippet, got {probe.issued_snippets}"
    assert len(parent_scope_snips) >= 1, f"Expected >=1 parent-scope snippet, got {probe.issued_snippets}"

    # Also ensure at least one multi-span snippet was selected in verified_quote_resolutions!
    if not any(len(q.get("verified_span_ids") or []) >= 2 for q in probe.verified_quote_resolutions):
        # Run a second probe selecting the exact multi-span snippet_id explicitly
        ms_id = multi_span_snips[0]["snippet_id"]
        ss_id = single_span_snips[0]["snippet_id"]
        probe = run_grounded_answer_probe(
            query="Cay nhi phan tim kiem BST co do phuc tap tim kiem trung binh bao nhieu va duyet Inorder cho ket qua gi?",
            evidences=r_res.evidences,
            model_name="qwen3.5:4b",
            base_url="http://mock-unused",
            allow_unaided_direct=False,
            llm_call_fn=lambda **_: (
                {
                    "decision": "ANSWER",
                    "answer": "BST co do phuc tap trung binh O(log n) va duyet Inorder cho day tang dan.",
                    "supporting_snippet_ids": [ms_id, ss_id],
                    "insufficiency_reason": None,
                },
                {"wall_ms": 1.0, "attempts": 1},
            ),
            subject_id=subj_id,
            allowed_document_version_ids={doc.document_version_id},
            canonical_spans_by_version=canon_spans,
        )

    assert any(len(q.get("verified_span_ids") or []) >= 2 for q in probe.verified_quote_resolutions)
    # Confirm multi-span quote is genuinely NOT contained inside any single canonical span alone!
    ms_snip = multi_span_snips[0]
    span_text_by_id = {sp.span_id: sp.exact_text for sp in doc.source_spans}
    assert all(ms_snip["exact_source_quote"] not in span_text_by_id[sid] for sid in ms_snip["source_span_ids"])

    ev_bundle = []
    for ev in r_res.evidences:
        d = ev.model_dump()
        d["document_id"] = doc.document_id
        ev_bundle.append(d)

    actual_row = {
        "query_id": "Q_REAL_CONTRACT_01",
        "branch": "hierarchical_hybrid_corrective_full",
        "evidence_bundle": ev_bundle,
        "issued_snippets": probe.issued_snippets,
        "verified_quote_resolutions": probe.verified_quote_resolutions,
    }

    with unit_of_work() as db:
        ensure_pg17_benchmark_scope(
            db, subject_id=subj_id, subject_code="G03P001", owner_user_id=user_id, owner_email="g03p001@ctu.local"
        )
        materialize_canonical_doc_in_pg17(
            db,
            subject_id=subj_id,
            owner_user_id=user_id,
            file_name="mock_ctdl.pdf",
            file_sha256=fsha,
            byte_size=2048,
            canonical_doc=doc,
            chunk_set=cset,
        )
        db.flush()

        # POSITIVE: Real frozen output (single-span + multi-span + parent-expanded/truncated) MUST PASS 100%!
        res_ok = verify_benchmark_evidence_against_pg17(
            db,
            rows=[actual_row],
            subject_id=subj_id,
            actor_user_id=user_id,
            expected_doc_sha256_by_version={doc.document_version_id: fsha},
        )
        assert res_ok["combined_full_denominator"]["gate_8_passed"] is True, json.dumps(res_ok, indent=2)
        assert res_ok["combined_full_denominator"]["exactness_rate"] == 1.0
        assert res_ok["unresolved_records_dropped"] == 0
        assert res_ok["issued_snippets"]["multi_span_verified"] >= 1
        assert res_ok["issued_snippets"]["parent_scope_verified"] >= 1
        assert res_ok["verified_quote_resolutions"]["multi_span_verified"] >= 1

        # NEGATIVE 1: Obsolete EXACT_SINGLE_SPAN status MUST FAIL!
        neg1 = json.loads(json.dumps(actual_row))
        neg1["issued_snippets"][0]["span_mapping_status"] = "EXACT_SINGLE_SPAN"
        r1 = verify_benchmark_evidence_against_pg17(db, rows=[neg1], subject_id=subj_id, actor_user_id=user_id)
        assert r1["combined_full_denominator"]["gate_8_passed"] is False
        assert any("NOT_EXACT_CANONICAL_OFFSET" in e for e in r1["issued_snippets"]["sample_failures"][0]["errors"])

        # NEGATIVE 2: Invalid evidence-relative start_offset/end_offset MUST FAIL!
        neg2 = json.loads(json.dumps(actual_row))
        neg2["issued_snippets"][0]["start_offset"] = neg2["issued_snippets"][0]["start_offset"] + 3
        r2 = verify_benchmark_evidence_against_pg17(db, rows=[neg2], subject_id=subj_id, actor_user_id=user_id)
        assert r2["combined_full_denominator"]["gate_8_passed"] is False
        assert any("EVIDENCE_SLICE_MISMATCH" in e or "OOB" in e for e in r2["issued_snippets"]["sample_failures"][0]["errors"])

        # NEGATIVE 3: Invalid canonical-span-relative offset inside span_offset_bindings MUST FAIL!
        neg3 = json.loads(json.dumps(actual_row))
        neg3["issued_snippets"][0]["span_offset_bindings"][0]["canonical_span_offset_start"] += 2
        r3 = verify_benchmark_evidence_against_pg17(db, rows=[neg3], subject_id=subj_id, actor_user_id=user_id)
        assert r3["combined_full_denominator"]["gate_8_passed"] is False
        assert any("CANONICAL_SUBSTRING_MISMATCH" in e or "CANONICAL_OFFSETS_OOB" in e for e in r3["issued_snippets"]["sample_failures"][0]["errors"])

        # NEGATIVE 4: Wrong source (tampered document_version_id) MUST FAIL!
        neg4 = json.loads(json.dumps(actual_row))
        neg4["issued_snippets"][0]["document_version_id"] = "wrong-version-id"
        r4 = verify_benchmark_evidence_against_pg17(db, rows=[neg4], subject_id=subj_id, actor_user_id=user_id)
        assert r4["combined_full_denominator"]["gate_8_passed"] is False
        assert any("VERSION_MISMATCH" in e for e in r4["issued_snippets"]["sample_failures"][0]["errors"])

        # NEGATIVE 5: Tampered multi-span binding (drop second binding leaving uncovered non-whitespace chars) MUST FAIL!
        neg5 = json.loads(json.dumps(actual_row))
        ms_idx = next(i for i, s in enumerate(neg5["issued_snippets"]) if len(s["span_offset_bindings"]) >= 2)
        neg5["issued_snippets"][ms_idx]["span_offset_bindings"] = neg5["issued_snippets"][ms_idx]["span_offset_bindings"][:1]
        r5 = verify_benchmark_evidence_against_pg17(db, rows=[neg5], subject_id=subj_id, actor_user_id=user_id)
        assert r5["combined_full_denominator"]["gate_8_passed"] is False
        assert any("INCOMPLETE_BINDING_COVERAGE" in e for e in r5["issued_snippets"]["sample_failures"][0]["errors"])

        # NEGATIVE 6: Unresolved snippet MUST stay in full denominator & FAIL!
        neg6 = json.loads(json.dumps(actual_row))
        neg6["issued_snippets"].append(
            {
                "snippet_id": "S999",
                "evidence_handle": ev_bundle[0]["handle"],
                "document_version_id": doc.document_version_id,
                "span_mapping_status": "UNRESOLVED_SPAN_MAPPING",
                "source_span_ids": [],
                "exact_source_quote": "fabricated",
            }
        )
        r6 = verify_benchmark_evidence_against_pg17(db, rows=[neg6], subject_id=subj_id, actor_user_id=user_id)
        assert r6["issued_snippets"]["total"] == len(actual_row["issued_snippets"]) + 1
        assert r6["unresolved_records_dropped"] == 0
        assert r6["combined_full_denominator"]["gate_8_passed"] is False

        # NEGATIVE 7: Tampered PG17 V3SourceSpan.content_hash on a referenced span MUST FAIL!
        referenced_sp_id = actual_row["issued_snippets"][0]["source_span_ids"][0]
        first_sp = db.get(V3SourceSpan, referenced_sp_id)
        assert first_sp is not None
        orig_hash = first_sp.content_hash
        first_sp.content_hash = "0" * 64
        db.flush()
        r7 = verify_benchmark_evidence_against_pg17(db, rows=[actual_row], subject_id=subj_id, actor_user_id=user_id)
        assert r7["combined_full_denominator"]["gate_8_passed"] is False
        assert any("SHA256_TAMPERED" in e for e in r7["issued_snippets"]["sample_failures"][0]["errors"])
        first_sp.content_hash = orig_hash
        db.flush()

        # Clean up provenance test rows
        db.execute(delete(V3Chunk).where(V3Chunk.subject_id == subj_id))
        db.execute(delete(V3SourceSpan).where(V3SourceSpan.subject_id == subj_id))
        db.execute(delete(V3DocumentVersion).where(V3DocumentVersion.subject_id == subj_id))
        db.execute(delete(V3Document).where(V3Document.subject_id == subj_id))
        db.execute(delete(V3SubjectMembership).where(V3SubjectMembership.subject_id == subj_id))
        db.execute(delete(V3Subject).where(V3Subject.id == subj_id))
        db.execute(delete(V3User).where(V3User.id == user_id))
        db.commit()

    # Run all 10 live PG17 security probes!
    with unit_of_work() as db_sec:
        sec_res = run_10_live_pg17_security_probes(db_sec, namespace="g03secp1")
        assert sec_res["total_probes"] == 10
        assert sec_res["passed_probes"] == 10
        assert sec_res["total_leaks"] == 0
        assert sec_res["gate_7_passed"] is True


@pytest.mark.skipif(not _pg17_available(), reason="Live PostgreSQL 17 POSTGRES_DSN not configured on host; runs inside Docker PG17")
def test_live_pg17_competing_running_jobs_probe_and_gpu_admission_lock(tmp_path: Path) -> None:
    """Targeted regression proving real RUNNING worker job types (QUESTION_GENERATE/EVALUATE/REFINE) are detected
    and that holding v3_gpu_leases blocks any worker GPU admission during the benchmark."""
    from sqlalchemy import select, text
    from v3_platform.db import unit_of_work
    from v3_platform.models import V3Job, V3User
    from v3_platform.queue_service import acquire_gpu_lease, release_gpu_lease

    assert COMPETING_RUNNING_JOBS_SQL == "SELECT COUNT(*) FROM v3_jobs WHERE status = 'RUNNING';"

    # 1. Execute exact COMPETING_RUNNING_JOBS_SQL on live PG17 with 3 real RUNNING job types (rolled back!)
    with unit_of_work() as db:
        base_cnt = int(db.execute(text(COMPETING_RUNNING_JOBS_SQL)).scalar_one())
        actor = db.execute(select(V3User.id).limit(1)).scalar_one()
        for idx, jtype in enumerate(("QUESTION_GENERATE", "QUESTION_EVALUATE", "QUESTION_REFINE"), start=1):
            db.add(
                V3Job(
                    id=f"job_g03_probe_test_{idx}",
                    job_type=jtype,
                    subject_id=None,
                    requested_by_user_id=actor,
                    status="RUNNING",
                    payload_json={},
                    max_attempts=1,
                )
            )
        db.flush()
        after_cnt = int(db.execute(text(COMPETING_RUNNING_JOBS_SQL)).scalar_one())
        assert after_cnt == base_cnt + 3, f"Expected {base_cnt + 3} RUNNING jobs, got {after_cnt}"
        db.rollback()

    # 2. Supervisor immediately trips STOPPED_STOP_RULE when 3 competing RUNNING jobs are observed
    sup = ResourceTelemetrySupervisor(
        out_dir=tmp_path / "sup_comp_3",
        ollama_base_url="http://127.0.0.1:1",
        interval_sec=0.1,
        watched_containers=["QBankCTU-ollama"],
        vram_probe_fn=lambda: (True, 800.0, 5200.0, 1.0),
        ps_probe_fn=lambda _u: (True, [], None),
        ram_probe_fn=lambda: 5.0,
        docker_counter_fn=_healthy_containers,
        competing_jobs_fn=lambda: 3,
    )
    sup.start_background()
    hb = json.loads((tmp_path / "sup_comp_3" / "supervisor_heartbeat.json").read_text(encoding="utf-8"))
    assert hb["status"] == "STOPPED_STOP_RULE"
    assert hb["stop_rule_triggered"] is True
    assert "COMPETING_GPU_WORKER_JOBS:3" in (hb["stop_reason"] or "")
    sup.stop_background()

    # 3. Verify existing G01 PG17 v3_gpu_leases exclusive lock blocks worker GPU admission while held!
    with unit_of_work() as db:
        bench_tok = acquire_gpu_lease(db, worker_id="g03-bench-lock-test", model_name="BENCHMARK_EXCLUSIVE_LOCK", lease_seconds=60)
        assert bench_tok is not None
        worker_attempt = acquire_gpu_lease(db, worker_id="QBankCTU-worker-sim", model_name="qwen3.5:4b", lease_seconds=60)
        assert worker_attempt is None, "Worker MUST NOT acquire gpu:ollama:0 while benchmark holds exclusive lease!"
        assert release_gpu_lease(db, worker_id="g03-bench-lock-test", fencing_token=bench_tok) is True
        db.rollback()


@pytest.mark.skipif(not _pg17_available(), reason="Live PostgreSQL 17 POSTGRES_DSN not configured on host; runs inside Docker PG17")
def test_live_pg17_materialize_rejects_id_collisions_and_protects_user_documents() -> None:
    """Targeted regression proving materialize_canonical_doc_in_pg17 NEVER deletes/overwrites existing records
    and strictly rejects all ID collisions and non-benchmark subjects."""
    from g03_final_pg17_verifier import (
        BenchmarkIdCollisionError,
        cleanup_owned_benchmark_scope,
        ensure_pg17_benchmark_scope,
        materialize_canonical_doc_in_pg17,
    )
    from sqlalchemy import select
    from v3_platform.db import unit_of_work
    from v3_platform.models import V3Document

    ns = "g03coltest"
    subj_id = f"subj-{ns}"
    user_id = f"usr-{ns}"
    doc = _make_sample_canonical_doc(doc_id=f"doc-{ns}-1", ver_id=f"dver-{ns}-1")
    cset = build_parent_child_chunks(doc)
    fsha = compute_nfc_sha256("collision-test-pdf")

    with unit_of_work() as db:
        # 1. Non-benchmark subject MUST be rejected fail-closed!
        with pytest.raises(BenchmarkIdCollisionError):
            ensure_pg17_benchmark_scope(
                db, subject_id="subj-ct177", subject_code="CT177", owner_user_id="usr-real", owner_email="r@ctu.local"
            )

        ensure_pg17_benchmark_scope(
            db, subject_id=subj_id, subject_code="G03COL", owner_user_id=user_id, owner_email="g03col@ctu.local"
        )

        # 2. Collision with ANY existing real user document in PG17 MUST be rejected without overwriting!
        real_doc = db.execute(select(V3Document).limit(1)).scalar_one_or_none()
        if real_doc is not None:
            orig_title = real_doc.title
            orig_subj = real_doc.subject_id
            colliding_doc = _make_sample_canonical_doc(doc_id=real_doc.id, ver_id=f"dver-{ns}-collide")
            colliding_cset = build_parent_child_chunks(colliding_doc)
            with pytest.raises(BenchmarkIdCollisionError, match="V3Document ID collision"):
                materialize_canonical_doc_in_pg17(
                    db,
                    subject_id=subj_id,
                    owner_user_id=user_id,
                    file_name="evil_overwrite.pdf",
                    file_sha256=fsha,
                    byte_size=100,
                    canonical_doc=colliding_doc,
                    chunk_set=colliding_cset,
                )
            db.refresh(real_doc)
            assert real_doc.title == orig_title
            assert real_doc.subject_id == orig_subj

        # 3. First insert into clean isolated benchmark scope succeeds; duplicate re-insert MUST fail closed!
        materialize_canonical_doc_in_pg17(
            db,
            subject_id=subj_id,
            owner_user_id=user_id,
            file_name="bench_clean.pdf",
            file_sha256=fsha,
            byte_size=512,
            canonical_doc=doc,
            chunk_set=cset,
        )
        with pytest.raises(BenchmarkIdCollisionError, match="V3Document ID collision"):
            materialize_canonical_doc_in_pg17(
                db,
                subject_id=subj_id,
                owner_user_id=user_id,
                file_name="bench_clean.pdf",
                file_sha256=fsha,
                byte_size=512,
                canonical_doc=doc,
                chunk_set=cset,
            )

        # Clean up strictly owned benchmark scope records
        cleanup_owned_benchmark_scope(db, subject_id=subj_id, owner_user_id=user_id)
        db.commit()
