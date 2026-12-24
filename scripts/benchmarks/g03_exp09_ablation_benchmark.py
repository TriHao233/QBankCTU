"""G03 EXP-09 Complete 7-Branch Ablation & Calibration/Holdout Runner.

Runs inside `QBankCTU-worker` (or host with mounted dataset) using:
- Real `BAAI/bge-m3` on CPU (pinned revision `5617a9f61b028005a4858fdac845db406aefb181`).
- Real `BAAI/bge-reranker-v2-m3` on CPU (pinned revision `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`).
- Real `qwen3.5:4b` on GPU via Ollama (`d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`),
  strictly observing G01 sequential CPU/GPU lifecycle & verified unload on exit.

Modes:
  --mode calibration    Runs Historical 105q retrieval + 10 historical answer diagnostics +
                        Calibration 20q (NEVER touches the 40 untouched holdout queries).
  --mode holdout_final  Runs ONCE on the frozen implementation across Historical 105q,
                        Historical 10 answer diagnostics, Calibration 20q, and Untouched Holdout 40q
                        (all 7 branches, same query IDs, same Qwen digest, same context budget).

Every attempt, error, timeout, and abstention is recorded in exact denominators with Wilson 95% CIs.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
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
from modules.rag.bm25 import tokenize_multilingual  # noqa: E402
from modules.rag.corrective import CorrectiveEvidenceRetriever  # noqa: E402
from modules.rag.eval_metrics import (  # noqa: E402
    TypedClaimSpec,
    _evaluate_rank_list,
    evaluate_typed_claims_and_citations,
    summarize_exp09_branch_metrics,
    wilson_ci_95,
)
from modules.rag.hybrid_v3 import (  # noqa: E402
    BgeM3CPUProvider,
    EvidenceReference,
    HybridRAGRetriever,
    RetrievalScope,
    run_grounded_answer_probe,
)
from modules.rag.parent_child import build_parent_child_chunks, estimate_token_count  # noqa: E402
from modules.rag.pgvector_store import compute_nfc_sha256  # noqa: E402
from modules.rag.reranker import BgeRerankerV2M3Provider  # noqa: E402
from g03_dataset_registry import (  # noqa: E402
    CALIBRATION_DOC_RELS,
    HOLDOUT_DOC_RELS,
    load_real_document,
)
from repair_cpu_v31 import EXTRA as HIST_HOLDOUT_EXTRA, HOLDOUT as HIST_HOLDOUT_PASSAGES  # noqa: E402
from run_cpu_rag_dedup_ocr_benchmarks import (  # noqa: E402
    RAG_PASSAGES,
    _build_105_queries,
    build_rag_document,
)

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

RETRIEVAL_BRANCHES: tuple[str, ...] = (
    "dense_only",
    "bm25_only",
    "hybrid_rrf_no_rerank",
    "hybrid_rrf_rerank_flat",
    "hierarchical_hybrid_corrective_full",
)


def _sample_resources() -> dict[str, Any]:
    out: dict[str, Any] = {"timestamp_utc": datetime.now(timezone.utc).isoformat()}
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        proc = psutil.Process(os.getpid())
        out["ram_available_mib"] = round(vm.available / (1024 * 1024), 1)
        out["ram_used_mib"] = round(vm.used / (1024 * 1024), 1)
        out["process_rss_mib"] = round(proc.memory_info().rss / (1024 * 1024), 1)
    except Exception:
        pass
    try:
        cp = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if cp.returncode == 0 and cp.stdout.strip():
            used, total = [float(x.strip()) for x in cp.stdout.strip().splitlines()[0].split(",")]
            out["vram_used_mib"] = used
            out["vram_total_mib"] = total
    except Exception:
        pass
    return out


def _norm_answer(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text or "").casefold()
    return " ".join(nfc.split())


def _check_required_facts(answer: str | None, required_facts: list[list[str]]) -> tuple[bool, list[list[str]]]:
    """Deprecated Run 1 substring helper — fail-closed (P0-G03-01).

    Replaced by `modules.rag.eval_metrics.evaluate_typed_claims_and_citations` in
    `scripts/benchmarks/g03_exp09_ablation_benchmark_v2.py`.
    """
    raise RuntimeError(
        "Legacy substring `_check_required_facts` is disabled (P0-G03-01). "
        "Use typed claims via `evaluate_typed_claims_and_citations` in g03_exp09_ablation_benchmark_v2.py."
    )


def _check_historical_answer(case_key: str, answer: str | None) -> bool:
    if not answer:
        return False
    norm = _norm_answer(answer)
    compact = re.sub(r"\s+", "", norm)
    return {
        "historical-0": "lifo" in compact and "o(1)" in compact,
        "historical-6": "queue" in compact or "hàngđợi" in compact,
        "heldout-0": "125" in compact and "cm" in compact,
        "heldout-1": "18" in compact and ("phút" in compact or "minute" in compact),
        "heldout-2": "9" in compact and ("min" in compact or "phút" in compact),
        "heldout-3": "6" in compact and ("reading" in compact or "giátrị" in compact or "mẫu" in compact or "lầnđo" in compact),
        "heldout-4": ("không" in compact or "no" in norm.split()) and ("cảnhbáo" in compact or "gửi" in compact or "nhậtký" in compact or "alert" in compact),
    }.get(case_key, False)


def _naive_retrieve(
    retriever: HybridRAGRetriever,
    query: str,
    scope: RetrievalScope,
    *,
    top_k: int = TOP_K,
    context_budget_tokens: int = CONTEXT_BUDGET_TOKENS,
) -> tuple[list[EvidenceReference], list[str], float]:
    """Simple flat word-overlap baseline (NO dense, NO BM25 IDF, NO RRF, NO rerank, NO parent expansion, NO quality filter)."""
    t0 = perf_counter()
    allowed = retriever._allowed_chunk_ids(scope)
    q_toks = {t for t in tokenize_multilingual(query, include_folded=True) if len(t) >= 2}
    scored: list[tuple[float, str]] = []
    for cid in sorted(allowed):
        ch = retriever._children[cid]
        c_toks = set(tokenize_multilingual(ch.content, include_folded=True))
        ov = len(q_toks & c_toks) / max(len(q_toks), 1)
        scored.append((ov, cid))
    scored.sort(key=lambda x: (-x[0], x[1]))
    top = scored[:top_k]
    evidences: list[EvidenceReference] = []
    used = 0
    for sc, cid in top:
        ch = retriever._children[cid]
        toks = estimate_token_count(ch.content)
        if evidences and used + toks > context_budget_tokens:
            break
        used += toks
        evidences.append(
            EvidenceReference(
                handle=f"E{len(evidences) + 1}",
                document_version_id=ch.document_version_id,
                block_id=ch.block_ids[0] if ch.block_ids else ch.chunk_id,
                chunk_id=ch.chunk_id,
                parent_chunk_id=ch.parent_chunk_id,
                source_span_ids=list(ch.source_span_ids),
                heading_path=list(ch.heading_path),
                page_numbers=list(ch.page_numbers),
                exact_source_text=ch.content,
                parent_context_text=None,
                content_hash=compute_nfc_sha256(ch.content),
                retrieval_score=round(float(sc), 6),
                token_count=toks,
                exact_quote=ch.content,
                section_locator=" > ".join(ch.heading_path),
            )
        )
    return evidences, [cid for _, cid in top], round((perf_counter() - t0) * 1000.0, 3)


def _run_branch_retrieval(
    branch: str,
    retriever: HybridRAGRetriever,
    crag: CorrectiveEvidenceRetriever,
    query: str,
    scope: RetrievalScope,
    *,
    top_k: int = TOP_K,
    context_budget_tokens: int = CONTEXT_BUDGET_TOKENS,
) -> dict[str, Any]:
    t0 = perf_counter()
    if branch == "direct_llm":
        return {
            "evidences": [],
            "ranked_chunk_ids": [],
            "status": "DIRECT_NO_RAG",
            "corrective_rounds": 0,
            "insufficiency_reasons": [],
            "retrieval_latency_ms": 0.0,
            "diagnostics": {},
        }
    if branch == "naive_rag":
        evs, ranked, ms = _naive_retrieve(
            retriever, query, scope, top_k=top_k, context_budget_tokens=context_budget_tokens
        )
        return {
            "evidences": evs,
            "ranked_chunk_ids": ranked,
            "status": "RETRIEVED",
            "corrective_rounds": 1,
            "insufficiency_reasons": [],
            "retrieval_latency_ms": ms,
            "diagnostics": {},
        }
    if branch == "hierarchical_hybrid_corrective_full":
        c_res = crag.retrieve_with_correction(
            query,
            scope=scope,
            top_k=top_k,
            context_budget_tokens=context_budget_tokens,
        )
        reasons = list(c_res.insufficiency_reasons)
        if c_res.status == "INSUFFICIENT" and "CORRECTIVE_STATUS_INSUFFICIENT" not in reasons:
            reasons.append("CORRECTIVE_STATUS_INSUFFICIENT")
        return {
            "evidences": c_res.evidences,
            "ranked_chunk_ids": c_res.ranked_chunk_ids,
            "status": c_res.status,
            "corrective_rounds": c_res.loops_executed,
            "insufficiency_reasons": reasons,
            "retrieval_latency_ms": round((perf_counter() - t0) * 1000.0, 3),
            "diagnostics": c_res.diagnostics,
            "queries_issued": c_res.queries_issued,
            "coverage_ratio": c_res.coverage_ratio,
        }

    mode_map = {
        "dense_only": "dense_only",
        "bm25_only": "bm25_only",
        "hybrid_rrf_no_rerank": "hybrid_rrf",
        "hybrid_rrf_rerank_flat": "hybrid_rerank",
    }
    r_res = retriever.retrieve(
        query,
        scope=scope,
        mode=mode_map[branch],  # type: ignore[arg-type]
        top_k=top_k,
        context_budget_tokens=context_budget_tokens,
    )
    return {
        "evidences": r_res.evidences,
        "ranked_chunk_ids": r_res.ranked_chunk_ids,
        "status": "RETRIEVED",
        "corrective_rounds": 1,
        "insufficiency_reasons": list(r_res.insufficiency_reasons),
        "retrieval_latency_ms": r_res.latency_ms,
        "diagnostics": r_res.diagnostics,
    }


def run_historical_replay_105(embedder: BgeM3CPUProvider, reranker: BgeRerankerV2M3Provider) -> dict[str, Any]:
    """Phase A: Replay 105 historical queries + 7 historical heldout retrieval queries across 5 retrieval branches."""
    answerable, negatives = _build_105_queries()
    frozen_105 = answerable + [(None, "", q) for q in negatives]
    assert len(frozen_105) == 105

    out: dict[str, Any] = {}
    for split_name, passages, queries in (
        ("historical_105", RAG_PASSAGES, frozen_105),
        ("historical_heldout_7", HIST_HOLDOUT_PASSAGES, HIST_HOLDOUT_EXTRA),
    ):
        ver = f"ver-{split_name}"
        doc = build_rag_document(passages, ver)
        scope = RetrievalScope(allowed_document_version_ids=[ver], subject_id="subj-hist")
        ret = HybridRAGRetriever(embedding_provider=embedder, reranker=reranker)
        ret.index_chunk_set(build_parent_child_chunks(doc), subject_id=scope.subject_id)
        crag = CorrectiveEvidenceRetriever(ret, max_loops=2)

        by_branch: dict[str, dict[str, Any]] = {
            b: {
                "pos_total": 0,
                "pos_target_hits_at_5": 0,
                "pos_sufficient": 0,
                "neg_total": 0,
                "neg_rejected": 0,
                "mrr_sum": 0.0,
                "latencies_ms": [],
                "rows": [],
            }
            for b in RETRIEVAL_BRANCHES
        }
        for idx, (target, lang, query) in enumerate(queries):
            req_pids = set(target.split("+")) if target else set()
            for branch in RETRIEVAL_BRANCHES:
                res = _run_branch_retrieval(branch, ret, crag, query, scope, top_k=5)
                evs: list[EvidenceReference] = res["evidences"]
                found_pids = [ev.exact_source_text.split("]")[0].lstrip("[") for ev in evs[:5]]
                st = by_branch[branch]
                st["latencies_ms"].append(res["retrieval_latency_ms"])
                if req_pids:
                    st["pos_total"] += 1
                    hit = req_pids <= set(found_pids)
                    if hit:
                        st["pos_target_hits_at_5"] += 1
                    if res["status"] == "SUFFICIENT":
                        st["pos_sufficient"] += 1
                    rr = 0.0
                    for r_i, pid in enumerate(found_pids, start=1):
                        if pid in req_pids:
                            rr = 1.0 / r_i
                            break
                    st["mrr_sum"] += rr
                else:
                    st["neg_total"] += 1
                    if branch == "hierarchical_hybrid_corrective_full":
                        if res["status"] != "SUFFICIENT":
                            st["neg_rejected"] += 1
                    elif not evs:
                        st["neg_rejected"] += 1
                st["rows"].append(
                    {
                        "index": idx,
                        "target": target,
                        "lang": lang,
                        "query": query,
                        "status": res["status"],
                        "top_pids": found_pids,
                        "top_reranker_score": max(
                            (e.reranker_score for e in evs if e.reranker_score is not None), default=None
                        ),
                        "loops": res["corrective_rounds"],
                    }
                )
        summary = {}
        for b, st in by_branch.items():
            summary[b] = {
                "pos_target_hits_at_5": wilson_ci_95(st["pos_target_hits_at_5"], st["pos_total"]),
                "pos_sufficient_rate": wilson_ci_95(st["pos_sufficient"], st["pos_total"])
                if b == "hierarchical_hybrid_corrective_full"
                else None,
                "neg_rejection_rate": wilson_ci_95(st["neg_rejected"], st["neg_total"]),
                "mrr": round(st["mrr_sum"] / max(st["pos_total"], 1), 4),
                "mean_latency_ms": round(sum(st["latencies_ms"]) / max(len(st["latencies_ms"]), 1), 2),
            }
        out[split_name] = {"summary": summary, "detailed_corrective": by_branch["hierarchical_hybrid_corrective_full"]["rows"]}
    return out


def prepare_split_retrieval_cache(
    *,
    split_name: str,
    doc_rels: tuple[str, ...],
    queries: list[dict[str, Any]],
    embedder: BgeM3CPUProvider,
    reranker: BgeRerankerV2M3Provider,
    dataset_root: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run ALL CPU embedding + retrieval + reranking FIRST, then allow full CPU model unload before Qwen GPU phase!"""
    t_index_start = perf_counter()
    ret = HybridRAGRetriever(embedding_provider=embedder, reranker=reranker)
    ver_ids: list[str] = []
    span_to_doc: dict[str, str] = {}
    for rel in doc_rels:
        _sha, ver_id, canon, cs = load_real_document(rel, dataset_root)
        ret.index_chunk_set(cs, subject_id=f"subj-{split_name}", parse_status="READY", is_revoked=False)
        ver_ids.append(ver_id)
        for sp in canon.source_spans:
            span_to_doc[sp.span_id] = ver_id
    index_sec = round(perf_counter() - t_index_start, 2)
    scope = RetrievalScope(allowed_document_version_ids=ver_ids, subject_id=f"subj-{split_name}")
    crag = CorrectiveEvidenceRetriever(ret, max_loops=2)

    prepared: list[dict[str, Any]] = []
    for q in queries:
        qid = q["query_id"]
        req_spans = set(q.get("required_source_span_ids") or [])
        for branch in BRANCHES:
            res = _run_branch_retrieval(branch, ret, crag, q["query"], scope, top_k=TOP_K)
            evs: list[EvidenceReference] = res["evidences"]
            # Evaluate retrieval metrics against ranked_chunk_ids (full top-5 eligible)
            ranked_spans = [
                set(ret._children[cid].source_span_ids)
                for cid in res["ranked_chunk_ids"][:5]
                if cid in ret._children
            ]
            rec, prec, rr, ndcg, ev_rec = _evaluate_rank_list(ranked_spans, req_spans, 5)
            prepared.append(
                {
                    "split": split_name,
                    "query_id": qid,
                    "branch": branch,
                    "query": q["query"],
                    "answerability": q["answerability"],
                    "category": q["category"],
                    "language": q["language"],
                    "doc_rel": q["doc_rel"],
                    "document_version_id": q["document_version_id"],
                    "required_source_span_ids": list(req_spans),
                    "required_facts": q.get("required_facts") or [],
                    "reference_answer": q.get("reference_answer"),
                    "retrieval_status": res["status"],
                    "corrective_rounds": res["corrective_rounds"],
                    "insufficiency_reasons": res["insufficiency_reasons"],
                    "retrieval_latency_ms": res["retrieval_latency_ms"],
                    "retrieval_hit_at_5": bool(rec >= 1.0) if req_spans else False,
                    "mrr": round(rr, 4),
                    "ndcg_at_5": round(ndcg, 4),
                    "evidence_recall": round(ev_rec, 4),
                    "ranked_chunk_ids": res["ranked_chunk_ids"][:5],
                    "evidences_serialized": [e.model_dump() for e in evs],
                    "top_reranker_score": max(
                        (e.reranker_score for e in evs if e.reranker_score is not None), default=None
                    ),
                }
            )
    meta = {
        "split": split_name,
        "docs_indexed": len(ver_ids),
        "total_children": len(ret._children),
        "total_parents": len(ret._parents),
        "index_seconds": index_sec,
        "reranker_provider": getattr(reranker, "active_provider", "unknown"),
        "embedding_provider": getattr(embedder, "provider_name", "unknown"),
    }
    return prepared, meta


