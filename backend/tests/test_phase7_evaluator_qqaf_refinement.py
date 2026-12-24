"""Phase 7 tests: Dual-LLM Independence, Blind Solver, QQAF 71 Scoring, Refinement & GPU Scheduler."""
from __future__ import annotations

import pytest

from modules.documents.ingest.canonical import build_canonical_document
from modules.documents.ingest.models import DocumentUnit, ParsedDocument, ParseContext
from modules.documents.ingest.parsers.common import make_block
from modules.evaluation.blind_solver import (
    BlindSolverInput,
    BlindSolverResult,
    build_blind_solver_input,
)
from modules.evaluation.deterministic_validator import CriterionResult, run_deterministic_validation
from modules.evaluation.evidence_verifier import (
    ClaimToVerify,
    ClaimVerificationDetail,
    EvidenceVerificationReport,
    SemanticVerificationResponse,
)
from modules.evaluation.gpu_scheduler import SequentialStageGPUScheduler
from modules.evaluation.refinement import (
    RefinementPlan,
    run_bounded_refinement_loop,
    select_remediation_plan,
)
from modules.evaluation.scoring_engine import (
    EvaluatorIndependenceError,
    IndependentEvaluatorPipeline,
    assert_dual_llm_independence,
    compute_qqaf_score,
)
from modules.generation.question_types_v3 import (
    ChoiceOption,
    FillInTheBlankQuestion,
    QuestionV3,
    ResolvedEvidenceRef,
    SingleBestAnswerQuestion,
)
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope
from modules.rag.parent_child import build_parent_child_chunks


def _build_grounded_fixture():
    ctx = ParseContext(
        document_id="doc-eval-1",
        source_file_name="economics.md",
        source_uri="/uploads/economics.md",
        mime_type="text/markdown",
        document_type="md",
    )
    b1 = make_block(
        ctx,
        location_key="b1",
        index=0,
        block_type="prose",
        content="Quy luật cầu phát biểu rằng khi giá hàng hóa tăng và các yếu tố khác không đổi thì lượng cầu giảm xuống.",
        source_location={"line": 1},
        extractor="md",
        extraction_method="md",
    )
    parsed = ParsedDocument(
        document_id="doc-eval-1",
        document_type="md",
        source_file_name="economics.md",
        source_uri="/uploads/economics.md",
        units=[DocumentUnit(unit_number=1, page_number=None, raw_text=b1.content, content_blocks=[b1])],
    )
    canonical = build_canonical_document(parsed, document_version_id="ver-eval-1")
    cs = build_parent_child_chunks(canonical)
    retriever = HybridRAGRetriever()
    retriever.index_chunk_set(cs, subject_id="subj-econ")
    scope = RetrievalScope(allowed_document_version_ids=["ver-eval-1"], subject_id="subj-econ")
    ev = retriever.retrieve("quy luật cầu giá tăng lượng cầu giảm", scope=scope).evidences[0]

    q = SingleBestAnswerQuestion(
        question_id="q-eval-1",
        version_number=1,
        subject_id="subj-econ",
        document_version_id="ver-eval-1",
        knowledge_unit_ids=["ku-1"],
        language="vi",
        stem="Theo quy luật cầu, khi giá hàng hóa tăng và các yếu tố khác không đổi, lượng cầu thay đổi như thế nào?",
        options=[
            ChoiceOption(option_id="A", text="Lượng cầu giảm xuống", rationale="Đúng theo quy luật cầu."),
            ChoiceOption(option_id="B", text="Lượng cầu tăng lên", rationale="Ngược với chiều biến thiên của quy luật cầu."),
            ChoiceOption(option_id="C", text="Lượng cầu không thay đổi", rationale="Chỉ xảy ra khi cầu hoàn toàn không co giãn."),
            ChoiceOption(option_id="D", text="Đường cung biến mất hoàn toàn", rationale="Không liên quan đến lượng cầu."),
        ],
        correct_option_id="A",
        explanation="Khi giá hàng hóa tăng và các yếu tố khác không đổi, lượng cầu giảm xuống theo quy luật cầu.",
        source_evidence_handles=["E1"],
        resolved_evidences=[
            ResolvedEvidenceRef(
                handle="E1",
                document_version_id=ev.document_version_id,
                block_id=ev.block_id,
                chunk_id=ev.chunk_id,
                source_span_ids=ev.source_span_ids,
                exact_source_text=ev.exact_source_text,
                content_hash=ev.content_hash,
            )
        ],
        requested_bloom_level=2,
        generated_bloom_level=2,
        generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
    )
    return canonical, retriever, scope, q


