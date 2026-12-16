"""Bản sửa đổi của câu đã duyệt (mục 9.1).

``review_status`` luôn mô tả phiên bản hiện tại (phiên bản đang làm việc).
Khi câu đã có ``approved_version_id`` khác phiên bản hiện tại và phiên bản hiện
tại đang trong quy trình duyệt, câu có một bản sửa đổi chờ duyệt; phiên bản đã
duyệt cũ vẫn được dùng cho đề thi và Moodle cho đến khi bản sửa đổi được duyệt.
"""

from __future__ import annotations

__all__ = ["REVISION_CANCELLABLE_STATUSES", "REVISION_STATUSES", "has_pending_revision", "revision_status_of"]

REVISION_STATUSES = frozenset({"DRAFT", "AI_CHECKING", "PENDING", "NEEDS_REVISION"})
# AI_CHECKING/PENDING revisions must be withdrawn before they can be cancelled.
REVISION_CANCELLABLE_STATUSES = frozenset({"DRAFT", "NEEDS_REVISION"})


def has_pending_revision(question: dict) -> bool:
    approved = question.get("approved_version_id")
    return (
        approved is not None
        and str(approved) != str(question.get("current_version_id"))
        and question.get("review_status") in REVISION_STATUSES
    )


def revision_status_of(question: dict) -> str | None:
    return question.get("review_status") if has_pending_revision(question) else None
