"""Stages 3 & 4: True Semantic Entailment Evidence Verification & Response Verification (P0-A).

Strict P0-A Invariants:
1. NEVER converts lexical overlap, cosine similarity, CRAG coverage_ratio, or absence of
   contradiction into a `SUPPORTED` / `B02=PASS` semantic verdict!
2. Explicitly separates six typed epistemic dimensions:
   - `source_integrity`    (VALID | MISSING | REVOKED | HASH_MISMATCH)
   - `citation_validity`   (VALID | PARTIAL | INVALID | MISSING)
   - `relevance`           (HIGH | PARTIAL | LOW | NONE)
   - `entailment`          (SUPPORTED | CONTRADICTED | INSUFFICIENT_EVIDENCE | UNKNOWN)
   - `contradiction`       (NONE_DETECTED | CONTRADICTION_DETECTED | CONFLICTING_SOURCES | UNCHECKED)
   - `sufficiency`         (SUFFICIENT | INSUFFICIENT | UNRESOLVED | UNCHECKED)
3. Decomposes every question across all 7 standardized types into explicit claims
   (keyed answer claims + option/distractor claims) preserving negation, subjects, units,
   quantifiers, ordering, and conditions.
4. Requires a `SemanticEvidenceVerifierClient` (Model B structured semantic judgment or
   benchmarked NLI verifier) operating on ACTUAL independently retrieved source passages.
   Every `SUPPORTED` or `CONTRADICTED` claim MUST cite valid independent evidence indices;
   unreferenced verdicts are downgraded fail-closed to `UNKNOWN`.
5. Missing evidence for a distractor is NEVER treated as factual proof that the distractor
   is false (`INSUFFICIENT_EVIDENCE != CONTRADICTED`).
6. Detecting a distractor that is actually `SUPPORTED` as an unintended additional correct
   answer immediately emits `A03 = FAIL (CRITICAL, blocks_hard_gate=True)`.
"""
from __future__ import annotations

