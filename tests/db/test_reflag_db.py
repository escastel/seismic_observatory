"""quality-reflag against the real model (specs/019, contracts/cli-additions.md)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import psycopg
import pytest

pytest.importorskip("geopandas")

from consumer.app.reflag import reflag  # noqa: E402

from .async_support import run_with_conn  # noqa: E402
from .helpers import Message, Version, apply_version, utc  # noqa: E402


def run(test_database: str, *, apply: bool) -> Any:
    lines: list[str] = []

    async def body(conn: Any) -> Any:
        return await reflag(conn, apply=apply, out=lines.append)

    summary = run_with_conn(test_database, body)
    summary.lines = lines
    return summary


def state(conn: psycopg.Connection, schema: str = "core") -> list[tuple]:
    return conn.execute(
        f"SELECT event_id, source, event_time, updated_at, magnitude, mag_type, longitude, latitude, depth_km, "
        f"place, country_id, quality_flags, first_ingested_at, ingested_at, replayed_at "
        f"FROM {schema}.event_current ORDER BY event_id"
    ).fetchall()


def seed(conn: psycopg.Connection) -> None:
    when = utc("2026-11-15 00:30")
    apply_version(conn, Version("NEG", utc("2026-11-15 00:40"), event_time=when, depth_km=-1.5), Message("earthquakes.live", 0, 1))
    apply_version(
        conn, Version("OK", utc("2026-11-15 00:41"), event_time=when, depth_km=8.0, quality_flags=[]), Message("earthquakes.live", 0, 2)
    )
    apply_version(
        conn,
        Version("HAS", utc("2026-11-15 00:42"), event_time=when, depth_km=-2.0, quality_flags=["negative_depth", "ambiguous_country"]),
        Message("earthquakes.live", 0, 3),
    )
    # first_ingested_at defaults to now(): move it near the event so future_time is not an issue.
    conn.execute("UPDATE core.event_current SET first_ingested_at = '2026-11-15 01:00+00'")


def test_simulation_changes_nothing(connect: Callable[..., psycopg.Connection], test_database: str) -> None:
    owner = connect("owner")
    seed(owner)
    before = state(owner)
    summary = run(test_database, apply=False)
    assert state(owner) == before
    assert summary.reviewed == 3 and summary.changed == 1
    assert summary.by_flag == {"negative_depth": ["NEG"]}


def test_apply_adds_flag_and_changes_nothing_else(connect: Callable[..., psycopg.Connection], test_database: str) -> None:
    owner = connect("owner")
    seed(owner)
    before = {row[0]: row for row in state(owner)}
    run(test_database, apply=True)
    after = {row[0]: row for row in state(owner)}
    assert after["NEG"][11] == ["negative_depth"]
    assert after["OK"] == before["OK"]
    assert sorted(after["HAS"][11]) == ["ambiguous_country", "negative_depth"]
    for event_id in before:
        columns = [i for i in range(len(before[event_id])) if i != 11]
        assert [before[event_id][i] for i in columns] == [after[event_id][i] for i in columns]


def test_second_apply_reports_zero(connect: Callable[..., psycopg.Connection], test_database: str) -> None:
    owner = connect("owner")
    seed(owner)
    assert run(test_database, apply=True).changed == 1
    assert run(test_database, apply=True).changed == 0


def test_replay_is_not_touched(connect: Callable[..., psycopg.Connection], test_database: str) -> None:
    owner = connect("owner")
    owner.execute("SET search_path = replay, core")
    apply_version(
        owner, Version("RNEG", utc("2026-11-15 00:40"), event_time=utc("2026-11-15 00:30"), depth_km=-3.0),
        Message("earthquakes.replay", 0, 1), replayed_at=utc("2026-11-15 01:00"),
    )
    owner.execute("SET search_path = core")
    before = state(owner, "replay")
    summary = run(test_database, apply=True)
    assert summary.reviewed == 0
    assert state(owner, "replay") == before
