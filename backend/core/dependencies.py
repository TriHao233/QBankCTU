import logging
from dataclasses import dataclass
from typing import Callable

from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.database import get_rag_db
from core.config import settings
from core.demo_auth import is_demo_session_token, verify_demo_session_token
from core.firebase_auth import verify_firebase_id_token
from modules.auth.session_repository import get_firebase_session_repository

bearer_scheme = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)

# Keep in sync with modules/auth/login.py's TOKEN_CLOCK_SKEW_SECONDS.
TOKEN_CLOCK_SKEW_SECONDS = 60
PENDING_APPROVAL_DETAIL = "Tài khoản đang chờ quản trị viên kích hoạt"

# Mô hình quyền (nghiệp vụ V2, docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md mục 2–3):
# - Chỉ còn hai vai trò: Admin và Giảng viên (Teacher).
# - Admin chỉ có quyền quản trị; không sinh, không soạn, không duyệt câu hỏi.
# - Giảng viên có thể được THÊM hoặc BỎ từng quyền nghiệp vụ so với mặc định
#   (lưu ở permission_grants / permission_revokes); không cấp được quyền Admin.
# - Quyền trên một đối tượng còn phụ thuộc chủ sở hữu và thành viên học phần.
TEACHER_PERMISSIONS = frozenset(
    {
        "documents.manage_own",
        "questions.generate",
        "questions.manage_own",
        "questions.review_subject",
        "questions.share_bank",
        "questions.use_shared_bank",
        "questions.export_moodle",
        "exams.manage_own",
        "catalog.subjects.propose",
    }
)
ADMIN_ONLY_PERMISSIONS = frozenset(
    {
        "admin.overview",
        "admin.users",
        "admin.catalog",
        "admin.ai_config",
        "admin.audit",
        "admin.jobs",
        "admin.moodle",
        "documents.view_all",
        "documents.administer",
        "questions.view_all",
        "questions.administer",
    }
)
ROLES = ("Admin", "Teacher")
ASSIGNABLE_PERMISSIONS = TEACHER_PERMISSIONS
ALL_PERMISSIONS = ASSIGNABLE_PERMISSIONS | ADMIN_ONLY_PERMISSIONS

DEFAULT_ROLE_PERMISSIONS = {
    "Admin": set(ADMIN_ONLY_PERMISSIONS),
    "Teacher": set(TEACHER_PERMISSIONS),
}
# Mã quyền bản 1 còn trong dữ liệu cũ được đọc theo nghĩa mới.
LEGACY_PERMISSION_ALIASES = {
    "reviews.manage": "questions.review_subject",
    "catalog.subjects.manage_own": "catalog.subjects.propose",
}


PERMISSION_LABELS = {
    "documents.manage_own": "Quản lý tài liệu của mình",
    "questions.generate": "Sinh câu hỏi bằng AI",
    "questions.manage_own": "Soạn và quản lý câu hỏi của mình",
    "questions.review_subject": "Duyệt câu hỏi",
    "questions.share_bank": "Chia sẻ câu hỏi, tài liệu và đề thi",
    "questions.use_shared_bank": "Dùng ngân hàng được chia sẻ",
    "questions.export_moodle": "Xuất bản Moodle",
    "exams.manage_own": "Làm đề thi",
    "catalog.subjects.propose": "Đề xuất học phần / CLO",
    "admin.overview": "Xem tổng quan",
    "admin.users": "Quản lý người dùng",
    "admin.catalog": "Quản lý học phần và CLO",
    "admin.ai_config": "Cấu hình AI",
    "admin.audit": "Xem nhật ký",
    "admin.jobs": "Quản lý tác vụ",
    "admin.moodle": "Quản lý Moodle",
    "documents.view_all": "Xem mọi tài liệu",
    "documents.administer": "Quản trị tài liệu",
    "questions.view_all": "Xem mọi câu hỏi",
    "questions.administer": "Quản trị câu hỏi",
}


def _permission_text(permissions) -> str:
    return ", ".join(PERMISSION_LABELS.get(item, item) for item in sorted(permissions))


def _permission_set(values) -> set[str]:
    return {
        LEGACY_PERMISSION_ALIASES.get(value.strip(), value.strip())
        for value in values or []
        if isinstance(value, str) and value.strip()
    }


def normalize_role(role: str | None) -> str | None:
    """Tài khoản Reviewer cũ (chưa chạy migration 0022) được đọc như Giảng viên."""
    return "Teacher" if role == "Reviewer" else role


def effective_permissions(user: dict) -> tuple[str, ...]:
    role = normalize_role(user.get("role"))
    if role == "Admin":
        return tuple(sorted(ADMIN_ONLY_PERMISSIONS))
    permissions = set(DEFAULT_ROLE_PERMISSIONS.get(role, set()))
    # `permissions` là dữ liệu cũ (chỉ cộng thêm); ghi mới dùng grants/revokes.
    grants = _permission_set(user.get("permission_grants")) | _permission_set(user.get("permissions"))
    permissions -= _permission_set(user.get("permission_revokes"))
    permissions |= grants
    return tuple(sorted(permissions & ASSIGNABLE_PERMISSIONS))


