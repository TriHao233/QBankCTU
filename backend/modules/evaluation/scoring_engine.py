"""Versioned QQAF completeness, semantic gate and weighted decision policy."""
from __future__ import annotations

from uuid import uuid4
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from modules.documents.ingest.canonical import CanonicalDocument
from modules.evaluation.blind_solver import (
    BlindComparisonOutcome,
    BlindSolverClient,
    BlindSolverResult,
    build_blind_solver_input,
    compare_blind_solution_with_key,
)
from modules.evaluation.deterministic_validator import (
    CriterionResult,
    EvaluationIssue,
    duplicate_verdict,
    validator_hash,
    infer_question_applicability_flags,
    question_type_code_to_qqaf_name,
    run_deterministic_validation,
)
from modules.evaluation.evidence_verifier import (
    EvidenceVerificationReport,
    SemanticEvidenceVerifierClient,
    retrieve_blind_evidence,
    verify_evidence_independently,
)
from modules.evaluation.qqaf_catalog import (
    QQAF_CRITERIA,
    QQAF_GROUP_WEIGHTS,
    QQAF_VERSION,
    RUBRIC_HASH,
    applicable_criteria_for_question,
)
from modules.generation.question_types_v3 import QuestionV3
from modules.knowledge.extractor import OfficialCLO
from modules.rag.hybrid_v3 import HybridRAGRetriever, RetrievalScope

EvaluationDecision = Literal[
    "AI_VERIFIED",
    "NEEDS_REVISION",
    "AI_FAILED",
    "EVALUATION_INCOMPLETE",
    "EVALUATION_ERROR",
]


class EvaluatorIndependenceError(ValueError):
    """Raised when Evaluator Model B shares model name or model family with Generator Model A."""


class PedagogicalEvaluatorClient(Protocol):
    model_name: str
    model_family: str

    def evaluate_pedagogical(
        self,
        question: QuestionV3,
        applicable_criterion_ids: list[str],
        evidence_report: EvidenceVerificationReport,
    ) -> tuple[list[CriterionResult], list[EvaluationIssue], dict[str, Any]]: ...


class GroupScoreBreakdown(BaseModel):
    group_id: str
    base_weight: float
    effective_weight: float
    applicable_count: int
    not_applicable_count: int
    pass_count: int
    fail_count: int
    unknown_count: int
    deduplicated_penalty_clusters: int
    group_score: float | None = None  # 0..100, None if entire group NOT_APPLICABLE


class EvaluationReport(BaseModel):
    evaluation_id: str
    question_id: str
    version_number: int
    rubric_version: str = QQAF_VERSION
    rubric_hash: str = RUBRIC_HASH
    policy_version: str = "qqaf_v1.1_uncalibrated"
    generator_model: str
    generator_family: str
    evaluator_model: str
    evaluator_family: str
    evaluated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    # Stage artifacts
    blind_solver_result: BlindSolverResult
    blind_comparison: BlindComparisonOutcome
    evidence_report: EvidenceVerificationReport

    # Complete 71-criterion matrix
    criterion_results: list[CriterionResult]
    issues: list[EvaluationIssue]

    # Aggregated scoring & backend decision
    group_scores: dict[str, GroupScoreBreakdown]
    weighted_score: float | None = Field(ge=0.0, le=100.0)
    hard_gate_passed: bool
    hard_gate_blockers: list[str] = Field(default_factory=list)
    decision: EvaluationDecision
    evaluated_bloom_level: int | None = None
    bloom_evaluation_reason: str = ""
    retry_eligible: bool = False


def assert_dual_llm_independence(
    *,
    generator_model: str,
    generator_family: str,
    evaluator_model: str,
    evaluator_family: str,
    strict_cross_family: bool = True,
) -> None:
    """Enforce Dual-LLM independence (ADR-013 / Section 17): Generator != Evaluator."""
    g_mod = (generator_model or "").strip().lower()
    e_mod = (evaluator_model or "").strip().lower()
    g_fam = (generator_family or "").strip().lower()
    e_fam = (evaluator_family or "").strip().lower()

    if not e_mod:
        raise EvaluatorIndependenceError("Evaluator model name must be explicitly configured.")
    if g_mod and g_mod == e_mod:
        raise EvaluatorIndependenceError(
            f"Dual-LLM violation: evaluator model '{evaluator_model}' cannot equal generator model '{generator_model}'."
        )
    if strict_cross_family and g_fam and e_fam and g_fam == e_fam:
        raise EvaluatorIndependenceError(
            f"Cross-family Dual-LLM violation: evaluator family '{evaluator_family}' cannot match "
            f"generator family '{generator_family}' (ADR-013)."
        )


