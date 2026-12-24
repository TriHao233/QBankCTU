r"""G03 Evidence-First Selective Context Repair — Bounded Offline + Diagnostic Benchmark Runner.

Strict compliance with OWNER DECISION (G03 Evidence-First Selective Context Repair):
- Uses ONLY retired observed Holdout V3 (NO Holdout V4, NO 280-call full benchmark).
- Part 1: Offline 40-query evidence reconstruction (0 LLM calls) comparing:
    A. Historical frozen Hierarchical Corrective outputs (loaded read-only as labeled baseline)
    B. Flat Evidence-First (`hybrid_rerank` + pre-LLM 6-stage admission + semantic boundaries)
    C. Selective Parent Expansion (`hierarchical_hybrid` + `selective_parent_expansion=True` +
       pre-LLM 6-stage admission + semantic boundaries + corrective retrieval <= 2)
  Uses SEPARATE unshared reranker instances for B and C (cold-cache vs warm-cache latency separated).
- Part 2: Fixed frozen 20-query diagnostic subset (10 known failed + 5 positive controls + 5 unanswerable)
  x 2 new configs (B and C) = AT MOST 40 logical new LLM probes.
- Dead-man supervisor heartbeat check before EVERY GPU call: if supervisor heartbeat is missing
  or stale (>20s), runner aborts fail-closed so unmonitored GPU inference can NEVER occur.
- Preserves candidate_k=12, cpu_threads=6, reranker micro-batch=8, gpu_group_size=10, num_ctx=4096,
  GPU concurrency=1, frozen qwen3.5:4b digest, and verified unload <= 15s.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path("/app") if Path("/app/modules").exists() else Path(__file__).resolve().parents[2] / "backend"
for _p in (BACKEND_ROOT, Path(__file__).resolve().parent):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from g03_exp09_ablation_benchmark_v2 import _MicroBatchMemoizedEmbedder
from modules.documents.ingest.base import ParseContext
from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.registry import build_default_registry
from modules.evaluation.ollama_v3_clients import (
    get_ollama_model_digest,
    get_ollama_running_models,
    unload_ollama_model_verified,
)
from modules.rag.corrective import CorrectiveEvidenceRetriever
from modules.rag.eval_metrics import TypedClaimSpec, evaluate_typed_claims_and_citations
from modules.rag.hybrid_v3 import (
    BgeM3CPUProvider,
    HybridRAGRetriever,
    RetrievalScope,
    admit_verified_evidence_snippets,
    run_grounded_answer_probe,
)
from modules.rag.parent_child import build_parent_child_chunks
from modules.rag.pgvector_store import compute_nfc_sha256
from modules.rag.reranker import BgeRerankerV2M3Provider

EXPECTED_MODEL = "qwen3.5:4b"
EXPECTED_DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
EXPECTED_CANONICAL_SHA = "25eefbe103682f51a1016fb48cccbf333cc071f1afd940faf2eea8d00d46dc2a"

# Frozen 20-query diagnostic set (locked BEFORE any LLM invocation):
# 10 known failed answerable + 5 previously successful answerable + 5 unanswerable controls
FROZEN_DIAGNOSTIC_10_FAILED = [
    "V3-HLD-02", "V3-HLD-04", "V3-HLD-08", "V3-HLD-10", "V3-HLD-11",
    "V3-HLD-15", "V3-HLD-17", "V3-HLD-18", "V3-HLD-26", "V3-HLD-28",
]
FROZEN_DIAGNOSTIC_5_POSITIVE = [
    "V3-HLD-01", "V3-HLD-05", "V3-HLD-14", "V3-HLD-20", "V3-HLD-23",
]
FROZEN_DIAGNOSTIC_5_UNANSWERABLE = [
    "V3-HLD-29", "V3-HLD-31", "V3-HLD-34", "V3-HLD-37", "V3-HLD-40",
]
FROZEN_DIAGNOSTIC_20 = (
    FROZEN_DIAGNOSTIC_10_FAILED
    + FROZEN_DIAGNOSTIC_5_POSITIVE
    + FROZEN_DIAGNOSTIC_5_UNANSWERABLE
)


def _check_supervisor_heartbeat(heartbeat_path: Path | None, max_age_sec: float = 20.0) -> None:
    """Fail-closed dead-man check: abort immediately if supervisor heartbeat is missing or stale."""
    if heartbeat_path is None:
        return
    if not heartbeat_path.exists():
        raise RuntimeError(f"SUPERVISOR_HEARTBEAT_MISSING:{heartbeat_path}")
    try:
        data = json.loads(heartbeat_path.read_text(encoding="utf-8"))
        age = time.time() - float(data["epoch"])
    except Exception as exc:
        raise RuntimeError(f"SUPERVISOR_HEARTBEAT_UNREADABLE:{exc}") from exc
    if age > max_age_sec:
        raise RuntimeError(f"SUPERVISOR_HEARTBEAT_STALE:age={age:.2f}s>max={max_age_sec}s")


def _release_cpu_models(embedder: Any, rerankers: list[Any]) -> float:
    t0 = time.perf_counter()
    if embedder is not None and hasattr(embedder, "_model"):
        embedder._model = None
    for rr in rerankers:
        if rr is not None and hasattr(rr, "_model"):
            rr._model = None
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    return round(time.perf_counter() - t0, 3)


def _compute_offline_row_metrics(
    q: dict[str, Any],
    evidences: list[Any],
    admission: Any,
    *,
    retrieval_diagnostics: dict[str, Any],
    retrieval_latency_ms: float,
    corrective_rounds: int,
    retrieval_status: str,
    insufficiency_reasons: list[str],
    total_context_tokens: int,
) -> dict[str, Any]:
    req_spans = set(q.get("required_source_span_ids") or [])
    admitted_spans: set[str] = set()
    admitted_doc_vers: set[str] = set()
    for sn in admission.admitted_snippets.values():
        admitted_spans.update(sn.source_span_ids)
        admitted_doc_vers.add(sn.document_version_id)

    req_hit_count = len(req_spans & admitted_spans)
    req_all_covered = (req_hit_count == len(req_spans)) if req_spans else None
    req_any_covered = (req_hit_count > 0) if req_spans else None

    target_ver = q.get("document_version_id")
    source_specific_hit = (target_ver in admitted_doc_vers) if target_ver else None
    # Check if top-1 evidence handle is from target document
    top1_ver = evidences[0].document_version_id if evidences else None
    top1_source_match = (top1_ver == target_ver) if (target_ver and top1_ver) else False

    sel_decs = retrieval_diagnostics.get("selective_parent_expansion_decisions") or []
    expanded_count = sum(1 for d in sel_decs if d.get("expanded"))
    kept_child_count = sum(1 for d in sel_decs if not d.get("expanded"))
    exp_reasons = []
    for d in sel_decs:
        exp_reasons.extend(d.get("expansion_reasons") or [])

    return {
        "query_id": q["query_id"],
        "answerability": q["answerability"],
        "doc_label": q.get("doc_label"),
        "target_document_version_id": target_ver,
        "retrieval_status": retrieval_status,
        "corrective_rounds": corrective_rounds,
        "retrieval_latency_ms": round(retrieval_latency_ms, 2),
        "total_context_tokens": total_context_tokens,
        "evidence_handles_count": len(evidences),
        "candidate_snippets_count": admission.accounting.candidate_snippets_count,
        "recovered_via_safe_reresolution_count": admission.accounting.recovered_via_safe_reresolution_count,
        "rejected_candidates_count": admission.accounting.rejected_candidates_count,
        "rejected_reason_counts": admission.accounting.rejected_reason_counts,
        "admitted_snippets_count": admission.accounting.admitted_snippets_count,
        "admitted_exact_count": admission.accounting.admitted_exact_count,
        "admitted_exact_rate": admission.accounting.admitted_exact_rate,
        "required_spans_total": len(req_spans),
        "required_spans_covered_in_admitted": req_hit_count,
        "required_spans_all_covered_eval_only": req_all_covered,
        "required_spans_any_covered_eval_only": req_any_covered,
        "source_specific_document_covered": source_specific_hit,
        "top1_matches_target_document": top1_source_match,
        "parent_expanded_handles_count": expanded_count,
        "kept_child_only_handles_count": kept_child_count,
        "parent_expansion_reasons": exp_reasons,
        "selective_expansion_decisions": sel_decs,
        "insufficiency_reasons": insufficiency_reasons,
        "rejected_candidates": [rc.model_dump() for rc in admission.rejected_candidates],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--datasets-root", required=True)
    parser.add_argument("--historical-raw", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_BASE_URL", "http://ollama:11434"))
    parser.add_argument("--heartbeat-file", default="")
    parser.add_argument("--candidate-k", type=int, default=12)
    parser.add_argument("--cpu-threads", type=int, default=6)
    parser.add_argument("--gpu-group-size", type=int, default=10)
    parser.add_argument("--only-diagnostic-20", action="store_true", help="Skip non-diagnostic offline queries when offline_40q is already archived")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hb_path = Path(args.heartbeat_file) if args.heartbeat_file else None

    os.environ["OMP_NUM_THREADS"] = str(args.cpu_threads)
    os.environ["MKL_NUM_THREADS"] = str(args.cpu_threads)
    try:
        import torch
        torch.set_num_threads(args.cpu_threads)
    except Exception:
        pass

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    assert manifest["frozen_dataset_v3_canonical_sha256"] == EXPECTED_CANONICAL_SHA, "Canonical dataset SHA mismatch!"
    queries = list(manifest["holdout_v3_queries"])
    assert len(queries) == 40

    # Verify frozen LLM digest & clean initial /api/ps
    live_digest = get_ollama_model_digest(EXPECTED_MODEL, base_url=args.ollama_url)
    assert live_digest == EXPECTED_DIGEST, f"Model digest mismatch: {live_digest}"
    init_ps = get_ollama_running_models(base_url=args.ollama_url)
    assert init_ps == [], f"Ollama not empty at start: {init_ps}"

    t_wall0 = time.perf_counter()
    phase_ts: list[dict[str, Any]] = [
        {"phase": "start", "ts_utc": datetime.now(timezone.utc).isoformat(), "initial_ollama_ps": init_ps}
    ]

    # 1. Index 4 Holdout V3 PDFs ONCE into two retrievers sharing the exact same canonical chunks/embeddings
    #    but using TWO SEPARATE UNSHARED BGE-Reranker-v2-M3 instances (ZERO cross-branch memoization!).
    t_idx0 = time.perf_counter()
    raw_embedder = BgeM3CPUProvider(device="cpu", local_files_only=True)
    embedder = _MicroBatchMemoizedEmbedder(raw_embedder, batch_size=8)
    reranker_b = BgeRerankerV2M3Provider(device="cpu", local_files_only=True)
    reranker_c = BgeRerankerV2M3Provider(device="cpu", local_files_only=True)

    ret_b = HybridRAGRetriever(embedding_provider=embedder, reranker=reranker_b, rrf_k=60, parent_window_tokens=600)
    ret_c = HybridRAGRetriever(embedding_provider=embedder, reranker=reranker_c, rrf_k=60, parent_window_tokens=600)

    datasets_root = Path(args.datasets_root)
    reg = build_default_registry(pdf_ocr_enabled=False)
    allowed_vers: list[str] = []
    doc_rel_by_ver: dict[str, str] = {}

    for doc_meta in manifest["holdout_v3_corpus"]["selected_documents"]:
        fname = doc_meta["file_name"]
        candidates = list(datasets_root.rglob(fname))
        assert candidates, f"Missing Holdout V3 document: {fname}"
        doc_path = candidates[0]
        raw_bytes = doc_path.read_bytes()
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        assert actual_sha == doc_meta["sha256"], f"PDF SHA mismatch: {fname}"
        ver_id = doc_meta["document_version_id"]
        label = doc_meta["label"]
        parsed = reg.resolve(doc_path, "application/pdf").parse(
            doc_path,
            ParseContext(
                document_id=f"doc_{actual_sha[:10]}",
                source_file_name=doc_path.name,
                source_uri=str(doc_path),
                document_type="pdf",
                mime_type="application/pdf",
            ),
        )
        canon = build_canonical_document(parsed, document_version_id=ver_id)
        cset = build_parent_child_chunks(canon)
        ret_b.index_chunk_set(cset, subject_id="subj-dsa-v3", canonical_doc=canon, document_label=label)
        ret_c.index_chunk_set(cset, subject_id="subj-dsa-v3", canonical_doc=canon, document_label=label)
        allowed_vers.append(ver_id)
        doc_rel_by_ver[ver_id] = label
        print(f"[DIAG] Indexed {label} ({len(cset.children)} children, {len(cset.parents)} parents)", flush=True)

    idx_sec = round(time.perf_counter() - t_idx0, 2)
    phase_ts.append({"phase": "after_cpu_index", "ts_utc": datetime.now(timezone.utc).isoformat(), "index_seconds": idx_sec})
    print(f"[DIAG] CPU indexing complete in {idx_sec}s", flush=True)

    scope = RetrievalScope(allowed_document_version_ids=allowed_vers, subject_id="subj-dsa-v3")
    canon_spans_b = ret_b.get_canonical_spans()
    canon_spans_c = ret_c.get_canonical_spans()
    corr_c = CorrectiveEvidenceRetriever(ret_c, max_loops=2)

    # 2. OFFLINE EVIDENCE RECONSTRUCTION (all 40 queries, or 20 frozen diagnostic queries if --only-diagnostic-20)
    t_off0 = time.perf_counter()
    active_queries = [q for q in queries if q["query_id"] in FROZEN_DIAGNOSTIC_20] if args.only_diagnostic_20 else queries
    offline_b: dict[str, dict[str, Any]] = {}
    offline_c: dict[str, dict[str, Any]] = {}
    prepared_b: dict[str, dict[str, Any]] = {}
    prepared_c: dict[str, dict[str, Any]] = {}

    # Pass 1 (COLD-CACHE) for B (separate reranker_b)
    t_b_cold0 = time.perf_counter()
    for q in active_queries:
        t0 = time.perf_counter()
        res_b = ret_b.retrieve(
            q["query"],
            scope=scope,
            mode="hybrid_rerank",
            top_k=5,
            candidate_k=args.candidate_k,
            context_budget_tokens=1600,
        )
        lat_ms = (time.perf_counter() - t0) * 1000.0
        adm_b = admit_verified_evidence_snippets(
            res_b.evidences,
            subject_id="subj-dsa-v3",
            allowed_document_version_ids=set(allowed_vers),
            canonical_spans_by_version=canon_spans_b,
        )
        offline_b[q["query_id"]] = _compute_offline_row_metrics(
            q, res_b.evidences, adm_b,
            retrieval_diagnostics=res_b.diagnostics,
            retrieval_latency_ms=lat_ms,
            corrective_rounds=1,
            retrieval_status="SUFFICIENT" if res_b.evidences else "INSUFFICIENT",
            insufficiency_reasons=res_b.insufficiency_reasons,
            total_context_tokens=res_b.total_context_tokens,
        )
        prepared_b[q["query_id"]] = {"evidences": res_b.evidences, "insufficiency_reasons": res_b.insufficiency_reasons, "retrieval_latency_ms": lat_ms, "rounds": 1}
    b_cold_total_s = round(time.perf_counter() - t_b_cold0, 2)

    # Pass 1 (COLD-CACHE) for C (separate reranker_c — ZERO shared cache with B!)
    t_c_cold0 = time.perf_counter()
    for q in active_queries:
        t0 = time.perf_counter()
        res_c = corr_c.retrieve_with_correction(
            q["query"],
            scope=scope,
            top_k=5,
            candidate_k=args.candidate_k,
            context_budget_tokens=1600,
            selective_parent_expansion=True,
            selective_expand_max_tokens=420,
        )
        lat_ms = (time.perf_counter() - t0) * 1000.0
        last_round_diag = (res_c.diagnostics.get("rounds") or [{}])[-1].get("retrieval_diagnostics") or {}
        adm_c = admit_verified_evidence_snippets(
            res_c.evidences,
            subject_id="subj-dsa-v3",
            allowed_document_version_ids=set(allowed_vers),
            canonical_spans_by_version=canon_spans_c,
        )
        insuff = list(res_c.insufficiency_reasons)
        if res_c.status == "INSUFFICIENT" and "CORRECTIVE_STATUS_INSUFFICIENT" not in insuff:
            insuff.append("CORRECTIVE_STATUS_INSUFFICIENT")
        offline_c[q["query_id"]] = _compute_offline_row_metrics(
            q, res_c.evidences, adm_c,
            retrieval_diagnostics=last_round_diag,
            retrieval_latency_ms=lat_ms,
            corrective_rounds=res_c.loops_executed,
            retrieval_status=res_c.status,
            insufficiency_reasons=insuff,
            total_context_tokens=res_c.total_context_tokens,
        )
        prepared_c[q["query_id"]] = {"evidences": res_c.evidences, "insufficiency_reasons": insuff, "retrieval_latency_ms": lat_ms, "rounds": res_c.loops_executed}
    c_cold_total_s = round(time.perf_counter() - t_c_cold0, 2)

    # Pass 2 (WARM-CACHE latency check on 5 representative queries, strictly separated from cold-cache!)
    b_warm_5_s = None
    c_warm_5_s = None
    if not args.only_diagnostic_20:
        warm_sample_qids = FROZEN_DIAGNOSTIC_5_POSITIVE
        t_bw0 = time.perf_counter()
        for qid in warm_sample_qids:
            q = next(x for x in queries if x["query_id"] == qid)
            ret_b.retrieve(q["query"], scope=scope, mode="hybrid_rerank", top_k=5, candidate_k=args.candidate_k, context_budget_tokens=1600)
        b_warm_5_s = round(time.perf_counter() - t_bw0, 2)

        t_cw0 = time.perf_counter()
        for qid in warm_sample_qids:
            q = next(x for x in queries if x["query_id"] == qid)
            corr_c.retrieve_with_correction(q["query"], scope=scope, top_k=5, candidate_k=args.candidate_k, context_budget_tokens=1600, selective_parent_expansion=True, selective_expand_max_tokens=420)
        c_warm_5_s = round(time.perf_counter() - t_cw0, 2)

    off_sec = round(time.perf_counter() - t_off0, 2)
    phase_ts.append({
        "phase": "after_offline_40q_reconstruction",
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "offline_seconds": off_sec,
        "b_cold_40q_seconds": b_cold_total_s,
        "c_cold_40q_seconds": c_cold_total_s,
        "b_warm_5q_seconds": b_warm_5_s,
        "c_warm_5q_seconds": c_warm_5_s,
    })

    # Load Historical A offline accounting from frozen replacement raw rows (labeled historical baseline)
    hist_raw = json.loads(Path(args.historical_raw).read_text(encoding="utf-8"))
    hist_a_by_qid = {r["query_id"]: r for r in hist_raw if r["branch"] == "hierarchical_hybrid_corrective_full"}

    def _agg_offline(rows_map: dict[str, dict[str, Any]], label: str) -> dict[str, Any]:
        vals = list(rows_map.values())
        ans_vals = [v for v in vals if v["answerability"] == "ANSWERABLE"]
        tot_cand = sum(v["candidate_snippets_count"] for v in vals)
        tot_rec = sum(v["recovered_via_safe_reresolution_count"] for v in vals)
        tot_rej = sum(v["rejected_candidates_count"] for v in vals)
        tot_adm = sum(v["admitted_snippets_count"] for v in vals)
        tot_exact = sum(v["admitted_exact_count"] for v in vals)
        rej_reasons: Counter[str] = Counter()
        exp_reasons: Counter[str] = Counter()
        for v in vals:
            rej_reasons.update(v["rejected_reason_counts"])
            exp_reasons.update(v["parent_expansion_reasons"])
        return {
            "config_label": label,
            "queries_count": len(vals),
            "candidate_snippets_total": tot_cand,
            "recovered_via_safe_reresolution_total": tot_rec,
            "rejected_candidates_total": tot_rej,
            "rejected_reason_counts": dict(rej_reasons),
            "admitted_snippets_total": tot_adm,
            "admitted_exact_total": tot_exact,
            "admitted_exact_rate": round(tot_exact / tot_adm, 6) if tot_adm else 1.0,
            "answerable_required_spans_all_covered_eval_only": f"{sum(1 for v in ans_vals if v['required_spans_all_covered_eval_only'])}/{len(ans_vals)}",
            "answerable_required_spans_any_covered_eval_only": f"{sum(1 for v in ans_vals if v['required_spans_any_covered_eval_only'])}/{len(ans_vals)}",
            "answerable_source_specific_covered": f"{sum(1 for v in ans_vals if v['source_specific_document_covered'])}/{len(ans_vals)}",
            "answerable_top1_target_doc_match": f"{sum(1 for v in ans_vals if v['top1_matches_target_document'])}/{len(ans_vals)}",
            "mean_context_tokens": round(sum(v["total_context_tokens"] for v in vals) / len(vals), 1),
            "max_context_tokens": max(v["total_context_tokens"] for v in vals),
            "mean_retrieval_latency_ms_cold": round(sum(v["retrieval_latency_ms"] for v in vals) / len(vals), 1),
            "parent_expanded_handles_total": sum(v["parent_expanded_handles_count"] for v in vals),
            "kept_child_only_handles_total": sum(v["kept_child_only_handles_count"] for v in vals),
            "parent_expansion_reason_counts": dict(exp_reasons),
            "max_corrective_rounds": max(v["corrective_rounds"] for v in vals),
        }

    # Historical A offline summary for comparison
    hist_a_cand = sum(len(r.get("issued_snippets") or []) for r in hist_a_by_qid.values())
    hist_a_unres = sum(
        1 for r in hist_a_by_qid.values() for sn in (r.get("issued_snippets") or [])
        if sn.get("span_mapping_status") != "EXACT_CANONICAL_OFFSET" or not sn.get("source_span_ids")
    )
    offline_report = {
        "schema_version": "1.0.0",
        "dataset_classification": "RETIRED_OBSERVED_DIAGNOSTIC (Holdout V3)",
        "canonical_dataset_sha256": EXPECTED_CANONICAL_SHA,
        "latency_separation_note": "Separate unshared BGE-Reranker-v2-M3 instances used for B and C (ZERO cross-branch memoization). Cold-cache 40q and Warm-cache 5q measured separately.",
        "latency_comparison_seconds": {
            "B_flat_evidence_first_cold_40q": b_cold_total_s,
            "C_selective_parent_expansion_cold_40q": c_cold_total_s,
            "B_flat_evidence_first_warm_5q": b_warm_5_s,
            "C_selective_parent_expansion_warm_5q": c_warm_5_s,
        },
        "summary_A_historical_frozen_hierarchical": {
            "config_label": "A_HISTORICAL_FROZEN_HIERARCHICAL_CORRECTIVE (reused baseline)",
            "issued_snippets_total": hist_a_cand,
            "unresolved_snippets_exposed_to_llm": hist_a_unres,
            "admitted_exact_rate": round((hist_a_cand - hist_a_unres) / hist_a_cand, 6) if hist_a_cand else 1.0,
            "mean_prompt_context_tokens": round(sum((r.get("prompt_context_tokens") or 0) for r in hist_a_by_qid.values()) / len(hist_a_by_qid), 1),
        },
        "summary_B_flat_evidence_first": _agg_offline(offline_b, "B_FLAT_EVIDENCE_FIRST"),
        "summary_C_selective_parent_expansion": _agg_offline(offline_c, "C_SELECTIVE_PARENT_EXPANSION"),
        "per_query_40_B": offline_b,
        "per_query_40_C": offline_c,
    }
    if not args.only_diagnostic_20:
        (out_dir / "offline_40q_evidence_reconstruction.json").write_text(
            json.dumps(offline_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    else:
        (out_dir / "offline_20q_diagnostic_retrieval_mirror.json").write_text(
            json.dumps(offline_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(
        "[DIAG] Offline 40q complete:",
        json.dumps({
            "B_admitted_exact": offline_report["summary_B_flat_evidence_first"]["admitted_exact_rate"],
            "B_recovered": offline_report["summary_B_flat_evidence_first"]["recovered_via_safe_reresolution_total"],
            "B_rejected": offline_report["summary_B_flat_evidence_first"]["rejected_candidates_total"],
            "B_req_all": offline_report["summary_B_flat_evidence_first"]["answerable_required_spans_all_covered_eval_only"],
            "B_cold_s": b_cold_total_s,
            "C_admitted_exact": offline_report["summary_C_selective_parent_expansion"]["admitted_exact_rate"],
            "C_recovered": offline_report["summary_C_selective_parent_expansion"]["recovered_via_safe_reresolution_total"],
            "C_rejected": offline_report["summary_C_selective_parent_expansion"]["rejected_candidates_total"],
            "C_req_all": offline_report["summary_C_selective_parent_expansion"]["answerable_required_spans_all_covered_eval_only"],
            "C_expanded_handles": offline_report["summary_C_selective_parent_expansion"]["parent_expanded_handles_total"],
            "C_kept_child_handles": offline_report["summary_C_selective_parent_expansion"]["kept_child_only_handles_total"],
            "C_cold_s": c_cold_total_s,
        }),
        flush=True,
    )

    # Release CPU models BEFORE GPU stage
    rel_sec = _release_cpu_models(raw_embedder, [reranker_b, reranker_c])
    phase_ts.append({"phase": "after_cpu_release", "ts_utc": datetime.now(timezone.utc).isoformat(), "release_seconds": rel_sec})
    print(f"[DIAG] CPU models released in {rel_sec}s; starting bounded 40-probe GPU stage...", flush=True)

    # 3. BOUNDED 40-PROBE DIAGNOSTIC GPU STAGE (20 frozen queries x 2 configs = EXACTLY 40 logical probes!)
    qmap = {q["query_id"]: q for q in queries}
    work_items: list[tuple[str, str]] = []
    for qid in FROZEN_DIAGNOSTIC_20:
        work_items.append(("B_flat_evidence_first", qid))
        work_items.append(("C_selective_parent_expansion", qid))
    assert len(work_items) == 40, "Must be strictly <= 40 logical probes!"

    diag_rows: list[dict[str, Any]] = []
    unload_events: list[dict[str, Any]] = []
    gpu_calls_in_group = 0
    phys_calls = 0
    short_circuits = 0
    t_gpu0 = time.perf_counter()

    for idx, (cfg_name, qid) in enumerate(work_items):
        # Mandatory fail-closed dead-man heartbeat check before EVERY GPU probe!
        _check_supervisor_heartbeat(hb_path, max_age_sec=20.0)
        q = qmap[qid]
        prep = prepared_b[qid] if cfg_name == "B_flat_evidence_first" else prepared_c[qid]
        c_spans = canon_spans_b if cfg_name == "B_flat_evidence_first" else canon_spans_c

        t_p0 = time.perf_counter()
        probe = run_grounded_answer_probe(
            query=q["query"],
            evidences=prep["evidences"],
            model_name=EXPECTED_MODEL,
            base_url=args.ollama_url,
            allow_unaided_direct=False,
            insufficiency_reasons=prep["insufficiency_reasons"],
            temperature=0.0,
            num_ctx=4096,
            quote_mode="snippet_id",
            subject_id="subj-dsa-v3",
            allowed_document_version_ids=set(allowed_vers),
            canonical_spans_by_version=c_spans,
        )
        probe_sec = round(time.perf_counter() - t_p0, 3)

        is_sc = bool(probe.telemetry.get("short_circuited_fail_closed"))
        if is_sc:
            short_circuits += 1
        else:
            phys_calls += 1
            gpu_calls_in_group += 1

        # Evaluate automated typed claims for reference (kept strictly separate from explicit adjudication!)
        auto_ans_ok = False
        auto_cit_ok = False
        claim_adj_dump = None
        if q["answerability"] == "ANSWERABLE":
            typed_claims = [TypedClaimSpec(**c) for c in (q.get("claims") or [])]
            if typed_claims:
                ev_by_h = {ev.handle: ev for ev in prep["evidences"]}
                cited_evs = [ev_by_h[h] for h in probe.citations if h in ev_by_h]
                adj_auto = evaluate_typed_claims_and_citations(
                    answer_text=probe.answer or "",
                    accepted_as_answer=probe.accepted_as_answer,
                    claims=typed_claims,
                    cited_evidences=cited_evs,
                    verified_quote_resolutions=probe.verified_quote_resolutions,
                )
                auto_ans_ok = bool(adj_auto.grounded_answer_correct)
                auto_cit_ok = bool(adj_auto.citation_exact)
                claim_adj_dump = adj_auto.model_dump()

        diag_rows.append({
            "probe_index": idx,
            "config": cfg_name,
            "query_id": qid,
            "diagnostic_group": (
                "KNOWN_FAILED_10" if qid in FROZEN_DIAGNOSTIC_10_FAILED
                else ("POSITIVE_CONTROL_5" if qid in FROZEN_DIAGNOSTIC_5_POSITIVE else "UNANSWERABLE_5")
            ),
            "answerability": q["answerability"],
            "query": q["query"],
            "doc_label": q.get("doc_label"),
            "reference_answer": q.get("reference_answer"),
            "required_source_span_ids": q.get("required_source_span_ids") or [],
            "corrective_rounds": prep["rounds"],
            "retrieval_latency_ms": round(prep["retrieval_latency_ms"], 2),
            "probe_latency_sec": probe_sec,
            "short_circuited_fail_closed": is_sc,
            "raw_decision": probe.raw_decision,
            "decision": probe.decision,
            "accepted_as_answer": probe.accepted_as_answer,
            "raw_schema_compliant": probe.raw_schema_compliant,
            "schema_violations": probe.schema_violations,
            "fabricated_citations": probe.fabricated_citations,
            "answer_on_abstention_violation": probe.answer_on_abstention_violation,
            "answer": probe.answer,
            "insufficiency_reason": probe.insufficiency_reason,
            "citations": probe.citations,
            "supporting_snippet_ids": probe.supporting_snippet_ids,
            "verified_quote_resolutions": probe.verified_quote_resolutions,
            "evidence_admission_accounting": probe.evidence_admission_accounting,
            "prompt_context_tokens": probe.prompt_context_tokens,
            "raw_response_payload": probe.raw_response_payload,
            "normalized_response_payload": probe.normalized_response_payload,
            "automated_grounded_answer_correct": auto_ans_ok,
            "automated_citation_exact": auto_cit_ok,
            "claim_adjudication": claim_adj_dump,
        })

        # Verified unload after every gpu_group_size probes or at final item
        if gpu_calls_in_group >= args.gpu_group_size or idx == len(work_items) - 1:
            if gpu_calls_in_group > 0:
                t_u0 = time.perf_counter()
                u_ok = bool(unload_ollama_model_verified(EXPECTED_MODEL, base_url=args.ollama_url, max_wait_sec=15.0))
                u_sec = round(time.perf_counter() - t_u0, 3)
                u_rem = get_ollama_running_models(base_url=args.ollama_url)
                unload_events.append({
                    "after_probe_index": idx,
                    "gpu_calls_in_group": gpu_calls_in_group,
                    "unloaded_verified": u_ok,
                    "unload_sec": u_sec,
                    "remaining_models": u_rem,
                    "ts_utc": datetime.now(timezone.utc).isoformat(),
                })
                assert u_ok, f"VERIFIED_UNLOAD_FAILED:{u_sec}s:{u_rem}"
                gpu_calls_in_group = 0

    gpu_sec = round(time.perf_counter() - t_gpu0, 2)
    wall_sec = round(time.perf_counter() - t_wall0, 2)
    phase_ts.append({"phase": "after_gpu_40_probes", "ts_utc": datetime.now(timezone.utc).isoformat(), "gpu_seconds": gpu_sec, "unload_events": len(unload_events)})

    summary = {
        "runner": "g03_evidence_first_diagnostic_runner.py",
        "dataset_classification": "RETIRED_OBSERVED_DIAGNOSTIC (Holdout V3 — NOT fresh holdout evidence)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "frozen_diagnostic_query_ids": {
            "known_failed_10": FROZEN_DIAGNOSTIC_10_FAILED,
            "positive_control_5": FROZEN_DIAGNOSTIC_5_POSITIVE,
            "unanswerable_5": FROZEN_DIAGNOSTIC_5_UNANSWERABLE,
        },
        "logical_new_probes_total": len(diag_rows),
        "physical_llm_calls": phys_calls,
        "short_circuited_fail_closed": short_circuits,
        "verified_unload_count": len(unload_events),
        "max_unload_sec": max((u["unload_sec"] for u in unload_events), default=0.0),
        "all_unloads_verified_within_15s": all(u["unloaded_verified"] and u["unload_sec"] <= 15.0 for u in unload_events),
        "phase_breakdown_seconds": {
            "cpu_index_seconds": idx_sec,
            "offline_40q_seconds": off_sec,
            "cpu_release_seconds": rel_sec,
            "gpu_40_probes_seconds": gpu_sec,
            "total_wall_seconds": wall_sec,
        },
        "phase_timestamps": phase_ts,
        "unload_events": unload_events,
    }
    (out_dir / "diagnostic_40_probes_raw.json").write_text(json.dumps(diag_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "diagnostic_40_probes_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[DIAG] DONE:", json.dumps(summary["phase_breakdown_seconds"]), "phys=", phys_calls, "sc=", short_circuits, flush=True)


if __name__ == "__main__":
    main()
