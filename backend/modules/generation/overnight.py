"""Overnight generation: booking, promotion inside the window and the morning report."""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

from core.config import settings
from core.database import get_database
from modules.generation.mongodb import (
    PENDING_STATUSES,
    SCHEDULED,
    mark_overnight_jobs_reported,
    overnight_jobs,
    promote_scheduled_generation_job,
)
from modules.generation.scheduling import assign_night, current_window, next_night, night_window

logger = logging.getLogger(__name__)

TERMINAL_STATUSES = ("completed", "failed")
_FAR_FUTURE = "9999-12-31"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def plan_run_window(requested: int, now: datetime | None = None) -> dict:
    """Book ``requested`` questions on the first night with system-wide capacity left."""
    now = now or utc_now()
    first = next_night(now)
    booked: Counter = Counter()
    for job in overnight_jobs(statuses=(*PENDING_STATUSES, *TERMINAL_STATUSES), night_from=first.isoformat()):
        window = job.get("run_window") or {}
        booked[date.fromisoformat(window["night"])] += int(window.get("question_count") or 0)
    night = assign_night(booked, requested, first)
    starts_at, ends_at = night_window(night)
    return {
        "night": night.isoformat(),
        "scheduled_night": night.isoformat(),
        "start": starts_at.isoformat(),
        "end": ends_at.isoformat(),
        "question_count": requested,
        "planned_at": now.isoformat(),
    }


def _priority(job: dict, ran_by_user: Counter) -> tuple:
    needed_by = (job.get("request") or {}).get("needed_by") or _FAR_FUTURE
    return (str(needed_by), ran_by_user[str(job.get("requested_by_user_id"))], str(job.get("created_at") or ""))


def promote_due_overnight_job(now: datetime | None = None) -> str | None:
    """Queue the next scheduled job while the window is open, one overnight job at a time.

    Order: nearest ``needed_by`` first, then the teacher with the fewest jobs run tonight
    (round-robin), then submission time. No new job starts when less than one
    generate+check cycle remains in the window.
    """
    now = now or utc_now()
    window = current_window(now)
    if window is None:
        return None
    night, _starts_at, ends_at = window
    if (ends_at - now).total_seconds() < settings.generation_night_stop_margin_seconds:
        return None
    if overnight_jobs(statuses=("queued", "processing")):
        return None
    due = overnight_jobs(statuses=(SCHEDULED,), night_to=night.isoformat())
    if not due:
        return None
    tonight = night.isoformat()
    ran_by_user = Counter(
        str(job.get("requested_by_user_id"))
        for job in overnight_jobs(statuses=TERMINAL_STATUSES, night_from=tonight, night_to=tonight)
    )
    job = min(due, key=lambda item: _priority(item, ran_by_user))
    starts_at, window_end = night_window(night)
    run_window = {
        **(job.get("run_window") or {}),
        "night": tonight,
        "start": starts_at.isoformat(),
        "end": window_end.isoformat(),
        "promoted_at": now.isoformat(),
    }
    if not promote_scheduled_generation_job(job["job_id"], run_window):
        return None
    logger.info("Overnight generation job [%s] promoted for night %s", job["job_id"], tonight)
    return job["job_id"]


def _job_counts(job: dict) -> dict:
    result = job.get("result") or {}
    summary = result.get("summary") or []
    intake = result.get("intake") or {}
    requested = int((job.get("run_window") or {}).get("question_count") or 0)
    generated = len(result.get("data") or [])
    rejected = sum(int(item.get("skipped_count") or 0) for item in summary)
    return {
        "requested": requested,
        "generated": generated,
        "rejected": rejected,
        "ai_checking": int(intake.get("ai_checking") or 0),
        "draft": int(intake.get("draft") or 0),
        "failed_jobs": 1 if job.get("status") == "failed" else 0,
    }


def send_nightly_reports(now: datetime | None = None) -> int:
    """GENERATION_NIGHTLY_REPORT per teacher once the window has closed."""
    now = now or utc_now()
    if current_window(now) is not None:
        return 0
    last_closed = (next_night(now) - timedelta(days=1)).isoformat()
    finished = overnight_jobs(statuses=TERMINAL_STATUSES, night_to=last_closed, unreported=True)
    if not finished:
        return 0
    carried = Counter(
        str(job.get("requested_by_user_id"))
        for job in overnight_jobs(statuses=(SCHEDULED,), night_to=last_closed)
    )
    by_user: dict[str, list[dict]] = defaultdict(list)
    for job in finished:
        by_user[str(job.get("requested_by_user_id"))].append(job)

    from modules.notifications.service import NotificationService

    notifications = NotificationService(get_database())
    sent = 0
    for user_id, jobs in by_user.items():
        totals = Counter()
        for job in jobs:
            totals.update(_job_counts(job))
        body = (
            f"Yêu cầu {totals['requested']} câu, đã sinh {totals['generated']}, bị loại {totals['rejected']}. "
            f"Đã gửi AI kiểm định {totals['ai_checking']} câu; {totals['draft']} câu cần bổ sung trước khi gửi duyệt."
        )
        if totals["failed_jobs"]:
            body += f" {totals['failed_jobs']} job lỗi."
        if carried[user_id]:
            body += f" {carried[user_id]} job chuyển sang đêm sau."
        try:
            notifications.create(
                recipient_user_id=jobs[0].get("requested_by_user_id"),
                type="GENERATION_NIGHTLY_REPORT",
                title="Báo cáo sinh câu hỏi qua đêm",
                body=body,
                link="/quan-ly",
                entity={"type": "GENERATION_NIGHT", "id": last_closed},
            )
        except Exception as exc:
            logger.warning("Failed to send nightly report to %s: %s", user_id, exc)
            continue
        mark_overnight_jobs_reported([job["job_id"] for job in jobs], now.isoformat())
        sent += 1
    return sent
