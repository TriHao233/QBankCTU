"""Pure-Python V3 Retrieval Ablation Metrics (Recall@K, Precision@K, MRR, nDCG@K, Evidence Recall)."""
from __future__ import annotations

from dataclasses import dataclass
import math
import time
from typing import Sequence

from modules.rag.corrective import CorrectiveEvidenceRetriever
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope


@dataclass(frozen=True)
class LabeledRetrievalQuery:
    query_id: str
    query: str
    relevant_span_ids: list[str]
    scope: RetrievalScope


@dataclass(frozen=True)
class RetrievalAblationRow:
    mode: str
    queries: int
    recall_at_k: float
    precision_at_k: float
    mrr: float
    ndcg_at_k: float
    evidence_recall: float
    mean_latency_ms: float


def _evaluate_rank_list(retrieved_span_sets: list[set[str]], relevant: set[str], k: int) -> tuple[float, float, float, float, float]:
    top = retrieved_span_sets[:k]
    if not relevant:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    hits = [1 if bool(spans & relevant) else 0 for spans in top]
    found_spans: set[str] = set()
    for spans in top:
        found_spans.update(spans & relevant)
    evidence_recall = len(found_spans) / len(relevant)
    recall = 1.0 if any(hits) else 0.0
    precision = sum(hits) / max(len(top), 1)
    rr = 0.0
    for idx, h in enumerate(hits, start=1):
        if h:
            rr = 1.0 / idx
            break
    dcg = sum(h / math.log2(idx + 1) for idx, h in enumerate(hits, start=1))
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0
    return recall, precision, rr, ndcg, evidence_recall


def run_retrieval_ablation(
    retriever: HybridRAGRetriever,
    queries: Sequence[LabeledRetrievalQuery],
    *,
    k: int = 3,
) -> list[RetrievalAblationRow]:
    modes = [
        "dense_only",
        "bm25_only",
        "hybrid_rrf",
        "hybrid_rerank",
        "hierarchical_hybrid",
        "hierarchical_hybrid_crag",
    ]
    crag = CorrectiveEvidenceRetriever(retriever, max_loops=2)
    rows: list[RetrievalAblationRow] = []

    for mode_name in modes:
        recalls, precs, mrrs, ndcgs, ev_recs, lats = [], [], [], [], [], []
        for q in queries:
            t0 = time.perf_counter()
            if mode_name == "hierarchical_hybrid_crag":
                crag_res = crag.retrieve_with_correction(q.query, scope=q.scope)
                ev_list = crag_res.evidences
            else:
                res = retriever.retrieve(q.query, scope=q.scope, mode=mode_name, top_k=k)  # type: ignore[arg-type]
                ev_list = res.evidences
            lats.append((time.perf_counter() - t0) * 1000.0)
            span_sets = [set(ev.source_span_ids) for ev in ev_list]
            rec, prec, rr, ndcg, ev_r = _evaluate_rank_list(span_sets, set(q.relevant_span_ids), k)
            recalls.append(rec)
            precs.append(prec)
            mrrs.append(rr)
            ndcgs.append(ndcg)
            ev_recs.append(ev_r)

        n = max(len(queries), 1)
        rows.append(
            RetrievalAblationRow(
                mode=mode_name,
                queries=len(queries),
                recall_at_k=round(sum(recalls) / n, 4),
                precision_at_k=round(sum(precs) / n, 4),
                mrr=round(sum(mrrs) / n, 4),
                ndcg_at_k=round(sum(ndcgs) / n, 4),
                evidence_recall=round(sum(ev_recs) / n, 4),
                mean_latency_ms=round(sum(lats) / n, 2),
            )
        )
    return rows