class _StubBlindSolver:
    def __init__(self, solved_response, *, model_name="gemma3:4b", model_family="gemma3", status="SOLVED"):
        self.model_name = model_name
        self.model_family = model_family
        self._solved = solved_response
        self._status = status
        self.last_input: BlindSolverInput | None = None

    def solve_blind(self, blind_input: BlindSolverInput) -> BlindSolverResult:
        self.last_input = blind_input
        return BlindSolverResult(
            question_id=blind_input.question_id,
            version_number=blind_input.version_number,
            evaluator_model=self.model_name,
            evaluator_family=self.model_family,
            solvability_status=self._status,
            solved_response=self._solved,
            reasoning="Independent Model B solution.",
        )


class _StubSemanticVerifier:
    def __init__(self, *, model_name="gemma3:4b", model_family="gemma3"):
        self.model_name = model_name
        self.model_family = model_family

    def verify_claims(
        self,
        *,
        question: QuestionV3,
        claims: list[ClaimToVerify],
        independent_evidences: list[str],
    ) -> SemanticVerificationResponse:
        verdicts: list[ClaimVerificationDetail] = []
        for c in claims:
            if c.role in {"KEYED_ANSWER", "FALSE_BASIS", "CONDITION_ASSUMPTION"}:
                verdicts.append(
                    ClaimVerificationDetail(
                        claim_id=c.claim_id,
                        role=c.role,
                        option_id=c.option_id,
                        verdict="SUPPORTED",
                        evidence_indices=[1] if independent_evidences else [],
                        source_quote=independent_evidences[0] if independent_evidences else "",
                        rationale="Stub verified keyed claim entailed by [EV-1].",
                    )
                )
            else:
                verdicts.append(
                    ClaimVerificationDetail(
                        claim_id=c.claim_id,
                        role=c.role,
                        option_id=c.option_id,
                        verdict="CONTRADICTED",
                        evidence_indices=[1] if independent_evidences else [],
                        source_quote=independent_evidences[0] if independent_evidences else "",
                        rationale="Stub verified distractor contradicted by [EV-1].",
                        unintended_valid_answer=False,
                    )
                )
        return SemanticVerificationResponse(
            claim_verdicts=verdicts,
            verifier_model=self.model_name,
            verifier_method="stub_semantic_entailment",
        )


class _StubPedagogicalEvaluator:
    def __init__(self, *, model_name="gemma3:4b", model_family="gemma3", omit_ids: set[str] | None = None):
        self.model_name = model_name
        self.model_family = model_family
        self._omit = omit_ids or set()

    def evaluate_pedagogical(
        self,
        question: QuestionV3,
        applicable_criterion_ids: list[str],
        evidence_report: EvidenceVerificationReport,
    ):
        results = []
        for cid in applicable_criterion_ids:
            if cid in self._omit:
                continue
            results.append(
                CriterionResult(
                    criterion_id=cid,
                    group_id=cid[0],
                    verdict="PASS",
                    ordinal_score=5.0,
                    severity_if_failed="MAJOR",
                    evidence_refs=evidence_report.independent_span_ids,
                    reason="Verified PASS by Model B.",
                    stage="stage5_pedagogical",
                )
            )
        return results, [], {"evaluated_bloom_level": question.generated_bloom_level, "bloom_evaluation_reason": "Matches Understand."}


