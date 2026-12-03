"""Known-data tests for db/queries/dashboard.sql (spec 017, T018).

The 19 dashboard queries use now(), so every known row is built relative to the
transaction's now() (constant inside one transaction) on the owner connection, and the
queries run in that same transaction. Real events, synthetic events (both markers),
replay rows, historical loads and quarantine rows are mixed on purpose: the checks prove
that only what the contract counts is counted.

Three datasets keep the windows apart, so the tests never depend on the time of day:

* phenomenon: anchored to the start of the current UTC hour (view 1) plus 2025 events;
* pipeline: anchored to now() (extraction, quarantine, ingestion delay);
* source: anchored to the start of the current UTC day (view 3) plus 2025 events.

Run only this file:

    docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db/test_dashboard_queries.py -v
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import psycopg
import pytest
from tests.db.helpers import Message, Version, apply_version

REPO_ROOT = Path(__file__).resolve().parents[2]
DASHBOARD_SQL = REPO_ROOT / "db" / "queries" / "dashboard.sql"
COMPOSE_YAML = REPO_ROOT / "compose.yaml"

EXPECTED_NAMES = [
    "phenomenon-summary",
    "phenomenon-vs-2025",
    "phenomenon-hourly",
    "phenomenon-by-country",
    "phenomenon-magnitude-bins",
    "pipeline-freshness",
    "pipeline-cycles",
    "pipeline-cycles-hourly",
    "pipeline-failures",
    "pipeline-ingestion-delay",
    "pipeline-request-duration",
    "pipeline-retries",
    "pipeline-new-quarantine",
    "source-depth-10km",
    "source-missing-magnitude",
    "source-revised",
    "source-negative-depth",
    "source-mag-types",
    "source-depth-10km-by-magnitude",
    "phenomenon-daily",
    "phenomenon-coverage",
    "filter-countries",
]

MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


def load_queries() -> dict[str, str]:
    """Split dashboard.sql on its '-- name:' markers; the header before the first one is ignored."""
    text = DASHBOARD_SQL.read_text(encoding="utf-8")
    queries: dict[str, str] = {}
    for part in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        slug, _, body = part.partition("\n")
        slug = slug.strip()
        assert slug not in queries, f"duplicate query name {slug}"
        queries[slug] = body
    return queries


QUERIES = load_queries()


def rows_of(conn: psycopg.Connection, name: str) -> list[dict[str, Any]]:
    """Run a named query and return its rows as dictionaries."""
    cursor = conn.execute(QUERIES[name])
    columns = [column.name for column in cursor.description or []]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def one_row(conn: psycopg.Connection, name: str) -> dict[str, Any]:
    rows = rows_of(conn, name)
    assert len(rows) == 1, f"{name} returned {len(rows)} rows"
    return rows[0]


def scalar(conn: psycopg.Connection, statement: str, params: tuple[Any, ...] = ()) -> Any:
    row = conn.execute(statement, params).fetchone()
    assert row is not None
    return row[0]


def num(value: Any) -> float:
    """Numeric columns come back as Decimal; compare them as floats."""
    return float(value)


# ---------------------------------------------------------------------------------------------
# Known data
# ---------------------------------------------------------------------------------------------

_offsets = itertools.count()

REAL_EVENT_FILTER = "NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY (quality_flags))"


@dataclass
class Ctx:
    """The owner connection (one open transaction) and the instants the data is built from."""

    conn: psycopg.Connection
    now: datetime  # now() of the transaction
    hour: datetime  # start of the current UTC hour
    day: datetime  # start of the current UTC day
    country_a: str
    country_b: str


@pytest.fixture
def ctx(owner_conn: psycopg.Connection) -> Ctx:
    owner_conn.autocommit = False  # one transaction: now() stays constant
    row = owner_conn.execute(
        """
        SELECT now(),
               date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC',
               date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
        """
    ).fetchone()
    assert row is not None
    countries = [r[0] for r in owner_conn.execute("SELECT country_id FROM core.dim_country ORDER BY country_id LIMIT 2")]
    assert len(countries) == 2
    return Ctx(owner_conn, row[0], row[1], row[2], countries[0], countries[1])


def add_event(
    conn: psycopg.Connection,
    event_id: str,
    event_time: datetime,
    *,
    source: str = "usgs_feed",
    magnitude: float | None = 4.0,
    mag_type: str | None = "ml",
    depth_km: float | None = 10.0,
    country_id: str | None = None,
    flags: list[str] | None = None,
    revisions: int = 0,
) -> None:
    """Insert one real or synthetic event through the model's own function, plus extra versions."""
    for revision in range(revisions + 1):
        version = Version(
            event_id,
            event_time + MINUTE + revision * HOUR,
            event_time=event_time,
            magnitude=magnitude,
            mag_type=mag_type,
            depth_km=depth_km,
            country_id=country_id,
            quality_flags=list(flags or []),
            source=source,
        )
        apply_version(conn, version, Message("earthquakes.live", 0, next(_offsets)))


def add_replay_event(conn: psycopg.Connection, event_id: str, event_time: datetime, now: datetime) -> None:
    conn.execute(
        """
        INSERT INTO replay.event_current (event_id, source, event_time, updated_at, magnitude, mag_type,
                                          longitude, latitude, depth_km, replayed_at)
        VALUES (%s, 'usgs_feed', %s, %s, 5.0, 'ml', 0, 0, 10, %s)
        """,
        (event_id, event_time, event_time + MINUTE, now),
    )


def add_extraction(
    conn: psycopg.Connection,
    requested_at: datetime,
    *,
    outcome: str = "ok",
    duration_ms: int | None = 100,
    attempts: int = 1,
    source: str = "usgs_feed",
    purpose: str = "live",
) -> None:
    conn.execute(
        """
        INSERT INTO core.extraction (source, purpose, request_url, requested_at, duration_ms, attempt_count, outcome)
        VALUES (%s, %s, 'https://example.invalid/feed', %s, %s, %s, %s)
        """,
        (source, purpose, requested_at, duration_ms, attempts, outcome),
    )


def add_quarantine(conn: psycopg.Connection, quarantined_at: datetime, *, is_synthetic: bool = False) -> None:
    conn.execute(
        """
        INSERT INTO core.quarantine (kafka_topic, kafka_partition, kafka_offset, reason_codes, reason_detail,
                                     raw_text, is_synthetic, quarantined_at)
        VALUES ('earthquakes.live', 0, %s, ARRAY['malformed_json'], 'known data', 'x', %s, %s)
        """,
        (next(_offsets), is_synthetic, quarantined_at),
    )


def build_phenomenon(c: Ctx) -> None:
    """View 1: period [hour - 24 h, hour). Six real events count; everything else must not.

    A  hour-3h30  feed     M4.2 depth 10  country A
    B  hour-1h    feed     M5.0 depth 10  country B   (start of the last hourly window)
    C  hour-5h    catalog  M3.1 depth 5   no country
    D  hour-6h    feed     no magnitude, no depth, no country
    E  hour-10h   catalog  M2.0 depth 10  country A
    G  hour-24h   catalog  M4.0 depth 10  country A   (period start, included)
    """
    h, conn = c.hour, c.conn
    add_event(conn, "p-a", h - 3 * HOUR - 30 * MINUTE, magnitude=4.2, country_id=c.country_a)
    add_event(conn, "p-b", h - HOUR, magnitude=5.0, country_id=c.country_b)
    add_event(conn, "p-c", h - 5 * HOUR, source="usgs_catalog", magnitude=3.1, depth_km=5.0)
    add_event(conn, "p-d", h - 6 * HOUR, magnitude=None, mag_type=None, depth_km=None)
    add_event(conn, "p-e", h - 10 * HOUR, source="usgs_catalog", magnitude=2.0, country_id=c.country_a)
    add_event(conn, "p-g", h - 24 * HOUR, source="usgs_catalog", magnitude=4.0, country_id=c.country_a)

    # Outside the period: exactly the excluded end, and one second before the start.
    add_event(conn, "p-end", h, magnitude=4.5, country_id=c.country_a)
    add_event(conn, "p-before", h - 24 * HOUR - timedelta(seconds=1), source="usgs_catalog", magnitude=6.0)

    # Synthetic, once per marker, inside the period.
    add_event(conn, "synthetic-p-1", h - 2 * HOUR, magnitude=5.0, country_id=c.country_a)
    add_event(conn, "p-flagged", h - 2 * HOUR, magnitude=5.5, country_id=c.country_a, flags=["synthetic"])

    # Replay rows must never appear.
    add_replay_event(conn, "replay-p-1", h - 2 * HOUR, c.now)

    # 2025 baseline, magnitude >= 4: p1, p2 and the last second of the year. Not counted: 3.9, a
    # synthetic one and the first instant of 2026.
    ts = datetime.fromisoformat
    add_event(conn, "p-2025-1", ts("2025-03-01 12:00+00:00"), source="usgs_catalog", magnitude=5.0)
    add_event(conn, "p-2025-2", ts("2025-07-01 12:00+00:00"), source="usgs_catalog", magnitude=4.0)
    add_event(conn, "p-2025-low", ts("2025-08-01 12:00+00:00"), source="usgs_catalog", magnitude=3.9)
    add_event(conn, "p-2025-last", ts("2025-12-31 23:59:59+00:00"), magnitude=4.5)
    add_event(conn, "synthetic-p-2025", ts("2025-09-01 12:00+00:00"), magnitude=7.0)
    add_event(conn, "p-2026-first", ts("2026-01-01 00:00:00+00:00"), source="usgs_catalog", magnitude=5.0)


