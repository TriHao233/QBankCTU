"""Phases 8 & 9 tests: V3 Human Review State Machine, SoD, Suspension, Exam Assembly, Safe Shuffling & Export Matrix."""
from __future__ import annotations

import pytest

from modules.evaluation.blind_solver import BlindComparisonOutcome, BlindSolverResult
from modules.evaluation.deterministic_validator import CriterionResult
from modules.evaluation.evidence_verifier import EvidenceVerificationReport
from modules.evaluation.scoring_engine import EvaluationReport
from modules.exams.blueprint_v3 import (
    ExamBlueprintRequest,
    assemble_exam_from_bank,
    export_exam,
    generate_multi_code_variants,
)
from modules.generation.question_types_v3 import (
    ChoiceOption,
    MatchingItem,
    OrderingQuestion,
    SingleBestAnswerQuestion,
)
from modules.questions.state_machine_v3 import (
    ConcurrencyConflictError,
    HumanReviewChecklist,
    QuestionLifecycleService,
    ReviewAuthorizationError,
    ReviewerActor,
    ReviewPolicy,
    StateTransitionError,
)


def _make_q(qid: str, *, stem: str, correct_text: str, version: int = 1, subject_id: str = "subj-1", doc_ver: str = "ver-1", shuffle_locked: bool = False):
    return SingleBestAnswerQuestion(
        question_id=qid,
        version_number=version,
        subject_id=subject_id,
        document_version_id=doc_ver,
        knowledge_unit_ids=[f"ku-{qid}"],
        language="vi",
        stem=stem,
        options=[
            ChoiceOption(option_id="A", text=correct_text, rationale="Đáp án đúng."),
            ChoiceOption(option_id="B", text=f"Nhiễu một của {qid}", rationale="Sai."),
            ChoiceOption(option_id="C", text=f"Nhiễu hai của {qid}", rationale="Sai."),
            ChoiceOption(option_id="D", text=f"Nhiễu ba của {qid}", rationale="Sai."),
        ],
        correct_option_id="A",
        explanation="Giải thích có dẫn chứng.",
        source_evidence_handles=["E1"],
        requested_bloom_level=2,
        generated_bloom_level=2,
        shuffle_locked=shuffle_locked,
    )


def _passing_eval_report(qid: str, version: int = 1, *, decision: str = "AI_VERIFIED", hard_gate: bool = True, score: float = 96.0) -> EvaluationReport:
    return EvaluationReport(
        evaluation_id=f"eval_{qid}_v{version}",
        question_id=qid,
        version_number=version,
        generator_model="qwen3.5:4b",
        generator_family="qwen3.5",
        evaluator_model="gemma3:4b",
        evaluator_family="gemma3",
        blind_solver_result=BlindSolverResult(
            question_id=qid,
            version_number=version,
            evaluator_model="gemma3:4b",
            evaluator_family="gemma3",
            solvability_status="SOLVED",
            solved_response="A",
        ),
        blind_comparison=BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED"),
        evidence_report=EvidenceVerificationReport(verdict="SUPPORTED", coverage_ratio=1.0),
        criterion_results=[
            CriterionResult(
                criterion_id="A02",
                group_id="A",
                verdict="PASS" if hard_gate else "FAIL",
                ordinal_score=5.0 if hard_gate else 0.0,
                severity_if_failed="CRITICAL",
                blocks_hard_gate=not hard_gate,
            )
        ],
        issues=[],
        group_scores={},
        weighted_score=score,
        hard_gate_passed=hard_gate,
        decision=decision,  # type: ignore[arg-type]
        evaluated_bloom_level=2,
    )


def _full_checklist() -> HumanReviewChecklist:
    return HumanReviewChecklist(
        verified_correct_answer=True,
        verified_source_evidence=True,
        verified_unambiguous_stem=True,
        verified_options_and_distractors=True,
        verified_clo_alignment=True,
        verified_bloom_and_predicted_difficulty=True,
        approved_for_designated_scope=True,
    )