def test_cross_family_dual_llm_independence_enforced():
    # Same model forbidden
    with pytest.raises(EvaluatorIndependenceError):
        assert_dual_llm_independence(
            generator_model="qwen3.5:4b",
            generator_family="qwen3.5",
            evaluator_model="qwen3.5:4b",
            evaluator_family="qwen3.5",
        )
    # Same family forbidden in strict mode
    with pytest.raises(EvaluatorIndependenceError):
        assert_dual_llm_independence(
            generator_model="qwen3.5:4b",
            generator_family="qwen3.5",
            evaluator_model="qwen3.5:9b",
            evaluator_family="qwen3.5",
            strict_cross_family=True,
        )
    # Cross-family allowed (ADR-013)
    assert_dual_llm_independence(
        generator_model="qwen3.5:4b",
        generator_family="qwen3.5",
        evaluator_model="gemma3:4b",
        evaluator_family="gemma3",
        strict_cross_family=True,
    )


def test_blind_solver_input_strips_answer_key_and_explanation():
    _, _, _, q = _build_grounded_fixture()
    blind_in = build_blind_solver_input(q)
    dumped = blind_in.model_dump_json()
    assert "correct_option_id" not in dumped
    assert "rationale" not in dumped
    assert "Đúng theo quy luật cầu." not in dumped
    assert "explanation" not in dumped


def test_full_six_stage_pipeline_ai_verified_and_blind_disagreement():
    canonical, retriever, scope, q = _build_grounded_fixture()

    # 1. All stages pass -> AI_VERIFIED with 71 materialized criteria and score 100.0
    pipe_ok = IndependentEvaluatorPipeline(
        blind_solver=_StubBlindSolver("A"),
        pedagogical_evaluator=_StubPedagogicalEvaluator(),
        semantic_verifier=_StubSemanticVerifier(),
        retriever=retriever,
    )
    report_ok = pipe_ok.evaluate(q, canonical_doc=canonical, scope=scope, expected_version_number=1)
    assert len(report_ok.criterion_results) == 71
    assert report_ok.hard_gate_passed is True
    assert report_ok.weighted_score == 100.0
    assert report_ok.decision == "AI_VERIFIED"

    # 1b. Missing semantic_verifier -> fail-closed EVALUATION_INCOMPLETE (NEVER lexical auto-SUPPORTED!)
    pipe_no_sem = IndependentEvaluatorPipeline(
        blind_solver=_StubBlindSolver("A"),
        pedagogical_evaluator=_StubPedagogicalEvaluator(),
        semantic_verifier=None,
        retriever=retriever,
    )
    report_no_sem = pipe_no_sem.evaluate(q, canonical_doc=canonical, scope=scope, expected_version_number=1)
    assert report_no_sem.hard_gate_passed is False
    assert report_no_sem.decision == "EVALUATION_INCOMPLETE"
    assert report_no_sem.evidence_report.verdict == "UNKNOWN"

    # 2. Blind Solver disagrees ("B" vs key "A") -> Hard Gate fails, key NOT auto-overwritten!
    pipe_disagree = IndependentEvaluatorPipeline(
        blind_solver=_StubBlindSolver("B"),
        pedagogical_evaluator=_StubPedagogicalEvaluator(),
        semantic_verifier=_StubSemanticVerifier(),
        retriever=retriever,
    )
    report_bad = pipe_disagree.evaluate(q, canonical_doc=canonical, scope=scope, expected_version_number=1)
    assert report_bad.hard_gate_passed is False
    assert report_bad.decision != "AI_VERIFIED"
    assert any("BLIND_SOLVER_DISAGREEMENT" in b for b in report_bad.hard_gate_blockers)
    assert q.correct_option_id == "A"  # Generator key NEVER silently mutated!


