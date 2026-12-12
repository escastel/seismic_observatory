"""The queries of db/queries/panel.sql (spec 021, T006 y T007) against an independent recount.

Each query runs on the embedded engine over the synthetic snapshot of support.py and, when
PANEL_REAL_SNAPSHOT points to an existing snapshot, over that one too. The expected rows are
counted in Python with the csv module, straight from the CSV entries of the same archive: no SQL
takes part in them. Nothing here fixes figures; the tests adapt to whatever rows each snapshot holds.
"""

import csv
import datetime as dt
import io
import math
import os
import re
import statistics
from collections import Counter
from pathlib import Path

import pytest

from dashboard import engine
from dashboard import queries as queries_module
from tests.dashboard import support

PANEL_PATH = Path(__file__).resolve().parents[2] / "db" / "queries" / "panel.sql"
UTC = dt.timezone.utc
SINCE = dt.datetime(2024, 1, 1, tzinfo=UTC)
OK_OUTCOMES = ("ok", "not_modified")

COLUMNS = {
    "panel-quality-daily": ["day", "events_m4", "depth10_m4", "feed_events", "feed_revised",
                            "feed_negative_depth", "feed_negative_flagged"],
    "panel-mag-types-daily": ["day", "mag_type", "events"],
    "panel-quarantine-daily": ["day", "entries"],
    "panel-profile": ["field", "sort_order", "data_type", "total", "missing", "min_text", "max_text",
                      "distinct_values", "anomaly_count", "anomaly_label"],
    "panel-profile-totals": ["events", "versions", "duplicated_ids", "revised_events", "negative_depth",
                             "negative_depth_flagged", "depth10", "no_country", "no_magnitude",
                             "negative_magnitude", "mag_types"],
    "panel-extractions-daily": ["day", "source", "purpose", "requests", "succeeded", "failed", "retried",
                                "duration_ms_sum", "duration_ms_median", "no_duration"],
    "panel-ingestion-daily": ["day", "source", "events"],
    "panel-pipeline-totals": ["requests", "first_request", "last_request", "events", "versions", "quarantine"],
}
NAMES = tuple(COLUMNS)
# Only the profile has a meaningful order; the rest are compared as sets of rows.
ORDERED = {"panel-profile"}

# Labels of the anomalies of panel-profile, exactly as panel.sql writes them.
PROFILE_LABELS = {
    "event_id": "eventos con más de una versión (revisados)",
    "magnitude": "magnitud negativa",
    "mag_type": "sin tipo de magnitud (escalas distintas en distinct_values)",
    "depth_km": "profundidad negativa o de exactamente 10 km",
    "latitude": "fuera de ±90",
    "longitude": "fuera de ±180",
    "country_id": "sin país",
}


# --- reading the CSV entries ----------------------------------------------------------------------

def _read(entries, table):
    return list(csv.DictReader(io.StringIO(entries[f"{table}.csv"].decode("utf-8"))))


def _text(value):
    """Text columns: an empty field is NULL for the database."""
    return value or None


def _number(value):
    return float(value) if value else None


def _instant(value):
    """A timestamptz as written by COPY (e.g. '2026-11-20 11:10:00+00'), as an aware UTC datetime."""
    if not value:
        return None
    text = value.replace(" ", "T", 1)
    if re.search(r"[+-]\d{2}$", text):
        text += ":00"
    return dt.datetime.fromisoformat(text).astimezone(UTC)


def _flags(value):
    return [flag for flag in value.strip("{}").split(",") if flag]


def _pg_float(value):
    """A double precision as PostgreSQL writes it with ::text (10 -> '10', 4.5 -> '4.5')."""
    if value is None:
        return None
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return repr(value)


def _real_events(entries):
    """Every real event of event_current (the rule of panel.sql), with typed values."""
    events = []
    for row in _read(entries, "event_current"):
        flags = _flags(row["quality_flags"])
        if row["event_id"].startswith("synthetic-") or "synthetic" in flags:
            continue
        events.append({
            "event_id": row["event_id"],
            "source": row["source"],
            "time": _instant(row["event_time"]),
            "magnitude": _number(row["magnitude"]),
            "mag_type": _text(row["mag_type"]),
            "depth": _number(row["depth_km"]),
            "latitude": _number(row["latitude"]),
            "longitude": _number(row["longitude"]),
            "country": _text(row["country_id"]),
            "flags": flags,
            "ingested": _instant(row["first_ingested_at"]),
        })
    return events


# --- the independent recount ----------------------------------------------------------------------

