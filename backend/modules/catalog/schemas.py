import math
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class ChapterPayload(BaseModel):
    chapter_code: str = Field(..., min_length=1, max_length=40)
    chapter_name: str = Field(..., min_length=1, max_length=200)
    sequence_no: int = Field(1, ge=1)
    is_active: bool = True


CloType = Literal["KIEN_THUC", "KY_NANG", "TU_CHU_TRACH_NHIEM"]
CloStatus = Literal["DE_XUAT", "HIEU_LUC", "TU_CHOI", "NGUNG"]
SubjectStatus = Literal["DE_XUAT", "HOAT_DONG", "TU_CHOI", "NGUNG_HOAT_DONG"]


class PloMapping(BaseModel):
    program_id: str = Field(..., min_length=1, max_length=40)
    plo_code: str = Field(..., min_length=1, max_length=40)


class LearningOutcomePayload(BaseModel):
    clo_code: str = Field(..., min_length=1, max_length=40)
    description: str = Field(..., min_length=1, max_length=500)
    target_weight: float = Field(1.0, ge=0, le=1)
    is_active: bool = True
    clo_type: CloType = "KIEN_THUC"
    # Kiểm tra khi kích hoạt học phần: CLO Kiến thức/Kỹ năng phải có Bloom mục tiêu (mục 5.3, 5.5).
    bloom_target: int | None = Field(None, ge=1, le=6)
    syllabus_version: str | None = Field(None, min_length=1, max_length=40)
    chapter_ids: list[str] = Field(default_factory=list, max_length=100)
    plo_mappings: list[PloMapping] = Field(default_factory=list, max_length=100)


OrgUnitType = Literal["SCHOOL", "DEPARTMENT"]


def _normalize_code(value: str | None) -> str:
    return (value or "").strip().upper()