def test_deterministic_validator_catches_sympy_aota_xss_context_leak_and_empirical_difficulty():
    canonical, _, _, q = _build_grounded_fixture()

    broken = q.model_copy(
        update={
            "stem": "Theo đoạn văn trên, không phải không đúng rằng 20 / 5 = 9 <script>alert(1)</script>?",
            "options": [
                ChoiceOption(option_id="A", text="Tất cả các đáp án trên", rationale=""),
                ChoiceOption(option_id="B", text="I và II", rationale=""),
                ChoiceOption(option_id="C", text="Lựa chọn 3", rationale=""),
                ChoiceOption(option_id="D", text="Lựa chọn 4", rationale=""),
            ],
            "empirical_difficulty": 0.42,
        }
    )
    det_results, _ = run_deterministic_validation(broken, canonical_doc=canonical)
    verdicts = {r.criterion_id: r.verdict for r in det_results}
    assert verdicts["A07"] == "FAIL"  # SymPy 20/5=4 != 9 (canonical A07)
    assert verdicts["G07"] == "FAIL"  # XSS <script>
    assert verdicts["G04"] == "FAIL"  # empirical_difficulty != None
    assert verdicts["C08"] == "FAIL"  # "Theo đoạn văn trên" (canonical C08)
    assert verdicts["C05"] == "FAIL"  # "không phải không"
    assert verdicts["D13"] == "FAIL"  # AOTA (canonical D13)
    assert verdicts["D12"] == "FAIL"  # Type-K (canonical D12)


def test_unknown_not_pass_and_not_applicable_renormalization():
    canonical, retriever, scope, q = _build_grounded_fixture()
    # Omit criterion A01 -> backend marks A01 UNKNOWN (NOT PASS!), lowers score and blocks Hard Gate!
    pipe_unk = IndependentEvaluatorPipeline(
        blind_solver=_StubBlindSolver("A"),
        pedagogical_evaluator=_StubPedagogicalEvaluator(omit_ids={"A01"}),
        semantic_verifier=_StubSemanticVerifier(),
        retriever=retriever,
    )
    report_unk = pipe_unk.evaluate(q, canonical_doc=canonical, scope=scope, expected_version_number=1)
    a01 = next(r for r in report_unk.criterion_results if r.criterion_id == "A01")
    assert a01.verdict == "UNKNOWN"
    assert report_unk.weighted_score is None
    assert report_unk.hard_gate_passed is False

    # Fill-in-the-blank constructed_response excludes distractor criteria cleanly as NOT_APPLICABLE
    fib_q = FillInTheBlankQuestion(
        question_id="q-fib-1",
        subject_id="subj-econ",
        document_version_id="ver-eval-1",
        knowledge_unit_ids=["ku-1"],
        language="vi",
        interaction_mode="constructed_response",
        stem="Khi giá tăng, lượng cầu sẽ ___.",
        accepted_answers=["giảm"],
        explanation="Theo quy luật cầu.",
        source_evidence_handles=["E1"],
        resolved_evidences=q.resolved_evidences,
        requested_bloom_level=1,
        generated_bloom_level=1,
        generation_metadata={"generator_model": "qwen3.5:4b", "generator_family": "qwen3.5"},
    )
    full_71, _, _, _, _, _ = compute_qqaf_score(
        fib_q,
        [],
        [],
        blind_comparison=report_unk.blind_comparison,
        evidence_report=report_unk.evidence_report,
    )
    na_ids = {r.criterion_id for r in full_71 if r.verdict == "NOT_APPLICABLE"}
    assert "D05" in na_ids  # AOTA/NOTA is NOT_APPLICABLE for constructed-response fill-in-the-blank


