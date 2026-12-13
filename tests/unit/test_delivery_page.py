"""Unit tests of dashboard/delivery.py (spec 020, T008). No database, no network."""

import datetime as dt
import json
import re

import pytest

from dashboard import delivery

REF = dt.datetime(2026, 12, 12, 9, 0, tzinfo=dt.timezone.utc)


def ids(reference):
    return [p["id"] for p in delivery.periods(reference)]


def test_periods_reference_december_2026():
    items = delivery.periods(REF)
    got = [p["id"] for p in items]
    assert got[0] == "last-30d"  # spec 022: the recent period goes first
    assert got[1] == "2025-01" and got[12] == "2025-12" and got[13] == "2026-01"
    assert "2026-11" in got and "2026-12" not in got
    assert "2025" in got and "2026" not in got and got[-1] == "2026-ytd"
    by_id = {p["id"]: p for p in items}
    assert by_id["2026-11"]["label"] == "noviembre de 2026"
    assert by_id["2026-11"]["start"] == "2026-11-01T00:00:00+00:00"
    assert by_id["2026-11"]["end"] == "2026-12-01T00:00:00+00:00"
    assert by_id["2025"]["label"] == "2025"
    assert by_id["2026-ytd"]["label"] == "2026 hasta el 11 dic"
    assert by_id["2026-ytd"]["end"] == "2026-12-12T00:00:00+00:00"


def test_periods_leap_february_and_year_change():
    items = {p["id"]: p for p in delivery.periods(dt.datetime(2028, 3, 5, tzinfo=dt.timezone.utc))}
    assert items["2028-02"]["end"] == "2028-03-01T00:00:00+00:00"
    assert items["2027"]["end"] == "2028-01-01T00:00:00+00:00"
    assert items["2028-ytd"]["label"] == "2028 hasta el 4 mar"
    jan = delivery.periods(dt.datetime(2027, 1, 1, 3, tzinfo=dt.timezone.utc))
    got = [p["id"] for p in jan]
    assert got[-1] == "2026"  # no complete day yet in 2027: no year-to-date
    assert "2026-12" in got and "2027-01" not in got
    assert delivery.default_filters(dt.datetime(2027, 1, 1, 3, tzinfo=dt.timezone.utc))["period"] == "last-30d"


def test_default_filters():
    # Spec 022: the panel and the notebook open in the last 30 complete UTC days (before: the last month).
    assert delivery.default_filters(REF) == {"period": "last-30d", "mag_lo": 4.0, "mag_hi": 9.0, "area": "all"}


def test_recent_period_spec_022():
    ref = dt.datetime(2026, 12, 13, 6, 30, tzinfo=dt.timezone.utc)
    recent = delivery.periods(ref)[0]
    assert recent == {"id": "last-30d", "kind": "recent", "label": "Últimos 30 días (hasta el 12 dic)",
                      "ref_label": "mismas fechas de 2025",
                      "start": "2026-11-13T00:00:00+00:00", "end": "2026-12-13T00:00:00+00:00"}


def test_recent_period_at_midnight_ends_the_day_before():
    recent = delivery.periods(dt.datetime(2026, 12, 13, 0, 0, 0, tzinfo=dt.timezone.utc))[0]
    assert recent["end"] == "2026-12-13T00:00:00+00:00"  # 13 dic not included: it has not started
    assert recent["label"] == "Últimos 30 días (hasta el 12 dic)"


def test_recent_period_across_leap_day_and_year_change():
    # 2028-03-15: [2028-02-14, 2028-03-15) includes 29 feb; the reference keeps the same rule as every period.
    from dashboard import aggregate as agg
    ref = dt.datetime(2028, 3, 15, 12, tzinfo=dt.timezone.utc)
    payload = {"periods": delivery.periods(ref)}
    b = agg.period_bounds(payload, "last-30d")
    day = lambda s: dt.datetime.fromtimestamp(s, dt.timezone.utc).date().isoformat()
    assert (day(b["start"]), day(b["end"])) == ("2028-02-14", "2028-03-15")
    assert (day(b["rstart"]), day(b["rend"])) == ("2027-02-14", "2027-03-15")
    jan = delivery.periods(dt.datetime(2027, 1, 10, tzinfo=dt.timezone.utc))[0]
    assert jan["start"] == "2026-12-11T00:00:00+00:00" and jan["ref_label"] == "mismas fechas de 2025"


def test_existing_periods_unchanged_and_labelled():
    items = delivery.periods(REF)
    by_id = {p["id"]: p for p in items}
    for p in items:
        assert {"id", "kind", "label", "ref_label", "start", "end"} <= set(p)
    assert by_id["2026-11"]["kind"] == "month" and by_id["2026-11"]["ref_label"] == "noviembre de 2025"
    assert by_id["2025"]["kind"] == "year" and by_id["2025"]["ref_label"] == "2024"
    assert by_id["2026-ytd"]["kind"] == "ytd" and by_id["2026-ytd"]["ref_label"] == "2025 hasta el 11 dic"
    assert [p["id"] for p in items[1:]] == [p for p in ids(REF) if p != "last-30d"]