def _quality_daily(events, versions):
    days = {}
    for event in events:
        counts = days.setdefault(event["time"].date().isoformat(), Counter())
        if event["magnitude"] is not None and event["magnitude"] >= 4:
            counts["events_m4"] += 1
            if event["depth"] == 10:
                counts["depth10_m4"] += 1
        if event["source"] == "usgs_feed":
            counts["feed_events"] += 1
            if versions[event["event_id"]] > 1:
                counts["feed_revised"] += 1
            if event["depth"] is not None and event["depth"] < 0:
                counts["feed_negative_depth"] += 1
                if "negative_depth" in event["flags"]:
                    counts["feed_negative_flagged"] += 1
    return [[day] + [counts[key] for key in COLUMNS["panel-quality-daily"][1:]]
            for day, counts in sorted(days.items())]


def _mag_types_daily(events):
    counts = Counter()
    for event in events:
        if event["magnitude"] is not None and event["magnitude"] >= 4:
            counts[(event["time"].date().isoformat(), event["mag_type"] or "(sin tipo)")] += 1
    return [[day, mag_type, n] for (day, mag_type), n in sorted(counts.items())]


def _quarantine_daily(entries):
    counts = Counter()
    for row in _read(entries, "quarantine"):
        if row["is_synthetic"] not in ("t", "true"):
            counts[_instant(row["quarantined_at"]).date().isoformat()] += 1
    return [[day, n] for day, n in sorted(counts.items())]


def _profile(events, versions):
    ids = [e["event_id"] for e in events]
    specs = [
        # field, data_type, values, text of a value, anomaly count, label
        ("event_id", "texto", ids, str,
         sum(1 for i in ids if versions[i] > 1), PROFILE_LABELS["event_id"]),
        ("event_time", "fecha UTC", [e["time"] for e in events],
         lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ"), 0, None),
        ("magnitude", "decimal", [e["magnitude"] for e in events], _pg_float,
         sum(1 for e in events if e["magnitude"] is not None and e["magnitude"] < 0), PROFILE_LABELS["magnitude"]),
        ("mag_type", "texto", [e["mag_type"] for e in events], str,
         sum(1 for e in events if e["mag_type"] is None), PROFILE_LABELS["mag_type"]),
        ("depth_km", "decimal", [e["depth"] for e in events], _pg_float,
         sum(1 for e in events if e["depth"] is not None and (e["depth"] < 0 or e["depth"] == 10)),
         PROFILE_LABELS["depth_km"]),
        ("latitude", "decimal", [e["latitude"] for e in events], _pg_float,
         sum(1 for e in events if e["latitude"] is not None and (e["latitude"] < -90 or e["latitude"] > 90)),
         PROFILE_LABELS["latitude"]),
        ("longitude", "decimal", [e["longitude"] for e in events], _pg_float,
         sum(1 for e in events if e["longitude"] is not None and (e["longitude"] < -180 or e["longitude"] > 180)),
         PROFILE_LABELS["longitude"]),
        ("country_id", "texto", [e["country"] for e in events], str,
         sum(1 for e in events if e["country"] is None), PROFILE_LABELS["country_id"]),
    ]
    rows = []
    total = len(events)
    for order, (field, data_type, values, to_text, anomalies, label) in enumerate(specs, start=1):
        present = [v for v in values if v is not None]
        low = to_text(min(present)) if present else None
        high = to_text(max(present)) if present else None
        rows.append([field, order, data_type, total, total - len(present), low, high,
                     len(set(present)), anomalies, label])
    return rows


def _profile_totals(events, versions):
    ids = [e["event_id"] for e in events]
    negative_depth = [e for e in events if e["depth"] is not None and e["depth"] < 0]
    return [[
        len(events),
        sum(versions[i] for i in ids),
        len(ids) - len(set(ids)),
        sum(1 for i in ids if versions[i] > 1),
        len(negative_depth),
        sum(1 for e in negative_depth if "negative_depth" in e["flags"]),
        sum(1 for e in events if e["depth"] == 10),
        sum(1 for e in events if e["country"] is None),
        sum(1 for e in events if e["magnitude"] is None),
        sum(1 for e in events if e["magnitude"] is not None and e["magnitude"] < 0),
        len({e["mag_type"] for e in events if e["mag_type"] is not None}),
    ]]


def _extractions_daily(entries):
    groups = {}
    for row in _read(entries, "extraction"):
        if row["purpose"] == "replay_selection":
            continue
        key = (_instant(row["requested_at"]).date().isoformat(), row["source"], row["purpose"])
        groups.setdefault(key, []).append(row)
    rows = []
    for key in sorted(groups):
        group = groups[key]
        durations = [int(r["duration_ms"]) for r in group if r["duration_ms"]]
        rows.append(list(key) + [
            len(group),
            sum(1 for r in group if r["outcome"] in OK_OUTCOMES),
            sum(1 for r in group if r["outcome"] not in OK_OUTCOMES),
            sum(1 for r in group if int(r["attempt_count"]) > 1),
            sum(durations) if durations else None,
            statistics.median(durations) if durations else None,
            sum(1 for r in group if not r["duration_ms"]),
        ])
    return rows


def _ingestion_daily(events):
    counts = Counter((e["ingested"].date().isoformat(), e["source"]) for e in events)
    return [[day, source, n] for (day, source), n in sorted(counts.items())]


def _pipeline_totals(entries, events, versions):
    requested = [_instant(r["requested_at"]) for r in _read(entries, "extraction")
                 if r["purpose"] != "replay_selection"]
    quarantine = sum(1 for r in _read(entries, "quarantine") if r["is_synthetic"] not in ("t", "true"))
    return [[
        len(requested),
        min(requested).isoformat() if requested else None,
        max(requested).isoformat() if requested else None,
        len(events),
        sum(versions[e["event_id"]] for e in events),
        quarantine,
    ]]


def recount(entries):
    """The expected rows of every query of panel.sql, from the CSV entries of one snapshot."""
    events = _real_events(entries)
    versions = Counter(row["event_id"] for row in _read(entries, "event_version"))
    since = [e for e in events if e["time"] >= SINCE]
    return {
        "panel-quality-daily": _quality_daily(since, versions),
        "panel-mag-types-daily": _mag_types_daily(since),
        "panel-quarantine-daily": _quarantine_daily(entries),
        "panel-profile": _profile(events, versions),
        "panel-profile-totals": _profile_totals(events, versions),
        "panel-extractions-daily": _extractions_daily(entries),
        "panel-ingestion-daily": _ingestion_daily(events),
        "panel-pipeline-totals": _pipeline_totals(entries, events, versions),
    }


# --- comparison -----------------------------------------------------------------------------------

def _same(got, want):
    if isinstance(got, bool) or isinstance(want, bool):
        return got == want
    if isinstance(got, (int, float)) and isinstance(want, (int, float)):
        return math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9)
    return got == want