def test_corrective_refinement_targeted_repair_and_max_rounds_cap():
    canonical, retriever, scope, q = _build_grounded_fixture()
    # Inject a single distractor defect (D05 AOTA) so refinement targets REGENERATE_DISTRACTOR
    flawed = q.model_copy(
        update={
            "options": [
                q.options[0],
                q.options[1],
                q.options[2],
                ChoiceOption(option_id="D", text="Tất cả các đáp án trên", rationale="Nhiễu sai"),
            ]
        }
    )
    pipe = IndependentEvaluatorPipeline(
        blind_solver=_StubBlindSolver("A"),
        pedagogical_evaluator=_StubPedagogicalEvaluator(),
        semantic_verifier=_StubSemanticVerifier(),
        retriever=retriever,
    )

    class _FixDistractorHandler:
        def __init__(self):
            self.plans: list[RefinementPlan] = []

        def apply_repair(self, question: QuestionV3, plan: RefinementPlan) -> QuestionV3:
            self.plans.append(plan)
            assert isinstance(question, SingleBestAnswerQuestion)
            fixed_opts = list(question.options[:3]) + [
                ChoiceOption(option_id="D", text="Đường cung biến mất hoàn toàn", rationale="Không liên quan.")
            ]
            return question.model_copy(update={"options": fixed_opts})

    handler = _FixDistractorHandler()
    res_ok = run_bounded_refinement_loop(
        flawed, evaluator=pipe, repair_handler=handler, canonical_doc=canonical, scope=scope, max_rounds=2
    )
    assert res_ok.final_status == "AI_VERIFIED"
    assert res_ok.rounds_executed == 1
    assert res_ok.final_question.version_number == 2
    assert len(res_ok.version_snapshots) == 2
    assert "REGENERATE_DISTRACTOR" in handler.plans[0].actions
    assert handler.plans[0].full_regeneration_required is False

    # An unchanged reply must not create a second chance to pass with identical content.
    class _NoOpHandler:
        def apply_repair(self, question: QuestionV3, plan: RefinementPlan) -> QuestionV3:
            return question

    res_fail = run_bounded_refinement_loop(
        flawed, evaluator=pipe, repair_handler=_NoOpHandler(), canonical_doc=canonical, scope=scope, max_rounds=2
    )
    assert res_fail.final_status == "AI_FAILED"
    assert res_fail.failure_reason == "NO_CONTENT_CHANGE"
    assert res_fail.rounds_executed == 1
    assert res_fail.final_question.version_number == 1
    assert len(res_fail.version_snapshots) == 1
    assert select_remediation_plan(res_fail.final_report, round_number=1).actions


def test_sequential_gpu_scheduler_never_co_loads_models():
    events: list[str] = []

    class _FakeRuntime:
        def __init__(self):
            self.loaded: set[str] = set()

        def load_model(self, model_name: str, *, num_ctx: int = 4096) -> None:
            assert len(self.loaded) == 0, f"VRAM violation: tried to load {model_name} while {self.loaded} active!"
            self.loaded.add(model_name)
            events.append(f"LOAD:{model_name}")

        def unload_model(self, model_name: str) -> None:
            self.loaded.discard(model_name)
            events.append(f"UNLOAD:{model_name}")

    sched = SequentialStageGPUScheduler(
        runtime=_FakeRuntime(),
        generator_model="qwen3.5:4b",
        evaluator_model="gemma3:4b",
    )
    gens, evals, summary = sched.run_staged_batch(
        generation_tasks=[lambda: "q1", lambda: "q2"],
        evaluation_factory=lambda items: [lambda it=it: f"eval({it})" for it in items],
    )
    assert gens == ["q1", "q2"]
    assert evals == ["eval(q1)", "eval(q2)"]
    assert summary.model_swaps == 2
    assert events == ["LOAD:qwen3.5:4b", "UNLOAD:qwen3.5:4b", "LOAD:gemma3:4b", "UNLOAD:gemma3:4b"]

@pytest.mark.parametrize("defect", [
    "minor", "major", "B02", "major_unknown", "forged_na", "all_na", "unknown_id", "duplicate",
    "enum", "nan", "inf", "wrong_source", "tamper_validator", "forged_quote", "score_conflict",
])
def test_incomplete_or_malformed_never_gets_official_score(defect):
    canonical, retriever, scope, q = _build_grounded_fixture()
    report = IndependentEvaluatorPipeline(
        blind_solver=_StubBlindSolver("A"), pedagogical_evaluator=_StubPedagogicalEvaluator(),
        semantic_verifier=_StubSemanticVerifier(), retriever=retriever,
    ).evaluate(q, canonical_doc=canonical, scope=scope)
    assert report.decision == "AI_VERIFIED"
    rows = report.criterion_results
    major = next(r for r in rows if r.applicable and r.severity_if_failed == "MAJOR")
    if defect in {"minor", "major"}:
        rows.remove(next(r for r in rows if r.applicable and r.severity_if_failed == defect.upper()))
    elif defect == "B02":
        rows = [r for r in rows if r.criterion_id != "B02"]
    elif defect == "major_unknown":
        major.verdict, major.ordinal_score = "UNKNOWN", None
    elif defect == "forged_na":
        major.verdict, major.applicable, major.ordinal_score = "NOT_APPLICABLE", False, None
    elif defect == "all_na":
        for item in rows:
            item.verdict, item.applicable, item.ordinal_score = "NOT_APPLICABLE", False, None
    elif defect == "unknown_id":
        major.criterion_id = "G17"
    elif defect == "duplicate":
        rows.append(major.model_copy())
    elif defect == "enum":
        major.verdict = "OK"
    elif defect in {"nan", "inf"}:
        major.ordinal_score = float(defect)
    elif defect == "score_conflict":
        major.ordinal_score = 3
    elif defect == "wrong_source":
        major.evidence_refs = ["different-document:span:0"]
    elif defect == "tamper_validator":
        next(r for r in rows if r.validator).validator["input_sha256"] = "0" * 64
    else:
        report.evidence_report.claim_verdicts[0].source_quote = "not in these passages"
    full, _, score, gate, blockers, decision = compute_qqaf_score(
        q, rows, report.issues, report.blind_comparison, report.evidence_report,
    )
    assert len(full) == 71 and not gate and score is None and blockers
    assert decision == ("EVALUATION_INCOMPLETE" if defect in {
        "minor", "major", "B02", "major_unknown", "forged_na", "all_na", "forged_quote",
    } else "EVALUATION_ERROR")


