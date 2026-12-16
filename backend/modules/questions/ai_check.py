"""Question state changes around AI evaluation (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 7.6 và 19.1).

Generate/submit -> AI_CHECKING -> (PASSED/FAILED) -> PENDING. A final ERROR returns
the question to DRAFT with the "AI kiểm định lỗi" label; the author may then rerun
the check or submit with the "chưa có kết quả AI" label.
"""

from __future__ import annotations

from copy import deepcopy

__all__ = [
    "AI_CHECKING",
    "AI_ERROR_LABEL",
    "NO_AI_RESULT_LABEL",
    "fields_after_ai_failure",
    "fields_after_ai_result",
    "has_valid_ai_result",
]

AI_CHECKING = "AI_CHECKING"
AI_ERROR_LABEL = "AI_ERROR"
NO_AI_RESULT_LABEL = "NO_AI_RESULT"
RESULT_STATUSES = {"PASSED", "FAILED"}


def has_valid_ai_result(question: dict) -> bool:
    """A PASSED/FAILED result bound to the current version (mục 11.1)."""
    summary = question.get("quality_summary") or {}
    evaluated = summary.get("evaluated_version_id")
    return (
        question.get("evaluation_status") in RESULT_STATUSES
        and evaluated is not None
        and str(evaluated) == str(question.get("current_version_id"))
        and not summary.get("error")
    )


def fields_after_ai_result(question: dict, now) -> dict:
    """Question fields to set when a PASSED/FAILED result is recorded."""
    if question.get("review_status") == AI_CHECKING:
        submission = deepcopy(question.get("review_submission") or {})
        submission["submitted_at"] = now
        return {"review_status": "PENDING", "ai_check_label": None, "review_submission": submission}
    if question.get("ai_check_label"):
        return {"ai_check_label": None}
    return {}


def fields_after_ai_failure(question: dict) -> dict:
    """Question fields to set when the check ends without a result (ERROR/STALE/CANCELLED)."""
    if question.get("review_status") == AI_CHECKING:
        return {"review_status": "DRAFT", "ai_check_label": AI_ERROR_LABEL}
    return {}
