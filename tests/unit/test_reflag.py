"""Computation of the flags a stored row is missing (specs/019, quality-reflag)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

pytest.importorskip("geopandas")

from consumer.app.reflag import new_flags  # noqa: E402

INGESTED = datetime(2026, 11, 15, 1, 0, tzinfo=timezone.utc)
MS = int(datetime(2026, 11, 15, 0, 30, tzinfo=timezone.utc).timestamp() * 1000)


def feature(depth: float | None = 10.0, mag: float | str | None = 1.5, **props: object) -> dict:
    return {
        "type": "Feature",
        "id": "E1",
        "properties": {"mag": mag, "time": MS, "updated": MS + 60_000, "type": "earthquake", **props},
        "geometry": {"type": "Point", "coordinates": [-3.7, 40.4, depth]},
    }


def test_adds_the_missing_flag() -> None:
    assert new_flags(feature(depth=-1.2), INGESTED, []) == ["negative_depth"]


def test_does_not_repeat_existing_flags() -> None:
    assert new_flags(feature(depth=-1.2), INGESTED, ["negative_depth"]) == []


def test_never_removes_flags() -> None:
    # The row carries a flag the rules no longer compute: it is simply not part of the result.
    assert new_flags(feature(depth=5.0), INGESTED, ["negative_depth"]) == []


def test_ignores_future_time() -> None:
    late = feature(depth=-1.0, time=int(datetime(2026, 11, 16, tzinfo=timezone.utc).timestamp() * 1000))
    late["properties"]["updated"] = late["properties"]["time"] + 1
    assert new_flags(late, INGESTED, []) == ["negative_depth"]


def test_payload_as_json_text() -> None:
    import json

    assert new_flags(json.dumps(feature(depth=900.0)), INGESTED, []) == ["depth_out_of_range"]


def test_payload_not_evaluable_gives_nothing() -> None:
    assert new_flags(feature(type="quarry blast"), INGESTED, []) == []
