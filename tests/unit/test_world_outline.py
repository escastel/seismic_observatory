"""World outline asset for the dashboard map (spec 020, T007, research R2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dashboard.build_world_outline import DEFAULT_INPUT, DEFAULT_OUTPUT, build_outline

COUNTRIES = 177
MAX_BYTES = 300 * 1024


@pytest.fixture
def source() -> Path:
    if not DEFAULT_INPUT.is_file():
        pytest.skip(f"{DEFAULT_INPUT} is not visible from this environment (frontend/ not mounted)")
    return DEFAULT_INPUT


@pytest.fixture
def fresh(source: Path, tmp_path: Path) -> tuple[Path, dict]:
    target = tmp_path / "world_outline.json"
    outline = build_outline(source, target)
    return target, outline


def test_lon_and_lat_have_the_same_length(fresh: tuple[Path, dict]) -> None:
    _, outline = fresh

    assert len(outline["lon"]) == len(outline["lat"])


def test_every_country_ring_is_followed_by_a_separator(fresh: tuple[Path, dict]) -> None:
    _, outline = fresh
    separators = [i for i, value in enumerate(outline["lon"]) if value is None]

    assert len(separators) >= COUNTRIES
    assert separators == [i for i, value in enumerate(outline["lat"]) if value is None]
    assert outline["lon"][-1] is None


def test_coordinates_are_within_geographic_ranges(fresh: tuple[Path, dict]) -> None:
    _, outline = fresh

    lons = [value for value in outline["lon"] if value is not None]
    lats = [value for value in outline["lat"] if value is not None]
    assert lons and lats
    assert all(-180 <= value <= 180 for value in lons)
    assert all(-90 <= value <= 90 for value in lats)


def test_output_is_compact_and_under_300_kb(fresh: tuple[Path, dict]) -> None:
    target, _ = fresh

    assert target.stat().st_size < MAX_BYTES
    assert json.loads(target.read_text(encoding="utf-8")).keys() == {"lon", "lat"}


def test_committed_asset_matches_a_fresh_build(fresh: tuple[Path, dict]) -> None:
    target, _ = fresh

    assert DEFAULT_OUTPUT.is_file(), f"missing committed asset {DEFAULT_OUTPUT}"
    assert DEFAULT_OUTPUT.read_bytes() == target.read_bytes()
