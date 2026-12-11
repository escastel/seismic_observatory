"""Parity between the full database and the data snapshot (spec 018, T013, S6).

Known data sits at ABSOLUTE positions around 2026-06-15T12:30Z, months before the real clock. A
schema ``dash_now`` of the test database holds a ``now()`` fixed at that instant. The snapshot is
generated from the test database as ``observatory_reader`` (``now_schema="dash_now"``), loaded with
``engine.open_snapshot`` in ``uri`` mode into a disposable empty database of the same server, and
the 22 queries must give the same on both sides. Because the real time is far later, any time
source other than now() inside the SQL would make these tests fail.

Run only this file:

    docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db/test_dashboard_snapshot_parity.py -v
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from dashboard import engine, snapshot
from dashboard import queries as queries_module
from dashboard.schema import TABLES, column_names
from psycopg import sql
from tests.dashboard import support
from tests.db.conftest import conninfo
from tests.db.helpers import Message, Version, apply_version, utc

QUERIES_PATH = Path(__file__).resolve().parents[2] / "db" / "queries" / "dashboard.sql"
FIXED_NOW = "2026-06-15 12:30:00+00"
NOW_SCHEMA = "dash_now"
SNAPSHOT_DB = "dash_parity_snapshot"
FORBIDDEN_COLUMNS = {"payload", "raw_text", "request_url", "request_params", "error_detail"}
REAL_EVENT = snapshot.REAL_EVENT

MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
H = utc("2026-06-15 12:00")  # start of the UTC hour of the fixed now()
D = utc("2026-06-15 00:00")  # start of the UTC day of the fixed now()

_offsets = itertools.count()


@dataclass
class Parity:
    source_db: str
    archive: Path
    eng: engine.Engine
    snap_uri: str
    scenario: str


def add_event(conn: psycopg.Connection, event_id: str, event_time: datetime, *, source: str = "usgs_feed",
              magnitude: float | None = 4.0, mag_type: str | None = "ml", depth_km: float | None = 10.0,
              country_id: str | None = None, flags: list[str] | None = None, revisions: int = 0,
              longitude: float = -3.7, latitude: float = 40.4, place: str | None = "Madrid, Spain") -> None:
    """Insert one event through the model's own function (plus extra versions); ingestion at +3 min."""
    for revision in range(revisions + 1):
        apply_version(
            conn,
            Version(event_id, event_time + MINUTE + revision * HOUR, event_time=event_time, magnitude=magnitude,
                    mag_type=mag_type, depth_km=depth_km, country_id=country_id,
                    quality_flags=list(flags or []), source=source, longitude=longitude, latitude=latitude,
                    place=place),
            Message("earthquakes.live", 0, next(_offsets)),
        )
    # The ingestion time would be the real clock: pin it next to the fixed one.
    conn.execute("UPDATE core.event_current SET first_ingested_at = %s WHERE event_id = %s",
                 (event_time + 3 * MINUTE, event_id))


def add_extraction(conn: psycopg.Connection, requested_at: datetime, *, outcome: str = "ok",
                   duration_ms: int | None = 100, attempts: int = 1, source: str = "usgs_feed",
                   purpose: str = "live", window: tuple[str, str] | None = None) -> None:
    start, end = (utc(window[0]), utc(window[1])) if window else (None, None)
    conn.execute(
        """
        INSERT INTO core.extraction (source, purpose, request_url, request_params, error_detail, requested_at,
                                     duration_ms, attempt_count, outcome, window_start, window_end)
        VALUES (%s, %s, 'https://example.invalid/secret-url', '{"q": "secret"}'::jsonb, 'secret detail',
                %s, %s, %s, %s, %s, %s)
        """,
        (source, purpose, requested_at, duration_ms, attempts, outcome, start, end),
    )


def add_quarantine(conn: psycopg.Connection, quarantined_at: datetime, *, is_synthetic: bool = False) -> None:
    conn.execute(
        """
        INSERT INTO core.quarantine (kafka_topic, kafka_partition, kafka_offset, reason_codes, reason_detail,
                                     raw_text, payload, is_synthetic, quarantined_at)
        VALUES ('earthquakes.live', 0, %s, ARRAY['malformed_json'], 'secret reason', 'secret raw text',
                '{"secret": true}'::jsonb, %s, %s)
        """,
        (next(_offsets), is_synthetic, quarantined_at),
    )


