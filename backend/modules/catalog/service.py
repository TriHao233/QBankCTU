import asyncio
import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.bootstrap import SCHEMA_VERSION
from core.audit import write_audit_event
from core.config import settings
from core.database import get_database
from modules.catalog.schemas import (
    AiModelActivationPayload,
    AiModelVersionActivationPayload,
    AiModelHealthCheckPayload,
    AiModelPayload,
    ChapterPayload,
    ChapterUpdatePayload,
    EvaluationPolicyActivationPayload,
    EvaluationPolicyPayload,
    LearningOutcomePayload,
    LearningOutcomeUpdatePayload,
    PloMapping,
    PromptTemplateActivationPayload,
    PromptTemplatePayload,
    PromptTemplateTestPayload,
    SubjectPayload,
    SubjectUpdatePayload,
    SyllabusCloDraft,
    SyllabusChapterDraft,
    SyllabusImportApplyPayload,
)
from modules.catalog.syllabus_import import (
    SyllabusParseError,
    extract_pdf_text,
    parse_ctu_course_outline,
)
from modules.generation.llm.factory import get_llm_service
from modules.generation.llm.model_registry import (
    EVALUATION_CAPABILITY,
    GENERATION_CAPABILITY,
    available_model_options,
    resolve_model_snapshot,
)
from modules.generation.prompt_builder import PromptBuilder
from modules.questions.repository import json_safe, object_id
from modules.catalog.organization import find_org_unit, find_program
from modules.catalog.postgres_ai_repository import PostgresAiRepository
from modules.catalog.postgres_subject_repository import PostgresSubjectRepository, SubjectCodeConflict

logger = logging.getLogger(__name__)

SUBJECT_AUDIT_FIELDS = ("subject_code", "subject_name", "description", "is_active", "program_ids",
                        "managing_unit_id")
CHAPTER_AUDIT_FIELDS = ("chapter_code", "chapter_name", "sequence_no", "is_active")
CLO_AUDIT_FIELDS = ("clo_code", "description", "target_weight", "is_active")
MODEL_AUDIT_FIELDS = (
    "model_code", "model_name", "display_name", "description", "runtime", "kind",
    "revision", "capabilities", "priority", "is_local", "is_active",
)
PROMPT_AUDIT_FIELDS = ("template_key", "version", "kind", "name", "content_hash", "is_active")
POLICY_AUDIT_FIELDS = ("policy_name", "version", "weights", "thresholds", "is_active")


def _audit_snapshot(record: dict | None, fields: tuple[str, ...]) -> dict:
    if not record:
        return {}
    snapshot = {key: record.get(key) for key in fields}
    if fields == MODEL_AUDIT_FIELDS:
        # Model config can contain credentials. Record a fingerprint, never its values.
        if "config_hash" in record:
            snapshot["config_hash"] = record["config_hash"]
        else:
            config = json.dumps(record.get("config") or {}, sort_keys=True, default=str)
            snapshot["config_hash"] = hashlib.sha256(config.encode("utf-8")).hexdigest()
    return json_safe(snapshot)


def _child(record: dict, key: str, identifier: ObjectId) -> dict | None:
    return next((item for item in record.get(key) or [] if _subdoc_id(item) == identifier), None)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


FALLBACK_EVALUATION_POLICY = {
    "policy_name": "Default fallback",
    "version": 1,
    "weights": {
        "faithfulness": 0.35,
        "contextual_relevancy": 0.20,
        "answer_relevancy": 0.15,
        "bloom_alignment": 0.15,
        "clo_alignment": 0.15,
    },
    "thresholds": {"yellow_min": 0.50, "green_min": 0.75, "pass_min": 0.65},
    "is_active": True,
}


def _subdoc_id(item: dict) -> ObjectId | str | None:
    return item.get("_id") or item.get("id")


def _with_child_usage(item: dict, usage_counts: dict[str, dict]) -> dict:
    item_id = _subdoc_id(item)
    return {
        **item,
        "id": item_id,
        "usage_counts": usage_counts.get(str(item_id), {}),
    }


ADMIN_CATALOG_PERMISSION = "admin.catalog"
SUBJECT_PROPOSE_PERMISSION = "catalog.subjects.propose"
SUBJECT_STATUSES = ("DE_XUAT", "HOAT_DONG", "TU_CHOI", "NGUNG_HOAT_DONG")
# Chuyển trạng thái học phần hợp lệ (mục 5.8).
SUBJECT_TRANSITIONS = {
    "DE_XUAT": {"HOAT_DONG", "TU_CHOI"},
    "HOAT_DONG": {"NGUNG_HOAT_DONG"},
    "NGUNG_HOAT_DONG": {"HOAT_DONG"},
    "TU_CHOI": set(),
}
WEIGHT_TOLERANCE = 0.01


CatalogConflictError = SubjectCodeConflict


def _is_catalog_admin(viewer: Any) -> bool:
    # viewer=None means an internal/system caller, which bypasses ownership rules.
    if viewer is None:
        return True
    return ADMIN_CATALOG_PERMISSION in set(getattr(viewer, "permissions", ()) or ())


def subject_status(record: dict) -> str:
    return record.get("status") or ("HOAT_DONG" if record.get("is_active", True) else "NGUNG_HOAT_DONG")


def _can_manage_subject(record: dict, viewer: Any) -> bool:
    """Admin manages the catalog; a PHU_TRACH lead manages the chapters of an active subject."""
    if _is_catalog_admin(viewer):
        return True
    if getattr(viewer, "role", None) == "Admin":
        return False
    return record.get("_viewer_member_role") == "PHU_TRACH" and subject_status(record) == "HOAT_DONG"


def assessable_clos(subject: dict, syllabus_version: str | None = None) -> list[dict]:
    version = syllabus_version or subject.get("active_syllabus_version") or "default"
    return [
        item for item in subject.get("learning_outcomes") or []
        if (item.get("clo_type") or "KIEN_THUC") != "TU_CHU_TRACH_NHIEM"
        and (item.get("status") or ("HIEU_LUC" if item.get("is_active", True) else "NGUNG")) == "HIEU_LUC"
        and (item.get("syllabus_version") or "default") == version
    ]


def activation_problems(subject: dict, lead_count: int) -> list[str]:
    """Conditions for HOAT_DONG (mục 5.5)."""
    problems = []
    clos = assessable_clos(subject)
    if not clos:
        problems.append("cần ít nhất 1 CLO Kiến thức hoặc Kỹ năng đang hiệu lực")
    elif abs(sum(float(item.get("target_weight") or 0) for item in clos) - 1) > WEIGHT_TOLERANCE:
        problems.append("tổng trọng số các CLO Kiến thức/Kỹ năng đang hiệu lực phải bằng 1")
    missing_bloom = [item.get("clo_code") for item in clos if not item.get("bloom_target")]
    if missing_bloom:
        problems.append("CLO chưa khai báo Bloom mục tiêu: " + ", ".join(map(str, missing_bloom)))
    if lead_count < 1:
        problems.append("cần ít nhất 1 giảng viên phụ trách")
    return problems


def _subject_response(
    record: dict,
    usage_counts: dict[str, Any] | None = None,
    viewer: Any = None,
) -> dict:
    usage_counts = usage_counts or {}
    chapters = sorted(
        record.get("chapters") or [],
        key=lambda item: (item.get("sequence_no") or 0, item.get("chapter_code") or ""),
    )
    learning_outcomes = record.get("learning_outcomes") or []
    return json_safe(
        {
            "id": record["_id"],
            "subject_code": record["subject_code"],
            "subject_name": record["subject_name"],
            "description": record.get("description", ""),
            "chapters": [
                _with_child_usage(chapter, usage_counts.get("chapters", {}))
                for chapter in chapters
            ],
            "learning_outcomes": [
                _with_child_usage(outcome, usage_counts.get("learning_outcomes", {}))
                for outcome in learning_outcomes
            ],
            "is_active": record.get("is_active", True),
            "status": subject_status(record),
            "status_reason": record.get("status_reason"),
            "credits": record.get("credits"),
            "active_syllabus_version": record.get("active_syllabus_version") or "default",
            "program_ids": [str(item) for item in record.get("program_ids") or []],
            "managing_unit_id": record.get("managing_unit_id"),
            "members": record.get("_members") or [],
            "my_member_role": record.get("_viewer_member_role"),
            "usage_counts": usage_counts.get("subject", {}),
            "owner_id": record.get("owner_id"),
            "owner_email": record.get("owner_email", ""),
            "can_manage": _can_manage_subject(record, viewer),
        }
    )


