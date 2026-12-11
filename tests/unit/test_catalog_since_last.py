"""catalog-loader --since-last: window calculation (specs/019, contracts/cli-additions.md)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest

from producer.app.catalog import Filters
from producer.app.catalog_load import UsageError, last_catalog_end, parse_request, since_last_window

NOW = datetime(2026, 12, 11, 6, 30, 15, tzinfo=timezone.utc)
FILTERS = Filters(4.0, "earthquake")


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


def test_window_is_last_end_minus_overlap_until_today_midnight() -> None:
    start, end = since_last_window(utc(2026, 12, 10, 0, 0), 3, NOW, FILTERS)

    assert (start, end) == (utc(2026, 12, 7), utc(2026, 12, 11))


def test_start_is_rounded_to_the_minute() -> None:
    start, _ = since_last_window(utc(2026, 12, 10, 8, 15, 42), 3, NOW, FILTERS)

    assert start == utc(2026, 12, 7, 8, 15)


def test_overlap_days_is_configurable() -> None:
    start, _ = since_last_window(utc(2026, 12, 10), 1, NOW, FILTERS)

    assert start == utc(2026, 12, 9)


def test_empty_window_means_up_to_date() -> None:
    assert since_last_window(utc(2026, 12, 14), 3, NOW, FILTERS) is None
    assert since_last_window(utc(2026, 12, 14), 0, NOW, FILTERS) is None


def test_no_previous_load_is_a_clear_usage_error() -> None:
    with pytest.raises(UsageError, match="No hay ninguna carga previa del catálogo con M ≥ 4"):
        since_last_window(None, 3, NOW, FILTERS)


def test_parse_defaults() -> None:
    request = parse_request(["--since-last"], NOW)

    assert request.since_last and request.overlap_days == 3
    assert request.filters == FILTERS and request.purpose == "historical_load"
    assert request.start == request.end == utc(2026, 12, 11)


def test_parse_overlap_and_dry_run() -> None:
    request = parse_request(["--since-last", "--overlap-days", "5", "--dry-run"], NOW)

    assert (request.overlap_days, request.dry_run) == (5, True)


@pytest.mark.parametrize(
    "argv",
    [
        ["--since-last", "--start", "2026-01-01"],
        ["--since-last", "--end", "2026-02-01"],
        ["--since-last", "--gaps"],
        ["--since-last", "--purpose", "gap_recovery"],
        ["--since-last", "--overlap-days", "-1"],
        ["--since-last", "--overlap-days", "many"],
    ],
    ids=["start", "end", "gaps", "gap-recovery", "negative-overlap", "not-a-number"],
)
def test_incompatible_arguments_are_usage_errors(argv) -> None:
    with pytest.raises(UsageError):
        parse_request(argv, NOW)


class FakePool:
    """Stands in for asyncpg.Pool: returns the max window_end of the rows matching the query arguments."""

    def __init__(self, rows: list[tuple[str | None, str | None, datetime]]) -> None:
        self.rows = rows

    @asynccontextmanager
    async def acquire(self):
        rows = self.rows

        class Conn:
            async def fetchval(self, _sql: str, magnitude: str | None, event_type: str | None):
                ends = [end for m, t, end in rows if (m, t) == (magnitude, event_type)]
                return max(ends) if ends else None

        yield Conn()


def test_only_the_same_filters_count() -> None:
    pool = FakePool([("4", "earthquake", utc(2026, 12, 1)), (None, None, utc(2026, 12, 9)),
                     ("2.5", "earthquake", utc(2026, 12, 10))])

    assert asyncio.run(last_catalog_end(pool, FILTERS)) == utc(2026, 12, 1)
    assert asyncio.run(last_catalog_end(pool, Filters(None, None))) == utc(2026, 12, 9)
    assert asyncio.run(last_catalog_end(pool, Filters(2.5, "earthquake"))) == utc(2026, 12, 10)


def test_no_matching_load_gives_none() -> None:
    assert asyncio.run(last_catalog_end(FakePool([(None, None, utc(2026, 12, 9))]), FILTERS)) is None