def build_known_data(conn: psycopg.Connection, scenario: str) -> None:
    """Real, synthetic (both marks), replay, null magnitude/depth/country, revisions, 2025 baseline."""
    countries = [r[0] for r in conn.execute("SELECT country_id FROM core.dim_country ORDER BY country_id LIMIT 2")]
    assert len(countries) == 2
    a, b = countries

    # View 1 period [H - 24 h, H); window_hours 24.
    add_event(conn, "p-a", H - 3 * HOUR - 30 * MINUTE, magnitude=4.2, country_id=a, revisions=2)
    add_event(conn, "p-b", H - HOUR, magnitude=5.0, country_id=b, place=None)
    add_event(conn, "p-c", H - 5 * HOUR, source="usgs_catalog", magnitude=3.1, depth_km=5.0)
    add_event(conn, "p-d", H - 6 * HOUR, magnitude=None, mag_type=None, depth_km=None)
    add_event(conn, "p-e", H - 10 * HOUR, source="usgs_catalog", magnitude=2.0, country_id=a,
              longitude=180.0, latitude=-90.0, place="12 km al NE de Región de Murcia, España")
    add_event(conn, "p-f", H - 12 * HOUR, magnitude=6.1, country_id=a, flags=["negative_depth"], depth_km=-2.0)
    add_event(conn, "p-g", H - 24 * HOUR, source="usgs_catalog", magnitude=4.0, country_id=a)
    add_event(conn, "p-end", H, magnitude=4.5, country_id=a)  # outside: the end is excluded
    add_event(conn, "p-recent", H + 20 * MINUTE, magnitude=3.3, country_id=b)  # inside the current hour
    # Older days, for the 168 h and 720 h windows and the daily view.
    add_event(conn, "w-1", D - 3 * DAY + 2 * HOUR, magnitude=4.8, country_id=b)
    add_event(conn, "w-2", D - 20 * DAY, source="usgs_catalog", magnitude=5.2)

    # Synthetic, once per mark; they must never reach the snapshot.
    add_event(conn, "synthetic-p-1", H - 2 * HOUR, magnitude=7.0, country_id=a)
    add_event(conn, "p-flagged", H - 2 * HOUR, magnitude=7.5, country_id=a, flags=["synthetic"])
    # A replay row: never in the snapshot (replay.* is not even readable by the projections).
    conn.execute(
        """
        INSERT INTO replay.event_current (event_id, source, event_time, updated_at, magnitude, mag_type,
                                          longitude, latitude, depth_km, replayed_at)
        VALUES ('replay-p-1', 'usgs_feed', %s, %s, 5.0, 'ml', 0, 0, 10, %s)
        """,
        (H - 2 * HOUR, H - 2 * HOUR, utc(FIXED_NOW)),
    )

    # 2025 baseline (magnitude >= 4); without it the ratio is ND.
    if scenario == "full":
        add_event(conn, "p-2025-1", utc("2025-03-01 12:00"), source="usgs_catalog", magnitude=5.0, country_id=a)
        add_event(conn, "p-2025-2", utc("2025-07-01 12:00"), source="usgs_catalog", magnitude=4.0)
        add_event(conn, "p-2025-last", utc("2025-12-31 23:59:59"), magnitude=4.5, country_id=b)
    add_event(conn, "p-2025-low", utc("2025-08-01 12:00"), source="usgs_catalog", magnitude=3.9)
    add_event(conn, "synthetic-p-2025", utc("2025-09-01 12:00"), magnitude=7.0)

    # Extractions: two continuous runs of the live feed, a hole of more than 24 h in the days before,
    # a failed query, a gap recovery and the end of the catalog load (window_end).
    for minutes, outcome, attempts in ((30, "ok", 1), (28, "not_modified", 1), (26, "ok", 3), (10, "ok", 1),
                                       (4, "timeout", 4), (2, "ok", 1)):
        add_extraction(conn, utc(FIXED_NOW) - minutes * MINUTE, outcome=outcome, duration_ms=1000 - 10 * minutes,
                       attempts=attempts)
    for day in ("2026-06-01 08:00", "2026-06-02 08:00", "2026-06-05 20:00", "2026-06-12 08:00", "2026-06-13 08:00"):
        add_extraction(conn, utc(day))
    add_extraction(conn, utc("2026-06-14 06:00"), outcome="http_error", purpose="gap_recovery", attempts=4)
    add_extraction(conn, utc("2026-05-20 00:00"), source="usgs_catalog", purpose="historical_load",
                   window=("2025-01-01 00:00", "2026-05-01 00:00"), duration_ms=None)

    add_quarantine(conn, utc(FIXED_NOW) - 2 * HOUR)
    add_quarantine(conn, utc(FIXED_NOW) - 30 * HOUR)
    add_quarantine(conn, utc(FIXED_NOW) - HOUR, is_synthetic=True)


