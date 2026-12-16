"""Subject membership: which teachers lead (PHU_TRACH) or take part in (THAM_GIA) a subject.

Membership decides what a teacher can see and do inside a subject
(docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md, mục 2.2). PostgreSQL keeps it in
``subject_members``; the MongoDB fallback embeds it in ``subjects.members``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from core.audit import write_audit_event
from core.config import settings

SUBJECT_LEAD = "PHU_TRACH"
SUBJECT_PARTICIPANT = "THAM_GIA"
MEMBER_ROLES = (SUBJECT_LEAD, SUBJECT_PARTICIPANT)
ACTIVE_SUBJECT_STATUS = "HOAT_DONG"

__all__ = [
    "ACTIVE_SUBJECT_STATUS",
    "LastSubjectLeadError",
    "MEMBER_ROLES",
    "SUBJECT_LEAD",
    "SUBJECT_PARTICIPANT",
    "lead_user_ids",
    "member_role",
    "member_subject_ids",
    "remove_member",
    "set_member",
    "subject_members",
    "subject_memberships",
]


class LastSubjectLeadError(ValueError):
    """Removing or demoting the only PHU_TRACH of an active subject."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _oid(value) -> ObjectId:
    return value if isinstance(value, ObjectId) else ObjectId(str(value))


def _postgres() -> bool:
    return settings.catalog_store == "postgres"


