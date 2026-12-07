"""Finding trends over time (#146).

Daily counts are derived from data Sentinel already keeps: each finding's creation time
and the audit trail of status changes (``finding_events``). Nothing is snapshotted, so
there is no background job and no extra table.

The number of open findings at the end of each day is reconstructed backwards from
today's count: walking back from now, a finding opened later was not yet open, one
resolved later was still open, and one reopened later was still resolved.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from backend.app.models.finding import FindingStatus

OPEN_STATUSES = frozenset({FindingStatus.DISCOVERED, FindingStatus.CONFIRMED})
RESOLVED_STATUSES = frozenset({FindingStatus.REMEDIATED, FindingStatus.FALSE_POSITIVE})

MIN_DAYS = 7
MAX_DAYS = 365
DEFAULT_DAYS = 30


@dataclass(frozen=True)
class StatusTransition:
    at: datetime
    from_status: str | None
    to_status: str


@dataclass(frozen=True)
class TrendDay:
    date: date
    opened: int
    resolved: int
    reopened: int
    open: int
    """Findings open at the end of the day (UTC)."""


def _utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes; PostgreSQL returns aware ones. Both are UTC.
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _is_open(status: str | None) -> bool:
    return status in OPEN_STATUSES


def _is_resolved(status: str | None) -> bool:
    return status in RESOLVED_STATUSES


def window_start(days: int, today: date) -> datetime:
    """Start of the first day shown: ``days`` days ending with ``today``."""
    return datetime.combine(today - timedelta(days=days - 1), time.min, tzinfo=UTC)


def compute_trends(
    *,
    days: int,
    today: date,
    open_now: int,
    created: Iterable[datetime],
    transitions: Iterable[StatusTransition],
) -> list[TrendDay]:
    """Daily counts for the ``days`` days ending with ``today`` (UTC), oldest first.

    ``created`` and ``transitions`` must include everything from the start of the window
    until now; later entries (after ``today``) only feed the backwards reconstruction.
    """
    first_day = today - timedelta(days=days - 1)

    opened: Counter[date] = Counter()
    resolved: Counter[date] = Counter()
    reopened: Counter[date] = Counter()
    # Net change in open findings per day, for days on or after the first day.
    delta: Counter[date] = Counter()

    for at in created:
        day = _utc(at).date()
        if day < first_day:
            continue
        opened[day] += 1
        delta[day] += 1

    for transition in transitions:
        day = _utc(transition.at).date()
        if day < first_day:
            continue
        was_open = _is_open(transition.from_status)
        now_open = _is_open(transition.to_status)
        if was_open and _is_resolved(transition.to_status):
            resolved[day] += 1
        elif _is_resolved(transition.from_status) and now_open:
            reopened[day] += 1
        if was_open != now_open:
            delta[day] += 1 if now_open else -1

    # Changes after ``today`` (possible only if ``today`` is not the current date).
    later = sum(count for day, count in delta.items() if day > today)
    open_at_end = open_now - later

    result: list[TrendDay] = []
    for offset in range(days):
        day = today - timedelta(days=offset)
        result.append(
            TrendDay(
                date=day,
                opened=opened[day],
                resolved=resolved[day],
                reopened=reopened[day],
                open=max(open_at_end, 0),
            )
        )
        open_at_end -= delta[day]
    result.reverse()
    return result