@pytest.fixture(params=["full", "empty_baseline"])
def parity(request: pytest.FixtureRequest, test_database: str, tmp_path: Path) -> Iterator[Parity]:
    scenario: str = request.param
    owner = conninfo("owner", test_database)
    admin_info = conninfo("owner", "postgres")
    with psycopg.connect(owner, autocommit=True, options="-c search_path=core") as conn:
        build_known_data(conn, scenario)
        conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(NOW_SCHEMA)))
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(NOW_SCHEMA)))
        conn.execute(sql.SQL(
            "CREATE FUNCTION {}.now() RETURNS timestamptz LANGUAGE sql STABLE AS $$ SELECT timestamptz '"
            + FIXED_NOW + "' $$").format(sql.Identifier(NOW_SCHEMA)))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO observatory_reader").format(sql.Identifier(NOW_SCHEMA)))
        conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION {}.now() TO observatory_reader").format(
            sql.Identifier(NOW_SCHEMA)))

    with psycopg.connect(admin_info, autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(SNAPSHOT_DB)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(SNAPSHOT_DB)))
        admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(engine.READER_ROLE)))
    snap_uri = conninfo("owner", SNAPSHOT_DB)

    eng = None
    try:
        archive, _ = snapshot.generate(
            lambda: psycopg.connect(conninfo("reader", test_database)),
            tmp_path / "out", QUERIES_PATH, now_schema=NOW_SCHEMA)
        eng = engine.open_snapshot(archive, QUERIES_PATH, uri=snap_uri)
        yield Parity(test_database, archive, eng, snap_uri, scenario)
    finally:
        if eng is not None:
            eng.close()
        with psycopg.connect(admin_info, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(SNAPSHOT_DB)))
            admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(engine.READER_ROLE)))
        with psycopg.connect(owner, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(NOW_SCHEMA)))


# ---------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------

def same(expected: Any, got: Any) -> bool:
    if isinstance(expected, (int, float)) and isinstance(got, (int, float)) and not isinstance(expected, bool):
        return math.isclose(expected, got, rel_tol=1e-6, abs_tol=1e-9)
    return expected == got


def assert_rows_equal(name: str, columns_a, rows_a, columns_b, rows_b) -> None:
    assert list(columns_a) == list(columns_b), f"{name}: columns differ"
    assert len(rows_a) == len(rows_b), f"{name}: {len(rows_a)} rows vs {len(rows_b)}"
    for i, (ra, rb) in enumerate(zip(rows_a, rows_b, strict=True)):
        for column, va, vb in zip(columns_a, ra, rb, strict=True):
            assert same(va, vb), f"{name}: row {i + 1}, column {column}: {va!r} vs {vb!r}"


def full_base_results(source_db: str) -> dict[str, tuple[list[str], list[list[Any]]]]:
    """The 22 queries on the complete database with the fixed now(), as the reader role."""
    queries = queries_module.load_queries(QUERIES_PATH)
    with psycopg.connect(conninfo("reader", source_db), options=f"-c search_path={NOW_SCHEMA},pg_catalog") as conn:
        assert conn.execute("SELECT now()").fetchone()[0] == utc(FIXED_NOW)
        return {name: queries_module.run(conn, queries, name) for name in queries}


def text_rows(conn: psycopg.Connection, table: str, where: str | None) -> list[str]:
    columns = sql.SQL(", ").join(sql.Identifier(c) for c in column_names(table))
    query = sql.SQL("SELECT t::text FROM (SELECT {} FROM {}").format(columns, sql.Identifier("core", table))
    if where:
        query = query + sql.SQL(" WHERE " + where)
    query = query + sql.SQL(") t ORDER BY 1")
    return [r[0] for r in conn.execute(query).fetchall()]


# ---------------------------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------------------------

def test_clock_is_far_from_the_real_time(parity: Parity) -> None:
    """The reference time is the fixed one, months before the real clock."""
    assert parity.eng.manifest["reference_time"] == utc(FIXED_NOW).isoformat()
    assert datetime.now(utc(FIXED_NOW).tzinfo) - utc(FIXED_NOW) > timedelta(days=30)


def test_22_queries_match_the_full_base(parity: Parity) -> None:
    full = full_base_results(parity.source_db)
    assert len(full) == 22
    assert set(full) == set(parity.eng.queries)
    for name, (columns, rows) in full.items():
        got_columns, got_rows = parity.eng.run(name)
        assert_rows_equal(name, columns, rows, got_columns, got_rows)