def build_pipeline(c: Ctx) -> None:
    """View 2: window [hour - 23 h, now). Eleven live feed queries in two continuous runs.

    Offsets in minutes before now: run 1 = 30, 28, 26, 24, 22, 20 (gaps of 2 min);
    run 2 = 10, 8, 6, 4 (timeout, 4 attempts), 2 (gaps of 2 min); the gap between runs is 600 s.
    Durations are 100, 200, ... 1100 ms; the 8 min query took 3 attempts.
    """
    n, conn = c.now, c.conn
    live = [
        (30, "ok", 100, 1),
        (28, "not_modified", 200, 1),
        (26, "ok", 300, 1),
        (24, "ok", 400, 1),
        (22, "ok", 500, 1),
        (20, "ok", 600, 1),
        (10, "ok", 700, 1),
        (8, "ok", 800, 3),
        (6, "ok", 900, 1),
        (4, "timeout", 1000, 4),
        (2, "ok", 1100, 1),
    ]
    for minutes, outcome, duration, attempts in live:
        add_extraction(conn, n - minutes * MINUTE, outcome=outcome, duration_ms=duration, attempts=attempts)

    # Rows that must not count: a historical load, a gap recovery, and a live query before the window.
    add_extraction(
        conn,
        n - 5 * MINUTE,
        outcome="timeout",
        duration_ms=99999,
        attempts=4,
        source="usgs_catalog",
        purpose="historical_load",
    )
    add_extraction(conn, n - 7 * MINUTE, outcome="http_error", duration_ms=88888, attempts=4, purpose="gap_recovery")
    add_extraction(conn, n - 30 * HOUR, duration_ms=5)

    # Quarantine: one real row in the window, one real row before it, one synthetic in the window.
    add_quarantine(conn, n - 2 * HOUR)
    add_quarantine(conn, n - 30 * HOUR)
    add_quarantine(conn, n - HOUR, is_synthetic=True)

    # Ingestion delay: d1..d3 occurred inside a continuous run, so they count (3, 5 and 2 min).
    for event_id, occurred, ingested in (
        ("d-1", n - 25 * MINUTE, n - 22 * MINUTE),
        ("d-2", n - 9 * MINUTE, n - 4 * MINUTE),
        ("d-3", n - 5 * MINUTE, n - 3 * MINUTE),
    ):
        add_event(conn, event_id, occurred)
        conn.execute("UPDATE core.event_current SET first_ingested_at = %s WHERE event_id = %s", (ingested, event_id))
    # Not counted: between the two runs, after the last query, from the catalog, synthetic.
    excluded = (
        ("d-gap", n - 15 * MINUTE, n - MINUTE, {}),
        ("d-after", n - MINUTE, n, {}),
        ("d-catalog", n - 26 * MINUTE, n - 20 * MINUTE, {"source": "usgs_catalog"}),
        ("synthetic-d", n - 27 * MINUTE, n - 20 * MINUTE, {}),
    )
    for event_id, occurred, ingested, extra in excluded:
        add_event(conn, event_id, occurred, **extra)
        conn.execute("UPDATE core.event_current SET first_ingested_at = %s WHERE event_id = %s", (ingested, event_id))


def build_source(c: Ctx) -> None:
    """View 3: recent period [day - 7 d, day); baseline = 2025 (depth) or the feed before the period.

    Recent feed events (8): r1 M4.5 d10 mww; r2 M5.0 d10 mww (revised); r3 M4.1 d30 mb;
    r4 M4.0 no depth mb; r5 M2.0 d10 ml; r6 no magnitude, depth -2, negative_depth flag;
    r7 M3.0 d5 mb; r9 M3.5 d8 ml at exactly day - 7 d (included).
    Recent catalog: r8 M5.5 d10 (counts for depth only). Baseline feed events (5, all 2025):
    b1 M3.0 ml; b2 no magnitude; b3 M4.5 d10 mww (revised); b4 M4.5 d20 mww; b5 M3.5 d-1 mb flagged.
    Baseline catalog: b6 M5.0 d10.
    """
    d, conn = c.day, c.conn
    add_event(conn, "s-r1", d - 2 * DAY + HOUR, magnitude=4.5, mag_type="mww", depth_km=10.0)
    add_event(conn, "s-r2", d - 3 * DAY, magnitude=5.0, mag_type="mww", depth_km=10.0, revisions=1)
    add_event(conn, "s-r3", d - 4 * DAY, magnitude=4.1, mag_type="mb", depth_km=30.0)
    add_event(conn, "s-r4", d - 5 * DAY, magnitude=4.0, mag_type="mb", depth_km=None)
    add_event(conn, "s-r5", d - 6 * DAY, magnitude=2.0, mag_type="ml", depth_km=10.0)
    add_event(conn, "s-r6", d - 6 * DAY + HOUR, magnitude=None, mag_type=None, depth_km=-2.0, flags=["negative_depth"])
    add_event(conn, "s-r7", d - DAY, magnitude=3.0, mag_type="mb", depth_km=5.0)
    add_event(conn, "s-r9", d - 7 * DAY, magnitude=3.5, mag_type="ml", depth_km=8.0)
    add_event(
        conn, "s-r8", d - 4 * DAY - HOUR, source="usgs_catalog", magnitude=5.5, mag_type="mww", depth_km=10.0, revisions=1
    )

    # Never counted: both synthetic markers, a replay row, and an event exactly at the excluded end.
    add_event(conn, "synthetic-s-1", d - 3 * DAY - HOUR, magnitude=5.0, mag_type="mww", depth_km=10.0)
    add_event(conn, "s-flagged", d - 3 * DAY - 2 * HOUR, magnitude=5.0, mag_type="mww", depth_km=10.0, flags=["synthetic"])
    add_replay_event(conn, "replay-s-1", d - 3 * DAY, c.now)
    add_event(conn, "s-end", d, magnitude=4.2, mag_type="mb", depth_km=10.0)

    ts = datetime.fromisoformat
    add_event(conn, "s-b1", ts("2025-02-01 12:00+00:00"), magnitude=3.0, mag_type="ml", depth_km=10.0)
    add_event(conn, "s-b2", ts("2025-03-01 12:00+00:00"), magnitude=None, mag_type=None, depth_km=10.0)
    add_event(conn, "s-b3", ts("2025-04-01 12:00+00:00"), magnitude=4.5, mag_type="mww", depth_km=10.0, revisions=1)
    add_event(conn, "s-b4", ts("2025-05-01 12:00+00:00"), magnitude=4.5, mag_type="mww", depth_km=20.0)
    add_event(
        conn, "s-b5", ts("2025-06-01 12:00+00:00"), magnitude=3.5, mag_type="mb", depth_km=-1.0, flags=["negative_depth"]
    )
    add_event(
        conn, "s-b6", ts("2025-06-15 12:00+00:00"), source="usgs_catalog", magnitude=5.0, mag_type="mww", depth_km=10.0
    )


@pytest.fixture
def phenomenon(ctx: Ctx) -> Ctx:
    build_phenomenon(ctx)
    return ctx


@pytest.fixture
def pipeline(ctx: Ctx) -> Ctx:
    build_pipeline(ctx)
    return ctx


@pytest.fixture
def source(ctx: Ctx) -> Ctx:
    build_source(ctx)
    return ctx


# ---------------------------------------------------------------------------------------------
# (1) and (2): the file and the form of every query
# ---------------------------------------------------------------------------------------------


def test_query_file_has_the_twenty_two_contract_names() -> None:
    assert set(QUERIES) == set(EXPECTED_NAMES)
    assert len(QUERIES) == 22


@pytest.mark.parametrize("name", EXPECTED_NAMES)
def test_query_block_declares_denominator_and_family(name: str) -> None:
    body = QUERIES[name]
    assert re.search(r"^-- Denominador: \S.*$", body, flags=re.MULTILINE), f"{name} has no Denominador line"
    assert re.search(r"^-- Familia: \S.*$", body, flags=re.MULTILINE), f"{name} has no Familia line"
    assert "replay." not in re.sub(r"--.*", "", body), f"{name} must never read the replay schema"


@pytest.fixture
def everything(ctx: Ctx) -> Ctx:
    """All three datasets committed, so a different connection (the reader) sees them."""
    build_phenomenon(ctx)
    build_pipeline(ctx)
    build_source(ctx)
    ctx.conn.commit()
    return ctx


@pytest.mark.parametrize("name", EXPECTED_NAMES)
def test_every_query_runs_as_reader_in_a_read_only_transaction(
    everything: Ctx, connect: Callable[..., psycopg.Connection], name: str
) -> None:
    reader = connect("reader", autocommit=False)
    reader.read_only = True
    assert scalar(reader, "SHOW transaction_read_only") == "on"
    rows = rows_of(reader, name)
    assert rows, f"{name} returned no rows"
    reader.rollback()


# ---------------------------------------------------------------------------------------------
# (3), (5), (6), (7): view 1
# ---------------------------------------------------------------------------------------------


def real_count(conn: psycopg.Connection, start: datetime, end: datetime, extra: str = "TRUE") -> int:
    """An independent count(*) of real events in [start, end)."""
    return scalar(
        conn,
        f"SELECT count(*) FROM core.event_current WHERE {REAL_EVENT_FILTER} "  # noqa: S608 - fixed text
        f"AND event_time >= %s AND event_time < %s AND ({extra})",
        (start, end),
    )


def test_phenomenon_summary_matches_independent_counts(phenomenon: Ctx) -> None:
    c = phenomenon
    start, end = c.hour - 24 * HOUR, c.hour
    row = one_row(c.conn, "phenomenon-summary")
    assert row["period_start"] == start
    assert row["period_end"] == end
    assert row["events"] == real_count(c.conn, start, end) == 6
    assert row["events_m4"] == real_count(c.conn, start, end, "magnitude >= 4") == 3
    assert row["magnitude_null"] == real_count(c.conn, start, end, "magnitude IS NULL") == 1
    assert row["depth_null"] == real_count(c.conn, start, end, "depth_km IS NULL") == 1
    assert row["no_country"] == real_count(c.conn, start, end, "country_id IS NULL") == 2
    assert num(row["no_country_pct"]) == pytest.approx(33.33)
    assert row["max_magnitude"] == pytest.approx(5.0)
    assert row["max_magnitude_display"] == "5,0"


def test_view_one_invariants(phenomenon: Ctx) -> None:
    conn = phenomenon.conn
    summary = one_row(conn, "phenomenon-summary")
    hourly = rows_of(conn, "phenomenon-hourly")
    by_country = rows_of(conn, "phenomenon-by-country")
    bins = rows_of(conn, "phenomenon-magnitude-bins")
    vs_2025 = one_row(conn, "phenomenon-vs-2025")
    assert sum(r["events"] for r in hourly) == summary["events"]
    assert sum(r["events"] for r in by_country) == summary["events"]
    assert sum(r["events"] for r in bins) + summary["magnitude_null"] == summary["events"]
    assert vs_2025["recent_m4"] == summary["events_m4"]