class CatalogService:
    def __init__(self, database):
        self.db = database
        self.ai_repo = PostgresAiRepository() if settings.ai_config_store == "postgres" else None
        self.subject_repo = PostgresSubjectRepository() if settings.catalog_store == "postgres" else None

    def _audit(
        self, action: str, entity_type: str, record: dict, viewer: Any,
        fields: tuple[str, ...], *, before: dict | None = None,
        label: str = "", metadata: dict | None = None,
    ) -> None:
        previous = _audit_snapshot(before, fields)
        current = _audit_snapshot(record, fields)
        if previous == current:
            return
        try:
            write_audit_event(
                self.db,
                action=action,
                entity_type=entity_type,
                entity_id=record["_id"],
                actor_user_id=getattr(viewer, "id", None),
                actor_role=getattr(viewer, "role", None),
                before=previous,
                after=current,
                metadata={"label": label, **(metadata or {})},
            )
        except Exception as exc:
            logger.warning("Failed to write catalog audit event %s: %s", action, exc)

    def _audit_deactivated_versions(
        self, active: list[dict], selected_id: ObjectId, viewer: Any,
        *, entity_type: str, fields: tuple[str, ...], action: str, name_key: str,
    ) -> None:
        for old in active:
            if old["_id"] == selected_id:
                continue
            current = {**old, "is_active": False}
            self._audit(action, entity_type, current, viewer, fields, before=old,
                        label=f'{old[name_key]} v{old["version"]}')

    def _count(self, collection_name: str, query: dict) -> int:
        collection = getattr(self.db, collection_name, None)
        if collection is None:
            return 0
        return collection.count_documents(query)

    def _count_documents(self, subject_id, chapter_id=None) -> int:
        if settings.document_store == "postgres":
            from modules.documents.postgres_repository import PostgresDocumentRepository
            return PostgresDocumentRepository().count_using_subject(subject_id, chapter_id)
        if chapter_id is None:
            return self._count(
                "documents",
                {
                    "$or": [{"subject_ids": subject_id}, {"subject_id": subject_id}],
                    "archived_at": None,
                },
            )
        return self._count(
            "documents",
            {"subject_id": subject_id, "chapter_id": chapter_id, "archived_at": None},
        )

    def _subject_document_ids(self, subject_id) -> list:
        if settings.document_store == "postgres":
            from modules.documents.postgres_repository import PostgresDocumentRepository
            return PostgresDocumentRepository().ids_using_subject(subject_id)
        collection = getattr(self.db, "documents", None)
        if collection is None:
            return []
        return [
            item["_id"]
            for item in collection.find(
                {"$or": [{"subject_ids": subject_id}, {"subject_id": subject_id}]}, {"_id": 1},
            )
        ]

    def _cancel_queued_generation(self, subject: dict) -> None:
        from modules.generation.mongodb import cancel_queued_generation_jobs_for_documents

        try:
            cancel_queued_generation_jobs_for_documents(
                self._subject_document_ids(subject["_id"]),
                message=f"Đã hủy vì học phần {subject.get('subject_code', '')} ngưng hoạt động",
            )
        except Exception:
            logger.exception("Could not cancel queued generation jobs for subject %s", subject["_id"])

    def _count_questions_using(self, *, subject_id=None, chapter_id=None, clo_id=None) -> int:
        if settings.question_store == "postgres":
            from modules.questions.postgres_repository import PostgresQuestionRepository
            return PostgresQuestionRepository.count_current_using(
                subject_id=subject_id, chapter_id=chapter_id, clo_id=clo_id,
            )
        if subject_id is not None:
            return self._count_current_questions({"classification.subject.id": subject_id})
        if chapter_id is not None:
            return self._count_current_questions({"classification.chapter.id": chapter_id})
        return self._count_current_questions({"clos.id": clo_id})

    def _count_exams(self, *, subject_id=None, chapter_id=None) -> int:
        if settings.exam_store == "postgres":
            from modules.exams.postgres_repository import PostgresExamRepository
            return PostgresExamRepository.count(subject_id=subject_id, chapter_id=chapter_id)
        if subject_id is not None:
            return self._count("exams", {"subject_id": subject_id})
        return self._count("exams", {"matrix.chapter_id": chapter_id})

    def _count_current_questions(self, version_query: dict) -> int:
        versions = getattr(self.db, "question_versions", None)
        questions = getattr(self.db, "questions", None)
        if versions is None or questions is None:
            return 0
        version_ids = [
            item["_id"]
            for item in versions.find(version_query, {"_id": 1})
        ]
        if not version_ids:
            return 0
        return questions.count_documents(
            {
                "schema_version": SCHEMA_VERSION,
                "lifecycle_status": "ACTIVE",
                "current_version_id": {"$in": version_ids},
            }
        )

    def _usage_counts(self, subject: dict) -> dict[str, Any]:
        subject_id = subject["_id"]
        subject_counts = {
            "documents": self._count_documents(subject_id),
            "questions": self._count_questions_using(subject_id=subject_id),
            "exams": self._count_exams(subject_id=subject_id),
        }
        chapter_counts = {}
        for chapter in subject.get("chapters") or []:
            chapter_id = _subdoc_id(chapter)
            if not chapter_id:
                continue
            chapter_counts[str(chapter_id)] = {
                "documents": self._count_documents(subject_id, chapter_id),
                "questions": self._count_questions_using(chapter_id=chapter_id),
                "exams": self._count_exams(chapter_id=chapter_id),
            }
        outcome_counts = {}
        for outcome in subject.get("learning_outcomes") or []:
            outcome_id = _subdoc_id(outcome)
            if not outcome_id:
                continue
            outcome_counts[str(outcome_id)] = {
                "questions": self._count_questions_using(clo_id=outcome_id),
            }
        return {
            "subject": subject_counts,
            "chapters": chapter_counts,
            "learning_outcomes": outcome_counts,
        }

    def _subject_or_404(self, subject_id: str | ObjectId) -> dict:
        identifier = object_id(subject_id, "subject_id")
        subject = (self.subject_repo.find_by_id(identifier) if self.subject_repo else
                   self.db.subjects.find_one({"_id": identifier}))
        if not subject:
            raise LookupError("Không tìm thấy học phần")
        return subject

    def _decorate(self, record: dict, viewer: Any) -> dict:
        from modules.catalog.membership import subject_members

        members = subject_members(self.db, record["_id"])
        viewer_id = getattr(viewer, "id", None)
        record = {**record, "_members": [
            {"user_id": item["user_id"], "member_role": item["member_role"]} for item in members
        ]}
        record["_viewer_member_role"] = next(
            (item["member_role"] for item in members if viewer_id is not None and item["user_id"] == viewer_id),
            None,
        )
        return record

    def _response(self, record: dict, viewer: Any) -> dict:
        return _subject_response(self._decorate(record, viewer), self._usage_counts(record), viewer)

    def _ensure_can_manage(self, subject: dict, viewer: Any) -> None:
        if not _can_manage_subject(self._decorate(subject, viewer), viewer):
            raise PermissionError("Chỉ Admin hoặc giảng viên phụ trách học phần đang hoạt động được chỉnh sửa")

    @staticmethod
    def _ensure_catalog_admin(viewer: Any) -> None:
        if not _is_catalog_admin(viewer):
            raise PermissionError("Chỉ Admin quản lý danh mục được thực hiện thao tác này")

    def _lead_count(self, subject_id) -> int:
        from modules.catalog.membership import lead_user_ids

        return len(lead_user_ids(self.db, subject_id))

    def _save_subject_fields(self, subject: dict, fields: dict, viewer: Any, *, action: str) -> dict:
        previous = _audit_snapshot(subject, SUBJECT_AUDIT_FIELDS)
        if self.subject_repo:
            return self.subject_repo.update(subject["_id"], fields, viewer,
                                            deactivate=action == "catalog.subject_deactivate")
        record = self.db.subjects.find_one_and_update(
            {"_id": subject["_id"]},
            {"$set": {**fields, "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )
        self._audit(action, "subject", record, viewer, SUBJECT_AUDIT_FIELDS,
                    before=previous, label=record["subject_code"])
        return record

    def propose_subject(self, payload: SubjectPayload, viewer: Any) -> dict:
        """Teacher proposal (catalog.subjects.propose) -> DE_XUAT; Admin approves (mục 5.5)."""
        if getattr(viewer, "role", None) == "Admin":
            raise PermissionError("Admin tạo học phần chính thức thay vì đề xuất")
        record = self._new_subject_record(payload, viewer, status="DE_XUAT")
        record["proposed_by_user_id"] = getattr(viewer, "id", None)
        created = self._insert_subject(record, viewer)
        self._notify_admins(
            "SUBJECT_PROPOSED", f"Đề xuất học phần {created['subject_code']}",
            f"{getattr(viewer, 'email', '')} đề xuất học phần mới cần duyệt.", "/danh-muc", created, viewer,
        )
        return self._response(created, viewer)

    def set_subject_status(self, subject_id: str, status: str, reason: str, viewer: Any) -> dict:
        from modules.catalog.membership import SUBJECT_LEAD, set_member

        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        current = subject_status(subject)
        if status == current:
            return self._response(subject, viewer)
        if status not in SUBJECT_TRANSITIONS.get(current, set()):
            raise ValueError(f"Không chuyển được học phần từ {current} sang {status}")
        if status == "HOAT_DONG":
            proposer = subject.get("proposed_by_user_id")
            if current == "DE_XUAT" and proposer and self._lead_count(subject["_id"]) == 0:
                set_member(self.db, subject["_id"], proposer, SUBJECT_LEAD, viewer)
            problems = activation_problems(subject, self._lead_count(subject["_id"]))
            if problems:
                raise ValueError("Học phần chưa đủ điều kiện hoạt động: " + "; ".join(problems))
        record = self._save_subject_fields(
            subject,
            {"status": status, "is_active": status == "HOAT_DONG", "status_reason": reason or None},
            viewer,
            action="catalog.subject_deactivate" if status == "NGUNG_HOAT_DONG" else "catalog.subject_status",
        )
        if status == "NGUNG_HOAT_DONG":
            self._cancel_queued_generation(subject)
        proposer = subject.get("proposed_by_user_id")
        if current == "DE_XUAT" and proposer:
            approved = status == "HOAT_DONG"
            self._notify(
                proposer, "SUBJECT_PROPOSAL_DECIDED",
                f"Đề xuất học phần {subject['subject_code']} {'được duyệt' if approved else 'bị từ chối'}",
                reason or "", "/quan-ly-hoc-phan", subject, viewer,
            )
        return self._response(record, viewer)

    def list_members(self, subject_id: str, viewer: Any) -> list[dict]:
        from modules.catalog.membership import subject_members

        subject = self._subject_or_404(subject_id)
        if not _is_catalog_admin(viewer) and self._decorate(subject, viewer)["_viewer_member_role"] is None:
            raise PermissionError("Bạn không thuộc học phần này")
        return json_safe(subject_members(self.db, subject["_id"]))

    def set_member(self, subject_id: str, user_id: str, member_role: str, viewer: Any) -> list[dict]:
        from modules.catalog.membership import set_member

        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        user_oid = object_id(user_id, "user_id")
        members = set_member(self.db, subject["_id"], user_oid, member_role, viewer)
        label = "giảng viên phụ trách" if member_role == "PHU_TRACH" else "giảng viên tham gia"
        self._notify(user_oid, "SUBJECT_ASSIGNED",
                     f"Bạn được phân công làm {label} học phần {subject['subject_code']}",
                     subject.get("subject_name", ""), "/quan-ly-hoc-phan", subject, viewer)
        return json_safe(members)

    def remove_member(self, subject_id: str, user_id: str, viewer: Any) -> list[dict]:
        from modules.catalog.membership import remove_member

        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        user_oid = object_id(user_id, "user_id")
        members = remove_member(self.db, subject["_id"], user_oid, viewer)
        self._notify(user_oid, "SUBJECT_UNASSIGNED",
                     f"Bạn đã được gỡ khỏi học phần {subject['subject_code']}",
                     subject.get("subject_name", ""), "/quan-ly-hoc-phan", subject, viewer)
        return json_safe(members)

    def _notify(self, recipient, type_: str, title: str, body: str, link: str, subject: dict, viewer: Any) -> None:
        from modules.notifications.service import NotificationService

        try:
            NotificationService(self.db).create(
                recipient_user_id=recipient, actor_user_id=getattr(viewer, "id", None), type=type_,
                title=title, body=body, link=link,
                entity={"type": "SUBJECT", "id": str(subject["_id"])},
            )
        except Exception as exc:
            logger.warning("Failed to send %s notification: %s", type_, exc)

    def _notify_admins(self, type_: str, title: str, body: str, link: str, subject: dict, viewer: Any) -> None:
        from modules.users.store import active_admin_ids

        try:
            admin_ids = active_admin_ids(self.db)
        except Exception as exc:
            logger.warning("Failed to list admins for %s: %s", type_, exc)
            return
        for admin_id in admin_ids:
            self._notify(admin_id, type_, title, body, link, subject, viewer)

    def _find_subject_by_code(self, subject_code: str) -> dict | None:
        if self.subject_repo:
            return self.subject_repo.find_by_code(subject_code)
        normalized = subject_code.strip().lower()
        for subject in self.db.subjects.find():
            if str(subject.get("subject_code", "")).strip().lower() == normalized:
                return subject
        return None

    def _ensure_subject_code_available(
        self,
        subject_code: str,
        *,
        current_subject_id: ObjectId | None = None,
    ) -> str:
        normalized = subject_code.strip()
        duplicate = self._find_subject_by_code(normalized)
        if duplicate and duplicate.get("_id") != current_subject_id:
            raise CatalogConflictError("Mã môn học đã tồn tại")
        return normalized

    def _validated_program_ids(self, program_ids: list[str]) -> list[str]:
        normalized = list(dict.fromkeys(str(item).strip() for item in program_ids if str(item).strip()))
        for program_id in normalized:
            program = find_program(self.db, program_id)
            if not program or not program.get("is_active", True):
                raise ValueError("Chương trình đào tạo không tồn tại hoặc đã ngưng hoạt động")
        return normalized

    def _validated_unit_id(self, unit_id: str | None) -> str | None:
        unit_id = (unit_id or "").strip() or None
        if unit_id:
            unit = find_org_unit(self.db, unit_id)
            if not unit or not unit.get("is_active", True):
                raise ValueError("Đơn vị quản lý không tồn tại hoặc đã ngưng hoạt động")
        return unit_id

    def _validated_plo_mappings(self, subject: dict, mappings: list[dict]) -> list[dict]:
        """CLO chỉ ánh xạ PLO thuộc các CTĐT đã gắn với học phần (mục 5.1, 5.6)."""
        linked = {str(item) for item in subject.get("program_ids") or []}
        programs: dict[str, dict | None] = {}
        result: list[dict] = []
        for mapping in mappings:
            program_id = str(mapping.get("program_id") or "").strip()
            plo_code = str(mapping.get("plo_code") or "").strip().upper()
            if program_id not in linked:
                raise ValueError("CLO chỉ ánh xạ PLO của chương trình đào tạo đã gắn với học phần")
            if program_id not in programs:
                programs[program_id] = find_program(self.db, program_id)
            program = programs[program_id] or {}
            if plo_code not in {str(item.get("plo_code") or "").upper() for item in program.get("plos") or []}:
                raise ValueError(f"PLO {plo_code} không thuộc chương trình đào tạo {program.get('code', '')}")
            entry = {"program_id": program_id, "plo_code": plo_code}
            if entry not in result:
                result.append(entry)
        return result

    @staticmethod
    def _ensure_child_code_available(
        subject: dict,
        collection_key: str,
        code_key: str,
        code: str,
        *,
        current_child_id: ObjectId | None = None,
    ) -> str:
        normalized = code.strip()
        for item in subject.get(collection_key) or []:
            item_id = _subdoc_id(item)
            if current_child_id is not None and item_id == current_child_id:
                continue
            if str(item.get(code_key, "")).strip().lower() == normalized.lower():
                raise ValueError("Mã đã tồn tại trong học phần này")
        return normalized

    def list_subjects(self, viewer: Any = None) -> list[dict]:
        """Admin sees the whole catalog; a teacher sees the subjects they belong to or proposed."""
        from modules.catalog.membership import subject_memberships

        records = (self.subject_repo.list() if self.subject_repo else
                   self.db.subjects.find().sort("subject_code", 1))
        if viewer is not None and not _is_catalog_admin(viewer) and getattr(viewer, "role", None) != "Admin":
            memberships = subject_memberships(self.db, getattr(viewer, "id", None))
            records = [
                record for record in records
                if str(record["_id"]) in memberships
                or record.get("proposed_by_user_id") == getattr(viewer, "id", None)
            ]
        return [
            self._response(record, viewer)
            for record in records
        ]

    def _new_subject_record(self, payload: SubjectPayload, viewer: Any, *, status: str) -> dict:
        now = utc_now()
        return {
            "_id": ObjectId(),
            "schema_version": SCHEMA_VERSION,
            "subject_code": self._ensure_subject_code_available(payload.subject_code),
            "subject_name": payload.subject_name,
            "description": payload.description,
            "credits": payload.credits,
            "program_ids": self._validated_program_ids(payload.program_ids),
            "managing_unit_id": self._validated_unit_id(payload.managing_unit_id),
            "chapters": [],
            "learning_outcomes": [],
            "status": status,
            "is_active": status == "HOAT_DONG",
            "active_syllabus_version": "default",
            "created_at": now,
            "updated_at": now,
            "owner_id": getattr(viewer, "id", None),
            "owner_email": getattr(viewer, "email", "") or "",
        }

    def _insert_subject(self, record: dict, viewer: Any) -> dict:
        if self.subject_repo:
            return self.subject_repo.create(record, viewer)
        try:
            self.db.subjects.insert_one(record)
        except DuplicateKeyError as exc:
            raise CatalogConflictError("Mã môn học đã tồn tại") from exc
        self._audit("catalog.subject_create", "subject", record, viewer, SUBJECT_AUDIT_FIELDS,
                    label=record["subject_code"])
        return record

    def create_subject(self, payload: SubjectPayload, viewer: Any = None) -> dict:
        """Admin creates an official subject in DE_XUAT; it becomes HOAT_DONG once CLOs and a lead
        are declared and Admin activates it (mục 5.6)."""
        self._ensure_catalog_admin(viewer)
        record = self._new_subject_record(payload, viewer, status="DE_XUAT")
        return self._response(self._insert_subject(record, viewer), viewer)

    def deactivate_subject(self, subject_id: str, viewer: Any = None) -> dict:
        """Ngưng hoạt động (chỉ đọc); dữ liệu lịch sử giữ nguyên."""
        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        current = subject_status(subject)
        if current == "NGUNG_HOAT_DONG":
            return self._response(subject, viewer)
        if current != "HOAT_DONG":
            raise ValueError("Chỉ học phần đang hoạt động mới ngưng được; đề xuất cần duyệt hoặc từ chối")
        return self.set_subject_status(subject_id, "NGUNG_HOAT_DONG", "Admin ngưng hoạt động", viewer)

    def update_subject(
        self,
        subject_id: str,
        payload: SubjectUpdatePayload,
        viewer: Any = None,
    ) -> dict:
        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        previous = _audit_snapshot(subject, SUBJECT_AUDIT_FIELDS)
        fields = payload.model_dump(exclude_unset=True, exclude_none=True)
        confirm_code_change = fields.pop("confirm_code_change", False)
        requested_active = fields.pop("is_active", None)
        if requested_active is not None and requested_active != (subject_status(subject) == "HOAT_DONG"):
            target = "HOAT_DONG" if requested_active else "NGUNG_HOAT_DONG"
            subject = self._subject_or_404(
                self.set_subject_status(subject_id, target, "Admin cập nhật trạng thái", viewer)["id"]
            )
        if "subject_code" in fields:
            fields["subject_code"] = self._ensure_subject_code_available(
                fields["subject_code"],
                current_subject_id=subject["_id"],
            )
            if fields["subject_code"] == subject.get("subject_code"):
                fields.pop("subject_code")
            elif not confirm_code_change:
                usage = self._usage_counts(subject)["subject"]
                used = {key: value for key, value in usage.items() if value}
                if used:
                    labels = {"questions": "câu hỏi", "documents": "tài liệu", "exams": "đề thi"}
                    detail = ", ".join(f"{count} {labels.get(key, key)}" for key, count in used.items())
                    raise CatalogConflictError(
                        f"Học phần đang được dùng ({detail}). Các phiên bản câu hỏi đã lưu vẫn ghi mã cũ; "
                        "xác nhận nếu vẫn muốn đổi mã."
                    )
        if "program_ids" in fields:
            fields["program_ids"] = self._validated_program_ids(fields["program_ids"])
            removed = {str(item) for item in subject.get("program_ids") or []} - set(fields["program_ids"])
            if any(
                str(mapping.get("program_id")) in removed
                for clo in subject.get("learning_outcomes") or []
                for mapping in clo.get("plo_mappings") or []
            ):
                raise CatalogConflictError(
                    "Không gỡ được chương trình đào tạo đang có CLO ánh xạ PLO; hãy sửa ánh xạ CLO trước"
                )
        if "managing_unit_id" in fields:
            fields["managing_unit_id"] = self._validated_unit_id(fields["managing_unit_id"])
        if not fields:
            return self._response(subject, viewer)
        if self.subject_repo:
            record = self.subject_repo.update(subject["_id"], fields, viewer)
        else:
            fields["updated_at"] = utc_now()
            record = self.db.subjects.find_one_and_update(
                {"_id": subject["_id"]},
                {"$set": fields},
                return_document=ReturnDocument.AFTER,
            )
            self._audit("catalog.subject_update", "subject", record, viewer, SUBJECT_AUDIT_FIELDS,
                        before=previous, label=record["subject_code"])
        return self._response(record, viewer)

    def add_chapter(
        self,
        subject_id: str,
        payload: ChapterPayload,
        viewer: Any = None,
    ) -> dict:
        now = utc_now()
        subject = self._subject_or_404(subject_id)
        self._ensure_can_manage(subject, viewer)
        chapter_code = self._ensure_child_code_available(
            subject,
            "chapters",
            "chapter_code",
            payload.chapter_code,
        )
        chapter = {
            "_id": ObjectId(),
            "chapter_code": chapter_code,
            "chapter_name": payload.chapter_name,
            "sequence_no": payload.sequence_no,
            "is_active": payload.is_active,
            "created_at": now,
            "updated_at": now,
        }
        if self.subject_repo:
            record = self.subject_repo.save_child(subject["_id"], "chapter", chapter, viewer,
                                                  create=True)
        else:
            record = self.db.subjects.find_one_and_update(
                {"_id": subject["_id"]},
                {"$push": {"chapters": chapter}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
            )
            self._audit("catalog.chapter_create", "chapter", chapter, viewer, CHAPTER_AUDIT_FIELDS,
                        label=chapter["chapter_code"], metadata={"subject_id": str(subject["_id"])})
        return self._response(record, viewer)

    def update_chapter(
        self,
        subject_id: str,
        chapter_id: str,
        payload: ChapterUpdatePayload,
        viewer: Any = None,
    ) -> dict:
        subject = self._subject_or_404(subject_id)
        self._ensure_can_manage(subject, viewer)
        chapter_oid = object_id(chapter_id, "chapter_id")
        if not any(_subdoc_id(item) == chapter_oid for item in subject.get("chapters") or []):
            raise LookupError("Không tìm thấy chương")
        previous = _audit_snapshot(_child(subject, "chapters", chapter_oid), CHAPTER_AUDIT_FIELDS)
        fields = payload.model_dump(exclude_unset=True, exclude_none=True)
        if "chapter_code" in fields:
            fields["chapter_code"] = self._ensure_child_code_available(
                subject,
                "chapters",
                "chapter_code",
                fields["chapter_code"],
                current_child_id=chapter_oid,
            )
        if not fields:
            return self._response(subject, viewer)
        now = utc_now()
        if self.subject_repo:
            chapter = {"_id": chapter_oid, **fields, "updated_at": now}
            record = self.subject_repo.save_child(subject["_id"], "chapter", chapter, viewer,
                                                  create=False)
        else:
            update_fields = {
                f"chapters.$.{key}": value
                for key, value in fields.items()
            }
            update_fields["chapters.$.updated_at"] = now
            update_fields["updated_at"] = now
            record = self.db.subjects.find_one_and_update(
                {"_id": subject["_id"], "chapters._id": chapter_oid},
                {"$set": update_fields},
                return_document=ReturnDocument.AFTER,
            )
        if not record:
            raise LookupError("Không tìm thấy chương")
        updated_chapter = _child(record, "chapters", chapter_oid)
        if not self.subject_repo:
            self._audit("catalog.chapter_update", "chapter", updated_chapter, viewer, CHAPTER_AUDIT_FIELDS,
                        before=previous,
                        label=updated_chapter["chapter_code"], metadata={"subject_id": str(subject["_id"])})
        return self._response(record, viewer)

    def preview_syllabus_import(
        self,
        subject_id: str,
        file_bytes: bytes,
        *,
        filename: str = "",
        viewer: Any = None,
    ) -> dict:
        subject = self._subject_or_404(subject_id)
        self._ensure_can_manage(subject, viewer)
        try:
            text = extract_pdf_text(file_bytes)
            parsed = parse_ctu_course_outline(text, source_filename=filename)
        except SyllabusParseError as exc:
            raise ValueError(str(exc)) from exc

        warnings = list(parsed.get("warnings") or [])
        outline_code = (parsed.get("subject_code") or "").strip().upper()
        subject_code = str(subject.get("subject_code") or "").strip().upper()
        if outline_code and subject_code and outline_code != subject_code:
            warnings.append(
                f"Mã trong đề cương ({outline_code}) khác mã học phần đang chọn ({subject_code})."
            )

        return {
            "subject_id": str(subject["_id"]),
            "subject_code": parsed.get("subject_code"),
            "subject_name": parsed.get("subject_name"),
            "description": parsed.get("description") or "",
            "credits": parsed.get("credits"),
            "chapters": [SyllabusChapterDraft.model_validate(item).model_dump() for item in parsed.get("chapters") or []],
            "clos": [SyllabusCloDraft.model_validate(item).model_dump() for item in parsed.get("clos") or []],
            "warnings": warnings,
            "source_filename": filename or parsed.get("source_filename") or "",
        }

    def apply_syllabus_import(
        self,
        subject_id: str,
        payload: SyllabusImportApplyPayload,
        viewer: Any = None,
    ) -> dict:
        subject = self._subject_or_404(subject_id)
        self._ensure_can_manage(subject, viewer)
        if not payload.chapters and not payload.clos:
            raise ValueError("Không có chương hoặc CLO để áp dụng từ đề cương")

        warnings: list[str] = []
        created_chapters: list[str] = []
        skipped_chapters: list[str] = []
        created_clos: list[str] = []
        skipped_clos: list[str] = []

        if payload.fill_subject_meta:
            meta_fields: dict[str, Any] = {}
            description = (payload.description or "").strip()
            if description and not str(subject.get("description") or "").strip():
                meta_fields["description"] = description[:2000]
            if payload.credits and not subject.get("credits"):
                meta_fields["credits"] = payload.credits
            if meta_fields:
                if self.subject_repo:
                    subject = self.subject_repo.update(subject["_id"], meta_fields, viewer)
                    subject = self._subject_or_404(subject_id)
                else:
                    meta_fields["updated_at"] = utc_now()
                    subject = self.db.subjects.find_one_and_update(
                        {"_id": subject["_id"]},
                        {"$set": meta_fields},
                        return_document=ReturnDocument.AFTER,
                    ) or subject
                    self._audit(
                        "catalog.subject_update",
                        "subject",
                        subject,
                        viewer,
                        SUBJECT_AUDIT_FIELDS,
                        label=subject.get("subject_code"),
                        metadata={"source": "syllabus_import"},
                    )

        existing_chapter_codes = {
            str(item.get("chapter_code") or "").strip().upper()
            for item in subject.get("chapters") or []
        }
        for chapter in payload.chapters:
            code = chapter.chapter_code.strip().upper()
            if code in existing_chapter_codes:
                skipped_chapters.append(chapter.chapter_code)
                continue
            try:
                self.add_chapter(
                    subject_id,
                    ChapterPayload(
                        chapter_code=chapter.chapter_code,
                        chapter_name=chapter.chapter_name,
                        sequence_no=chapter.sequence_no,
                        is_active=True,
                    ),
                    viewer,
                )
            except ValueError as exc:
                warnings.append(f"Chương {chapter.chapter_code}: {exc}")
                skipped_chapters.append(chapter.chapter_code)
                continue
            created_chapters.append(chapter.chapter_code)
            existing_chapter_codes.add(code)

        subject = self._subject_or_404(subject_id)
        chapter_id_by_code = {
            str(item.get("chapter_code") or "").strip().upper(): str(_subdoc_id(item))
            for item in subject.get("chapters") or []
            if _subdoc_id(item) is not None
        }
        existing_clo_codes = {
            str(item.get("clo_code") or "").strip().upper()
            for item in subject.get("learning_outcomes") or []
        }
        program_plo_index = self._program_plo_index(subject)

        for clo in payload.clos:
            code = clo.clo_code.strip().upper()
            if code in existing_clo_codes:
                skipped_clos.append(clo.clo_code)
                continue
            chapter_ids = []
            for chapter_code in clo.chapter_codes:
                chapter_id = chapter_id_by_code.get(chapter_code.strip().upper())
                if chapter_id:
                    chapter_ids.append(chapter_id)
                else:
                    warnings.append(
                        f"CLO {clo.clo_code}: không tìm thấy chương {chapter_code} để gắn."
                    )
            plo_mappings = self._match_plo_mappings(clo.plo_codes, program_plo_index, warnings, clo.clo_code)
            try:
                self.add_learning_outcome(
                    subject_id,
                    LearningOutcomePayload(
                        clo_code=clo.clo_code,
                        description=clo.description,
                        target_weight=clo.target_weight,
                        is_active=True,
                        clo_type=clo.clo_type,
                        bloom_target=clo.bloom_target,
                        chapter_ids=chapter_ids,
                        plo_mappings=[PloMapping(**item) for item in plo_mappings],
                    ),
                    viewer,
                )
            except ValueError as exc:
                warnings.append(f"CLO {clo.clo_code}: {exc}")
                skipped_clos.append(clo.clo_code)
                continue
            created_clos.append(clo.clo_code)
            existing_clo_codes.add(code)

        subject = self._subject_or_404(subject_id)
        return {
            "subject": self._response(subject, viewer),
            "created_chapters": created_chapters,
            "created_clos": created_clos,
            "skipped_chapters": skipped_chapters,
            "skipped_clos": skipped_clos,
            "warnings": warnings,
        }

    def _program_plo_index(self, subject: dict) -> list[tuple[str, set[str]]]:
        index: list[tuple[str, set[str]]] = []
        for program_id in subject.get("program_ids") or []:
            program = find_program(self.db, str(program_id))
            if not program:
                continue
            codes = {
                str(item.get("plo_code") or "").strip().upper()
                for item in program.get("plos") or []
                if str(item.get("plo_code") or "").strip()
            }
            index.append((str(program_id), codes))
        return index

    @staticmethod
    def _match_plo_mappings(
        plo_codes: list[str],
        program_plo_index: list[tuple[str, set[str]]],
        warnings: list[str],
        clo_code: str,
    ) -> list[dict[str, str]]:
        mappings: list[dict[str, str]] = []
        for raw in plo_codes:
            wanted = str(raw or "").strip().upper()
            if not wanted:
                continue
            matched = False
            wanted_compact = wanted.replace(".", "")
            for program_id, codes in program_plo_index:
                for code in codes:
                    # Tolerate outline variants like 2.2.1.A vs 2.2.1A.
                    if code == wanted or code.replace(".", "") == wanted_compact:
                        entry = {"program_id": program_id, "plo_code": code}
                        if entry not in mappings:
                            mappings.append(entry)
                        matched = True
                        break
                if matched:
                    break
            if not matched and program_plo_index:
                warnings.append(
                    f"CLO {clo_code}: không khớp PLO {raw} với CTĐT đã gắn học phần."
                )
        return mappings

    def add_learning_outcome(
        self,
        subject_id: str,
        payload: LearningOutcomePayload,
        viewer: Any = None,
    ) -> dict:
        """Admin adds a CLO directly (HIEU_LUC); a subject lead proposes one (DE_XUAT, mục 5.7)."""
        now = utc_now()
        subject = self._subject_or_404(subject_id)
        is_admin = _is_catalog_admin(viewer)
        if not is_admin:
            self._ensure_can_manage(subject, viewer)
        clo_code = self._ensure_child_code_available(
            subject,
            "learning_outcomes",
            "clo_code",
            payload.clo_code,
        )
        outcome = {
            "_id": ObjectId(),
            "clo_code": clo_code,
            "description": payload.description,
            "target_weight": payload.target_weight,
            "is_active": payload.is_active and is_admin,
            "clo_type": payload.clo_type,
            "bloom_target": payload.bloom_target,
            "syllabus_version": payload.syllabus_version or subject.get("active_syllabus_version") or "default",
            "version": 1,
            "status": "HIEU_LUC" if is_admin else "DE_XUAT",
            "chapter_ids": [str(object_id(item, "chapter_id")) for item in payload.chapter_ids],
            "plo_mappings": self._validated_plo_mappings(
                subject, [item.model_dump() for item in payload.plo_mappings],
            ),
            "proposed_by_user_id": None if is_admin else getattr(viewer, "id", None),
            "created_at": now,
            "updated_at": now,
        }
        if not is_admin:
            self._notify_admins(
                "CLO_PROPOSED", f"Đề xuất CLO {clo_code} cho học phần {subject['subject_code']}",
                payload.description, "/danh-muc", subject, viewer,
            )
        if self.subject_repo:
            record = self.subject_repo.save_child(subject["_id"], "clo", outcome, viewer,
                                                  create=True)
        else:
            record = self.db.subjects.find_one_and_update(
                {"_id": subject["_id"]},
                {"$push": {"learning_outcomes": outcome}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
            )
            self._audit("catalog.clo_create", "clo", outcome, viewer, CLO_AUDIT_FIELDS,
                        label=outcome["clo_code"], metadata={"subject_id": str(subject["_id"])})
        return self._response(record, viewer)

    def update_learning_outcome(
        self,
        subject_id: str,
        clo_id: str,
        payload: LearningOutcomeUpdatePayload,
        viewer: Any = None,
    ) -> dict:
        """Admin edits a CLO; changing content/Bloom of a CLO in use creates a new CLO version (mục 5.7)."""
        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        clo_oid = object_id(clo_id, "clo_id")
        if not any(
            _subdoc_id(item) == clo_oid
            for item in subject.get("learning_outcomes") or []
        ):
            raise LookupError("Không tìm thấy CLO")
        current_clo = _child(subject, "learning_outcomes", clo_oid) or {}
        previous = _audit_snapshot(current_clo, CLO_AUDIT_FIELDS)
        fields = payload.model_dump(exclude_unset=True, exclude_none=True)
        if "chapter_ids" in fields:
            fields["chapter_ids"] = [str(object_id(item, "chapter_id")) for item in fields["chapter_ids"]]
        if "plo_mappings" in fields:
            fields["plo_mappings"] = self._validated_plo_mappings(subject, fields["plo_mappings"])
        if "is_active" in fields:
            fields["status"] = "HIEU_LUC" if fields["is_active"] else "NGUNG"
        content_changed = any(
            key in fields and fields[key] != current_clo.get(key)
            for key in ("description", "bloom_target", "clo_type")
        )
        if content_changed and self._count_questions_using(clo_id=clo_oid):
            fields["version"] = int(current_clo.get("version") or 1) + 1
        if "clo_code" in fields:
            fields["clo_code"] = self._ensure_child_code_available(
                subject,
                "learning_outcomes",
                "clo_code",
                fields["clo_code"],
                current_child_id=clo_oid,
            )
        if not fields:
            return self._response(subject, viewer)
        now = utc_now()
        if self.subject_repo:
            outcome = {"_id": clo_oid, **fields, "updated_at": now}
            record = self.subject_repo.save_child(subject["_id"], "clo", outcome, viewer,
                                                  create=False)
        else:
            update_fields = {
                f"learning_outcomes.$.{key}": value
                for key, value in fields.items()
            }
            update_fields["learning_outcomes.$.updated_at"] = now
            update_fields["updated_at"] = now
            record = self.db.subjects.find_one_and_update(
                {"_id": subject["_id"], "learning_outcomes._id": clo_oid},
                {"$set": update_fields},
                return_document=ReturnDocument.AFTER,
            )
        if not record:
            raise LookupError("Không tìm thấy CLO")
        updated_clo = _child(record, "learning_outcomes", clo_oid)
        if not self.subject_repo:
            self._audit("catalog.clo_update", "clo", updated_clo, viewer, CLO_AUDIT_FIELDS,
                        before=previous,
                        label=updated_clo["clo_code"], metadata={"subject_id": str(subject["_id"])})
        if content_changed or "status" in fields:
            from modules.questions.flags import flag_questions_for_clo

            try:
                flag_questions_for_clo(self.db, updated_clo, content_changed=content_changed)
            except Exception as exc:
                logger.warning("Failed to flag questions for CLO %s: %s", clo_oid, exc)
        return self._response(record, viewer)

    def set_clo_status(self, subject_id: str, clo_id: str, status: str, reason: str, viewer: Any) -> dict:
        """DE_XUAT -> HIEU_LUC | TU_CHOI; HIEU_LUC -> NGUNG (Admin)."""
        self._ensure_catalog_admin(viewer)
        subject = self._subject_or_404(subject_id)
        clo_oid = object_id(clo_id, "clo_id")
        clo = _child(subject, "learning_outcomes", clo_oid)
        if not clo:
            raise LookupError("Không tìm thấy CLO")
        current = clo.get("status") or ("HIEU_LUC" if clo.get("is_active", True) else "NGUNG")
        allowed = {"DE_XUAT": {"HIEU_LUC", "TU_CHOI"}, "HIEU_LUC": {"NGUNG"}, "NGUNG": {"HIEU_LUC"}}
        if status != current and status not in allowed.get(current, set()):
            raise ValueError(f"Không chuyển được CLO từ {current} sang {status}")
        return self.update_learning_outcome(
            subject_id, clo_id, LearningOutcomeUpdatePayload(is_active=status == "HIEU_LUC"), viewer,
        ) if status in {"HIEU_LUC", "NGUNG"} else self._reject_clo(subject, clo, reason, viewer)

    def _reject_clo(self, subject: dict, clo: dict, reason: str, viewer: Any) -> dict:
        now = utc_now()
        fields = {"status": "TU_CHOI", "is_active": False, "status_reason": reason or None}
        if self.subject_repo:
            record = self.subject_repo.save_child(subject["_id"], "clo", {"_id": clo["_id"], **fields,
                                                  "updated_at": now}, viewer, create=False)
        else:
            record = self.db.subjects.find_one_and_update(
                {"_id": subject["_id"], "learning_outcomes._id": clo["_id"]},
                {"$set": {**{f"learning_outcomes.$.{key}": value for key, value in fields.items()},
                          "updated_at": now}},
                return_document=ReturnDocument.AFTER,
            )
        return self._response(record, viewer)

    def list_ai_models(self) -> list[dict]:
        if self.ai_repo:
            return [json_safe({**item, "factory_status": self._model_factory_status(item["model_code"])})
                    for item in self.ai_repo.models()]
        return [
            json_safe({**item, "factory_status": self._model_factory_status(item["model_code"])})
            for item in self.db.ai_models.find().sort("priority", 1)
        ]

    def _model_factory_status(self, model_code: str) -> dict:
        try:
            snapshot = resolve_model_snapshot(
                model_code, database=None if self.ai_repo else self.db
            )
            provider = get_llm_service(model_code, model_snapshot=snapshot)
            runtime = {
                "provider_class": provider.__class__.__name__,
                "model_name": getattr(provider, "model_name", None),
                "url": getattr(provider, "url", None),
                "resolved": snapshot,
            }
            return {"supported": True, "runtime": runtime}
        except Exception as exc:
            return {"supported": False, "error": str(exc)}

    def _catalog_model(self, model_code: str) -> dict | None:
        if self.ai_repo:
            return self.ai_repo.model(model_code)
        return self.db.ai_models.find_one({"model_code": model_code})

    def available_ai_models(self, capability: str) -> dict:
        normalized = capability.strip().upper()
        if normalized not in {GENERATION_CAPABILITY, EVALUATION_CAPABILITY}:
            raise ValueError("Tác vụ model không hợp lệ")
        default_code = (
            settings.model_provider
            if normalized == GENERATION_CAPABILITY
            else settings.evaluation_model_provider
        )
        if self.ai_repo:
            return available_model_options(
                None, capability=normalized, default_code=default_code
            )
        return available_model_options(
            self.db,
            capability=normalized,
            default_code=default_code,
        )

    def runtime_config(self) -> dict:
        generation_code = settings.model_provider
        evaluation_code = settings.evaluation_model_provider
        active_prompt_count = (
            self.ai_repo.active_prompt_count() if self.ai_repo else
            self.db.prompt_templates.count_documents({"is_active": True})
        )
        active_policy = (
            self.ai_repo.policy(active_only=True) if self.ai_repo else
            self.db.evaluation_policies.find_one(
                {"is_active": True}, sort=[("version", -1)]
            )
        )
        warnings: list[str] = []
        if settings.prompt_source != "db" and active_prompt_count:
            warnings.append(
                "PROMPT_SOURCE đang là file nên các prompt active trong DB chưa tác động runtime."
            )
        if settings.prompt_source == "db" and not active_prompt_count:
            warnings.append("PROMPT_SOURCE=db nhưng chưa có prompt active trong DB; runtime sẽ fallback file.")
        generation_catalog_model = self._catalog_model(generation_code)
        evaluation_catalog_model = self._catalog_model(evaluation_code)
        if not generation_catalog_model:
            warnings.append(f"Model sinh câu hỏi '{generation_code}' chưa có trong catalog DB.")
        elif generation_catalog_model.get("is_active") is False:
            warnings.append(f"Model sinh câu hỏi '{generation_code}' đang inactive trong catalog DB.")
        if not evaluation_catalog_model:
            warnings.append(f"Model đánh giá '{evaluation_code}' chưa có trong catalog DB.")
        elif evaluation_catalog_model.get("is_active") is False:
            warnings.append(f"Model đánh giá '{evaluation_code}' đang inactive trong catalog DB.")

        return json_safe(
            {
                "app_env": settings.app_env,
                "prompt_source": settings.prompt_source,
                "prompts_dir": settings.prompts_dir,
                "generation_model_provider": generation_code,
                "evaluation_model_provider": evaluation_code,
                "ollama_generate_url": settings.ollama_generate_url,
                "ollama_timeout_seconds": settings.ollama_timeout_seconds,
                "ollama_num_predict": settings.ollama_num_predict,
                "ollama_temperature": settings.ollama_temperature,
                "qwen3_model_name": "qwen3:8b",
                "deepseek_model_name": settings.deepseek_model_name,
                "deepseek_timeout_seconds": settings.deepseek_timeout_seconds,
                "gemini_default_model": settings.gemini_model_name,
                "gemini_api_key_configured": bool(settings.gemini_api_key),
                "generation_factory": self._model_factory_status(generation_code),
                "evaluation_factory": self._model_factory_status(evaluation_code),
                "generation_catalog_model": generation_catalog_model,
                "evaluation_catalog_model": evaluation_catalog_model,
                "active_prompt_count": active_prompt_count,
                "active_evaluation_policy": active_policy or FALLBACK_EVALUATION_POLICY,
                "warnings": warnings,
                "supported_provider_patterns": [
                    "qwen3-8b",
                    "gemini",
                    "deepseek",
                    "deepseek-r1",
                    "ollama:<model-name>",
                    "gemini:<model-name>",
                ],
            }
        )

    def save_ai_model(self, payload: AiModelPayload, *, create: bool, viewer: Any = None) -> dict:
        if self.ai_repo:
            try:
                record = self.ai_repo.save_model(payload, create=create, actor_id=getattr(viewer, "id", None))
            except FileExistsError as exc:
                raise CatalogConflictError("Mã mô hình đã tồn tại") from exc
            return json_safe({**record, "factory_status": self._model_factory_status(record["model_code"])})
        now = utc_now()
        values = {"schema_version": SCHEMA_VERSION, **payload.model_dump(), "updated_at": now}
        query = {"model_code": payload.model_code}
        previous = _audit_snapshot(self.db.ai_models.find_one(query), MODEL_AUDIT_FIELDS)
        if create:
            try:
                result = self.db.ai_models.update_one(
                    query,
                    {"$setOnInsert": {"_id": ObjectId(), **values, "created_at": now}},
                    upsert=True,
                )
            except DuplicateKeyError as exc:
                raise CatalogConflictError("Mã mô hình đã tồn tại") from exc
            if result.upserted_id is None:
                raise CatalogConflictError("Mã mô hình đã tồn tại")
            record = self.db.ai_models.find_one({"_id": result.upserted_id})
        else:
            record = self.db.ai_models.find_one_and_update(
                query,
                {"$set": values},
                return_document=ReturnDocument.AFTER,
            )
            if not record:
                raise LookupError("Không tìm thấy mô hình")
        self._audit("catalog.ai_model_create" if create else "catalog.ai_model_update",
                    "ai_model", record, viewer, MODEL_AUDIT_FIELDS,
                    before=previous, label=record["model_code"])
        return json_safe({**record, "factory_status": self._model_factory_status(record["model_code"])})

    def set_ai_model_active(self, payload: AiModelActivationPayload, viewer: Any = None) -> dict:
        if self.ai_repo:
            record = self.ai_repo.activate_model(payload.model_code, payload.is_active,
                                                 actor_id=getattr(viewer, "id", None))
            return json_safe({**record, "factory_status": self._model_factory_status(record["model_code"])})
        now = utc_now()
        previous = _audit_snapshot(self.db.ai_models.find_one({"model_code": payload.model_code}), MODEL_AUDIT_FIELDS)
        record = self.db.ai_models.find_one_and_update(
            {"model_code": payload.model_code},
            {"$set": {"is_active": payload.is_active, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        if not record:
            raise LookupError("Không tìm thấy model")
        self._audit("catalog.ai_model_activate" if payload.is_active else "catalog.ai_model_deactivate",
                    "ai_model", record, viewer, MODEL_AUDIT_FIELDS,
                    before=previous, label=record["model_code"])
        return json_safe({**record, "factory_status": self._model_factory_status(record["model_code"])})

    def list_ai_model_versions(self, model_code: str) -> list[dict]:
        if not self.ai_repo:
            raise ValueError("Lịch sử phiên bản model chỉ có khi AI_CONFIG_STORE=postgres")
        return [json_safe(row) for row in self.ai_repo.model_versions(model_code)]

    def activate_ai_model_version(self, payload: AiModelVersionActivationPayload, *, actor_id=None) -> dict:
        if not self.ai_repo:
            raise ValueError("Rollback phiên bản model chỉ có khi AI_CONFIG_STORE=postgres")
        record = self.ai_repo.activate_model_version(
            payload.model_code, payload.version, actor_id=actor_id
        )
        return json_safe({**record, "factory_status": self._model_factory_status(record["model_code"])})

    async def check_ai_model_health(self, payload: AiModelHealthCheckPayload) -> dict:
        started = time.perf_counter()
        factory_status = self._model_factory_status(payload.model_code)
        if not factory_status["supported"]:
            snapshot = {
                "status": "UNSUPPORTED",
                "latency_ms": 0,
                "response_preview": "",
                "error": factory_status.get("error"),
                "checked_at": utc_now(),
            }
            if self.ai_repo and self._catalog_model(payload.model_code):
                self.ai_repo.update_health(payload.model_code, json_safe(snapshot))
            elif self._catalog_model(payload.model_code):
                self.db.ai_models.find_one_and_update(
                    {"model_code": payload.model_code},
                    {"$set": {"last_health_check": snapshot, "updated_at": snapshot["checked_at"]}},
                    return_document=ReturnDocument.AFTER,
                )
            return json_safe({
                "model_code": payload.model_code,
                "factory_status": factory_status,
                **snapshot,
            })
        try:
            snapshot = resolve_model_snapshot(
                payload.model_code, database=None if self.ai_repo else self.db
            )
            provider = get_llm_service(payload.model_code, model_snapshot=snapshot)
            response_text = await asyncio.wait_for(
                provider.generate_text(payload.prompt),
                timeout=payload.timeout_seconds,
            )
            status = "OK"
            error = None
        except asyncio.TimeoutError:
            response_text = ""
            status = "FAILED"
            error = f"Quá thời gian chờ {payload.timeout_seconds:g} giây"
        except Exception as exc:
            response_text = ""
            status = "FAILED"
            error = str(exc)
        latency_ms = round((time.perf_counter() - started) * 1000)
        snapshot = {
            "status": status,
            "latency_ms": latency_ms,
            "response_preview": response_text[:500],
            "error": error,
            "checked_at": utc_now(),
        }
        if self.ai_repo and self._catalog_model(payload.model_code):
            self.ai_repo.update_health(payload.model_code, json_safe(snapshot))
        elif self._catalog_model(payload.model_code):
            self.db.ai_models.find_one_and_update(
                {"model_code": payload.model_code},
                {"$set": {"last_health_check": snapshot, "updated_at": snapshot["checked_at"]}},
                return_document=ReturnDocument.AFTER,
            )
        return json_safe(
            {
                "model_code": payload.model_code,
                "factory_status": factory_status,
                **snapshot,
            }
        )

    def list_prompt_templates(self) -> list[dict]:
        if self.ai_repo:
            return [json_safe(item) for item in self.ai_repo.prompts()]
        cursor = self.db.prompt_templates.find().sort([("template_key", 1), ("version", -1)])
        return [json_safe(item) for item in cursor]

    def save_prompt_template(self, payload: PromptTemplatePayload, viewer: Any = None) -> dict:
        if self.ai_repo:
            return json_safe(self.ai_repo.save_prompt(payload, actor_id=getattr(viewer, "id", None)))
        now = utc_now()
        latest = self.db.prompt_templates.find_one(
            {"template_key": payload.template_key},
            sort=[("version", -1)],
        )
        version = int(latest.get("version", 0)) + 1 if latest and payload.create_new_version else int((latest or {}).get("version", 1))
        query = {"template_key": payload.template_key, "version": version}
        previous = _audit_snapshot(self.db.prompt_templates.find_one(query), PROMPT_AUDIT_FIELDS)
        old_active = [
            {"_id": item["_id"], **_audit_snapshot(item, PROMPT_AUDIT_FIELDS)}
            for item in self.db.prompt_templates.find({"template_key": payload.template_key, "is_active": True})
        ] if payload.is_active else []
        if payload.is_active:
            self.db.prompt_templates.update_many(
                {"template_key": payload.template_key},
                {"$set": {"is_active": False, "updated_at": now}},
            )
        body_hash = hashlib.sha256(payload.prompt_body.encode("utf-8")).hexdigest()
        record = self.db.prompt_templates.find_one_and_update(
            query,
            {
                "$set": {
                    "schema_version": SCHEMA_VERSION,
                    "template_key": payload.template_key,
                    "version": version,
                    "kind": payload.kind,
                    "name": payload.name,
                    "prompt_body": payload.prompt_body,
                    "content_hash": body_hash,
                    "is_active": payload.is_active,
                    "updated_at": now,
                },
                "$setOnInsert": {"_id": ObjectId(), "created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        self._audit_deactivated_versions(old_active, record["_id"], viewer,
                                         entity_type="prompt_template", fields=PROMPT_AUDIT_FIELDS,
                                         action="catalog.prompt_deactivate", name_key="template_key")
        self._audit("catalog.prompt_create" if not previous else "catalog.prompt_update",
                    "prompt_template", record, viewer, PROMPT_AUDIT_FIELDS,
                    before=previous, label=f'{record["template_key"]} v{record["version"]}')
        return json_safe(record)

    def activate_prompt_template(self, payload: PromptTemplateActivationPayload, viewer: Any = None) -> dict:
        if self.ai_repo:
            return json_safe(self.ai_repo.activate_prompt(
                payload.template_key, payload.version, payload.is_active,
                actor_id=getattr(viewer, "id", None),
            ))
        now = utc_now()
        query = {"template_key": payload.template_key, "version": payload.version}
        target = self.db.prompt_templates.find_one(query)
        if not target:
            raise LookupError("Không tìm thấy prompt version")
        previous = _audit_snapshot(target, PROMPT_AUDIT_FIELDS)
        old_active = [
            {"_id": item["_id"], **_audit_snapshot(item, PROMPT_AUDIT_FIELDS)}
            for item in self.db.prompt_templates.find({"template_key": payload.template_key, "is_active": True})
        ] if payload.is_active else []
        if payload.is_active:
            self.db.prompt_templates.update_many(
                {"template_key": payload.template_key},
                {"$set": {"is_active": False, "updated_at": now}},
            )
        record = self.db.prompt_templates.find_one_and_update(
            query,
            {"$set": {"is_active": payload.is_active, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        self._audit_deactivated_versions(old_active, record["_id"], viewer,
                                         entity_type="prompt_template", fields=PROMPT_AUDIT_FIELDS,
                                         action="catalog.prompt_deactivate", name_key="template_key")
        self._audit("catalog.prompt_activate" if payload.is_active else "catalog.prompt_deactivate",
                    "prompt_template", record, viewer, PROMPT_AUDIT_FIELDS,
                    before=previous, label=f'{record["template_key"]} v{record["version"]}')
        return json_safe(record)

    def test_prompt_template(self, payload: PromptTemplateTestPayload) -> dict:
        if bool(payload.template_key) != bool(payload.version):
            raise ValueError("Chọn cả mã prompt và phiên bản để chạy thử")
        selected = None
        if payload.template_key:
            selected = self.db.prompt_templates.find_one(
                {"template_key": payload.template_key, "version": payload.version}
            )
            if not selected:
                raise LookupError("Không tìm thấy phiên bản prompt")
        selected_key = selected["template_key"] if selected else None
        bloom_level = payload.bloom_level
        question_type = payload.question_type
        if selected_key and selected_key.startswith("bloom:"):
            bloom_level = selected_key.split(":", 1)[1]
        if selected_key and selected_key.startswith(("question_type:", "question_structure:")):
            question_type = selected_key.split(":", 1)[1]
        template_keys = [
            "system",
            "question_rule",
            f"bloom:{bloom_level}",
            "quy_dinh_do_kho",
            f"question_type:{question_type}",
            f"question_structure:{question_type}",
            "output_format",
        ]
        effective_sources = {}
        for key in template_keys:
            active_db = (
                self.ai_repo.prompt(key, active_only=True) if self.ai_repo else
                self.db.prompt_templates.find_one(
                    {"template_key": key, "is_active": True}, sort=[("version", -1)]
                )
            )
            effective_sources[key] = (
                "db"
                if settings.prompt_source == "db" and active_db
                else "file"
            )
        preview_mode = "assembled" if not selected_key or selected_key in template_keys else "template"
        try:
            rendered = (
                PromptBuilder().build(
                    context=payload.context,
                    bloom_level=bloom_level,
                    question_type=question_type,
                    num_questions=payload.num_questions,
                    instruction=payload.instruction,
                    template_overrides={selected_key: selected["prompt_body"]} if selected else None,
                )
                if preview_mode == "assembled" else selected["prompt_body"]
            )
        except Exception as exc:
            raise ValueError(f"Không build được prompt mẫu: {exc}") from exc
        warnings = []
        if settings.prompt_source != "db":
            warnings.append("Prompt DB chưa có hiệu lực vì PROMPT_SOURCE không phải db.")
        if selected:
            effective_sources[selected_key] = "selected"
        if preview_mode == "template":
            warnings.append("Mẫu này không nằm trong prompt sinh câu hỏi; đang xem nội dung phiên bản đã chọn.")
        return {
            "prompt_source": settings.prompt_source,
            "effective_sources": effective_sources,
            "rendered_prompt": rendered,
            "length": len(rendered),
            "warnings": warnings,
            "preview_mode": preview_mode,
            "template_key": selected_key,
            "version": selected.get("version") if selected else None,
        }

    def list_evaluation_policies(self) -> list[dict]:
        if self.ai_repo:
            return [json_safe(item) for item in self.ai_repo.policies()]
        cursor = self.db.evaluation_policies.find().sort([("policy_name", 1), ("version", -1)])
        return [json_safe(item) for item in cursor]

    def save_evaluation_policy(self, payload: EvaluationPolicyPayload, viewer: Any = None) -> dict:
        if self.ai_repo:
            return json_safe(self.ai_repo.save_policy(payload, actor_id=getattr(viewer, "id", None)))
        now = utc_now()
        latest = self.db.evaluation_policies.find_one(
            {"policy_name": payload.policy_name},
            sort=[("version", -1)],
        )
        version = int(latest.get("version", 0)) + 1 if latest and payload.create_new_version else int((latest or {}).get("version", 1))
        query = {"policy_name": payload.policy_name, "version": version}
        previous = _audit_snapshot(self.db.evaluation_policies.find_one(query), POLICY_AUDIT_FIELDS)
        old_active = [
            {"_id": item["_id"], **_audit_snapshot(item, POLICY_AUDIT_FIELDS)}
            for item in self.db.evaluation_policies.find({"policy_name": payload.policy_name, "is_active": True})
        ] if payload.is_active else []
        if payload.is_active:
            self.db.evaluation_policies.update_many(
                {"policy_name": payload.policy_name},
                {"$set": {"is_active": False}},
            )
        weights_hash = hashlib.sha256(str(sorted(payload.weights.items())).encode()).hexdigest()
        record = self.db.evaluation_policies.find_one_and_update(
            query,
            {
                "$set": {
                    "schema_version": SCHEMA_VERSION,
                    "policy_name": payload.policy_name,
                    "version": version,
                    "weights": payload.weights,
                    "weights_hash": weights_hash,
                    "thresholds": payload.thresholds,
                    "is_active": payload.is_active,
                    "updated_at": now,
                },
                "$setOnInsert": {"_id": ObjectId(), "created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        self._audit_deactivated_versions(old_active, record["_id"], viewer,
                                         entity_type="evaluation_policy", fields=POLICY_AUDIT_FIELDS,
                                         action="catalog.evaluation_policy_deactivate", name_key="policy_name")
        self._audit("catalog.evaluation_policy_create" if not previous else "catalog.evaluation_policy_update",
                    "evaluation_policy", record, viewer, POLICY_AUDIT_FIELDS,
                    before=previous, label=f'{record["policy_name"]} v{record["version"]}')
        return json_safe(record)

    def activate_evaluation_policy(self, payload: EvaluationPolicyActivationPayload, viewer: Any = None) -> dict:
        if self.ai_repo:
            return json_safe(self.ai_repo.activate_policy(
                payload.policy_name, payload.version, payload.is_active,
                actor_id=getattr(viewer, "id", None),
            ))
        now = utc_now()
        query = {"policy_name": payload.policy_name, "version": payload.version}
        target = self.db.evaluation_policies.find_one(query)
        if not target:
            raise LookupError("Không tìm thấy policy version")
        previous = _audit_snapshot(target, POLICY_AUDIT_FIELDS)
        old_active = [
            {"_id": item["_id"], **_audit_snapshot(item, POLICY_AUDIT_FIELDS)}
            for item in self.db.evaluation_policies.find({"policy_name": payload.policy_name, "is_active": True})
        ] if payload.is_active else []
        if payload.is_active:
            self.db.evaluation_policies.update_many(
                {"policy_name": payload.policy_name},
                {"$set": {"is_active": False, "updated_at": now}},
            )
        record = self.db.evaluation_policies.find_one_and_update(
            query,
            {"$set": {"is_active": payload.is_active, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        self._audit_deactivated_versions(old_active, record["_id"], viewer,
                                         entity_type="evaluation_policy", fields=POLICY_AUDIT_FIELDS,
                                         action="catalog.evaluation_policy_deactivate", name_key="policy_name")
        self._audit("catalog.evaluation_policy_activate" if payload.is_active else "catalog.evaluation_policy_deactivate",
                    "evaluation_policy", record, viewer, POLICY_AUDIT_FIELDS,
                    before=previous, label=f'{record["policy_name"]} v{record["version"]}')
        return json_safe(record)

    def overview(self, viewer: Any = None) -> dict[str, Any]:
        return {
            "subjects": self.list_subjects(viewer),
            "ai_models": self.list_ai_models(),
            "prompt_templates": self.list_prompt_templates(),
            "evaluation_policies": self.list_evaluation_policies(),
            "runtime_config": self.runtime_config(),
        }


def get_catalog_service() -> CatalogService:
    return CatalogService(get_database())