def test_expected_json_matches_both_sides(parity: Parity) -> None:
    import json

    expected = json.loads(support.read_entries(parity.archive)["expected.json"])
    full = full_base_results(parity.source_db)
    assert set(expected) == set(full) and len(expected) == 22
    for name, (columns, rows) in full.items():
        want = expected[name]
        assert all(list(r) == list(columns) for r in want), f"{name}: expected.json columns differ"
        assert_rows_equal(name, columns, rows, columns, [list(r.values()) for r in want])
    parity.eng.selfcheck()


def test_expected_json_has_null_and_nd(parity: Parity) -> None:
    import json

    expected = json.loads(support.read_entries(parity.archive)["expected.json"])
    values = [v for rows in expected.values() for row in rows for v in row.values()]
    if parity.scenario == "empty_baseline":
        assert any(v is None for v in values), "an empty baseline must produce NULLs"
    summary = expected["phenomenon-summary"][0]
    vs = expected["phenomenon-vs-2025"][0]
    assert summary["events"] > 0
    if parity.scenario == "empty_baseline":
        assert vs["ratio_display"] == "ND" and vs["ratio"] is None
    else:
        assert vs["ratio_display"] != "ND" and vs["ratio"] is not None


def test_snapshot_has_exactly_the_data_model_columns(parity: Parity) -> None:
    entries = support.read_entries(parity.archive)
    assert sorted(entries) == sorted(
        ["manifest.json", "expected.json", *[f"{t}.csv" for t in TABLES]])
    for table in TABLES:
        header = entries[f"{table}.csv"].decode("utf-8").split("\n", 1)[0].split(",")
        assert header == column_names(table), table
        assert parity.eng.manifest["tables"][table]["columns"] == column_names(table)
    with psycopg.connect(parity.snap_uri) as conn:
        loaded = conn.execute(
            "SELECT table_name, array_agg(column_name::text ORDER BY ordinal_position) FROM information_schema.columns "
            "WHERE table_schema = 'core' GROUP BY table_name").fetchall()
    assert {name: cols for name, cols in loaded} == {t: column_names(t) for t in TABLES}


def test_coordinates_and_place_match_event_by_event(parity: Parity) -> None:
    """Snapshot v2 (spec 019): latitude, longitude and place equal the base, NULL and accents included."""
    query = "SELECT event_id, latitude, longitude, place FROM core.event_current WHERE event_id IN ('p-a', 'p-b', 'p-e')"
    with psycopg.connect(conninfo("owner", parity.source_db)) as source, psycopg.connect(parity.snap_uri) as snap:
        want = {r[0]: r[1:] for r in source.execute(query).fetchall()}
        got = {r[0]: r[1:] for r in snap.execute(query).fetchall()}
    assert want == got
    assert got["p-b"][2] is None
    assert got["p-e"] == (-90.0, 180.0, "12 km al NE de Región de Murcia, España")
    assert got["p-a"] == (40.4, -3.7, "Madrid, Spain")


def test_no_forbidden_column_anywhere(parity: Parity) -> None:
    entries = support.read_entries(parity.archive)
    for table in TABLES:
        header = set(entries[f"{table}.csv"].decode("utf-8").split("\n", 1)[0].split(","))
        assert not header & FORBIDDEN_COLUMNS, table
    with psycopg.connect(parity.snap_uri) as conn:
        columns = {r[0] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema IN ('core', 'snap')").fetchall()}
        schemas = {r[0] for r in conn.execute("SELECT nspname FROM pg_namespace").fetchall()}
    assert not columns & FORBIDDEN_COLUMNS
    assert "replay" not in schemas
    # The secrets planted in the source rows are nowhere in the archive.
    blob = b"".join(entries[f"{t}.csv"] for t in TABLES)
    for secret in (b"secret", b"example.invalid", b"malformed_json"):
        assert secret not in blob


def test_no_synthetic_or_replay_event_in_the_snapshot(parity: Parity) -> None:
    with psycopg.connect(parity.source_db and conninfo("owner", parity.source_db)) as source:
        synthetic_in_source = source.execute(
            "SELECT count(*) FROM core.event_current WHERE NOT (" + REAL_EVENT + ")").fetchone()[0]
        assert synthetic_in_source >= 2, "the known data must contain synthetic events of both marks"
        assert source.execute("SELECT count(*) FROM replay.event_current").fetchone()[0] >= 1
        assert source.execute("SELECT count(*) FROM core.quarantine WHERE is_synthetic").fetchone()[0] >= 1
    with psycopg.connect(parity.snap_uri) as conn:
        assert conn.execute(
            "SELECT count(*) FROM core.event_current WHERE starts_with(event_id, 'synthetic-') "
            "OR 'synthetic' = ANY (quality_flags) OR starts_with(event_id, 'replay-')").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM core.event_version WHERE starts_with(event_id, 'synthetic-') "
                            "OR starts_with(event_id, 'replay-') OR event_id = 'p-flagged'").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM core.quarantine WHERE is_synthetic").fetchone()[0] == 0
    assert parity.eng.manifest["contains"] == {"synthetic": False, "replay": False}