def test_hourly_windows_are_fixed_hours_with_zeros(phenomenon: Ctx) -> None:
    c = phenomenon
    rows = rows_of(c.conn, "phenomenon-hourly")
    assert len(rows) == 24
    assert rows[0]["window_start"] == c.hour - 24 * HOUR
    assert rows[-1]["window_end"] == c.hour
    assert all(r["window_end"] - r["window_start"] == HOUR for r in rows)
    by_start = {r["window_start"]: r["events"] for r in rows}
    expected_one = {
        c.hour - 24 * HOUR,  # G, the period start
        c.hour - 10 * HOUR,  # E
        c.hour - 6 * HOUR,  # D
        c.hour - 5 * HOUR,  # C
        c.hour - 4 * HOUR,  # A (hour - 3h30)
        c.hour - HOUR,  # B, at the start of the last window
    }
    for start, events in by_start.items():
        assert events == (1 if start in expected_one else 0), start


def test_event_at_the_excluded_end_falls_outside_the_period(phenomenon: Ctx) -> None:
    c = phenomenon
    # p-end occurs at exactly the current hour: not in the period, not in the last window.
    assert one_row(c.conn, "phenomenon-summary")["events"] == 6
    assert rows_of(c.conn, "phenomenon-hourly")[-1]["events"] == 1  # only B
    # p-before is one second before the period start.
    assert rows_of(c.conn, "phenomenon-hourly")[0]["events"] == 1  # only G


def test_by_country_has_no_country_row_and_no_other_row_with_few_countries(phenomenon: Ctx) -> None:
    conn = phenomenon.conn

    def name(country_id: str) -> str:
        return scalar(conn, "SELECT coalesce(name_es, country_id) FROM core.dim_country WHERE country_id = %s", (country_id,))

    rows = rows_of(conn, "phenomenon-by-country")
    assert {r["country"]: r["events"] for r in rows} == {
        name(phenomenon.country_a): 3,
        name(phenomenon.country_b): 1,
        "Sin país asignado": 2,
    }
    no_country = [r for r in rows if r["is_no_country"]]
    assert len(no_country) == 1
    assert no_country[0]["country"] == "Sin país asignado"
    assert not any(r["is_other"] for r in rows)
    assert [r["sort_order"] for r in rows] == sorted(r["sort_order"] for r in rows)


def test_magnitude_bins_are_half_unit_intervals(phenomenon: Ctx) -> None:
    rows = rows_of(phenomenon.conn, "phenomenon-magnitude-bins")
    assert {num(r["bin_from"]): r["events"] for r in rows} == {2.0: 1, 3.0: 1, 4.0: 2, 5.0: 1}
    four = next(r for r in rows if num(r["bin_from"]) == 4.0)
    assert num(four["bin_to"]) == 4.5
    assert four["bin_display"] == "4,0–4,5"


def test_synthetic_and_replay_never_count_in_view_one(phenomenon: Ctx) -> None:
    c = phenomenon
    # Inside the period there are two synthetic events (one per marker, M5.0 and M5.5) and one replay row (M5.0).
    assert one_row(c.conn, "phenomenon-summary")["max_magnitude"] == pytest.approx(5.0)
    assert one_row(c.conn, "phenomenon-summary")["events"] == 6
    bins = {num(r["bin_from"]): r["events"] for r in rows_of(c.conn, "phenomenon-magnitude-bins")}
    assert bins.get(5.0) == 1  # only B
    assert 5.5 not in bins


def test_vs_2025_counts_a_full_year_and_excludes_2026_and_synthetic(phenomenon: Ctx) -> None:
    row = one_row(phenomenon.conn, "phenomenon-vs-2025")
    independent = scalar(
        phenomenon.conn,
        f"SELECT count(*) FROM core.event_current WHERE {REAL_EVENT_FILTER} "  # noqa: S608 - fixed text
        "AND magnitude >= 4 AND event_time >= '2025-01-01+00' AND event_time < '2026-01-01+00'",
    )
    assert row["baseline_events"] == independent == 3
    assert row["baseline_days"] == 365
    assert row["recent_m4"] == 3
    assert num(row["daily_mean"]) == pytest.approx(0.01)
    assert num(row["ratio"]) == pytest.approx(365.0)
    assert row["ratio_display"] == "365,00"


def test_ratio_is_nd_when_there_is_no_real_2025_event(ctx: Ctx) -> None:
    # Only a synthetic 2025 event and a real recent M >= 4 event: the daily mean is zero.
    add_event(ctx.conn, "synthetic-nd-2025", datetime.fromisoformat("2025-05-01 12:00+00:00"), magnitude=6.0)
    add_event(ctx.conn, "nd-recent", ctx.hour - 2 * HOUR, magnitude=4.5)
    row = one_row(ctx.conn, "phenomenon-vs-2025")
    assert row["baseline_events"] == 0
    assert row["recent_m4"] == 1
    assert row["ratio"] is None
    assert row["ratio_display"] == "ND"


def test_summary_without_events_is_nd_not_zero(ctx: Ctx) -> None:
    row = one_row(ctx.conn, "phenomenon-summary")
    assert row["events"] == 0
    assert row["max_magnitude"] is None
    assert row["max_magnitude_display"] == "ND"
    assert row["no_country_pct"] is None
    hourly = rows_of(ctx.conn, "phenomenon-hourly")
    assert len(hourly) == 24
    assert sum(r["events"] for r in hourly) == 0
    assert [r["country"] for r in rows_of(ctx.conn, "phenomenon-by-country")] == ["Sin país asignado"]


# ---------------------------------------------------------------------------------------------
# (4), (5), (6), (9), (10): view 2
# ---------------------------------------------------------------------------------------------


def test_freshness_uses_the_latest_correct_live_query(pipeline: Ctx) -> None:
    row = one_row(pipeline.conn, "pipeline-freshness")
    assert row["last_ok_at"] == pipeline.now - 2 * MINUTE  # the 4 min timeout and the other purposes do not count
    assert row["age_seconds"] == 120
    assert row["target_seconds"] == 180
    assert row["meets"] is True


def test_freshness_fails_when_the_last_correct_query_is_old(pipeline: Ctx) -> None:
    pipeline.conn.execute(
        "UPDATE core.extraction SET requested_at = requested_at - interval '1 hour' WHERE requested_at > %s",
        (pipeline.now - 3 * MINUTE,),
    )
    row = one_row(pipeline.conn, "pipeline-freshness")
    assert row["age_seconds"] == 360  # the 2 min query moved back an hour; the 6 min one is now the latest ok
    assert row["meets"] is False


def test_cycles_match_an_independent_count(pipeline: Ctx) -> None:
    c = pipeline
    start = c.hour - 23 * HOUR
    row = one_row(c.conn, "pipeline-cycles")
    independent = scalar(
        c.conn,
        "SELECT count(*) FROM core.extraction WHERE source = 'usgs_feed' AND purpose = 'live' "
        "AND requested_at >= %s AND requested_at < %s",
        (start, c.now),
    )
    assert row["window_start"] == start
    assert row["window_end"] == c.now
    assert row["registered"] == independent == 11
    expected = (c.now - start).total_seconds() / 60
    assert num(row["expected"]) == pytest.approx(expected, abs=0.01)
    assert num(row["pct"]) == pytest.approx(100 * 11 / expected, abs=0.01)
    assert row["interval_seconds"] == 60
    assert row["target_pct"] == 95
    assert row["meets"] is False  # 11 queries against more than a day of expected ones


def test_cycles_hourly_invariants(pipeline: Ctx) -> None:
    c = pipeline
    cycles = one_row(c.conn, "pipeline-cycles")
    hourly = rows_of(c.conn, "pipeline-cycles-hourly")
    assert len(hourly) == 24
    assert sum(r["registered"] for r in hourly) == cycles["registered"]
    assert sum(num(r["expected"]) for r in hourly) == pytest.approx(num(cycles["expected"]), abs=0.2)
    assert [r["is_partial"] for r in hourly] == [False] * 23 + [True]
    assert hourly[0]["window_start"] == c.hour - 23 * HOUR
    assert hourly[-1]["window_start"] == c.hour
    assert hourly[-1]["window_end"] == c.now
    assert all(num(r["expected"]) == pytest.approx(60.0) for r in hourly[:-1])


def test_failures_count_only_live_feed_errors(pipeline: Ctx) -> None:
    row = one_row(pipeline.conn, "pipeline-failures")
    # One live timeout; the historical load and the gap recovery errors do not count; not_modified is correct.
    assert row["definitive_failures"] == 1
    assert row["by_outcome_display"] == "timeout: 1"
    assert row["target"] == 0
    assert row["meets"] is False


def test_request_duration_percentiles_over_live_queries(pipeline: Ctx) -> None:
    row = one_row(pipeline.conn, "pipeline-request-duration")
    assert row["requests"] == 11  # 99999, 88888 and the query before the window are not included
    assert num(row["p50_ms"]) == 600
    assert num(row["p95_ms"]) == 1050
    assert row["target_ms"] == 30000
    assert row["meets"] is True


def test_retries_are_the_mean_attempts_of_live_queries(pipeline: Ctx) -> None:
    row = one_row(pipeline.conn, "pipeline-retries")
    assert row["cycles"] == 11
    assert num(row["mean_attempts"]) == pytest.approx(16 / 11, abs=0.01)
    assert num(row["target"]) == pytest.approx(1.1)
    assert row["meets"] is False


def test_new_quarantine_counts_real_rows_in_the_window(pipeline: Ctx) -> None:
    row = one_row(pipeline.conn, "pipeline-new-quarantine")
    independent = scalar(
        pipeline.conn,
        "SELECT count(*) FROM core.quarantine WHERE NOT is_synthetic AND quarantined_at >= %s AND quarantined_at < %s",
        (pipeline.hour - 23 * HOUR, pipeline.now),
    )
    assert row["rows"] == independent == 1
    assert row["target"] == 0
    assert row["meets"] is False


