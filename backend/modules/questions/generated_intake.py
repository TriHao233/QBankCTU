"""Persist overnight generation output straight into the AI check (nghiệp vụ V2 mục 7.1, 8.3).

Each generated question is saved with origin AI, then goes through the same submission
path as a manual submit: subject/CLO/flag checks, AI_CHECKING and an evaluation job.
A question that cannot be submitted stays DRAFT for its author to fix.
"""

from __future__ import annotations

import logging

from core.config import settings
from modules.questions.schemas import QuestionCreateRequest

logger = logging.getLogger(__name__)

__all__ = ["intake_generated_questions"]


def _bloom_number(value) -> int | None:
    try:
        return int(str(value or "").split("_", 1)[0])
    except ValueError:
        return None


def _create_request(question: dict) -> QuestionCreateRequest:
    return QuestionCreateRequest(
        content=str(question.get("question") or "").strip(),
        question_type=question.get("question_type") or "trac_nghiem",
        bloom_level=_bloom_number(question.get("bloom_level")),
        difficulty=question.get("difficulty") or None,
        question_data={
            "options": question.get("options"),
            "correct_answer": question.get("correct_answer"),
            "explanation": question.get("explanation"),
            "model_source_context": question.get("source_context"),
            "source_keywords": question.get("source_keywords") or [],
            "false_mutation": question.get("false_mutation"),
            "validation_warnings": question.get("validation_warnings") or [],
        },
        document_id=question.get("document_id"),
        source_chunk_ids=question.get("source_chunk_ids") or [],
        clo_ids=question.get("clo_ids") or [],
        generation_run_id=question.get("generation_run_id"),
    )


def intake_generated_questions(questions: list[dict], requested_by_user_id, *,
                               question_service=None, workflow_service=None) -> dict:
    """Returns counts plus the saved question id for each input (None when it failed)."""
    if question_service is None:
        from modules.questions.service import get_question_service
        question_service = get_question_service()
    if workflow_service is None:
        from modules.questions.workflow_service import get_workflow_service
        workflow_service = get_workflow_service()

    summary = {"saved": 0, "ai_checking": 0, "draft": 0, "failed": 0, "question_ids": []}
    for question in questions:
        try:
            created = question_service.create(
                _create_request(question), requested_by_user_id, actor_role="Teacher",
            )
        except Exception as exc:
            logger.warning("Could not save generated question for %s: %s", requested_by_user_id, exc)
            summary["failed"] += 1
            summary["question_ids"].append(None)
            continue
        summary["saved"] += 1
        summary["question_ids"].append(created["id"])
        try:
            submitted = question_service.submit_for_review(created["id"], None)
        except (ValueError, PermissionError) as exc:
            logger.info("Generated question %s kept as draft: %s", created["id"], exc)
            summary["draft"] += 1
            continue
        if submitted and submitted.get("review_status") == "AI_CHECKING":
            try:
                workflow_service.enqueue_auto_evaluation(
                    created["id"],
                    expected_version=submitted["current_version"],
                    requested_by_user_id=requested_by_user_id,
                    evaluator_model_code=settings.evaluation_model_provider,
                    trigger="GENERATION",
                )
            except Exception as exc:
                logger.exception("Could not enqueue evaluation for generated question %s", created["id"])
                try:
                    workflow_service.mark_evaluation_enqueue_error(
                        created["id"],
                        expected_version=submitted["current_version"],
                        evaluator_model_code=settings.evaluation_model_provider,
                        message=str(exc),
                    )
                except Exception:
                    logger.exception("Could not record evaluation enqueue error for %s", created["id"])
        summary["ai_checking"] += 1
    return summary