def test_snapshot_rows_equal_the_source_rows(parity: Parity) -> None:
    where = {
        "event_current": REAL_EVENT,
        "event_version": "event_id IN (SELECT event_id FROM core.event_current WHERE " + REAL_EVENT + ")",
        "extraction": None,
        "quarantine": "NOT is_synthetic",
        "dim_country": None,
    }
    with psycopg.connect(conninfo("owner", parity.source_db)) as source, psycopg.connect(parity.snap_uri) as snap:
        for table in TABLES:
            want = text_rows(source, table, where[table])
            got = text_rows(snap, table, None)
            assert want, f"{table}: the known data must not leave it empty"
            assert got == want, table
            assert parity.eng.manifest["tables"][table]["rows"] == len(want)
        # Versions are kept (revisions), not collapsed to one per event.
        assert snap.execute("SELECT count(*) FROM core.event_version WHERE event_id = 'p-a'").fetchone()[0] == 3


# ---------------------------------------------------------------------------------------------
# Absolute values: the loaded snapshot must read the reference time, never the real clock.
# Base and snapshot would agree with each other on a wrong time source (both read the real
# clock), so these compare with fixed 2026-06 values.
# ---------------------------------------------------------------------------------------------

REFERENCE = utc(FIXED_NOW)


def as_row(columns: list[str], row: list[Any]) -> dict[str, Any]:
    return dict(zip(columns, row, strict=True))


def test_every_instant_is_relative_to_the_reference_time(parity: Parity) -> None:
    import re

    iso = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?(\.\d+)?([+-]\d{2}:?\d{2})?)?$")
    checked = 0
    for name in parity.eng.queries:
        columns, rows = parity.eng.run(name)
        for row in rows:
            for column, value in zip(columns, row, strict=True):
                if isinstance(value, str) and iso.match(value):
                    instant = datetime.fromisoformat(value)
                    if instant.tzinfo is None:
                        instant = instant.replace(tzinfo=REFERENCE.tzinfo)
                    # Window ends are the reference or earlier; only the feed coverage rule looks 24 h ahead.
                    assert instant <= REFERENCE + DAY, f"{name}.{column} = {value}"
                    assert instant.year <= 2026, f"{name}.{column} = {value}"
                    checked += 1
    assert checked > 20


def test_window_ends_are_the_reference_truncated(parity: Parity) -> None:
    eng = parity.eng
    columns, rows = eng.run("phenomenon-summary")
    assert as_row(columns, rows[0])["period_end"] == H.isoformat()
    columns, rows = eng.run("phenomenon-vs-2025")
    assert as_row(columns, rows[0])["recent_end"] == H.isoformat()
    for hours in (168, 720):
        columns, rows = eng.run("phenomenon-summary", {"window_hours": hours})
        assert as_row(columns, rows[0])["period_end"] == D.isoformat()
        columns, rows = eng.run("phenomenon-vs-2025", {"window_hours": hours})
        assert as_row(columns, rows[0])["recent_end"] == D.isoformat()


def test_pipeline_ages_use_the_reference_time(parity: Parity) -> None:
    columns, rows = parity.eng.run("pipeline-freshness")
    row = as_row(columns, rows[0])
    last_ok = datetime.fromisoformat(row["last_ok_at"])
    assert last_ok == REFERENCE - 2 * MINUTE
    assert row["age_seconds"] == round((REFERENCE - last_ok).total_seconds()) == 120
    columns, rows = parity.eng.run("pipeline-cycles")
    assert datetime.fromisoformat(as_row(columns, rows[0])["window_end"]) == REFERENCE


def test_coverage_ends_on_the_reference_day(parity: Parity) -> None:
    columns, rows = parity.eng.run("phenomenon-coverage")
    days = [as_row(columns, r)["day"] for r in rows]
    assert days[-1] == "2026-06-15"
    assert days == sorted(days) and days[0] <= "2026-05-01"
