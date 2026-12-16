from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class MoodleCourseMapping(BaseModel):
    """One subject ↔ Moodle course link (V2 mục 14.2); a subject may map to several courses."""

    subject_id: str = Field(..., pattern=r"^[0-9a-fA-F]{24}$")
    course_id: str = Field(..., min_length=1, max_length=120)
    course_name: str = Field("", max_length=200)
    category_id: str = Field("", max_length=120)

    @field_validator("subject_id", "course_id", "course_name", "category_id", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("subject_id")
    @classmethod
    def lower_subject_id(cls, value: str) -> str:
        return value.lower()


class MoodleTargetPayload(BaseModel):
    site_key: str = Field(..., min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._-]+$")
    site_name: str = Field(..., min_length=1, max_length=160)
    mode: Literal["MOCK", "REST_API"] = "MOCK"
    base_url: str = Field("", max_length=500)
    token_env_var: str = Field("", max_length=120)
    default_course_id: str = Field(..., min_length=1, max_length=120)
    default_category_id: str = Field(..., min_length=1, max_length=120)
    # Chỉ giảng viên xuất bản (tác giả hoặc phụ trách học phần); Admin chỉ cấu hình.
    allowed_roles: list[Literal["Teacher"]] = Field(
        default_factory=lambda: ["Teacher"],
        min_length=1,
    )
    is_active: bool = True
    course_mappings: list[MoodleCourseMapping] = Field(default_factory=list, max_length=500)

    @field_validator("course_mappings")
    @classmethod
    def unique_mappings(cls, value: list[MoodleCourseMapping]) -> list[MoodleCourseMapping]:
        seen = set()
        for mapping in value:
            key = (mapping.subject_id, mapping.course_id)
            if key in seen:
                raise ValueError(f"Khóa học {mapping.course_id} bị ánh xạ trùng cho cùng một học phần")
            seen.add(key)
        return value

    @field_validator("allowed_roles", mode="before")
    @classmethod
    def normalize_roles(cls, value):
        if not isinstance(value, list):
            return value
        roles = ["Teacher" if role == "Reviewer" else role for role in value if role != "Admin"]
        return list(dict.fromkeys(roles)) or ["Teacher"]

    @field_validator("site_key", "site_name", "base_url", "token_env_var", "default_course_id", "default_category_id")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("base_url")
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def validate_runtime_config(self):
        if self.mode == "REST_API":
            if not self.base_url:
                raise ValueError("REST_API target cần base_url")
            if not self.token_env_var:
                raise ValueError("REST_API target cần token_env_var")
        return self