import re
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from modules.documents.ingest.canonical import CanonicalDocument
from modules.evaluation.blind_solver import BlindSolverInput
from modules.evaluation.deterministic_validator import CriterionResult, EvaluationIssue
from modules.evaluation.qqaf_catalog import get_criterion
from modules.generation.question_types_v3 import (
    FillInTheBlankQuestion,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    QuestionV3,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.rag.corrective import CorrectiveEvidenceRetriever, CorrectiveRetrievalResult
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope

SourceIntegrityStatus = Literal["VALID", "MISSING", "REVOKED", "HASH_MISMATCH"]
CitationValidityStatus = Literal["VALID", "PARTIAL", "INVALID", "MISSING"]
RelevanceLevel = Literal["HIGH", "PARTIAL", "LOW", "NONE"]
EntailmentStatus = Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE", "UNKNOWN"]
ContradictionStatus = Literal["NONE_DETECTED", "CONTRADICTION_DETECTED", "CONFLICTING_SOURCES", "UNCHECKED"]
SufficiencyStatus = Literal["SUFFICIENT", "INSUFFICIENT", "UNRESOLVED", "UNCHECKED"]
EvidenceVerdict = Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE", "UNKNOWN", "NOT_APPLICABLE"]


class ClaimToVerify(BaseModel):
    claim_id: str
    role: Literal["KEYED_ANSWER", "DISTRACTOR", "CONDITION_ASSUMPTION", "FALSE_BASIS"]
    option_id: str | None = None
    statement: str
    expected_polarity: Literal["MUST_BE_ENTAILED", "MUST_BE_FALSE_OR_INCORRECT"] = "MUST_BE_ENTAILED"


class ClaimVerificationDetail(BaseModel):
    claim_id: str
    role: Literal["KEYED_ANSWER", "DISTRACTOR", "CONDITION_ASSUMPTION", "FALSE_BASIS"]
    option_id: str | None = None
    verdict: EntailmentStatus
    evidence_indices: list[int] = Field(default_factory=list)
    evidence_span_ids: list[str] = Field(default_factory=list)
    source_quote: str = ""
    rationale: str = ""
    unintended_valid_answer: bool = False


class SemanticVerificationResponse(BaseModel):
    claim_verdicts: list[ClaimVerificationDetail] = Field(default_factory=list)
    conflicting_sources_detected: bool = False
    conflict_summary: str = ""
    verifier_model: str = ""
    verifier_method: str = "model_b_semantic_entailment"


class SemanticEvidenceVerifierClient(Protocol):
    model_name: str
    model_family: str

    def verify_claims(
        self,
        *,
        question: QuestionV3,
        claims: list[ClaimToVerify],
        independent_evidences: list[str],
    ) -> SemanticVerificationResponse: ...


class EvidenceVerificationReport(BaseModel):
    verdict: EvidenceVerdict
    source_integrity: SourceIntegrityStatus = "VALID"
    citation_validity: CitationValidityStatus = "VALID"
    relevance: RelevanceLevel = "NONE"
    entailment: EntailmentStatus = "UNKNOWN"
    contradiction: ContradictionStatus = "UNCHECKED"
    sufficiency: SufficiencyStatus = "UNCHECKED"
    coverage_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    diagnostic_lexical_overlap: float = Field(default=0.0, ge=0.0, le=1.0)
    answer_support_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    loops_executed: int = 0
    verifier_method: str = "unverified_missing_semantic_verifier"
    verifier_model: str = ""
    independent_chunk_ids: list[str] = Field(default_factory=list)
    official_clo: dict | None = None
    passage_spans: list[list[str]] = Field(default_factory=list)
    independent_span_ids: list[str] = Field(default_factory=list)
    independent_evidences: list[str] = Field(default_factory=list)
    claim_verdicts: list[ClaimVerificationDetail] = Field(default_factory=list)
    unintended_correct_option_ids: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def _extract_answer_text(question: QuestionV3) -> str:
    if isinstance(question, SingleBestAnswerQuestion):
        return next((o.text for o in question.options if o.option_id == question.correct_option_id), "")
    if isinstance(question, MultipleResponseQuestion):
        cset = set(question.correct_option_ids)
        return " ".join(o.text for o in question.options if o.option_id in cset)
    if isinstance(question, TrueFalseQuestion):
        return question.false_basis_explanation or question.explanation
    if isinstance(question, FillInTheBlankQuestion):
        return " ".join(question.accepted_answers)
    if isinstance(question, MatchingQuestion):
        r_map = {i.item_id: i.text for i in question.right_items}
        return " ".join(r_map.get(v, "") for v in question.correct_pairs.values())
    if isinstance(question, OrderingQuestion):
        i_map = {i.item_id: i.text for i in question.items}
        return " ".join(i_map.get(i, "") for i in question.correct_order)
    if isinstance(question, ScenarioBasedQuestion):
        cset = set(question.correct_option_ids)
        return " ".join(o.text for o in question.options if o.option_id in cset)
    return ""


def _diagnostic_lexical_overlap(answer_text: str, retrieved_texts: list[str]) -> float:
    """Diagnostic retrieval signal ONLY (NEVER authorized to grant SUPPORTED or B02=PASS — P0-A)."""
    stop = {
        "the", "and", "for", "with", "that", "this", "from",
        "của", "và", "các", "là", "trong", "cho", "một", "những", "được", "khi", "theo", "với",
    }
    ans_toks = {t for t in re.findall(r"[^\W_]{2,}", (answer_text or "").lower()) if t not in stop}
    if not ans_toks or not retrieved_texts:
        return 0.0
    corpus_toks = set(re.findall(r"[^\W_]{2,}", " ".join(retrieved_texts).lower()))
    if not corpus_toks:
        return 0.0
    return round(len(ans_toks & corpus_toks) / len(ans_toks), 4)


def decompose_question_claims(question: QuestionV3) -> list[ClaimToVerify]:
    """Decompose any of the 7 question types into explicit verifiable claims preserving conditions/negation."""
    claims: list[ClaimToVerify] = []
    if isinstance(question, SingleBestAnswerQuestion):
        for opt in question.options:
            is_key = opt.option_id == question.correct_option_id
            claims.append(
                ClaimToVerify(
                    claim_id=f"claim_opt_{opt.option_id}",
                    role="KEYED_ANSWER" if is_key else "DISTRACTOR",
                    option_id=opt.option_id,
                    statement=f"Question: {question.stem} | Proposed answer ({opt.option_id}): {opt.text}",
                    expected_polarity="MUST_BE_ENTAILED" if is_key else "MUST_BE_FALSE_OR_INCORRECT",
                )
            )
    elif isinstance(question, MultipleResponseQuestion):
        key_set = set(question.correct_option_ids)
        for opt in question.options:
            is_key = opt.option_id in key_set
            claims.append(
                ClaimToVerify(
                    claim_id=f"claim_opt_{opt.option_id}",
                    role="KEYED_ANSWER" if is_key else "DISTRACTOR",
                    option_id=opt.option_id,
                    statement=f"Question: {question.stem} | Option ({opt.option_id}): {opt.text}",
                    expected_polarity="MUST_BE_ENTAILED" if is_key else "MUST_BE_FALSE_OR_INCORRECT",
                )
            )
    elif isinstance(question, TrueFalseQuestion):
        claims.append(ClaimToVerify(
            claim_id="claim_tf_true" if question.correct_boolean else "claim_tf_false_stmt",
            role="KEYED_ANSWER", statement=question.stem,
            expected_polarity="MUST_BE_ENTAILED" if question.correct_boolean else "MUST_BE_FALSE_OR_INCORRECT",
        ))
        if not question.correct_boolean:
            claims.append(ClaimToVerify(claim_id="claim_tf_false_basis", role="FALSE_BASIS",
                                        statement=question.false_basis_explanation or ""))
    elif isinstance(question, FillInTheBlankQuestion):
        for idx, ans in enumerate(question.accepted_answers, start=1):
            filled = question.stem.replace("___", ans) if "___" in question.stem else f"{question.stem} -> {ans}"
            claims.append(
                ClaimToVerify(
                    claim_id=f"claim_fib_{idx}",
                    role="KEYED_ANSWER",
                    statement=filled,
                    expected_polarity="MUST_BE_ENTAILED",
                )
            )
        if question.interaction_mode == "gap_match":
            from modules.evaluation.blind_solver import _match_fib_answer
            for idx, choice in enumerate(question.word_bank or []):
                if not _match_fib_answer(choice, question):
                    claims.append(ClaimToVerify(
                        claim_id=f"claim_gap_{idx}", role="DISTRACTOR", option_id=str(idx),
                        statement=question.stem.replace("___", choice),
                        expected_polarity="MUST_BE_FALSE_OR_INCORRECT",
                    ))
    elif isinstance(question, MatchingQuestion):
        l_map = {i.item_id: i.text for i in question.left_items}
        r_map = {i.item_id: i.text for i in question.right_items}
        for lid, rid in question.correct_pairs.items():
            claims.append(
                ClaimToVerify(
                    claim_id=f"claim_match_{lid}_{rid}",
                    role="KEYED_ANSWER",
                    option_id=lid,
                    statement=f"Stem: {question.stem} | Matching pair: '{l_map.get(lid, lid)}' corresponds to '{r_map.get(rid, rid)}'",
                    expected_polarity="MUST_BE_ENTAILED",
                )
            )
    elif isinstance(question, OrderingQuestion):
        i_map = {i.item_id: i.text for i in question.items}
        seq_str = " -> ".join(f"({k}) {i_map.get(k, k)}" for k in question.correct_order)
        claims.append(
            ClaimToVerify(
                claim_id="claim_order_seq",
                role="KEYED_ANSWER",
                statement=f"Stem: {question.stem} | Required chronological/logical sequence: {seq_str}",
                expected_polarity="MUST_BE_ENTAILED",
            )
        )
        for n, order in enumerate(question.accepted_permutations):
            claims.append(ClaimToVerify(
                claim_id=f"order_allowed_{n}", role="KEYED_ANSWER",
                statement=question.stem + " | Allowed sequence: " + " -> ".join(i_map[k] for k in order),
            ))
        for n, (a,b) in enumerate(question.precedence_constraints):
            claims.append(ClaimToVerify(
                claim_id=f"precedence_{n}", role="KEYED_ANSWER",
                statement=f"{question.stem} | {i_map[a]} precedes {i_map[b]}",
            ))
    elif isinstance(question, ScenarioBasedQuestion):
        key_set = set(question.correct_option_ids)
        for opt in question.options:
            is_key = opt.option_id in key_set
            claims.append(
                ClaimToVerify(
                    claim_id=f"claim_scen_{opt.option_id}",
                    role="KEYED_ANSWER" if is_key else "DISTRACTOR",
                    option_id=opt.option_id,
                    statement=f"Scenario: {question.stimulus} | Question: {question.stem} | Option ({opt.option_id}): {opt.text}",
                    expected_polarity="MUST_BE_ENTAILED" if is_key else "MUST_BE_FALSE_OR_INCORRECT",
                )
            )
    return claims


def _extract_primary_claim(question: QuestionV3) -> str:
    if isinstance(question, SingleBestAnswerQuestion):
        ans = next((o.text for o in question.options if o.option_id == question.correct_option_id), "")
        return f"{question.stem} {ans}".strip()
    if isinstance(question, MultipleResponseQuestion):
        cset = set(question.correct_option_ids)
        ans = " ".join(o.text for o in question.options if o.option_id in cset)
        return f"{question.stem} {ans}".strip()
    if isinstance(question, TrueFalseQuestion):
        return question.false_basis_explanation or question.explanation if not question.correct_boolean else question.stem
    if isinstance(question, FillInTheBlankQuestion):
        return f"{question.stem} {question.accepted_answers[0]}".strip()
    if isinstance(question, MatchingQuestion):
        l_map = {i.item_id: i.text for i in question.left_items}
        r_map = {i.item_id: i.text for i in question.right_items}
        pairs = "; ".join(f"{l_map[k]} -> {r_map[v]}" for k, v in question.correct_pairs.items())
        return f"{question.stem} {pairs}".strip()
    if isinstance(question, OrderingQuestion):
        i_map = {i.item_id: i.text for i in question.items}
        seq = " -> ".join(i_map[i] for i in question.correct_order)
        return f"{question.stem} {seq}".strip()
    if isinstance(question, ScenarioBasedQuestion):
        cset = set(question.correct_option_ids)
        ans = " ".join(o.text for o in question.options if o.option_id in cset)
        return f"{question.stimulus} {question.stem} {ans}".strip()
    return question.stem


def prepare_independent_evidence(
    dto: BlindSolverInput, retriever: HybridRAGRetriever, scope: RetrievalScope, top_k: int = 4,
) -> CorrectiveRetrievalResult:
    parts = [dto.stimulus or "", dto.stem]
    for items in (dto.options, dto.left_items, dto.right_items, dto.order_items):
        parts.extend(i.text for i in items)
    parts.extend(dto.word_bank or [])
    query = " ".join(p.strip() for p in parts if p and p.strip())
    return CorrectiveEvidenceRetriever(retriever, max_loops=2).retrieve_with_correction(
        query, scope=scope, top_k=top_k,
    )


def retrieve_blind_evidence(
    blind_input: BlindSolverInput,
    *,
    retriever: HybridRAGRetriever | None,
    scope: RetrievalScope | None,
    top_k: int = 4,
) -> tuple[list[str], list[str]]:
    """Retrieve independent evidence using ONLY the answer-free BlindSolverInput DTO.
    Guarantees zero leakage of generator answer keys or explanations into retrieval queries.
    """
    if retriever is None or scope is None:
        return [], []
    cres = prepare_independent_evidence(blind_input, retriever, scope, top_k)
    texts = [ev.exact_source_text for ev in cres.evidences if ev.exact_source_text.strip()]
    return texts, list(cres.ranked_chunk_ids)


def _check_source_and_citations(
    question: QuestionV3,
    *,
    canonical_doc: CanonicalDocument | None = None,
    source_revoked: bool = False,
    prepared: CorrectiveRetrievalResult | None = None,
) -> tuple[SourceIntegrityStatus, CitationValidityStatus, list[str]]:
    notes: list[str] = []
    if source_revoked:
        return "REVOKED", "INVALID", ["Source document_version is revoked; cannot validate citations."]

    if not question.resolved_evidences:
        return "MISSING", "MISSING", ["Question has no backend-resolved source_evidence spans."]

    if any(not e.source_span_ids or not e.exact_source_text.strip() or
           e.document_version_id != question.document_version_id for e in question.resolved_evidences):
        return "MISSING", "INVALID", ["Missing span or wrong source version"]
    if canonical_doc is not None:
        valid_spans = {s.span_id: s for s in canonical_doc.source_spans if s.evidence_eligible}
        valid_cnt = 0
        for ev in question.resolved_evidences:
            matched_all = True
            for sid in ev.source_span_ids:
                sp = valid_spans.get(sid)
                if sp is None:
                    matched_all = False
                    notes.append(f"Citation {ev.handle} references missing/ineligible span_id={sid}.")
                else:
                    ev_txt = (ev.exact_source_text or "").strip()
                    sp_txt = (sp.exact_text or "").strip()
                    if len(ev.source_span_ids) == 1 and ev_txt == sp_txt:
                        if ev.content_hash and sp.content_hash and ev.content_hash != sp.content_hash:
                            return "HASH_MISMATCH", "INVALID", [f"Content hash mismatch on span {sid}."]
                    elif ev_txt and sp_txt and (sp_txt not in ev_txt and ev_txt not in sp_txt):
                        return "HASH_MISMATCH", "INVALID", [f"Citation text tampered relative to canonical span {sid}."]
            if matched_all:
                valid_cnt += 1
        if valid_cnt == 0:
            return "VALID", "INVALID", notes
        if valid_cnt < len(question.resolved_evidences):
            return "VALID", "PARTIAL", notes
    return "VALID", "VALID", notes


def verify_evidence_independently(
    question: QuestionV3,
    *,
    retriever: HybridRAGRetriever | None,
    scope: RetrievalScope | None,
    semantic_verifier: SemanticEvidenceVerifierClient | None = None,
    canonical_doc: CanonicalDocument | None = None,
    source_revoked: bool = False,
    prepared: CorrectiveRetrievalResult | None = None,
) -> tuple[EvidenceVerificationReport, list[CriterionResult], list[EvaluationIssue]]:
    """Stage 3 (P0-A): Independent Retrieval + Strict Semantic Entailment Verification.

    FAIL-CLOSED GUARANTEES:
    - Missing retriever, missing scope, or revoked source -> INSUFFICIENT_EVIDENCE / B01=UNKNOWN, B02=UNKNOWN (CRITICAL).
    - Missing `semantic_verifier` -> NEVER falls back to lexical overlap to grant SUPPORTED!
      Returns verdict=UNKNOWN, entailment=UNKNOWN, B02=UNKNOWN (CRITICAL) -> EVALUATION_INCOMPLETE.
    - Lexical overlap / CRAG coverage / non-contradiction NEVER set B02=PASS!
    - Unreferenced claim judgments (empty/invalid `evidence_indices`) are downgraded to UNKNOWN.
    """
    b01 = get_criterion("B01")
    b02 = get_criterion("B02")
    a03 = get_criterion("A03")
    a05 = get_criterion("A05")

    src_integrity, cit_validity, integrity_notes = _check_source_and_citations(
        question, canonical_doc=canonical_doc, source_revoked=source_revoked
    )
    if src_integrity in {"REVOKED", "HASH_MISMATCH"}:
        report = EvidenceVerificationReport(
            verdict="INSUFFICIENT_EVIDENCE",
            source_integrity=src_integrity,
            citation_validity="INVALID",
            relevance="NONE",
            entailment="UNKNOWN",
            contradiction="UNCHECKED",
            sufficiency="INSUFFICIENT",
            notes=integrity_notes,
        )
        return (
            report,
            [
                CriterionResult(
                    criterion_id="B01",
                    group_id=b01.group_id,
                    verdict="FAIL",
                    ordinal_score=0.0,
                    severity_if_failed=b01.severity,  # type: ignore[arg-type]
                    dedup_cluster=b01.dedup_cluster,
                    reason="; ".join(integrity_notes),
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
                CriterionResult(
                    criterion_id="B02",
                    group_id=b02.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=b02.severity,  # type: ignore[arg-type]
                    dedup_cluster=b02.dedup_cluster,
                    reason="Cannot verify semantic entailment against revoked or tampered source.",
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
            ],
            [
                EvaluationIssue(
                    issue_id="ev_000_source_integrity",
                    criterion_id="B01",
                    severity="CRITICAL",
                    dedup_cluster=b01.dedup_cluster,
                    summary="; ".join(integrity_notes),
                    recommended_remediation="RETRIEVE_ADDITIONAL_EVIDENCE",
                    affected_component="evidence",
                )
            ],
        )

    if (retriever is None and prepared is None) or scope is None:
        note = "Independent retriever or authorized RetrievalScope unavailable; cannot verify grounding (fail-closed P0-A)."
        report = EvidenceVerificationReport(
            verdict="INSUFFICIENT_EVIDENCE",
            source_integrity="MISSING",
            citation_validity=cit_validity,
            relevance="NONE",
            entailment="UNKNOWN",
            contradiction="UNCHECKED",
            sufficiency="INSUFFICIENT",
            notes=[note],
        )
        return (
            report,
            [
                CriterionResult(
                    criterion_id="B01",
                    group_id=b01.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=b01.severity,  # type: ignore[arg-type]
                    dedup_cluster=b01.dedup_cluster,
                    reason=note,
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
                CriterionResult(
                    criterion_id="B02",
                    group_id=b02.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=b02.severity,  # type: ignore[arg-type]
                    dedup_cluster=b02.dedup_cluster,
                    reason=note,
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
            ],
            [
                EvaluationIssue(
                    issue_id="ev_000_B01_unverified",
                    criterion_id="B01",
                    severity="CRITICAL",
                    dedup_cluster=b01.dedup_cluster,
                    summary=note,
                    recommended_remediation="RETRIEVE_ADDITIONAL_EVIDENCE",
                    affected_component="evidence",
                )
            ],
        )

    # Bounded CRAG retrieval (retrieval candidates ONLY — NEVER decides semantic entailment!)
    from modules.evaluation.blind_solver import build_blind_solver_input
    cres = prepared or prepare_independent_evidence(build_blind_solver_input(question), retriever, scope)
    if any(ev.document_version_id != question.document_version_id
           or ev.document_version_id not in scope.allowed_document_version_ids for ev in cres.evidences):
        raise ValueError("Independent evidence outside authorized scope")

    ind_ev_objs = [ev for ev in cres.evidences if getattr(ev, "exact_source_text", "").strip()][:4]
    ind_texts = [ev.exact_source_text for ev in ind_ev_objs]
    ind_parent_or_exact = ind_texts
    ind_span_ids = [sid for ev in ind_ev_objs for sid in ev.source_span_ids]
    diag_overlap = _diagnostic_lexical_overlap(_extract_answer_text(question), ind_parent_or_exact)

    relevance_lvl: RelevanceLevel = (
        "NONE" if not ind_texts else ("HIGH" if cres.coverage_ratio >= 0.55 else ("PARTIAL" if cres.coverage_ratio >= 0.25 else "LOW"))
    )

    if not ind_texts:
        note = "Independent authorized retrieval returned zero source passages."
        report = EvidenceVerificationReport(
            verdict="INSUFFICIENT_EVIDENCE",
            source_integrity=src_integrity,
            citation_validity=cit_validity,
            relevance="NONE",
            entailment="INSUFFICIENT_EVIDENCE",
            contradiction="UNCHECKED",
            sufficiency="INSUFFICIENT",
            coverage_ratio=0.0,
            diagnostic_lexical_overlap=0.0,
            answer_support_ratio=0.0,
            loops_executed=cres.loops_executed,
            verifier_method="retrieval_empty",
            notes=[note],
        )
        return (
            report,
            [
                CriterionResult(
                    criterion_id="B01",
                    group_id=b01.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=b01.severity,  # type: ignore[arg-type]
                    dedup_cluster=b01.dedup_cluster,
                    reason=note,
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
                CriterionResult(
                    criterion_id="B02",
                    group_id=b02.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=b02.severity,  # type: ignore[arg-type]
                    dedup_cluster=b02.dedup_cluster,
                    reason="Cannot verify semantic entailment without retrieved source passages.",
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
            ],
            [
                EvaluationIssue(
                    issue_id="ev_001_B01",
                    criterion_id="B01",
                    severity="CRITICAL",
                    dedup_cluster=b01.dedup_cluster,
                    summary=note,
                    recommended_remediation="RETRIEVE_ADDITIONAL_EVIDENCE",
                    affected_component="evidence",
                )
            ],
        )

    # P0-A HARD RULE: Without a true SemanticEvidenceVerifierClient, NEVER use lexical overlap to return SUPPORTED!
    if semantic_verifier is None:
        note = (
            "Semantic entailment verifier unavailable; retrieval/lexical signals "
            f"(coverage={cres.coverage_ratio:.2f}, diagnostic_overlap={diag_overlap:.2f}) CANNOT grant B02=PASS (fail-closed P0-A)."
        )
        report = EvidenceVerificationReport(
            verdict="UNKNOWN",
            source_integrity=src_integrity,
            citation_validity=cit_validity,
            relevance=relevance_lvl,
            entailment="UNKNOWN",
            contradiction="UNCHECKED",
            sufficiency="UNCHECKED",
            coverage_ratio=cres.coverage_ratio,
            diagnostic_lexical_overlap=diag_overlap,
            answer_support_ratio=diag_overlap,
            loops_executed=cres.loops_executed,
            verifier_method="unverified_missing_semantic_verifier",
            independent_chunk_ids=list(cres.ranked_chunk_ids),
            independent_span_ids=ind_span_ids,
            independent_evidences=ind_texts[:4],
            notes=[note],
        )
        return (
            report,
            [
                CriterionResult(
                    criterion_id="B01",
                    group_id=b01.group_id,
                    verdict="PASS" if src_integrity == "VALID" and cit_validity == "VALID" else "UNKNOWN",
                    ordinal_score=5.0 if src_integrity == "VALID" and cit_validity == "VALID" else None,
                    severity_if_failed=b01.severity,  # type: ignore[arg-type]
                    dedup_cluster=b01.dedup_cluster,
                    reason="Retrieved independent passages exist; semantic entailment still required for B02.",
                    stage="stage3_evidence",
                    blocks_hard_gate=(src_integrity != "VALID" or cit_validity != "VALID"),
                ),
                CriterionResult(
                    criterion_id="B02",
                    group_id=b02.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=b02.severity,  # type: ignore[arg-type]
                    dedup_cluster=b02.dedup_cluster,
                    reason=note,
                    stage="stage3_evidence",
                    blocks_hard_gate=True,
                ),
            ],
            [
                EvaluationIssue(
                    issue_id="ev_000_B02_missing_semantic_verifier",
                    criterion_id="B02",
                    severity="CRITICAL",
                    dedup_cluster=b02.dedup_cluster,
                    summary=note,
                    recommended_remediation="RETRIEVE_ADDITIONAL_EVIDENCE",
                    affected_component="evidence",
                )
            ],
        )

    # Execute true Model B / NLI structured semantic claim verification on ACTUAL independently retrieved passages!
    claims = decompose_question_claims(question)
    sem_resp = semantic_verifier.verify_claims(
        question=question,
        claims=claims,
        independent_evidences=ind_parent_or_exact[:4],
    )

    # Map & validate evidence_indices strictly against retrieved passages (reject fabricated/empty refs!)
    max_ev_idx = len(ind_parent_or_exact[:4])
    verdict_by_cid: dict[str, ClaimVerificationDetail] = {}
    validated_details: list[ClaimVerificationDetail] = []
    unintended_opts: list[str] = []

    raw_by_id = {v.claim_id: v for v in sem_resp.claim_verdicts}
    if len(raw_by_id) != len(sem_resp.claim_verdicts) or set(raw_by_id) - {c.claim_id for c in claims}:
        raise ValueError("Invalid or duplicate claim identifier")
    source = {s.span_id: s.exact_text for s in canonical_doc.source_spans if s.evidence_eligible} if canonical_doc else {}
    for cl in claims:
        raw_v = raw_by_id.get(cl.claim_id)
        if raw_v is None:
            detail = ClaimVerificationDetail(
                claim_id=cl.claim_id,
                role=cl.role,
                option_id=cl.option_id,
                verdict="UNKNOWN",
                rationale="Semantic verifier omitted judgment for required claim; marked UNKNOWN (fail-closed).",
            )
        else:
            valid_indices = sorted({i for i in raw_v.evidence_indices if 1 <= int(i) <= max_ev_idx})
            mapped_spans = [
                sid
                for idx in valid_indices
                for sid in ind_ev_objs[idx - 1].source_span_ids
            ]
            adj_verdict = raw_v.verdict
            adj_rationale = raw_v.rationale
            quote = raw_v.source_quote.strip()
            inconsistent = adj_verdict == "SUPPORTED" and re.search(
                r"\b(?:not supported|not entailed|contradicts the source|insufficient evidence|không đủ bằng chứng|mâu thuẫn với nguồn)\b",
                adj_rationale, re.I)
            inconsistent = inconsistent or (adj_verdict == "CONTRADICTED" and re.search(
                r"\b(?:the source supports|entailed by the source|not contradicted|insufficient evidence|"
                r"không mâu thuẫn|không đủ bằng chứng|nguồn xác nhận)\b", adj_rationale, re.I))
            if (not quote or not adj_rationale.strip() or inconsistent or not mapped_spans
                    or len(valid_indices) != len(set(raw_v.evidence_indices))
                    or any(quote not in ind_texts[i - 1] for i in valid_indices)):
                valid_indices, mapped_spans = [], []
            if canonical_doc:
                mapped_spans = [sid for sid in mapped_spans if quote in source.get(sid, "")]
                if not mapped_spans:
                    valid_indices = []
            # Enforce citation grounding for SUPPORTED / CONTRADICTED judgments
            if adj_verdict in {"SUPPORTED", "CONTRADICTED"} and not valid_indices:
                adj_verdict = "UNKNOWN"
                reason = ("MISSING_RATIONALE" if not raw_v.rationale.strip() else
                          "INCONSISTENT_RATIONALE" if inconsistent else
                          "MISSING_QUOTE" if not quote or quote == "NONE" else "UNBOUND_CITATION")
                adj_rationale = f"Downgraded to UNKNOWN: {reason} for {raw_v.verdict}."
            unintended = bool(
                cl.role == "DISTRACTOR"
                and (raw_v.unintended_valid_answer or adj_verdict == "SUPPORTED")
                and bool(valid_indices)
            )
            if unintended and cl.option_id:
                unintended_opts.append(cl.option_id)
            detail = ClaimVerificationDetail(
                claim_id=cl.claim_id,
                role=cl.role,
                option_id=cl.option_id,
                verdict=adj_verdict,
                evidence_indices=valid_indices,
                evidence_span_ids=mapped_spans,
                source_quote=quote,
                rationale=adj_rationale,
                unintended_valid_answer=unintended,
            )
        verdict_by_cid[detail.claim_id] = detail
        validated_details.append(detail)

    keyed_details = [d for d in validated_details if d.role in {"KEYED_ANSWER", "FALSE_BASIS"}]
    targets = {c.claim_id: ("SUPPORTED" if c.expected_polarity == "MUST_BE_ENTAILED" else "CONTRADICTED")
               for c in claims}
    any_keyed_contradicted = any(d.verdict in {"SUPPORTED", "CONTRADICTED"} and d.verdict != targets[d.claim_id]
                                 for d in keyed_details)
    any_keyed_insufficient = any(d.verdict == "INSUFFICIENT_EVIDENCE" for d in keyed_details)
    any_keyed_unknown = any(d.verdict == "UNKNOWN" for d in keyed_details)
    all_keyed_supported = bool(keyed_details) and all(d.verdict == targets[d.claim_id] and bool(d.evidence_indices) for d in keyed_details)

    unresolved_options = any(d.role == "DISTRACTOR" and d.verdict not in {"CONTRADICTED", "SUPPORTED"}
                             for d in validated_details)
    if sem_resp.conflicting_sources_detected:
        contradiction_st: ContradictionStatus = "CONFLICTING_SOURCES"
    elif any_keyed_contradicted:
        contradiction_st = "CONTRADICTION_DETECTED"
    else:
        contradiction_st = "NONE_DETECTED"

    if contradiction_st == "CONTRADICTION_DETECTED":
        entailment_st: EntailmentStatus = "CONTRADICTED"
        sufficiency_st: SufficiencyStatus = "SUFFICIENT"
        ev_verdict: EvidenceVerdict = "CONTRADICTED"
    elif contradiction_st == "CONFLICTING_SOURCES":
        entailment_st = "UNKNOWN"
        sufficiency_st = "UNRESOLVED"
        ev_verdict = "INSUFFICIENT_EVIDENCE"
    elif all_keyed_supported and cit_validity == "VALID" and not unresolved_options:
        entailment_st = "SUPPORTED"
        sufficiency_st = "SUFFICIENT"
        ev_verdict = "SUPPORTED"
    elif any_keyed_insufficient:
        entailment_st = "INSUFFICIENT_EVIDENCE"
        sufficiency_st = "INSUFFICIENT"
        ev_verdict = "INSUFFICIENT_EVIDENCE"
    elif any_keyed_unknown:
        entailment_st = "UNKNOWN"
        sufficiency_st = "UNRESOLVED"
        ev_verdict = "UNKNOWN"
    else:
        entailment_st = "INSUFFICIENT_EVIDENCE"
        sufficiency_st = "INSUFFICIENT"
        ev_verdict = "INSUFFICIENT_EVIDENCE"

    notes = list(integrity_notes)
    if sem_resp.conflict_summary:
        notes.append(f"Conflicting sources: {sem_resp.conflict_summary}")
    notes.append(
        f"SemanticVerifier({sem_resp.verifier_model or sem_resp.verifier_method}): "
        f"entailment={entailment_st}, contradiction={contradiction_st}, sufficiency={sufficiency_st}, "
        f"retrieval_coverage_diag={cres.coverage_ratio:.2f}, lexical_overlap_diag={diag_overlap:.2f}"
    )
    if unintended_opts:
        notes.append(f"Unintended additional correct distractor option(s) detected: {unintended_opts}")

    report = EvidenceVerificationReport(
        verdict=ev_verdict,
        source_integrity=src_integrity,
        citation_validity=cit_validity,
        relevance=relevance_lvl,
        entailment=entailment_st,
        contradiction=contradiction_st,
        sufficiency=sufficiency_st,
        coverage_ratio=cres.coverage_ratio,
        diagnostic_lexical_overlap=diag_overlap,
        answer_support_ratio=diag_overlap,
        loops_executed=cres.loops_executed,
        verifier_method=sem_resp.verifier_method,
        verifier_model=sem_resp.verifier_model,
        independent_chunk_ids=list(cres.ranked_chunk_ids),
        independent_span_ids=ind_span_ids,
        independent_evidences=ind_texts[:4],
        passage_spans=[list(ev.source_span_ids) for ev in ind_ev_objs[:4]],
        claim_verdicts=validated_details,
        unintended_correct_option_ids=unintended_opts,
        notes=notes,
    )

    c_results: list[CriterionResult] = []
    c_issues: list[EvaluationIssue] = []

    if ev_verdict == "SUPPORTED":
        c_results.append(
            CriterionResult(
                criterion_id="B01",
                group_id=b01.group_id,
                verdict="PASS",
                ordinal_score=5.0,
                severity_if_failed=b01.severity,  # type: ignore[arg-type]
                dedup_cluster=b01.dedup_cluster,
                reason=f"Verified independent source spans exist ({len(ind_span_ids)} spans, integrity={src_integrity}).",
                stage="stage3_evidence",
                blocks_hard_gate=False,
            )
        )
        c_results.append(
            CriterionResult(
                criterion_id="B02",
                group_id=b02.group_id,
                verdict="PASS",
                ordinal_score=5.0,
                severity_if_failed=b02.severity,  # type: ignore[arg-type]
                dedup_cluster=b02.dedup_cluster,
                reason=f"Semantic entailment verified by {sem_resp.verifier_model or sem_resp.verifier_method} with valid evidence refs.",
                stage="stage3_evidence",
                blocks_hard_gate=False,
            )
        )
        c_results.append(
            CriterionResult(
                criterion_id="A05",
                group_id=a05.group_id,
                verdict="PASS",
                ordinal_score=5.0,
                severity_if_failed=a05.severity,  # type: ignore[arg-type]
                dedup_cluster=a05.dedup_cluster,
                reason="No contradiction detected between question claims and independently retrieved source passages.",
                stage="stage3_evidence",
                blocks_hard_gate=False,
            )
        )
    elif ev_verdict == "CONTRADICTED":
        contradicted_reasons = "; ".join(d.rationale for d in keyed_details if d.verdict != targets[d.claim_id]) or "; ".join(notes)
        c_results.append(
            CriterionResult(
                criterion_id="B01",
                group_id=b01.group_id,
                verdict="PASS",
                ordinal_score=5.0,
                severity_if_failed=b01.severity,  # type: ignore[arg-type]
                dedup_cluster=b01.dedup_cluster,
                reason="Source passages exist, but contradict the keyed claim.",
                stage="stage3_evidence",
                blocks_hard_gate=False,
            )
        )
        c_results.append(
            CriterionResult(
                criterion_id="B02",
                group_id=b02.group_id,
                verdict="FAIL",
                ordinal_score=0.0,
                severity_if_failed=b02.severity,  # type: ignore[arg-type]
                dedup_cluster=b02.dedup_cluster,
                reason=f"Semantic contradiction against independent source: {contradicted_reasons[:280]}",
                stage="stage3_evidence",
                blocks_hard_gate=True,
            )
        )
        c_results.append(
            CriterionResult(
                criterion_id="A05",
                group_id=a05.group_id,
                verdict="FAIL",
                ordinal_score=0.0,
                severity_if_failed=a05.severity,  # type: ignore[arg-type]
                dedup_cluster=a05.dedup_cluster,
                reason=f"Keyed answer contradicts authoritative source evidence: {contradicted_reasons[:280]}",
                stage="stage3_evidence",
                blocks_hard_gate=True,
            )
        )
        c_issues.append(
            EvaluationIssue(
                issue_id="ev_001_B02",
                criterion_id="B02",
                severity="CRITICAL",
                dedup_cluster=b02.dedup_cluster,
                summary=contradicted_reasons[:300],
                recommended_remediation="CORRECT_ANSWER",
                affected_component="answer_key",
            )
        )
    else:
        # INSUFFICIENT_EVIDENCE / CONFLICTING_SOURCES / UNKNOWN -> CRITICAL UNKNOWN on B02 (NEVER PASS, NEVER falsely FAIL as CONTRADICTED!)
        insuff_reason = "; ".join(
            d.rationale for d in keyed_details if d.verdict in {"INSUFFICIENT_EVIDENCE", "UNKNOWN"} and d.rationale
        ) or "; ".join(notes)
        c_results.append(
            CriterionResult(
                criterion_id="B01",
                group_id=b01.group_id,
                verdict="UNKNOWN" if not ind_span_ids else "PASS",
                ordinal_score=None if not ind_span_ids else 4.0,
                severity_if_failed=b01.severity,  # type: ignore[arg-type]
                dedup_cluster=b01.dedup_cluster,
                reason="Independent passages retrieved, but insufficient to entail keyed answer." if ind_span_ids else insuff_reason,
                stage="stage3_evidence",
                blocks_hard_gate=(not ind_span_ids),
            )
        )
        c_results.append(
            CriterionResult(
                criterion_id="B02",
                group_id=b02.group_id,
                verdict="UNKNOWN",
                ordinal_score=None,
                severity_if_failed=b02.severity,  # type: ignore[arg-type]
                dedup_cluster=b02.dedup_cluster,
                reason=f"Semantic entailment not established ({entailment_st}/{contradiction_st}): {insuff_reason[:260]}",
                stage="stage3_evidence",
                blocks_hard_gate=True,
            )
        )
        c_issues.append(
            EvaluationIssue(
                issue_id="ev_001_B02_insufficient",
                criterion_id="B02",
                severity="CRITICAL",
                dedup_cluster=b02.dedup_cluster,
                summary=insuff_reason[:300],
                recommended_remediation="RETRIEVE_ADDITIONAL_EVIDENCE",
                affected_component="evidence",
            )
        )

    # Check A03 unintended additional correct answer across distractors
    if unintended_opts:
        c_results.append(
            CriterionResult(
                criterion_id="A03",
                group_id=a03.group_id,
                verdict="FAIL",
                ordinal_score=0.0,
                severity_if_failed=a03.severity,  # type: ignore[arg-type]
                dedup_cluster=a03.dedup_cluster,
                reason=f"Distractor option(s) {unintended_opts} are also semantically entailed as correct answers.",
                stage="stage3_evidence",
                blocks_hard_gate=True,
            )
        )
        c_issues.append(
            EvaluationIssue(
                issue_id="ev_002_A03_unintended_answer",
                criterion_id="A03",
                severity="CRITICAL",
                dedup_cluster=a03.dedup_cluster,
                summary=f"Unintended correct distractor option(s): {unintended_opts}",
                recommended_remediation="REGENERATE_DISTRACTOR",
                affected_component="options",
            )
        )

    if unresolved_options and not unintended_opts:
        c_results.append(CriterionResult(criterion_id="A03", group_id="A", verdict="UNKNOWN",
                                         stage="stage3_evidence", blocks_hard_gate=True,
                                         reason="A distractor lacks evidence of incorrectness."))
    for result in c_results:
        result.evidence_refs = sorted({sid for d in validated_details for sid in d.evidence_span_ids})
    return report, c_results, c_issues
