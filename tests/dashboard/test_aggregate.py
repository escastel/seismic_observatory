"""dashboard/aggregate.py must give the numbers of dashboard/assets/delivery_aggregate.js (spec 021, contracts/aggregate.md).

The JavaScript is run through tests/notebook/aggregate_cli.js (Node) and its compact output is compared with the same
compaction of the Python result. Needs `node`: its absence is a failure, not a skip.
"""

import json
import math
import os
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from dashboard import aggregate as agg
from dashboard import delivery

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "tests" / "notebook" / "aggregate_cli.js"
REFERENCE = "2026-11-20T12:00:00+00:00"
TOL = 1e-9


def _compact(a):
    """The Python twin of compact() in aggregate_cli.js."""
    k = a["kpis"]
    d = a["daily"]
    c = a["countries"]
    h = a["magnitude_hist"]
    p = a["depth_bands"]
    return {
        "kpis": {name: {"current": k["current"][i], "previous": k["previous"][i]} for i, name in enumerate(k["kpi"])},
        "daily": [
            {
                "position": pos,
                "events_current": d["events_current"][i],
                "events_previous": d["events_previous"][i],
                "max_mag_current": d["max_mag_current"][i],
                "max_mag_previous": d["max_mag_previous"][i],
                "strong_cum_current": d["strong_cum_current"][i],
                "strong_cum_previous": d["strong_cum_previous"][i],
                "sea_pct_current": d["sea_pct_current"][i],
                "sea_pct_previous": d["sea_pct_previous"][i],
            }
            for i, pos in enumerate(d["position"])
        ],
        "countries": [
            {"country_id": cid, "events_current": c["events_current"][i], "events_previous": c["events_previous"][i]}
            for i, cid in enumerate(c["country_id"])
        ],
        "sea": {"current": a["sea"]["sea_current"], "previous": a["sea"]["sea_previous"]},
        "magnitude_hist": [
            {"bin": b, "events_current": h["events_current"][i], "events_previous": h["events_previous"][i]}
            for i, b in enumerate(h["mag_bin"])
        ],
        "depth_bands": [
            {"band": b, "events_current": p["events_current"][i], "events_previous": p["events_previous"][i]}
            for i, b in enumerate(p["depth_band"])
        ],
        "missing": {
            "no_depth_current": a["missing"]["no_depth_current"],
            "no_depth_previous": a["missing"]["no_depth_previous"],
        },
        "map_points_count": len(a["map_points"]["magnitude"]),
    }


def _same(expected, got, path="$"):
    """Recursive comparison: numbers within TOL, everything else identical. Returns the first difference or None."""
    if isinstance(expected, dict) and isinstance(got, dict):
        if list(expected) != list(got):
            return f"{path}: keys {list(expected)} != {list(got)}"
        for key in expected:
            diff = _same(expected[key], got[key], f"{path}.{key}")
            if diff:
                return diff
        return None
    if isinstance(expected, list) and isinstance(got, list):
        if len(expected) != len(got):
            return f"{path}: length {len(expected)} != {len(got)}"
        for i, (e, g) in enumerate(zip(expected, got)):
            diff = _same(e, g, f"{path}[{i}]")
            if diff:
                return diff
        return None
    num = (int, float)
    if isinstance(expected, num) and isinstance(got, num) and not isinstance(expected, bool) and not isinstance(got, bool):
        return None if math.isclose(expected, got, rel_tol=0, abs_tol=TOL) else f"{path}: {expected} != {got}"
    return None if expected == got and type(expected) is type(got) else f"{path}: {expected!r} != {got!r}"


