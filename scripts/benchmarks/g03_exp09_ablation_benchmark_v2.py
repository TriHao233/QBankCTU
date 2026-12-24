"""G03 V2 EXP-09 Complete 7-Branch Ablation Runner (Typed Claims, Full Forensics & G01 Bounded Lifecycle).

Key V2 guarantees:
- Evaluates answer correctness & citation completeness strictly via `evaluate_typed_claims_and_citations`
  (P0-G03-01 & P0-G03-02: SymPy-safe formula equivalence, relation mapping, sign/unit/operator/negation/condition
  verification, per-claim citation support — ZERO naive substring checks or single-span partial overlaps).
- Enforces strict backend schema & verbatim quote verification via `run_grounded_answer_probe` (P0-G03-03).
- Executes GPU inference strictly in G01-compliant bounded groups (`--gpu-group-size`, default 10)
  followed by G01's `unload_ollama_model_verified(..., max_wait_sec=15.0)` — ZERO bypass of G01 lifecycle.
- Persists 100% complete per-attempt forensic logs (prompt context, token count, exact excerpts & handles,
  parent/child span mappings, dense/BM25/RRF/reranker scores, raw unparsed LLM response string, parsed result,
  per-claim adjudication, claim-to-evidence citation map, physical attempts & retries).
- Keeps in-memory EXP-09 ablation clearly labeled distinct from PostgreSQL 17 official retrieval (`pg17_official_check`).
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

_HERE = Path(__file__).resolve()
REPO_ROOT = _HERE.parents[2] if len(_HERE.parents) > 2 else Path("/app")
for _p in (REPO_ROOT / "backend", Path("/app"), _HERE.parent):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from modules.evaluation.ollama_v3_clients import (  # noqa: E402
    get_ollama_model_digest,
    unload_ollama_model_verified,
)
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
from modules.rag.reranker import BgeRerankerV2M3Provider  # noqa: E402
from g03_dataset_registry import load_real_document  # noqa: E402

EXPECTED_QWEN_DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
MODEL_NAME = "qwen3.5:4b"
CONTEXT_BUDGET_TOKENS = 1600
TOP_K = 5

BRANCHES: tuple[str, ...] = (
    "direct_llm",
    "naive_rag",
    "dense_only",
    "bm25_only",
    "hybrid_rrf_no_rerank",
    "hybrid_rrf_rerank_flat",
    "hierarchical_hybrid_corrective_full",
)


class _MicroBatchMemoizedEmbedder:
    """Deterministic micro-batch (8) + memoized wrapper over BgeM3CPUProvider to prevent PyTorch RAM spikes."""

    def __init__(self, inner: BgeM3CPUProvider, batch_size: int = 8) -> None:
        self._inner = inner
        self._batch_size = batch_size
        self._cache: dict[str, list[float]] = {}
        self.provider_name = inner.provider_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        missing = [t for t in dict.fromkeys(texts) if t not in self._cache]
        for start in range(0, len(missing), self._batch_size):
            batch = missing[start : start + self._batch_size]
            vecs = self._inner.embed_texts(batch)
            for txt, vec in zip(batch, vecs):
                self._cache[txt] = vec
        return [self._cache[t] for t in texts]


class _MemoizedReranker:
    """Deterministic memoized wrapper over BgeRerankerV2M3Provider (zero score alteration)."""

    def __init__(self, inner: BgeRerankerV2M3Provider) -> None:
        self._inner = inner
        self._cache: dict[tuple[str, str], float] = {}

    @property
    def active_provider(self) -> str:
        return self._inner.active_provider

    def rerank(self, query: str, passages: list[str], *, top_k: int = 10) -> list[tuple[int, float]]:
        missing: list[str] = []
        seen: set[str] = set()
        for p in passages:
            if (query, p) not in self._cache and p not in seen:
                seen.add(p)
                missing.append(p)
        if missing:
            for start in range(0, len(missing), 8):
                batch = missing[start : start + 8]
                pairs = self._inner.rerank(query, batch, top_k=len(batch))
                for idx, sc in pairs:
                    self._cache[(query, batch[idx])] = float(sc)
        indexed = [(i, self._cache[(query, p)]) for i, p in enumerate(passages)]
        indexed.sort(key=lambda item: (-item[1], item[0]))
        return indexed[:top_k]


def _index_split_docs(
    doc_rels: list[str],
    dataset_root: Path,
    embedder: Any,
    reranker: Any,
) -> tuple[HybridRAGRetriever, list[str], dict[str, Any]]:
    ret = HybridRAGRetriever(
        embedding_provider=embedder,
        reranker=reranker,
        rrf_k=60,
        parent_window_tokens=600,
    )
    ver_ids: list[str] = []
    total_children = 0
    total_parents = 0
    t0 = perf_counter()
    for rel in doc_rels:
        _sha, ver_id, canon, cset = load_real_document(rel, dataset_root=dataset_root)
        ret.index_chunk_set(
            cset,
            subject_id="subj-g03-v2-ablation",
            parse_status="READY",
            is_revoked=False,
            canonical_doc=canon,
        )
        ver_ids.append(ver_id)
        total_children += len(cset.children)
        total_parents += len(cset.parents)
        gc.collect()
        print(f"[G03 V2] Indexed {rel} ({len(cset.children)} children)", flush=True)
    meta = {
        "execution_store": "IN_MEMORY_ABLATION_RETRIEVER (distinct from live PostgreSQL 17 official retrieval)",
        "docs_indexed": len(ver_ids),
        "total_children": total_children,
        "total_parents": total_parents,
        "index_seconds": round(perf_counter() - t0, 2),
        "embedding_provider": getattr(embedder, "provider_name", type(embedder).__name__),
        "reranker_provider": getattr(reranker, "active_provider", getattr(reranker, "provider_name", type(reranker).__name__)),
    }
    return ret, ver_ids, meta


def _serialize_evidence_bundle(evs: list[EvidenceReference]) -> list[dict[str, Any]]:
    return [
        {
            "handle": ev.handle,
            "document_version_id": ev.document_version_id,
            "chunk_id": ev.chunk_id,
            "parent_chunk_id": ev.parent_chunk_id,
            "source_span_ids": list(ev.source_span_ids),
            "parent_document_version_id": ev.parent_document_version_id,
            "parent_source_span_ids": list(ev.parent_source_span_ids),
            "content_hash": ev.content_hash,
            "parent_content_hash": ev.parent_content_hash,
            "page_numbers": list(ev.page_numbers),
            "section_locator": ev.section_locator,
            "exact_source_text": ev.exact_source_text,
            "parent_context_text": ev.parent_context_text,
            "quality_flags": list(ev.quality_flags),
            "parent_expanded": ev.parent_expanded,
            "was_truncated": ev.was_truncated,
            "retrieval_score": ev.retrieval_score,
            "reranker_score": ev.reranker_score,
            "token_count": ev.token_count,
        }
        for ev in evs
    ]


def _run_cpu_retrieval_for_split(
    *,
    queries: list[dict[str, Any]],
    retriever: HybridRAGRetriever,
    ver_ids: list[str],
    candidate_k: int = 20,
    branches: tuple[str, ...] = BRANCHES,
) -> list[dict[str, Any]]:
    """Run deterministic CPU retrieval across requested branches for all queries before releasing CPU models."""
    scope = RetrievalScope(allowed_document_version_ids=ver_ids, subject_id="subj-g03-v2-ablation")
    crag = CorrectiveEvidenceRetriever(retriever, max_loops=2)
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

            if branch == "direct_llm":
                pass
            elif branch == "naive_rag":
                r = retriever.retrieve(
                    q["query"], scope=scope, mode="dense_only", top_k=3, candidate_k=candidate_k, context_budget_tokens=CONTEXT_BUDGET_TOKENS
                )
                evidences = r.evidences
                ranked_chunk_ids = r.ranked_chunk_ids
                ret_status = "RETRIEVED"
                corrective_rounds = 1
                insuff_reasons = list(r.insufficiency_reasons)
                diagnostics = dict(r.diagnostics)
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
                    top_k=TOP_K,
                    candidate_k=candidate_k,
                    context_budget_tokens=CONTEXT_BUDGET_TOKENS,
                )
                evidences = r.evidences
                ranked_chunk_ids = r.ranked_chunk_ids
                ret_status = "RETRIEVED"
                corrective_rounds = 1
                insuff_reasons = list(r.insufficiency_reasons)
                diagnostics = dict(r.diagnostics)
                if evidences and evidences[0].reranker_score is not None:
                    top_rerank = evidences[0].reranker_score
            else:  # hierarchical_hybrid_corrective_full
                cr = crag.retrieve_with_correction(
                    q["query"],
                    scope=scope,
                    top_k=TOP_K,
                    candidate_k=candidate_k,
                    context_budget_tokens=CONTEXT_BUDGET_TOKENS,
                )
                evidences = cr.evidences
                ranked_chunk_ids = cr.ranked_chunk_ids
                ret_status = cr.status
                corrective_rounds = cr.loops_executed
                insuff_reasons = list(cr.insufficiency_reasons)
                diagnostics = dict(cr.diagnostics)
                if cr.status == "INSUFFICIENT" and "CORRECTIVE_STATUS_INSUFFICIENT" not in insuff_reasons:
                    insuff_reasons.append("CORRECTIVE_STATUS_INSUFFICIENT")
                if evidences and evidences[0].reranker_score is not None:
                    top_rerank = evidences[0].reranker_score

            ret_ms = round((perf_counter() - t0) * 1000.0, 3)

            # Evaluate retrieval metrics across verified child + parent spans
            span_sets = [
                set(ev.source_span_ids) | set(ev.parent_source_span_ids)
                for ev in evidences
            ]
            rec5, _prec, mrr, ndcg5, ev_rec = _evaluate_rank_list(span_sets, req_spans, TOP_K)

            # Flatten intermediate scores & parent expansion info from diagnostics
            if "rounds" in diagnostics and diagnostics["rounds"]:
                last_rdiag = diagnostics["rounds"][-1].get("retrieval_diagnostics", {})
            else:
                last_rdiag = diagnostics
            intermediate_scores = {
                "candidate_ranks": last_rdiag.get("candidate_ranks", {}),
                "dense_scores": last_rdiag.get("dense_scores", {}),
                "bm25_scores": last_rdiag.get("bm25_scores", {}),
                "rrf_scores": last_rdiag.get("rrf_scores", {}),
                "reranker_scores": last_rdiag.get("reranker_scores", {}),
                "expanded_parents": last_rdiag.get("expanded_parents", []),
                "used_context_tokens": last_rdiag.get("used_context_tokens", 0),
                "truncation_occurred": bool(last_rdiag.get("truncation_occurred", False)),
            }

            staged.append(
                {
                    "query_spec": q,
                    "branch": branch,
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
                    "intermediate_scores": intermediate_scores,
                }
            )
    return staged


def _run_gpu_probes_g01_bounded(
    *,
    staged: list[dict[str, Any]],
    ollama_url: str,
    model_digest: str,
    gpu_group_size: int,
    canonical_spans_by_version: dict[str, dict[str, tuple[str, str]]] | None = None,
    checkpoint_path: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Execute grounded answer probes strictly using G01 bounded-group verified unload (ZERO G01 bypass)."""
    results: list[dict[str, Any]] = []
    unload_events: list[dict[str, Any]] = []
    gpu_calls_in_group = 0
    total_physical_attempts = 0
    total_retries = 0

    for idx, item in enumerate(staged):
        q = item["query_spec"]
        branch = item["branch"]
        evidences: list[EvidenceReference] = item["evidences"]
        ev_by_handle = {ev.handle: ev for ev in evidences}
        allow_direct = branch == "direct_llm"

        t0 = perf_counter()
        err_msg: str | None = None
        try:
            probe = run_grounded_answer_probe(
                query=q["query"],
                evidences=evidences,
                model_name=MODEL_NAME,
                base_url=ollama_url,
                allow_unaided_direct=allow_direct,
                insufficiency_reasons=item["insufficiency_reasons"],
                temperature=0.0,
                num_ctx=4096,
                canonical_spans_by_version=canonical_spans_by_version,
            )
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            probe = None
        lat_sec = round(perf_counter() - t0, 3)

        short_circuited = bool(probe and probe.telemetry.get("short_circuited_fail_closed"))
        phys_attempts = 0 if short_circuited else (int(probe.telemetry.get("attempts", 1)) if probe else 1)
        retries_used = max(0, phys_attempts - 1)
        total_physical_attempts += phys_attempts
        total_retries += retries_used

        # Evaluate typed claims & per-claim citations strictly at snippet granularity (P0-G03-01, P0-G03-02, R3-02)
        claims = [TypedClaimSpec(**c) for c in (q.get("claims") or [])]
        cited_evs = [ev_by_handle[h] for h in (probe.citations if probe else []) if h in ev_by_handle]
        if q["answerability"] == "ANSWERABLE" and claims:
            adj = evaluate_typed_claims_and_citations(
                answer_text=probe.answer if probe else None,
                accepted_as_answer=bool(probe and probe.accepted_as_answer),
                claims=claims,
                cited_evidences=cited_evs,
                verified_quote_resolutions=(None if allow_direct else (probe.verified_quote_resolutions if probe else [])),
            )
            adj_dict = adj.model_dump()
            grounded_ok = adj.grounded_answer_correct
            cite_ok = adj.citation_exact
        else:
            adj_dict = None
            grounded_ok = False
            cite_ok = False

        row = {
            "split": q["split"],
            "query_id": q["query_id"],
            "branch": branch,
            "model_name": MODEL_NAME,
            "model_digest": model_digest,
            "context_budget_tokens": CONTEXT_BUDGET_TOKENS,
            "query": q["query"],
            "answerability": q["answerability"],
            "category": q.get("category"),
            "language": q.get("language"),
            "doc_rel": q.get("doc_rel"),
            "document_version_id": q.get("document_version_id"),
            "document_sha256": q.get("document_sha256"),
            "required_source_span_ids": q.get("required_source_span_ids", []),
            "reference_answer": q.get("reference_answer"),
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
            "evidence_bundle": _serialize_evidence_bundle(evidences),
            "context_handles": [ev.handle for ev in evidences],
            "context_span_ids": [list(ev.source_span_ids) for ev in evidences],
            "context_parent_span_ids": [list(ev.parent_source_span_ids) for ev in evidences],
            "context_content_hashes": {ev.handle: ev.content_hash for ev in evidences},
            "prompt_context_text": probe.prompt_context_text if probe else None,
            "prompt_context_tokens": probe.prompt_context_tokens if probe else 0,
            "raw_decision": probe.raw_decision if probe else None,
            "raw_response_text": probe.raw_response_text if probe else None,
            "raw_response_payload": probe.raw_response_payload if probe else None,
            "normalized_response_payload": probe.normalized_response_payload if probe else None,
            "decision": probe.decision if probe else "INSUFFICIENT_EVIDENCE",
            "accepted_as_answer": probe.accepted_as_answer if probe else False,
            "answer": probe.answer if probe else None,
            "citations": probe.citations if probe else [],
            "supporting_quotes": probe.supporting_quotes if probe else [],
            "supporting_snippet_ids": probe.supporting_snippet_ids if probe else [],
            "verified_quote_resolutions": probe.verified_quote_resolutions if probe else [],
            "issued_snippets": probe.issued_snippets if probe else [],
            "insufficiency_reason": probe.insufficiency_reason if probe else err_msg,
            "raw_schema_compliant": probe.raw_schema_compliant if probe else False,
            "schema_violations": probe.schema_violations if probe else [err_msg or "EXECUTION_ERROR"],
            "fabricated_citations": probe.fabricated_citations if probe else [],
            "answer_on_abstention_violation": probe.answer_on_abstention_violation if probe else False,
            "grounded_answer_correct": grounded_ok,
            "citation_exact": cite_ok,
            "claim_adjudication": adj_dict,
            "error": err_msg,
            "latency_sec": lat_sec,
            "telemetry_wall_ms": (probe.telemetry.get("wall_ms") if probe else None),
            "physical_attempts": phys_attempts,
            "retry_count": retries_used,
            "short_circuited_fail_closed": short_circuited,
        }
        results.append(row)

        if not short_circuited:
            gpu_calls_in_group += 1

        # Official G01 bounded-group verified unload!
        is_last = (idx == len(staged) - 1)
        if gpu_calls_in_group >= gpu_group_size or (is_last and gpu_calls_in_group > 0):
            u0 = perf_counter()
            ok = unload_ollama_model_verified(MODEL_NAME, base_url=ollama_url, max_wait_sec=15.0)
            u_sec = round(perf_counter() - u0, 3)
            ev_u = {
                "after_invocation_index": idx,
                "query_id": q["query_id"],
                "branch": branch,
                "gpu_calls_in_group": gpu_calls_in_group,
                "unloaded_verified": bool(ok),
                "unload_sec": u_sec,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            }
            unload_events.append(ev_u)
            if not ok:
                raise RuntimeError(f"G01 verified unload FAILED after invocation {idx} ({q['query_id']}/{branch})")
            gpu_calls_in_group = 0

        if checkpoint_path and ((idx + 1) % 28 == 0 or is_last):
            checkpoint_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    return results, unload_events


