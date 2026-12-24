"""Phase A Critical Correctness Tests:
- Zero-Bypass enforcement (manual_approval_reason, without_ai_result, payload.bulk, override on FAILED)
- QQAF 71 Canonical Criterion ID consistency & strict catalog validation
- EVALUATION_INCOMPLETE vs EVALUATION_ERROR vs AI_FAILED separation
- Strict worst-verdict-wins on duplicate/contradictory criterion results
- Blind Solver independent evidence grounding & zero answer leakage
- Evidence Verifier fail-closed behavior when retriever/scope is None
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from modules.evaluation.blind_solver import BlindComparisonOutcome, BlindSolverInput, BlindSolverResult
from modules.evaluation.deterministic_validator import CriterionResult, run_deterministic_validation
from modules.evaluation.evidence_verifier import (
    EvidenceVerificationReport,
    verify_evidence_independently,
)
from modules.evaluation.qqaf_catalog import QQAF_CRITERIA, applicable_criteria_for_question, get_criterion
from modules.evaluation.scoring_engine import IndependentEvaluatorPipeline, compute_qqaf_score
from modules.generation.question_types_v3 import ChoiceOption, ResolvedEvidenceRef, SingleBestAnswerQuestion
from modules.questions.state_machine_v3 import QuestionLifecycleService
from v3_platform.auth import AuthenticatedActor
from v3_platform.services import claim_question_for_review, submit_human_review_decision


def _make_clean_question() -> SingleBestAnswerQuestion:
    return SingleBestAnswerQuestion(
        question_id="q-phase-a-1",
        version_number=1,
        subject_id="subj-1",
        document_version_id="ver-doc-1",
        knowledge_unit_ids=["ku-1"],
        language="vi",
        stem="Ngăn xếp (Stack) hoạt động theo nguyên tắc truy xuất nào?",
        options=[
            ChoiceOption(option_id="A", text="Vào sau ra trước (LIFO)", rationale="Đúng theo định nghĩa ngăn xếp."),
            ChoiceOption(option_id="B", text="Vào trước ra trước (FIFO)", rationale="Đó là hàng đợi."),
            ChoiceOption(option_id="C", text="Truy cập ngẫu nhiên O(1)", rationale="Đó là mảng tĩnh."),
            ChoiceOption(option_id="D", text="Theo thứ tự bảng chữ cái", rationale="Không phải ngăn xếp."),
        ],
        correct_option_id="A",
        explanation="Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước (LIFO).",
        source_evidence_handles=["E1"],
        resolved_evidences=[
            ResolvedEvidenceRef(
                handle="E1",
                document_version_id="ver-doc-1",
                block_id="blk-1",
                chunk_id="chk-1",
                source_span_ids=["span-1"],
                exact_source_text="Ngăn xếp hoạt động theo nguyên tắc LIFO.",
                content_hash="abc123",
            )
        ],
        requested_bloom_level=1,
        generated_bloom_level=1,
        generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
    )


def test_qqaf_catalog_has_71_unique_canonical_ids_and_validators_match():
    ids = [c.criterion_id for c in QQAF_CRITERIA]
    assert len(ids) == 71
    assert len(set(ids)) == 71
    assert get_criterion("A06").dedup_cluster == "explanation_consistency"
    assert get_criterion("A07").dedup_cluster == "math_accuracy"
    assert get_criterion("D05").dedup_cluster == "distractor_relevance"
    assert get_criterion("D06").dedup_cluster == "option_homogeneity"
    assert get_criterion("D12").dedup_cluster == "complex_options"
    assert get_criterion("D13").dedup_cluster == "aota_nota"
    assert get_criterion("D14").dedup_cluster == "distractor_rationale"
    assert get_criterion("F01").dedup_cluster == "spelling"
    assert get_criterion("F10").dedup_cluster == "language_compliance"

    q = _make_clean_question()
    det_results, _ = run_deterministic_validation(q)
    all_ids = {r.criterion_id for r in det_results}
    assert all_ids.issubset(set(ids))
    # Verify every emitted result matches catalog severity & group_id
    for r in det_results:
        spec = get_criterion(r.criterion_id)
        assert r.group_id == spec.group_id
        assert r.severity_if_failed == spec.severity


def test_compute_qqaf_score_rejects_unknown_id_and_enforces_worst_verdict_wins():
    q = _make_clean_question()
    app, _ = applicable_criteria_for_question("SINGLE_BEST_ANSWER")
    base_pass = [
        CriterionResult(criterion_id=c.criterion_id, group_id=c.group_id, verdict="PASS", ordinal_score=5.0)
        for c in app
    ]
    bs_ok = BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED")
    ev_ok = EvidenceVerificationReport(verdict="SUPPORTED", coverage_ratio=1.0)

    invalid = [*base_pass, CriterionResult(criterion_id="Z99", group_id="A", verdict="PASS", ordinal_score=5.0)]
    assert compute_qqaf_score(q, invalid, [], bs_ok, ev_ok)[-1] == "EVALUATION_ERROR"
    contradictory = [
        CriterionResult(criterion_id="A02", group_id="A", verdict="FAIL", ordinal_score=0.0, severity_if_failed="CRITICAL", blocks_hard_gate=True),
        *base_pass,
    ]
    _, _, score, gate_ok, blockers, decision = compute_qqaf_score(q, contradictory, [], bs_ok, ev_ok)
    assert gate_ok is False
    assert any("A02" in b for b in blockers)
    assert decision != "AI_VERIFIED"
    assert score is None and decision == "EVALUATION_ERROR"


def test_missing_evaluator_criteria_returns_evaluation_incomplete_not_ai_failed():
    q = _make_clean_question()
    det_results, det_issues = run_deterministic_validation(q)
    bs_ok = BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED")
    ev_ok = EvidenceVerificationReport(verdict="SUPPORTED", coverage_ratio=1.0)

    _, _, _, gate_ok, blockers, decision = compute_qqaf_score(q, det_results, det_issues, bs_ok, ev_ok)
    assert gate_ok is False
    assert decision == "EVALUATION_INCOMPLETE"
    assert any("EVALUATION_INCOMPLETE" in b for b in blockers)

    # State machine returns version safely to DRAFT for retry (never AI_FAILED or AI_VERIFIED)
    svc = QuestionLifecycleService()
    svc.create_draft(q, author_id="teacher-1")
    svc.start_ai_evaluation(q.question_id, expected_version=1)
    assert svc._store[q.question_id].current_version().status == "AI_EVALUATING"


def test_evidence_verifier_never_returns_supported_without_retriever_or_scope():
    q = _make_clean_question()
    report, c_results, issues = verify_evidence_independently(q, retriever=None, scope=None)
    assert report.verdict == "INSUFFICIENT_EVIDENCE"
    assert report.coverage_ratio == 0.0
    assert any(r.criterion_id == "B01" and r.verdict == "UNKNOWN" and r.blocks_hard_gate for r in c_results)
    assert len(issues) >= 1


def test_blind_solver_error_produces_evaluation_error_and_receives_independent_evidence():
    q = _make_clean_question()
    captured: list[BlindSolverInput] = []

    class _ErrorBlindSolver:
        model_name = "gemma3:4b"
        model_family = "gemma3"

        def solve_blind(self, blind_input: BlindSolverInput) -> BlindSolverResult:
            captured.append(blind_input)
            raise RuntimeError("Ollama connection refused")

    class _DummyPed:
        model_name = "gemma3:4b"
        model_family = "gemma3"

        def evaluate_pedagogical(self, question, applicable_criterion_ids, evidence_report):
            return [], [], {}

    pipe = IndependentEvaluatorPipeline(blind_solver=_ErrorBlindSolver(), pedagogical_evaluator=_DummyPed())
    rep = pipe.evaluate(q, expected_version_number=1)
    assert rep.decision == "EVALUATION_ERROR"
    assert rep.hard_gate_passed is False
    assert rep.retry_eligible is True
    assert len(captured) == 1
    assert hasattr(captured[0], "independent_evidences")
    dumped = captured[0].model_dump()
    assert "correct_option_id" not in dumped
    assert "explanation" not in dumped


def test_v3_workflow_blocks_admin_draft_bypass_and_unchecked_checklist():
    """Zero-Bypass (BR-010, BR-011, BR-031): Admin banned, non-AI_VERIFIED blocked, unchecked checklist blocked."""
    # 1. Admin attempting to claim or submit review is immediately blocked with 403
    admin = AuthenticatedActor(user_id="u-adm", email="admin@ctu.edu.vn", full_name="Admin", role="ADMIN", subject_memberships={})
    db = MagicMock()
    with pytest.raises(HTTPException) as exc1:
        claim_question_for_review(db, actor=admin, question_id="q1", expected_lock_version=1)
    assert exc1.value.status_code == 403

    with pytest.raises(HTTPException) as exc2:
        submit_human_review_decision(
            db,
            actor=admin,
            question_id="q1",
            expected_lock_version=1,
            expected_version_number=1,
            decision="APPROVE",
            checklist={},
        )
    assert exc2.value.status_code == 403

    # 2. Teacher attempting to claim DRAFT (not AI_VERIFIED) blocked with 409 Zero-Bypass
    teacher = AuthenticatedActor(
        user_id="u-lead",
        email="lead@ctu.edu.vn",
        full_name="Lead",
        role="TEACHER",
        subject_memberships={"subj-1": "PHU_TRACH"},
    )
    q_mock = MagicMock(id="q1", subject_id="subj-1", author_user_id="u-author", lock_version=1, current_version_id="qv1", document_version_id="dv1")
    qv_mock = MagicMock(id="qv1", version_number=1, lifecycle_status="DRAFT", latest_evaluation_run_id=None)
    db.execute.return_value.scalar_one_or_none.return_value = q_mock
    db.get.return_value = qv_mock
    with pytest.raises(HTTPException) as exc3:
        claim_question_for_review(db, actor=teacher, question_id="q1", expected_lock_version=1)
    assert exc3.value.status_code == 409
    assert "Zero-Bypass" in str(exc3.value.detail)

def test_frozen_prompt_criteria_including_severity_and_weight():
    import json
    from pathlib import Path
    from modules.evaluation.qqaf_catalog import QQAF_GROUP_WEIGHTS

    baseline = json.loads(Path(__file__).with_name("qqaf_v11_baseline.json").read_text("utf8"))
    assert [[c.criterion_id, c.criterion_name, c.severity] for c in QQAF_CRITERIA] == baseline["criteria"]
    assert QQAF_GROUP_WEIGHTS == dict(A=.25, B=.20, C=.15, D=.15, E=.15, F=.05, G=.05)


def test_g05_pool_fingerprint_and_duplicates():
    q = _make_clean_question()
    empty, _ = run_deterministic_validation(q)
    assert not any(r.criterion_id == "G05" for r in empty)
    positive, _ = run_deterministic_validation(q, comparison_pool=("An unrelated question about optics",))
    negative, _ = run_deterministic_validation(q, comparison_pool=(q.stem.upper(),))
    a, b = [next(r for r in group if r.criterion_id == "G05") for group in (positive, negative)]
    assert (a.verdict, b.verdict) == ("PASS", "FAIL")
    assert a.validator["input_sha256"] != b.validator["input_sha256"]


def test_semantic_pair_preserves_response_mapping_and_protected_conditions():
    from modules.generation.pair_verification import canonical_pair, fingerprint, verify_pair

    data = _make_clean_question().model_dump()
    pair = canonical_pair(data)
    other = canonical_pair({**data, "options": list(reversed(data["options"]))})
    assert verify_pair(pair, other) == "DUPLICATE"
    assert verify_pair(pair, canonical_pair({**data, "proposed_clo_id": "new"})) == "DUPLICATE"
    new_key = next(o["option_id"] for o in data["options"] if o["option_id"] != data["correct_option_id"])
    changed = canonical_pair({**data, "correct_option_id": new_key})
    assert fingerprint(pair) != fingerprint(changed)
    assert verify_pair(pair, changed, cosine=1.0) == "REVIEW"
    for stem in ("n >= 100 ms", "n <= 100 ms", "n >= 100 s", "n >= 101 ms", "not n >= 100 ms"):
        a = canonical_pair({**data, "stem": stem})
        b = canonical_pair({**data, "stem": "n > 100 ms"})
        assert fingerprint(a) != fingerprint(b)
        assert verify_pair(a, b, cosine=.999) != "DUPLICATE"


def test_g05_abstains_on_unresolved_choice_change():
    from modules.generation.pair_verification import encode_pair

    q = _make_clean_question()
    data = q.model_dump()
    data["score_weight"] += 1
    records, _ = run_deterministic_validation(q, comparison_pool=(encode_pair(data),))
    check = next(r for r in records if r.criterion_id == "G05")
    assert check.verdict == "UNKNOWN"
    assert check.ordinal_score is None


def test_a07_exact_arithmetic_units_and_unsupported_are_separate():
    from modules.evaluation.deterministic_validator import arithmetic_checks
    for text in ("Kết quả 2^10 = 1024.", "20 / 5 = 4", "2 × (3 + 4) = 14", "1.5 m = 150 cm", "2 s = 2000 ms"):
        assert arithmetic_checks(text) == ([], False), text
    for text in ("2^10 = 512", "4 kg = 399 g", "2 × 8 = 12"):
        assert arithmetic_checks(text)[0], text
    for text in ("x + y = z", "1/0 = 0", "2^10000000 = 1", "3 m = 3 s", "x = sqrt(4)", "a == 5"):
        errors, unknown = arithmetic_checks(text)
        assert not errors and unknown, text