def test_ingestion_delay_only_counts_events_inside_a_continuous_run(pipeline: Ctx) -> None:
    row = one_row(pipeline.conn, "pipeline-ingestion-delay")
    # d-1 (3 min), d-2 (5 min) and d-3 (2 min). Not counted: between the runs, after the last query,
    # catalog source and synthetic. Counting the gap event (14 min) would move the median to 4 min.
    assert row["events"] == 3
    assert row["runs"] == 2
    assert num(row["median_minutes"]) == pytest.approx(3.0)
    assert row["target_minutes"] == 5
    assert row["meets"] is True


def test_ingestion_delay_does_not_meet_with_a_slow_median(pipeline: Ctx) -> None:
    pipeline.conn.execute(
        "UPDATE core.event_current SET first_ingested_at = event_time + interval '10 minutes' "
        "WHERE event_id IN ('d-1', 'd-2', 'd-3')"
    )
    row = one_row(pipeline.conn, "pipeline-ingestion-delay")
    assert num(row["median_minutes"]) == pytest.approx(10.0)
    assert row["meets"] is False


def test_meets_is_null_without_data_in_the_window(ctx: Ctx) -> None:
    conn = ctx.conn
    assert one_row(conn, "pipeline-freshness")["last_ok_at"] is None
    assert one_row(conn, "pipeline-freshness")["meets"] is None
    request_duration = one_row(conn, "pipeline-request-duration")
    assert request_duration["requests"] == 0
    assert request_duration["meets"] is None
    retries = one_row(conn, "pipeline-retries")
    assert retries["cycles"] == 0
    assert retries["meets"] is None
    delay = one_row(conn, "pipeline-ingestion-delay")
    assert delay["events"] == 0
    assert delay["median_minutes"] is None
    assert delay["meets"] is None
    # No registered query is a real shortfall, never "meets".
    cycles = one_row(conn, "pipeline-cycles")
    assert cycles["registered"] == 0
    assert num(cycles["pct"]) == 0
    assert cycles["meets"] is not True
    assert one_row(conn, "pipeline-failures")["definitive_failures"] == 0
    assert one_row(conn, "pipeline-new-quarantine")["rows"] == 0


# ---------------------------------------------------------------------------------------------
# (5), (6), (11): view 3
# ---------------------------------------------------------------------------------------------


def test_depth_10km_compares_with_2025_using_the_same_filter(source: Ctx) -> None:
    c = source
    row = one_row(c.conn, "source-depth-10km")
    assert row["recent_start"] == c.day - 7 * DAY
    assert row["recent_end"] == c.day
    recent_filter = "magnitude >= 4 AND depth_km IS NOT NULL"
    assert row["recent_events"] == real_count(c.conn, c.day - 7 * DAY, c.day, recent_filter) == 4
    assert row["recent_10km"] == real_count(c.conn, c.day - 7 * DAY, c.day, "magnitude >= 4 AND depth_km = 10") == 3
    assert num(row["recent_pct"]) == pytest.approx(75.0)
    assert row["depth_null"] == 1  # s-r4 has M4.0 and no depth, outside the denominator
    assert row["baseline_year"] == 2025
    assert row["baseline_events"] == 3
    assert row["baseline_10km"] == 2
    assert num(row["baseline_pct"]) == pytest.approx(66.67)


def test_missing_magnitude_is_feed_only_with_baseline_before_the_period(source: Ctx) -> None:
    row = one_row(source.conn, "source-missing-magnitude")
    assert (row["recent_events"], row["recent_null"]) == (8, 1)
    assert (row["baseline_events"], row["baseline_null"]) == (5, 1)
    assert num(row["recent_pct"]) == pytest.approx(12.5)
    assert num(row["baseline_pct"]) == pytest.approx(20.0)


def test_revised_counts_events_with_more_than_one_version(source: Ctx) -> None:
    row = one_row(source.conn, "source-revised")
    # s-r2 and s-b3 have two versions; the revised catalog event s-r8 is not feed.
    assert (row["recent_events"], row["recent_revised"]) == (8, 1)
    assert (row["baseline_events"], row["baseline_revised"]) == (5, 1)
    assert num(row["recent_pct"]) == pytest.approx(12.5)
    assert num(row["baseline_pct"]) == pytest.approx(20.0)


def test_negative_depth_counts_the_flag_not_the_value(source: Ctx) -> None:
    row = one_row(source.conn, "source-negative-depth")
    assert (row["recent_events"], row["recent_flagged"]) == (8, 1)
    assert (row["baseline_events"], row["baseline_flagged"]) == (5, 1)
    assert num(row["recent_pct"]) == pytest.approx(12.5)
    assert num(row["baseline_pct"]) == pytest.approx(20.0)


def test_mag_types_percentages(source: Ctx) -> None:
    rows = rows_of(source.conn, "source-mag-types")
    by_type = {r["mag_type"]: r for r in rows}
    assert set(by_type) == {"mww", "mb", "ml"}  # every type is at least 1 %: nothing goes to "otros"
    assert (by_type["mww"]["recent_events"], by_type["mb"]["recent_events"], by_type["ml"]["recent_events"]) == (2, 3, 2)
    assert (by_type["mww"]["baseline_events"], by_type["mb"]["baseline_events"], by_type["ml"]["baseline_events"]) == (
        2,
        1,
        1,
    )
    assert sum(num(r["recent_pct"]) for r in rows) == pytest.approx(100.0, abs=0.05)
    assert sum(num(r["baseline_pct"]) for r in rows) == pytest.approx(100.0, abs=0.05)
    assert rows[0]["mag_type"] == "mb"  # ordered by recent events


def test_depth_10km_by_magnitude_band_matches_independent_counts(source: Ctx) -> None:
    conn = source.conn
    rows = rows_of(conn, "source-depth-10km-by-magnitude")
    assert [r["sort_order"] for r in rows] == [1, 2, 3]
    bands = [(None, 2.5), (2.5, 4.0), (4.0, None)]
    for row, (low, high) in zip(rows, bands, strict=True):
        extra = "magnitude IS NOT NULL AND depth_km IS NOT NULL"
        if low is not None:
            extra += f" AND magnitude >= {low}"
        if high is not None:
            extra += f" AND magnitude < {high}"
        total = scalar(conn, f"SELECT count(*) FROM core.event_current WHERE {REAL_EVENT_FILTER} AND {extra}")  # noqa: S608
        ten = scalar(
            conn,
            f"SELECT count(*) FROM core.event_current WHERE {REAL_EVENT_FILTER} AND {extra} AND depth_km = 10",  # noqa: S608
        )
        assert row["events"] == total
        assert total > 0
        assert num(row["pct_10km"]) == pytest.approx(round(100 * ten / total, 2))


@pytest.mark.parametrize(
    "name",
    ["source-depth-10km", "source-missing-magnitude", "source-revised", "source-negative-depth"],
)
def test_diff_pp_is_recent_minus_baseline(source: Ctx, name: str) -> None:
    row = one_row(source.conn, name)
    assert row["diff_pp"] == row["recent_pct"] - row["baseline_pct"]


def test_view_three_ignores_synthetic_replay_and_the_excluded_end(source: Ctx) -> None:
    # The synthetic events and s-end (exactly at the excluded end) would change every figure above:
    # recent feed events stay 8 and the M >= 4 recent events with depth stay 4.
    assert one_row(source.conn, "source-missing-magnitude")["recent_events"] == 8
    assert one_row(source.conn, "source-depth-10km")["recent_events"] == 4
    assert one_row(source.conn, "source-negative-depth")["recent_events"] == 8


# ---------------------------------------------------------------------------------------------
# (12): the targets match the default configuration
# ---------------------------------------------------------------------------------------------


def test_targets_match_default_configuration(ctx: Ctx) -> None:
    text = COMPOSE_YAML.read_text(encoding="utf-8")
    block = re.search(r"^  producer:\n(.*?)(?=^  [A-Za-z0-9_-]+:\n)", text, flags=re.MULTILINE | re.DOTALL)
    assert block is not None, "producer service not found in compose.yaml"
    producer = block.group(1)

    def default(variable: str) -> int:
        match = re.search(rf"{variable}: \$\{{{variable}:-(\d+)\}}", producer)
        assert match is not None, f"{variable} default not found in the producer service"
        return int(match.group(1))

    max_age_match = re.search(r'"--max-age",\s*"(\d+)"', producer)
    assert max_age_match is not None, "producer healthcheck --max-age not found"
    max_age = int(max_age_match.group(1))

    interval, timeout, attempts = (
        default("PRODUCER_INTERVAL_SECONDS"),
        default("USGS_TIMEOUT_SECONDS"),
        default("USGS_MAX_ATTEMPTS"),
    )

    conn = ctx.conn
    assert one_row(conn, "pipeline-cycles")["interval_seconds"] == interval
    assert rows_of(conn, "pipeline-cycles-hourly")[0]["expected"] == 60 * 60 / interval
    assert one_row(conn, "pipeline-request-duration")["target_ms"] / 1000 == timeout
    assert one_row(conn, "pipeline-freshness")["target_seconds"] == max_age

    failures_source = one_row(conn, "pipeline-failures")["target_source"]
    assert f"USGS_MAX_ATTEMPTS = {attempts}" in failures_source
    gap = re.search(r"interval '(\d+) seconds'", QUERIES["pipeline-ingestion-delay"])
    assert gap is not None
    assert int(gap.group(1)) == max_age, "the continuous-run gap must equal the producer health check age"


# ---------------------------------------------------------------------------------------------
# Spec 018 (T009): the optional dash.* session parameters
#
# Every expected number comes from a direct count(*) on core.event_current (count_events), never
# from the text of the queries. The parameters are set with set_config(..., false) on the test
# connection, so they stay for the rest of that connection's transaction.
# ---------------------------------------------------------------------------------------------

NO_COUNTRY = "__none__"
NO_COUNTRY_LABEL = "Sin país asignado"
UTC = timezone.utc
YEAR_2025 = (datetime(2025, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC))
MAGNITUDE_KEYS = ("min_mag", "mag_lo", "mag_hi")

Case = dict[str, Any]


