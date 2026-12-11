"""python -m dashboard quality <name> (spec 019): read-only run of a named query of quality.sql."""

from __future__ import annotations

from pathlib import Path

import psycopg
import pytest
from dashboard import snapshot
from dashboard.__main__ import run_quality
from psycopg.types.json import Jsonb
from tests.db.conftest import conninfo
from tests.db.helpers import utc

QUALITY_SQL = Path(__file__).resolve().parents[2] / "db" / "queries" / "quality.sql"


def reader(test_database: str):
    return lambda: psycopg.connect(conninfo("reader", test_database))


def test_coverage_lists_the_missing_days(test_database: str) -> None:
    with psycopg.connect(conninfo("owner", test_database), autocommit=True) as owner:
        owner.execute(
            """
            INSERT INTO core.extraction (source, purpose, request_url, request_params, requested_at, attempt_count,
                                         outcome, window_start, window_end)
            VALUES ('usgs_catalog', 'historical_load', 'https://example.invalid/q', %s, now(), 1, 'ok', %s, %s)
            """,
            (Jsonb({"endpoint": "query", "minmagnitude": 4, "eventtype": "earthquake"}),
             utc("2023-05-01 00:00"), utc("2023-05-03 00:00")),
        )
    printed: list[str] = []
    rows = run_quality(reader(test_database), "catalog-coverage-by-day", "2023-05-01T00:00:00Z",
                       "2023-05-05T00:00:00Z", QUALITY_SQL, printed.append)
    assert [r[0] for r in rows] == [utc("2023-05-03 00:00"), utc("2023-05-04 00:00")]
    assert printed[-1] == "(2 filas)"


def test_the_transaction_is_read_only(test_database: str) -> None:
    connect = reader(test_database)
    with connect() as conn:
        conn.read_only = True
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            conn.execute("CREATE TEMP TABLE should_fail (x int)")


def test_unknown_query_names_the_available_ones(test_database: str) -> None:
    with pytest.raises(snapshot.SnapshotError, match="No existe la consulta nope"):
        run_quality(reader(test_database), "nope", path=QUALITY_SQL, out=lambda _: None)