def compute_qqaf_score(
    question: QuestionV3,
    raw_results: list[CriterionResult],
    issues: list[EvaluationIssue],
    blind_comparison: BlindComparisonOutcome,
    evidence_report: EvidenceVerificationReport,
    *,
    official_clo: OfficialCLO | None = None,
    pass_threshold: float = 90.0,
    revision_threshold: float = 75.0,
    comparison_pool: tuple[str, ...] = (),
    base_weights: dict[str, float] | None = None,
) -> tuple[list[CriterionResult], dict[str, GroupScoreBreakdown], float | None, bool, list[str], EvaluationDecision]:
    """Compute exact QQAF 71-criterion score with Applicability Matrix, UNKNOWN!=PASS,
    anti-double-counting (`dedup_cluster`), and Backend Hard Quality Gate."""
    weights = dict(base_weights or QQAF_GROUP_WEIGHTS)
    qqaf_qtype = question_type_code_to_qqaf_name(question.question_type)
    flags = infer_question_applicability_flags(question, official_clo=official_clo)
    flags["has_comparison_pool"] = bool(comparison_pool)
    applicable_list, not_applicable_reasons = applicable_criteria_for_question(qqaf_qtype, **flags)
    applicable_ids = {c.criterion_id for c in applicable_list}

    if weights != QQAF_GROUP_WEIGHTS or (pass_threshold, revision_threshold) != (90, 75):
        raise ValueError("QQAF V1.1 policy is frozen")
    canonical_ids = {spec.criterion_id for spec in QQAF_CRITERIA}
    errors: list[str] = []
    missing: list[str] = []
    refs = set(evidence_report.independent_span_ids)
    source_refs = {sid for ev in question.resolved_evidences for sid in ev.source_span_ids}
    deterministic_ids = set("A07 B04 C02 C05 C08 D01 D02 D03 D11 D12 D13 D15 E02 E03 F09 G01 G02 G03 G04 G05 G06 G07 G08".split())
    result_by_id: dict[str, CriterionResult] = {}
    for r in raw_results:
        cid = r.criterion_id
        if cid not in canonical_ids or cid in result_by_id:
            errors.append(f"UNKNOWN_OR_DUPLICATE_ID:{cid}")
            continue
        result_by_id[cid] = r
        if cid not in applicable_ids:
            continue
        if r.verdict == "NOT_APPLICABLE" or not r.applicable:
            missing.append(cid)
            del result_by_id[cid]
            continue
        score = r.ordinal_score
        if r.verdict == "UNKNOWN" or (score is None and r.verdict in {"PASS", "FAIL"}):
            missing.append(cid)
            if score is not None:
                errors.append(f"INVALID_SCORE:{cid}")
        elif (r.verdict not in {"PASS", "FAIL"} or type(score) not in {int, float}
              or score not in range(6) or (r.verdict == "PASS") != (score >= 4)):
            errors.append(f"INVALID_VERDICT_SCORE:{cid}")
        if r.evidence_refs and not set(r.evidence_refs) <= (source_refs if cid == "B04" else refs):
            errors.append(f"INVALID_REFERENCE:{cid}")
        if r.validator:
            pool = comparison_pool if cid == "G05" else ()
            if (r.stage != "stage1_deterministic" or r.validator != {
                    "id": cid, "version": "1.1.0", "input_sha256": validator_hash(question, pool)
            } or cid not in deterministic_ids):
                errors.append(f"INVALID_VALIDATOR:{cid}")
        if cid == "G05" and (not r.validator or r.verdict != duplicate_verdict(question, comparison_pool)):
            errors.append("INVALID_DUPLICATE_CHECK")
        if not r.reason.strip() or not (r.evidence_refs or r.validator):
            missing.append(cid)

    # Materialize complete 71-criterion list strictly aligned with QQAF_CRITERIA
    full_71: list[CriterionResult] = []
    missing_applicable_ids: list[str] = []
    for spec in QQAF_CRITERIA:
        cid = spec.criterion_id
        if cid not in applicable_ids:
            full_71.append(
                CriterionResult(
                    criterion_id=cid,
                    group_id=spec.group_id,
                    verdict="NOT_APPLICABLE",
                    ordinal_score=None,
                    severity_if_failed=spec.severity,  # type: ignore[arg-type]
                    dedup_cluster=spec.dedup_cluster,
                    reason=not_applicable_reasons.get(cid, "Not applicable per Applicability Matrix."),
                    stage="applicability_matrix",
                    applicable=False,
                    blocks_hard_gate=False,
                )
            )
            continue

        is_critical_spec = spec.severity == "CRITICAL"
        existing = result_by_id.get(cid)
        if existing is not None:
            full_71.append(
                existing.model_copy(
                    update={
                        "group_id": spec.group_id,
                        "issue_code": f"{cid}_{existing.verdict}" if existing.verdict != "PASS" else None,
                        "remediation": spec.remediation_strategy if existing.verdict != "PASS" else None,
                        "severity_if_failed": spec.severity,
                        "dedup_cluster": spec.dedup_cluster,
                        "blocks_hard_gate": existing.blocks_hard_gate
                        or (is_critical_spec and existing.verdict in {"FAIL", "UNKNOWN"}),
                    }
                )
            )
        else:
            # Applicable criterion without an explicit verdict MUST be marked UNKNOWN (NEVER auto-PASS!)
            missing_applicable_ids.append(cid)
            full_71.append(
                CriterionResult(
                    criterion_id=cid,
                    group_id=spec.group_id,
                    verdict="UNKNOWN",
                    ordinal_score=None,
                    severity_if_failed=spec.severity,  # type: ignore[arg-type]
                    dedup_cluster=spec.dedup_cluster,
                    reason="No evaluation verdict provided for applicable criterion; marked UNKNOWN (not PASS).",
                    stage="backend_completeness_guard",
                    blocks_hard_gate=is_critical_spec,
                )
            )

    blockers = []
    if not blind_comparison.agrees_with_key or blind_comparison.blocks_hard_gate:
        blockers.append(f"BLIND_SOLVER_DISAGREEMENT: {blind_comparison.mismatch_detail}")
    if blind_comparison.solvability_status != "SOLVED":
        missing.append("BLIND")
    ev = evidence_report
    if ev.citation_validity != "VALID" or ev.source_integrity != "VALID":
        errors.append("INVALID_SOURCE")
    if ev.verdict == "CONTRADICTED":
        blockers.append("EVIDENCE_CONTRADICTED")
    elif (ev.verdict != "SUPPORTED" or ev.entailment != "SUPPORTED" or ev.sufficiency != "SUFFICIENT"
          or ev.contradiction != "NONE_DETECTED" or ev.relevance == "NONE" or not refs or not ev.claim_verdicts
          or ev.verifier_method == "unverified_missing_semantic_verifier"):
        missing.append("SEMANTIC_PROOF")
    if ev.verdict == "SUPPORTED":
        from modules.evaluation.evidence_verifier import decompose_question_claims
        claims = decompose_question_claims(question)
        expected = {claim.claim_id: claim.role for claim in claims}
        negative = {c.claim_id for c in claims if c.expected_polarity == "MUST_BE_FALSE_OR_INCORRECT"}
        if len(ev.claim_verdicts) != len(expected) or {d.claim_id: d.role for d in ev.claim_verdicts} != expected:
            missing.append("CLAIM_COVERAGE")
        for detail in ev.claim_verdicts:
            target = "CONTRADICTED" if detail.claim_id in negative else "SUPPORTED"
            if (detail.verdict != target or not detail.evidence_span_ids or not detail.source_quote
                    or not set(detail.evidence_span_ids) <= refs or not detail.evidence_indices
                    or any(i < 1 or i > len(ev.independent_evidences)
                           or detail.source_quote not in ev.independent_evidences[i-1] for i in detail.evidence_indices)):
                missing.append(f"UNPROVEN_CLAIM:{detail.claim_id}")
    if ev.unintended_correct_option_ids:
        blockers.append("UNINTENDED_CORRECT_DISTRACTORS")
    for severity in ("CRITICAL", "MAJOR"):
        failed = [r.criterion_id for r in full_71 if r.verdict == "FAIL" and r.severity_if_failed == severity]
        if failed:
            blockers.append(f"{severity}_FAILURES: {failed}")
    missing.extend(missing_applicable_ids)
    if missing or not applicable_ids:
        blockers.append(f"EVALUATION_INCOMPLETE: {sorted(set(missing))}")
    if errors or missing or not applicable_ids:
        return full_71, {}, None, False, errors + blockers, "EVALUATION_ERROR" if errors else "EVALUATION_INCOMPLETE"

    seen_penalized_clusters: set[str] = set()
    by_group: dict[str, list[CriterionResult]] = {gid: [] for gid in weights}
    for r in full_71:
        by_group.setdefault(r.group_id, []).append(r)

    group_breakdowns: dict[str, GroupScoreBreakdown] = {}
    active_weight_sum = 0.0

    for gid, base_w in weights.items():
        items = by_group.get(gid, [])
        app_items = [r for r in items if r.verdict != "NOT_APPLICABLE"]
        na_cnt = len(items) - len(app_items)
        pass_cnt = sum(1 for r in app_items if r.verdict == "PASS")
        fail_cnt = sum(1 for r in app_items if r.verdict == "FAIL")
        unk_cnt = sum(1 for r in app_items if r.verdict == "UNKNOWN")

        if not app_items:
            group_breakdowns[gid] = GroupScoreBreakdown(
                group_id=gid,
                base_weight=base_w,
                effective_weight=0.0,
                applicable_count=0,
                not_applicable_count=na_cnt,
                pass_count=0,
                fail_count=0,
                unknown_count=0,
                deduplicated_penalty_clusters=0,
                group_score=None,
            )
            continue

        numerator = 0.0
        denominator = 0.0
        deduped_here = 0
        for r in app_items:
            if r.verdict in {"FAIL", "UNKNOWN"} and r.dedup_cluster:
                if r.dedup_cluster in seen_penalized_clusters:
                    deduped_here += 1
                    continue
                seen_penalized_clusters.add(r.dedup_cluster)

            denominator += 1.0
            if r.verdict == "PASS":
                numerator += (r.ordinal_score / 5.0) if r.ordinal_score is not None else 1.0
            elif r.verdict == "FAIL":
                numerator += (r.ordinal_score / 5.0) if r.ordinal_score is not None else 0.0
            else:
                # UNKNOWN receives 0.0 credit and REMAINS in denominator (UNKNOWN != PASS!)
                numerator += 0.0

        g_score = round(100.0 * (numerator / max(denominator, 1.0)), 2)
        active_weight_sum += base_w
        group_breakdowns[gid] = GroupScoreBreakdown(
            group_id=gid,
            base_weight=base_w,
            effective_weight=base_w,
            applicable_count=len(app_items),
            not_applicable_count=na_cnt,
            pass_count=pass_cnt,
            fail_count=fail_cnt,
            unknown_count=unk_cnt,
            deduplicated_penalty_clusters=deduped_here,
            group_score=g_score,
        )

    # Renormalize weights transparently if any entire group was NOT_APPLICABLE
    weighted_total = 0.0
    if active_weight_sum > 0.0:
        for gb in group_breakdowns.values():
            if gb.group_score is not None:
                eff_w = round(gb.base_weight / active_weight_sum, 6)
                gb.effective_weight = eff_w
                weighted_total += eff_w * gb.group_score
    weighted_total = round(min(100.0, max(0.0, weighted_total)), 2)

    hard_gate_passed = not blockers
    decision = quality_decision(weighted_total, hard_gate_passed)
    if ev.verdict == "CONTRADICTED" and any(
            r.verdict == "FAIL" and r.severity_if_failed == "CRITICAL" for r in full_71):
        decision = "AI_FAILED"
    return full_71, group_breakdowns, weighted_total, hard_gate_passed, blockers, decision