def test_exact_qqaf_thresholds():
    from modules.evaluation.scoring_engine import quality_decision
    for score, expected in [(74.99, "AI_FAILED"), (75, "NEEDS_REVISION"),
                            (89.99, "NEEDS_REVISION"), (90, "AI_VERIFIED")]:
        assert quality_decision(score, True) == expected
    assert quality_decision(99, False) == "NEEDS_REVISION"
    for value in [float("nan"), float("inf"), -1, 101]:
        with pytest.raises(ValueError):
            quality_decision(value, True)

def test_targeted_repair_preserves_server_metadata_and_forgets_previous_verdict():
    from modules.evaluation.ollama_v3_clients import OllamaTargetedRepairHandler
    from modules.evaluation.refinement import RefinementPlan

    _, _, _, q = _build_grounded_fixture()

    class Reply:
        def generate_structured_json(self, **kwargs):
            return {**q.model_dump(), "language": "en", "approved_clo_id": "fake",
                    "score_weight": 123, "approved_bloom_level": 6, "source_evidence_handles": ["fake"]}

    repaired = OllamaTargetedRepairHandler(Reply()).apply_repair(
        q, RefinementPlan(round_number=1, actions=["REWRITE_STEM"]))
    assert repaired.language == q.language and repaired.score_weight == q.score_weight
    assert repaired.approved_bloom_level is None and repaired.approved_clo_id is None
    assert repaired.source_evidence_handles == q.source_evidence_handles
    from modules.evaluation.refinement import repair_changes_content
    assert not repair_changes_content(q, repaired)
    assert repair_changes_content(q, repaired.model_copy(update={"explanation": "Updated rationale"}))


def test_recovery_does_not_reset_repair_budget():
    from types import SimpleNamespace
    from v3_platform.ai_pipeline import _refinement_depth

    chain = [SimpleNamespace(question_id="q", version_number=i, parent_version_id=str(i-1),
                             origin_type="REFINED" if i>1 else "HUMAN_EDITED") for i in range(1,4)]
    db = SimpleNamespace(get=lambda cls, uid: chain[int(uid)-1])
    assert [_refinement_depth(db, v) for v in chain] == [0, 1, 2]
    chain[0].question_id = "wrong"
    with pytest.raises(ValueError, match="ancestry"):
        _refinement_depth(db, chain[2])

def test_type_code_and_canonical_applicability_are_identical_for_all_seven_types():
    from modules.evaluation.qqaf_catalog import applicable_criteria_for_question, normalize_v3_question_type

    names = ("SINGLE_BEST_ANSWER", "MULTIPLE_RESPONSE", "TRUE_FALSE", "FILL_IN_THE_BLANK",
             "MATCHING", "ORDERING", "SCENARIO_BASED")
    for i, name in enumerate(names, 1):
        code = f"TYPE-{i:02d}"
        assert normalize_v3_question_type(code) == name
        assert applicable_criteria_for_question(code) == applicable_criteria_for_question(name)
    with pytest.raises(ValueError):
        normalize_v3_question_type("INVALID")


