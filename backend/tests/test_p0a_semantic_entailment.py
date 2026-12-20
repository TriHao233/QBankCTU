"""P0-A Comprehensive Semantic Entailment & Evidence Verification Adversarial Tests.

Verifies every P0-A contract requirement (Section 4.1 - 4.4 of FINAL_FIX_AND_CLEANUP_PROMPT):
- Zero lexical-overlap / cosine / coverage / CRAG-UNRESOLVED -> SUPPORTED / B02=PASS shortcuts.
- Explicit 6-dimension separation (source_integrity, citation_validity, relevance, entailment,
  contradiction, sufficiency).
- All 7 question types claim decomposition.
- Adversarial attacks: negation flip, subject swap, number/unit swap, order swap, condition flip,
  cause-effect reversal, conflicting sources, no-answer, valid citation not supporting answer,
  multi-passage synthesis, low-overlap valid paraphrase, unintended second correct distractor (A03),
  missing evidence for distractor (never treated as CONTRADICTED), unreferenced verdict downgrade,
  missing retriever/scope/semantic_verifier -> EVALUATION_INCOMPLETE, revoked/tampered source,
  and 99-score wrong answer blocked by Hard Quality Gate.
"""
from __future__ import annotations

from typing import Callable

import pytest

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParsedDocument, ParseContext
from modules.documents.ingest.parsers.common import make_block
from modules.evaluation.blind_solver import BlindComparisonOutcome, BlindSolverInput, BlindSolverResult
from modules.evaluation.deterministic_validator import CriterionResult
from modules.evaluation.evidence_verifier import (
    ClaimToVerify,
    ClaimVerificationDetail,
    EvidenceVerificationReport,
    SemanticVerificationResponse,
    decompose_question_claims,
    verify_evidence_independently,
)
from modules.evaluation.qqaf_catalog import applicable_criteria_for_question
from modules.evaluation.scoring_engine import (
    EvaluatorIndependenceError,
    IndependentEvaluatorPipeline,
    compute_qqaf_score,
)
from modules.generation.question_types_v3 import (
    ChoiceOption,
    FillInTheBlankQuestion,
    MatchingItem,
    MatchingQuestion,
    MultipleResponseQuestion,
    OrderingQuestion,
    QuestionV3,
    ResolvedEvidenceRef,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks


def _build_corpus(passages: list[str], doc_id: str = "doc-p0a", ver_id: str = "ver-p0a", subject_id: str = "subj-p0a"):
    ctx = ParseContext(
        document_id=doc_id,
        source_file_name="distributed_systems.md",
        source_uri="/uploads/distributed_systems.md",
        mime_type="text/markdown",
        document_type="md",
    )
    blocks = [
        make_block(
            ctx,
            location_key=f"b{i}",
            index=i,
            block_type="prose",
            content=txt,
            source_location={"line": i + 1},
            extractor="md",
            extraction_method="md",
        )
        for i, txt in enumerate(passages)
    ]
    parsed = ParsedDocument(
        document_id=doc_id,
        document_type="md",
        source_file_name="distributed_systems.md",
        source_uri="/uploads/distributed_systems.md",
        units=[
            DocumentUnit(
                unit_number=1,
                page_number=None,
                raw_text="\n\n".join(passages),
                content_blocks=blocks,
            )
        ],
    )
    canonical = build_canonical_document(parsed, document_version_id=ver_id)
    cs = build_parent_child_chunks(canonical)
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(cs, subject_id=subject_id)
    scope = RetrievalScope(allowed_document_version_ids=[ver_id], subject_id=subject_id)
    ev = retriever.retrieve(passages[0], scope=scope).evidences[0]
    ev_ref = ResolvedEvidenceRef(
        handle="E1",
        document_version_id=ev.document_version_id,
        block_id=ev.block_id,
        chunk_id=ev.chunk_id,
        source_span_ids=ev.source_span_ids,
        exact_source_text=ev.exact_source_text,
        content_hash=ev.content_hash,
    )
    return canonical, retriever, scope, ev_ref


def _make_sba(stem: str, opt_a: str, opt_b: str, ev_ref: ResolvedEvidenceRef, *, lang: str = "vi") -> SingleBestAnswerQuestion:
    return SingleBestAnswerQuestion(
        question_id="q-p0a-1",
        version_number=1,
        subject_id="subj-p0a",
        document_version_id=ev_ref.document_version_id,
        knowledge_unit_ids=["ku-1"],
        language=lang,  # type: ignore[arg-type]
        stem=stem,
        options=[
            ChoiceOption(option_id="A", text=opt_a, rationale="Key rationale."),
            ChoiceOption(option_id="B", text=opt_b, rationale="Distractor B rationale."),
            ChoiceOption(option_id="C", text="Lựa chọn nhiễu C khác hoàn toàn", rationale="Distractor C."),
            ChoiceOption(option_id="D", text="Lựa chọn nhiễu D khác hoàn toàn", rationale="Distractor D."),
        ],
        correct_option_id="A",
        explanation=f"{opt_a} dựa trên tài liệu nguồn.",
        source_evidence_handles=["E1"],
        resolved_evidences=[ev_ref],
        requested_bloom_level=2,
        generated_bloom_level=2,
        generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
    )


class _FuncSemanticVerifier:
    def __init__(
        self,
        fn: Callable[[QuestionV3, list[ClaimToVerify], list[str]], SemanticVerificationResponse],
        *,
        model_name: str = "gemma3:4b",
        model_family: str = "gemma3",
    ) -> None:
        self.model_name = model_name
        self.model_family = model_family
        self._fn = fn

    def verify_claims(
        self,
        *,
        question: QuestionV3,
        claims: list[ClaimToVerify],
        independent_evidences: list[str],
    ) -> SemanticVerificationResponse:
        return self._fn(question, claims, independent_evidences)


def test_p0a_fail_closed_without_semantic_verifier_despite_100pct_lexical_overlap():
    """Even with 100% word-for-word lexical overlap, semantic_verifier=None MUST NOT grant SUPPORTED or B02=PASS."""
    passage = "Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện."
    canonical, retriever, scope, ev_ref = _build_corpus([passage])
    q = _make_sba(
        "Cơ chế Transactional Outbox đảm bảo thuộc tính nào?",
        "Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện",
        "Transactional Outbox chỉ lưu log tạm thời",
        ev_ref,
    )
    report, results, issues = verify_evidence_independently(
        q, retriever=retriever, scope=scope, semantic_verifier=None, canonical_doc=canonical
    )
    assert report.diagnostic_lexical_overlap >= 0.90  # High overlap exists diagnostically
    assert report.verdict == "UNKNOWN"  # NEVER SUPPORTED!
    assert report.entailment == "UNKNOWN"
    assert report.verifier_method == "unverified_missing_semantic_verifier"
    b02 = next(r for r in results if r.criterion_id == "B02")
    assert b02.verdict == "UNKNOWN"
    assert b02.blocks_hard_gate is True
    assert len(issues) >= 1


def test_p0a_adversarial_negation_flip_high_lexical_overlap_caught_as_contradicted():
    """Audit failure case: 'Transactional Outbox không đảm bảo atomicity...' vs 'Transactional Outbox đảm bảo atomicity...'."""
    passage = "Transactional Outbox đảm bảo atomicity giữa ghi database và phát sự kiện."
    canonical, retriever, scope, ev_ref = _build_corpus([passage])
    q = _make_sba(
        "Phát biểu nào đúng về Transactional Outbox?",
        "Transactional Outbox không đảm bảo atomicity giữa ghi database và phát sự kiện",
        "Transactional Outbox tách biệt hoàn toàn với cơ sở dữ liệu",
        ev_ref,
    )

    def _negation_aware(_q, claims, _evs):
        return SemanticVerificationResponse(
            claim_verdicts=[
                ClaimVerificationDetail(
                    claim_id=c.claim_id,
                    role=c.role,
                    option_id=c.option_id,
                    verdict="CONTRADICTED" if c.role == "KEYED_ANSWER" else "INSUFFICIENT_EVIDENCE",
                    source_quote=_evs[0],
                    evidence_indices=[1] if c.role == "KEYED_ANSWER" else [],
                    rationale="Negation flip: source affirms 'đảm bảo atomicity', claim negates 'không đảm bảo'."
                    if c.role == "KEYED_ANSWER"
                    else "Not stated.",
                )
                for c in claims
            ],
            verifier_model="gemma3:4b",
        )

    report, results, _ = verify_evidence_independently(
        q,
        retriever=retriever,
        scope=scope,
        semantic_verifier=_FuncSemanticVerifier(_negation_aware),
        canonical_doc=canonical,
    )
    assert report.diagnostic_lexical_overlap >= 0.80  # Lexical overlap would have FALSELY passed!
    assert report.verdict == "CONTRADICTED"
    assert report.entailment == "CONTRADICTED"
    assert report.contradiction == "CONTRADICTION_DETECTED"
    verdicts = {r.criterion_id: r for r in results}
    assert verdicts["B02"].verdict == "FAIL"
    assert verdicts["B02"].blocks_hard_gate is True
    assert verdicts["A05"].verdict == "FAIL"
    assert verdicts["A05"].blocks_hard_gate is True


def test_p0a_low_lexical_overlap_valid_paraphrase_is_supported():
    """Semantic paraphrase with <0.25 lexical overlap MUST pass when entailed by source."""
    passage = "PostgreSQL sử dụng cơ chế FOR UPDATE SKIP LOCKED để các worker nhận việc mà không chặn nhau."
    canonical, retriever, scope, ev_ref = _build_corpus([passage])
    q = _make_sba(
        "Lợi ích của khóa hàng bỏ qua bản ghi đang bận trong hàng đợi công việc là gì?",
        "Cho phép nhiều tiến trình xử lý đồng thời lấy tác vụ rảnh mà tránh chờ đợi lẫn nhau",
        "Xóa bỏ hoàn toàn nhu cầu giao dịch ACID",
        ev_ref,
    )

    def _paraphrase_ok(_q, claims, _evs):
        return SemanticVerificationResponse(
            claim_verdicts=[
                ClaimVerificationDetail(
                    claim_id=c.claim_id,
                    role=c.role,
                    option_id=c.option_id,
                    verdict="SUPPORTED" if c.role == "KEYED_ANSWER" else "INSUFFICIENT_EVIDENCE",
                    source_quote=_evs[0],
                    evidence_indices=[1] if c.role == "KEYED_ANSWER" else [],
                    rationale="Accurate semantic paraphrase of FOR UPDATE SKIP LOCKED behavior."
                    if c.role == "KEYED_ANSWER"
                    else "Not mentioned.",
                )
                for c in claims
            ],
            verifier_model="gemma3:4b",
        )

    report, results, _ = verify_evidence_independently(
        q,
        retriever=retriever,
        scope=scope,
        semantic_verifier=_FuncSemanticVerifier(_paraphrase_ok),
        canonical_doc=canonical,
    )
    assert report.diagnostic_lexical_overlap < 0.30  # Low surface overlap
    assert report.claim_verdicts[0].verdict == "SUPPORTED"
    # The keyed paraphrase holds, but the unmentioned alternatives are still unresolved.
    assert report.verdict != "SUPPORTED"
    assert report.sufficiency != "SUFFICIENT"
    verdicts = {r.criterion_id: r.verdict for r in results}
    assert verdicts["B01"] == "PASS"
    assert verdicts["B02"] == "UNKNOWN"
    assert verdicts["A03"] == "UNKNOWN"


def test_p0a_unintended_second_correct_distractor_triggers_critical_a03():
    """If a distractor is ALSO semantically supported as a valid answer, A03 MUST FAIL (CRITICAL)."""
    passage = "Chỉ mục HNSW trong pgvector hỗ trợ khoảng cách cosine và khoảng cách Euclidean (L2)."
    canonical, retriever, scope, ev_ref = _build_corpus([passage])
    q = _make_sba(
        "Chỉ mục HNSW trong pgvector hỗ trợ phép đo khoảng cách nào?",
        "Khoảng cách cosine",
        "Khoảng cách Euclidean (L2)",  # Unintended second correct answer!
        ev_ref,
    )

    def _detect_dual_correct(_q, claims, _evs):
        out = []
        for c in claims:
            if c.option_id == "A":
                out.append(ClaimVerificationDetail(claim_id=c.claim_id, role=c.role, option_id="A", verdict="SUPPORTED", evidence_indices=[1]))
            elif c.option_id == "B":
                out.append(
                    ClaimVerificationDetail(
                        claim_id=c.claim_id,
                        role=c.role,
                        option_id="B",
                        verdict="SUPPORTED",
                        evidence_indices=[1],
                        source_quote=_evs[0],
                        unintended_valid_answer=True,
                        rationale="Euclidean (L2) is also explicitly supported as valid by [EV-1].",
                    )
                )
            else:
                out.append(ClaimVerificationDetail(claim_id=c.claim_id, role=c.role, option_id=c.option_id, verdict="INSUFFICIENT_EVIDENCE"))
        return SemanticVerificationResponse(claim_verdicts=out, verifier_model="gemma3:4b")

    report, results, issues = verify_evidence_independently(
        q,
        retriever=retriever,
        scope=scope,
        semantic_verifier=_FuncSemanticVerifier(_detect_dual_correct),
        canonical_doc=canonical,
    )
    assert report.unintended_correct_option_ids == ["B"]
    a03 = next(r for r in results if r.criterion_id == "A03")
    assert a03.verdict == "FAIL"
    assert a03.severity_if_failed == "CRITICAL"
    assert a03.blocks_hard_gate is True
    assert any(i.criterion_id == "A03" for i in issues)


def test_p0a_conflicting_sources_and_unreferenced_verdict_downgraded_fail_closed():
    passages = [
        "Tài liệu phần 1 quy định ngưỡng thời gian lease mặc định là 120 giây.",
        "Tài liệu phần 2 quy định ngưỡng thời gian lease mặc định là 300 giây.",
    ]
    canonical, retriever, scope, ev_ref = _build_corpus(passages)
    q = _make_sba(
        "Thời gian lease mặc định là bao nhiêu?",
        "120 giây",
        "600 giây",
        ev_ref,
    )

    # 1. Conflicting sources -> INSUFFICIENT_EVIDENCE + CONFLICTING_SOURCES + B02=UNKNOWN
    def _conflict(_q, claims, _evs):
        return SemanticVerificationResponse(
            conflicting_sources_detected=True,
            conflict_summary="Passage 1 states 120s while Passage 2 states 300s.",
            claim_verdicts=[
                ClaimVerificationDetail(claim_id=c.claim_id, role=c.role, option_id=c.option_id, verdict="INSUFFICIENT_EVIDENCE")
                for c in claims
            ],
            verifier_model="gemma3:4b",
        )

    rep_c, res_c, _ = verify_evidence_independently(
        q, retriever=retriever, scope=scope, semantic_verifier=_FuncSemanticVerifier(_conflict), canonical_doc=canonical
    )
    assert rep_c.contradiction == "CONFLICTING_SOURCES"
    assert rep_c.verdict == "INSUFFICIENT_EVIDENCE"
    assert next(r for r in res_c if r.criterion_id == "B02").verdict == "UNKNOWN"

    # 2. Verifier emits SUPPORTED with EMPTY evidence_indices -> downgraded fail-closed to UNKNOWN!
    def _unreferenced_supported(_q, claims, _evs):
        return SemanticVerificationResponse(
            claim_verdicts=[
                ClaimVerificationDetail(
                    claim_id=c.claim_id,
                    role=c.role,
                    option_id=c.option_id,
                    verdict="SUPPORTED" if c.role == "KEYED_ANSWER" else "INSUFFICIENT_EVIDENCE",
                    evidence_indices=[],  # Invalid: no cited passage!
                )
                for c in claims
            ],
            verifier_model="gemma3:4b",
        )

    rep_u, res_u, _ = verify_evidence_independently(
        q, retriever=retriever, scope=scope, semantic_verifier=_FuncSemanticVerifier(_unreferenced_supported), canonical_doc=canonical
    )
    assert rep_u.verdict != "SUPPORTED"
    assert next(r for r in res_u if r.criterion_id == "B02").verdict == "UNKNOWN"


def test_p0a_valid_citation_does_not_entail_unsupported_answer_and_revoked_source_blocked():
    passage = "BGE-M3 sinh vector nhúng có số chiều cố định là 1024."
    canonical, retriever, scope, ev_ref = _build_corpus([passage])
    q = _make_sba(
        "Thuật toán sắp xếp nào được dùng để huấn luyện BGE-M3?",
        "QuickSort song song trên GPU",
        "MergeSort ngoại vi",
        ev_ref,
    )

    def _no_answer(_q, claims, _evs):
        return SemanticVerificationResponse(
            claim_verdicts=[
                ClaimVerificationDetail(claim_id=c.claim_id, role=c.role, option_id=c.option_id, verdict="INSUFFICIENT_EVIDENCE")
                for c in claims
            ],
            verifier_model="gemma3:4b",
        )

    rep, res, _ = verify_evidence_independently(
        q, retriever=retriever, scope=scope, semantic_verifier=_FuncSemanticVerifier(_no_answer), canonical_doc=canonical
    )
    # Separated epistemic dimensions proven:
    assert rep.source_integrity == "VALID"
    assert rep.citation_validity == "VALID"
    assert rep.entailment == "INSUFFICIENT_EVIDENCE"
    assert rep.sufficiency == "INSUFFICIENT"
    assert rep.verdict == "INSUFFICIENT_EVIDENCE"
    assert next(r for r in res if r.criterion_id == "B02").verdict == "UNKNOWN"

    # Revoked source -> source_integrity=REVOKED, B01=FAIL (CRITICAL)
    rep_rev, res_rev, _ = verify_evidence_independently(
        q, retriever=retriever, scope=scope, semantic_verifier=_FuncSemanticVerifier(_no_answer), canonical_doc=canonical, source_revoked=True
    )
    assert rep_rev.source_integrity == "REVOKED"
    assert next(r for r in res_rev if r.criterion_id == "B01").verdict == "FAIL"


def test_p0a_99_score_wrong_answer_always_blocked_by_hard_gate():
    """Even if 69 other criteria score 5/5 (weighted score > 95), a wrong/contradicted answer is ALWAYS blocked."""
    passage = "Hàng đợi (Queue) hoạt động theo nguyên tắc FIFO."
    _, _, _, ev_ref = _build_corpus([passage])
    q = _make_sba("Hàng đợi hoạt động theo nguyên tắc nào?", "LIFO", "FIFO", ev_ref)
    app, _ = applicable_criteria_for_question("SINGLE_BEST_ANSWER")
    mostly_perfect = [
        CriterionResult(
            criterion_id=c.criterion_id,
            group_id=c.group_id,
            verdict="FAIL" if c.criterion_id == "B02" else "PASS",
            ordinal_score=0.0 if c.criterion_id == "B02" else 5.0,
            severity_if_failed=c.severity,  # type: ignore[arg-type]
            blocks_hard_gate=(c.criterion_id == "B02"),
            evidence_refs=ev_ref.source_span_ids,
            reason="Synthetic gate fixture",
        )
        for c in app
    ]
    bs_ok = BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED")
    ev_contra = EvidenceVerificationReport(
        independent_span_ids=ev_ref.source_span_ids,
        verdict="CONTRADICTED",
        entailment="CONTRADICTED",
        contradiction="CONTRADICTION_DETECTED",
        verifier_method="model_b_semantic_entailment",
        coverage_ratio=1.0,
        loops_executed=1,
    )
    _, _, score, gate_ok, blockers, decision = compute_qqaf_score(q, mostly_perfect, [], bs_ok, ev_contra)
    assert score > 95.0  # High weighted score!
    assert gate_ok is False  # Hard Gate STILL blocks!
    assert decision == "AI_FAILED"
    assert any("EVIDENCE_CONTRADICTED" in b for b in blockers)


def test_p0a_semantic_verifier_same_family_rejected_and_error_maps_to_evaluation_error():
    passage = "Ngăn xếp (Stack) hoạt động theo nguyên tắc LIFO."
    canonical, retriever, scope, ev_ref = _build_corpus([passage])
    q = _make_sba("Ngăn xếp hoạt động theo nguyên tắc nào?", "LIFO", "FIFO", ev_ref)

    class _BS:
        model_name = "gemma3:4b"
        model_family = "gemma3"

        def solve_blind(self, inp: BlindSolverInput) -> BlindSolverResult:
            return BlindSolverResult(
                question_id=inp.question_id,
                version_number=inp.version_number,
                evaluator_model=self.model_name,
                evaluator_family=self.model_family,
                solvability_status="SOLVED",
                solved_response="A",
                reasoning="ok",
            )

    class _Ped:
        model_name = "gemma3:4b"
        model_family = "gemma3"

        def evaluate_pedagogical(self, _q, cids, _ev):
            return [CriterionResult(criterion_id=c, group_id=c[0], verdict="PASS", ordinal_score=5.0) for c in cids], [], {}

    # 1. Same-family semantic_verifier rejected (Dual-LLM independence)
    same_family_sem = _FuncSemanticVerifier(lambda _q, _c, _e: SemanticVerificationResponse(), model_name="qwen3.5:9b", model_family="qwen3.5")
    pipe_same = IndependentEvaluatorPipeline(blind_solver=_BS(), pedagogical_evaluator=_Ped(), semantic_verifier=same_family_sem, retriever=retriever)
    with pytest.raises(EvaluatorIndependenceError):
        pipe_same.evaluate(q, canonical_doc=canonical, scope=scope)

    # 2. Runtime exception in semantic_verifier -> EVALUATION_ERROR (retryable, never AI_FAILED!)
    def _boom(_q, _c, _e):
        raise TimeoutError("Ollama timeout during entailment check")

    pipe_err = IndependentEvaluatorPipeline(
        blind_solver=_BS(), pedagogical_evaluator=_Ped(), semantic_verifier=_FuncSemanticVerifier(_boom), retriever=retriever
    )
    rep = pipe_err.evaluate(q, canonical_doc=canonical, scope=scope)
    assert rep.decision == "EVALUATION_ERROR"
    assert rep.retry_eligible is True
    assert rep.hard_gate_passed is False


def test_p0a_claim_decomposition_covers_all_7_question_types():
    _, _, _, ev_ref = _build_corpus(["Nguồn tài liệu chuẩn cho cả 7 loại câu hỏi."])
    base = dict(
        question_id="q-t",
        version_number=1,
        subject_id="subj-p0a",
        document_version_id=ev_ref.document_version_id,
        knowledge_unit_ids=["ku-1"],
        language="vi",
        explanation="Giải thích theo tài liệu nguồn.",
        source_evidence_handles=["E1"],
        resolved_evidences=[ev_ref],
        requested_bloom_level=2,
        generated_bloom_level=2,
    )
    opts = [
        ChoiceOption(option_id="A", text="Đáp án A", rationale="r"),
        ChoiceOption(option_id="B", text="Đáp án B", rationale="r"),
        ChoiceOption(option_id="C", text="Đáp án C", rationale="r"),
        ChoiceOption(option_id="D", text="Đáp án D", rationale="r"),
    ]
    all_7: list[QuestionV3] = [
        SingleBestAnswerQuestion(**base, stem="Câu 1?", options=opts, correct_option_id="A"),
        MultipleResponseQuestion(**base, stem="Câu 2?", options=opts, correct_option_ids=["A", "B"]),
        TrueFalseQuestion(**base, stem="Mệnh đề sai.", correct_boolean=False, false_basis_explanation="Thực tế ngược lại."),
        FillInTheBlankQuestion(**base, interaction_mode="constructed_response", stem="Cơ chế ___ đảm bảo.", accepted_answers=["Outbox", "Transactional Outbox"]),
        MatchingQuestion(
            **base,
            stem="Ghép cặp đúng:",
            left_items=[MatchingItem(item_id="L1", text="Stack"), MatchingItem(item_id="L2", text="Queue"), MatchingItem(item_id="L3", text="Hash")],
            right_items=[MatchingItem(item_id="R1", text="LIFO"), MatchingItem(item_id="R2", text="FIFO"), MatchingItem(item_id="R3", text="O(1)"), MatchingItem(item_id="R4", text="Tree")],
            correct_pairs={"L1": "R1", "L2": "R2", "L3": "R3"},
        ),
        OrderingQuestion(
            **base,
            stem="Sắp xếp đúng thứ tự:",
            items=[MatchingItem(item_id="1", text="Bước 1"), MatchingItem(item_id="2", text="Bước 2"), MatchingItem(item_id="3", text="Bước 3")],
            correct_order=["1", "2", "3"],
        ),
        ScenarioBasedQuestion(**base, stimulus="Tình huống thực tế hệ thống phân tán.", stem="Chọn phương án:", response_interaction="single_choice", options=opts, correct_option_ids=["A"]),
    ]
    for q in all_7:
        claims = decompose_question_claims(q)
        assert len(claims) >= 1, f"Zero claims decomposed for {q.question_type}"
        assert any(c.role == "KEYED_ANSWER" for c in claims), f"Missing KEYED_ANSWER claim for {q.question_type}"

def test_atomic_transport_label_never_supplies_or_repairs_an_invalid_citation():
    from modules.evaluation.ollama_v3_clients import _parse_atomic_citation

    src = ["X = 10 ms.", "Y = 2 s."]
    assert _parse_atomic_citation(["EV-1"], "[EV-1] X = 10 ms.", src) == ([1], src[0])
    assert _parse_atomic_citation(["EV-2"], src[1], src) == ([2], src[1])
    for tags, text in [([], src[0]), (["EV-1", "EV-9"], src[0]), (["EV-1"], "[EV-2] "+src[0]),
                       (["EV-1"], "X = 10 s."), (["EV-1"], src[1]), (["EV-1"], ""), ("EV-1", src[0])]:
        assert not _parse_atomic_citation(tags, text, src)[0]

def test_source_quote_candidates_preserve_units_accents_and_visibility():
    from modules.evaluation.ollama_v3_clients import _source_sentences

    sources = ["Độ trễ 1.25 ms. FIFO!\nNext row", "Z"*901, "FIFO!"]
    assert _source_sentences(sources) == ["NONE", "Độ trễ 1.25 ms.", "FIFO!", "Next row"]

@pytest.mark.parametrize(("explanation", "tag", "error"), [
    (" ", "EV-1", "MISSING_RATIONALE"),
    (True, "EV-1", "MISSING_RATIONALE"),
    ("Source directly confirms this feature.", "EV-7", "UNBOUND_CITATION"),
    ("Not supported by the source.", "EV-1", "INCONSISTENT_RATIONALE"),
])
def test_atomic_explanation_is_required_and_distinct_from_bad_citation(monkeypatch, explanation, tag, error):
    from modules.evaluation import ollama_v3_clients as clients

    passage = "PostgreSQL uses FOR UPDATE SKIP LOCKED to skip locked rows."
    canonical, retriever, scope, ref = _build_corpus([passage])
    q = _make_sba("What does FOR UPDATE SKIP LOCKED in PostgreSQL do?",
                  "It skips rows that have been locked.", "It deletes all rows.", ref)

    def model(**kwargs):
        assert kwargs["json_schema"]["properties"]["difference_analysis"]["minLength"] == 1
        return dict(source_quote=passage, sources_internally_conflict=False, conflict_note="",
                    difference_analysis=explanation, verdict="SUPPORTED", cited_passages=[tag]), {}

    monkeypatch.setattr(clients, "_ollama_chat_json", model)
    verifier = clients.OllamaSemanticEvidenceVerifier()
    report, _, _ = verify_evidence_independently(
        q, retriever=retriever, scope=scope, semantic_verifier=verifier, canonical_doc=canonical,
    )
    first = report.claim_verdicts[0]
    assert first.verdict == "UNKNOWN" and not first.evidence_span_ids
    assert error in first.rationale
    telemetry = verifier.last_telemetry["sub_calls"][0]
    assert telemetry["rationale_present"] == (error != "MISSING_RATIONALE")
    assert telemetry["exact_quote_in_cited_passage"] == (tag == "EV-1")