def quality_decision(score: float, gate: bool) -> EvaluationDecision:
    if not 0 <= score <= 100:
        raise ValueError("Invalid score")
    if score < 75:
        return "AI_FAILED"
    return "AI_VERIFIED" if gate and score >= 90 else "NEEDS_REVISION"


class IndependentEvaluatorPipeline:
    """Complete 6-stage Independent Dual-LLM Evaluation Pipeline (Section 17)."""

    def __init__(
        self,
        *,
        blind_solver: BlindSolverClient,
        pedagogical_evaluator: PedagogicalEvaluatorClient,
        semantic_verifier: SemanticEvidenceVerifierClient | None = None,
        retriever: HybridRAGRetriever | None = None,
        strict_cross_family: bool = True,
        pass_threshold: float = 90.0,
        revision_threshold: float = 75.0,
    ) -> None:
        self.blind_solver = blind_solver
        self.pedagogical_evaluator = pedagogical_evaluator
        self.semantic_verifier = semantic_verifier
        self.retriever = retriever
        self.strict_cross_family = strict_cross_family
        self.pass_threshold = pass_threshold
        self.revision_threshold = revision_threshold

    def evaluate(
        self,
        question: QuestionV3,
        *,
        canonical_doc: CanonicalDocument | None = None,
        scope: RetrievalScope | None = None,
        official_clo: OfficialCLO | None = None,
        expected_version_number: int | None = None,
        persist_blind: Callable | None = None,
        prepared_evidence=None,
        comparison_pool: tuple[str, ...] = (),
    ) -> EvaluationReport:
        evaluation_id = f"eval_{uuid4().hex}"
        def technical_matrix(results):
            return compute_qqaf_score(
                question, results, [], BlindComparisonOutcome(agrees_with_key=False, solvability_status="UNSOLVABLE"),
                EvidenceVerificationReport(verdict="UNKNOWN"), official_clo=official_clo, comparison_pool=comparison_pool,
            )[0]

        gen_meta = question.generation_metadata or {}
        gen_model = str(gen_meta.get("generator_model") or "unknown-generator")
        gen_family = str(gen_meta.get("generator_family") or "")

        # Enforce Dual-LLM cross-family independence BEFORE calling Model B
        assert_dual_llm_independence(
            generator_model=gen_model,
            generator_family=gen_family,
            evaluator_model=self.blind_solver.model_name,
            evaluator_family=self.blind_solver.model_family,
            strict_cross_family=self.strict_cross_family,
        )
        assert_dual_llm_independence(
            generator_model=gen_model,
            generator_family=gen_family,
            evaluator_model=self.pedagogical_evaluator.model_name,
            evaluator_family=self.pedagogical_evaluator.model_family,
            strict_cross_family=self.strict_cross_family,
        )
        if self.semantic_verifier is not None:
            assert_dual_llm_independence(
                generator_model=gen_model,
                generator_family=gen_family,
                evaluator_model=self.semantic_verifier.model_name,
                evaluator_family=self.semantic_verifier.model_family,
                strict_cross_family=self.strict_cross_family,
            )

        # Stage 1: Deterministic & Symbolic Validation
        det_results, det_issues = run_deterministic_validation(
            question,
            canonical_doc=canonical_doc,
            official_clo=official_clo,
            expected_version_number=expected_version_number,
            comparison_pool=comparison_pool,
        )

        # Stage 2 (Section 13 G01/G02): Build Answer-Free DTO -> Independent Answer-Free Evidence Retrieval
        # -> Evidence-Grounded Blind Solver -> Persist Blind Solution BEFORE revealing Generator Key!
        answer_free_dto = build_blind_solver_input(question)
        if prepared_evidence is None:
            blind_ev_texts, _ = retrieve_blind_evidence(
                answer_free_dto, retriever=self.retriever, scope=scope, top_k=4,
            )
        else:
            if not scope or any(e.document_version_id != question.document_version_id
                                or e.document_version_id not in scope.allowed_document_version_ids
                                for e in prepared_evidence.evidences):
                raise ValueError("Unscoped blind evidence")
            blind_ev_texts = [e.exact_source_text for e in prepared_evidence.evidences if e.exact_source_text.strip()][:4]
        blind_input = answer_free_dto.model_copy(update={"independent_evidences": blind_ev_texts})

        try:
            blind_result = self.blind_solver.solve_blind(blind_input)
        except Exception as exc:
            # Technical LLM / transport / JSON error -> EVALUATION_ERROR (never falsely blame content as AI_FAILED)
            err_msg = f"Blind Solver technical error ({type(exc).__name__})"
            empty_bs = BlindSolverResult(
                question_id=question.question_id,
                version_number=question.version_number,
                evaluator_model=self.blind_solver.model_name,
                evaluator_family=self.blind_solver.model_family,
                solvability_status="UNSOLVABLE",
                solved_response=None,
                reasoning=err_msg,
            )
            empty_cmp = BlindComparisonOutcome(
                agrees_with_key=False,
                solvability_status="UNSOLVABLE",
                mismatch_detail=err_msg,
                blocks_hard_gate=True,
            )
            empty_ev = EvidenceVerificationReport(
                verdict="INSUFFICIENT_EVIDENCE",
                coverage_ratio=0.0,
                loops_executed=0,
                notes=[err_msg],
            )
            return EvaluationReport(
                evaluation_id=evaluation_id,
                question_id=question.question_id,
                version_number=question.version_number,
                generator_model=gen_model,
                generator_family=gen_family,
                evaluator_model=self.pedagogical_evaluator.model_name,
                evaluator_family=self.pedagogical_evaluator.model_family,
                blind_solver_result=empty_bs,
                blind_comparison=empty_cmp,
                evidence_report=empty_ev,
                criterion_results=technical_matrix(det_results),
                issues=det_issues,
                group_scores={},
                weighted_score=None,
                hard_gate_passed=False,
                hard_gate_blockers=[f"EVALUATION_ERROR: {err_msg}"],
                decision="EVALUATION_ERROR",
                retry_eligible=True,
            )

        # Reveal Generator Key ONLY AFTER Blind Solver result is produced & persisted
        if persist_blind is not None:
            persist_blind(evaluation_id, blind_input, blind_result)
        blind_comparison = compare_blind_solution_with_key(question, blind_result)

        blind_results: list[CriterionResult] = []
        blind_issues: list[EvaluationIssue] = []
        if blind_comparison.agrees_with_key:
            blind_results.append(
                CriterionResult(
                    criterion_id="A02",
                    group_id="A",
                    verdict="PASS",
                    ordinal_score=5.0,
                    severity_if_failed="CRITICAL",
                    dedup_cluster="answer_key_accuracy",
                    reason="Independent Evidence-Grounded Blind Solver agreed with generator answer key.",
                    stage="stage2_blind_solver",
                    blocks_hard_gate=False,
                )
            )
        else:
            blind_results.append(
                CriterionResult(
                    criterion_id="A02",
                    group_id="A",
                    verdict="FAIL",
                    ordinal_score=0.0,
                    severity_if_failed="CRITICAL",
                    dedup_cluster="answer_key_accuracy",
                    reason=blind_comparison.mismatch_detail,
                    stage="stage2_blind_solver",
                    blocks_hard_gate=True,
                )
            )
            blind_issues.append(
                EvaluationIssue(
                    issue_id="blind_001_A02",
                    criterion_id="A02",
                    severity="CRITICAL",
                    dedup_cluster="answer_key_accuracy",
                    summary=blind_comparison.mismatch_detail,
                    recommended_remediation="CORRECT_ANSWER"
                    if blind_comparison.solvability_status == "SOLVED"
                    else "REWRITE_STEM",
                    affected_component="answer_key",
                )
            )

        # Stage 3 (P0-A): Full Independent Semantic Evidence Verification (never uses lexical overlap for B02=PASS)
        try:
            ev_report, ev_results, ev_issues = verify_evidence_independently(
                question,
                retriever=self.retriever,
                scope=scope,
                semantic_verifier=self.semantic_verifier,
                prepared=prepared_evidence,
                canonical_doc=canonical_doc,
            )
        except Exception as exc:
            err_msg = f"Semantic Evidence Verifier technical error ({type(exc).__name__})"
            empty_ev = EvidenceVerificationReport(
                verdict="UNKNOWN",
                entailment="UNKNOWN",
                contradiction="UNCHECKED",
                sufficiency="UNCHECKED",
                verifier_method="semantic_verifier_error",
                notes=[err_msg],
            )
            return EvaluationReport(
                evaluation_id=evaluation_id,
                question_id=question.question_id,
                version_number=question.version_number,
                generator_model=gen_model,
                generator_family=gen_family,
                evaluator_model=self.pedagogical_evaluator.model_name,
                evaluator_family=self.pedagogical_evaluator.model_family,
                blind_solver_result=blind_result,
                blind_comparison=blind_comparison,
                evidence_report=empty_ev,
                criterion_results=technical_matrix([*det_results, *blind_results]),
                issues=[*det_issues, *blind_issues],
                group_scores={},
                weighted_score=None,
                hard_gate_passed=False,
                hard_gate_blockers=[f"EVALUATION_ERROR: {err_msg}"],
                decision="EVALUATION_ERROR",
                retry_eligible=True,
            )

        # Response semantics including D14 belong to the independent evidence-based evaluation.
        for result in blind_results:
            result.evidence_refs = list(ev_report.independent_span_ids)
        if official_clo:
            ev_report.official_clo = official_clo.model_dump()
        # Stage 5: Pedagogical Evaluation (Model B over remaining applicable criteria)
        qqaf_qtype = question_type_code_to_qqaf_name(question.question_type)
        flags = infer_question_applicability_flags(question, official_clo=official_clo)
        flags["has_comparison_pool"] = bool(comparison_pool)
        applicable_specs, _ = applicable_criteria_for_question(qqaf_qtype, **flags)
        already_checked = {r.criterion_id for r in (*det_results, *blind_results, *ev_results)}
        remaining_ids = [s.criterion_id for s in applicable_specs if s.criterion_id not in already_checked]

        try:
            ped_results, ped_issues, ped_meta = self.pedagogical_evaluator.evaluate_pedagogical(
                question, remaining_ids, ev_report
            )
        except Exception as exc:
            err_msg = f"Pedagogical Evaluator technical error ({type(exc).__name__})"
            return EvaluationReport(
                evaluation_id=evaluation_id,
                question_id=question.question_id,
                version_number=question.version_number,
                generator_model=gen_model,
                generator_family=gen_family,
                evaluator_model=self.pedagogical_evaluator.model_name,
                evaluator_family=self.pedagogical_evaluator.model_family,
                blind_solver_result=blind_result,
                blind_comparison=blind_comparison,
                evidence_report=ev_report,
                criterion_results=technical_matrix([*det_results, *blind_results, *ev_results]),
                issues=[*det_issues, *blind_issues, *ev_issues],
                group_scores={},
                weighted_score=None,
                hard_gate_passed=False,
                hard_gate_blockers=[f"EVALUATION_ERROR: {err_msg}"],
                decision="EVALUATION_ERROR",
                retry_eligible=True,
            )

        if expected_version_number is not None and expected_version_number != question.version_number:
            raise ValueError("Stale version")
        all_raw_results = [*det_results, *blind_results, *ev_results, *ped_results]
        all_issues = [*det_issues, *blind_issues, *ev_issues, *ped_issues]

        # Stage 6: Backend Scoring, Hard Quality Gate & Decision Policy
        full_71, group_scores, weighted_score, hard_gate_passed, blockers, decision = compute_qqaf_score(
            question,
            all_raw_results,
            all_issues,
            blind_comparison,
            ev_report,
            official_clo=official_clo,
            comparison_pool=comparison_pool,
            pass_threshold=self.pass_threshold,
            revision_threshold=self.revision_threshold,
        )

        return EvaluationReport(
            evaluation_id=evaluation_id,
            question_id=question.question_id,
            version_number=question.version_number,
            generator_model=gen_model,
            generator_family=gen_family,
            evaluator_model=self.pedagogical_evaluator.model_name,
            evaluator_family=self.pedagogical_evaluator.model_family,
            blind_solver_result=blind_result,
            blind_comparison=blind_comparison,
            evidence_report=ev_report,
            criterion_results=full_71,
            issues=all_issues,
            group_scores=group_scores,
            weighted_score=weighted_score,
            hard_gate_passed=hard_gate_passed,
            hard_gate_blockers=blockers,
            decision=decision,
            evaluated_bloom_level=ped_meta.get("evaluated_bloom_level", question.generated_bloom_level),
            bloom_evaluation_reason=str(ped_meta.get("bloom_evaluation_reason") or ""),
            retry_eligible=(decision in {"NEEDS_REVISION", "EVALUATION_INCOMPLETE", "EVALUATION_ERROR"}),
        )