def prepare_historical_answer_diagnostics(
    embedder: BgeM3CPUProvider,
    reranker: BgeRerankerV2M3Provider,
) -> list[dict[str, Any]]:
    """Prepare the 3 historical diagnostic queries (0, 6, 80) + 7 historical heldout queries across all 7 branches."""
    answerable, negatives = _build_105_queries()
    frozen_105 = answerable + [(None, "", q) for q in negatives]
    prepared: list[dict[str, Any]] = []
    for split_name, passages, raw_queries, keep_indices in (
        ("historical", RAG_PASSAGES, frozen_105, {0, 6, 80}),
        ("heldout", HIST_HOLDOUT_PASSAGES, HIST_HOLDOUT_EXTRA, set(range(len(HIST_HOLDOUT_EXTRA)))),
    ):
        ver = f"ver-diag-{split_name}"
        doc = build_rag_document(passages, ver)
        scope = RetrievalScope(allowed_document_version_ids=[ver], subject_id="subj-diag")
        ret = HybridRAGRetriever(embedding_provider=embedder, reranker=reranker)
        ret.index_chunk_set(build_parent_child_chunks(doc), subject_id=scope.subject_id)
        crag = CorrectiveEvidenceRetriever(ret, max_loops=2)
        for idx, (target, lang, query) in enumerate(raw_queries):
            if idx not in keep_indices:
                continue
            case_key = f"{split_name}-{idx}"
            req_pids = set(target.split("+")) if target else set()
            for branch in BRANCHES:
                res = _run_branch_retrieval(branch, ret, crag, query, scope, top_k=5)
                evs: list[EvidenceReference] = res["evidences"]
                prepared.append(
                    {
                        "case_key": case_key,
                        "split": split_name,
                        "branch": branch,
                        "query": query,
                        "expected_pids": sorted(req_pids),
                        "answerability": "ANSWERABLE" if req_pids else "UNANSWERABLE",
                        "retrieval_status": res["status"],
                        "corrective_rounds": res["corrective_rounds"],
                        "insufficiency_reasons": res["insufficiency_reasons"],
                        "retrieval_latency_ms": res["retrieval_latency_ms"],
                        "evidences_serialized": [e.model_dump() for e in evs],
                    }
                )
    return prepared