class OrgUnitPayload(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name: str = Field(..., min_length=1, max_length=200)
    unit_type: OrgUnitType
    parent_id: str | None = Field(None, max_length=40)
    is_active: bool = True

    @model_validator(mode="after")
    def normalize(self):
        self.code = _normalize_code(self.code)
        self.name = self.name.strip()
        self.parent_id = (self.parent_id or "").strip() or None
        if not self.code or not self.name:
            raise ValueError("Mã và tên đơn vị không được để trống")
        if (self.unit_type == "SCHOOL") != (self.parent_id is None):
            raise ValueError("Trường không có đơn vị cha; Khoa/Bộ môn phải thuộc một đơn vị cha")
        return self


class OrgUnitUpdatePayload(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    is_active: bool | None = None


class PloPayload(BaseModel):
    plo_code: str = Field(..., min_length=1, max_length=40)
    description: str = Field("", max_length=1000)

    @model_validator(mode="after")
    def normalize(self):
        self.plo_code = _normalize_code(self.plo_code)
        self.description = self.description.strip()
        if not self.plo_code:
            raise ValueError("Mã PLO không được để trống")
        return self


def _unique_plos(plos: list[PloPayload] | None) -> None:
    codes = [item.plo_code for item in plos or []]
    if len(codes) != len(set(codes)):
        raise ValueError("Mã PLO bị trùng trong chương trình đào tạo")


class ProgramPayload(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    name: str = Field(..., min_length=1, max_length=200)
    org_unit_id: str | None = Field(None, max_length=40)
    plos: list[PloPayload] = Field(default_factory=list, max_length=100)
    is_active: bool = True

    @model_validator(mode="after")
    def normalize(self):
        self.code = _normalize_code(self.code)
        self.name = self.name.strip()
        self.org_unit_id = (self.org_unit_id or "").strip() or None
        if not self.code or not self.name:
            raise ValueError("Mã và tên chương trình đào tạo không được để trống")
        _unique_plos(self.plos)
        return self


class ProgramUpdatePayload(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    org_unit_id: str | None = Field(None, max_length=40)
    plos: list[PloPayload] | None = Field(None, max_length=100)
    is_active: bool | None = None

    @model_validator(mode="after")
    def normalize(self):
        _unique_plos(self.plos)
        return self


class SubjectPayload(BaseModel):
    subject_code: str = Field(..., min_length=1, max_length=40)
    subject_name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    is_active: bool = True
    credits: int | None = Field(None, ge=1, le=20)
    # CTĐT có học phần này và đơn vị quản lý (mục 5.5, 5.6).
    program_ids: list[str] = Field(default_factory=list, max_length=20)
    managing_unit_id: str | None = Field(None, max_length=40)

    @model_validator(mode="after")
    def normalize_subject_fields(self):
        self.subject_code = self.subject_code.strip()
        self.subject_name = self.subject_name.strip()
        self.description = self.description.strip()
        if not self.subject_code:
            raise ValueError("Mã môn học không được để trống")
        if not self.subject_name:
            raise ValueError("Tên môn học không được để trống")
        return self


class SubjectUpdatePayload(BaseModel):
    subject_code: str | None = Field(None, min_length=1, max_length=40)
    subject_name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    is_active: bool | None = None
    credits: int | None = Field(None, ge=1, le=20)
    program_ids: list[str] | None = Field(None, max_length=20)
    managing_unit_id: str | None = Field(None, max_length=40)
    active_syllabus_version: str | None = Field(None, min_length=1, max_length=40)
    # Bắt buộc khi đổi mã học phần đang được dùng: bản lưu cũ của câu hỏi vẫn giữ mã cũ.
    confirm_code_change: bool = False


class SubjectStatusPayload(BaseModel):
    """Admin lifecycle transition (mục 5.8); reason is required for TU_CHOI/NGUNG_HOAT_DONG."""
    status: SubjectStatus
    reason: str = Field("", max_length=1000)

    @model_validator(mode="after")
    def require_reason(self):
        self.reason = self.reason.strip()
        if self.status in {"TU_CHOI", "NGUNG_HOAT_DONG"} and len(self.reason) < 5:
            raise ValueError("Cần ghi lý do khi từ chối hoặc ngưng hoạt động học phần")
        return self


class SubjectMemberPayload(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=40)
    member_role: Literal["PHU_TRACH", "THAM_GIA"]


class CloStatusPayload(BaseModel):
    status: CloStatus
    reason: str = Field("", max_length=1000)


class ChapterUpdatePayload(BaseModel):
    chapter_code: str | None = Field(None, min_length=1, max_length=40)
    chapter_name: str | None = Field(None, min_length=1, max_length=200)
    sequence_no: int | None = Field(None, ge=1)
    is_active: bool | None = None


class LearningOutcomeUpdatePayload(BaseModel):
    clo_code: str | None = Field(None, min_length=1, max_length=40)
    description: str | None = Field(None, min_length=1, max_length=500)
    target_weight: float | None = Field(None, ge=0, le=1)
    is_active: bool | None = None
    clo_type: CloType | None = None
    bloom_target: int | None = Field(None, ge=1, le=6)
    chapter_ids: list[str] | None = Field(None, max_length=100)
    plo_mappings: list[PloMapping] | None = Field(None, max_length=100)


class SubjectResponse(BaseModel):
    id: str
    subject_code: str
    subject_name: str
    description: str = ""
    chapters: list[dict[str, Any]] = Field(default_factory=list)
    learning_outcomes: list[dict[str, Any]] = Field(default_factory=list)
    is_active: bool
    status: str = "HOAT_DONG"
    status_reason: str | None = None
    credits: int | None = None
    active_syllabus_version: str = "default"
    program_ids: list[str] = Field(default_factory=list)
    managing_unit_id: str | None = None
    members: list[dict[str, Any]] = Field(default_factory=list)
    my_member_role: str | None = None
    usage_counts: dict[str, Any] = Field(default_factory=dict)
    owner_id: str | None = None
    owner_email: str = ""
    can_manage: bool = True


class SyllabusChapterDraft(BaseModel):
    chapter_code: str = Field(..., min_length=1, max_length=40)
    chapter_name: str = Field(..., min_length=1, max_length=200)
    sequence_no: int = Field(1, ge=1)
    clo_codes: list[str] = Field(default_factory=list, max_length=40)


class SyllabusCloDraft(BaseModel):
    clo_code: str = Field(..., min_length=1, max_length=40)
    description: str = Field(..., min_length=1, max_length=500)
    clo_type: CloType = "KIEN_THUC"
    bloom_target: int | None = Field(None, ge=1, le=6)
    target_weight: float = Field(1.0, ge=0, le=1)
    chapter_codes: list[str] = Field(default_factory=list, max_length=100)
    plo_codes: list[str] = Field(default_factory=list, max_length=40)


class SyllabusImportPreviewResponse(BaseModel):
    subject_id: str
    subject_code: str | None = None
    subject_name: str | None = None
    description: str = ""
    credits: int | None = None
    chapters: list[SyllabusChapterDraft] = Field(default_factory=list)
    clos: list[SyllabusCloDraft] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    source_filename: str = ""


class SyllabusImportApplyPayload(BaseModel):
    fill_subject_meta: bool = True
    description: str = Field("", max_length=2000)
    credits: int | None = Field(None, ge=1, le=20)
    chapters: list[SyllabusChapterDraft] = Field(default_factory=list, max_length=100)
    clos: list[SyllabusCloDraft] = Field(default_factory=list, max_length=100)


class SyllabusImportApplyResponse(BaseModel):
    subject: SubjectResponse
    created_chapters: list[str] = Field(default_factory=list)
    created_clos: list[str] = Field(default_factory=list)
    skipped_chapters: list[str] = Field(default_factory=list)
    skipped_clos: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AiModelPayload(BaseModel):
    model_code: str = Field(..., min_length=1, max_length=80)
    model_name: str = Field(..., min_length=1, max_length=160)
    display_name: str = Field("", max_length=160)
    description: str = Field("", max_length=300)
    runtime: str = Field("OLLAMA", min_length=1, max_length=80)
    kind: str = Field("CHAT", min_length=1, max_length=80)
    revision: str = "local"
    capabilities: list[str] = Field(default_factory=list)
    priority: int = Field(10, ge=0)
    is_local: bool = True
    is_active: bool = True
    config: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_runtime_config(self):
        self.model_code = self.model_code.strip().lower()
        self.model_name = self.model_name.strip()
        self.display_name = self.display_name.strip()
        self.description = self.description.strip()
        self.runtime = self.runtime.strip().upper()
        if self.runtime not in {"OLLAMA", "GEMINI"}:
            raise ValueError("Nền tảng model phải là Ollama hoặc Gemini")
        allowed_capabilities = {"QUESTION_GENERATION", "QUESTION_EVALUATION"}
        self.capabilities = list(dict.fromkeys(item.strip().upper() for item in self.capabilities if item.strip()))
        if not self.capabilities or any(item not in allowed_capabilities for item in self.capabilities):
            raise ValueError("Hãy chọn ít nhất một mục sử dụng model")
        numeric_rules = {
            "timeout_seconds": (1, 1800),
            "temperature": (0, 2),
            "num_predict": (1, 32768),
            "max_output_tokens": (1, 65536),
        }
        for key, (minimum, maximum) in numeric_rules.items():
            if key not in self.config:
                continue
            try:
                value = float(self.config[key])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Giá trị {key} không hợp lệ") from exc
            if not math.isfinite(value) or value < minimum or value > maximum:
                raise ValueError(f"Giá trị {key} phải từ {minimum} đến {maximum}")
        endpoint = str(self.config.get("endpoint") or "").strip()
        if endpoint and not endpoint.startswith(("http://", "https://")):
            raise ValueError("Địa chỉ Ollama phải bắt đầu bằng http:// hoặc https://")
        return self


class AiModelActivationPayload(BaseModel):
    model_code: str = Field(..., min_length=1, max_length=80)
    is_active: bool = True


class AiModelVersionActivationPayload(BaseModel):
    model_code: str = Field(..., min_length=1, max_length=80)
    version: int = Field(..., ge=1)


class AiModelHealthCheckPayload(BaseModel):
    model_code: str = Field(..., min_length=1, max_length=80)
    prompt: str = Field(
        'Return JSON only: {"ok": true}',
        min_length=1,
        max_length=1000,
    )
    timeout_seconds: float = Field(30, ge=1, le=120)


class PromptTemplatePayload(BaseModel):
    template_key: str = Field(..., min_length=1, max_length=120)
    kind: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    prompt_body: str = Field(..., min_length=1)
    create_new_version: bool = True
    is_active: bool = True


class PromptTemplateActivationPayload(BaseModel):
    template_key: str = Field(..., min_length=1, max_length=120)
    version: int = Field(..., ge=1)
    is_active: bool = True


class PromptTemplateTestPayload(BaseModel):
    template_key: str | None = Field(None, min_length=1, max_length=120)
    version: int | None = Field(None, ge=1)
    context: str = Field(
        "Stack uses LIFO, queue uses FIFO.",
        min_length=1,
        max_length=4000,
    )
    bloom_level: str = Field("2_hieu", min_length=1, max_length=80)
    question_type: str = Field("trac_nghiem", min_length=1, max_length=80)
    num_questions: int = Field(1, ge=1, le=10)
    instruction: str | None = Field(None, max_length=1000)


class EvaluationPolicyPayload(BaseModel):
    policy_name: str = Field(..., min_length=1, max_length=160)
    weights: dict[str, float]
    thresholds: dict[str, float]
    create_new_version: bool = True
    is_active: bool = True

    @model_validator(mode="after")
    def validate_thresholds(self):
        keys = ("yellow_min", "pass_min", "green_min")
        values = [self.thresholds.get(key) for key in keys]
        if any(value is None or not math.isfinite(value) or value < 0 or value > 1 for value in values):
            raise ValueError("Ba ngưỡng đánh giá phải là số từ 0 đến 1")
        if not (values[0] <= values[1] <= values[2]):
            raise ValueError("Ngưỡng phải theo thứ tự: Cần xem lại ≤ Điểm đạt ≤ Đạt tốt")
        return self


class EvaluationPolicyActivationPayload(BaseModel):
    policy_name: str = Field(..., min_length=1, max_length=160)
    version: int = Field(..., ge=1)
    is_active: bool = True