def run_split_v2(
    *,
    manifest_path: Path,
    split: str,
    dataset_root: Path,
    out_dir: Path,
    ollama_url: str,
    gpu_group_size: int,
    candidate_k: int = 20,
    cpu_threads: int = 6,
    branches: tuple[str, ...] = BRANCHES,
) -> dict[str, Any]:
    t_total = perf_counter()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    queries = [q for q in manifest["queries"] if q["split"] == split]
    doc_rels = (
        manifest["split_invariant"]["calibration_docs"]
        if split == "calibration"
        else manifest["split_invariant"]["holdout_docs"]
    )
    digest = get_ollama_model_digest(MODEL_NAME, base_url=ollama_url)
    if digest != EXPECTED_QWEN_DIGEST:
        raise RuntimeError(f"Frozen model digest mismatch: expected={EXPECTED_QWEN_DIGEST}, got={digest}")

    phase_ts: list[dict[str, Any]] = [{"phase": "start", "ts_utc": datetime.now(timezone.utc).isoformat()}]

    # Phase 1: CPU Indexing + Deterministic Retrieval across requested branches
    try:
        import torch  # type: ignore

        torch.set_num_threads(cpu_threads)
    except Exception:
        pass
    embedder = _MicroBatchMemoizedEmbedder(BgeM3CPUProvider(device="cpu", local_files_only=True), batch_size=8)
    reranker = _MemoizedReranker(BgeRerankerV2M3Provider(device="cpu", local_files_only=True))
    retriever, ver_ids, idx_meta = _index_split_docs(doc_rels, dataset_root, embedder, reranker)
    phase_ts.append({"phase": "after_cpu_index", "ts_utc": datetime.now(timezone.utc).isoformat(), "index_seconds": idx_meta["index_seconds"]})
    print(
        f"[G03 V2] CPU index complete in {idx_meta['index_seconds']}s "
        f"(threads={cpu_threads}, candidate_k={candidate_k}, branches={len(branches)})...",
        flush=True,
    )

    t_ret = perf_counter()
    staged = _run_cpu_retrieval_for_split(
        queries=queries,
        retriever=retriever,
        ver_ids=ver_ids,
        candidate_k=candidate_k,
        branches=branches,
    )
    ret_sec = round(perf_counter() - t_ret, 2)
    phase_ts.append({"phase": "after_cpu_retrieval", "ts_utc": datetime.now(timezone.utc).isoformat(), "retrieval_seconds": ret_sec})
    print(f"[G03 V2] CPU retrieval complete in {ret_sec}s; releasing CPU models before GPU stage...", flush=True)

    # Preserve verified canonical span texts (pure strings, tiny memory) before releasing CPU models
    canonical_spans_by_version = {
        ver: dict(sp_map)
        for ver, sp_map in retriever.get_canonical_spans().items()
    }
    # Phase 2: Release CPU models before GPU stage (G01 sequential CPU->GPU invariant)
    t_rel = perf_counter()
    del retriever, embedder, reranker
    gc.collect()
    try:
        from modules.evaluation.gpu_scheduler import trim_process_memory
        trim_process_memory()
    except Exception:
        pass
    rel_sec = round(perf_counter() - t_rel, 2)
    phase_ts.append({"phase": "after_cpu_release", "ts_utc": datetime.now(timezone.utc).isoformat(), "release_seconds": rel_sec})

    # Phase 3: GPU Grounded Answer Probes strictly in G01 bounded groups + verified unload!
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = out_dir / f"exp09_v2_{split}_{len(staged)}_rows_raw.json"
    t_gpu = perf_counter()
    rows, unload_events = _run_gpu_probes_g01_bounded(
        staged=staged,
        ollama_url=ollama_url,
        model_digest=digest,
        gpu_group_size=gpu_group_size,
        canonical_spans_by_version=canonical_spans_by_version,
        checkpoint_path=raw_path,
    )
    gpu_sec = round(perf_counter() - t_gpu, 2)
    phase_ts.append({"phase": "after_gpu_bounded_stage", "ts_utc": datetime.now(timezone.utc).isoformat(), "gpu_seconds": gpu_sec, "unload_events_count": len(unload_events)})

    total_sec = round(perf_counter() - t_total, 2)
    by_branch = {b: summarize_exp09_branch_metrics([r for r in rows if r["branch"] == b]) for b in branches}
    full_m = by_branch.get("hierarchical_hybrid_corrective_full") or next(iter(by_branch.values()))

    # Exact 7 benchmark-measured G03 gates from ENGINEERING_PROTOCOLS.json (security leakage & DB span hash exactness are verified separately on live PG17)
    g03_benchmark_gates = {
        "exclusive_answer_vs_insufficient_schema_compliance": full_m["schema_compliance_rate"]["rate"] == 1.0,
        "holdout_answerable_recall_at_5_min": (full_m["retrieval_recall_at_5"]["rate"] or 0.0) >= 0.90,
        "holdout_grounded_answer_and_citation_accuracy_min": (full_m["grounded_answer_and_citation_accuracy"]["rate"] or 0.0) >= 0.80,
        "holdout_answerable_useful_answer_rate_min": (full_m["useful_answer_rate"]["rate"] or 0.0) >= 0.80,
        "holdout_unanswerable_abstention_rate_min": (full_m["strict_abstention_rate"]["rate"] or 0.0) >= 0.95,
        "fabricated_citation_or_answer_on_abstention_max": full_m["fabricated_or_answer_on_abstention_total"] == 0,
        "max_corrective_retrieval_rounds": full_m["max_corrective_rounds_observed"] <= 2,
    }
    runtime_budget_check = {
        "runtime_budget_seconds": 2400.0,
        "total_runtime_seconds": total_sec,
        "within_runtime_budget": total_sec <= 2400.0,
    }
    g01_resource_invariants_check = {
        "gpu_group_size": gpu_group_size,
        "verified_unload_count": len(unload_events),
        "all_verified_unloads_within_15s": all(u["unloaded_verified"] and u["unload_sec"] <= 15.0 for u in unload_events),
        "max_unload_sec": max((u["unload_sec"] for u in unload_events), default=0.0),
    }

    summary = {
        "runner": "g03_exp09_ablation_benchmark_v2.py",
        "split": split,
        "branches_executed": list(branches),
        "candidate_k": candidate_k,
        "cpu_threads": cpu_threads,
        "execution_store": "IN_MEMORY_ABLATION_RETRIEVER",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_runtime_seconds": total_sec,
        "runtime_budget_minutes": 40,
        "within_runtime_budget": total_sec <= 2400.0,
        "phase_breakdown_seconds": {
            "cpu_index_seconds": idx_meta["index_seconds"],
            "cpu_retrieval_seconds": ret_sec,
            "cpu_release_seconds": rel_sec,
            "gpu_bounded_stage_seconds": gpu_sec,
            "total_wall_seconds": total_sec,
        },
        "phase_timestamps": phase_ts,
        "model_name": MODEL_NAME,
        "model_digest": digest,
        "frozen_dataset_v2_sha256": manifest.get("frozen_dataset_v2_sha256") or manifest.get("frozen_dataset_sha256"),
        "context_budget_tokens": CONTEXT_BUDGET_TOKENS,
        "gpu_group_size_g01_bounded": gpu_group_size,
        "physical_http_accounting": {
            "logical_invocations": len(rows),
            "logical_short_circuited": sum(1 for r in rows if r["short_circuited_fail_closed"]),
            "logical_gpu_invocations": sum(1 for r in rows if not r["short_circuited_fail_closed"]),
            "physical_http_attempts": sum(r["physical_attempts"] for r in rows),
            "total_retries": sum(r["retry_count"] for r in rows),
            "final_errors": sum(1 for r in rows if r["error"]),
            "verified_unload_count": len(unload_events),
            "max_unload_sec": max((u["unload_sec"] for u in unload_events), default=0.0),
        },
        "unload_events": unload_events,
        "index_meta": idx_meta,
        "metrics_by_branch": by_branch,
        "g03_benchmark_gates_7_of_9": g03_benchmark_gates,
        "runtime_budget_check": runtime_budget_check,
        "g01_resource_invariants_check": g01_resource_invariants_check,
        "all_g03_benchmark_gates_passed": all(g03_benchmark_gates.values()),
        "deferred_integration": {
            "item": "EXP-09_DOWNSTREAM_GENERATION_YIELD_ABLATION",
            "target_stage": "G06",
            "status": "DEFERRED_INTEGRATION",
        },
    }
    sum_path = out_dir / f"exp09_v2_{split}_summary.json"
    sum_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--split", choices=["calibration", "holdout"], required=True)
    ap.add_argument("--dataset-root", default="/datasets")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434"))
    ap.add_argument("--gpu-group-size", type=int, default=10)
    ap.add_argument("--candidate-k", type=int, default=20)
    ap.add_argument("--cpu-threads", type=int, default=6)
    ap.add_argument("--branches", default=",".join(BRANCHES))
    args = ap.parse_args()
    sel_branches = tuple(b.strip() for b in args.branches.split(",") if b.strip())
    res = run_split_v2(
        manifest_path=Path(args.manifest),
        split=args.split,
        dataset_root=Path(args.dataset_root),
        out_dir=Path(args.out_dir),
        ollama_url=args.ollama_url,
        gpu_group_size=args.gpu_group_size,
        candidate_k=args.candidate_k,
        cpu_threads=args.cpu_threads,
        branches=sel_branches,
    )
    print(json.dumps({
        "split": res["split"],
        "candidate_k": res["candidate_k"],
        "cpu_threads": res["cpu_threads"],
        "total_runtime_seconds": res["total_runtime_seconds"],
        "within_runtime_budget": res["within_runtime_budget"],
        "physical_http_accounting": res["physical_http_accounting"],
        "full_branch": res["metrics_by_branch"].get("hierarchical_hybrid_corrective_full"),
        "g03_benchmark_gates_7_of_9": res["g03_benchmark_gates_7_of_9"],
        "runtime_budget_check": res["runtime_budget_check"],
        "g01_resource_invariants_check": res["g01_resource_invariants_check"],
    }, indent=2, ensure_ascii=False))