def execute_gpu_answer_probes(
    prepared_items: list[dict[str, Any]],
    *,
    ollama_url: str,
    is_historical_diag: bool = False,
) -> list[dict[str, Any]]:
    """Phase 2 (GPU-only after CPU models freed): execute Qwen3.5-4B strict grounded answer probes.

    Enforces G01 bounded GPU group unload every 10 physical GPU requests (P0-G03-04) and requires
    typed claims via `evaluate_typed_claims_and_citations` (P0-G03-01 / P0-G03-02).
    """
    results: list[dict[str, Any]] = []
    gpu_calls_in_group = 0
    for i, item in enumerate(prepared_items, start=1):
        evs = [EvidenceReference.model_validate(e) for e in item["evidences_serialized"]]
        ev_by_handle = {e.handle: e for e in evs}
        branch = item["branch"]
        t0 = perf_counter()
        err_name: str | None = None
        try:
            probe = run_grounded_answer_probe(
                query=item["query"],
                evidences=evs,
                model_name=MODEL_NAME,
                base_url=ollama_url,
                allow_unaided_direct=(branch == "direct_llm"),
                insufficiency_reasons=item.get("insufficiency_reasons"),
                temperature=0.0,
                num_ctx=4096,
            )
            elapsed = round(perf_counter() - t0, 3)
            decision = probe.decision
            answer = probe.answer
            citations = probe.citations
            raw_compliant = probe.raw_schema_compliant
            fab_cites = probe.fabricated_citations
            aoa = probe.answer_on_abstention_violation
            insuff_reason = probe.insufficiency_reason
            quotes = probe.supporting_quotes
            tel = probe.telemetry
            if not tel.get("short_circuited_fail_closed"):
                gpu_calls_in_group += 1
        except Exception as exc:
            elapsed = round(perf_counter() - t0, 3)
            err_name = f"{type(exc).__name__}: {str(exc)[:180]}"
            decision = "INSUFFICIENT_EVIDENCE"
            answer = None
            citations = []
            raw_compliant = False
            fab_cites = []
            aoa = False
            insuff_reason = err_name
            quotes = []
            tel = {}
            gpu_calls_in_group += 1

        if is_historical_diag:
            req_pids = set(item["expected_pids"])
            cited_pids = {
                ev_by_handle[h].exact_source_text.split("]")[0].lstrip("[")
                for h in citations
                if h in ev_by_handle
            }
            ans_ok = _check_historical_answer(item["case_key"], answer) if req_pids else False
            cite_ok = bool(citations) and cited_pids == req_pids and not fab_cites if req_pids else False
            missing_facts: list[Any] = []
        else:
            typed_claims_raw = item.get("claims") or item.get("typed_claims")
            if item["answerability"] == "ANSWERABLE":
                if not typed_claims_raw:
                    raise RuntimeError(
                        "P0-G03-01/02 fail-closed: manifest item lacks typed claims. "
                        "Use G03_FINAL_EVAL_DATASET_V2_MANIFEST.json with g03_exp09_ablation_benchmark_v2.py."
                    )
                claims = [TypedClaimSpec(**c) for c in typed_claims_raw]
                cited_evs = [ev_by_handle[h] for h in citations if h in ev_by_handle]
                adj = evaluate_typed_claims_and_citations(
                    answer_text=answer,
                    accepted_as_answer=bool(raw_compliant and decision == "ANSWER"),
                    claims=claims,
                    cited_evidences=cited_evs,
                )
                ans_ok = bool(adj.grounded_answer_correct)
                cite_ok = bool(adj.citation_exact)
                missing_facts = [
                    c.claim_id for c in adj.claim_results if c.verdict != "SUPPORTED"
                ]
            else:
                ans_ok = False
                cite_ok = False
                missing_facts = []

        if gpu_calls_in_group >= 10:
            unload_ollama_model_verified(MODEL_NAME, ollama_url, max_wait_sec=15.0)
            gpu_calls_in_group = 0

        rec = {
            **{k: v for k, v in item.items() if k != "evidences_serialized"},
            "context_handles": [e.handle for e in evs],
            "context_span_ids": [e.source_span_ids for e in evs],
            "context_content_hashes": {e.handle: e.content_hash for e in evs},
            "decision": decision,
            "answer": answer,
            "citations": citations,
            "supporting_quotes": quotes,
            "insufficiency_reason": insuff_reason,
            "raw_schema_compliant": raw_compliant,
            "fabricated_citations": fab_cites,
            "answer_on_abstention_violation": aoa,
            "grounded_answer_correct": ans_ok,
            "citation_exact": cite_ok,
            "missing_required_facts": missing_facts,
            "error": err_name,
            "latency_sec": elapsed,
            "telemetry_wall_ms": tel.get("wall_ms"),
            "short_circuited_fail_closed": bool(tel.get("short_circuited_fail_closed", False)),
        }
        results.append(rec)
        if i % 20 == 0 or i == len(prepared_items):
            print(
                f"  [GPU probe {i}/{len(prepared_items)}] {rec.get('query_id', rec.get('case_key'))} "
                f"branch={branch} dec={decision} ok={ans_ok} cite={cite_ok} err={err_name}",
                flush=True,
            )
    return results