def set_dash(conn: psycopg.Connection, case: Case) -> None:
    """Set every dash.* variable from a case; a missing key is set to the empty text ('no filter')."""
    sel = case.get("sel")
    values = {
        "window_hours": case.get("window_hours"),
        "window_end": case.get("window_end"),
        "min_mag": case.get("min_mag"),
        "country": case.get("country"),
        "sel_start": sel[0] if sel else None,
        "sel_end": sel[1] if sel else None,
        "mag_lo": case.get("mag_lo"),
        "mag_hi": case.get("mag_hi"),
    }
    for name, value in values.items():
        if value is None:
            text = ""
        elif isinstance(value, datetime):
            text = value.isoformat()
        else:
            text = str(value)
        conn.execute("SELECT set_config(%s, %s, false)", (f"dash.{name}", text))


def period_of(c: Ctx, case: Case) -> tuple[datetime, datetime]:
    """The period the contract promises: the end defaults to the hour (24 h) or to the day (7 and 30 days)."""
    hours = case.get("window_hours", 24)
    end = case.get("window_end") or (c.hour if hours == 24 else c.day)
    return end - timedelta(hours=hours), end


def count_events(
    conn: psycopg.Connection,
    start: datetime,
    end: datetime,
    case: Case,
    *,
    ignore: tuple[str, ...] = (),
    extra: tuple[str, tuple[Any, ...]] = ("TRUE", ()),
) -> int:
    """Independent count(*) of real events in [start, end) with the case's filters.

    `ignore` drops one dimension ("country", "interval" or "sel"). A NULL magnitude never passes a
    magnitude comparison, exactly as the contract says.
    """
    clauses = [REAL_EVENT_FILTER, "event_time >= %s", "event_time < %s"]
    args: list[Any] = [start, end]
    country = case.get("country")
    if country is not None and "country" not in ignore:
        if country == NO_COUNTRY:
            clauses.append("country_id IS NULL")
        else:
            clauses.append("country_id = %s")
            args.append(country)
    if case.get("min_mag") is not None:
        clauses.append("magnitude >= %s")
        args.append(case["min_mag"])
    if "interval" not in ignore:
        if case.get("mag_lo") is not None:
            clauses.append("magnitude >= %s")
            args.append(case["mag_lo"])
        if case.get("mag_hi") is not None:
            clauses.append("magnitude < %s")
            args.append(case["mag_hi"])
    if case.get("sel") is not None and "sel" not in ignore:
        clauses.append("event_time >= %s AND event_time < %s")
        args.extend(case["sel"])
    clauses.append(f"({extra[0]})")
    args.extend(extra[1])
    statement = "SELECT count(*) FROM core.event_current WHERE " + " AND ".join(clauses)  # noqa: S608 - fixed text
    return scalar(conn, statement, tuple(args))


def without_magnitude(case: Case) -> Case:
    return {key: value for key, value in case.items() if key not in MAGNITUDE_KEYS}


def country_label(conn: psycopg.Connection, country_id: str) -> str:
    return scalar(conn, "SELECT coalesce(name_es, country_id) FROM core.dim_country WHERE country_id = %s", (country_id,))


# (event id, offset before the start of the current hour, magnitude, country key). All inside [hour - 24 h, hour).
FILTER_EVENTS: list[tuple[str, timedelta, float | None, str | None]] = [
    ("f-01", 90 * MINUTE, 2.0, "a"),
    ("f-02", HOUR, 3.0, "a"),
    ("f-03", 2 * HOUR, 4.0, "a"),
    ("f-04", 130 * MINUTE, 4.5, "b"),
    ("f-05", 3 * HOUR, 5.0, "b"),
    ("f-06", 5 * HOUR, 4.0, None),
    ("f-07", 270 * MINUTE, 2.4, None),
    ("f-08", 7 * HOUR, None, "a"),  # no magnitude
    ("f-09", 7 * HOUR, None, None),  # no magnitude, no country (and no depth)
    ("f-10", 20 * HOUR, 3.5, "b"),
    ("f-11", 1230 * MINUTE, 4.9, "a"),
    ("f-12", 24 * HOUR, 2.5, "b"),  # exactly the period start: included
    ("f-13", 12 * HOUR, 3.99, "a"),
]


def build_filter_data(c: Ctx) -> None:
    """13 real events in the default 24 h period (6 of country A, 4 of B, 3 without country, 2 without
    magnitude), plus outside events, synthetic events, a replay row and a 2025 baseline."""
    countries = {"a": c.country_a, "b": c.country_b, None: None}
    conn, h = c.conn, c.hour
    for event_id, offset, magnitude, key in FILTER_EVENTS:
        add_event(
            conn,
            event_id,
            h - offset,
            magnitude=magnitude,
            mag_type=None if magnitude is None else "ml",
            depth_km=None if event_id == "f-09" else 10.0,
            country_id=countries[key],
        )
    # Only visible when the end of the window moves back by 5 hours.
    add_event(conn, "f-old", h - 28 * HOUR, magnitude=3.0, country_id=c.country_a)
    add_event(conn, "f-edge", h - 29 * HOUR, magnitude=4.0, country_id=c.country_b)
    # Never counted: the excluded end, both synthetic markers, a replay row.
    add_event(conn, "f-end", h, magnitude=4.5, country_id=c.country_a)
    add_event(conn, "synthetic-f-1", h - 2 * HOUR, magnitude=5.5, country_id=c.country_a)
    add_event(conn, "f-flagged", h - 2 * HOUR, magnitude=5.6, country_id=c.country_a, flags=["synthetic"])
    add_replay_event(conn, "replay-f-1", h - 2 * HOUR, c.now)
    build_2025_data(c)


def build_2025_data(c: Ctx) -> None:
    """2025 baseline with M >= 4: A has 2, no country has 2, B has none (its only candidate is 2026)."""
    conn = c.conn
    ts = datetime.fromisoformat
    add_event(conn, "y-1", ts("2025-03-01 12:00+00:00"), source="usgs_catalog", magnitude=5.0, country_id=c.country_a)
    add_event(conn, "y-2", ts("2025-04-01 12:00+00:00"), source="usgs_catalog", magnitude=4.0, country_id=c.country_a)
    add_event(conn, "y-3", ts("2025-05-01 12:00+00:00"), source="usgs_catalog", magnitude=4.6)
    add_event(conn, "y-4", ts("2025-12-31 23:59:59+00:00"), magnitude=4.2)
    add_event(conn, "y-low", ts("2025-08-01 12:00+00:00"), source="usgs_catalog", magnitude=3.9, country_id=c.country_a)
    add_event(conn, "synthetic-y-1", ts("2025-09-01 12:00+00:00"), magnitude=7.0, country_id=c.country_a)
    add_event(conn, "y-2026", ts("2026-01-01 00:00:00+00:00"), source="usgs_catalog", magnitude=5.0, country_id=c.country_b)


@pytest.fixture
def filtered(ctx: Ctx) -> Ctx:
    build_filter_data(ctx)
    return ctx


CASES: dict[str, Callable[[Ctx], Case]] = {
    "no-filters": lambda c: {},
    "min-mag-4": lambda c: {"min_mag": 4.0},
    "min-mag-2.5": lambda c: {"min_mag": 2.5},
    "country-a": lambda c: {"country": c.country_a},
    "country-b": lambda c: {"country": c.country_b},
    "no-country": lambda c: {"country": NO_COUNTRY},
    "interval": lambda c: {"mag_lo": 3.0, "mag_hi": 4.5},
    "interval-open-below": lambda c: {"mag_hi": 3.0},
    "interval-open-above": lambda c: {"mag_lo": 4.5},
    "hour-selection": lambda c: {"sel": (c.hour - 5 * HOUR, c.hour - 4 * HOUR)},
    "country-a-min-mag": lambda c: {"country": c.country_a, "min_mag": 3.0},
    "no-country-interval": lambda c: {"country": NO_COUNTRY, "mag_lo": 2.0, "mag_hi": 4.5},
    "min-mag-and-interval": lambda c: {"min_mag": 4.0, "mag_lo": 3.0, "mag_hi": 4.5},
    "country-b-min-mag-selection": lambda c: {
        "country": c.country_b,
        "min_mag": 2.5,
        "sel": (c.hour - 8 * HOUR, c.hour - HOUR),
    },
    "everything": lambda c: {
        "country": c.country_b,
        "min_mag": 3.0,
        "mag_lo": 3.0,
        "mag_hi": 5.0,
        "sel": (c.hour - 24 * HOUR, c.hour - 2 * HOUR),
    },
    "nothing-matches": lambda c: {"country": c.country_a, "mag_lo": 6.0, "mag_hi": 7.0},
}
CASE_IDS = list(CASES)


def apply_case(c: Ctx, case_name: str) -> tuple[Case, datetime, datetime]:
    case = CASES[case_name](c)
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    return case, start, end


# --- defaults ---------------------------------------------------------------------------------


def test_empty_text_parameters_give_the_same_results_as_unset_ones(filtered: Ctx) -> None:
    names = [
        "phenomenon-summary",
        "phenomenon-vs-2025",
        "phenomenon-hourly",
        "phenomenon-daily",
        "phenomenon-by-country",
        "phenomenon-magnitude-bins",
    ]
    unset = {name: rows_of(filtered.conn, name) for name in names}
    set_dash(filtered.conn, {})  # every variable becomes ''
    assert {name: rows_of(filtered.conn, name) for name in names} == unset


def test_parameters_do_not_change_the_fixed_window_queries(ctx: Ctx) -> None:
    build_filter_data(ctx)
    build_pipeline(ctx)
    build_source(ctx)
    fixed = [name for name in EXPECTED_NAMES if name.startswith(("pipeline-", "source-"))]
    before = {name: rows_of(ctx.conn, name) for name in fixed}
    set_dash(
        ctx.conn,
        {"window_hours": 720, "min_mag": 6.0, "country": NO_COUNTRY, "sel": (ctx.hour - HOUR, ctx.hour), "mag_lo": 1.0},
    )
    assert {name: rows_of(ctx.conn, name) for name in fixed} == before


@pytest.mark.parametrize(
    ("variable", "value"),
    [("min_mag", "abc"), ("window_hours", "abc"), ("window_end", "abc"), ("mag_lo", "abc"), ("sel_start", "abc")],
)
def test_a_value_of_the_wrong_type_fails_instead_of_falling_back(ctx: Ctx, variable: str, value: str) -> None:
    ctx.conn.execute("SELECT set_config(%s, %s, false)", (f"dash.{variable}", value))
    with pytest.raises(psycopg.errors.DataError):
        rows_of(ctx.conn, "phenomenon-summary")


