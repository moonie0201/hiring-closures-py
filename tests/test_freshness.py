from dataclasses import asdict
from datetime import date, datetime

import pytest

from hiring_closures import Closure, freshness, parse, recent_closures


def row(d, company="example", added=0, provider="greenhouse"):
    return Closure(d, provider, company, 10, added, 1)


def test_reproducible_freshness_and_stale_boundary():
    rows = [row("2026-10-01")]
    assert freshness(iter(rows), as_of=date(2026, 10, 2)).status == "fresh"
    report = freshness(rows, as_of=date(2026, 10, 3))
    assert report.status == "stale"
    assert report.age_days == 2
    assert report.latest_day == "2026-10-01"
    assert freshness(rows, as_of=date(2026, 10, 3), max_age_days=2).status == "fresh"
    assert recent_closures(rows, days=1) == rows  # old archive queries stay compatible


def test_empty_is_unknown_not_zero_or_fresh():
    result = freshness([], as_of=date(2026, 10, 2))
    assert result.status == "unknown"
    assert result.latest_day is result.first_day is result.age_days is None
    assert result.missing_calendar_days is result.boards_missing_latest is None
    assert result.coverage == ()
    assert result.row_count == result.observed_days == result.board_count == 0


def test_missing_dates_and_boards_are_not_filled_or_counted_as_closures():
    rows = [row("2026-09-29", added=None), row("2026-09-29", "other"), row("2026-10-01")]
    result = freshness(rows, as_of=date(2026, 10, 2))
    assert result.status == "fresh"  # latest age alone, not completeness
    assert result.missing_calendar_days == 1
    assert result.boards_missing_latest == 1
    assert result.board_count == 2
    assert [(r.d, r.boards, r.baseline_rows) for r in result.coverage] == [
        ("2026-09-29", 2, 1),
        ("2026-10-01", 1, 0),
    ]
    assert len(rows) == 3
    assert asdict(result)["coverage"][0]["boards"] == 2


@pytest.mark.parametrize("invalid", ["", "2026-02-30", "20261001", "2026-W40-4", "bad"])
def test_invalid_dates_do_not_produce_a_false_fresh_status(invalid):
    result = freshness([row(invalid), row("2026-10-01")], as_of=date(2026, 10, 2))
    assert result.status == "unknown"
    assert result.invalid_date_rows == 1
    assert result.row_count == 2
    assert result.latest_day == "2026-10-01"


def test_future_dates_are_unknown_and_keep_signed_age():
    result = freshness([row("2026-10-03")], as_of=date(2026, 10, 2))
    assert result.status == "unknown"
    assert result.future_date_rows == 1
    assert result.age_days == -1


def test_duplicates_and_provider_identity():
    rows = [row("2026-10-01"), row("2026-10-01"), row("2026-10-01", provider="lever")]
    result = freshness(rows, as_of=date(2026, 10, 2))
    assert result.duplicate_rows == 1
    assert result.row_count == 3
    assert result.board_count == result.coverage[0].boards == 2


def test_default_date_is_utc(monkeypatch):
    import importlib

    module = importlib.import_module("hiring_closures.freshness")

    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            assert tz.utcoffset(None).total_seconds() == 0
            return cls(2026, 10, 2, 0, 1, tzinfo=tz)

    monkeypatch.setattr(module, "datetime", Clock)
    assert freshness([row("2026-10-01")]).as_of == "2026-10-02"


@pytest.mark.parametrize("value", [-1, 1.5, True, "1"])
def test_invalid_age_threshold(value):
    with pytest.raises(ValueError, match="non-negative integer"):
        freshness([], max_age_days=value)


def test_as_of_requires_date_not_datetime():
    with pytest.raises(TypeError, match="datetime.date"):
        freshness([], as_of=datetime(2026, 10, 2))


def test_strict_csv_still_accepts_dates_without_silently_changing_parser_contract():
    rows = parse("d,provider,company,open,added,removed\nbad,lever,example,2,,0\n", strict=True)
    result = freshness(rows, as_of=date(2026, 10, 2))
    assert result.status == "unknown"
    assert result.latest_day is None
    assert result.invalid_date_rows == 1