@pytest.mark.parametrize("truth", [True, False])
def test_boolean_option_count_does_not_require_an_llm_or_a_synthetic_answer_list(truth):
    from modules.generation.question_types_v3 import TrueFalseQuestion
    from modules.evaluation.deterministic_validator import run_deterministic_validation

    _, _, _, q = _build_grounded_fixture()
    boolean = TrueFalseQuestion(**q.model_dump(exclude={"question_type", "options", "correct_option_id"}),
                                correct_boolean=truth)
    rows, _ = run_deterministic_validation(boolean)
    checks = {r.criterion_id: r for r in rows}
    for cid in ("D01", "D02", "G03"):
        assert checks[cid].verdict == "PASS" and checks[cid].stage == "stage1_deterministic"
    broken = boolean.model_copy(update={"correct_boolean": "false"})
    with pytest.warns(UserWarning, match="PydanticSerializationUnexpectedValue"):
        invalid, _ = run_deterministic_validation(broken)
    assert {r.criterion_id for r in invalid if r.verdict == "FAIL"} >= {"D01", "D02", "G03"}

@pytest.mark.parametrize(("choices", "locked", "expected"), [
    (["-1", "0", "2.5", "11"], True, "PASS"),
    (["11", "2.5", "0", "-1"], True, "PASS"),
    (["16", "4", "32", "8"], True, "FAIL"),
    (["1", "2", "3", "4"], False, "FAIL"),
    (["I", "II", "III", "IV"], True, None),
])
def test_d15_requires_order_and_shuffle_lock_for_numeric_options(choices, locked, expected):
    canonical, _, _, q = _build_grounded_fixture()
    numeric = q.model_copy(update={
        "shuffle_locked": locked,
        "options": [o.model_copy(update={"text": text}) for o, text in zip(q.options, choices)],
    })
    results, _ = run_deterministic_validation(numeric, canonical_doc=canonical)
    assert next((r.verdict for r in results if r.criterion_id == "D15"), None) == expected
    from modules.evaluation.blind_solver import BlindComparisonOutcome
    from modules.evaluation.evidence_verifier import EvidenceVerificationReport
    from modules.evaluation.scoring_engine import compute_qqaf_score
    _, _, _, _, blockers, decision = compute_qqaf_score(
        numeric, results, [], BlindComparisonOutcome(agrees_with_key=True, solvability_status="SOLVED"),
        EvidenceVerificationReport(verdict="SUPPORTED"),
    )
    assert "INVALID_VALIDATOR:D15" not in blockers
    assert decision != "AI_VERIFIED"

@pytest.mark.parametrize(("name","expected"), [
    ("EXCELLENT", ("PASS",5)), ("MEETS_REQUIREMENT",("PASS",4)), ("BELOW_REQUIREMENT",("FAIL",3)),
    ("SUBSTANTIAL_DEFECT",("FAIL",2)), ("SEVERE_DEFECT",("FAIL",1)), ("INVALID",("FAIL",0)),
    ("UNKNOWN",("UNKNOWN",None)),
])
def test_single_assessment_wire(name,expected):
    from modules.evaluation.ollama_v3_clients import decode_assessment
    item = {"assessment":name, "reason":"Evidence", "passage":1}
    assert decode_assessment(item,[["s1"]])[:2] == expected
    for invalid in [{"assessment":bad} for bad in (True,"pass",3,None,"NOT_APPLICABLE")] + [
        {"passage":False},{"passage":0},{"passage":2},{"reason":"  "},{"ordinal_score":4},{"verdict":"PASS"}
    ]:
        with pytest.raises(ValueError):
            decode_assessment({**item, **invalid}, [["s1"]])


