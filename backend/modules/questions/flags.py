"""Blocking question flags driven by CLO changes (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 5.7, 19.2)."""

from __future__ import annotations

import logging

from bson import ObjectId

from core.config import settings

__all__ = ["CLO_FLAGS", "classification_flags", "flag_questions_for_clo"]

logger = logging.getLogger(__name__)
CLO_FLAGS = {"BLOOM_ABOVE_CLO", "CLO_INACTIVE"}
UNAPPROVED_STATUSES = ("DRAFT", "AI_CHECKING", "PENDING", "NEEDS_REVISION")


def classification_flags(existing: list[str] | None, primary_clo: dict | None, bloom_level: int | None) -> list[str]:
    """Recompute CLO flags for a question; other flags (e.g. SOURCE_ARCHIVED) are kept."""
    flags = {flag for flag in existing or [] if flag not in CLO_FLAGS}
    if primary_clo:
        status = primary_clo.get("status") or ("HIEU_LUC" if primary_clo.get("is_active", True) else "NGUNG")
        if status != "HIEU_LUC":
            flags.add("CLO_INACTIVE")
        target = primary_clo.get("bloom_target")
        if target and bloom_level and int(bloom_level) > int(target):
            flags.add("BLOOM_ABOVE_CLO")
    return sorted(flags)


def flag_questions_for_clo(database, clo: dict, *, content_changed: bool) -> int:
    """Re-flag unapproved questions whose primary CLO changed; their AI result becomes STALE."""
    clo_id = str(clo["_id"])
    flagged_authors: dict[str, str] = {}
    changed = 0
    if settings.question_store == "postgres":
        from psycopg.types.json import Jsonb

        from core.postgres import postgres_connection

        with postgres_connection() as conn:
            rows = conn.execute(
                """SELECT q.id, q.question_code, q.flags, q.evaluation_status, q.created_by_user_id,
                          v.classification->'bloom'->>'level' AS bloom_level
                   FROM questions q JOIN question_versions v ON v.id = q.current_version_id
                   WHERE q.primary_clo_id=%s AND q.lifecycle_status='ACTIVE'
                     AND q.review_status = ANY(%s)
                   FOR UPDATE OF q""",
                (clo_id, list(UNAPPROVED_STATUSES)),
            ).fetchall()
            for row in rows:
                flags = classification_flags(row["flags"], clo, row["bloom_level"])
                evaluation_status = row["evaluation_status"]
                if content_changed and evaluation_status in {"PASSED", "FAILED"}:
                    evaluation_status = "STALE"
                if flags == sorted(row["flags"] or []) and evaluation_status == row["evaluation_status"]:
                    continue
                conn.execute(
                    """UPDATE questions SET flags=%s, evaluation_status=%s,
                           payload = payload || jsonb_build_object('flags', %s::jsonb,
                                                                   'evaluation_status', %s::text),
                           updated_at=now()
                       WHERE id=%s""",
                    (Jsonb(flags), evaluation_status, Jsonb(flags), evaluation_status, row["id"]),
                )
                changed += 1
                if set(flags) - set(row["flags"] or []) and row["created_by_user_id"]:
                    flagged_authors[row["created_by_user_id"]] = row["question_code"]
    else:
        query = {
            "primary_clo_id": ObjectId(clo_id), "lifecycle_status": "ACTIVE",
            "review_status": {"$in": list(UNAPPROVED_STATUSES)},
        }
        for question in database.questions.find(query):
            version = database.question_versions.find_one({"_id": question["current_version_id"]}) or {}
            bloom_level = ((version.get("classification") or {}).get("bloom") or {}).get("level")
            flags = classification_flags(question.get("flags"), clo, bloom_level)
            evaluation_status = question.get("evaluation_status")
            if content_changed and evaluation_status in {"PASSED", "FAILED"}:
                evaluation_status = "STALE"
            database.questions.update_one(
                {"_id": question["_id"]}, {"$set": {"flags": flags, "evaluation_status": evaluation_status}},
            )
            changed += 1
            if set(flags) - set(question.get("flags") or []) and question.get("created_by_user_id"):
                flagged_authors[str(question["created_by_user_id"])] = question.get("question_code")
    _notify_flagged(database, flagged_authors, clo)
    return changed


def _notify_flagged(database, authors: dict[str, str], clo: dict) -> None:
    if not authors:
        return
    from modules.notifications.service import NotificationService

    service = NotificationService(database)
    for author_id, question_code in authors.items():
        try:
            service.create(
                recipient_user_id=ObjectId(author_id), type="QUESTION_FLAGGED",
                title=f"{question_code or 'Câu hỏi'} cần xử lý do CLO {clo.get('clo_code')} thay đổi",
                body="CLO chính đã ngưng hoặc Bloom mục tiêu thấp hơn mức Bloom của câu; "
                     "hãy sửa câu trước khi gửi kiểm duyệt.",
                link="/quan-ly",
                entity={"type": "CLO", "id": str(clo["_id"])},
            )
        except Exception as exc:
            logger.warning("Failed to notify flagged question author: %s", exc)