def _member(row: dict) -> dict:
    return {
        "subject_id": _oid(row["subject_id"]),
        "user_id": _oid(row["user_id"]),
        "member_role": row["member_role"],
        "assigned_by_user_id": _oid(row["assigned_by_user_id"]) if row.get("assigned_by_user_id") else None,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def subject_members(database, subject_id) -> list[dict]:
    if _postgres():
        from core.postgres import postgres_connection

        with postgres_connection() as conn:
            rows = conn.execute(
                """SELECT * FROM subject_members WHERE subject_id=%s
                   ORDER BY member_role, created_at, user_id""",
                (str(subject_id),),
            ).fetchall()
        return [_member(row) for row in rows]
    subject = database.subjects.find_one({"_id": _oid(subject_id)}, {"members": 1}) or {}
    return [
        {**item, "subject_id": _oid(subject_id)}
        for item in subject.get("members") or []
    ]


def subject_memberships(database, user_id) -> dict[str, str]:
    """Map subject id (string) -> member role for one user."""
    if user_id is None:
        return {}
    if _postgres():
        from core.postgres import postgres_connection

        with postgres_connection() as conn:
            rows = conn.execute(
                "SELECT subject_id, member_role FROM subject_members WHERE user_id=%s",
                (str(user_id),),
            ).fetchall()
        return {row["subject_id"]: row["member_role"] for row in rows}
    memberships: dict[str, str] = {}
    for subject in database.subjects.find({"members.user_id": _oid(user_id)}, {"members": 1}):
        for item in subject.get("members") or []:
            if item.get("user_id") == _oid(user_id):
                memberships[str(subject["_id"])] = item.get("member_role")
    return memberships


def member_role(database, subject_id, user_id) -> str | None:
    if subject_id is None or user_id is None:
        return None
    return subject_memberships(database, user_id).get(str(subject_id))


def member_subject_ids(database, user_id, *, role: str | None = None) -> list[ObjectId]:
    return [
        _oid(subject_id)
        for subject_id, member in subject_memberships(database, user_id).items()
        if role is None or member == role
    ]


def lead_user_ids(database, subject_id) -> list[ObjectId]:
    if subject_id is None:
        return []
    return [
        item["user_id"] for item in subject_members(database, subject_id)
        if item["member_role"] == SUBJECT_LEAD
    ]


def _subject_is_active(subject: dict | None) -> bool:
    if not subject:
        return False
    status = subject.get("status")
    if status:
        return status == ACTIVE_SUBJECT_STATUS
    return bool(subject.get("is_active", True))


def _ensure_not_last_lead(members: list[dict], user_id: ObjectId, next_role: str | None,
                          subject: dict | None) -> None:
    if next_role == SUBJECT_LEAD or not _subject_is_active(subject):
        return
    leads = [item["user_id"] for item in members if item["member_role"] == SUBJECT_LEAD]
    if leads == [user_id]:
        raise LastSubjectLeadError(
            "Không thể gỡ hoặc hạ vai trò giảng viên phụ trách cuối cùng của học phần đang hoạt động; "
            "hãy phân công người thay trước"
        )


def _audit(database, action: str, subject_id, user_id, actor: Any, before: dict, after: dict) -> None:
    write_audit_event(
        database,
        action=action,
        entity_type="subject",
        entity_id=_oid(subject_id),
        actor_user_id=getattr(actor, "id", None),
        actor_role=getattr(actor, "role", None),
        before=before,
        after=after,
        metadata={"member_user_id": str(user_id)},
    )


def set_member(database, subject_id, user_id, role: str, actor: Any = None) -> list[dict]:
    """Add or change one member; returns the full member list."""
    if role not in MEMBER_ROLES:
        raise ValueError("Vai trò trong học phần phải là PHU_TRACH hoặc THAM_GIA")
    subject_oid, user_oid = _oid(subject_id), _oid(user_id)
    now = _now()
    if _postgres():
        from core.postgres import postgres_connection
        from core.postgres_audit import write_postgres_audit_event

        with postgres_connection() as conn:
            subject = conn.execute(
                "SELECT id, is_active, status FROM subjects WHERE id=%s FOR UPDATE",
                (str(subject_oid),),
            ).fetchone()
            if not subject:
                raise LookupError("Không tìm thấy học phần")
            user = conn.execute(
                "SELECT id, role, is_active FROM users WHERE id=%s", (str(user_oid),),
            ).fetchone()
            if not user or user["role"] != "Teacher" or not user["is_active"]:
                raise ValueError("Chỉ phân công được giảng viên đang hoạt động")
            members = [_member(row) for row in conn.execute(
                "SELECT * FROM subject_members WHERE subject_id=%s", (str(subject_oid),),
            ).fetchall()]
            previous = next((item for item in members if item["user_id"] == user_oid), None)
            _ensure_not_last_lead(members, user_oid, role, dict(subject))
            conn.execute(
                """INSERT INTO subject_members
                   (subject_id, user_id, member_role, assigned_by_user_id, created_at, updated_at)
                   VALUES (%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (subject_id, user_id) DO UPDATE
                   SET member_role=EXCLUDED.member_role,
                       assigned_by_user_id=EXCLUDED.assigned_by_user_id,
                       updated_at=EXCLUDED.updated_at""",
                (str(subject_oid), str(user_oid), role,
                 str(actor.id) if getattr(actor, "id", None) else None, now, now),
            )
            write_postgres_audit_event(
                conn, action="catalog.subject_member_set", entity_type="subject",
                entity_id=subject_oid, actor_user_id=getattr(actor, "id", None),
                actor_role=getattr(actor, "role", None),
                before={"member_role": previous["member_role"] if previous else None},
                after={"member_role": role},
                metadata={"member_user_id": str(user_oid)},
            )
        return subject_members(database, subject_oid)
    subject = database.subjects.find_one({"_id": subject_oid})
    if not subject:
        raise LookupError("Không tìm thấy học phần")
    user = database.users.find_one({"_id": user_oid})
    if not user or user.get("role") != "Teacher" or not user.get("is_active", True):
        raise ValueError("Chỉ phân công được giảng viên đang hoạt động")
    members = [{**item, "subject_id": subject_oid} for item in subject.get("members") or []]
    previous = next((item for item in members if item["user_id"] == user_oid), None)
    _ensure_not_last_lead(members, user_oid, role, subject)
    kept = [item for item in subject.get("members") or [] if item.get("user_id") != user_oid]
    kept.append({
        "user_id": user_oid,
        "member_role": role,
        "assigned_by_user_id": getattr(actor, "id", None),
        "created_at": (previous or {}).get("created_at") or now,
        "updated_at": now,
    })
    database.subjects.update_one({"_id": subject_oid}, {"$set": {"members": kept, "updated_at": now}})
    _audit(database, "catalog.subject_member_set", subject_oid, user_oid, actor,
           {"member_role": previous["member_role"] if previous else None}, {"member_role": role})
    return subject_members(database, subject_oid)


def remove_member(database, subject_id, user_id, actor: Any = None) -> list[dict]:
    subject_oid, user_oid = _oid(subject_id), _oid(user_id)
    if _postgres():
        from core.postgres import postgres_connection
        from core.postgres_audit import write_postgres_audit_event

        with postgres_connection() as conn:
            subject = conn.execute(
                "SELECT id, is_active, status FROM subjects WHERE id=%s FOR UPDATE", (str(subject_oid),),
            ).fetchone()
            if not subject:
                raise LookupError("Không tìm thấy học phần")
            members = [_member(row) for row in conn.execute(
                "SELECT * FROM subject_members WHERE subject_id=%s", (str(subject_oid),),
            ).fetchall()]
            previous = next((item for item in members if item["user_id"] == user_oid), None)
            if previous is None:
                raise LookupError("Giảng viên không thuộc học phần này")
            _ensure_not_last_lead(members, user_oid, None, dict(subject))
            conn.execute("DELETE FROM subject_members WHERE subject_id=%s AND user_id=%s",
                         (str(subject_oid), str(user_oid)))
            write_postgres_audit_event(
                conn, action="catalog.subject_member_remove", entity_type="subject",
                entity_id=subject_oid, actor_user_id=getattr(actor, "id", None),
                actor_role=getattr(actor, "role", None),
                before={"member_role": previous["member_role"]}, after={"member_role": None},
                metadata={"member_user_id": str(user_oid)},
            )
        return subject_members(database, subject_oid)
    subject = database.subjects.find_one({"_id": subject_oid})
    if not subject:
        raise LookupError("Không tìm thấy học phần")
    members = [{**item, "subject_id": subject_oid} for item in subject.get("members") or []]
    previous = next((item for item in members if item["user_id"] == user_oid), None)
    if previous is None:
        raise LookupError("Giảng viên không thuộc học phần này")
    _ensure_not_last_lead(members, user_oid, None, subject)
    kept = [item for item in subject.get("members") or [] if item.get("user_id") != user_oid]
    database.subjects.update_one({"_id": subject_oid}, {"$set": {"members": kept, "updated_at": _now()}})
    _audit(database, "catalog.subject_member_remove", subject_oid, user_oid, actor,
           {"member_role": previous["member_role"]}, {"member_role": None})
    return subject_members(database, subject_oid)
