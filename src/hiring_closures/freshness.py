"""Observation freshness and coverage, independent of download time."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from . import Closure


@dataclass(frozen=True, slots=True)
class DayCoverage:
    d: str
    boards: int
    baseline_rows: int


@dataclass(frozen=True, slots=True)
class Freshness:
    """Observed coverage only; neither collection health nor market completeness.

    ``missing_calendar_days`` counts absent dates between the first and last valid
    dates. A zero does not prove that every board was measured on each date.
    ``boards_missing_latest`` compares the window's observed board union with the
    newest date; it does not label a missing board as closed or a collection failure.
    """

    status: Literal["fresh", "stale", "unknown"]
    as_of: str
    max_age_days: int
    first_day: str | None
    latest_day: str | None
    age_days: int | None
    row_count: int
    observed_days: int
    board_count: int
    boards_missing_latest: int | None
    missing_calendar_days: int | None
    invalid_date_rows: int
    future_date_rows: int
    duplicate_rows: int
    coverage: tuple[DayCoverage, ...]


def freshness(
    rows: Iterable[Closure], *, as_of: date | None = None, max_age_days: int = 1
) -> Freshness:
    """Report dates and observed boards without changing rows or filling gaps.

    Defaults to today's UTC date. Pass a ``date`` for reproducible historical checks.
    ``fresh`` means only that the newest observation is within ``max_age_days``.
    Empty input, invalid dates, or future dates make the status ``unknown``.
    Dates must be exactly YYYY-MM-DD; permissive CSV parsing remains unchanged.
    Duplicate company-days are counted after their first occurrence, never summed
    into board coverage. Use ``dataclasses.asdict`` to serialize the result.
    """
    if type(max_age_days) is not int or max_age_days < 0:
        raise ValueError("max_age_days must be a non-negative integer")
    if as_of is None:
        as_of = datetime.now(timezone.utc).date()
    if type(as_of) is not date:
        raise TypeError("as_of must be a datetime.date")

    by_day: dict[date, set[tuple[str, str]]] = {}
    baselines: dict[date, int] = {}
    boards: set[tuple[str, str]] = set()
    row_count = invalid = future = duplicates = 0
    for row in rows:
        row_count += 1
        try:
            observed = date.fromisoformat(row.d)
            if observed.isoformat() != row.d:
                raise ValueError
        except (TypeError, ValueError):
            invalid += 1
            continue
        future += observed > as_of
        board = (row.provider, row.company)
        day_boards = by_day.setdefault(observed, set())
        duplicates += board in day_boards
        day_boards.add(board)
        boards.add(board)
        baselines[observed] = baselines.get(observed, 0) + (row.added is None)

    days = sorted(by_day)
    first, latest = (days[0], days[-1]) if days else (None, None)
    age = (as_of - latest).days if latest is not None else None
    status: Literal["fresh", "stale", "unknown"] = "unknown"
    if age is not None and not invalid and not future:
        status = "fresh" if age <= max_age_days else "stale"
    return Freshness(
        status=status,
        as_of=as_of.isoformat(),
        max_age_days=max_age_days,
        first_day=first.isoformat() if first else None,
        latest_day=latest.isoformat() if latest else None,
        age_days=age,
        row_count=row_count,
        observed_days=len(days),
        board_count=len(boards),
        boards_missing_latest=len(boards - by_day[latest]) if latest else None,
        missing_calendar_days=(latest - first).days + 1 - len(days) if days else None,
        invalid_date_rows=invalid,
        future_date_rows=future,
        duplicate_rows=duplicates,
        coverage=tuple(DayCoverage(d.isoformat(), len(by_day[d]), baselines[d]) for d in days),
    )
