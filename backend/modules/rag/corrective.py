"""CRAG-inspired Bounded Corrective Evidence Retrieval (Section 11.3 / Yan et al., 2024 / G03).

Design invariants:
- Strictly bounded by `max_loops <= 2` (hard cap from ENGINEERING_PROTOCOLS.json) so retrieval
  never enters an unbounded loop.
- Operates strictly within the caller's authorized `RetrievalScope`.
- Distinguishes four explicit epistemic outcomes:
    * SUFFICIENT     — grounded evidence supports answering/verifying the query/claim without
                       polarity/numeric contradiction or unverifiable flattened-table cells.
    * INSUFFICIENT   — evidence not found, degenerate/noise-only, or unanswerable in scope.
    * CONTRADICTORY  — evidence explicitly contradicts the claim (negated polarity / mismatched numeric value).
    * UNRESOLVED     — conflicting partial signals or budget exhausted with ambiguous support.
- NEVER equates missing evidence (`INSUFFICIENT`) with factual falsity (`CONTRADICTED`).
- NEVER relies solely on brittle monolingual lexical overlap when neural `BAAI/bge-reranker-v2-m3`
  is active (fixes cross-lingual EN->VI and morphological false-abstention bugs).
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from modules.rag.bm25 import fold_vietnamese, tokenize_multilingual
from modules.rag.hybrid_v3 import (
    ContextPolicy,
    EvidenceReference,
    HybridRAGRetriever,
    RetrievalScope,
    is_cell_specific_table_query,
    resolve_context_policy,
)

CorrectiveStatus = Literal["SUFFICIENT", "INSUFFICIENT", "CONTRADICTORY", "UNRESOLVED"]

_STOPWORDS = frozenset(
    {
        # Vietnamese function & question words
        "cua", "la", "va", "cac", "trong", "cho", "voi", "mot", "nhung", "duoc", "khi", "theo",
        "khong", "phai", "nao", "sau", "day", "ve", "co", "den", "tu", "bao", "nhieu", "dau",
        "sao", "nhu", "the", "neu", "thi", "dang", "hay", "dung", "lam", "gi", "tai", "ra",
        "vao", "len", "xuong", "tren", "duoi", "giua", "bang", "nhau", "moi", "cac", "nhung",
        "nhieu", "it", "hon", "nhat", "se", "da", "chi", "con", "nhung", "hoac", "de", "ma",
        "tai", "lieu", "trang", "phan", "cau", "hoi", "viet", "biet", "xem", "neu", "truong",
        "hop", "thuoc", "loai", "gia", "tri", "so",
        # English function & question words
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has",
        "not", "what", "which", "who", "whom", "whose", "where", "when", "why", "how", "does",
        "did", "do", "can", "could", "would", "should", "will", "shall", "may", "might", "many",
        "much", "often", "into", "about", "than", "then", "also", "only", "every", "each",
        "used", "using", "based", "between", "there", "their", "they", "them", "these", "those",
        "its", "his", "her", "our", "your", "any", "all", "some", "such", "under", "over",
        "after", "before", "while", "during", "through", "without", "within",
    }
)
_NEGATION_RE = re.compile(
    r"\b(?:không\s+phải|không\s+được|không\s+có|không\s+bao\s+giờ|chưa\s+từng|ngược\s+lại|"
    r"is\s+not|are\s+not|cannot|never|does\s+not|do\s+not|false|sai)\b",
    re.IGNORECASE,
)
_QUESTION_END_NEG_RE = re.compile(r"(?:có\s+.+\s+không\s*\?$|không\s*\?$|\?)", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
_CLAUSE_SPLIT_RE = re.compile(r"\b(?:và|and|nhưng|but|khi|when|nếu|if|unless|while)\b", re.IGNORECASE)


class CorrectiveRetrievalResult(BaseModel):
    claim: str
    status: CorrectiveStatus
    loops_executed: int = Field(ge=1, le=2)
    queries_issued: list[str] = Field(default_factory=list)
    evidences: list[EvidenceReference] = Field(default_factory=list)
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    missing_terms: list[str] = Field(default_factory=list)
    contradiction_notes: list[str] = Field(default_factory=list)
    ranked_chunk_ids: list[str] = Field(default_factory=list)
    total_context_tokens: int = 0
    # G03 additive diagnostics & insufficiency metadata (backward compatible)
    insufficiency_reasons: list[str] = Field(default_factory=list)
    diagnostics: dict[str, Any] = Field(default_factory=dict)


def _normalize_term(tok: str) -> str:
    folded = fold_vietnamese(tok)
    # Light English morphological normalization for inflectional variants (samples->sample, stored->stor)
    if folded.isascii() and len(folded) >= 5:
        if folded.endswith("ies") and len(folded) >= 6:
            return folded[:-3] + "y"
        if folded.endswith("ing") and len(folded) >= 6:
            return folded[:-3]
        if folded.endswith("ed") and len(folded) >= 5:
            return folded[:-2]
        if folded.endswith("es") and len(folded) >= 5:
            return folded[:-2]
        if folded.endswith("s") and not folded.endswith("ss") and len(folded) >= 5:
            return folded[:-1]
    return folded


def _content_terms(text: str) -> list[str]:
    raw = tokenize_multilingual(text, include_folded=False)
    terms: list[str] = []
    seen: set[str] = set()
    for tok in raw:
        folded = fold_vietnamese(tok)
        if len(folded) < 2 or folded in _STOPWORDS:
            continue
        norm = _normalize_term(folded)
        if len(norm) < 2 or norm in _STOPWORDS:
            continue
        if norm not in seen:
            seen.add(norm)
            terms.append(norm)
    return terms


def _is_interrogative_query(text: str) -> bool:
    s = (text or "").strip()
    if s.endswith("?"):
        return True
    lower = s.casefold()
    return lower.startswith(
        ("what ", "which ", "how ", "who ", "when ", "where ", "why ", "does ", "do ", "is ", "are ", "can ")
    )


def _extract_query_clauses(text: str) -> list[list[str]]:
    """Split a multi-part query/claim into distinct content-term clauses for completeness checking."""
    raw_parts = [p.strip() for p in re.split(r"(?:[;?!\n]+|\b(?:và|and|nhưng|but|còn|hoặc)\b)", text or "", flags=re.IGNORECASE) if p.strip()]
    clauses: list[list[str]] = []
    for part in raw_parts:
        terms = _content_terms(part)
        if len(terms) >= 2:
            clauses.append(terms)
    if not clauses:
        all_t = _content_terms(text)
        if all_t:
            clauses.append(all_t)
    return clauses


def _assess_evidence(
    claim: str,
    evidences: list[EvidenceReference],
    *,
    sufficiency_threshold: float = 0.55,
    reranker_provider: str = "none",
    neural_sufficient_score: float = 0.06,
    neural_insufficient_score: float = 0.03,
) -> tuple[CorrectiveStatus, float, list[str], list[str], list[str], dict[str, Any]]:
    claim_terms = _content_terms(claim)
    clauses = _extract_query_clauses(claim)
    if not evidences:
        return (
            "INSUFFICIENT",
            0.0,
            claim_terms,
            [],
            ["NO_ELIGIBLE_EVIDENCE_RETRIEVED"],
            {"clauses_total": len(clauses), "clauses_covered": 0, "clause_coverage": 0.0, "top_reranker_score": None},
        )

    # G03-FU-03: Cell-specific query hitting flattened sparse matrix -> fail-closed INSUFFICIENT
    if is_cell_specific_table_query(claim):
        if any("FLATTENED_SPARSE_TABLE_UNVERIFIED_CELLS" in ev.quality_flags for ev in evidences):
            return (
                "INSUFFICIENT",
                0.0,
                claim_terms,
                [],
                ["FLATTENED_SPARSE_TABLE_UNVERIFIED_CELLS"],
                {"clauses_total": len(clauses), "clauses_covered": 0, "clause_coverage": 0.0, "structural_block": "FLATTENED_SPARSE_TABLE_UNVERIFIED_CELLS"},
            )

    combined_text = "\n".join(e.parent_context_text or e.exact_source_text for e in evidences)
    evidence_terms = set(_content_terms(combined_text))
    matched = [t for t in claim_terms if t in evidence_terms]
    missing = [t for t in claim_terms if t not in evidence_terms]
    coverage = round(len(matched) / max(len(claim_terms), 1), 4)

    # Multi-clause completeness check (independent of reranker score!)
    clauses_covered = 0
    for cl_terms in clauses:
        cl_hit = sum(1 for t in cl_terms if t in evidence_terms)
        if cl_hit / max(len(cl_terms), 1) >= 0.5:
            clauses_covered += 1
    clause_coverage = round(clauses_covered / max(len(clauses), 1), 4)

    contradictions: list[str] = []
    # Only run declarative polarity/numeric contradiction checks on declarative claims (not open questions like "...có gửi cảnh báo không?")
    is_question = _is_interrogative_query(claim)
    if not is_question:
        claim_negated = bool(_NEGATION_RE.search(claim))
        claim_nums = set(_NUMBER_RE.findall(claim))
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

    neural_scores = [ev.reranker_score for ev in evidences if ev.reranker_score is not None]
    top_score = max(neural_scores) if neural_scores else None
    signals = {
        "top_reranker_score": top_score,
        "lexical_coverage": coverage,
        "clauses_total": len(clauses),
        "clauses_covered": clauses_covered,
        "clause_coverage": clause_coverage,
        "reranker_only_abstention_prohibited": True,
    }

    if contradictions:
        return "CONTRADICTORY", coverage, missing, contradictions, ["EVIDENCE_CONTRADICTS_CLAIM"], signals

    # Completeness-aware sufficiency: NEVER use low reranker score alone as sole proof of INSUFFICIENT!
    is_neural = reranker_provider.startswith("cross_encoder:")
    if is_neural and top_score is not None:
        if top_score >= neural_sufficient_score:
            # Multi-clause completeness guard: if query has >=2 distinct clauses and any clause is uncovered,
            # trigger bounded Round-2 corrective retrieval to recover the missing clause!
            if len(clauses) >= 2 and clauses_covered < len(clauses) and missing:
                return (
                    "UNRESOLVED",
                    coverage,
                    missing,
                    [],
                    [f"MULTI_CLAUSE_INCOMPLETE:{clauses_covered}/{len(clauses)}"],
                    signals,
                )
            return "SUFFICIENT", coverage, missing, [], [], signals
        if top_score < neural_insufficient_score:
            # Do NOT treat low reranker score as sole proof of insufficiency when verified lexical/clause
            # completeness indicates substantive overlap; return UNRESOLVED so Round-2 corrective / grounded probe runs!
            if coverage >= 0.50 or (clause_coverage >= 0.50 and coverage >= 0.35):
                return (
                    "UNRESOLVED",
                    coverage,
                    missing,
                    [],
                    [f"LOW_RERANKER_WITH_COMPLETENESS_SIGNAL:{top_score:.5f}:cov={coverage:.2f}:cl={clause_coverage:.2f}"],
                    signals,
                )
            return (
                "INSUFFICIENT",
                coverage,
                missing,
                [],
                [f"LOW_NEURAL_RERANKER_SCORE:{top_score:.5f}", f"LOW_COMPLETENESS:cov={coverage:.2f}:cl={clause_coverage:.2f}"],
                signals,
            )
        # Borderline band [0.03, 0.06): require lexical & clause corroboration or trigger Loop 2 corrective query
        if coverage >= sufficiency_threshold and (len(clauses) < 2 or clauses_covered == len(clauses)):
            return "SUFFICIENT", coverage, missing, [], [], signals
        return (
            "UNRESOLVED",
            coverage,
            missing,
            [],
            [f"BORDERLINE_RERANKER_SCORE:{top_score:.5f}", f"PARTIAL_COVERAGE:{coverage:.2f}"],
            signals,
        )

    # Offline / lexical reranker fallback path (unit tests)
    if coverage >= sufficiency_threshold and (len(clauses) < 2 or clauses_covered == len(clauses)):
        return "SUFFICIENT", coverage, missing, [], [], signals
    if coverage >= 0.25:
        return "UNRESOLVED", coverage, missing, [], [f"PARTIAL_LEXICAL_COVERAGE:{coverage:.2f}"], signals
    return "INSUFFICIENT", coverage, missing, [], [f"LOW_LEXICAL_COVERAGE:{coverage:.2f}"], signals


def _build_followup_query(claim: str, missing: list[str], matched: list[str]) -> str:
    """Build a concept-anchored corrective query preserving original Vietnamese diacritics + uncovered clauses."""
    # Map normalized terms back to original surface tokens from `claim` so diacritics are preserved!
    surface_by_norm: dict[str, str] = {}
    for raw_tok in tokenize_multilingual(claim, include_folded=False):
        norm = _normalize_term(fold_vietnamese(raw_tok))
        if norm and norm not in surface_by_norm:
            surface_by_norm[norm] = raw_tok

    anchor = [surface_by_norm.get(t, t) for t in matched[:3]]
    missing_surface = [surface_by_norm.get(t, t) for t in missing[:7]]

    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(claim) if len(c.strip()) >= 8]
    if len(clauses) >= 2 and missing:
        missing_set = set(missing)
        best_clause = max(
            clauses,
            key=lambda cl: sum(1 for t in _content_terms(cl) if t in missing_set),
        )
        return best_clause.strip() or claim.strip()
    combined = anchor + [t for t in missing_surface if t not in anchor]
    return " ".join(combined).strip() or claim.strip()


class CorrectiveEvidenceRetriever:
    """Bounded corrective retrieval loop wrapping HybridRAGRetriever (strictly max_loops <= 2)."""

    def __init__(
        self,
        retriever: HybridRAGRetriever,
        *,
        max_loops: int = 2,
        sufficiency_threshold: float = 0.55,
        neural_sufficient_score: float = 0.06,
        neural_insufficient_score: float = 0.03,
    ) -> None:
        self.retriever = retriever
        # Hard cap at 2 rounds per ENGINEERING_PROTOCOLS.json (max_corrective_retrieval_rounds = 2)
        self.max_loops = max(1, min(2, int(max_loops)))
        self.sufficiency_threshold = sufficiency_threshold
        self.neural_sufficient_score = neural_sufficient_score
        self.neural_insufficient_score = neural_insufficient_score

    def retrieve_with_correction(
        self,
        claim: str,
        *,
        scope: RetrievalScope,
        top_k: int = 5,
        candidate_k: int = 20,
        context_budget_tokens: int = 2400,
        selective_parent_expansion: bool = True,
        selective_expand_max_tokens: int = 420,
        context_policy: ContextPolicy | None = None,
    ) -> CorrectiveRetrievalResult:
        # Resolve explicit ContextPolicy while preserving existing default behavior BEFORE trusted CR completion:
        # - context_policy="FLAT_CHILD_FIRST" -> flat child-first hybrid + bounded corrective <= 2 (NON-DEFAULT until CR!)
        # - context_policy="SELECTIVE_MINIMAL_PARENT" -> selective minimal parent + bounded corrective <= 2
        # - context_policy="FULL_PARENT_EXPANSION" -> legacy full parent + bounded corrective <= 2
        # - context_policy=None -> legacy resolution via selective_parent_expansion (True->SELECTIVE, False->FULL; NEVER flat!)
        resolved_policy = resolve_context_policy(
            context_policy=context_policy,
            mode="hierarchical_hybrid",
            selective_parent_expansion=selective_parent_expansion,
        )
        retrieval_mode = "hybrid_rerank" if resolved_policy == "FLAT_CHILD_FIRST" else "hierarchical_hybrid"

        queries_issued: list[str] = []
        accumulated_by_chunk: dict[str, EvidenceReference] = {}
        ranked_order: list[str] = []
        round_traces: list[dict[str, Any]] = []
        current_query = claim.strip()

        status: CorrectiveStatus = "INSUFFICIENT"
        coverage = 0.0
        missing: list[str] = []
        contradictions: list[str] = []
        insufficiency_reasons: list[str] = []
        loops_executed = 0
        last_reranker_provider = "none"

        for loop_idx in range(1, self.max_loops + 1):
            loops_executed = loop_idx
            queries_issued.append(current_query)
            res = self.retriever.retrieve(
                current_query,
                scope=scope,
                mode=retrieval_mode,
                top_k=top_k,
                candidate_k=candidate_k,
                context_budget_tokens=context_budget_tokens,
                selective_parent_expansion=(resolved_policy == "SELECTIVE_MINIMAL_PARENT"),
                selective_expand_max_tokens=selective_expand_max_tokens,
                context_policy=resolved_policy,
            )
            last_reranker_provider = res.reranker_provider

            # On corrective follow-up rounds (loop_idx > 1), NEVER overwrite the original claim's
            # reranker score with a narrower follow-up query score; re-score newly discovered chunks
            # strictly against the ORIGINAL `claim` so unanswerable queries cannot drift into false PASS!
            new_evidences = [ev for ev in res.evidences if ev.chunk_id not in accumulated_by_chunk]
            if loop_idx > 1 and new_evidences and last_reranker_provider.startswith("cross_encoder:"):
                rescored = self.retriever.reranker.rerank(
                    claim,
                    [ev.exact_source_text for ev in new_evidences],
                    top_k=len(new_evidences),
                )
                score_by_idx = {idx: float(sc) for idx, sc in rescored}
                new_evidences = [
                    ev.model_copy(update={"reranker_score": round(score_by_idx.get(i, ev.reranker_score or -10.0), 6)})
                    for i, ev in enumerate(new_evidences)
                ]

            for ev in new_evidences:
                accumulated_by_chunk[ev.chunk_id] = ev
                ranked_order.append(ev.chunk_id)

            # Re-number handles sequentially E1..En within context budget (highest relevance preserved)
            merged: list[EvidenceReference] = []
            used_tokens = 0
            for cid in ranked_order:
                ev = accumulated_by_chunk[cid]
                if merged and used_tokens + ev.token_count > context_budget_tokens:
                    break
                used_tokens += ev.token_count
                merged.append(ev.model_copy(update={"handle": f"E{len(merged) + 1}"}))

            status, coverage, missing, contradictions, reasons, suff_signals = _assess_evidence(
                claim,
                merged,
                sufficiency_threshold=self.sufficiency_threshold,
                reranker_provider=last_reranker_provider,
                neural_sufficient_score=self.neural_sufficient_score,
                neural_insufficient_score=self.neural_insufficient_score,
            )
            # Propagate upstream retrieval insufficiency reasons (e.g., ONLY_DEGENERATE_FRAGMENTS_MATCHED)
            insufficiency_reasons = list(dict.fromkeys(list(res.insufficiency_reasons) + list(reasons)))

            round_traces.append(
                {
                    "round": loop_idx,
                    "query": current_query,
                    "context_policy": resolved_policy,
                    "retrieval_mode": retrieval_mode,
                    "returned_count": len(res.evidences),
                    "merged_count": len(merged),
                    "status": status,
                    "coverage": coverage,
                    "top_reranker_score": (
                        max((e.reranker_score for e in merged if e.reranker_score is not None), default=None)
                    ),
                    "sufficiency_signals": suff_signals,
                    "reasons": insufficiency_reasons,
                    "retrieval_diagnostics": res.diagnostics,
                }
            )

            # Stop early on SUFFICIENT, CONTRADICTORY, or hard structural table/noise insufficiency
            if status in {"SUFFICIENT", "CONTRADICTORY"} or (
                "FLATTENED_SPARSE_TABLE_UNVERIFIED_CELLS" in insufficiency_reasons
            ):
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
                    insufficiency_reasons=insufficiency_reasons,
                    diagnostics={
                        "context_policy": resolved_policy,
                        "retrieval_mode": retrieval_mode,
                        "reranker_provider": last_reranker_provider,
                        "rounds": round_traces,
                    },
                )

            if not missing or loop_idx == self.max_loops:
                break

            claim_terms = _content_terms(claim)
            matched_terms = [t for t in claim_terms if t not in missing]
            next_query = _build_followup_query(claim, missing, matched_terms)
            if next_query == current_query:
                break
            current_query = next_query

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
            insufficiency_reasons=insufficiency_reasons,
            diagnostics={
                "context_policy": resolved_policy,
                "retrieval_mode": retrieval_mode,
                "reranker_provider": last_reranker_provider,
                "rounds": round_traces,
            },
        )