# --- phenomenon-summary -----------------------------------------------------------------------


@pytest.mark.parametrize("case_name", CASE_IDS)
def test_summary_matches_independent_counts_for_every_filter_combination(filtered: Ctx, case_name: str) -> None:
    c = filtered
    case, start, end = apply_case(c, case_name)
    row = one_row(c.conn, "phenomenon-summary")
    assert (row["period_start"], row["period_end"]) == (start, end)
    events = count_events(c.conn, start, end, case)
    assert row["events"] == events
    assert row["events_m4"] == count_events(c.conn, start, end, case, extra=("magnitude >= 4", ()))
    # An event without magnitude is counted apart, and no magnitude filter applies to that count.
    assert row["magnitude_null"] == count_events(
        c.conn, start, end, without_magnitude(case), extra=("magnitude IS NULL", ())
    )
    assert row["no_country"] == count_events(c.conn, start, end, case, extra=("country_id IS NULL", ()))
    assert row["depth_null"] == count_events(c.conn, start, end, case, extra=("depth_km IS NULL", ()))
    if events == 0:
        assert row["max_magnitude"] is None
        assert row["max_magnitude_display"] == "ND"
        assert row["no_country_pct"] is None
    else:
        biggest = row["max_magnitude"]
        assert count_events(c.conn, start, end, case, extra=("magnitude > %s", (biggest,))) == 0
        assert count_events(c.conn, start, end, case, extra=("magnitude = %s", (biggest,))) >= 1


def test_summary_known_numbers_for_simple_filters(filtered: Ctx) -> None:
    c = filtered
    known = {
        # name: (events, events_m4, magnitude_null)
        "no-filters": (13, 5, 2),
        "min-mag-4": (5, 5, 2),
        "country-a": (6, 2, 1),
        "country-b": (4, 2, 0),
        "no-country": (3, 1, 1),
        "interval": (5, 2, 2),
        "min-mag-2.5": (9, 5, 2),
        "hour-selection": (2, 1, 0),
    }
    for name, (events, events_m4, magnitude_null) in known.items():
        set_dash(c.conn, CASES[name](c))
        row = one_row(c.conn, "phenomenon-summary")
        assert (row["events"], row["events_m4"], row["magnitude_null"]) == (events, events_m4, magnitude_null), name


def test_events_without_magnitude_pass_no_magnitude_filter_but_stay_in_the_null_count(filtered: Ctx) -> None:
    c = filtered
    start, end = c.hour - 24 * HOUR, c.hour
    assert one_row(c.conn, "phenomenon-summary")["events"] == 13  # unfiltered: the 2 without magnitude count
    for case in ({"min_mag": 0.0}, {"mag_lo": 0.0}, {"mag_hi": 99.0}):
        set_dash(c.conn, case)
        row = one_row(c.conn, "phenomenon-summary")
        assert row["events"] == 11, case  # not 13: a NULL magnitude is neither >= 0 nor < 99
        assert row["magnitude_null"] == 2, case
        assert sum(r["events"] for r in rows_of(c.conn, "phenomenon-hourly")) == 11
        assert sum(r["events"] for r in rows_of(c.conn, "phenomenon-by-country")) == 11
    # A NULL magnitude is never filled with 0: it does not enter the interval [0, 0.5).
    set_dash(c.conn, {"mag_lo": 0.0, "mag_hi": 0.5})
    assert one_row(c.conn, "phenomenon-summary")["events"] == 0
    assert one_row(c.conn, "phenomenon-summary")["magnitude_null"] == 2
    assert count_events(c.conn, start, end, {}, extra=("magnitude IS NULL", ())) == 2


# --- the six invariants -----------------------------------------------------------------------


@pytest.mark.parametrize("case_name", CASE_IDS)
def test_hourly_sums_to_the_count_without_the_window_selection(filtered: Ctx, case_name: str) -> None:
    c = filtered
    case, start, end = apply_case(c, case_name)  # invariant 3
    rows = rows_of(c.conn, "phenomenon-hourly")
    assert len(rows) == 24
    assert rows[0]["window_start"] == start
    assert rows[-1]["window_end"] == end
    for row in rows:
        assert row["window_end"] - row["window_start"] == HOUR
        assert row["events"] == count_events(c.conn, row["window_start"], row["window_end"], case, ignore=("sel",))
    assert sum(r["events"] for r in rows) == count_events(c.conn, start, end, case, ignore=("sel",))


def test_hourly_ignores_the_window_selection_that_summary_applies(filtered: Ctx) -> None:
    c = filtered
    set_dash(c.conn, CASES["hour-selection"](c))
    assert one_row(c.conn, "phenomenon-summary")["events"] == 2
    assert sum(r["events"] for r in rows_of(c.conn, "phenomenon-hourly")) == 13


@pytest.mark.parametrize("case_name", CASE_IDS)
def test_by_country_sums_to_the_count_without_the_country_filter(filtered: Ctx, case_name: str) -> None:
    c = filtered
    case, start, end = apply_case(c, case_name)  # invariant 4
    bars = {r["country"]: r["events"] for r in rows_of(c.conn, "phenomenon-by-country")}
    assert NO_COUNTRY_LABEL in bars  # always present, possibly with 0
    assert sum(bars.values()) == count_events(c.conn, start, end, case, ignore=("country",))
    expected = {
        country_label(c.conn, c.country_a): count_events(c.conn, start, end, {**case, "country": c.country_a}),
        country_label(c.conn, c.country_b): count_events(c.conn, start, end, {**case, "country": c.country_b}),
        NO_COUNTRY_LABEL: count_events(c.conn, start, end, {**case, "country": NO_COUNTRY}),
    }
    assert bars == {label: n for label, n in expected.items() if n or label == NO_COUNTRY_LABEL}


@pytest.mark.parametrize("case_name", CASE_IDS)
def test_bins_sum_to_the_count_without_the_interval_and_with_known_magnitude(filtered: Ctx, case_name: str) -> None:
    c = filtered
    case, start, end = apply_case(c, case_name)  # invariant 5
    rows = rows_of(c.conn, "phenomenon-magnitude-bins")
    known = ("magnitude IS NOT NULL", ())
    assert sum(r["events"] for r in rows) == count_events(c.conn, start, end, case, ignore=("interval",), extra=known)
    for row in rows:
        low, high = num(row["bin_from"]), num(row["bin_to"])
        assert high - low == pytest.approx(0.5)
        in_bin = ("magnitude >= %s AND magnitude < %s", (low, high))
        assert row["events"] == count_events(c.conn, start, end, case, ignore=("interval",), extra=in_bin)
    assert [num(r["bin_from"]) for r in rows] == sorted(num(r["bin_from"]) for r in rows)
    summary = one_row(c.conn, "phenomenon-summary")
    # With a magnitude filter the known-magnitude sum plus the null count is not the total: expected.
    if case.get("min_mag") is None and case.get("mag_lo") is None and case.get("mag_hi") is None:
        assert sum(r["events"] for r in rows) + summary["magnitude_null"] == summary["events"]


def test_a_minimum_magnitude_removes_the_lower_bins_but_an_interval_does_not(filtered: Ctx) -> None:
    c = filtered
    set_dash(c.conn, {"min_mag": 4.0})
    assert min(num(r["bin_from"]) for r in rows_of(c.conn, "phenomenon-magnitude-bins")) == 4.0
    set_dash(c.conn, {"mag_lo": 4.0, "mag_hi": 4.5})  # the chart that was clicked still shows every bin
    bins = {num(r["bin_from"]): r["events"] for r in rows_of(c.conn, "phenomenon-magnitude-bins")}
    set_dash(c.conn, {})
    unfiltered = {num(r["bin_from"]): r["events"] for r in rows_of(c.conn, "phenomenon-magnitude-bins")}
    assert bins == unfiltered
    assert min(unfiltered) == 2.0


COUNTRY_SELECTIONS = ["a", "b", "none"]
OTHER_FILTERS: dict[str, Callable[[Ctx], Case]] = {
    "plain": lambda c: {},
    "min-mag": lambda c: {"min_mag": 3.0},
    "interval-and-selection": lambda c: {"mag_lo": 3.0, "mag_hi": 5.0, "sel": (c.hour - 8 * HOUR, c.hour - HOUR)},
}


@pytest.mark.parametrize("others", list(OTHER_FILTERS))
@pytest.mark.parametrize("which", COUNTRY_SELECTIONS)
def test_selected_country_gives_the_same_number_as_its_bar(filtered: Ctx, which: str, others: str) -> None:
    c = filtered  # invariant 6
    country = {"a": c.country_a, "b": c.country_b, "none": NO_COUNTRY}[which]
    label = NO_COUNTRY_LABEL if which == "none" else country_label(c.conn, country)
    case = {**OTHER_FILTERS[others](c), "country": country}
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    bars = {r["country"]: r["events"] for r in rows_of(c.conn, "phenomenon-by-country")}
    summary = one_row(c.conn, "phenomenon-summary")
    assert summary["events"] == bars[label] == count_events(c.conn, start, end, case)


def test_filtering_by_country_keeps_every_country_in_the_country_chart(filtered: Ctx) -> None:
    c = filtered
    set_dash(c.conn, {"country": c.country_a})
    bars = {r["country"]: r["events"] for r in rows_of(c.conn, "phenomenon-by-country")}
    assert bars == {country_label(c.conn, c.country_a): 6, country_label(c.conn, c.country_b): 4, NO_COUNTRY_LABEL: 3}


# --- phenomenon-vs-2025 -----------------------------------------------------------------------

VS_CASES = [*CASE_IDS]