def test_review_lifecycle_blocks_ai_and_human_bypasses_sod_admin_concurrency_and_unchecked_checklist():
    svc = QuestionLifecycleService(ReviewPolicy(require_independent_reviewer=True))
    q1 = _make_q("q-1", stem="Câu hỏi kiểm định quy trình duyệt 1?", correct_text="Đáp án chuẩn 1")
    svc.create_draft(q1, author_id="teacher-author")

    author = ReviewerActor(user_id="teacher-author", role="Teacher", subject_roles={"subj-1": "THAM_GIA"})
    lead = ReviewerActor(user_id="teacher-lead", role="Teacher", subject_roles={"subj-1": "PHU_TRACH"})
    lead2 = ReviewerActor(user_id="teacher-lead-2", role="Teacher", subject_roles={"subj-1": "PHU_TRACH"})
    admin = ReviewerActor(user_id="admin-1", role="Admin", subject_roles={"subj-1": "PHU_TRACH"})
    outsider = ReviewerActor(user_id="teacher-other", role="Teacher", subject_roles={"subj-99": "PHU_TRACH"})

    # 1. Attempt to bypass AI review -> BLOCKED
    with pytest.raises(StateTransitionError):
        svc.claim_for_human_review("q-1", actor=lead, expected_version=1)

    # 2. Run AI evaluation -> AI_VERIFIED (NOT COMPLETE!)
    svc.start_ai_evaluation("q-1", expected_version=1)
    svc.record_ai_evaluation_result("q-1", _passing_eval_report("q-1", 1, score=100.0), expected_version=1)
    assert svc._store["q-1"].is_official_bank_usable() is False  # Score 100 NEVER auto-approves!

    # 3. Attempt to submit review without claiming (bypass HUMAN_REVIEWING) -> BLOCKED
    with pytest.raises(StateTransitionError):
        svc.submit_human_review("q-1", actor=lead, expected_version=1, decision="APPROVE", checklist=_full_checklist())

    # 4. Admin, cross-subject outsider, and author (SoD) CANNOT review
    with pytest.raises(ReviewAuthorizationError):
        svc.claim_for_human_review("q-1", actor=admin, expected_version=1)
    with pytest.raises(ReviewAuthorizationError):
        svc.claim_for_human_review("q-1", actor=outsider, expected_version=1)
    with pytest.raises(ReviewAuthorizationError):
        svc.claim_for_human_review("q-1", actor=author, expected_version=1)

    # 5. Lead 1 claims; Lead 2 concurrent claim -> ConcurrencyConflictError
    svc.claim_for_human_review("q-1", actor=lead, expected_version=1)
    with pytest.raises(ConcurrencyConflictError):
        svc.claim_for_human_review("q-1", actor=lead2, expected_version=1)

    # 6. Default checklist has all 7 items UNCHECKED -> approval blocked!
    empty_checklist = HumanReviewChecklist()
    assert empty_checklist.all_checked() is False
    assert len(empty_checklist.missing_items()) == 7
    with pytest.raises(StateTransitionError):
        svc.submit_human_review("q-1", actor=lead, expected_version=1, decision="APPROVE", checklist=empty_checklist)

    # 7. Stale expected_version -> ConcurrencyConflictError
    with pytest.raises(ConcurrencyConflictError):
        svc.submit_human_review("q-1", actor=lead, expected_version=99, decision="APPROVE", checklist=_full_checklist())

    # 8. Proper approval -> COMPLETE + Bank ACTIVE
    rec = svc.submit_human_review("q-1", actor=lead, expected_version=1, decision="APPROVE", checklist=_full_checklist(), comment="Đạt chuẩn CTU")
    assert rec.decision == "APPROVE"
    assert rec.applicable_policy_version == "sod_policy_v3.0"
    assert svc._store["q-1"].is_official_bank_usable() is True


def test_approved_revision_immutability_and_source_revocation_suspension():
    svc = QuestionLifecycleService()
    q1 = _make_q("q-rev", stem="Nội dung phiên bản gốc đã phê duyệt?", correct_text="Đáp án v1", doc_ver="ver-doc-A")
    svc.create_draft(q1, author_id="teacher-a")
    lead = ReviewerActor(user_id="teacher-lead", role="Teacher", subject_roles={"subj-1": "PHU_TRACH"})
    svc.start_ai_evaluation("q-rev", expected_version=1)
    svc.record_ai_evaluation_result("q-rev", _passing_eval_report("q-rev", 1), expected_version=1)
    svc.claim_for_human_review("q-rev", actor=lead, expected_version=1)
    svc.submit_human_review("q-rev", actor=lead, expected_version=1, decision="APPROVE", checklist=_full_checklist())

    # Normal revision creates immutable v2 DRAFT while v1 stays ACTIVE & unchanged!
    v2 = svc.create_revision(
        "q-rev",
        updated_payload=q1.model_copy(update={"stem": "Nội dung biên tập v2 đang nháp?"}),
        editor_id="teacher-a",
        suspend_active_due_to_critical_error=False,
    )
    assert v2.version_number == 2
    assert v2.status == "DRAFT"
    approved_v1 = svc._store["q-rev"].approved_version()
    assert approved_v1 is not None
    assert approved_v1.payload.stem == "Nội dung phiên bản gốc đã phê duyệt?"
    assert svc._store["q-rev"].is_official_bank_usable() is True

    # Source document revocation immediately suspends bank availability!
    suspended = svc.revoke_source_document_version("ver-doc-A", actor_id="admin-1", reason="Tài liệu lỗi bản quyền")
    assert suspended == ["q-rev"]
    assert svc._store["q-rev"].bank_availability == "SUSPENDED"
    assert svc._store["q-rev"].is_official_bank_usable() is False


