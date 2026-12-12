"""Known-data tests for db/queries/delivery.sql (spec 020, T006).

The delivery queries read only core.*, never replay, and count only real events since
2024-01-01 UTC. Real events, a synthetic event (prefix and flag), a pre-2024 event, events
without magnitude or country and a revised event are mixed on purpose, so the checks prove
that only what the contract counts is counted.

Run only this file:

    docker compose -f compose.yaml -f compose.dev.yaml --profile test run --rm tests pytest tests/db/test_delivery_queries.py -q
"""

from __future__ import annotations

import itertools
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import psycopg
import pytest
from tests.db.helpers import Message, Version, apply_version, utc

REPO_ROOT = Path(__file__).resolve().parents[2]
DELIVERY_SQL = REPO_ROOT / "db" / "queries" / "delivery.sql"

EVENT_COLUMNS = [
    "event_id",
    "event_time",
    "magnitude",
    "mag_type",
    "depth_km",
    "latitude",
    "longitude",
    "place",
    "country_id",
    "country_name",
    "quality_flags",
]

MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)
_offsets = itertools.count()


def load_queries() -> dict[str, str]:
    """Split delivery.sql on its '-- name:' markers; the header before the first one is ignored."""
    text = DELIVERY_SQL.read_text(encoding="utf-8")
    queries: dict[str, str] = {}
    for part in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        slug, _, body = part.partition("\n")
        slug = slug.strip()
        assert slug not in queries, f"duplicate query name {slug}"
        queries[slug] = body
    return queries


QUERIES = load_queries()


