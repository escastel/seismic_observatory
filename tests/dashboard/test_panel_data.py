"""dashboard/panel_data.py (spec 021, T010) against independent recounts filtered by date.

The recounts read the CSV entries of the same synthetic snapshot with the csv module: no SQL and no
panel_data code takes part in the expected figures.
"""

import csv
import datetime as dt
import io
from pathlib import Path

import pytest

from dashboard import engine, panel_data
from tests.dashboard import support

QUERIES_DIR = Path(__file__).resolve().parents[2] / "db" / "queries"
REF = support.REFERENCE_TIME


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    archive = support.build_snapshot(tmp_path_factory.mktemp("panel-data"))
    eng = engine.open_snapshot(archive, QUERIES_DIR / "panel.sql")
    try:
        entries = support.read_entries(archive)
        frames = panel_data.load_frames(eng, QUERIES_DIR)
    finally:
        eng.close()
    return frames, entries


def rows(entries, table):
    return list(csv.DictReader(io.StringIO(entries[f"{table}.csv"].decode("utf-8"))))


def day(text):
    return dt.date.fromisoformat(text[:10])


def between(items, key, start, end):
    return [r for r in items if start <= day(r[key]) < end]


def real(entries):
    return [r for r in rows(entries, "event_current") if not r["event_id"].startswith("synthetic-")]


def kpi(items, key):
    return next(k for k in items if k["key"] == key)


MARCH26 = (dt.date(2026, 3, 1), dt.date(2026, 4, 1))
MARCH25 = (dt.date(2025, 3, 1), dt.date(2025, 4, 1))
FEB26 = (dt.date(2026, 2, 1), dt.date(2026, 3, 1))


def test_depth10_kpi_matches_recount_and_year_ago_reference(data):
    frames, entries = data
    k = kpi(panel_data.quality_kpis(frames, REF, "2026-03"), "depth10")

    def share(bounds):
        m4 = [r for r in between(real(entries), "event_time", *bounds) if r["magnitude"] and float(r["magnitude"]) >= 4]
        return 100.0 * sum(r["depth_km"] == "10" for r in m4) / len(m4)

    assert k["current"] == pytest.approx(share(MARCH26))
    assert k["reference"] == pytest.approx(share(MARCH25))
    assert k["reference_kind"] == "año anterior"
    assert k["change"] == pytest.approx(share(MARCH26) - share(MARCH25))
    assert len(k["spark_current"]) == 31 and len(k["spark_reference"]) == 31


def test_feed_kpis_use_previous_period_and_nd_when_reference_is_zero(data):
    frames, entries = data
    items = panel_data.quality_kpis(frames, REF, "2026-03")
    feed = [r for r in between(real(entries), "event_time", *MARCH26) if r["source"] == "usgs_feed"]
    versions = {}
    for r in rows(entries, "event_version"):
        versions[r["event_id"]] = versions.get(r["event_id"], 0) + 1
    revised = kpi(items, "revised")
    assert revised["current"] == pytest.approx(100.0 * sum(versions[r["event_id"]] > 1 for r in feed) / len(feed))
    assert revised["reference_kind"] == "periodo anterior"
    assert revised["reference"] is None and revised["change"] is None  # February 2026: no feed events
    negative = kpi(items, "negative_depth")
    assert negative["current"] == sum(float(r["depth_km"]) < 0 for r in feed)
    assert negative["reference"] == 0 and negative["change"] is None
    assert kpi(items, "quarantine")["current"] == 0


def test_year_period_is_weekly_and_references_previous_year(data):
    frames, entries = data
    items = panel_data.quality_kpis(frames, REF, "2026-ytd")
    quarantine = kpi(items, "quarantine")
    inside = [r for r in rows(entries, "quarantine") if r["is_synthetic"] == "f"
              and dt.date(2026, 1, 1) <= day(r["quarantined_at"]) < dt.date(2026, 11, 20)]
    assert quarantine["current"] == len(inside) == 1
    assert quarantine["reference_period"] == (dt.date(2025, 1, 1), dt.date(2026, 1, 1))
    assert quarantine["change"] is None
    assert quarantine["step"] == "semana" and len(quarantine["spark_current"]) == 47  # 323 days


