"""CRAG-inspired Bounded Corrective Evidence Retrieval (Section 11.3 / Yan et al., 2024).

Design invariants:
- Strictly bounded by `max_loops` (default 2) so retrieval never enters an infinite loop.
- Operates strictly within the caller's authorized `RetrievalScope`.
- Distinguishes four explicit epistemic outcomes:
    * SUFFICIENT     — grounded evidence covers core claim terms without polarity contradiction.
    * INSUFFICIENT   — evidence not found or incomplete within authorized scope.
    * CONTRADICTORY  — evidence explicitly contradicts the claim (e.g., negated polarity / mismatched numeric value).
    * UNRESOLVED     — conflicting partial signals or budget exhausted with ambiguous support.
- NEVER equates missing evidence (`INSUFFICIENT`) with factual falsity (`CONTRADICTED`).
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from modules.rag.bm25 import fold_vietnamese, tokenize_multilingual
from modules.rag.hybrid_v3 import EvidenceReference, HybridRAGRetriever, RetrievalScope

CorrectiveStatus = Literal["SUFFICIENT", "INSUFFICIENT", "CONTRADICTORY", "UNRESOLVED"]

_STOPWORDS = frozenset(
    {
        "cua", "la", "va", "cac", "trong", "cho", "voi", "mot", "nhung", "duoc", "khi", "theo",
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has",
        "not", "khong", "phai", "nao", "sau", "day", "ve", "co", "den", "tu",
    }
)
_NEGATION_RE = re.compile(
    r"\b(?:không\s+phải|không\s+được|không\s+có|không\s+bao\s+giờ|chưa\s+từng|ngược\s+lại|"
    r"is\s+not|are\s+not|cannot|never|does\s+not|do\s+not|false|sai)\b",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


class CorrectiveRetrievalResult(BaseModel):
    claim: str
    status: CorrectiveStatus
    loops_executed: int = Field(ge=1)
    queries_issued: list[str] = Field(default_factory=list)
    evidences: list[EvidenceReference] = Field(default_factory=list)
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    missing_terms: list[str] = Field(default_factory=list)
    contradiction_notes: list[str] = Field(default_factory=list)
    ranked_chunk_ids: list[str] = Field(default_factory=list)
    total_context_tokens: int = 0


def _content_terms(text: str) -> list[str]:
    raw = tokenize_multilingual(text, include_folded=False)
    terms: list[str] = []
    seen: set[str] = set()
    for tok in raw:
        folded = fold_vietnamese(tok)
        if len(folded) < 2 or folded in _STOPWORDS:
            continue
        if folded not in seen:
            seen.add(folded)
            terms.append(folded)
    return terms


def _assess_evidence(
    claim: str,
    evidences: list[EvidenceReference],
    *,
    sufficiency_threshold: float = 0.55,
) -> tuple[CorrectiveStatus, float, list[str], list[str]]:
    claim_terms = _content_terms(claim)
    if not evidences:
        return "INSUFFICIENT", 0.0, claim_terms, []

    combined_text = "\n".join(e.parent_context_text or e.exact_source_text for e in evidences)
    evidence_terms = set(_content_terms(combined_text))
    matched = [t for t in claim_terms if t in evidence_terms]
    missing = [t for t in claim_terms if t not in evidence_terms]
    coverage = round(len(matched) / max(len(claim_terms), 1), 4)

    contradictions: list[str] = []
    claim_negated = bool(_NEGATION_RE.search(claim))
    claim_nums = set(_NUMBER_RE.findall(claim))

    # Check high-overlap evidence passages for explicit polarity or numeric contradiction
    for ev in evidences:
        ev_text = ev.exact_source_text
        ev_terms = set(_content_terms(ev_text))
        overlap = len([t for t in claim_terms if t in ev_terms]) / max(len(claim_terms), 1)
        if overlap < 0.45:
            continue
        ev_negated = bool(_NEGATION_RE.search(ev_text))
        if claim_negated != ev_negated and overlap >= 0.55:
            contradictions.append(
                f"Polarity mismatch between claim and {ev.handle} (overlap={overlap:.2f})."
            )
        if claim_nums:
            ev_nums = set(_NUMBER_RE.findall(ev_text))
            if ev_nums and not claim_nums.intersection(ev_nums) and overlap >= 0.50:
                contradictions.append(
                    f"Numeric mismatch between claim ({sorted(claim_nums)}) and {ev.handle} ({sorted(ev_nums)})."
                )

    if contradictions:
        # If multiple evidences disagree internally or coverage is partial, surface CONTRADICTORY
        return "CONTRADICTORY", coverage, missing, contradictions
    if coverage >= sufficiency_threshold:
        return "SUFFICIENT", coverage, missing, []
    if coverage >= 0.25:
        return "UNRESOLVED", coverage, missing, []
    return "INSUFFICIENT", coverage, missing, []


class CorrectiveEvidenceRetriever:
    """Bounded corrective retrieval loop wrapping HybridRAGRetriever (max_loops <= 2)."""

    def __init__(
        self,
        retriever: HybridRAGRetriever,
        *,
        max_loops: int = 2,
        sufficiency_threshold: float = 0.55,
    ) -> None:
        self.retriever = retriever
        self.max_loops = max(1, min(3, max_loops))
        self.sufficiency_threshold = sufficiency_threshold

    def retrieve_with_correction(
        self,
        claim: str,
        *,
        scope: RetrievalScope,
        top_k: int = 5,
        context_budget_tokens: int = 2400,
    ) -> CorrectiveRetrievalResult:
        queries_issued: list[str] = []
        accumulated_by_chunk: dict[str, EvidenceReference] = {}
        ranked_order: list[str] = []
        current_query = claim.strip()

        status: CorrectiveStatus = "INSUFFICIENT"
        coverage = 0.0
        missing: list[str] = []
        contradictions: list[str] = []
        loops_executed = 0

        for loop_idx in range(1, self.max_loops + 1):
            loops_executed = loop_idx
            queries_issued.append(current_query)
            res = self.retriever.retrieve(
                current_query,
                scope=scope,
                mode="hierarchical_hybrid",
                top_k=top_k,
                context_budget_tokens=context_budget_tokens,
            )
            for ev in res.evidences:
                if ev.chunk_id not in accumulated_by_chunk:
                    accumulated_by_chunk[ev.chunk_id] = ev
                    ranked_order.append(ev.chunk_id)

            # Re-number handles sequentially E1..En within context budget
            merged: list[EvidenceReference] = []
            used_tokens = 0
            for cid in ranked_order:
                ev = accumulated_by_chunk[cid]
                if merged and used_tokens + ev.token_count > context_budget_tokens:
                    break
                used_tokens += ev.token_count
                merged.append(ev.model_copy(update={"handle": f"E{len(merged) + 1}"}))

            status, coverage, missing, contradictions = _assess_evidence(
                claim, merged, sufficiency_threshold=self.sufficiency_threshold
            )
            if status in {"SUFFICIENT", "CONTRADICTORY"}:
                return CorrectiveRetrievalResult(
                    claim=claim,
                    status=status,
                    loops_executed=loops_executed,
                    queries_issued=queries_issued,
                    evidences=merged,
                    coverage_ratio=coverage,
                    missing_terms=missing,
                    contradiction_notes=contradictions,
                    ranked_chunk_ids=ranked_order,
                    total_context_tokens=used_tokens,
                )

            if not missing or loop_idx == self.max_loops:
                break

            # Construct targeted follow-up query focusing on uncovered terms
            current_query = " ".join(missing[:8])

        final_evidences: list[EvidenceReference] = []
        used_tokens = 0
        for cid in ranked_order:
            ev = accumulated_by_chunk[cid]
            if final_evidences and used_tokens + ev.token_count > context_budget_tokens:
                break
            used_tokens += ev.token_count
            final_evidences.append(ev.model_copy(update={"handle": f"E{len(final_evidences) + 1}"}))

        return CorrectiveRetrievalResult(
            claim=claim,
            status=status,
            loops_executed=loops_executed,
            queries_issued=queries_issued,
            evidences=final_evidences,
            coverage_ratio=coverage,
            missing_terms=missing,
            contradiction_notes=contradictions,
            ranked_chunk_ids=ranked_order,
            total_context_tokens=used_tokens,
        )