def permission_overrides(role: str, desired: list[str] | None) -> dict[str, list[str]]:
    """Chuyển danh sách quyền mong muốn thành phần thêm/bỏ so với mặc định của vai trò."""
    if role == "Admin" or desired is None:
        return {"permission_grants": [], "permission_revokes": []}
    wanted = _permission_set(desired)
    not_allowed = wanted - ASSIGNABLE_PERMISSIONS
    if not_allowed:
        raise ValueError(
            "Quyền quản trị chỉ dành cho vai trò Quản trị viên: " + ", ".join(sorted(not_allowed))
        )
    defaults = DEFAULT_ROLE_PERMISSIONS.get(role, set())
    return {
        "permission_grants": sorted(wanted - defaults),
        "permission_revokes": sorted(defaults - wanted),
    }


def has_permission(current_user: "CurrentUser", permission: str) -> bool:
    return permission in set(current_user.permissions)


@dataclass(frozen=True)
class CurrentUser:
    id: ObjectId
    firebase_uid: str
    email: str
    role: str
    is_active: bool
    permissions: tuple[str, ...] = ()
    display_name: str = ""


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thiếu Firebase ID token",
        )
    try:
        bearer_token = credentials.credentials
        if is_demo_session_token(bearer_token):
            claims = verify_demo_session_token(bearer_token)
            session = get_firebase_session_repository().find_by_uid(claims["uid"])
            if settings.user_store == "postgres":
                from modules.auth.postgres_session_repository import token_hash

                if session is None or session.get("demo_token_hash") != token_hash(bearer_token):
                    raise ValueError("Demo token has been revoked")
            elif session is not None and session.get("token") != bearer_token:
                raise ValueError("Demo token has been revoked")
        else:
            claims = verify_firebase_id_token(
                bearer_token,
                clock_skew_seconds=TOKEN_CLOCK_SKEW_SECONDS,
            )
    except Exception as exc:
        logger.warning("Firebase ID token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase ID token không hợp lệ hoặc đã hết hạn",
        ) from exc

    if settings.user_store == "postgres":
        from modules.users.postgres_repository import PostgresUserRepository

        user = PostgresUserRepository().find_by_firebase_uid(claims["uid"])
    else:
        user = get_rag_db().users.find_one({"firebase_uid": claims["uid"]})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản chưa được đồng bộ với hệ thống",
        )
    if user.get("approval_status") == "PENDING":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=PENDING_APPROVAL_DETAIL)
    if not user.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")
    get_firebase_session_repository().upsert(
        claims["uid"],
        bearer_token,
    )
    return CurrentUser(
        id=user["_id"],
        firebase_uid=user["firebase_uid"],
        email=user.get("email", ""),
        role=normalize_role(user["role"]),
        is_active=user.get("is_active", True),
        permissions=effective_permissions(user),
        display_name=user.get("display_name", ""),
    )


def require_roles(*roles: str) -> Callable:
    """Chỉ kiểm tra vai trò. Không suy vai trò từ quyền để tránh leo quyền ngầm."""
    allowed = set(roles)

    def dependency(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Yêu cầu role: {', '.join(sorted(allowed))}",
            )
        return current_user

    return dependency


def require_permissions(*permissions: str) -> Callable:
    allowed = set(permissions)

    def dependency(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not allowed.issubset(set(current_user.permissions)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Yêu cầu quyền: {_permission_text(allowed)}",
            )
        return current_user

    return dependency


def require_any_permission(*permissions: str) -> Callable:
    allowed = set(permissions)

    def dependency(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not allowed & set(current_user.permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Yêu cầu một trong các quyền: {_permission_text(allowed)}",
            )
        return current_user

    return dependency


require_admin = require_roles("Admin")
require_authenticated = require_roles(*ROLES)
require_teacher_reviewer_or_admin = require_authenticated
require_teacher_or_admin = require_authenticated
# Kiểm duyệt là nhiệm vụ của giảng viên trong học phần (tự duyệt hoặc giảng viên
# phụ trách); Admin không có quyền này. Điều kiện học phần kiểm tra ở service.
require_question_reviewer = require_permissions("questions.review_subject")
# Đọc hàng đợi/lịch sử duyệt: giảng viên được duyệt hoặc Admin (chỉ đọc).
require_review_reader = require_any_permission("questions.review_subject", "questions.view_all")
require_reviewer_or_admin = require_review_reader
require_document_manager = require_permissions("documents.manage_own")
require_document_reader = require_any_permission("documents.manage_own", "documents.view_all")
require_question_generator = require_permissions("questions.generate")
require_question_author = require_permissions("questions.manage_own")
require_question_reader = require_any_permission("questions.manage_own", "questions.view_all")
require_bank_sharing = require_permissions("questions.share_bank")
require_exam_manager = require_permissions("exams.manage_own")
require_exam_reader = require_any_permission("exams.manage_own", "questions.view_all")