def test_weekly_depth10_line(data):
    frames, entries = data
    line = panel_data.depth10_weekly(frames, REF, "2026-03")
    assert line["year"] == 2026

    def week_share(year, week):
        m4 = [r for r in real(entries) if r["magnitude"] and float(r["magnitude"]) >= 4
              and day(r["event_time"]).isocalendar()[:2] == (year, week)]
        return 100.0 * sum(r["depth_km"] == "10" for r in m4) / len(m4) if m4 else None

    for year, key in ((2026, "current"), (2025, "previous")):
        for week in (10, 11, 12, 13, 47):
            expected = week_share(year, week)
            got = line[key][week - 1]
            assert (got is None) == (expected is None)
            if expected is not None:
                assert got == pytest.approx(expected)
    assert line["last_week"] == 47  # 2026-11-18 is the newest M >= 4 event with data
    assert line["last_value"] == pytest.approx(week_share(2026, 47))


def test_mag_types_current_vs_reference(data):
    frames, entries = data
    result = panel_data.mag_types(frames, REF, "2026-03")

    def counts(bounds):
        out = {}
        for r in between(real(entries), "event_time", *bounds):
            if r["magnitude"] and float(r["magnitude"]) >= 4:
                key = r["mag_type"] or "(sin tipo)"
                out[key] = out.get(key, 0) + 1
        return out

    cur, ref = counts(MARCH26), counts(MARCH25)
    assert {r["mag_type"] for r in result} == set(cur) | set(ref)
    for r in result:
        assert r["current_events"] == cur.get(r["mag_type"], 0)
        assert r["reference_events"] == ref.get(r["mag_type"], 0)
        assert r["current"] == pytest.approx(100.0 * cur.get(r["mag_type"], 0) / sum(cur.values()))
    shares = [r["current"] for r in result]
    assert shares == sorted(shares, reverse=True)


def test_profile_rows_carry_fixed_decisions(data):
    frames, entries = data
    result = panel_data.profile(frames)
    by_field = {r["field"]: r for r in result["rows"]}
    assert list(by_field) == list(panel_data.DECISIONS)
    assert all(r["decision"] == panel_data.DECISIONS[r["field"]] for r in result["rows"])
    events = real(entries)
    assert by_field["magnitude"]["missing"] == sum(not r["magnitude"] for r in events)
    assert by_field["magnitude"]["highlight"] is True
    assert by_field["country_id"]["missing"] == sum(not r["country_id"] for r in events)
    assert result["totals"]["events"] == len(events)
    assert len(panel_data.depth10_by_magnitude(frames)) == 3


def test_pipeline_kpis_exclude_replay_and_nd_without_reference(data):
    frames, entries = data
    result = panel_data.pipeline_kpis(frames, REF, "2026-03")
    reqs = [r for r in between(rows(entries, "extraction"), "requested_at", *MARCH26) if r["purpose"] != "replay_selection"]
    ok = [r for r in reqs if r["outcome"] in ("ok", "not_modified")]
    got = {k["key"]: k for k in result["kpis"]}
    assert result["has_requests"] is True and result["no_requests_text"] is None
    assert got["requests"]["current"] == len(reqs) == 4
    assert got["success_pct"]["current"] == pytest.approx(100.0 * len(ok) / len(reqs))
    assert got["retried"]["current"] == sum(int(r["attempt_count"]) > 1 for r in reqs)
    durations = [float(r["duration_ms"]) for r in reqs if r["duration_ms"]]
    assert got["mean_ms"]["current"] == pytest.approx(sum(durations) / len(durations))
    assert result["no_duration"] == sum(1 for r in reqs if not r["duration_ms"])
    assert all(got[k]["reference"] in (0, None) and got[k]["change"] is None for k in got)
    assert got["requests"]["reference_kind"] == "periodo anterior"


def test_period_without_requests_flags_registry_start(data):
    frames, _ = data
    result = panel_data.pipeline_kpis(frames, REF, "2026-10")
    assert result["has_requests"] is False
    assert result["no_requests_text"] == ("El registro de consultas empieza el 10 mar 2026; "
                                          "este periodo no tiene consultas registradas")
    assert all(d["succeeded"] == 0 and d["failed"] == 0 for d in panel_data.requests_per_day(frames, REF, "2026-10"))