def test_grouped_assessment_retries_only_missing_ids_and_revalidates_cache(monkeypatch):
    from modules.evaluation import ollama_v3_clients as clients
    from modules.evaluation.evidence_verifier import EvidenceVerificationReport

    _, _, _, q = _build_grounded_fixture()
    verified = EvidenceVerificationReport(verdict="SUPPORTED", independent_evidences=["Text"],
                                           independent_span_ids=["s1"], passage_spans=[["s1"]])
    requested = []
    saved = {}

    def chat(**kw):
        ids = kw["json_schema"]["properties"]["criteria"]["required"]
        requested.append(ids)
        for cid in ids:
            spec = clients.get_criterion(cid)
            assert spec.required_evidence in kw["user_prompt"]
            for value in (2, 3, 4):
                assert spec.scoring_anchors[value] in kw["system_prompt"]
            assert spec.scoring_anchors[0] == f"Vi phạm nghiêm trọng tiêu chí {cid}: {spec.scoring_anchors[1]}"
        item = {"assessment": "MEETS_REQUIREMENT", "passage": 1, "reason": "Evidence confirmed"}
        return {"criteria": {ids[0]: item}}, {}

    model = clients.OllamaGroupedPedagogicalEvaluator()
    monkeypatch.setattr(clients, "_ollama_chat_json", chat)

    def persist(label, binding, raw, tel):
        saved[label] = (binding, raw, tel)

    model.save_batch = persist
    results, _, _ = model.evaluate_pedagogical(q, ["A01", "A03", "C01"], verified)
    assert requested == [["A01", "A03"], ["C01"], ["A03"]]
    assert all(r.verdict == "PASS" and r.ordinal_score == 4 for r in results) and len(results) == 3
    assert set(saved) == {"2", "retry_missing_1"}
    model.read_batch = lambda label, key: saved[label][1:] if label in saved and saved[label][0] == key else None
    requested.clear()
    model.evaluate_pedagogical(q, ["A01", "A03", "C01"], verified)
    assert requested == [["A01", "A03"]]
    requested.clear()
    changed = q.model_copy(update={"stem": "What is the purpose of a different operation?"})
    model.evaluate_pedagogical(changed, ["A01", "A03", "C01"], verified)
    assert requested == [["A01", "A03"], ["C01"], ["A03"]]
    model.read_batch = lambda *_: ({"criteria": {"A01": {"assessment": "PASS", "passage": 1, "reason": "x"}}}, {})
    with pytest.raises(ValueError, match="assessment"):
        model.evaluate_pedagogical(q, ["A01"], verified)

def test_evaluator_uses_resolved_topics_and_explicit_locale(monkeypatch):
    from modules.evaluation import ollama_v3_clients as clients
    from modules.evaluation.evidence_verifier import EvidenceVerificationReport

    _, _, _, question = _build_grounded_fixture()
    evidence = EvidenceVerificationReport(verdict="SUPPORTED", independent_evidences=["Text"],
                                           independent_span_ids=["s1"], passage_spans=[["s1"]])
    model = clients.OllamaGroupedPedagogicalEvaluator()
    calls = []

    def reply(**kwargs):
        prompt = kwargs["user_prompt"]
        calls.append(prompt)
        assert prompt.index("QQAF RUBRIC ONLY") < prompt.index("END RUBRIC") < prompt.index("QUESTION PAYLOAD")
        assert prompt.index("QUESTION PAYLOAD") < prompt.index("END CASE DATA")
        assert clients.get_criterion("B07").scoring_anchors[1] in prompt.split("END RUBRIC",1)[0]
        assert "blueprint_item_id" not in prompt
        assert {"vi": "Vietnamese", "en": "English"}[question.language] in prompt
        return {"criteria": {"B07": {"assessment": "MEETS_REQUIREMENT", "passage": 1,
                                      "reason": "Checked the topic"}}}, {}

    monkeypatch.setattr(clients, "_ollama_chat_json", reply)
    results, _, _ = model.evaluate_pedagogical(question, ["B07"], evidence)
    assert results[0].verdict == "UNKNOWN" and results[0].ordinal_score is None
    model.requested_topics = [{"section": "s1", "headings": ["Chapter"], "concept": "Unit test topic"}]
    results, _, _ = model.evaluate_pedagogical(question, ["B07"], evidence)
    assert results[0].verdict == "PASS" and "Unit test topic" in calls[-1]
