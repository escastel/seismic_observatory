"""Loading 2024 events does not change the 2025 reference queries (spec 019, T005, FR-003).

phenomenon-vs-2025 and source-depth-10km compare the recent period with the whole of 2025.
Once 2024 is loaded into the same tables, those references must not move: the 2025 baseline
only counts 2025 events. The 2024 events go in through core.apply_event_version, the same
function the consumer uses, including a revised version of one of them.

Run only this file:

    docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db/test_2024_does_not_change_2025_queries.py -v
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import psycopg
from tests.db.helpers import Message, Version, apply_version, utc

REPO_ROOT = Path(__file__).resolve().parents[2]
DASHBOARD_SQL = REPO_ROOT / "db" / "queries" / "dashboard.sql"
REFERENCE_QUERIES = ["phenomenon-vs-2025", "source-depth-10km"]


def load_queries() -> dict[str, str]:
    """Split dashboard.sql on its '-- name:' markers, as tests/db/test_dashboard_queries.py does."""
    text = DASHBOARD_SQL.read_text(encoding="utf-8")
    queries: dict[str, str] = {}
    for part in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        slug, _, body = part.partition("\n")
        queries[slug.strip()] = body
    return queries


QUERIES = load_queries()


def rows_of(conn: psycopg.Connection, name: str) -> list[dict[str, Any]]:
    cursor = conn.execute(QUERIES[name])
    columns = [column.name for column in cursor.description or []]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def reference_results(conn: psycopg.Connection) -> dict[str, list[dict[str, Any]]]:
    return {name: rows_of(conn, name) for name in REFERENCE_QUERIES}


def add_event(
    conn: psycopg.Connection,
    event_id: str,
    event_time: str,
    *,
    magnitude: float | None,
    depth_km: float | None,
    updated_at: str | None = None,
    offset: int,
) -> None:
    """Insert one real event version through core.apply_event_version (the consumer's path)."""
    when = utc(event_time)
    version = Version(
        event_id,
        utc(updated_at) if updated_at else when,
        event_time=when,
        magnitude=magnitude,
        depth_km=depth_km,
        country_id=None,
        source="usgs_feed",
    )
    apply_version(conn, version, Message("earthquakes.live", 0, offset))


# Known 2025 events. Counted by phenomenon-vs-2025 (M >= 4): 4 of them. Counted by
# source-depth-10km (M >= 4 with depth): 3, of which 2 have depth 10 km.
KNOWN_2025 = [
    ("us2025-a", "2025-03-10 12:00", 4.5, 10.0),
    ("us2025-b", "2025-06-01 08:00", 5.1, 33.0),
    ("us2025-c", "2025-11-20 22:30", 4.0, None),
    ("us2025-d", "2025-07-15 03:00", 3.2, 10.0),  # below M 4: counted by neither
    ("us2025-e", "2025-12-31 23:30", 4.4, 10.0),  # last half hour of 2025: inside the baseline
]

# 2024 events with the same kind of values as the 2025 ones, so that a leak into the 2025
# baseline would change the numbers. us2024-b also gets a later version.
KNOWN_2024 = [
    ("us2024-a", "2024-03-05 10:00", 4.8, 10.0, None),
    ("us2024-b", "2024-07-01 00:00", 6.0, 10.0, "2024-07-01 01:00"),
    ("us2024-c", "2024-12-31 23:59", 4.2, None, None),
]


def test_2025_reference_values_match_the_known_events(owner_conn: psycopg.Connection) -> None:
    """Sanity check on the fixture: the 2025 references count exactly the known 2025 events."""
    for offset, (event_id, when, magnitude, depth) in enumerate(KNOWN_2025):
        add_event(owner_conn, event_id, when, magnitude=magnitude, depth_km=depth, offset=offset)

    phenomenon = rows_of(owner_conn, "phenomenon-vs-2025")
    assert len(phenomenon) == 1
    assert phenomenon[0]["baseline_events"] == 4

    by_depth = rows_of(owner_conn, "source-depth-10km")
    assert len(by_depth) == 1
    assert by_depth[0]["baseline_events"] == 3
    assert by_depth[0]["baseline_10km"] == 2


def test_loading_2024_events_leaves_the_2025_references_unchanged(owner_conn: psycopg.Connection) -> None:
    for offset, (event_id, when, magnitude, depth) in enumerate(KNOWN_2025):
        add_event(owner_conn, event_id, when, magnitude=magnitude, depth_km=depth, offset=offset)

    before = reference_results(owner_conn)

    offset = len(KNOWN_2025)
    for event_id, when, magnitude, depth, revised_at in KNOWN_2024:
        add_event(owner_conn, event_id, when, magnitude=magnitude, depth_km=depth, offset=offset)
        offset += 1
        if revised_at is not None:
            add_event(
                owner_conn,
                event_id,
                when,
                magnitude=magnitude,
                depth_km=depth,
                updated_at=revised_at,
                offset=offset,
            )
            offset += 1

    # The 2024 events are really in the tables, so the comparison below is not vacuous.
    loaded_2024 = owner_conn.execute(
        "SELECT count(*) FROM core.event_current WHERE event_time >= %s AND event_time < %s",
        (utc("2024-01-01 00:00"), utc("2025-01-01 00:00")),
    ).fetchone()
    assert loaded_2024 is not None
    assert loaded_2024[0] == len(KNOWN_2024)

    after = reference_results(owner_conn)
    assert after == before