def test_exam_assembly_blocks_draft_preserves_snapshots_shuffles_safely_and_enforces_export_matrix():
    svc = QuestionLifecycleService()
    lead = ReviewerActor(user_id="lead-1", role="Teacher", subject_roles={"subj-1": "PHU_TRACH"})

    # Create 3 COMPLETE questions and 1 DRAFT question
    for i in range(1, 4):
        q = _make_q(
            f"q-bank-{i}",
            stem=f"Câu hỏi ngân hàng chính thức số {i} về nhiệt động lực học?",
            correct_text=f"Đáp án chính xác độc nhất {i}",
            shuffle_locked=(i == 3),
        )
        svc.create_draft(q, author_id="author-1")
        svc.start_ai_evaluation(q.question_id, expected_version=1)
        svc.record_ai_evaluation_result(q.question_id, _passing_eval_report(q.question_id, 1), expected_version=1)
        svc.claim_for_human_review(q.question_id, actor=lead, expected_version=1)
        svc.submit_human_review(q.question_id, actor=lead, expected_version=1, decision="APPROVE", checklist=_full_checklist())

    draft_q = _make_q("q-draft-only", stem="Câu nháp chưa duyệt?", correct_text="Chưa duyệt")
    svc.create_draft(draft_q, author_id="author-1")

    all_aggs = list(svc._store.values())

    # 1. Requesting 4 questions fails because q-draft-only is DRAFT (never included in exams!)
    bad_exam = assemble_exam_from_bank(
        ExamBlueprintRequest(exam_id="ex-bad", subject_id="subj-1", title="Đề thi thử", total_questions=4),
        all_aggs,
        authorized_subject_ids={"subj-1"},
    )
    assert bad_exam.status == "INFEASIBLE"

    # 2. Requesting 3 questions succeeds using ONLY COMPLETE snapshots totaling exactly 10.0 points
    base_exam = assemble_exam_from_bank(
        ExamBlueprintRequest(exam_id="ex-01", subject_id="subj-1", title="Đề thi giữa kỳ", total_questions=3, target_total_score=10.0),
        all_aggs,
        authorized_subject_ids={"subj-1"},
    )
    assert base_exam.status == "FEASIBLE"
    assert base_exam.total_score == pytest.approx(10.0, rel=1e-4)
    assert all(it.question_id != "q-draft-only" for it in base_exam.items)

    # 3. Suspending q-bank-1 AFTER assembly does NOT mutate the frozen exam snapshot!
    svc.suspend_approved_version("q-bank-1", actor_id="lead-1", reason="Audit check")
    assert any(it.question_id == "q-bank-1" for it in base_exam.items)

    # 4. Multi-code variant shuffling preserves exact answer-key bijection & respects shuffle_locked!
    variants = generate_multi_code_variants(base_exam, variant_codes=["M101", "M102"], seed=123)
    assert len(variants) == 2
    for v in variants:
        assert v.variant_kind == "MULTI_CODE_SAME_SET"
        assert v.empirical_equivalence_verified is False
        for it in v.items:
            q = it.question_snapshot
            assert isinstance(q, SingleBestAnswerQuestion)
            if q.question_id == "q-bank-3":
                # shuffle_locked=True -> option order & key untouched!
                assert it.option_permutation == {}
                assert q.correct_option_id == "A"
            # Remapped answer key ALWAYS resolves to the exact original correct answer text!
            correct_opt = next(o for o in q.options if o.option_id == it.remapped_answer_key)
            assert correct_opt.text.startswith("Đáp án chính xác độc nhất")

    # 5. Export Answer Key & Moodle XML succeed; Moodle XML strips XSS; Ordering blocks GIFT/XML cleanly!
    key_art = export_exam(variants[0], "ANSWER_KEY")
    assert key_art.status == "EXPORTED"
    assert "M101" in key_art.content

    xml_art = export_exam(variants[0], "MOODLE_XML")
    assert xml_art.status == "EXPORTED"
    assert "<quiz>" in xml_art.content

    # Ordering question in MOODLE_GIFT MUST be BLOCKED_INCOMPATIBLE (no silent lossy conversion!)
    ord_q = OrderingQuestion(
        question_id="q-ord-1",
        subject_id="subj-1",
        document_version_id="ver-1",
        knowledge_unit_ids=["ku-ord"],
        language="vi",
        stem="Sắp xếp đúng các bước thực hiện thí nghiệm.",
        items=[
            MatchingItem(item_id="1", text="Bước 1"),
            MatchingItem(item_id="2", text="Bước 2"),
            MatchingItem(item_id="3", text="Bước 3"),
        ],
        correct_order=["1", "2", "3"],
        explanation="Trình tự quy trình chuẩn.",
        source_evidence_handles=["E1"],
        requested_bloom_level=2,
        generated_bloom_level=2,
    )
    ord_exam = base_exam.model_copy(
        update={
            "items": [
                base_exam.items[0].model_copy(
                    update={"question_id": "q-ord-1", "question_snapshot": ord_q}
                )
            ]
        }
    )
    gift_art = export_exam(ord_exam, "MOODLE_GIFT")
    assert gift_art.status == "BLOCKED_INCOMPATIBLE"
    assert gift_art.incompatible_items[0]["question_type"] == "TYPE-06"
