"""Snapshot format version 2 (spec 019, contracts/snapshot-v2.md): coordinates, place and the size cap."""

import base64
import json
import os

import psycopg
import pytest

from dashboard import snapshot
from dashboard.schema import MANIFEST_ENTRY, SCHEMA_VERSION, column_names
from tests.dashboard import support
from tests.dashboard.test_snapshot import good, mutate, origin  # noqa: F401 - shared fixtures


def _rows_with(**changes):
    """The sample event rows with column values replaced in the first row."""
    names = column_names("event_current")
    rows = [list(r) for r in support.SAMPLE_ROWS["event_current"]]
    for name, value in changes.items():
        rows[0][names.index(name)] = value
    return rows


def _entries_with(**changes):
    return support.sample_entries({"event_current": _rows_with(**changes)})


def test_version_and_event_current_columns():
    assert SCHEMA_VERSION == 2
    assert column_names("event_current") == [
        "event_id", "source", "event_time", "magnitude", "mag_type", "depth_km", "country_id",
        "quality_flags", "first_ingested_at", "latitude", "longitude", "place",
    ]


def test_default_url_is_snapshot_v2(monkeypatch):
    monkeypatch.delenv(snapshot.BASE_URL_ENV, raising=False)
    assert snapshot.base_url().endswith("/releases/download/snapshot-v2/")


@pytest.mark.parametrize("changes", [
    {"latitude": "90.5"}, {"latitude": "-91"}, {"longitude": "180.1"}, {"longitude": "-181"},
    {"latitude": ""}, {"longitude": ""}, {"latitude": "NaN"},
])
def test_step4b_coordinates_out_of_range_or_null(mutate, changes):  # noqa: F811
    entries = _entries_with(**changes)
    with pytest.raises(snapshot.SnapshotError) as info:
        snapshot.verify(mutate(lambda e: e.update(entries)))
    assert str(info.value) == "La tabla core.event_current tiene coordenadas fuera de rango"


def test_step4b_boundaries_are_accepted(mutate):  # noqa: F811
    entries = _entries_with(latitude="-90", longitude="180")
    snapshot.verify(mutate(lambda e: e.update(entries)))


def test_step4c_archive_over_10_mb(mutate):  # noqa: F811
    # Random base64 text compresses to about 75 %: 16 MB of it is well above the cap.
    big = base64.b64encode(os.urandom(12_000_000)).decode()
    entries = _entries_with(place=big)
    archive = mutate(lambda e: e.update(entries))
    assert archive.stat().st_size > 10 * 1000 * 1000
    with pytest.raises(snapshot.SnapshotError) as info:
        snapshot.verify(archive)
    assert str(info.value) == "La instantánea supera 10 MB"


def test_version_1_snapshot_is_rejected_with_exact_message(mutate):  # noqa: F811
    def old(entries):
        entries[MANIFEST_ENTRY] = json.dumps(support.manifest_for(entries, schema_version=1)).encode()

    with pytest.raises(snapshot.SnapshotError) as info:
        snapshot.verify(mutate(old))
    assert str(info.value) == "Esta instantánea es de la versión 1 y este cuaderno espera la 2"


def test_place_with_accents_and_empty_are_preserved(good):  # noqa: F811
    entries = support.read_entries(good)
    header, rows = snapshot._read_csv(entries["event_current.csv"])
    place = {row[0]: row[header.index("place")] for row in rows}
    assert place["us0001"] == "Península Ibérica"
    assert place["us0003"] == ""
    assert place["us0004"] == "Océano"
    lat = {row[0]: float(row[header.index("latitude")]) for row in rows}
    assert lat["us0001"] == 40.4


def test_generate_keeps_place_and_coordinates(origin, tmp_path):  # noqa: F811
    archive, _ = snapshot.generate(
        lambda: psycopg.connect(origin), tmp_path / "out", support.QUERIES_PATH, now_schema="fixed")
    csv_data = support.read_entries(archive)["event_current.csv"].decode("utf-8")
    assert "Península Ibérica" in csv_data and "10 km N of Lisboa" in csv_data


def test_generate_over_cap_fails_and_writes_nothing(origin, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(snapshot, "MAX_ARCHIVE_BYTES", 100)
    out = tmp_path / "out"
    with pytest.raises(snapshot.SnapshotError) as info:
        snapshot.generate(lambda: psycopg.connect(origin), out, support.QUERIES_PATH, now_schema="fixed")
    assert str(info.value) == "La instantánea supera 10 MB"
    assert list(out.iterdir()) == []
