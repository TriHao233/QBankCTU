"""Bảng tổng kết ngân hàng câu hỏi (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 12).

Rows are read from the selected question store and aggregated in Python so the
same rules apply to MongoDB and PostgreSQL.  A teacher sees questions of the
subjects they belong to plus their own; Admin sees the whole system.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

from bson import ObjectId

from core.config import settings
from core.database import get_database
from core.dependencies import CurrentUser
from modules.catalog.membership import member_subject_ids
from modules.catalog.postgres_subject_repository import subject_records
from modules.questions.repository import object_id
from modules.questions.revision import has_pending_revision
from modules.users.store import users_by_ids

__all__ = [
    "QUESTION_STATUSES",
    "QuestionSummaryService",
    "build_summary",
    "get_question_summary_service",
]

QUESTION_STATUSES = ("DRAFT", "AI_CHECKING", "PENDING", "APPROVED", "NEEDS_REVISION", "REJECTED")
ORIGIN_GROUPS = {"AI": "AI", "IMPORT": "IMPORT"}
SELF_REVIEW_LABEL = "TU_DUYET"


def _key(value) -> str | None:
    return str(value) if value else None


def _status(row: dict) -> str:
    # A question with a pending revision is still APPROVED (mục 9.1).
    return "APPROVED" if has_pending_revision(row) else str(row.get("review_status") or "DRAFT")


def _origin(row: dict) -> str:
    return ORIGIN_GROUPS.get(str(row.get("origin") or "").upper(), "MANUAL")


def _month(value) -> str | None:
    return value.strftime("%Y-%m") if isinstance(value, datetime) else None


def build_summary(questions: list[dict], reviews: list[dict], subjects: list[dict], users: list[dict]) -> dict:
    """Aggregate question/review rows into the tables of mục 12.1."""
    subject_by_id = {_key(item.get("_id") or item.get("id")): item for item in subjects}
    user_by_id = {_key(item.get("_id")): item for item in users}
    clos: dict[str, dict] = {}
    for subject in subjects:
        for clo in subject.get("learning_outcomes") or []:
            clo_id = _key(clo.get("_id") or clo.get("id"))
            if clo_id:
                clos[clo_id] = {**clo, "subject_id": _key(subject.get("_id") or subject.get("id"))}

    by_clo: dict[str | None, Counter] = defaultdict(Counter)
    clo_bloom: dict[tuple[str | None, int], int] = defaultdict(int)
    by_type: dict[tuple[str | None, str], int] = defaultdict(int)
    by_origin: dict[str, Counter] = defaultdict(Counter)
    origin_ai_passed: Counter = Counter()
    by_creator: dict[str | None, Counter] = defaultdict(Counter)
    question_author: dict[str, str | None] = {}
    for row in questions:
        status = _status(row)
        clo_id = _key(row.get("primary_clo_id"))
        by_clo[clo_id][status] += 1
        if status == "APPROVED" and row.get("bloom_level"):
            clo_bloom[(clo_id, int(row["bloom_level"]))] += 1
        by_type[(_key(row.get("subject_id")), str(row.get("assessment_type") or "KHAC"))] += 1
        origin = _origin(row)
        by_origin[origin][status] += 1
        if row.get("evaluation_status") == "PASSED":
            origin_ai_passed[origin] += 1
        creator = _key(row.get("created_by_user_id"))
        by_creator[creator]["created"] += 1
        by_creator[creator][status] += 1
        if status != "DRAFT":
            by_creator[creator]["submitted"] += 1
        question_author[_key(row["_id"])] = creator

    first_decision: dict[str, dict] = {}
    activity: dict[tuple[str | None, str | None], Counter] = defaultdict(Counter)
    origin_overrides: dict[str, Counter] = defaultdict(Counter)
    origin_by_question = {_key(row["_id"]): _origin(row) for row in questions}
    for review in sorted(reviews, key=lambda item: item.get("reviewed_at") or datetime.min):
        question_id = _key(review.get("question_id"))
        first_decision.setdefault(question_id, review)
        self_review = review.get("review_label") == SELF_REVIEW_LABEL
        overridden = bool((review.get("override") or {}).get("applied"))
        cell = activity[(_key(review.get("reviewer_user_id")), _month(review.get("reviewed_at")))]
        cell["decisions"] += 1
        cell["self_reviews"] += int(self_review)
        cell["self_review_overrides"] += int(self_review and overridden)
        cell["no_ai_result"] += int(bool(review.get("ai_result_missing")))
        if review.get("decision") == "APPROVED":
            origin = origin_by_question.get(question_id, "MANUAL")
            origin_overrides[origin]["approvals"] += 1
            origin_overrides[origin]["overrides"] += int(overridden)
        if self_review and question_id in question_author:
            by_creator[question_author[question_id]]["self_reviews"] += 1
    for question_id, review in first_decision.items():
        if question_id in question_author:
            creator = question_author[question_id]
            by_creator[creator]["first_reviewed"] += 1
            by_creator[creator]["first_pass_approved"] += int(review.get("decision") == "APPROVED")

    def clo_label(clo_id: str | None) -> dict:
        clo = clos.get(clo_id or "") or {}
        return {
            "clo_id": clo_id,
            "clo_code": clo.get("clo_code") or ("Chưa gắn CLO" if not clo_id else clo_id),
            "subject_id": clo.get("subject_id"),
            "bloom_target": clo.get("bloom_target"),
        }

    def ratio(part: int, whole: int) -> float | None:
        return round(part / whole, 4) if whole else None

    subject_totals: Counter = Counter()
    for (subject_id, _type), count in by_type.items():
        subject_totals[subject_id] += count
    approved_by_subject: Counter = Counter()
    for clo_id, counts in by_clo.items():
        approved_by_subject[clo_label(clo_id)["subject_id"]] += counts["APPROVED"]

    clo_rows = []
    for clo_id, counts in by_clo.items():
        label = clo_label(clo_id)
        target = (clos.get(clo_id or "") or {}).get("target_weight")
        share = ratio(counts["APPROVED"], approved_by_subject[label["subject_id"]])
        clo_rows.append({
            **label,
            "statuses": {status: counts[status] for status in QUESTION_STATUSES},
            "total": sum(counts.values()),
            "target_weight": target,
            "approved_share": share,
            "target_progress": round(share / float(target), 4) if share is not None and target else None,
        })
    coverage_rows = []
    for clo_id, clo in clos.items():
        target = int(clo.get("bloom_target") or 6)
        for level in range(1, 7):
            coverage_rows.append({
                **clo_label(clo_id),
                "bloom_level": level,
                "approved": clo_bloom.get((clo_id, level), 0),
                "allowed": level <= target,
            })
    creator_rows = []
    for creator, counts in by_creator.items():
        user = user_by_id.get(creator or "") or {}
        profile = user.get("profile") or {}
        creator_rows.append({
            "user_id": creator,
            "display_name": user.get("display_name") or user.get("email") or creator,
            "department_unit_id": profile.get("department_unit_id") or None,
            "created": counts["created"],
            "submitted": counts["submitted"],
            "approved": counts["APPROVED"],
            "needs_revision": counts["NEEDS_REVISION"],
            "rejected": counts["REJECTED"],
            "first_pass_rate": ratio(counts["first_pass_approved"], counts["first_reviewed"]),
            "self_review_rate": ratio(counts["self_reviews"], counts["APPROVED"] + counts["REJECTED"]
                                      + counts["NEEDS_REVISION"]),
        })
    activity_rows = []
    for (reviewer, month), counts in activity.items():
        user = user_by_id.get(reviewer or "") or {}
        activity_rows.append({
            "reviewer_user_id": reviewer,
            "display_name": user.get("display_name") or user.get("email") or reviewer,
            "month": month,
            **{key: counts[key] for key in ("decisions", "self_reviews", "self_review_overrides", "no_ai_result")},
        })
    return {
        "total": len(questions),
        "by_clo": sorted(clo_rows, key=lambda item: (item["subject_id"] or "", item["clo_code"])),
        "clo_bloom": coverage_rows,
        "by_type": [
            {
                "subject_id": subject_id,
                "subject_code": (subject_by_id.get(subject_id or "") or {}).get("subject_code"),
                "assessment_type": assessment_type,
                "count": count,
                "share": ratio(count, subject_totals[subject_id]),
            }
            for (subject_id, assessment_type), count in sorted(by_type.items(), key=lambda item: str(item[0]))
        ],
        "by_creator": sorted(creator_rows, key=lambda item: -item["created"]),
        "by_origin": [
            {
                "origin": origin,
                "statuses": {status: counts[status] for status in QUESTION_STATUSES},
                "total": sum(counts.values()),
                "ai_passed_rate": ratio(origin_ai_passed[origin], sum(counts.values())),
                "override_rate": ratio(origin_overrides[origin]["overrides"], origin_overrides[origin]["approvals"]),
            }
            for origin, counts in sorted(by_origin.items())
        ],
        "review_activity": sorted(activity_rows, key=lambda item: (item["month"] or "", item["display_name"] or "")),
    }


class QuestionSummaryService:
    def __init__(self, database):
        self.db = database

    def _scope(self, current_user: CurrentUser, subject_id: str | None) -> tuple[list[str] | None, str | None]:
        """Subject ids visible to the user (None = all) and the creator whose own questions are added."""
        if current_user.role == "Admin":
            return ([subject_id] if subject_id else None), None
        member = {str(item) for item in member_subject_ids(self.db, current_user.id)}
        if subject_id and subject_id in member:
            return [subject_id], None
        if subject_id:
            # Outside their subjects a teacher only sees their own questions.
            return [], str(current_user.id)
        return sorted(member), str(current_user.id)

    def summary(
        self,
        current_user: CurrentUser,
        *,
        subject_id: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
    ) -> dict:
        if subject_id:
            subject_id = str(object_id(subject_id, "subject_id"))
        subject_ids, own_user_id = self._scope(current_user, subject_id)
        loader = _postgres_rows if settings.question_store == "postgres" else self._mongo_rows
        questions, reviews = loader(
            subject_ids=subject_ids, own_user_id=own_user_id, only_subject_id=subject_id,
            created_from=created_from, created_to=created_to,
        )
        subject_keys = {row["subject_id"] for row in questions if row.get("subject_id")}
        subjects = subject_records(self.db, ids=[ObjectId(str(item)) for item in subject_keys]) if subject_keys else []
        user_ids = {row["created_by_user_id"] for row in questions if row.get("created_by_user_id")}
        user_ids |= {row["reviewer_user_id"] for row in reviews if row.get("reviewer_user_id")}
        users = users_by_ids(self.db, [ObjectId(str(item)) for item in user_ids]) if user_ids else []
        return {
            **build_summary(questions, reviews, subjects, users),
            "scope": "SYSTEM" if current_user.role == "Admin" and not subject_id else "SUBJECTS",
        }

    def _mongo_rows(self, *, subject_ids, own_user_id, only_subject_id, created_from, created_to):
        match: dict[str, Any] = {"lifecycle_status": "ACTIVE"}
        scope: list[dict] = []
        if subject_ids is not None:
            scope.append({"subject_id": {"$in": [ObjectId(item) for item in subject_ids]}})
        if own_user_id:
            own = {"created_by_user_id": ObjectId(own_user_id)}
            if only_subject_id:
                own["subject_id"] = ObjectId(only_subject_id)
            scope.append(own)
        if subject_ids is not None or own_user_id:
            match["$or"] = scope or [{"_id": None}]
        if created_from or created_to:
            match["created_at"] = {
                **({"$gte": created_from} if created_from else {}),
                **({"$lte": created_to} if created_to else {}),
            }
        rows = list(self.db.questions.aggregate([
            {"$match": match},
            {"$lookup": {"from": "question_versions", "localField": "current_version_id",
                         "foreignField": "_id", "as": "version"}},
            {"$unwind": "$version"},
            {"$project": {
                "subject_id": 1, "primary_clo_id": 1, "review_status": 1, "approved_version_id": 1,
                "current_version_id": 1, "created_by_user_id": 1, "evaluation_status": 1,
                "origin": "$version.origin",
                "assessment_type": "$version.classification.assessment_type",
                "bloom_level": "$version.classification.bloom.level",
            }},
        ]))
        question_ids = [row["_id"] for row in rows]
        reviews = list(self.db.question_reviews.find(
            {"question_id": {"$in": question_ids}},
            {"question_id": 1, "reviewer_user_id": 1, "decision": 1, "review_label": 1,
             "override.applied": 1, "ai_result_missing": 1, "reviewed_at": 1},
        )) if question_ids else []
        return rows, reviews


def _postgres_rows(*, subject_ids, own_user_id, only_subject_id, created_from, created_to):
    from core.postgres import postgres_connection

    clauses, params = ["q.lifecycle_status='ACTIVE'"], []
    scope = []
    if subject_ids is not None:
        scope.append("q.subject_id = ANY(%s)")
        params.append(list(subject_ids))
    if own_user_id:
        own = "q.created_by_user_id=%s"
        params.append(own_user_id)
        if only_subject_id:
            own += " AND q.subject_id=%s"
            params.append(only_subject_id)
        scope.append(f"({own})")
    if subject_ids is not None or own_user_id:
        clauses.append("(" + " OR ".join(scope) + ")")
    if created_from:
        clauses.append("q.created_at >= %s")
        params.append(created_from)
    if created_to:
        clauses.append("q.created_at <= %s")
        params.append(created_to)
    with postgres_connection() as conn:
        rows = conn.execute(
            """SELECT q.id AS _id, q.subject_id, q.primary_clo_id, q.review_status,
                      q.approved_version_id, q.current_version_id, q.created_by_user_id,
                      q.evaluation_status, v.origin,
                      v.classification->>'assessment_type' AS assessment_type,
                      (v.classification->'bloom'->>'level')::integer AS bloom_level
               FROM questions q JOIN question_versions v ON v.id=q.current_version_id
               WHERE """ + " AND ".join(clauses),
            params,
        ).fetchall()
        question_ids = [row["_id"] for row in rows]
        reviews = conn.execute(
            """SELECT question_id, reviewer_user_id, decision, reviewed_at,
                      payload->>'review_label' AS review_label,
                      (payload->'override'->>'applied')::boolean AS override_applied,
                      (payload->>'ai_result_missing')::boolean AS ai_result_missing
               FROM question_reviews WHERE question_id = ANY(%s)""",
            (question_ids,),
        ).fetchall() if question_ids else []
    return [dict(row) for row in rows], [
        {**row, "override": {"applied": bool(row["override_applied"])}} for row in reviews
    ]


def get_question_summary_service() -> QuestionSummaryService:
    return QuestionSummaryService(get_database())
