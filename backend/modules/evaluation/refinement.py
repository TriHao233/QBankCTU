"""Corrective Refinement Engine for QBankCTU V3 (Section 19).

Design invariants:
- Supports all 11 exact Section 19 remediation actions.
- Targeted repair: does NOT regenerate the entire question when only a distractor or explanation failed.
- Every content change produces a NEW immutable `version_number` in `DRAFT` state and triggers full re-evaluation.
- Bounded automated loop: default `max_rounds = 2`.
- Exhausting `max_rounds` without reaching `AI_VERIFIED` ends cleanly in `AI_FAILED`
  (NEVER enters the official Human Review approval queue automatically).
"""
from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field

from modules.documents.ingest.canonical import CanonicalDocument
from modules.evaluation.deterministic_validator import EvaluationIssue
from modules.evaluation.scoring_engine import EvaluationReport, IndependentEvaluatorPipeline
from modules.generation.question_types_v3 import QuestionV3
from modules.knowledge.extractor import OfficialCLO
from modules.rag.hybrid_v3 import RetrievalScope

RemediationAction = Literal[
    "REWRITE_STEM",
    "REGENERATE_DISTRACTOR",
    "CORRECT_ANSWER",
    "CORRECT_EXPLANATION",
    "RETRIEVE_ADDITIONAL_EVIDENCE",
    "ADJUST_BLOOM",
    "ADJUST_DIFFICULTY",
    "CHANGE_KNOWLEDGE_UNIT",
    "REGENERATE_QUESTION",
    "REQUEST_HUMAN_ATTENTION",
    "REJECT",
]

ALL_REMEDIATION_ACTIONS: tuple[RemediationAction, ...] = (
    "REWRITE_STEM",
    "REGENERATE_DISTRACTOR",
    "CORRECT_ANSWER",
    "CORRECT_EXPLANATION",
    "RETRIEVE_ADDITIONAL_EVIDENCE",
    "ADJUST_BLOOM",
    "ADJUST_DIFFICULTY",
    "CHANGE_KNOWLEDGE_UNIT",
    "REGENERATE_QUESTION",
    "REQUEST_HUMAN_ATTENTION",
    "REJECT",
)


class RefinementPlan(BaseModel):
    round_number: int = Field(ge=1)
    actions: list[RemediationAction] = Field(min_length=1)
    targeted_issues: list[EvaluationIssue] = Field(default_factory=list)
    full_regeneration_required: bool = False


class RefinementStepRecord(BaseModel):
    round_number: int
    previous_version: int
    new_version: int
    actions_applied: list[RemediationAction]
    new_evaluation_decision: str
    new_weighted_score: float


class RefinementLoopResult(BaseModel):
    final_status: Literal[
        "AI_VERIFIED",
        "AI_FAILED",
        "REQUEST_HUMAN_ATTENTION",
        "EVALUATION_INCOMPLETE",
        "EVALUATION_ERROR",
    ]
    final_question: QuestionV3
    final_report: EvaluationReport
    rounds_executed: int = Field(ge=0)
    history: list[RefinementStepRecord] = Field(default_factory=list)
    version_snapshots: list[QuestionV3] = Field(default_factory=list)
    failure_reason: str | None = None


class TargetedRepairHandler(Protocol):
    def apply_repair(self, question: QuestionV3, plan: RefinementPlan) -> QuestionV3: ...


def select_remediation_plan(report: EvaluationReport, *, round_number: int) -> RefinementPlan:
    """Select targeted Section 19 remediation actions without unnecessary full regeneration."""
    if not report.issues:
        return RefinementPlan(
            round_number=round_number,
            actions=["REQUEST_HUMAN_ATTENTION"],
            targeted_issues=[],
            full_regeneration_required=False,
        )

    valid_set = set(ALL_REMEDIATION_ACTIONS)
    actions: list[RemediationAction] = []
    for issue in report.issues:
        act = issue.recommended_remediation
        if act in valid_set and act not in actions:
            actions.append(act)  # type: ignore[arg-type]

    if not actions:
        actions = ["REWRITE_STEM"]

    # Only escalate to REGENERATE_QUESTION when security/injection or >=4 distinct major/critical components fail
    affected_components = {iss.affected_component for iss in report.issues if iss.severity in {"CRITICAL", "MAJOR"}}
    full_regen = "REGENERATE_QUESTION" in actions or len(affected_components) >= 4
    if full_regen and "REGENERATE_QUESTION" not in actions:
        actions = ["REGENERATE_QUESTION"]

    return RefinementPlan(
        round_number=round_number,
        actions=actions,
        targeted_issues=list(report.issues),
        full_regeneration_required=full_regen,
    )


