"""Stage 2: Independent Blind Solver for Dual-LLM Evaluation (Section 17 Stage 2).

Structural Isolation Guarantee:
- `build_blind_solver_input(question)` constructs a strict DTO (`BlindSolverInput`)
  physically omitting `correct_option_id`, `correct_option_ids`, `correct_boolean`,
  `accepted_answers`, `correct_pairs`, `correct_order`, `accepted_permutations`,
  `explanation`, `option_rationales`, `distractor_strategy`, and generator confidence.
- Model B solves the question purely from `BlindSolverInput` (plus optional clean source
  evidence when testing grounded reading) and persists `BlindSolverResult` BEFORE any
  answer-key comparison occurs.
- Disagreement NEVER auto-overwrites the generator's answer key; it triggers structured
  verification / `NEEDS_REVISION` / `CRITICAL` failure for human or refinement resolution.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from modules.generation.question_types_v3 import (
    FillInTheBlankQuestion,
    MatchingQuestion,
    MultipleResponseQuestion,
    NormalizationPolicy,
    OrderingQuestion,
    QuestionV3,
    ScenarioBasedQuestion,
    SingleBestAnswerQuestion,
    TrueFalseQuestion,
)

SolvabilityStatus = Literal["SOLVED", "AMBIGUOUS_MULTIPLE_ANSWERS", "INSUFFICIENT_DATA", "UNSOLVABLE"]


class StrippedChoice(BaseModel):
    option_id: str
    text: str


class BlindSolverInput(BaseModel):
    """Answer-stripped view sent to Model B. Contains ZERO answer keys or rationales."""

    question_id: str
    version_number: int
    question_type: str
    language: str
    stimulus: str | None = None
    stem: str
    options: list[StrippedChoice] = Field(default_factory=list)
    left_items: list[StrippedChoice] = Field(default_factory=list)
    right_items: list[StrippedChoice] = Field(default_factory=list)
    order_items: list[StrippedChoice] = Field(default_factory=list)
    word_bank: list[str] | None = None
    allow_reuse: bool | None = None
    interaction_mode: str | None = None
    response_interaction: str | None = None
    independent_evidences: list[str] = Field(default_factory=list)


class BlindSolverResult(BaseModel):
    question_id: str
    version_number: int
    evaluator_model: str
    evaluator_family: str
    solvability_status: SolvabilityStatus
    solved_response: Any  # str | list[str] | bool | dict[str, str] | None
    reasoning: str = ""
    solved_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    persisted_before_comparison: bool = True


class BlindComparisonOutcome(BaseModel):
    agrees_with_key: bool
    solvability_status: SolvabilityStatus
    mismatch_detail: str = ""
    blocks_hard_gate: bool = False


class BlindSolverClient(Protocol):
    model_name: str
    model_family: str

    def solve_blind(self, blind_input: BlindSolverInput) -> BlindSolverResult: ...


def build_blind_solver_input(
    question: QuestionV3,
    *,
    independent_evidences: list[str] | None = None,
) -> BlindSolverInput:
    """Strip ALL answer keys, explanations, and distractor rationales before sending to Model B.
    Optionally attaches independently retrieved evidence (retrieved strictly without generator keys).
    """
    kwargs: dict[str, Any] = {
        "question_id": question.question_id,
        "version_number": question.version_number,
        "question_type": question.question_type,
        "language": question.language,
        "stem": question.stem,
        "independent_evidences": list(independent_evidences or []),
    }
    if isinstance(question, (SingleBestAnswerQuestion, MultipleResponseQuestion)):
        kwargs["options"] = [StrippedChoice(option_id=o.option_id, text=o.text) for o in question.options]
    elif isinstance(question, ScenarioBasedQuestion):
        kwargs["stimulus"] = question.stimulus
        kwargs["response_interaction"] = question.response_interaction
        kwargs["options"] = [StrippedChoice(option_id=o.option_id, text=o.text) for o in question.options]
    elif isinstance(question, FillInTheBlankQuestion):
        kwargs["interaction_mode"] = question.interaction_mode
        kwargs["word_bank"] = list(question.word_bank) if question.word_bank else None
    elif isinstance(question, MatchingQuestion):
        kwargs["allow_reuse"] = question.allow_reuse
        kwargs["left_items"] = [StrippedChoice(option_id=i.item_id, text=i.text) for i in question.left_items]
        kwargs["right_items"] = [StrippedChoice(option_id=i.item_id, text=i.text) for i in question.right_items]
    elif isinstance(question, OrderingQuestion):
        kwargs["order_items"] = [StrippedChoice(option_id=i.item_id, text=i.text) for i in question.items]
    return BlindSolverInput(**kwargs)


def normalize_constructed_answer(text: str, policy: NormalizationPolicy) -> str:
    val = str(text or "")
    if policy.normalize_unicode_nfc:
        val = unicodedata.normalize("NFC", val)
    if policy.strip_whitespace:
        val = re.sub(r"\s+", " ", val.strip())
    if not policy.case_sensitive:
        val = val.lower()
    if policy.ignore_punctuation:
        val = re.sub(r"[,.;:!?\"'`]", "", val).strip()
    return val


def _match_fib_answer(solved: Any, question: FillInTheBlankQuestion) -> bool:
    if not isinstance(solved, str) or not solved.strip():
        return False
    policy = question.normalization_policy
    norm_solved = normalize_constructed_answer(solved, policy)
    if question.interaction_mode == "gap_match" and solved not in (question.word_bank or []):
        return False
    for accepted in question.accepted_answers:
        norm_acc = normalize_constructed_answer(accepted, policy)
        if norm_solved == norm_acc:
            return True
        if policy.numeric_tolerance is not None:
            try:
                if abs(float(norm_solved) - float(norm_acc)) <= policy.numeric_tolerance:
                    return True
            except ValueError:
                pass
    return False


def _match_ordering_answer(solved: Any, question: OrderingQuestion) -> bool:
    if not isinstance(solved, list) or not all(isinstance(k, str) for k in solved):
        return False
    if solved == question.correct_order:
        return True
    if solved in question.accepted_permutations:
        return True
    if question.precedence_constraints and set(solved) == set(question.correct_order) and len(solved) == len(question.correct_order):
        pos = {item_id: idx for idx, item_id in enumerate(solved)}
        if all(pos[before] < pos[after] for before, after in question.precedence_constraints):
            return True
    return False


def compare_blind_solution_with_key(
    question: QuestionV3,
    blind_result: BlindSolverResult,
) -> BlindComparisonOutcome:
    """Compare persisted Model B blind solution against generator key across all 7 question types.

    NEVER mutates or overwrites the question's answer key.
    """
    if blind_result.solvability_status != "SOLVED":
        return BlindComparisonOutcome(
            agrees_with_key=False,
            solvability_status=blind_result.solvability_status,
            mismatch_detail=(
                f"Independent Blind Solver ({blind_result.evaluator_model}) reported "
                f"solvability_status={blind_result.solvability_status}: {blind_result.reasoning}"
            ),
            blocks_hard_gate=True,
        )

    solved = blind_result.solved_response
    agrees = False
    expected_repr: Any = None

    if isinstance(question, SingleBestAnswerQuestion):
        expected_repr = question.correct_option_id
        agrees = str(solved).strip().upper() == question.correct_option_id.strip().upper()
    elif isinstance(question, MultipleResponseQuestion):
        expected_repr = sorted(question.correct_option_ids)
        agrees = isinstance(solved, list) and sorted(str(x).strip().upper() for x in solved) == sorted(
            x.strip().upper() for x in question.correct_option_ids
        )
    elif isinstance(question, TrueFalseQuestion):
        expected_repr = question.correct_boolean
        agrees = isinstance(solved, bool) and solved is question.correct_boolean
    elif isinstance(question, FillInTheBlankQuestion):
        expected_repr = question.accepted_answers
        agrees = _match_fib_answer(solved, question)
    elif isinstance(question, MatchingQuestion):
        expected_repr = question.correct_pairs
        agrees = isinstance(solved, dict) and dict(solved) == dict(question.correct_pairs)
    elif isinstance(question, OrderingQuestion):
        expected_repr = question.correct_order
        agrees = _match_ordering_answer(solved, question)
    elif isinstance(question, ScenarioBasedQuestion):
        expected_repr = sorted(question.correct_option_ids)
        if question.response_interaction == "single_choice":
            if isinstance(solved, list) and len(solved) == 1:
                agrees = str(solved[0]).strip().upper() == question.correct_option_ids[0].strip().upper()
            else:
                agrees = str(solved).strip().upper() == question.correct_option_ids[0].strip().upper()
        else:
            agrees = isinstance(solved, list) and sorted(str(x).strip().upper() for x in solved) == sorted(
                x.strip().upper() for x in question.correct_option_ids
            )

    if agrees:
        return BlindComparisonOutcome(
            agrees_with_key=True,
            solvability_status="SOLVED",
            mismatch_detail="",
            blocks_hard_gate=False,
        )
    return BlindComparisonOutcome(
        agrees_with_key=False,
        solvability_status="SOLVED",
        mismatch_detail=(
            f"Blind Solver ({blind_result.evaluator_model}) solved {solved!r} != generator key {expected_repr!r}. "
            "Generator key preserved; flagged for verification/revision."
        ),
        blocks_hard_gate=True,
    )
