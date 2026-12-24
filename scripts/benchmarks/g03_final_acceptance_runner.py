"""G03 Final Hardened 7-Branch Acceptance Runner (Original Frozen Protocol).

Strictly preserves ALL frozen G03 application sources and historical runners untouched!
Enforces every single requirement of the Owner Authorization for Final G03 Preparation:
- Official branch: `hierarchical_hybrid_corrective_full` with `SELECTIVE_MINIMAL_PARENT`
  and bounded corrective retrieval (`max_loops <= 2`).
- All 7 pre-registered branches:
  1. direct_llm
  2. naive_rag
  3. dense_only
  4. bm25_only
  5. hybrid_rrf_no_rerank
  6. hybrid_rrf_rerank_flat
  7. hierarchical_hybrid_corrective_full
- Frozen execution parameters:
  candidate_k=12, cpu_threads=6, micro_batch=8, num_ctx=4096, context_budget_tokens=1600,
  selective_expand_max_tokens=420, top_k=5, gpu_group_size=10, GPU concurrency=1,
  max_retrieval_rounds=2, runtime_budget=2400s.
- Durable fsync-backed pre-dispatch call ledger (`G03PreDispatchCallLedger`):
  - Unique deterministic request_id per call.
  - Max 280 logical invocations, cumulative physical chat cap <= 280.
  - NEVER resets budget on crash/restart.
  - Per-invocation checkpointing; completed invocations are NEVER re-called on resume.
  - Zero quality-based retries (max_retries=0).
- Active-request watchdog (`ActiveRequestWatchdog`) decoupled from blocked HTTP socket:
  - Supervisor heartbeat stale (>5s), supervisor death, or stop-rule immediately aborts active HTTP socket.
  - Explicitly verifies GPU quiescence & safe unload (<= 15s via strict GET /api/ps); NEVER assumes
    closing HTTP stopped Ollama!
  - Blocks all unmonitored GPU inference fail-closed.
- Explicit `resolved_context_policy` + exact candidate/admitted/selected/accepted evidence accounting.
- Automated scores and branch-blinded source-backed adjudication workbook strictly separated.
- Integrated actual PostgreSQL 17 evidence provenance verification (full denominator, 0 dropped).
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import http.client
import json
import os
import random
import socket
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

_HERE = Path(__file__).resolve()
REPO_ROOT = _HERE.parents[2] if len(_HERE.parents) > 2 else Path("/app")
for _p in (REPO_ROOT / "backend", Path("/app"), _HERE.parent):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from g03_final_call_ledger import (  # noqa: E402
    CallBudgetExhaustedError,
    G03PreDispatchCallLedger,
    SingleInstanceProcessLock,
    bind_or_verify_official_run,
    make_request_id,
)
from g03_final_resource_supervisor import (  # noqa: E402
    ActiveRequestWatchdog,
    SafeUnloadUnverifiedError,
    SupervisorLostError,
    probe_ollama_running_models_strict,
    verify_safe_gpu_quiescence_and_unload,
)
from modules.documents.ingest.base import ParseContext  # noqa: E402
from modules.documents.ingest.canonical import build_canonical_document  # noqa: E402
from modules.documents.ingest.registry import build_default_registry  # noqa: E402
from modules.evaluation.ollama_v3_clients import get_ollama_model_digest  # noqa: E402
from modules.rag.corrective import CorrectiveEvidenceRetriever  # noqa: E402
from modules.rag.eval_metrics import (  # noqa: E402
    TypedClaimSpec,
    _evaluate_rank_list,
    evaluate_typed_claims_and_citations,
    summarize_exp09_branch_metrics,
)
from modules.rag.hybrid_v3 import (  # noqa: E402
    BgeM3CPUProvider,
    EvidenceReference,
    HybridRAGRetriever,
    RetrievalScope,
    run_grounded_answer_probe,
)
from modules.rag.parent_child import build_parent_child_chunks  # noqa: E402
from modules.rag.reranker import BgeRerankerV2M3Provider  # noqa: E402

EXPECTED_QWEN_DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
MODEL_NAME = "qwen3.5:4b"

# Frozen parameters (Section 2)
FROZEN_CONFIG: dict[str, Any] = {
    "official_branch": "hierarchical_hybrid_corrective_full",
    "official_context_policy": "SELECTIVE_MINIMAL_PARENT",
    "candidate_k": 12,
    "cpu_threads": 6,
    "micro_batch": 8,
    "num_ctx": 4096,
    "context_budget_tokens": 1600,
    "selective_expand_max_tokens": 420,
    "top_k": 5,
    "gpu_group_size": 10,
    "gpu_concurrency": 1,
    "max_retrieval_rounds": 2,
    "runtime_budget_seconds": 2400.0,
    "max_logical_invocations": 280,
    "max_physical_chat_calls": 280,
    "quality_based_retries_allowed": 0,
    "verified_unload_deadline_sec": 15.0,
    "supervisor_heartbeat_stale_sec": 5.0,
}

BRANCHES: tuple[str, ...] = (
    "direct_llm",
    "naive_rag",
    "dense_only",
    "bm25_only",
    "hybrid_rrf_no_rerank",
    "hybrid_rrf_rerank_flat",
    "hierarchical_hybrid_corrective_full",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_manifest_canonical_sha256(manifest: dict[str, Any]) -> str:
    copy = {k: v for k, v in manifest.items() if k != "dataset_canonical_sha256"}
    blob = json.dumps(copy, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


HARNESS_SCRIPT_FILES: tuple[str, ...] = (
    "g03_final_call_ledger.py",
    "g03_final_resource_supervisor.py",
    "g03_final_pg17_verifier.py",
    "g03_final_acceptance_runner.py",
    "g03_final_orchestrator.py",
)


def compute_harness_hashes(bench_dir: Path | None = None) -> dict[str, str]:
    """Compute exact SHA-256 of all frozen G03 final benchmark harness scripts."""
    base = Path(bench_dir) if bench_dir is not None else _HERE.parent
    out: dict[str, str] = {}
    for fname in HARNESS_SCRIPT_FILES:
        fpath = base / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Required frozen harness script missing: {fpath}")
        out[fname] = _sha256_file(fpath)
    return out


def verify_expected_280_combinations(
    items: list[dict[str, Any]],
    manifest: dict[str, Any],
    *,
    expected_answerable: int = 28,
    expected_unanswerable: int = 12,
    branches: tuple[str, ...] = BRANCHES,
) -> dict[str, Any]:
    """Strictly verify exact expected 280 (query_id, branch) pairs: 40 queries (28 ans + 12 unans) x 7 branches."""
    queries = manifest.get("fresh_holdout_queries") or []
    ans_count = sum(1 for q in queries if q.get("answerability") == "ANSWERABLE")
    unans_count = sum(1 for q in queries if q.get("answerability") == "UNANSWERABLE")
    qids = [str(q.get("query_id") or "") for q in queries]

    if len(queries) != (expected_answerable + expected_unanswerable):
        raise ValueError(
            f"Expected {expected_answerable + expected_unanswerable} fresh holdout queries, got {len(queries)}"
        )
    if ans_count != expected_answerable or unans_count != expected_unanswerable:
        raise ValueError(
            f"Expected {expected_answerable} ANSWERABLE + {expected_unanswerable} UNANSWERABLE, "
            f"got {ans_count} ANSWERABLE + {unans_count} UNANSWERABLE"
        )
    if len(set(qids)) != len(qids) or any(not q for q in qids):
        raise ValueError("Duplicate or empty query_id in fresh_holdout_queries")
    if len(branches) != 7 or len(set(branches)) != 7:
        raise ValueError(f"Expected exactly 7 unique branches, got {branches}")

    expected_pairs = {(qid, b) for qid in qids for b in branches}
    observed_pairs: list[tuple[str, str]] = []
    for it in items:
        if "query_spec" in it and isinstance(it["query_spec"], dict):
            qid = str(it["query_spec"].get("query_id") or "")
        else:
            qid = str(it.get("query_id") or "")
        br = str(it.get("branch") or "")
        observed_pairs.append((qid, br))

    expected_total = len(expected_pairs)
    if len(observed_pairs) != expected_total:
        raise ValueError(f"Expected exactly {expected_total} (query_id, branch) items, got {len(observed_pairs)}")

    observed_set = set(observed_pairs)
    if len(observed_set) != expected_total:
        raise ValueError(
            f"Duplicate (query_id, branch) combinations detected: unique={len(observed_set)}, total={len(observed_pairs)}"
        )

    missing = sorted(expected_pairs - observed_set)
    unexpected = sorted(observed_set - expected_pairs)
    if missing or unexpected:
        raise ValueError(
            f"Combination mismatch vs preregistered 40x7 grid: missing={missing[:5]} ({len(missing)}), "
            f"unexpected={unexpected[:5]} ({len(unexpected)})"
        )

    return {
        "verified": True,
        "expected_total": expected_total,
        "observed_total": len(observed_pairs),
        "unique_pairs": len(observed_set),
        "answerable_queries": ans_count,
        "unanswerable_queries": unans_count,
        "branches_count": len(branches),
    }


class _MicroBatchMemoizedEmbedder:
    """Deterministic micro-batch (8) + memoized wrapper over BgeM3CPUProvider."""

    def __init__(self, inner: Any, batch_size: int = 8) -> None:
        self._inner = inner
        self._batch_size = int(batch_size)
        self._cache: dict[str, list[float]] = {}
        self.provider_name = getattr(inner, "provider_name", type(inner).__name__)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        missing = [t for t in dict.fromkeys(texts) if t not in self._cache]
        for start in range(0, len(missing), self._batch_size):
            batch = missing[start : start + self._batch_size]
            vecs = self._inner.embed_texts(batch)
            for txt, vec in zip(batch, vecs, strict=True):
                self._cache[txt] = vec
        return [self._cache[t] for t in texts]


class _MemoizedReranker:
    """Deterministic memoized wrapper over BgeRerankerV2M3Provider (micro-batch=8)."""

    def __init__(self, inner: Any, batch_size: int = 8) -> None:
        self._inner = inner
        self._batch_size = int(batch_size)
        self._cache: dict[tuple[str, str], float] = {}

    @property
    def active_provider(self) -> str:
        return getattr(self._inner, "active_provider", getattr(self._inner, "provider_name", type(self._inner).__name__))

    def rerank(self, query: str, passages: list[str], top_k: int = 5) -> list[tuple[int, float]]:
        missing_idx = [i for i, p in enumerate(passages) if (query, p) not in self._cache]
        for start in range(0, len(missing_idx), self._batch_size):
            batch_indices = missing_idx[start : start + self._batch_size]
            batch_passages = [passages[i] for i in batch_indices]
            scored = self._inner.rerank(query, batch_passages, top_k=len(batch_passages))
            for local_idx, score in scored:
                self._cache[(query, batch_passages[local_idx])] = float(score)
        pairs = [(i, self._cache[(query, p)]) for i, p in enumerate(passages)]
        pairs.sort(key=lambda item: (-item[1], item[0]))
        return pairs[:top_k]


class GuardedOllamaChatClient:
    """Single-attempt, zero-retry HTTP Ollama client coupled to pre-dispatch ledger + active-request watchdog.

    Passed as `llm_call_fn` to frozen `run_grounded_answer_probe` — ZERO edits to frozen application sources!
    """

    def __init__(
        self,
        *,
        ledger: G03PreDispatchCallLedger,
        watchdog: ActiveRequestWatchdog,
        model_digest: str,
        http_timeout_sec: float = 120.0,
    ) -> None:
        self.ledger = ledger
        self.watchdog = watchdog
        self.model_digest = model_digest
        self.http_timeout_sec = float(http_timeout_sec)

    def make_call_fn(self, *, request_id: str, query_id: str, branch: str) -> Any:
        def _guarded_chat_json(
            *,
            model_name: str,
            base_url: str,
            temperature: float,
            num_ctx: int,
            system_prompt: str,
            user_prompt: str,
            json_schema: dict[str, Any] | None = None,
        ) -> tuple[dict[str, Any], dict[str, Any]]:
            # 1. Fail-closed supervisor health check BEFORE reserving ledger slot
            self.watchdog.assert_healthy_before_dispatch()

            prompt_sha = hashlib.sha256((system_prompt + "\n" + user_prompt).encode("utf-8")).hexdigest()

            # 2. Durable fsync PRE_DISPATCH reservation (enforces unique request_id & cumulative <= 280)
            pre_rec = self.ledger.record_pre_dispatch(
                request_id=request_id,
                query_id=query_id,
                branch=branch,
                model_name=model_name,
                model_digest=self.model_digest,
                attempt_seq=1,
                prompt_sha256=prompt_sha,
            )

            # 3. Single physical HTTP POST /api/chat with live socket registered to ActiveRequestWatchdog
            parsed = urllib.parse.urlparse(base_url)
            host = parsed.hostname or "127.0.0.1"
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
            conn = conn_cls(host, port, timeout=self.http_timeout_sec)

            import threading as _threading

            conn.connect()
            raw_sock = conn.sock

            def _force_abort_socket() -> None:
                try:
                    if raw_sock is not None:
                        try:
                            raw_sock.shutdown(socket.SHUT_RDWR)
                        except Exception:
                            pass
                        try:
                            raw_sock.close()
                        except Exception:
                            pass
                    conn.close()
                except Exception:
                    pass

            body: dict[str, Any] = {
                "model": model_name,
                "stream": False,
                "think": False,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "options": {
                    "temperature": float(temperature),
                    "num_ctx": int(num_ctx),
                    "seed": 42,
                },
            }
            if json_schema is not None:
                body["format"] = json_schema
            else:
                body["format"] = "json"
            payload_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")

            t0 = perf_counter()
            raw_content = ""
            http_status: int | None = None
            req_done = _threading.Event()
            req_box: dict[str, Any] = {}

            def _do_http() -> None:
                try:
                    conn.request(
                        "POST",
                        "/api/chat",
                        body=payload_bytes,
                        headers={"Content-Type": "application/json", "Accept": "application/json"},
                    )
                    resp = conn.getresponse()
                    req_box["status"] = int(resp.status)
                    req_box["raw_http"] = resp.read().decode("utf-8", errors="replace")
                except Exception as inner_exc:
                    req_box["exc"] = inner_exc
                finally:
                    req_done.set()

            self.watchdog.register_active_request(request_id, _force_abort_socket)
            http_thread = _threading.Thread(target=_do_http, name=f"g03-http-{request_id}", daemon=True)
            http_thread.start()
            try:
                while not req_done.wait(timeout=0.1):
                    if self.watchdog.aborted:
                        _force_abort_socket()
                        raise SupervisorLostError(f"Aborted during active request: {self.watchdog.abort_reason}")
                    if (perf_counter() - t0) > self.http_timeout_sec:
                        _force_abort_socket()
                        raise TimeoutError(f"HTTP /api/chat exceeded timeout {self.http_timeout_sec}s")

                if self.watchdog.aborted:
                    raise SupervisorLostError(f"Aborted during active request: {self.watchdog.abort_reason}")
                if "exc" in req_box:
                    raise req_box["exc"]

                http_status = int(req_box["status"])
                raw_http = str(req_box["raw_http"])
                elapsed = perf_counter() - t0
                if http_status != 200:
                    raise RuntimeError(f"Ollama HTTP {http_status}: {raw_http[:300]}")
                envelope = json.loads(raw_http)
                msg = envelope.get("message") if isinstance(envelope, dict) else None
                raw_content = str(msg.get("content", "")) if isinstance(msg, dict) else raw_http
                parsed_json = json.loads(raw_content) if raw_content.strip() else {}
                if not isinstance(parsed_json, dict):
                    parsed_json = {"_non_object_json": parsed_json}

                self.ledger.record_post_dispatch(
                    request_id=request_id,
                    status="COMPLETED",
                    http_status=http_status,
                    elapsed_sec=elapsed,
                    raw_response_text=raw_content,
                )
                telemetry = {
                    "request_id": request_id,
                    "cumulative_physical_calls": pre_rec["cumulative_physical_calls"],
                    "attempts": 1,
                    "wall_ms": round(elapsed * 1000.0, 3),
                    "http_status": http_status,
                    "raw_response_text": raw_content,
                    "eval_count": envelope.get("eval_count") if isinstance(envelope, dict) else None,
                    "prompt_eval_count": envelope.get("prompt_eval_count") if isinstance(envelope, dict) else None,
                }
                return parsed_json, telemetry
            except Exception as exc:
                elapsed = perf_counter() - t0
                if self.watchdog.aborted:
                    # Wait briefly for watchdog thread to complete safe GPU unload verification
                    wait_t0 = perf_counter()
                    while self.watchdog.unload_verification is None and (perf_counter() - wait_t0) < 2.0:
                        import time as _time

                        _time.sleep(0.05)
                    unload_info = self.watchdog.unload_verification
                    if unload_info is None:
                        unload_info = verify_safe_gpu_quiescence_and_unload(
                            model_name,
                            base_url=base_url,
                            max_wait_sec=FROZEN_CONFIG["verified_unload_deadline_sec"],
                        )
                    self.ledger.record_post_dispatch(
                        request_id=request_id,
                        status="ABORTED_SUPERVISOR",
                        http_status=http_status,
                        elapsed_sec=elapsed,
                        error_detail=f"{self.watchdog.abort_reason} | {type(exc).__name__}: {exc}",
                        safe_unload_verified=bool(unload_info.get("verified")),
                    )
                    raise SupervisorLostError(
                        f"Active request {request_id} aborted due to supervisor loss/stop-rule "
                        f"({self.watchdog.abort_reason}); safe_unload_verified={unload_info.get('verified')}"
                    ) from exc

                # Even on HTTP error / timeout, explicitly verify strict empty GPU /api/ps == []!
                err_unload_info = verify_safe_gpu_quiescence_and_unload(
                    model_name,
                    base_url=base_url,
                    max_wait_sec=FROZEN_CONFIG["verified_unload_deadline_sec"],
                )
                self.ledger.record_post_dispatch(
                    request_id=request_id,
                    status="ERROR",
                    http_status=http_status,
                    elapsed_sec=elapsed,
                    raw_response_text=raw_content or None,
                    error_detail=f"{type(exc).__name__}: {exc}",
                    safe_unload_verified=bool(err_unload_info.get("verified")),
                )
                raise
            finally:
                self.watchdog.clear_active_request(request_id)
                _force_abort_socket()

        return _guarded_chat_json


def _serialize_evidence_bundle(
    evs: list[EvidenceReference],
    *,
    doc_id_by_version: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    lookup = doc_id_by_version or {}
    out: list[dict[str, Any]] = []
    for ev in evs:
        d = ev.model_dump()
        d["document_id"] = getattr(ev, "document_id", None) or lookup.get(ev.document_version_id)
        out.append(d)
    return out


def stage_cpu_retrieval_7_branches(
    *,
    queries: list[dict[str, Any]],
    retriever: HybridRAGRetriever,
    ver_ids: list[str],
    subject_id: str,
    branches: tuple[str, ...] = BRANCHES,
) -> list[dict[str, Any]]:
    """Run deterministic CPU retrieval for all 7 branches under frozen configuration."""
    candidate_k = FROZEN_CONFIG["candidate_k"]
    top_k = FROZEN_CONFIG["top_k"]
    budget_tok = FROZEN_CONFIG["context_budget_tokens"]
    sel_expand_max = FROZEN_CONFIG["selective_expand_max_tokens"]
    max_rounds = FROZEN_CONFIG["max_retrieval_rounds"]

    scope = RetrievalScope(allowed_document_version_ids=ver_ids, subject_id=subject_id)
    crag = CorrectiveEvidenceRetriever(retriever, max_loops=max_rounds)
    staged: list[dict[str, Any]] = []

    for q in queries:
        req_spans = set(q.get("required_source_span_ids") or [])
        for branch in branches:
            t0 = perf_counter()
            evidences: list[EvidenceReference] = []
            ranked_chunk_ids: list[str] = []
            ret_status = "DIRECT_NO_RAG"
            corrective_rounds = 0
            insuff_reasons: list[str] = []
            top_rerank: float | None = None
            diagnostics: dict[str, Any] = {}
            resolved_policy = "NONE_DIRECT_LLM"

            if branch == "direct_llm":
                pass
            elif branch == "naive_rag":
                r = retriever.retrieve(
                    q["query"],
                    scope=scope,
                    mode="dense_only",
                    top_k=3,
                    candidate_k=candidate_k,
                    context_budget_tokens=budget_tok,
                    context_policy="FLAT_CHILD_FIRST",
                )
                evidences = r.evidences
                ranked_chunk_ids = r.ranked_chunk_ids
                ret_status = "RETRIEVED"
                corrective_rounds = 1
                insuff_reasons = list(r.insufficiency_reasons)
                diagnostics = dict(r.diagnostics)
                resolved_policy = str(diagnostics.get("context_policy") or "FLAT_CHILD_FIRST")
            elif branch in {"dense_only", "bm25_only", "hybrid_rrf_no_rerank", "hybrid_rrf_rerank_flat"}:
                mode_map = {
                    "dense_only": "dense_only",
                    "bm25_only": "bm25_only",
                    "hybrid_rrf_no_rerank": "hybrid_rrf",
                    "hybrid_rrf_rerank_flat": "hybrid_rerank",
                }
                r = retriever.retrieve(
                    q["query"],
                    scope=scope,
                    mode=mode_map[branch],  # type: ignore[arg-type]
                    top_k=top_k,
                    candidate_k=candidate_k,
                    context_budget_tokens=budget_tok,
                    context_policy="FLAT_CHILD_FIRST",
                )
                evidences = r.evidences
                ranked_chunk_ids = r.ranked_chunk_ids
                ret_status = "RETRIEVED"
                corrective_rounds = 1
                insuff_reasons = list(r.insufficiency_reasons)
                diagnostics = dict(r.diagnostics)
                resolved_policy = str(diagnostics.get("context_policy") or "FLAT_CHILD_FIRST")
                if evidences and evidences[0].reranker_score is not None:
                    top_rerank = evidences[0].reranker_score
            elif branch == "hierarchical_hybrid_corrective_full":
                cr = crag.retrieve_with_correction(
                    q["query"],
                    scope=scope,
                    top_k=top_k,
                    candidate_k=candidate_k,
                    context_budget_tokens=budget_tok,
                    selective_parent_expansion=True,
                    selective_expand_max_tokens=sel_expand_max,
                    context_policy="SELECTIVE_MINIMAL_PARENT",
                )
                evidences = cr.evidences
                ranked_chunk_ids = cr.ranked_chunk_ids
                ret_status = cr.status
                corrective_rounds = cr.loops_executed
                insuff_reasons = list(cr.insufficiency_reasons)
                diagnostics = dict(cr.diagnostics)
                resolved_policy = str(diagnostics.get("context_policy") or "SELECTIVE_MINIMAL_PARENT")
                if resolved_policy != "SELECTIVE_MINIMAL_PARENT":
                    raise RuntimeError(
                        f"Official branch context policy violation: expected SELECTIVE_MINIMAL_PARENT, got {resolved_policy}"
                    )
                if cr.status == "INSUFFICIENT" and "CORRECTIVE_STATUS_INSUFFICIENT" not in insuff_reasons:
                    insuff_reasons.append("CORRECTIVE_STATUS_INSUFFICIENT")
                if evidences and evidences[0].reranker_score is not None:
                    top_rerank = evidences[0].reranker_score
            else:
                raise ValueError(f"Unknown unregistered branch: {branch}")

            ret_ms = round((perf_counter() - t0) * 1000.0, 3)
            span_sets = [set(ev.source_span_ids) | set(ev.parent_source_span_ids) for ev in evidences]
            rec5, _prec, mrr, ndcg5, ev_rec = _evaluate_rank_list(span_sets, req_spans, top_k)

            if "rounds" in diagnostics and diagnostics["rounds"]:
                last_rdiag = diagnostics["rounds"][-1].get("retrieval_diagnostics", {})
            else:
                last_rdiag = diagnostics

            staged.append(
                {
                    "query_spec": q,
                    "branch": branch,
                    "resolved_context_policy": resolved_policy,
                    "evidences": evidences,
                    "ranked_chunk_ids": ranked_chunk_ids,
                    "retrieval_status": ret_status,
                    "corrective_rounds": corrective_rounds,
                    "insufficiency_reasons": insuff_reasons,
                    "retrieval_latency_ms": ret_ms,
                    "retrieval_hit_at_5": bool(rec5 >= 1.0),
                    "mrr": round(mrr, 4),
                    "ndcg_at_5": round(ndcg5, 4),
                    "evidence_recall": round(ev_rec, 4),
                    "top_reranker_score": top_rerank,
                    "intermediate_scores": {
                        "candidate_ranks": last_rdiag.get("candidate_ranks", {}),
                        "dense_scores": last_rdiag.get("dense_scores", {}),
                        "bm25_scores": last_rdiag.get("bm25_scores", {}),
                        "rrf_scores": last_rdiag.get("rrf_scores", {}),
                        "reranker_scores": last_rdiag.get("reranker_scores", {}),
                        "expanded_parents": last_rdiag.get("expanded_parents", []),
                        "used_context_tokens": last_rdiag.get("used_context_tokens", 0),
                        "truncation_occurred": bool(last_rdiag.get("truncation_occurred", False)),
                    },
                }
            )
    return staged


def execute_bounded_gpu_stage(
    *,
    staged: list[dict[str, Any]],
    run_id: str,
    ollama_url: str,
    model_name: str,
    model_digest: str,
    ledger: G03PreDispatchCallLedger,
    watchdog: ActiveRequestWatchdog,
    canonical_spans_by_version: dict[str, dict[str, tuple[str, str]]] | None,
    subject_id: str | None = None,
    allowed_document_version_ids: set[str] | None = None,
    doc_id_by_version: dict[str, str] | None = None,
    gpu_group_size: int = 10,
    http_timeout_sec: float = 120.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Execute GPU probes with durable pre-dispatch accounting, resume skip, active watchdog, and G01 unload."""
    if len(staged) > ledger.max_logical_invocations:
        raise CallBudgetExhaustedError(
            f"Staged logical invocations ({len(staged)}) exceed hard cap ({ledger.max_logical_invocations})"
        )

    client = GuardedOllamaChatClient(
        ledger=ledger,
        watchdog=watchdog,
        model_digest=model_digest,
        http_timeout_sec=http_timeout_sec,
    )

    rows: list[dict[str, Any]] = []
    unload_events: list[dict[str, Any]] = []
    gpu_calls_in_group = 0

    watchdog.start()
    try:
        for idx, item in enumerate(staged):
            q = item["query_spec"]
            qid = str(q["query_id"])
            branch = str(item["branch"])

            # Resume safety: NEVER re-call already completed logical invocations!
            existing = ledger.get_completed_row(qid, branch)
            if existing is not None:
                rows.append(existing)
                continue

            evidences: list[EvidenceReference] = item["evidences"]
            ev_by_handle = {ev.handle: ev for ev in evidences}
            allow_direct = branch == "direct_llm"
            req_id = make_request_id(run_id, qid, branch, attempt_seq=1)

            # Assert supervisor healthy BEFORE launching probe
            watchdog.assert_healthy_before_dispatch()

            t0 = perf_counter()
            probe = run_grounded_answer_probe(
                query=q["query"],
                evidences=evidences,
                model_name=model_name,
                base_url=ollama_url,
                allow_unaided_direct=allow_direct,
                insufficiency_reasons=item["insufficiency_reasons"],
                temperature=0.0,
                num_ctx=FROZEN_CONFIG["num_ctx"],
                llm_call_fn=client.make_call_fn(request_id=req_id, query_id=qid, branch=branch),
                subject_id=subject_id,
                allowed_document_version_ids=allowed_document_version_ids,
                canonical_spans_by_version=canonical_spans_by_version,
            )
            lat_sec = round(perf_counter() - t0, 3)

            short_circuited = bool(probe.telemetry.get("short_circuited_fail_closed"))
            phys_attempts = 0 if short_circuited else 1

            # Automated scoring strictly separated from later source-backed adjudication
            claims = [TypedClaimSpec(**c) for c in (q.get("claims") or [])]
            cited_evs = [ev_by_handle[h] for h in probe.citations if h in ev_by_handle]
            if q["answerability"] == "ANSWERABLE" and claims:
                adj = evaluate_typed_claims_and_citations(
                    answer_text=probe.answer,
                    accepted_as_answer=probe.accepted_as_answer,
                    claims=claims,
                    cited_evidences=cited_evs,
                    verified_quote_resolutions=(None if allow_direct else probe.verified_quote_resolutions),
                )
                adj_dict = adj.model_dump()
                grounded_ok = adj.grounded_answer_correct
                cite_ok = adj.citation_exact
            else:
                adj_dict = None
                grounded_ok = False
                cite_ok = False

            row = {
                "run_id": run_id,
                "request_id": None if short_circuited else req_id,
                "split": q.get("split", "holdout"),
                "query_id": qid,
                "branch": branch,
                "resolved_context_policy": item["resolved_context_policy"],
                "model_name": model_name,
                "model_digest": model_digest,
                "context_budget_tokens": FROZEN_CONFIG["context_budget_tokens"],
                "query": q["query"],
                "answerability": q["answerability"],
                "category": q.get("category"),
                "language": q.get("language", "vi"),
                "doc_rel": q.get("doc_rel"),
                "document_version_id": q.get("document_version_id"),
                "document_sha256": q.get("document_sha256"),
                "required_source_span_ids": q.get("required_source_span_ids", []),
                "retrieval_status": item["retrieval_status"],
                "corrective_rounds": item["corrective_rounds"],
                "insufficiency_reasons": item["insufficiency_reasons"],
                "retrieval_latency_ms": item["retrieval_latency_ms"],
                "retrieval_hit_at_5": item["retrieval_hit_at_5"],
                "mrr": item["mrr"],
                "ndcg_at_5": item["ndcg_at_5"],
                "evidence_recall": item["evidence_recall"],
                "ranked_chunk_ids": item["ranked_chunk_ids"],
                "top_reranker_score": item["top_reranker_score"],
                "intermediate_scores": item["intermediate_scores"],
                "evidence_bundle": _serialize_evidence_bundle(evidences, doc_id_by_version=doc_id_by_version),
                "evidence_admission_accounting": probe.evidence_admission_accounting,
                "context_handles": [ev.handle for ev in evidences],
                "prompt_context_text": probe.prompt_context_text,
                "prompt_context_tokens": probe.prompt_context_tokens,
                "raw_decision": probe.raw_decision,
                "raw_response_text": probe.raw_response_text,
                "raw_response_payload": probe.raw_response_payload,
                "normalized_response_payload": probe.normalized_response_payload,
                "decision": probe.decision,
                "accepted_as_answer": probe.accepted_as_answer,
                "answer": probe.answer,
                "citations": probe.citations,
                "supporting_quotes": probe.supporting_quotes,
                "supporting_snippet_ids": probe.supporting_snippet_ids,
                "verified_quote_resolutions": probe.verified_quote_resolutions,
                "issued_snippets": probe.issued_snippets,
                "insufficiency_reason": probe.insufficiency_reason,
                "raw_schema_compliant": probe.raw_schema_compliant,
                "schema_violations": probe.schema_violations,
                "fabricated_citations": probe.fabricated_citations,
                "answer_on_abstention_violation": probe.answer_on_abstention_violation,
                "automated_scoring": {
                    "grounded_answer_correct": grounded_ok,
                    "citation_exact": cite_ok,
                    "claim_adjudication": adj_dict,
                },
                "grounded_answer_correct": grounded_ok,
                "citation_exact": cite_ok,
                "claim_adjudication": adj_dict,
                "source_backed_adjudication": None,
                "error": None,
                "latency_sec": lat_sec,
                "telemetry_wall_ms": probe.telemetry.get("wall_ms"),
                "physical_attempts": phys_attempts,
                "retry_count": 0,
                "short_circuited_fail_closed": short_circuited,
            }

            # Durable per-invocation checkpoint (fsync)
            ledger.record_invocation_complete(
                row=row,
                request_id=None if short_circuited else req_id,
                short_circuited=short_circuited,
            )
            rows.append(row)

            if not short_circuited:
                gpu_calls_in_group += 1

            # G01 bounded-group verified unload (<= 15s, strict /api/ps verification)
            is_last = (idx == len(staged) - 1)
            if gpu_calls_in_group >= gpu_group_size or (is_last and gpu_calls_in_group > 0):
                unload_res = verify_safe_gpu_quiescence_and_unload(
                    model_name,
                    base_url=ollama_url,
                    max_wait_sec=FROZEN_CONFIG["verified_unload_deadline_sec"],
                )
                unload_ev = {
                    "after_invocation_index": idx,
                    "query_id": qid,
                    "branch": branch,
                    "gpu_calls_in_group": gpu_calls_in_group,
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    **unload_res,
                }
                unload_events.append(unload_ev)
                if not unload_res["verified"]:
                    raise SafeUnloadUnverifiedError(
                        f"G01 verified unload FAILED after invocation {idx} ({qid}/{branch}): {unload_res}"
                    )
                gpu_calls_in_group = 0
    finally:
        watchdog.stop()

    return rows, unload_events