def test_requests_per_day_and_totals(data):
    frames, entries = data
    days = panel_data.requests_per_day(frames, REF, "2026-03")
    assert len(days) == 31 and days[0]["day"] == dt.date(2026, 3, 1)
    reqs = [r for r in between(rows(entries, "extraction"), "requested_at", *MARCH26) if r["purpose"] != "replay_selection"]
    assert sum(d["succeeded"] for d in days) == sum(r["outcome"] in ("ok", "not_modified") for r in reqs)
    assert sum(d["failed"] for d in days) == sum(r["outcome"] not in ("ok", "not_modified") for r in reqs)
    totals = panel_data.pipeline_totals(frames, REF, "2026-03")
    assert totals["requests"] == len(reqs)
    ingested = between([r for r in real(entries)], "first_ingested_at", *MARCH26)
    assert totals["events_ingested"] == len(ingested)
    assert totals["versions_total"] == len(rows(entries, "event_version"))
    assert totals["events_total"] == len(real(entries))


def test_freshness_flags_more_than_seven_days():
    generated = "2026-11-20T12:00:00+00:00"
    fresh = panel_data.freshness(REF, generated, now=dt.datetime(2026, 11, 27, 12, tzinfo=dt.timezone.utc))
    assert fresh["age_days"] == 7 and fresh["stale"] is False
    old = panel_data.freshness(REF, generated, now=dt.datetime(2026, 11, 28, 13, tzinfo=dt.timezone.utc))
    assert old["age_days"] == 8 and old["stale"] is True


def test_unknown_period_raises(data):
    frames, _ = data
    with pytest.raises(ValueError):
        panel_data.quality_kpis(frames, REF, "1999")


# --- spec 022: "last-30d" ------------------------------------------------------------------------------

def test_last_30d_period_info_has_previous_of_thirty_days_and_daily_step():
    info = panel_data.period_info(REF, "last-30d")
    assert info["kind"] == "recent"
    assert (info["start"], info["end"]) == (dt.date(2026, 10, 21), dt.date(2026, 11, 20))
    assert info["previous"] == (dt.date(2026, 9, 21), dt.date(2026, 10, 21))
    assert (info["previous"][1] - info["previous"][0]).days == 30 == (info["end"] - info["start"]).days
    assert info["year_ago"] == (dt.date(2025, 10, 21), dt.date(2025, 11, 20))
    assert info["weekly"] is False
    assert info["ref_label"] == "mismas fechas de 2025"


def test_kinds_of_the_other_periods_keep_their_previous():
    month = panel_data.period_info(REF, "2026-03")
    assert month["kind"] == "month" and month["previous"] == (dt.date(2026, 2, 1), dt.date(2026, 3, 1))
    year = panel_data.period_info(REF, "2025")
    assert year["kind"] == "year" and year["previous"] == (dt.date(2024, 1, 1), dt.date(2025, 1, 1))


def test_last_30d_kpis_nd_when_reference_is_zero(data):
    frames, entries = data
    items = panel_data.quality_kpis(frames, REF, "last-30d")
    assert all(k["step"] == "día" and len(k["spark_current"]) == 30 for k in items)
    assert kpi(items, "revised")["reference_period"] == (dt.date(2026, 9, 21), dt.date(2026, 10, 21))
    assert kpi(items, "revised")["reference_kind"] == "periodo anterior"
    negative = kpi(items, "negative_depth")
    assert negative["reference"] == 0 and negative["change"] is None
    # depth10 compares with the same dates one year before, where the snapshot has no events: ND as well
    depth = kpi(items, "depth10")
    assert depth["reference_period"] == (dt.date(2025, 10, 21), dt.date(2025, 11, 20))
    assert depth["reference"] is None and depth["change"] is None
    # the four real events of the sample that fall in the window are counted
    inside = [r for r in between(real(entries), "event_time", dt.date(2026, 10, 21), dt.date(2026, 11, 20))
              if r["source"] == "usgs_feed" and r["magnitude"]]
    assert len(inside) == 1  # us0004 only: us0001 and us0002 are on the day of the reference time


def test_last_30d_pipeline_kpis_have_no_change_with_zero_reference(data):
    frames, entries = data
    result = panel_data.pipeline_kpis(frames, REF, "last-30d")
    window = (dt.date(2026, 10, 21), dt.date(2026, 11, 20))
    reqs = [r for r in between(rows(entries, "extraction"), "requested_at", *window) if r["purpose"] != "replay_selection"]
    got = {k["key"]: k for k in result["kpis"]}
    assert got["requests"]["current"] == len(reqs) > 0
    assert got["requests"]["reference_period"] == (dt.date(2026, 9, 21), dt.date(2026, 10, 21))
    assert all(got[k]["reference"] in (0, None) and got[k]["change"] is None for k in got)
    assert all(len(got[k]["spark_current"]) == 30 for k in got)