@pytest.mark.parametrize("case_name", VS_CASES)
def test_vs_2025_matches_independent_counts(filtered: Ctx, case_name: str) -> None:
    c = filtered
    case, start, end = apply_case(c, case_name)
    row = one_row(c.conn, "phenomenon-vs-2025")
    # The M >= 4 threshold is fixed; a higher minimum magnitude applies as well. The window selection
    # narrows the recent period and never the 2025 reference.
    at_least_4 = ("magnitude >= %s", (4.0,))
    recent = count_events(c.conn, start, end, case, extra=at_least_4)
    baseline = count_events(c.conn, *YEAR_2025, case, ignore=("sel",), extra=at_least_4)
    assert (row["recent_start"], row["recent_end"]) == (start, end)
    assert row["recent_m4"] == recent
    assert row["baseline_events"] == baseline
    assert row["baseline_days"] == 365
    assert num(row["daily_mean"]) == pytest.approx(baseline / 365, abs=0.005)
    if case.get("sel") is not None:
        assert row["ratio"] is None
        assert row["ratio_display"] == "no disponible"
    elif baseline == 0:
        assert row["ratio"] is None
        assert row["ratio_display"] == "ND"
    else:
        expected = recent / (baseline / 365)
        assert num(row["ratio"]) == pytest.approx(expected, abs=0.01)
        assert float(row["ratio_display"].replace(",", ".")) == pytest.approx(expected, abs=0.01)


def test_vs_2025_known_numbers_and_the_country_in_filters_display(filtered: Ctx) -> None:
    c = filtered
    row = one_row(c.conn, "phenomenon-vs-2025")
    assert (row["recent_m4"], row["baseline_events"]) == (5, 4)
    assert num(row["ratio"]) == pytest.approx(456.25)
    assert row["ratio_display"] == "456,25"
    assert row["filters_display"].endswith("todo el mundo")
    assert row["filters_display"].startswith("Magnitud ≥ 4")
    set_dash(c.conn, {"country": c.country_a})
    row = one_row(c.conn, "phenomenon-vs-2025")
    assert row["filters_display"].endswith(f"país {c.country_a}")
    assert (row["recent_m4"], row["baseline_events"]) == (2, 2)  # f-03 and f-11; y-1 and y-2 (not y-low, not synthetic)
    set_dash(c.conn, {"country": NO_COUNTRY})
    assert one_row(c.conn, "phenomenon-vs-2025")["filters_display"].endswith("sin país asignado")


def test_ratio_is_nd_when_the_reference_has_no_events_for_the_filters(filtered: Ctx) -> None:
    c = filtered
    set_dash(c.conn, {"country": c.country_b})  # B has recent M >= 4 events and no 2025 one
    row = one_row(c.conn, "phenomenon-vs-2025")
    assert row["recent_m4"] == 2
    assert row["baseline_events"] == 0
    assert row["ratio"] is None
    assert row["ratio_display"] == "ND"


def test_ratio_is_not_available_with_a_window_selection_even_with_a_reference(filtered: Ctx) -> None:
    c = filtered
    set_dash(c.conn, {"sel": (c.hour - 4 * HOUR, c.hour - 2 * HOUR)})
    row = one_row(c.conn, "phenomenon-vs-2025")
    assert row["baseline_events"] == 4  # the reference is there; the comparison is not
    assert row["ratio"] is None
    assert row["ratio_display"] == "no disponible"
    assert row["recent_m4"] == count_events(
        c.conn, c.hour - 24 * HOUR, c.hour, {"sel": (c.hour - 4 * HOUR, c.hour - 2 * HOUR)}, extra=("magnitude >= 4", ())
    )


def test_a_minimum_magnitude_below_4_does_not_lower_the_fixed_threshold(filtered: Ctx) -> None:
    c = filtered
    reference = one_row(c.conn, "phenomenon-vs-2025")
    set_dash(c.conn, {"min_mag": 2.5})
    assert one_row(c.conn, "phenomenon-vs-2025") == reference
    set_dash(c.conn, {"min_mag": 4.5})  # above the threshold it does apply, in both periods
    row = one_row(c.conn, "phenomenon-vs-2025")
    assert (row["recent_m4"], row["baseline_events"]) == (3, 2)  # f-04, f-05, f-11; y-1, y-3


# --- windows of 168 and 720 hours -------------------------------------------------------------


def build_long_window_data(c: Ctx) -> None:
    """Events anchored to the start of the current UTC day (the default end of the 7 and 30 day windows).

    168 h = [day - 7 d, day): l-1, l-2, l-3, l-4 and l-null (5 events; l-4 sits on the included start).
    720 h adds l-5 (one hour before the 168 h start), l-6 and l-7 (on the 30 day start): 8 events.
    Never counted: l-end (the excluded end), l-far (one second before the 30 day start), a synthetic event.
    """
    d, conn = c.day, c.conn
    add_event(conn, "l-1", d - HOUR, magnitude=3.0, country_id=c.country_a)
    add_event(conn, "l-2", d - DAY + 2 * HOUR, magnitude=4.5, country_id=c.country_b)
    add_event(conn, "l-3", d - 3 * DAY, magnitude=2.0)
    add_event(conn, "l-4", d - 7 * DAY, magnitude=5.0, country_id=c.country_a)
    add_event(conn, "l-null", d - 2 * DAY + 5 * HOUR, magnitude=None, mag_type=None)
    add_event(conn, "l-5", d - 7 * DAY - HOUR, magnitude=3.5, country_id=c.country_b)
    add_event(conn, "l-6", d - 10 * DAY, magnitude=4.2, country_id=c.country_a)
    add_event(conn, "l-7", d - 30 * DAY, magnitude=2.2)
    add_event(conn, "l-end", d, magnitude=4.0, country_id=c.country_a)
    add_event(conn, "l-far", d - 30 * DAY - timedelta(seconds=1), magnitude=6.0, country_id=c.country_a)
    add_event(conn, "synthetic-l-1", d - 2 * DAY, magnitude=5.0, country_id=c.country_a)
    build_2025_data(c)


@pytest.fixture
def long_windows(ctx: Ctx) -> Ctx:
    build_long_window_data(ctx)
    return ctx


@pytest.mark.parametrize(("hours", "events"), [(168, 5), (720, 8)])
def test_long_windows_end_at_midnight_by_default(long_windows: Ctx, hours: int, events: int) -> None:
    c = long_windows
    case: Case = {"window_hours": hours}
    set_dash(c.conn, case)
    row = one_row(c.conn, "phenomenon-summary")
    assert row["period_start"] == c.day - timedelta(hours=hours)
    assert row["period_end"] == c.day
    assert row["events"] == count_events(c.conn, *period_of(c, case), case) == events


@pytest.mark.parametrize("hours", [168, 720])
def test_daily_has_one_row_per_day_and_counts_the_empty_ones_as_zero(long_windows: Ctx, hours: int) -> None:
    c = long_windows
    case: Case = {"window_hours": hours}
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    rows = rows_of(c.conn, "phenomenon-daily")
    assert len(rows) == hours // 24
    assert rows[0]["day_start"] == start
    assert rows[-1]["day_end"] == end
    for index, row in enumerate(rows):
        assert row["day_start"] == start + index * DAY
        assert row["day_end"] - row["day_start"] == DAY
        assert row["events"] == count_events(c.conn, row["day_start"], row["day_end"], case)
    assert sum(r["events"] for r in rows) == count_events(c.conn, start, end, case)
    if hours == 168:
        assert [r["events"] for r in rows] == [1, 0, 0, 0, 1, 1, 2]  # l-4; l-3; l-null; l-2 and l-1


def test_daily_applies_the_filters_but_not_the_window_selection(long_windows: Ctx) -> None:
    c = long_windows
    case: Case = {"window_hours": 168, "country": c.country_a, "min_mag": 3.0, "sel": (c.day - DAY, c.day)}
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    rows = rows_of(c.conn, "phenomenon-daily")
    assert sum(r["events"] for r in rows) == count_events(c.conn, start, end, case, ignore=("sel",)) == 2  # l-1, l-4
    assert one_row(c.conn, "phenomenon-summary")["events"] == 1  # the selection keeps only l-1
    for row in rows:
        assert row["events"] == count_events(c.conn, row["day_start"], row["day_end"], case, ignore=("sel",))


@pytest.mark.parametrize("hours", [168, 720])
def test_hourly_has_one_row_per_hour_of_a_long_window(long_windows: Ctx, hours: int) -> None:
    c = long_windows
    case: Case = {"window_hours": hours, "min_mag": 2.5}
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    rows = rows_of(c.conn, "phenomenon-hourly")
    assert len(rows) == hours
    assert rows[0]["window_start"] == start
    assert rows[-1]["window_end"] == end
    assert sum(r["events"] for r in rows) == count_events(c.conn, start, end, case)
    assert sum(r["events"] for r in rows) == one_row(c.conn, "phenomenon-summary")["events"]


def test_by_country_and_bins_follow_a_day_selection_on_a_long_window(long_windows: Ctx) -> None:
    c = long_windows
    case: Case = {"window_hours": 168, "sel": (c.day - DAY, c.day), "country": c.country_a}
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    bars = {r["country"]: r["events"] for r in rows_of(c.conn, "phenomenon-by-country")}
    assert sum(bars.values()) == count_events(c.conn, start, end, case, ignore=("country",)) == 2  # l-1 (A), l-2 (B)
    bins = rows_of(c.conn, "phenomenon-magnitude-bins")
    assert sum(r["events"] for r in bins) == count_events(
        c.conn, start, end, case, extra=("magnitude IS NOT NULL", ())
    )


@pytest.mark.parametrize(("hours", "recent"), [(168, 2), (720, 3)])
def test_ratio_uses_the_days_of_the_window(long_windows: Ctx, hours: int, recent: int) -> None:
    c = long_windows
    case: Case = {"window_hours": hours}
    set_dash(c.conn, case)
    row = one_row(c.conn, "phenomenon-vs-2025")
    start, end = period_of(c, case)
    assert row["recent_m4"] == recent == count_events(c.conn, start, end, case, extra=("magnitude >= 4", ()))
    assert row["baseline_events"] == 4
    assert num(row["ratio"]) == pytest.approx((recent / (hours / 24)) / (4 / 365), abs=0.01)
    if hours == 168:
        assert num(row["ratio"]) == pytest.approx(26.07, abs=0.01)  # (2 / 7 days) / (4 / 365)
        assert row["ratio_display"] == "26,07"


