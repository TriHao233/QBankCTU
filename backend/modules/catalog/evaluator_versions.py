"""Evaluator version registry (V2 mục 11.3): activation requires an accepted gold benchmark."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Literal

from bson import ObjectId
from pydantic import BaseModel, Field

from core.audit import record_audit_event
from core.bootstrap import SCHEMA_VERSION
from core.config import settings
from core.database import get_database, mongo_transaction
from modules.catalog.evaluator_benchmark import acceptance
from modules.questions.repository import json_safe

__all__ = [
    "EvaluatorActivationPayload",
    "EvaluatorBenchmarkPayload",
    "EvaluatorVersionConflict",
    "EvaluatorVersionPayload",
    "EvaluatorVersionService",
    "active_evaluator_version_code",
    "get_evaluator_version_service",
]

logger = logging.getLogger(__name__)


class EvaluatorVersionConflict(ValueError):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EvaluatorVersionPayload(BaseModel):
    code: str = Field(..., min_length=3, max_length=80, pattern=r"^[A-Za-z0-9._:-]+$")
    model_code: str = Field(..., min_length=1, max_length=120)
    model_parameters: dict[str, Any] = Field(default_factory=dict)
    prompt_version: str = Field(..., min_length=1, max_length=120)
    policy_versions: dict[Literal["A", "B"], int] = Field(default_factory=dict)
    change_reason: str = Field(..., min_length=10, max_length=2000)
    notes: str = Field("", max_length=4000)


class EvaluatorBenchmarkPayload(BaseModel):
    """Report produced by scripts/run_evaluator_benchmark.py."""

    dataset: dict[str, Any]
    metrics: dict[str, Any]
    baseline_version: str | None = Field(None, max_length=80)
    baseline_metrics: dict[str, Any] | None = None
    comparison: dict[str, Any] | None = None


class EvaluatorActivationPayload(BaseModel):
    approval_note: str = Field(..., min_length=10, max_length=2000)


def _row(row: dict | None) -> dict | None:
    if row is None:
        return None
    record = dict(row["payload"] or {})
    record.update({
        "_id": row["id"], "code": row["code"], "status": row["status"],
        "created_by_user_id": row["created_by_user_id"], "activated_at": row["activated_at"],
        "created_at": row["created_at"], "updated_at": row["updated_at"],
    })
    return record


class _MongoStore:
    def __init__(self, database):
        self.collection = database.evaluator_versions

    def list(self) -> list[dict]:
        return list(self.collection.find().sort("created_at", -1))

    def find(self, code: str) -> dict | None:
        return self.collection.find_one({"code": code})

    def active(self) -> dict | None:
        return self.collection.find_one({"status": "ACTIVE"})

    def insert(self, record: dict) -> dict:
        if self.find(record["code"]):
            raise EvaluatorVersionConflict("Mã phiên bản đánh giá đã tồn tại")
        self.collection.insert_one(record)
        return record

    def update(self, code: str, fields: dict) -> dict | None:
        self.collection.update_one({"code": code}, {"$set": fields})
        return self.find(code)

    def activate(self, code: str, fields: dict, now: datetime) -> dict | None:
        with mongo_transaction() as session:
            self.collection.update_many(
                {"status": "ACTIVE", "code": {"$ne": code}},
                {"$set": {"status": "RETIRED", "retired_at": now, "updated_at": now}},
                session=session,
            )
            self.collection.update_one({"code": code}, {"$set": fields}, session=session)
        return self.find(code)


class _PostgresStore:
    @staticmethod
    def _connection():
        from core.postgres import postgres_connection

        return postgres_connection()

    def list(self) -> list[dict]:
        with self._connection() as conn:
            rows = conn.execute("SELECT * FROM evaluator_versions ORDER BY created_at DESC").fetchall()
        return [_row(row) for row in rows]

    def find(self, code: str) -> dict | None:
        with self._connection() as conn:
            return _row(conn.execute("SELECT * FROM evaluator_versions WHERE code=%s", (code,)).fetchone())

    def active(self) -> dict | None:
        with self._connection() as conn:
            return _row(conn.execute("SELECT * FROM evaluator_versions WHERE status='ACTIVE'").fetchone())

    @staticmethod
    def _payload(record: dict) -> dict:
        from psycopg.types.json import Jsonb

        columns = {"_id", "code", "status", "created_by_user_id", "activated_at", "created_at", "updated_at"}
        body = json_safe({key: value for key, value in record.items() if key not in columns})
        return Jsonb(json.loads(json.dumps(
            body, default=lambda value: value.isoformat() if isinstance(value, datetime) else str(value),
        )))

    def insert(self, record: dict) -> dict:
        with self._connection() as conn:
            row = conn.execute(
                """INSERT INTO evaluator_versions
                   (id, code, status, payload, created_by_user_id, activated_at, created_at, updated_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (code) DO NOTHING RETURNING *""",
                (str(record["_id"]), record["code"], record["status"], self._payload(record),
                 str(record["created_by_user_id"]) if record.get("created_by_user_id") else None,
                 None, record["created_at"], record["updated_at"]),
            ).fetchone()
        if row is None:
            raise EvaluatorVersionConflict("Mã phiên bản đánh giá đã tồn tại")
        return _row(row)

    def update(self, code: str, fields: dict) -> dict | None:
        current = self.find(code)
        if current is None:
            return None
        merged = {**current, **fields}
        with self._connection() as conn:
            row = conn.execute(
                """UPDATE evaluator_versions SET status=%s, payload=%s, activated_at=%s, updated_at=%s
                   WHERE code=%s RETURNING *""",
                (merged["status"], self._payload(merged), merged.get("activated_at"), merged["updated_at"], code),
            ).fetchone()
        return _row(row)

    def activate(self, code: str, fields: dict, now: datetime) -> dict | None:
        current = self.find(code)
        if current is None:
            return None
        merged = {**current, **fields}
        with self._connection() as conn:
            conn.execute(
                """UPDATE evaluator_versions
                   SET status='RETIRED', updated_at=%s, payload=payload || jsonb_build_object('retired_at', %s::text)
                   WHERE status='ACTIVE' AND code<>%s""",
                (now, now.isoformat(), code),
            )
            row = conn.execute(
                """UPDATE evaluator_versions SET status='ACTIVE', payload=%s, activated_at=%s, updated_at=%s
                   WHERE code=%s RETURNING *""",
                (self._payload(merged), now, now, code),
            ).fetchone()
        return _row(row)


def _store(database):
    return _PostgresStore() if settings.ai_config_store == "postgres" else _MongoStore(database)


def active_evaluator_version_code(database) -> str | None:
    """Code stamped on new evaluations; None while no version has been activated."""
    try:
        active = _store(database).active()
    except Exception as exc:
        logger.warning("Could not read the active evaluator version: %s", exc)
        return None
    code = active.get("code") if isinstance(active, dict) else None
    return code if isinstance(code, str) else None


class EvaluatorVersionService:
    def __init__(self, database, store=None):
        self.store = store or _store(database)

    def list(self) -> list[dict]:
        return [json_safe(item) for item in self.store.list()]

    def create(self, payload: EvaluatorVersionPayload, viewer) -> dict:
        now = utc_now()
        record = {
            "_id": ObjectId(),
            "schema_version": SCHEMA_VERSION,
            **payload.model_dump(),
            "status": "DRAFT",
            "benchmark": None,
            "approval": None,
            "created_by_user_id": viewer.id,
            "created_at": now,
            "updated_at": now,
        }
        saved = self.store.insert(record)
        self._audit("catalog.evaluator_version_create", saved, viewer)
        return json_safe(saved)

    def attach_benchmark(self, code: str, payload: EvaluatorBenchmarkPayload, viewer) -> dict:
        record = self._find(code)
        if record["status"] != "DRAFT":
            raise ValueError("Chỉ phiên bản nháp mới được gắn kết quả benchmark")
        active = self.store.active()
        if active and payload.baseline_version != active["code"]:
            raise ValueError("Báo cáo phải so sánh với phiên bản đang dùng: " + active["code"])
        if active and (payload.comparison is None or payload.baseline_metrics is None):
            raise ValueError("Báo cáo cần kết quả so sánh với phiên bản đang dùng")
        verdict = acceptance(
            payload.metrics,
            dataset_ready=bool(payload.dataset.get("ready")),
            comparison=payload.comparison,
            baseline_metrics=payload.baseline_metrics if active else None,
        )
        benchmark = {**payload.model_dump(), **verdict, "attached_at": utc_now(), "attached_by_user_id": viewer.id}
        saved = self.store.update(code, {"benchmark": benchmark, "updated_at": utc_now()})
        self._audit("catalog.evaluator_version_benchmark", saved, viewer, metadata={"accepted": verdict["accepted"]})
        return json_safe(saved)

    def activate(self, code: str, payload: EvaluatorActivationPayload, viewer) -> dict:
        record = self._find(code)
        if record["status"] != "DRAFT":
            raise ValueError("Chỉ phiên bản nháp mới được kích hoạt")
        benchmark = record.get("benchmark") or {}
        if not benchmark.get("accepted"):
            raise ValueError("Phiên bản chưa đạt tiêu chí chấp nhận trên tập dữ liệu vàng")
        active = self.store.active()
        if active and benchmark.get("baseline_version") != active["code"]:
            raise ValueError("Benchmark đã cũ: phiên bản đang dùng đã thay đổi, cần chạy lại so sánh")
        now = utc_now()
        saved = self.store.activate(code, {
            "status": "ACTIVE",
            "activated_at": now,
            "updated_at": now,
            "approval": {"approved_by_user_id": viewer.id, "note": payload.approval_note, "approved_at": now,
                         "previous_version": active["code"] if active else None},
        }, now)
        self._audit("catalog.evaluator_version_activate", saved, viewer,
                    metadata={"previous_version": active["code"] if active else None})
        return json_safe(saved)

    def _find(self, code: str) -> dict:
        record = self.store.find(code)
        if record is None:
            raise LookupError("Không tìm thấy phiên bản đánh giá")
        return record

    @staticmethod
    def _audit(action: str, record: dict | None, viewer, metadata: dict | None = None) -> None:
        if not record:
            return
        record_audit_event(
            action=action, entity_type="evaluator_version", entity_id=record["_id"],
            actor_user_id=viewer.id, actor_role=getattr(viewer, "role", None),
            after={"code": record["code"], "status": record["status"]}, metadata=metadata or {},
        )


def get_evaluator_version_service() -> EvaluatorVersionService:
    return EvaluatorVersionService(get_database())
