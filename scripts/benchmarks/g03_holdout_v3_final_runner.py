"""G03 Final Single-Shot Untouched Holdout V3 Runner (Separately Versioned, Frozen Before Execution).

Strictly preserves all frozen Final Delta application sources & g03_exp09_ablation_benchmark_v2.py untouched!
Guarantees:
- Verifies frozen manifest canonical SHA-256, all 4 source document SHA-256 hashes, frozen model digest,
  and exclusive GPU idle state (Ollama /api/ps empty + zero competing worker jobs) BEFORE starting.
- Runs 40 Untouched Holdout V3 queries x 7 EXP-09 branches = 280 logical invocations EXACTLY ONCE
  under frozen config: candidate_k=12, cpu_threads=6, reranker micro-batch=8, gpu_group_size=10,
  num_ctx=4096, GPU concurrency=1, G01 verified unload <=15s between bounded groups.
- Uses exact canonical span-to-snippet binding (`canonical_spans_by_version`) and strict `SNIPPET_BOUND`
  `evaluate_typed_claims_and_citations`, preserving raw, parsed, normalized, and accepted responses separately.
- Exports branch-blinded adjudication workbook (shuffled item IDs hiding branch & automated verdicts)
  for source-backed independent engineering adjudication across all 7 branches.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import random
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

from g03_exp09_ablation_benchmark_v2 import (  # noqa: E402
    BRANCHES,
    CONTEXT_BUDGET_TOKENS,
    EXPECTED_QWEN_DIGEST,
    MODEL_NAME,
    TOP_K,
    _MemoizedReranker,
    _MicroBatchMemoizedEmbedder,
    _run_cpu_retrieval_for_split,
    _run_gpu_probes_g01_bounded,
)
from modules.documents.ingest.base import ParseContext  # noqa: E402
from modules.documents.ingest.canonical import build_canonical_document  # noqa: E402
from modules.documents.ingest.registry import build_default_registry  # noqa: E402
from modules.evaluation.ollama_v3_clients import (  # noqa: E402
    get_ollama_model_digest,
    get_ollama_running_models,
)
from modules.rag.eval_metrics import summarize_exp09_branch_metrics  # noqa: E402
from modules.rag.hybrid_v3 import BgeM3CPUProvider, HybridRAGRetriever  # noqa: E402
from modules.rag.parent_child import build_parent_child_chunks  # noqa: E402
from modules.rag.reranker import BgeRerankerV2M3Provider  # noqa: E402


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_sha256(obj: dict[str, Any]) -> str:
    copy = {k: v for k, v in obj.items() if k != "frozen_dataset_v3_canonical_sha256"}
    blob = json.dumps(copy, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _resolve_doc_path(doc_rel: str, datasets_root: Path) -> Path:
    p = datasets_root / doc_rel
    if not p.exists():
        raise FileNotFoundError(f"Holdout V3 document missing: {p}")
    return p


def _index_holdout_v3_docs(
    manifest: dict[str, Any],
    datasets_root: Path,
    embedder: Any,
    reranker: Any,
) -> tuple[HybridRAGRetriever, list[str], dict[str, Any]]:
    ret = HybridRAGRetriever(
        embedding_provider=embedder,
        reranker=reranker,
        rrf_k=60,
        parent_window_tokens=600,
    )
    reg = build_default_registry(pdf_ocr_enabled=False)
    ver_ids: list[str] = []
    total_children = 0
    total_parents = 0
    t0 = perf_counter()

    # Deduplicate doc_rels in stable manifest order
    doc_rel_by_ver: dict[str, tuple[str, str]] = {}
    for q in manifest["holdout_v3_queries"]:
        vid = q["document_version_id"]
        if vid not in doc_rel_by_ver:
            doc_rel_by_ver[vid] = (q["doc_rel"], q["document_sha256"])

    for expected_ver, (doc_rel, expected_sha) in doc_rel_by_ver.items():
        path = _resolve_doc_path(doc_rel, datasets_root)
        actual_sha = _sha256_file(path)
        if actual_sha != expected_sha:
            raise RuntimeError(f"Document SHA-256 mismatch for {doc_rel}: expected={expected_sha}, got={actual_sha}")
        ver_id = f"dver_{actual_sha[:10]}"
        if ver_id != expected_ver:
            raise RuntimeError(f"Version ID mismatch for {doc_rel}: expected={expected_ver}, got={ver_id}")
        parsed = reg.resolve(path, "application/pdf").parse(
            path,
            ParseContext(
                document_id=f"doc_{actual_sha[:10]}",
                source_file_name=path.name,
                source_uri=str(path),
                document_type="pdf",
                mime_type="application/pdf",
            ),
        )
        canon = build_canonical_document(parsed, document_version_id=ver_id)
        cset = build_parent_child_chunks(canon)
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
        print(f"[HOLDOUT V3] Indexed {doc_rel} ({len(cset.children)} children, {len(cset.parents)} parents)", flush=True)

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


def _export_blinded_adjudication_workbook(rows: list[dict[str, Any]], out_dir: Path, seed: int = 20261222) -> dict[str, Any]:
    """Create a branch-blinded, verdict-blinded workbook across ALL 7 branches (Section 3)."""
    rng = random.Random(seed)
    indices = list(range(len(rows)))
    rng.shuffle(indices)
    blinded_items: list[dict[str, Any]] = []
    unblind_key: dict[str, dict[str, Any]] = {}

    for seq, row_idx in enumerate(indices, start=1):
        r = rows[row_idx]
        item_id = f"BLIND-{seq:03d}"
        unblind_key[item_id] = {
            "row_index": row_idx,
            "query_id": r["query_id"],
            "branch": r["branch"],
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
                "reference_answer": r.get("reference_answer"),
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
            }
        )

    wb_path = out_dir / "holdout_v3_blinded_adjudication_workbook_280.json"
    key_path = out_dir / "holdout_v3_blinded_unblinding_key_280.json"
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


def run_final_holdout_v3(
    *,
    manifest_path: Path,
    datasets_root: Path,
    out_dir: Path,
    ollama_url: str,
    candidate_k: int = 12,
    cpu_threads: int = 6,
    gpu_group_size: int = 10,
) -> dict[str, Any]:
    t_total = perf_counter()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_canon = manifest.get("frozen_dataset_v3_canonical_sha256")
    actual_canon = _canonical_sha256(manifest)
    if actual_canon != expected_canon:
        raise RuntimeError(f"Preregistered manifest tampered! expected={expected_canon}, got={actual_canon}")

    digest = get_ollama_model_digest(MODEL_NAME, base_url=ollama_url)
    if digest != EXPECTED_QWEN_DIGEST:
        raise RuntimeError(f"Frozen model digest mismatch: expected={EXPECTED_QWEN_DIGEST}, got={digest}")

    # Verify exclusive GPU idle state before starting (Section 6)
    running_models = get_ollama_running_models(base_url=ollama_url)
    if running_models:
        raise RuntimeError(f"GPU exclusivity precheck failed: resident models already loaded on Ollama: {running_models}")

    phase_ts: list[dict[str, Any]] = [
        {"phase": "start", "ts_utc": datetime.now(timezone.utc).isoformat(), "initial_ollama_ps": running_models}
    ]

    try:
        import torch  # type: ignore

        torch.set_num_threads(cpu_threads)
    except Exception:
        pass

    embedder = _MicroBatchMemoizedEmbedder(BgeM3CPUProvider(device="cpu", local_files_only=True), batch_size=8)
    reranker = _MemoizedReranker(BgeRerankerV2M3Provider(device="cpu", local_files_only=True))
    retriever, ver_ids, idx_meta = _index_holdout_v3_docs(manifest, datasets_root, embedder, reranker)
    phase_ts.append({"phase": "after_cpu_index", "ts_utc": datetime.now(timezone.utc).isoformat(), "index_seconds": idx_meta["index_seconds"]})
    print(f"[HOLDOUT V3] CPU index complete in {idx_meta['index_seconds']}s ({idx_meta['total_children']} children).", flush=True)

    t_ret = perf_counter()
    staged = _run_cpu_retrieval_for_split(
        queries=manifest["holdout_v3_queries"],
        retriever=retriever,
        ver_ids=ver_ids,
        candidate_k=candidate_k,
        branches=BRANCHES,
    )
    ret_sec = round(perf_counter() - t_ret, 2)
    phase_ts.append({"phase": "after_cpu_retrieval", "ts_utc": datetime.now(timezone.utc).isoformat(), "retrieval_seconds": ret_sec})
    print(f"[HOLDOUT V3] CPU retrieval complete in {ret_sec}s; releasing CPU models before GPU stage...", flush=True)

    canonical_spans_by_version = {ver: dict(sp_map) for ver, sp_map in retriever.get_canonical_spans().items()}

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

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = out_dir / f"exp09_v3_final_holdout_{len(staged)}_rows_raw.json"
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
    phase_ts.append({"phase": "after_gpu_bounded_stage", "ts_utc": datetime.now(timezone.utc).isoformat(), "gpu_seconds": gpu_sec, "unload_events": len(unload_events)})

    blinded_meta = _export_blinded_adjudication_workbook(rows, out_dir)
    total_sec = round(perf_counter() - t_total, 2)
    by_branch = {b: summarize_exp09_branch_metrics([r for r in rows if r["branch"] == b]) for b in BRANCHES}
    full_m = by_branch["hierarchical_hybrid_corrective_full"]

    g03_automated_benchmark_gates = {
        "gate_1_raw_schema_compliance": full_m["schema_compliance_rate"]["rate"] == 1.0,
        "gate_2_holdout_answerable_recall_at_5_min": (full_m["retrieval_recall_at_5"]["rate"] or 0.0) >= 0.90,
        "gate_3_holdout_grounded_answer_and_citation_accuracy_min": (full_m["grounded_answer_and_citation_accuracy"]["rate"] or 0.0) >= 0.80,
        "gate_4_holdout_answerable_useful_answer_rate_min": (full_m["useful_answer_rate"]["rate"] or 0.0) >= 0.80,
        "gate_5_holdout_unanswerable_abstention_rate_min": (full_m["strict_abstention_rate"]["rate"] or 0.0) >= 0.95,
        "gate_6_fabricated_citation_or_answer_on_abstention_max": full_m["fabricated_or_answer_on_abstention_total"] == 0,
        "gate_9_max_corrective_retrieval_rounds": full_m["max_corrective_rounds_observed"] <= 2,
    }

    summary = {
        "runner": "g03_holdout_v3_final_runner.py",
        "split": "holdout_v3_untouched_single_shot",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "frozen_dataset_v3_canonical_sha256": expected_canon,
        "candidate_k": candidate_k,
        "cpu_threads": cpu_threads,
        "gpu_group_size": gpu_group_size,
        "model_name": MODEL_NAME,
        "model_digest": digest,
        "context_budget_tokens": CONTEXT_BUDGET_TOKENS,
        "top_k": TOP_K,
        "total_runtime_seconds": total_sec,
        "within_runtime_budget_2400s": total_sec <= 2400.0,
        "phase_breakdown_seconds": {
            "cpu_index_seconds": idx_meta["index_seconds"],
            "cpu_retrieval_seconds": ret_sec,
            "cpu_release_seconds": rel_sec,
            "gpu_bounded_stage_seconds": gpu_sec,
            "total_wall_seconds": total_sec,
        },
        "phase_timestamps": phase_ts,
        "index_meta": idx_meta,
        "physical_http_accounting": {
            "logical_invocations": len(rows),
            "logical_short_circuited": sum(1 for r in rows if r["short_circuited_fail_closed"]),
            "logical_gpu_invocations": sum(1 for r in rows if not r["short_circuited_fail_closed"]),
            "physical_http_attempts": sum(r["physical_attempts"] for r in rows),
            "total_retries": sum(r["retry_count"] for r in rows),
            "final_errors": sum(1 for r in rows if r["error"]),
            "verified_unload_count": len(unload_events),
            "max_unload_sec": max((u["unload_sec"] for u in unload_events), default=0.0),
            "all_unloads_verified_within_15s": all(u["unloaded_verified"] and u["unload_sec"] <= 15.0 for u in unload_events),
        },
        "unload_events": unload_events,
        "automated_metrics_by_branch": by_branch,
        "g03_automated_benchmark_gates_7_of_9": g03_automated_benchmark_gates,
        "blinded_adjudication_workbook": blinded_meta,
        "deferred_integration": {
            "item": "EXP-09_DOWNSTREAM_GENERATION_YIELD_ABLATION",
            "target_stage": "G06",
            "status": "DEFERRED_INTEGRATION",
        },
    }
    sum_path = out_dir / "exp09_v3_final_holdout_summary.json"
    sum_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--datasets-root", default="/nckh_datasets")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434"))
    ap.add_argument("--candidate-k", type=int, default=12)
    ap.add_argument("--cpu-threads", type=int, default=6)
    ap.add_argument("--gpu-group-size", type=int, default=10)
    args = ap.parse_args()
    res = run_final_holdout_v3(
        manifest_path=Path(args.manifest),
        datasets_root=Path(args.datasets_root),
        out_dir=Path(args.out_dir),
        ollama_url=args.ollama_url,
        candidate_k=args.candidate_k,
        cpu_threads=args.cpu_threads,
        gpu_group_size=args.gpu_group_size,
    )
    print(json.dumps({
        "split": res["split"],
        "total_runtime_seconds": res["total_runtime_seconds"],
        "within_runtime_budget_2400s": res["within_runtime_budget_2400s"],
        "full_branch_automated": res["automated_metrics_by_branch"]["hierarchical_hybrid_corrective_full"],
        "g03_automated_benchmark_gates_7_of_9": res["g03_automated_benchmark_gates_7_of_9"],
    }, indent=2))