def make_events():
    pd = pytest.importorskip("pandas")
    return pd.DataFrame({
        "event_id": ["a", "b", "c", "d"],
        "event_time": pd.to_datetime(["2026-11-02 10:00", "2026-11-01 00:00", "2026-11-03 05:30",
                                      "2026-11-04 01:00"], utc=True),
        "magnitude": [4.64, 6.2, 3.1, 5.0],
        "depth_km": [10.04, None, 5.0, 33.0],
        "latitude": [35.123, -10.5, 0.0, 1.0],
        "longitude": [139.456, 160.0, 0.0, 2.0],
        "place": ["12 km SSW of <b>X</b>", None, "low", "<script>alert(1)</script>"],
        "country_id": ["JPN", None, "AAA", "ARG"],
        "country_name": ["Japón", None, "Zeta", "Argentina"],
        "is_sea": [False, True, False, False],
        "in_scope": [True, True, False, True],
    })


def test_pack_columns_and_scope():
    payload = delivery.pack(make_events(), REF, "base")
    assert payload["schema"] == 1 and payload["origin"] == "base"
    assert payload["reference_time"] == "2026-12-12T09:00:00+00:00"
    assert payload["countries"] == [["ARG", "Argentina"], ["JPN", "Japón"]]
    ev = payload["events"]
    assert set(ev) == {"t", "m", "d", "lat", "lon", "c", "p"}
    assert len({len(v) for v in ev.values()}) == 1 and len(ev["t"]) == 3
    assert ev["t"] == sorted(ev["t"])
    assert ev["m"] == [6.2, 4.64, 5.0]  # full precision: the JS aggregation must match pandas
    assert ev["d"] == [None, 10.04, 33.0]
    assert ev["c"] == [-1, 1, 0]
    assert ev["lat"][1] == 35.12 and ev["lon"][1] == 139.46
    assert ev["p"][0] == ""
    text = json.dumps(payload)
    assert "event_id" not in text and '"a"' not in text


@pytest.fixture
def assets(tmp_path):
    (tmp_path / "delivery.css").write_text(".dlv-root{color:#111}", encoding="utf-8")
    (tmp_path / "delivery.js").write_text("window.dlv=1;", encoding="utf-8")
    (tmp_path / "delivery_aggregate.js").write_text("window.DeliveryAggregate={};", encoding="utf-8")
    (tmp_path / "world_outline.json").write_text("[[[0,0],[1,1]]]", encoding="utf-8")
    return tmp_path


@pytest.fixture
def stub_plotly(monkeypatch):
    plotly_offline = pytest.importorskip("plotly.offline")
    monkeypatch.setattr(plotly_offline, "get_plotlyjs", lambda: "window.Plotly={};")


def test_render_standalone_is_self_contained(assets, stub_plotly):
    payload = delivery.pack(make_events(), REF, "snapshot")
    html = delivery.render(payload, standalone=True, assets_dir=assets)
    assert html.startswith("<!DOCTYPE html>") and '<html lang="es">' in html and "<title>" in html
    for forbidden in ('src="http', "href=\"http", "@import", "src='http"):
        assert forbidden not in html
    assert ".dlv-root{color:#111}" in html and "window.DeliveryAggregate" in html and "window.Plotly" in html


def test_render_escapes_place_as_text(assets, stub_plotly):
    payload = delivery.pack(make_events(), REF, "base")
    html = delivery.render(payload, standalone=False, assets_dir=assets)
    assert "<script>alert(1)</script>" not in html
    assert "<b>X</b>" not in html
    uid = re.search(r'id="dlv-data-([0-9a-f]+)"', html).group(1)
    block = re.search(rf'<script type="application/json" id="dlv-data-{uid}">(.*?)</script>', html, re.S).group(1)
    assert json.loads(block)["events"]["p"] == ["", "12 km SSW of <b>X</b>", "<script>alert(1)</script>"]
    assert not html.startswith("<!DOCTYPE")


def test_render_uids_differ(assets, stub_plotly):
    payload = delivery.pack(make_events(), REF, "base")
    a = delivery.render(payload, standalone=False, assets_dir=assets)
    b = delivery.render(payload, standalone=False, assets_dir=assets)
    uid = lambda h: re.search(r'id="dlv-data-([0-9a-f]+)"', h).group(1)  # noqa: E731
    assert uid(a) != uid(b)


def test_render_without_assets(tmp_path, stub_plotly):
    html = delivery.render(delivery.pack(make_events(), REF, "base"), standalone=True, assets_dir=tmp_path)
    assert "dlv-root" in html


def test_make_engine_snapshot_and_errors():
    pytest.importorskip("sqlalchemy")
    pytest.importorskip("psycopg")

    class Fake:
        def connect(self):
            raise AssertionError("not called when building the engine")

    assert delivery.make_engine("snapshot", Fake()) is not None
    with pytest.raises(ValueError):
        delivery.make_engine("snapshot")
    with pytest.raises(ValueError):
        delivery.make_engine("other")


def test_make_engine_base_options(monkeypatch):
    pytest.importorskip("sqlalchemy")
    pytest.importorskip("psycopg")
    for name, value in {"DB_HOST": "h", "POSTGRES_DB": "d", "DB_READER_PASSWORD": "p"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("DB_PORT", raising=False)
    ro = delivery.make_engine("base")
    probe = delivery.make_write_probe_engine()
    assert ro.url.username == "observatory_reader" and ro.url.port == 5432
    assert "default_transaction_read_only" in ro.dialect.create_connect_args(ro.url)[1]["options"]
    assert "options" not in probe.dialect.create_connect_args(probe.url)[1]
    monkeypatch.delenv("DB_HOST")
    with pytest.raises(RuntimeError):
        delivery.make_engine("base")