class _MemoizedEmbedder:
    """Exact deterministic cache over BgeM3CPUProvider so identical queries/passages are not re-embedded across branches."""

    def __init__(self, inner: BgeM3CPUProvider) -> None:
        self._inner = inner
        self._cache: dict[str, list[float]] = {}
        self.provider_name = inner.provider_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        missing = [t for t in dict.fromkeys(texts) if t not in self._cache]
        if missing:
            vecs = self._inner.embed_texts(missing)
            for t, v in zip(missing, vecs, strict=True):
                self._cache[t] = v
        return [self._cache[t] for t in texts]


class _MemoizedReranker:
    """Exact deterministic cache over BgeRerankerV2M3Provider (zero change to scores, avoids redundant identical CPU calls)."""

    def __init__(self, inner: BgeRerankerV2M3Provider) -> None:
        self._inner = inner
        self._cache: dict[tuple[str, str], float] = {}

    @property
    def active_provider(self) -> str:
        return self._inner.active_provider

    def rerank(self, query: str, passages: list[str], top_k: int = 8) -> list[tuple[int, float]]:
        if not passages:
            return []
        missing_passages: list[str] = []
        seen_missing: set[str] = set()
        for p in passages:
            key = (query, p)
            if key not in self._cache and p not in seen_missing:
                seen_missing.add(p)
                missing_passages.append(p)
        if missing_passages:
            pairs = self._inner.rerank(query, missing_passages, top_k=len(missing_passages))
            for idx, sc in pairs:
                self._cache[(query, missing_passages[idx])] = float(sc)
        indexed = [(i, self._cache[(query, p)]) for i, p in enumerate(passages)]
        indexed.sort(key=lambda item: (-item[1], item[0]))
        return indexed[:top_k]