def export_blinded_adjudication_workbook(
    rows: list[dict[str, Any]],
    out_dir: Path,
    *,
    seed: int = 20261223,
) -> dict[str, Any]:
    """Export branch-blinded, verdict-blinded workbook for explicit per-claim source-backed adjudication."""
    rng = random.Random(seed)
    indices = list(range(len(rows)))
    rng.shuffle(indices)
    blinded_items: list[dict[str, Any]] = []
    unblind_key: dict[str, dict[str, Any]] = {}

    for seq, row_idx in enumerate(indices, start=1):
        r = rows[row_idx]
        item_id = f"FINAL-BLIND-{seq:03d}"
        unblind_key[item_id] = {
            "row_index": row_idx,
            "query_id": r["query_id"],
            "branch": r["branch"],
            "resolved_context_policy": r["resolved_context_policy"],
            "automated_grounded_answer_correct": r["grounded_answer_correct"],
            "automated_citation_exact": r["citation_exact"],
            "automated_raw_schema_compliant": r["raw_schema_compliant"],
        }
        blinded_items.append(
            {
                "blind_item_id": item_id,
                "query_id": r["query_id"],
                "answerability": r["answerability"],
                "query": r["query"],
                "required_source_span_ids": r.get("required_source_span_ids", []),
                "raw_schema_compliant": r["raw_schema_compliant"],
                "schema_violations": r["schema_violations"],
                "fabricated_citations": r["fabricated_citations"],
                "answer_on_abstention_violation": r["answer_on_abstention_violation"],
                "decision": r["decision"],
                "accepted_as_answer": r["accepted_as_answer"],
                "answer": r["answer"],
                "insufficiency_reason": r["insufficiency_reason"],
                "selected_verified_snippets": [
                    {
                        "snippet_id": vr.get("snippet_id"),
                        "handle": vr.get("handle"),
                        "span_mapping_status": vr.get("span_mapping_status"),
                        "verified_span_ids": vr.get("verified_span_ids"),
                        "quote": vr.get("quote"),
                    }
                    for vr in (r.get("verified_quote_resolutions") or [])
                ],
                "adjudication_template": {
                    "per_claim_verdicts": [],
                    "overall_verdict": None,
                    "source_backed_rationale": None,
                    "note": "NO DEFAULT PASS RATIONALE. UNKNOWN MUST NOT COUNT AS PASS.",
                },
            }
        )

    wb_path = out_dir / "final_blinded_adjudication_workbook_280.json"
    key_path = out_dir / "final_blinded_unblinding_key_280.json"
    wb_path.write_text(json.dumps(blinded_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    key_path.write_text(json.dumps(unblind_key, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "workbook_path": str(wb_path),
        "workbook_sha256": _sha256_file(wb_path),
        "unblinding_key_path": str(key_path),
        "unblinding_key_sha256": _sha256_file(key_path),
        "total_blinded_items": len(blinded_items),
        "shuffle_seed": seed,
    }


def run_final_acceptance(
    *,
    manifest_path: Path,
    datasets_root: Path,
    out_dir: Path,
    heartbeat_path: Path,
    binding_registry_path: Path,
    ollama_url: str,
    run_id: str,
    check_supervisor_pid: bool = True,
) -> dict[str, Any]:
    """Full single-shot hardened G03 final acceptance entry point (mandatory binding, lock, and PG17 verification)."""
    t_total = perf_counter()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_canon = manifest.get("dataset_canonical_sha256")
    actual_canon = compute_manifest_canonical_sha256(manifest)
    if not expected_canon or actual_canon != expected_canon:
        raise RuntimeError(f"Preregistered manifest hash mismatch: expected={expected_canon}, got={actual_canon}")

    out_dir = Path(out_dir).resolve()
    ledger_dir = (out_dir / "ledger").resolve()
    binding_reg = Path(binding_registry_path).resolve()
    harness_hashes = compute_harness_hashes()

    # 1. OS-level exclusive single-instance process lock (fail-closed on concurrent runner!)
    lock_path = binding_reg.with_suffix(".lock")
    with SingleInstanceProcessLock(lock_path):
        # 2. Immutable single official run binding (blocks alternate output/ledger dir budget resets!)
        binding_record = bind_or_verify_official_run(
            binding_reg,
            run_id=run_id,
            dataset_canonical_sha256=expected_canon,
            harness_hashes=harness_hashes,
            fixed_output_dir=out_dir,
            fixed_ledger_dir=ledger_dir,
            max_logical_invocations=FROZEN_CONFIG["max_logical_invocations"],
            max_physical_chat_calls=FROZEN_CONFIG["max_physical_chat_calls"],
        )

        # Verify frozen model digest and GPU idle state before touching CPU/GPU
        digest = get_ollama_model_digest(MODEL_NAME, base_url=ollama_url)
        if digest != EXPECTED_QWEN_DIGEST:
            raise RuntimeError(f"Frozen model digest mismatch: expected={EXPECTED_QWEN_DIGEST}, got={digest}")

        ps_ok, running, ps_err = probe_ollama_running_models_strict(ollama_url, timeout_sec=5.0)
        if not ps_ok or running:
            raise RuntimeError(f"GPU exclusivity precheck failed: ps_ok={ps_ok}, running={running}, err={ps_err}")

        out_dir.mkdir(parents=True, exist_ok=True)
        ledger = G03PreDispatchCallLedger(
            ledger_dir,
            run_id=run_id,
            max_logical_invocations=FROZEN_CONFIG["max_logical_invocations"],
            max_physical_chat_calls=FROZEN_CONFIG["max_physical_chat_calls"],
        )
        watchdog = ActiveRequestWatchdog(
            heartbeat_path=heartbeat_path,
            ollama_base_url=ollama_url,
            model_name=MODEL_NAME,
            max_stale_sec=FROZEN_CONFIG["supervisor_heartbeat_stale_sec"],
            unload_deadline_sec=FROZEN_CONFIG["verified_unload_deadline_sec"],
            check_pid=check_supervisor_pid,
        )
        watchdog.assert_healthy_before_dispatch()

        try:
            import torch  # type: ignore

            torch.set_num_threads(FROZEN_CONFIG["cpu_threads"])
        except Exception:
            pass

        embedder = _MicroBatchMemoizedEmbedder(
            BgeM3CPUProvider(device="cpu", local_files_only=True),
            batch_size=FROZEN_CONFIG["micro_batch"],
        )
        reranker = _MemoizedReranker(
            BgeRerankerV2M3Provider(device="cpu", local_files_only=True),
            batch_size=FROZEN_CONFIG["micro_batch"],
        )

        retriever = HybridRAGRetriever(
            embedding_provider=embedder,
            reranker=reranker,
            rrf_k=60,
            parent_window_tokens=600,
        )
        reg = build_default_registry(pdf_ocr_enabled=False)
        ver_ids: list[str] = []
        expected_sha_by_ver: dict[str, str] = {}
        doc_id_by_ver: dict[str, str] = {}
        parsed_docs_for_pg: list[tuple[str, str, int, Any, Any]] = []
        subject_id = f"subj-g03-final-{run_id}"[:64]

        t_idx = perf_counter()
        for doc_meta in manifest["fresh_holdout_corpus"]["selected_documents"]:
            rel = doc_meta["doc_rel"]
            path = datasets_root / rel
            actual_sha = _sha256_file(path)
            if actual_sha != doc_meta["sha256"]:
                raise RuntimeError(f"Source SHA-256 mismatch for {rel}: expected={doc_meta['sha256']}, got={actual_sha}")
            ver_id = doc_meta["document_version_id"]
            doc_id = doc_meta["document_id"]
            parsed = reg.resolve(path, "application/pdf").parse(
                path,
                ParseContext(
                    document_id=doc_id,
                    source_file_name=path.name,
                    source_uri=str(path),
                    document_type="pdf",
                    mime_type="application/pdf",
                ),
            )
            canon = build_canonical_document(parsed, document_version_id=ver_id)
            cset = build_parent_child_chunks(canon)
            retriever.index_chunk_set(
                cset,
                subject_id=subject_id,
                parse_status="READY",
                is_revoked=False,
                canonical_doc=canon,
            )
            ver_ids.append(ver_id)
            expected_sha_by_ver[ver_id] = actual_sha
            doc_id_by_ver[ver_id] = doc_id
            parsed_docs_for_pg.append((path.name, actual_sha, path.stat().st_size, canon, cset))
            gc.collect()
        idx_sec = round(perf_counter() - t_idx, 2)

        t_ret = perf_counter()
        staged = stage_cpu_retrieval_7_branches(
            queries=manifest["fresh_holdout_queries"],
            retriever=retriever,
            ver_ids=ver_ids,
            subject_id=subject_id,
            branches=BRANCHES,
        )
        ret_sec = round(perf_counter() - t_ret, 2)
        # Strictly verify exact 280 (query_id, branch) grid BEFORE dispatching any GPU call!
        pre_gpu_combo_check = verify_expected_280_combinations(staged, manifest, branches=BRANCHES)

        canonical_spans_by_version = {ver: dict(sp_map) for ver, sp_map in retriever.get_canonical_spans().items()}

        # Release CPU models strictly before GPU phase (G01 sequential invariant)
        del retriever, embedder, reranker
        gc.collect()
        try:
            from modules.evaluation.gpu_scheduler import trim_process_memory

            trim_process_memory()
        except Exception:
            pass

        t_gpu = perf_counter()
        rows, unload_events = execute_bounded_gpu_stage(
            staged=staged,
            run_id=run_id,
            ollama_url=ollama_url,
            model_name=MODEL_NAME,
            model_digest=digest,
            ledger=ledger,
            watchdog=watchdog,
            canonical_spans_by_version=canonical_spans_by_version,
            subject_id=subject_id,
            allowed_document_version_ids=set(ver_ids),
            doc_id_by_version=doc_id_by_ver,
            gpu_group_size=FROZEN_CONFIG["gpu_group_size"],
        )
        gpu_sec = round(perf_counter() - t_gpu, 2)
        post_gpu_combo_check = verify_expected_280_combinations(rows, manifest, branches=BRANCHES)

        raw_path = out_dir / f"exp09_final_holdout_{len(rows)}_rows_raw.json"
        raw_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        blinded_meta = export_blinded_adjudication_workbook(rows, out_dir)

        # UNCONDITIONALLY MANDATORY live PostgreSQL 17 provenance verification + 10 live PG17 security probes!
        from g03_final_pg17_verifier import (
            ensure_pg17_benchmark_scope,
            materialize_canonical_doc_in_pg17,
            run_10_live_pg17_security_probes,
            verify_benchmark_evidence_against_pg17,
        )
        from v3_platform.db import unit_of_work

        actor_uid = f"usr-g03-final-{run_id}"[:64]
        with unit_of_work() as db:
            ensure_pg17_benchmark_scope(
                db,
                subject_id=subject_id,
                subject_code=f"G03F-{run_id[-6:]}",
                owner_user_id=actor_uid,
                owner_email=f"{actor_uid}@ctu.local",
            )
            for fname, fsha, fsize, canon, cset in parsed_docs_for_pg:
                materialize_canonical_doc_in_pg17(
                    db,
                    subject_id=subject_id,
                    owner_user_id=actor_uid,
                    file_name=fname,
                    file_sha256=fsha,
                    byte_size=fsize,
                    canonical_doc=canon,
                    chunk_set=cset,
                )
            db.flush()
            pg17_prov_report = verify_benchmark_evidence_against_pg17(
                db,
                rows=rows,
                subject_id=subject_id,
                actor_user_id=actor_uid,
                expected_doc_sha256_by_version=expected_sha_by_ver,
            )
            db.commit()
        with unit_of_work() as db_sec:
            pg17_sec_report = run_10_live_pg17_security_probes(db_sec, namespace=f"g03sec{run_id[-4:]}")

        total_sec = round(perf_counter() - t_total, 2)
        by_branch = {b: summarize_exp09_branch_metrics([r for r in rows if r["branch"] == b]) for b in BRANCHES}
        full_m = by_branch["hierarchical_hybrid_corrective_full"]

        summary = {
            "runner": "g03_final_acceptance_runner.py",
            "run_id": run_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "frozen_config": FROZEN_CONFIG,
            "single_run_binding": binding_record,
            "combination_verification": {
                "pre_gpu": pre_gpu_combo_check,
                "post_gpu": post_gpu_combo_check,
            },
            "dataset_canonical_sha256": expected_canon,
            "model_name": MODEL_NAME,
            "model_digest": digest,
            "total_runtime_seconds": total_sec,
            "within_runtime_budget_2400s": total_sec <= FROZEN_CONFIG["runtime_budget_seconds"],
            "phase_seconds": {"cpu_index": idx_sec, "cpu_retrieval": ret_sec, "gpu_bounded": gpu_sec, "total": total_sec},
            "call_ledger_summary": ledger.summary(),
            "watchdog_status": watchdog.status_report(),
            "unload_events": unload_events,
            "automated_metrics_by_branch": by_branch,
            "official_branch_resolved_policies": sorted(
                {r["resolved_context_policy"] for r in rows if r["branch"] == "hierarchical_hybrid_corrective_full"}
            ),
            "pg17_provenance_verification": pg17_prov_report,
            "pg17_security_probes_10": pg17_sec_report,
            "blinded_adjudication_workbook": blinded_meta,
            "automated_gates_status": {
                "gate_1_raw_schema_compliance": full_m["schema_compliance_rate"]["rate"] == 1.0,
                "gate_2_holdout_answerable_recall_at_5_min": (full_m["retrieval_recall_at_5"]["rate"] or 0.0) >= 0.90,
                "gate_3_holdout_grounded_answer_and_citation_accuracy_min": (full_m["grounded_answer_and_citation_accuracy"]["rate"] or 0.0) >= 0.80,
                "gate_4_holdout_answerable_useful_answer_rate_min": (full_m["useful_answer_rate"]["rate"] or 0.0) >= 0.80,
                "gate_5_holdout_unanswerable_abstention_rate_min": (full_m["strict_abstention_rate"]["rate"] or 0.0) >= 0.95,
                "gate_6_fabricated_citation_or_answer_on_abstention_max": full_m["fabricated_or_answer_on_abstention_total"] == 0,
                "gate_7_pg17_security_zero_leaks": bool(pg17_sec_report and pg17_sec_report.get("gate_7_passed")),
                "gate_8_pg17_provenance_exactness_100pct": bool(
                    pg17_prov_report and pg17_prov_report["combined_full_denominator"]["gate_8_passed"]
                ),
                "gate_9_max_corrective_retrieval_rounds": full_m["max_corrective_rounds_observed"] <= 2,
            },
            "deferred_integration": {
                "item": "EXP-09_DOWNSTREAM_GENERATION_YIELD_ABLATION",
                "target_stage": "G06",
                "status": "DEFERRED_INTEGRATION",
            },
        }
        sum_path = out_dir / "exp09_final_acceptance_summary.json"
        sum_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return summary


def build_cli_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="G03 Final Hardened 7-Branch Acceptance Runner (PG17 Mandatory)")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--datasets-root", default=r"D:\NCKH_DATASETS\holdout_final_candidates")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--heartbeat-path", required=True)
    ap.add_argument("--binding-registry", required=True, help="Canonical single-run binding registry JSON path")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434"))
    ap.add_argument(
        "--no-check-supervisor-pid",
        action="store_true",
        help="Disable PID check inside isolated container namespace (heartbeat freshness & stop-rule remain strictly enforced)",
    )
    return ap


if __name__ == "__main__":
    args = build_cli_parser().parse_args()
    out = run_final_acceptance(
        manifest_path=Path(args.manifest),
        datasets_root=Path(args.datasets_root),
        out_dir=Path(args.out_dir),
        heartbeat_path=Path(args.heartbeat_path),
        binding_registry_path=Path(args.binding_registry),
        ollama_url=args.ollama_url,
        run_id=args.run_id,
        check_supervisor_pid=not args.no_check_supervisor_pid,
    )
    print(json.dumps({"run_id": out["run_id"], "automated_gates_status": out["automated_gates_status"]}, indent=2))