def run(conn: psycopg.Connection, name: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Run a named query; return its column names in order and its rows as dictionaries."""
    cursor = conn.execute(QUERIES[name])
    columns = [column.name for column in cursor.description or []]
    return columns, [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def one_row(conn: psycopg.Connection, name: str) -> dict[str, Any]:
    _, rows = run(conn, name)
    assert len(rows) == 1, f"{name} returned {len(rows)} rows"
    return rows[0]


def add_event(
    conn: psycopg.Connection,
    event_id: str,
    event_time: datetime,
    *,
    magnitude: float | None = 4.5,
    country_id: str | None = None,
    flags: list[str] | None = None,
    longitude: float = -3.7,
    latitude: float = 40.4,
    depth_km: float | None = 10.0,
    versions: int = 1,
) -> None:
    """Insert one event through the model's own function, with `versions` observed versions."""
    for revision in range(versions):
        version = Version(
            event_id,
            event_time + MINUTE + revision * HOUR,
            event_time=event_time,
            magnitude=None if magnitude is None else magnitude + revision / 10,
            mag_type="ml" if magnitude is not None else None,
            longitude=longitude,
            latitude=latitude,
            depth_km=depth_km,
            place=f"Place of {event_id}",
            country_id=country_id,
            quality_flags=list(flags or []),
        )
        apply_version(conn, version, Message("earthquakes.live", 0, next(_offsets)))


@pytest.fixture
def countries(owner_conn: psycopg.Connection) -> tuple[str, str]:
    rows = owner_conn.execute("SELECT country_id FROM core.dim_country ORDER BY country_id LIMIT 2").fetchall()
    assert len(rows) == 2
    return rows[0][0], rows[1][0]


@pytest.fixture
def dataset(owner_conn: psycopg.Connection, countries: tuple[str, str]) -> dict[str, str]:
    """Known events since 2024 (5 real), plus rows that must never be counted."""
    a, _ = countries
    conn = owner_conn
    add_event(conn, "real-a", utc("2026-03-10 12:00"), magnitude=4.5, country_id=a)
    add_event(conn, "real-sea", utc("2026-03-11 06:00"), magnitude=5.1, country_id=None)
    add_event(conn, "real-nomag", utc("2026-03-12 09:00"), magnitude=None, country_id=None, depth_km=None)
    add_event(conn, "real-revised", utc("2026-03-13 18:00"), magnitude=4.0, country_id=a, versions=2)
    add_event(conn, "real-many", utc("2026-03-14 03:00"), magnitude=3.2, country_id=a, versions=3)
    add_event(conn, "old", utc("2023-12-31 23:00"), magnitude=5.0, country_id=a)
    add_event(conn, "synthetic-1", utc("2026-03-15 10:00"), magnitude=5.0, country_id=a, versions=3)
    add_event(conn, "flagged", utc("2026-03-15 11:00"), magnitude=5.0, country_id=a, flags=["synthetic"])
    return {"country_a": a}


def test_delivery_events_columns_and_order(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    columns, rows = run(owner_conn, "delivery-events")
    assert columns == EVENT_COLUMNS
    assert [row["event_id"] for row in rows] == ["real-a", "real-sea", "real-nomag", "real-revised", "real-many"]


def test_delivery_events_json_columns_and_order(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    columns, rows = run(owner_conn, "delivery-events-json")
    assert columns == EVENT_COLUMNS
    assert [row["event_id"] for row in rows] == ["real-a", "real-sea", "real-nomag", "real-revised", "real-many"]


def test_event_without_country_stays_with_null_country_name(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    for name in ("delivery-events", "delivery-events-json"):
        _, rows = run(owner_conn, name)
        sea = next(row for row in rows if row["event_id"] == "real-sea")
        assert sea["country_id"] is None
        assert sea["country_name"] is None
        assert sea["magnitude"] == pytest.approx(5.1)


def test_synthetic_events_are_absent(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    for name in ("delivery-events", "delivery-events-json"):
        _, rows = run(owner_conn, name)
        ids = {row["event_id"] for row in rows}
        assert "synthetic-1" not in ids
        assert "flagged" not in ids
        assert "old" not in ids, "events before 2024-01-01 UTC are outside the denominator"


def test_json_coordinates_equal_columns(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    # Distinct coordinates per event, so a swapped latitude and longitude would show.
    for index, event_id in enumerate(["real-a", "real-sea"]):
        owner_conn.execute(
            "UPDATE core.event_current SET latitude = %s, longitude = %s WHERE event_id = %s",
            (10.0 + index, 20.0 + index, event_id),
        )
    owner_conn.execute(
        "UPDATE core.event_version SET payload = jsonb_set(jsonb_set(payload, '{geometry,coordinates,0}', to_jsonb(20.0::float8)),"
        " '{geometry,coordinates,1}', to_jsonb(10.0::float8)) WHERE event_id = 'real-a'"
    )
    owner_conn.execute(
        "UPDATE core.event_version SET payload = jsonb_set(jsonb_set(payload, '{geometry,coordinates,0}', to_jsonb(21.0::float8)),"
        " '{geometry,coordinates,1}', to_jsonb(11.0::float8)) WHERE event_id = 'real-sea'"
    )
    _, json_rows = run(owner_conn, "delivery-events-json")
    _, column_rows = run(owner_conn, "delivery-events")
    by_id = {row["event_id"]: row for row in column_rows}
    for row in json_rows:
        column = by_id[row["event_id"]]
        assert row["latitude"] == pytest.approx(column["latitude"], abs=1e-9)
        assert row["longitude"] == pytest.approx(column["longitude"], abs=1e-9)
    assert one_row(owner_conn, "delivery-coordinates-check") == {"events": 5, "mismatches": 0}


def test_payload_coordinates_different_from_columns_count_one_mismatch(
    owner_conn: psycopg.Connection, dataset: dict[str, str]
) -> None:
    owner_conn.execute(
        "UPDATE core.event_version SET payload = jsonb_set(payload, '{geometry,coordinates,0}', to_jsonb(-3.9::float8))"
        " WHERE event_id = 'real-a'"
    )
    assert one_row(owner_conn, "delivery-coordinates-check") == {"events": 5, "mismatches": 1}


def test_delivery_count_matches_rows(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    _, rows = run(owner_conn, "delivery-events")
    count = one_row(owner_conn, "delivery-count")
    assert count["events"] == len(rows) == 5
    assert count["in_scope"] == 3  # real-a (4.5), real-sea (5.1), real-revised (4.0)
    assert count["no_magnitude"] == 1  # real-nomag
    assert count["no_country"] == 2  # real-sea, real-nomag


def test_delivery_versions_counts_revised_event_as_two(owner_conn: psycopg.Connection, dataset: dict[str, str]) -> None:
    _, rows = run(owner_conn, "delivery-versions")
    assert [(row["versions"], row["events"]) for row in rows] == [(1, 3), (2, 1), (3, 1)]


def test_default_summary_without_previous_year_events_gives_null_previous_pct(
    owner_conn: psycopg.Connection, countries: tuple[str, str]
) -> None:
    # Default period: last complete UTC month relative to now(). Its previous-year month gets no events.
    now = datetime.now(timezone.utc)
    this_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    last_month = (this_month - timedelta(days=1)).replace(day=1)
    add_event(owner_conn, "sea-strong", last_month + timedelta(days=9, hours=12), magnitude=6.2, country_id=None)
    add_event(owner_conn, "land", last_month + timedelta(days=3), magnitude=4.5, country_id=countries[0])

    row = one_row(owner_conn, "delivery-default-summary")
    assert row["period_start"] == last_month
    assert row["period_end"] == this_month
    assert row["events"] == 2
    assert row["strong"] == 1
    assert float(row["max_magnitude"]) == pytest.approx(6.2)
    assert row["sea_events"] == 1
    assert float(row["sea_pct"]) == pytest.approx(50.0)
    assert row["previous_events"] == 0
    assert row["previous_sea_events"] == 0
    assert row["previous_sea_pct"] is None
