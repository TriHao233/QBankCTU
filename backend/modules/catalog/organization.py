"""Organisational units (Trường, Khoa/Bộ môn) and training programmes (CTĐT) with their PLOs.

Units drive staff profiles and per-unit statistics (mục 4.3); programmes own the PLO list that
CLO ``plo_mappings`` reference (mục 5.1, 5.6). Both are managed by ``admin.catalog``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol

from bson import ObjectId
from psycopg import errors
from psycopg.types.json import Jsonb
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.audit import record_audit_event
from core.config import settings
from core.database import get_database
from core.postgres import postgres_connection
from modules.catalog.postgres_subject_repository import subject_records
from modules.catalog.schemas import OrgUnitPayload, OrgUnitUpdatePayload, ProgramPayload, ProgramUpdatePayload

__all__ = [
    "OrganizationConflictError",
    "OrganizationService",
    "find_org_unit",
    "find_program",
    "get_organization_service",
]

UNIT_FIELDS = ("code", "name", "unit_type", "parent_id", "is_active")
PROGRAM_FIELDS = ("code", "name", "org_unit_id", "plos", "is_active")
MAX_UNIT_DEPTH = 5


class OrganizationConflictError(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _public(record: dict | None) -> dict | None:
    if not record:
        return None
    item = {key: value for key, value in record.items() if key != "_id"}
    item["id"] = str(record.get("_id") or record.get("id"))
    return item


class OrganizationRepository(Protocol):
    def list(self, kind: str) -> list[dict]: ...

    def find(self, kind: str, record_id: str) -> dict | None: ...

    def insert(self, kind: str, record: dict) -> dict: ...

    def update(self, kind: str, record_id: str, fields: dict) -> dict | None: ...


class MongoOrganizationRepository:
    COLLECTIONS = {"unit": "org_units", "program": "programs"}

    def __init__(self, database):
        self.db = database

    def _collection(self, kind: str):
        return self.db[self.COLLECTIONS[kind]]

    @staticmethod
    def _key(record_id: str) -> ObjectId | str:
        return ObjectId(record_id) if ObjectId.is_valid(record_id) else record_id

    def list(self, kind: str) -> list[dict]:
        return [_public(item) for item in self._collection(kind).find().sort("code", 1)]

    def find(self, kind: str, record_id: str) -> dict | None:
        return _public(self._collection(kind).find_one({"_id": self._key(record_id)}))

    def insert(self, kind: str, record: dict) -> dict:
        document = {key: value for key, value in record.items() if key != "id"}
        document["_id"] = self._key(record["id"])
        try:
            self._collection(kind).insert_one(document)
        except DuplicateKeyError as exc:
            raise OrganizationConflictError("Mã đã tồn tại") from exc
        return _public(document)

    def update(self, kind: str, record_id: str, fields: dict) -> dict | None:
        return _public(self._collection(kind).find_one_and_update(
            {"_id": self._key(record_id)}, {"$set": fields}, return_document=ReturnDocument.AFTER,
        ))


class PostgresOrganizationRepository:
    TABLES = {"unit": "org_units", "program": "programs"}
    COLUMNS = {
        "unit": ("id", "code", "name", "unit_type", "parent_id", "is_active", "created_at", "updated_at"),
        "program": ("id", "code", "name", "org_unit_id", "plos", "is_active", "created_at", "updated_at"),
    }

    @staticmethod
    def _row(row: dict | None) -> dict | None:
        if not row:
            return None
        record = dict(row)
        if "plos" in record:
            record["plos"] = list(record["plos"] or [])
        return record

    @staticmethod
    def _value(column: str, value: Any) -> Any:
        return Jsonb(value) if column == "plos" else value

    def list(self, kind: str) -> list[dict]:
        with postgres_connection() as conn:
            rows = conn.execute(f"SELECT * FROM {self.TABLES[kind]} ORDER BY code, id").fetchall()
        return [self._row(row) for row in rows]

    def find(self, kind: str, record_id: str) -> dict | None:
        with postgres_connection() as conn:
            return self._row(conn.execute(
                f"SELECT * FROM {self.TABLES[kind]} WHERE id=%s", (record_id,)
            ).fetchone())

    def insert(self, kind: str, record: dict) -> dict:
        columns = self.COLUMNS[kind]
        try:
            with postgres_connection() as conn:
                row = conn.execute(
                    f"INSERT INTO {self.TABLES[kind]} ({', '.join(columns)}) "
                    f"VALUES ({', '.join(['%s'] * len(columns))}) RETURNING *",
                    [self._value(column, record.get(column)) for column in columns],
                ).fetchone()
        except errors.UniqueViolation as exc:
            raise OrganizationConflictError("Mã đã tồn tại") from exc
        return self._row(row)

    def update(self, kind: str, record_id: str, fields: dict) -> dict | None:
        columns = [column for column in fields if column in self.COLUMNS[kind] and column != "id"]
        if not columns:
            return self.find(kind, record_id)
        assignments = ", ".join(f"{column}=%s" for column in columns)
        with postgres_connection() as conn:
            row = conn.execute(
                f"UPDATE {self.TABLES[kind]} SET {assignments} WHERE id=%s RETURNING *",
                [*(self._value(column, fields[column]) for column in columns), record_id],
            ).fetchone()
        return self._row(row)


def organization_repository(database) -> OrganizationRepository:
    if settings.catalog_store == "postgres":
        return PostgresOrganizationRepository()
    return MongoOrganizationRepository(database)


def find_org_unit(database, unit_id: str) -> dict | None:
    return organization_repository(database).find("unit", unit_id) if unit_id else None


def find_program(database, program_id: str) -> dict | None:
    return organization_repository(database).find("program", program_id) if program_id else None


def _snapshot(record: dict | None, fields: tuple[str, ...]) -> dict:
    return {field: (record or {}).get(field) for field in fields}


class OrganizationService:
    def __init__(self, database, repository: OrganizationRepository | None = None):
        self.db = database
        self.repository = repository or organization_repository(database)

    def _audit(self, action: str, entity_type: str, record: dict, before: dict | None, actor: Any,
               fields: tuple[str, ...]) -> None:
        record_audit_event(
            action=action,
            entity_type=entity_type,
            entity_id=record["id"],
            actor_user_id=getattr(actor, "id", None),
            actor_role=getattr(actor, "role", None),
            before=_snapshot(before, fields) if before else {},
            after=_snapshot(record, fields),
            metadata={"label": record.get("code")},
        )

    def _ensure_code_available(self, kind: str, code: str) -> None:
        if any((item.get("code") or "").upper() == code for item in self.repository.list(kind)):
            raise OrganizationConflictError(f"Mã {code} đã tồn tại")

    def _required(self, kind: str, record_id: str) -> dict:
        record = self.repository.find(kind, record_id)
        if not record:
            raise LookupError("Không tìm thấy đơn vị" if kind == "unit" else "Không tìm thấy chương trình đào tạo")
        return record

    # --- Đơn vị -------------------------------------------------------------------------------

    def list_units(self, *, include_inactive: bool = True) -> list[dict]:
        units = self.repository.list("unit")
        return units if include_inactive else [item for item in units if item.get("is_active", True)]

    def create_unit(self, payload: OrgUnitPayload, actor: Any = None) -> dict:
        self._ensure_code_available("unit", payload.code)
        if payload.parent_id:
            parent = self._required("unit", payload.parent_id)
            if not parent.get("is_active", True):
                raise ValueError("Đơn vị cha đã ngưng hoạt động")
        now = _now()
        record = self.repository.insert("unit", {
            "id": str(ObjectId()), **payload.model_dump(), "created_at": now, "updated_at": now,
        })
        self._audit("catalog.org_unit_create", "org_unit", record, None, actor, UNIT_FIELDS)
        return record

    def update_unit(self, unit_id: str, payload: OrgUnitUpdatePayload, actor: Any = None) -> dict:
        before = self._required("unit", unit_id)
        fields = payload.model_dump(exclude_none=True)
        if "name" in fields:
            fields["name"] = fields["name"].strip()
        if not fields:
            return before
        fields["updated_at"] = _now()
        record = self.repository.update("unit", unit_id, fields)
        self._audit("catalog.org_unit_update", "org_unit", record, before, actor, UNIT_FIELDS)
        return record

    # --- Chương trình đào tạo -----------------------------------------------------------------

    def list_programs(self, *, include_inactive: bool = True) -> list[dict]:
        programs = self.repository.list("program")
        return programs if include_inactive else [item for item in programs if item.get("is_active", True)]

    def _ensure_unit(self, unit_id: str | None) -> None:
        if unit_id and not self.repository.find("unit", unit_id):
            raise ValueError("Đơn vị quản lý không tồn tại")

    def create_program(self, payload: ProgramPayload, actor: Any = None) -> dict:
        self._ensure_code_available("program", payload.code)
        self._ensure_unit(payload.org_unit_id)
        now = _now()
        record = self.repository.insert("program", {
            "id": str(ObjectId()),
            **payload.model_dump(),
            "created_at": now,
            "updated_at": now,
        })
        self._audit("catalog.program_create", "program", record, None, actor, PROGRAM_FIELDS)
        return record

    def _mapped_plo_codes(self, program_id: str) -> set[str]:
        codes: set[str] = set()
        for subject in subject_records(self.db):
            for clo in subject.get("learning_outcomes") or []:
                for mapping in clo.get("plo_mappings") or []:
                    if str(mapping.get("program_id")) == program_id:
                        codes.add(str(mapping.get("plo_code") or "").upper())
        return codes

    def update_program(self, program_id: str, payload: ProgramUpdatePayload, actor: Any = None) -> dict:
        before = self._required("program", program_id)
        fields = payload.model_dump(exclude_unset=True)
        fields = {key: value for key, value in fields.items() if value is not None or key == "org_unit_id"}
        if "name" in fields:
            fields["name"] = fields["name"].strip()
        if "org_unit_id" in fields:
            fields["org_unit_id"] = (fields["org_unit_id"] or "").strip() or None
            self._ensure_unit(fields["org_unit_id"])
        if "plos" in fields:
            kept = {item["plo_code"] for item in fields["plos"]}
            in_use = sorted(self._mapped_plo_codes(program_id) - kept)
            if in_use:
                raise OrganizationConflictError(
                    f"Không xóa được PLO đang được CLO ánh xạ: {', '.join(in_use)}"
                )
        if not fields:
            return before
        fields["updated_at"] = _now()
        record = self.repository.update("program", program_id, fields)
        self._audit("catalog.program_update", "program", record, before, actor, PROGRAM_FIELDS)
        return record


def get_organization_service() -> OrganizationService:
    return OrganizationService(get_database())