def test_an_explicit_end_moves_the_window(filtered: Ctx) -> None:
    c = filtered
    end = c.hour - 5 * HOUR
    case: Case = {"window_end": end, "country": c.country_a}
    set_dash(c.conn, case)
    start, _ = period_of(c, case)
    assert start == end - 24 * HOUR
    summary = one_row(c.conn, "phenomenon-summary")
    assert (summary["period_start"], summary["period_end"]) == (start, end)
    assert summary["events"] == count_events(c.conn, start, end, case)
    assert summary["events"] == 4  # f-08, f-11, f-13 and f-old (A); f-edge is B
    hourly = rows_of(c.conn, "phenomenon-hourly")
    assert (hourly[0]["window_start"], hourly[-1]["window_end"]) == (start, end)
    for row in hourly:
        assert row["events"] == count_events(c.conn, row["window_start"], row["window_end"], case)
    ratio_row = one_row(c.conn, "phenomenon-vs-2025")
    assert (ratio_row["recent_start"], ratio_row["recent_end"]) == (start, end)


def test_an_explicit_end_on_a_long_window(long_windows: Ctx) -> None:
    c = long_windows
    case: Case = {"window_hours": 168, "window_end": c.day - 2 * DAY}
    set_dash(c.conn, case)
    start, end = period_of(c, case)
    assert (start, end) == (c.day - 9 * DAY, c.day - 2 * DAY)
    assert one_row(c.conn, "phenomenon-summary")["events"] == count_events(c.conn, start, end, case)
    daily = rows_of(c.conn, "phenomenon-daily")
    assert (daily[0]["day_start"], daily[-1]["day_end"]) == (start, end)
    assert sum(r["events"] for r in daily) == count_events(c.conn, start, end, case)


def test_daily_rows_are_24_hours_long_whatever_the_session_time_zone(ctx: Ctx) -> None:
    ctx.conn.execute("SET TIME ZONE 'Europe/Madrid'")
    end = datetime(2026, 4, 1, tzinfo=UTC)  # the clocks changed on 2026-03-29
    set_dash(ctx.conn, {"window_hours": 168, "window_end": end})
    rows = rows_of(ctx.conn, "phenomenon-daily")
    assert len(rows) == 7
    for row in rows:
        assert row["day_end"].astimezone(UTC) - row["day_start"].astimezone(UTC) == DAY


# --- phenomenon-coverage ----------------------------------------------------------------------


def build_coverage_data(c: Ctx, *, load_end: datetime | None) -> None:
    """The first real event is on day - 10 d. The live feed answers correctly at:

    day - 8 d 12:00, day - 7 d 12:00 (not_modified), day - 6 d 12:00, then nothing correct for 2.5 days
    (a timeout, a gap recovery and a catalog load in between do not count), day - 3 d 12:00 and every
    12 hours until a minute ago. Gaps of more than 24 h: before the first query and between day - 6 d
    12:00 and day - 3 d 12:00.
    """
    d, conn = c.day, c.conn
    add_event(conn, "cov-first", d - 10 * DAY + 3 * HOUR)
    add_event(conn, "synthetic-cov-old", d - 20 * DAY)  # a synthetic event does not start the series
    add_extraction(conn, d - 8 * DAY + 12 * HOUR)
    add_extraction(conn, d - 7 * DAY + 12 * HOUR, outcome="not_modified")
    add_extraction(conn, d - 6 * DAY + 12 * HOUR)
    add_extraction(conn, d - 5 * DAY, outcome="timeout")
    add_extraction(conn, d - 5 * DAY + 6 * HOUR, purpose="gap_recovery")
    add_extraction(conn, d - 3 * DAY + 12 * HOUR)
    moment = c.now - MINUTE
    while moment > d - 3 * DAY + 13 * HOUR:
        add_extraction(conn, moment)
        moment -= 12 * HOUR
    if load_end is not None:
        conn.execute(
            """
            INSERT INTO core.extraction (source, purpose, request_url, window_start, window_end, requested_at, outcome)
            VALUES ('usgs_catalog', 'historical_load', 'https://example.invalid/catalog', %s, %s, %s, 'ok')
            """,
            (load_end - 30 * DAY, load_end, c.now - 40 * DAY),
        )


# Day offset from the start of today -> the feed covers that day (all magnitudes).
FEED_COVERED = {-10: False, -9: False, -8: True, -7: True, -6: False, -5: False, -4: False, -3: True, -2: True}


@pytest.mark.parametrize("load_days_back", [None, 8, 5])
def test_coverage_marks_days_hidden_by_a_gap_of_more_than_24_hours(ctx: Ctx, load_days_back: int | None) -> None:
    load_end = None if load_days_back is None else ctx.day - load_days_back * DAY
    build_coverage_data(ctx, load_end=load_end)
    rows = rows_of(ctx.conn, "phenomenon-coverage")
    assert len(rows) == 11  # day - 10 d up to today
    for offset, row in zip(range(-10, 1), rows, strict=True):
        assert row["day"] == (ctx.day + offset * DAY).astimezone(UTC).date(), offset
    for offset, covered in FEED_COVERED.items():
        row = rows[offset + 10]
        assert row["all_covered"] is covered, offset
        loaded = load_end is not None and ctx.day + (offset + 1) * DAY <= load_end
        assert row["m4_covered"] is (covered or loaded), offset
    # The catalog load covers M >= 4 by construction, but never the smaller magnitudes.
    if load_days_back == 8:
        assert [rows[k + 10]["m4_covered"] for k in (-10, -9)] == [True, True]
        assert [rows[k + 10]["all_covered"] for k in (-10, -9)] == [False, False]
    # The list is independent of the dash.* filters.
    set_dash(ctx.conn, {"country": ctx.country_a, "min_mag": 6.0, "window_hours": 720, "sel": (ctx.hour - HOUR, ctx.hour)})
    assert rows_of(ctx.conn, "phenomenon-coverage") == rows


def test_coverage_without_any_feed_query_covers_nothing_but_the_loaded_catalog(ctx: Ctx) -> None:
    add_event(ctx.conn, "cov-only", ctx.day - 4 * DAY + HOUR)
    ctx.conn.execute(
        """
        INSERT INTO core.extraction (source, purpose, request_url, window_start, window_end, requested_at, outcome)
        VALUES ('usgs_catalog', 'historical_load', 'https://example.invalid/catalog', %s, %s, %s, 'ok')
        """,
        (ctx.day - 30 * DAY, ctx.day - 2 * DAY, ctx.now),
    )
    rows = rows_of(ctx.conn, "phenomenon-coverage")
    assert len(rows) == 5
    assert [r["all_covered"] for r in rows] == [False] * 5
    # A day is complete for M >= 4 only if it ends at or before the end of the load (day - 2 d).
    assert [r["m4_covered"] for r in rows] == [True, True, False, False, False]


def test_coverage_is_empty_without_real_events(ctx: Ctx) -> None:
    add_event(ctx.conn, "synthetic-cov-1", ctx.hour - HOUR)
    add_replay_event(ctx.conn, "replay-cov-1", ctx.hour - HOUR, ctx.now)
    assert rows_of(ctx.conn, "phenomenon-coverage") == []


# --- filter-countries -------------------------------------------------------------------------


def test_filter_countries_orders_by_events_and_leaves_out_unassigned_and_synthetic(ctx: Ctx) -> None:
    ids = [r[0] for r in ctx.conn.execute("SELECT country_id FROM core.dim_country ORDER BY country_id LIMIT 5")]
    assert len(ids) == 5
    c1, c2, c3, c4, c5 = ids
    plan = [(c3, 4), (c1, 3), (c2, 1), (c4, 1)]  # c2 and c4 tie: by country_id
    n = 0
    for country, events in plan:
        for _ in range(events):
            n += 1
            # Some of the history is old: the list covers all of it, not a window.
            add_event(ctx.conn, f"fc-{n}", ctx.hour - n * 40 * DAY, country_id=country)
    add_event(ctx.conn, "fc-none-1", ctx.hour - HOUR)  # no country: never listed
    add_event(ctx.conn, "synthetic-fc-1", ctx.hour - HOUR, country_id=c5)
    add_event(ctx.conn, "fc-flagged", ctx.hour - HOUR, country_id=c5, flags=["synthetic"])
    add_replay_event(ctx.conn, "replay-fc-1", ctx.hour - HOUR, ctx.now)

    rows = rows_of(ctx.conn, "filter-countries")
    assert [(r["country_id"], r["events"]) for r in rows] == plan
    independent = {
        row[0]: row[1]
        for row in ctx.conn.execute(
            f"SELECT country_id, count(*) FROM core.event_current WHERE country_id IS NOT NULL AND {REAL_EVENT_FILTER} "  # noqa: S608
            "GROUP BY country_id"
        )
    }
    assert {r["country_id"]: r["events"] for r in rows} == independent
    for row in rows:
        assert row["name_es"] == country_label(ctx.conn, row["country_id"])
    # Independent of the dash.* filters.
    set_dash(ctx.conn, {"country": c5, "min_mag": 6.0, "window_hours": 168, "sel": (ctx.hour - HOUR, ctx.hour)})
    assert rows_of(ctx.conn, "filter-countries") == rows


def test_coverage_counts_the_current_day_when_the_feed_is_alive(ctx: Ctx) -> None:
    """The stretch after the last query is not a gap while that query is recent (just "not ingested yet")."""
    build_coverage_data(ctx, load_end=None)
    today = rows_of(ctx.conn, "phenomenon-coverage")[-1]
    assert today["day"] == ctx.day.astimezone(UTC).date()
    assert today["all_covered"] is True and today["m4_covered"] is True


def test_coverage_marks_the_days_after_a_feed_that_stopped_more_than_24_hours_ago(ctx: Ctx) -> None:
    add_event(ctx.conn, "cov-stop", ctx.day - 3 * DAY + HOUR)
    for moment in (ctx.day - 3 * DAY + 2 * HOUR, ctx.day - 3 * DAY + 14 * HOUR, ctx.day - 2 * DAY + 2 * HOUR):
        add_extraction(ctx.conn, moment)  # the last correct query is more than 24 h before now
    rows = rows_of(ctx.conn, "phenomenon-coverage")
    # day - 3 d is fully before the last query; from day - 2 d on, what happened is hidden.
    assert [r["all_covered"] for r in rows] == [True, False, False, False]