def repair_changes_content(before: QuestionV3, after: QuestionV3) -> bool:
    """Ignore server metadata, generated timestamps and the proposed version when detecting a copied reply."""
    fields = {
        "stem", "stimulus", "explanation", "options", "correct_option_id", "correct_option_ids",
        "correct_boolean", "false_basis_explanation", "accepted_answers", "word_bank",
        "left_items", "right_items", "correct_pairs", "items", "correct_order",
        "accepted_permutations", "precedence_constraints", "predicted_difficulty", "generated_bloom_level", "knowledge_dimension",
    }
    return before.model_dump(include=fields) != after.model_dump(include=fields)


def run_bounded_refinement_loop(
    initial_question: QuestionV3,
    *,
    evaluator: IndependentEvaluatorPipeline,
    repair_handler: TargetedRepairHandler,
    canonical_doc: CanonicalDocument | None = None,
    scope: RetrievalScope | None = None,
    official_clo: OfficialCLO | None = None,
    max_rounds: int = 2,
) -> RefinementLoopResult:
    """Run initial evaluation + up to `max_rounds` (default 2) targeted corrective refinement cycles.

    Every repair bumps `version_number` immutably (preserving all prior snapshots) and re-runs
    full 6-stage independent evaluation. Never leaks an unverified question to Human Review.
    """
    max_rounds = max(0, min(2, max_rounds))
    current_q = initial_question
    snapshots: list[QuestionV3] = [current_q]
    history: list[RefinementStepRecord] = []

    current_report = evaluator.evaluate(
        current_q,
        canonical_doc=canonical_doc,
        scope=scope,
        official_clo=official_clo,
        expected_version_number=current_q.version_number,
    )
    if current_report.decision in {"AI_VERIFIED", "EVALUATION_INCOMPLETE", "EVALUATION_ERROR"}:
        return RefinementLoopResult(
            final_status=current_report.decision,  # type: ignore[arg-type]
            final_question=current_q,
            final_report=current_report,
            rounds_executed=0,
            history=[],
            version_snapshots=snapshots,
            failure_reason=(
                None
                if current_report.decision == "AI_VERIFIED"
                else f"Stopped refinement due to technical/incomplete evaluation: {current_report.hard_gate_blockers}"
            ),
        )

    for round_idx in range(1, max_rounds + 1):
        plan = select_remediation_plan(current_report, round_number=round_idx)
        if "REJECT" in plan.actions:
            return RefinementLoopResult(
                final_status="AI_FAILED",
                final_question=current_q,
                final_report=current_report,
                rounds_executed=round_idx - 1,
                history=history,
                version_snapshots=snapshots,
                failure_reason=f"Remediation action REJECT triggered: {current_report.hard_gate_blockers}",
            )
        if "REQUEST_HUMAN_ATTENTION" in plan.actions and len(plan.actions) == 1:
            return RefinementLoopResult(
                final_status="REQUEST_HUMAN_ATTENTION",
                final_question=current_q,
                final_report=current_report,
                rounds_executed=round_idx - 1,
                history=history,
                version_snapshots=snapshots,
                failure_reason="Requires lecturer intervention before automated repair.",
            )

        repaired = repair_handler.apply_repair(current_q, plan)
        if not repair_changes_content(current_q, repaired):
            return RefinementLoopResult(
                final_status="AI_FAILED", final_question=current_q, final_report=current_report,
                rounds_executed=round_idx, history=history, version_snapshots=snapshots,
                failure_reason="NO_CONTENT_CHANGE",
            )
        # Enforce immutable version increment regardless of handler implementation
        next_version = current_q.version_number + 1
        if repaired.version_number != next_version:
            repaired = repaired.model_copy(update={"version_number": next_version})
        # Reset empirical_difficulty to None invariant
        if repaired.empirical_difficulty is not None:
            repaired = repaired.model_copy(update={"empirical_difficulty": None})

        snapshots.append(repaired)
        new_report = evaluator.evaluate(
            repaired,
            canonical_doc=canonical_doc,
            scope=scope,
            official_clo=official_clo,
            expected_version_number=repaired.version_number,
        )
        history.append(
            RefinementStepRecord(
                round_number=round_idx,
                previous_version=current_q.version_number,
                new_version=repaired.version_number,
                actions_applied=list(plan.actions),
                new_evaluation_decision=new_report.decision,
                new_weighted_score=new_report.weighted_score,
            )
        )
        current_q = repaired
        current_report = new_report

        if current_report.decision == "AI_VERIFIED":
            return RefinementLoopResult(
                final_status="AI_VERIFIED",
                final_question=current_q,
                final_report=current_report,
                rounds_executed=round_idx,
                history=history,
                version_snapshots=snapshots,
            )

    return RefinementLoopResult(
        final_status="AI_FAILED",
        final_question=current_q,
        final_report=current_report,
        rounds_executed=max_rounds,
        history=history,
        version_snapshots=snapshots,
        failure_reason=(
            f"Exhausted max_refinement_rounds={max_rounds} without achieving AI_VERIFIED "
            f"(final score={current_report.weighted_score}, blockers={current_report.hard_gate_blockers})."
        ),
    )
