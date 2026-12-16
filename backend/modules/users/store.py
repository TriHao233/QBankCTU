"""Read reviewer and admin identities from the selected user store."""

from bson import ObjectId

from core.config import settings
from core.dependencies import effective_permissions
from core.postgres import postgres_connection
from modules.users.postgres_repository import PostgresUserRepository, _user

REVIEW_PERMISSION = "questions.review_subject"


def find_user_record(database, user_id: ObjectId, *, active_only: bool = False):
    if settings.user_store == "postgres":
        record = PostgresUserRepository().find_by_id(user_id)
        return record if record and (not active_only or record["is_active"]) else None
    query = {"_id": user_id}
    if active_only:
        query["is_active"] = True
    return database.users.find_one(query)


def users_by_ids(database, user_ids: list[ObjectId], *, active_only: bool = False) -> list[dict]:
    if not user_ids:
        return []
    if settings.user_store == "postgres":
        query = "SELECT * FROM users WHERE id=ANY(%s)"
        if active_only:
            query += " AND is_active"
        with postgres_connection() as conn:
            rows = conn.execute(query, ([str(item) for item in user_ids],)).fetchall()
        return [_user(row) for row in rows]
    query = {"_id": {"$in": user_ids}}
    if active_only:
        query["is_active"] = True
    return list(database.users.find(query))


def _with_lead_subjects(database, users: list[dict]) -> list[dict]:
    """Attach ``review_subject_ids`` = subjects where the teacher is PHU_TRACH."""
    from modules.catalog.membership import SUBJECT_LEAD, member_subject_ids

    return [
        {**user, "review_subject_ids": member_subject_ids(database, user["_id"], role=SUBJECT_LEAD)}
        for user in users
    ]


def review_candidate_users(database, *, include_ids: list[ObjectId] | None = None) -> list[dict]:
    """Teachers who may review other members' questions (PHU_TRACH of at least one subject).

    ``include_ids`` keeps current assignees visible even if they lost the role,
    so callers can release their work.
    """
    include_ids = include_ids or []
    if settings.user_store == "postgres":
        where = """(is_active AND role='Teacher' AND EXISTS (
                     SELECT 1 FROM subject_members m
                     WHERE m.user_id=users.id AND m.member_role='PHU_TRACH'))"""
        params = []
        if include_ids:
            where = f"({where} OR id=ANY(%s))"
            params.append([str(item) for item in include_ids])
        with postgres_connection() as conn:
            rows = conn.execute("SELECT * FROM users WHERE " + where, params).fetchall()
        users = [_user(row) for row in rows]
    else:
        lead_ids = list(database.subjects.distinct(
            "members.user_id", {"members.member_role": "PHU_TRACH"},
        ))
        candidate = {"is_active": True, "role": "Teacher", "_id": {"$in": lead_ids}}
        query = {"$or": [candidate, {"_id": {"$in": include_ids}}]} if include_ids else candidate
        users = list(database.users.find(query))
    eligible = [
        user for user in users
        if user["_id"] in include_ids or REVIEW_PERMISSION in effective_permissions(user)
    ]
    return [
        user for user in _with_lead_subjects(database, eligible)
        if user["_id"] in include_ids or user["review_subject_ids"]
    ]


def active_admin_ids(database) -> list[ObjectId]:
    if settings.user_store == "postgres":
        with postgres_connection() as conn:
            rows = conn.execute("SELECT id FROM users WHERE role='Admin' AND is_active").fetchall()
        return [ObjectId(row["id"]) for row in rows]
    return [item["_id"] for item in database.users.find(
        {"role": "Admin", "is_active": True}, {"_id": 1},
    )]