def _run_node(payload, filters):
    node = shutil.which("node")
    if node is None:
        # The panel image (run_app_tests.sh, PANEL_TEST_IMAGE=1) installs node: there its absence is a failure.
        # Other images (the general `tests` one) have no node, so the parity test is left to the panel image.
        if os.environ.get("PANEL_TEST_IMAGE") == "1":
            pytest.fail("node no esta instalado: la prueba de equivalencia con el JavaScript no puede ejecutarse")
        pytest.skip("sin node: la equivalencia con el JavaScript se prueba en la imagen del panel (run_app_tests.sh)")
    done = subprocess.run(
        [node, str(CLI)], input=json.dumps({"payload": payload, "filters": filters}),
        capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _combinations(payload):
    """The twelve combinations of the contract, built from the payload itself."""
    ids = [p["id"] for p in payload["periods"]]
    default = payload["default"]
    year = next(i for i in ids if i == "2025")
    ytd = next(i for i in ids if i.endswith("-ytd"))
    february = next(i for i in ids if i.endswith("-02"))
    wide = {"mag_lo": 4.0, "mag_hi": 9.0, "area": "all"}

    def f(period, **kw):
        return {**{"period": period}, **{**wide, **kw}}

    # Country with the most events in 2025 (computed with the Python side; the JS is compared on the result).
    top = agg.aggregate(payload, f(year))["countries"]["country_id"]
    top_country = top[0] if top else "ZZ"
    # A country with no events in the default period (or an unknown one).
    present = set(agg.aggregate(payload, f(default["period"]))["countries"]["country_id"])
    empty = next((c[0] for c in payload["countries"] if c[0] not in present), "ZZ")
    return {
        "default": dict(default),
        "year 2025": f(year),
        "year 2026": f(ytd),
        "february": f(february),
        "magnitude 6.0-9.0": f(default["period"], mag_lo=6.0, mag_hi=9.0),
        "magnitude 4.5-5.0": f(year, mag_lo=4.5, mag_hi=5.0),
        "top country": f(year, area=top_country),
        "sea": f(year, area="sea"),
        "no events": f(default["period"], area=empty),
        "last 30 days": f("last-30d"),
        "last 30 days sea": f("last-30d", area="sea"),
        "last 30 days M6+": f("last-30d", mag_lo=6.0, mag_hi=9.0),
    }


def _check(payload):
    combos = _combinations(payload)
    names = list(combos)
    expected = _run_node(payload, [combos[n] for n in names])
    assert len(expected) == len(names)
    for name, exp in zip(names, expected):
        got = _compact(agg.aggregate(payload, combos[name]))
        diff = _same(exp, got)
        assert diff is None, f"{name}: {diff}"
    return combos


def _synthetic_events():
    import pandas as pd  # noqa: PLC0415

    rnd = random.Random(21)
    countries = [("ES", "España"), ("PT", "Portugal"), ("JP", "Japón"), ("CL", "Chile"), ("ID", "Indonesia"),
                 ("TR", "Turquía"), ("NZ", "Nueva Zelanda")]
    magnitudes = [4.0, 4.49, 4.5, 4.99, 5.0, 5.96, 6.0, 6.5, 7.1, 8.0, 8.49, 8.5, 8.7, 9.0, 9.2, 3.0, float("nan")]
    depths = [0.0, 5.0, 10.0, 69.99, 70.0, 150.0, 300.0, 300.5, 600.0, -1.5, float("nan")]
    start = pd.Timestamp("2024-01-01T00:00:00Z")
    rows = []
    fixed = ["2024-02-29T23:59:59Z", "2024-03-01T00:00:00Z", "2025-03-01T00:00:00Z", "2025-02-28T23:59:59Z"]
    for n in range(4000):
        if n < len(fixed):
            when = pd.Timestamp(fixed[n])
        else:
            when = start + pd.Timedelta(seconds=rnd.randrange(0, 1056 * 86400 - 36000))
        sea = rnd.random() < 0.3
        # The last country only has events in 2024, so it has none in the default period.
        pool = countries[:-1] if when.year >= 2025 else countries
        cid, cname = (None, None) if sea else rnd.choice(pool if rnd.random() < 0.7 else pool[:2])
        rows.append({
            "event_time": when, "magnitude": rnd.choice(magnitudes) if n >= len(fixed) else 5.0,
            "depth_km": rnd.choice(depths), "latitude": rnd.uniform(-60, 60), "longitude": rnd.uniform(-179, 179),
            "place": rnd.choice(["10 km N of Somewhere", "", None]), "country_id": cid, "country_name": cname,
        })
    return pd.DataFrame(rows)


def test_synthetic_payload_matches_javascript():
    payload = delivery.pack(_synthetic_events(), REFERENCE, "test")
    combos = _check(payload)
    assert len(combos) == 12
    # The comparison is only worth something if the combinations are not all empty.
    assert agg.aggregate(payload, combos["year 2025"])["kpis"]["current"][0] > 100
    assert agg.aggregate(payload, combos["no events"])["kpis"]["current"][0] == 0


def test_formats_match_javascript_rules():
    assert agg.fmt(1234567.891, 1) == "1.234.567,9"
    assert agg.fmt(None) == "ND" and agg.fmt(float("nan")) == "ND"
    assert agg.fmt(-0.04, 1) == "0,0"  # no minus on a value that rounds to zero
    assert agg.fmt(-12.5, 0) == "−13"  # toFixed rounds ties away from zero
    assert agg.fmt(0.5) == "1" and agg.fmt(2.5) == "3"
    assert agg.signed(3, 0) == "+3" and agg.signed(0.04, 1) == "0,0" and agg.signed(-2, 0) == "−2"


def test_unknown_period_raises():
    payload = delivery.pack(_synthetic_events(), REFERENCE, "test")
    with pytest.raises(ValueError):
        agg.aggregate(payload, {**payload["default"], "period": "1999"})


def test_real_snapshot_matches_javascript():
    archive = os.environ.get("PANEL_REAL_SNAPSHOT")
    if not archive:
        pytest.skip("PANEL_REAL_SNAPSHOT no esta definida: no hay instantanea real montada")
    import pandas as pd  # noqa: PLC0415

    from dashboard import engine, queries  # noqa: PLC0415

    delivery_queries = queries.load_queries(ROOT / "db" / "queries" / "delivery.sql")
    eng = engine.open_snapshot(archive, ROOT / "db" / "queries" / "dashboard.sql")
    try:
        with eng.connect() as conn:
            columns, rows = queries.run(conn, delivery_queries, "delivery-events")
        reference = eng.reference_time
    finally:
        eng.close()
    events = pd.DataFrame(rows, columns=columns)
    # normalize() gives ISO text with or without fractional seconds
    events["event_time"] = pd.to_datetime(events["event_time"], format="ISO8601", utc=True)
    payload = delivery.pack(events, reference, "snapshot")
    combos = _check(payload)
    assert len(combos) == 12


def test_default_period_is_last_30_days_and_listed_first():
    payload = delivery.pack(_synthetic_events(), REFERENCE, "test")
    assert payload["default"]["period"] == "last-30d"
    first = payload["periods"][0]
    assert first["id"] == "last-30d" and first["kind"] == "recent"
    pb = agg.period_bounds(payload, "last-30d")
    assert (pb["end"] - pb["start"]) == 30 * 86400
    # the reference is the same dates one year before
    assert pb["rend"] - pb["rstart"] == 30 * 86400
    assert agg.aggregate(payload, payload["default"])["kpis"]["current"][0] > 0


def test_nd_when_reference_has_no_events_with_the_chosen_filters():
    payload = delivery.pack(_synthetic_events(), REFERENCE, "test")
    wide = {"period": "last-30d", "mag_lo": 4.0, "mag_hi": 9.0}
    found = None
    for area in [c[0] for c in payload["countries"]] + ["sea"]:
        for lo, hi in ((4.0, 9.0), (6.0, 9.0), (8.0, 9.0)):
            k = agg.aggregate(payload, {**wide, "mag_lo": lo, "mag_hi": hi, "area": area})["kpis"]
            if k["current"][0] > 0 and k["previous"][0] == 0:
                found = k
                break
        if found:
            break
    if found is None:  # every filter has reference events: an impossible window for the reference instead
        k = agg.aggregate(payload, {**wide, "mag_lo": 9.0, "mag_hi": 9.0, "area": "ZZ"})["kpis"]
        assert k["current"][0] == 0 and k["previous"][0] == 0
        found = k
    names = found["kpi"]
    i = names.index("events")
    assert found["change"][i] is None and found["change_display"][i] == "ND"
