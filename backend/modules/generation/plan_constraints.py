"""Validate generation matrix rows against Bloom × dạng câu × CLO (mục 5.2–5.7)."""

from __future__ import annotations

from core.config import settings
from modules.generation.mongodb import get_document_learning_outcomes
from modules.generation.schemas import QuestionGenerateRequest, QuestionPlanItem
from modules.questions.classification_rules import (
    bloom_level_from_code,
    clo_selectable,
    ensure_bloom_allowed,
)

__all__ = ["validate_generation_plan_constraints"]


def _outcome_map(document_id: str) -> dict[str, dict]:
    return {
        str(item["id"]): item
        for item in get_document_learning_outcomes(document_id)
        if item.get("id")
    }


def _validate_plan_item(item: QuestionPlanItem, *, outcomes: dict[str, dict], row_label: str) -> None:
    bloom_code = item.bloom_level.value if item.bloom_level else None
    bloom_level = bloom_level_from_code(bloom_code)
    primary_clo_id = (item.primary_clo_id or "").strip() or None
    bloom_target = None

    if settings.require_primary_clo:
        if not outcomes:
            raise ValueError(
                "Học phần của tài liệu chưa có CLO kiến thức/kỹ năng hiệu lực; "
                "không thể sinh câu hỏi khi bắt buộc gắn CLO chính."
            )
        if not primary_clo_id:
            raise ValueError(f"{row_label}: vui lòng chọn CLO chính.")
        outcome = outcomes.get(primary_clo_id)
        if outcome is None:
            raise ValueError(f"{row_label}: CLO chính không thuộc học phần của tài liệu.")
        if not clo_selectable(outcome):
            raise ValueError(
                f"{row_label}: CLO {outcome.get('clo_code') or primary_clo_id} "
                "không còn hiệu lực hoặc không dùng để sinh câu hỏi."
            )
        bloom_target = outcome.get("bloom_target")

    ensure_bloom_allowed(item.question_type.value, bloom_level, bloom_target)


def validate_generation_plan_constraints(req: QuestionGenerateRequest) -> None:
    """Raise ValueError when the matrix violates Bloom/CLO business rules."""
    outcomes = _outcome_map(req.document_id)
    plan = req.effective_plan()
    for index, item in enumerate(plan, start=1):
        _validate_plan_item(item, outcomes=outcomes, row_label=f"Dòng {index}")
