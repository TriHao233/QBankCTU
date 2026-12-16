"""Overnight generation window and capacity planning (nghiệp vụ V2 mục 8.3).

A "night" is identified by the local date on which its window starts. Capacity is
system-wide: questions booked for a night never exceed ``generation_nightly_capacity``;
a job that does not fit is moved to the next night with room.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from core.config import settings

logger = logging.getLogger(__name__)

RUN_NOW = "NOW"
RUN_OVERNIGHT = "OVERNIGHT"
MAX_LOOKAHEAD_NIGHTS = 60

__all__ = [
    "MAX_LOOKAHEAD_NIGHTS",
    "RUN_NOW",
    "RUN_OVERNIGHT",
    "assign_night",
    "current_window",
    "local_zone",
    "night_window",
    "next_night",
]


def local_zone(name: str | None = None) -> tzinfo:
    name = name or settings.generation_timezone
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning("Time zone %s unavailable; overnight window falls back to UTC+7", name)
        return timezone(timedelta(hours=7))


def _clock(value: str) -> time:
    hour, minute = (int(part) for part in value.split(":", 1))
    return time(hour=hour, minute=minute)


def night_window(night: date, *, start: str | None = None, end: str | None = None,
                 zone: tzinfo | None = None) -> tuple[datetime, datetime]:
    """UTC start/end of the window that starts on local date ``night``."""
    zone = zone or local_zone()
    start_clock = _clock(start or settings.generation_night_window_start)
    end_clock = _clock(end or settings.generation_night_window_end)
    starts_at = datetime.combine(night, start_clock, tzinfo=zone)
    end_day = night + timedelta(days=1) if end_clock <= start_clock else night
    ends_at = datetime.combine(end_day, end_clock, tzinfo=zone)
    return starts_at.astimezone(timezone.utc), ends_at.astimezone(timezone.utc)


def current_window(now: datetime, **kwargs) -> tuple[date, datetime, datetime] | None:
    """The window containing ``now`` (night date, start, end), or None outside the window."""
    zone = kwargs.get("zone") or local_zone()
    local_day = now.astimezone(zone).date()
    for night in (local_day - timedelta(days=1), local_day):
        starts_at, ends_at = night_window(night, **{**kwargs, "zone": zone})
        if starts_at <= now < ends_at:
            return night, starts_at, ends_at
    return None


def next_night(now: datetime, **kwargs) -> date:
    """The first night whose window has not ended yet (tonight, or the one in progress)."""
    zone = kwargs.get("zone") or local_zone()
    running = current_window(now, **{**kwargs, "zone": zone})
    if running:
        return running[0]
    local_day = now.astimezone(zone).date()
    for night in (local_day - timedelta(days=1), local_day, local_day + timedelta(days=1)):
        starts_at, _ = night_window(night, **{**kwargs, "zone": zone})
        if starts_at > now:
            return night
    return local_day + timedelta(days=1)


def assign_night(booked: dict[date, int], requested: int, first_night: date,
                 capacity: int | None = None) -> date:
    """First night from ``first_night`` with room for ``requested`` questions.

    A job larger than the whole capacity takes the first empty night so it still runs.
    """
    capacity = max(1, capacity or settings.generation_nightly_capacity)
    for offset in range(MAX_LOOKAHEAD_NIGHTS):
        night = first_night + timedelta(days=offset)
        used = int(booked.get(night, 0))
        if used + requested <= capacity or (used == 0 and requested > capacity):
            return night
    raise ValueError("Lịch sinh qua đêm đã kín trong 60 đêm tới; vui lòng thử lại sau")