def main() -> None:
    try:
        import torch  # type: ignore

        torch.set_num_threads(8)
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="G03 EXP-09 7-Branch Ablation Runner")
    parser.add_argument("--mode", choices=["calibration", "holdout_only", "holdout_final"], required=True)
    parser.add_argument("--ollama-url", default=os.environ.get("V3_OLLAMA_URL", "http://127.0.0.1:11434"))
    parser.add_argument(
        "--dataset-root",
        default=os.environ.get("G03_DATASET_ROOT", r"D:\NCKH_DATASETS\expanded_real_documents"),
    )
    parser.add_argument(
        "--manifest-path",
        default=str(REPO_ROOT / "docs" / "v3" / "staged-review" / "G03" / "G03_FROZEN_DATASET_MANIFEST.json"),
    )
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset_root = Path(args.dataset_root)
    manifest = json.loads(Path(args.manifest_path).read_text(encoding="utf-8"))

    t_all = perf_counter()
    digest = get_ollama_model_digest(MODEL_NAME, args.ollama_url)
    if digest != EXPECTED_QWEN_DIGEST:
        raise RuntimeError(f"Qwen digest mismatch: expected {EXPECTED_QWEN_DIGEST}, got {digest}")

    resource_samples: list[dict[str, Any]] = [{"phase": "start", **_sample_resources()}]

    # =========================================================================
    # PHASE 1: CPU EMBEDDING + RETRIEVAL + RERANKING (ZERO GPU LLM RESIDENT!)
    # =========================================================================
    print(f"[G03 EXP-09] Starting CPU retrieval phase (mode={args.mode})...", flush=True)
    embedder = _MemoizedEmbedder(BgeM3CPUProvider(device="cpu", local_files_only=True))
    reranker = _MemoizedReranker(BgeRerankerV2M3Provider(device="cpu", local_files_only=True))

    hist_replay: dict[str, Any] | None = None
    hist_diag_prepared: list[dict[str, Any]] = []
    cal_prepared: list[dict[str, Any]] = []
    cal_meta: dict[str, Any] | None = None

    if args.mode in {"calibration", "holdout_final"}:
        hist_replay = run_historical_replay_105(embedder, reranker)
        print("[G03 EXP-09] Historical 105 + 7 retrieval replay complete.", flush=True)
        (out_dir / "exp09_historical_105_replay.json").write_text(
            json.dumps(hist_replay, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        hist_diag_prepared = prepare_historical_answer_diagnostics(embedder, reranker)
        print(f"[G03 EXP-09] Prepared {len(hist_diag_prepared)} historical diagnostic probe items.", flush=True)

        cal_queries = [q for q in manifest["queries"] if q["split"] == "calibration"]
        cal_prepared, cal_meta = prepare_split_retrieval_cache(
            split_name="calibration",
            doc_rels=CALIBRATION_DOC_RELS,
            queries=cal_queries,
            embedder=embedder,
            reranker=reranker,
            dataset_root=dataset_root,
        )
        print(f"[G03 EXP-09] Prepared {len(cal_prepared)} calibration items ({cal_meta}).", flush=True)

    holdout_prepared: list[dict[str, Any]] = []
    holdout_meta: dict[str, Any] | None = None
    if args.mode in {"holdout_only", "holdout_final"}:
        hld_queries = [q for q in manifest["queries"] if q["split"] == "holdout"]
        holdout_prepared, holdout_meta = prepare_split_retrieval_cache(
            split_name="holdout",
            doc_rels=HOLDOUT_DOC_RELS,
            queries=hld_queries,
            embedder=embedder,
            reranker=reranker,
            dataset_root=dataset_root,
        )
        print(f"[G03 EXP-09] Prepared {len(holdout_prepared)} UNTOUCHED HOLDOUT items ({holdout_meta}).", flush=True)

    resource_samples.append({"phase": "after_cpu_retrieval", **_sample_resources()})

    # Strictly release CPU models before loading Qwen on GPU (G01 sequential_stage_unload invariant!)
    del embedder
    del reranker
    gc.collect()
    try:
        import ctypes

        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    resource_samples.append({"phase": "after_cpu_release", **_sample_resources()})

    # =========================================================================
    # PHASE 2: GPU ANSWER PROBES (FIXED QWEN3.5-4B, SAME DIGEST & BUDGET)
    # =========================================================================
    hist_diag_results: list[dict[str, Any]] = []
    cal_results: list[dict[str, Any]] = []
    holdout_results: list[dict[str, Any]] = []
    try:
        if hist_diag_prepared:
            print("[G03 EXP-09] Running GPU probes: Historical Answer Diagnostics (70 calls)...", flush=True)
            hist_diag_results = execute_gpu_answer_probes(
                hist_diag_prepared, ollama_url=args.ollama_url, is_historical_diag=True
            )
            (out_dir / "exp09_historical_answer_diagnostics.json").write_text(
                json.dumps(hist_diag_results, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            resource_samples.append({"phase": "after_hist_diag_gpu", **_sample_resources()})

        if cal_prepared:
            print("[G03 EXP-09] Running GPU probes: Calibration 20q (140 calls)...", flush=True)
            cal_results = execute_gpu_answer_probes(cal_prepared, ollama_url=args.ollama_url)
            (out_dir / "exp09_calibration_20q_results.json").write_text(
                json.dumps(cal_results, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            resource_samples.append({"phase": "after_calibration_gpu", **_sample_resources()})

        if holdout_prepared:
            print("[G03 EXP-09] Running GPU probes: Untouched Holdout 40q (280 calls)...", flush=True)
            holdout_results = execute_gpu_answer_probes(holdout_prepared, ollama_url=args.ollama_url)
            (out_dir / "exp09_holdout_40q_results.json").write_text(
                json.dumps(holdout_results, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            resource_samples.append({"phase": "after_holdout_gpu", **_sample_resources()})
    finally:
        unloaded = unload_ollama_model_verified(MODEL_NAME, args.ollama_url)
        resource_samples.append({"phase": "after_gpu_unload", "unloaded_verified": unloaded, **_sample_resources()})
        print(f"[G03 EXP-09] Verified Qwen unload: {unloaded}", flush=True)

    # =========================================================================
    # PHASE 3: AGGREGATE METRICS & WILSON 95% CIs
    # =========================================================================
    def _agg_by_branch(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {b: summarize_exp09_branch_metrics([r for r in rows if r["branch"] == b]) for b in BRANCHES}

    summary_payload: dict[str, Any] = {
        "mode": args.mode,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_runtime_seconds": round(perf_counter() - t_all, 2),
        "runtime_budget_minutes": 40,
        "within_runtime_budget": (perf_counter() - t_all) <= 40 * 60,
        "model_name": MODEL_NAME,
        "model_digest": digest,
        "frozen_dataset_sha256": manifest["frozen_dataset_sha256"],
        "context_budget_tokens": CONTEXT_BUDGET_TOKENS,
        "resource_samples": resource_samples,
        "deferred_integration": {
            "item": "EXP-09_DOWNSTREAM_GENERATION_YIELD_ABLATION",
            "target_stage": "G06",
            "status": "DEFERRED_INTEGRATION",
        },
    }
    if hist_replay is not None:
        summary_payload["historical_105_retrieval_summary"] = hist_replay["historical_105"]["summary"]
        summary_payload["historical_7_retrieval_summary"] = hist_replay["historical_heldout_7"]["summary"]
    if hist_diag_results:
        hist_diag_all_pos = [r for r in hist_diag_results if r["answerability"] == "ANSWERABLE"]
        hist_diag_held_pos = [r for r in hist_diag_all_pos if r["split"] == "heldout"]
        summary_payload["historical_answer_diagnostics_by_branch"] = _agg_by_branch(hist_diag_results)
        summary_payload["historical_answer_diagnostics_corrective_comparison"] = {
            "previous_corrective_pos_valid": "1/7",
            "current_corrective_pos_valid": f"{sum(1 for r in hist_diag_all_pos if r['branch']=='hierarchical_hybrid_corrective_full' and r['decision']=='ANSWER' and r['grounded_answer_correct'] and r['citation_exact'] and r['raw_schema_compliant'])}/{sum(1 for r in hist_diag_all_pos if r['branch']=='hierarchical_hybrid_corrective_full')}",
            "previous_corrective_heldout_pos_valid": "0/5",
            "current_corrective_heldout_pos_valid": f"{sum(1 for r in hist_diag_held_pos if r['branch']=='hierarchical_hybrid_corrective_full' and r['decision']=='ANSWER' and r['grounded_answer_correct'] and r['citation_exact'] and r['raw_schema_compliant'])}/{sum(1 for r in hist_diag_held_pos if r['branch']=='hierarchical_hybrid_corrective_full')}",
        }
    if cal_results:
        summary_payload["calibration_20q_meta"] = cal_meta
        summary_payload["calibration_20q_by_branch"] = _agg_by_branch(cal_results)

    if holdout_results:
        hld_by_branch = _agg_by_branch(holdout_results)
        full_m = hld_by_branch["hierarchical_hybrid_corrective_full"]
        gates = {
            "exclusive_answer_vs_insufficient_schema_compliance": full_m["schema_compliance_rate"]["rate"] == 1.0,
            "holdout_answerable_recall_at_5_min_0_90": (full_m["retrieval_recall_at_5"]["rate"] or 0.0) >= 0.90,
            "holdout_grounded_answer_and_citation_accuracy_min_0_80": (
                full_m["grounded_answer_and_citation_accuracy"]["rate"] or 0.0
            )
            >= 0.80,
            "holdout_answerable_useful_answer_rate_min_0_80": (full_m["useful_answer_rate"]["rate"] or 0.0) >= 0.80,
            "holdout_unanswerable_abstention_rate_min_0_95": (full_m["strict_abstention_rate"]["rate"] or 0.0) >= 0.95,
            "fabricated_citation_or_answer_on_abstention_max_0": full_m["fabricated_or_answer_on_abstention_total"]
            == 0,
            "max_corrective_retrieval_rounds_le_2": full_m["max_corrective_rounds_observed"] <= 2,
        }
        summary_payload["holdout_40q_meta"] = holdout_meta
        summary_payload["holdout_40q_by_branch"] = hld_by_branch
        summary_payload["g03_holdout_threshold_checks"] = gates
        summary_payload["g03_all_holdout_thresholds_passed"] = all(gates.values())

    (out_dir / f"exp09_{args.mode}_summary.json").write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary_payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