def _sort_key(row):
    return tuple(
        "" if v is None else (f"{float(v):.9g}" if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v))
        for v in row
    )


def _differences(name, got, want):
    """Rows that differ, as text; an empty list means 0 differences."""
    if name not in ORDERED:
        got, want = sorted(got, key=_sort_key), sorted(want, key=_sort_key)
    problems = []
    if len(got) != len(want):
        problems.append(f"{len(got)} filas frente a {len(want)} del recuento")
    for index, (row, expected) in enumerate(zip(got, want), start=1):
        if len(row) != len(expected) or not all(_same(a, b) for a, b in zip(row, expected)):
            problems.append(f"fila {index}: {row} frente a {expected}")
    return problems


# --- fixtures and tests ---------------------------------------------------------------------------

class _Snapshot:
    def __init__(self, label, opened, entries):
        self.label = label
        self.engine = opened
        self.entries = entries
        self.expected = recount(entries)


@pytest.fixture(scope="module", params=["synthetic", "real"])
def snapshot(request, tmp_path_factory):
    if request.param == "synthetic":
        archive = support.build_snapshot(tmp_path_factory.mktemp("panel-queries"))
    else:
        path = os.environ.get("PANEL_REAL_SNAPSHOT", "")
        if not path or not Path(path).is_file():
            pytest.skip("PANEL_REAL_SNAPSHOT no apunta a una instantánea existente")
        archive = Path(path)
    opened = engine.open_snapshot(archive, PANEL_PATH)
    try:
        yield _Snapshot(request.param, opened, support.read_entries(archive))
    finally:
        opened.close()


def test_panel_file_defines_the_eight_contract_queries():
    queries = queries_module.load_queries(PANEL_PATH)
    assert list(queries) == list(NAMES)
    for name, body in queries.items():
        assert "core." in body, name
        assert not re.search(r"\breplay\.", body), name
        assert "current_setting" not in body, name
        assert not re.search(r"^\s*SET\s", body, flags=re.MULTILINE), name


@pytest.mark.parametrize("name", NAMES)
def test_query_matches_the_independent_recount(snapshot, name):
    columns, rows = snapshot.engine.run(name)
    assert columns == COLUMNS[name], snapshot.label
    problems = _differences(name, rows, snapshot.expected[name])
    assert problems == [], f"{snapshot.label}: {len(problems)} diferencias en {name}: {problems[:5]}"
