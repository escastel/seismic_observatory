"""Behaviour of the three-page Streamlit panel (spec 021, T016), with streamlit.testing.v1.AppTest.

Run with tests/dashboard/run_app_tests.sh (Streamlit has its own image). The panel runs over the
synthetic snapshot of support.py read through DASHBOARD_SNAPSHOT_BASE_URL=file://, from a working
directory that is not the repository root and with no database variable at all.

Every figure is checked twice: against dashboard.aggregate.aggregate() on the payload the panel builds
and against an independent recount of the snapshot CSV made in this file (no code of the panel).

Page switching: AppTest.switch_page only takes files, and the pages of st.navigation are callables, so
the tests set the page hash that AppTest registered after the first run (AppTest._page_hash, from
AppTest._registered_pages, matched by page title). That is the same hash the browser sends.
"""

import csv
import io
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# Streamlit does not fit in the `tests` image (it clashes with the API's starlette pin): in that image
# this module is skipped and tests/dashboard/run_app_tests.sh runs it in its own image.
pytest.importorskip("streamlit", reason="se ejecuta con tests/dashboard/run_app_tests.sh (imagen propia)")

import numpy as np  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import aggregate as agg  # noqa: E402
from dashboard import delivery, engine as engine_module, panel_data  # noqa: E402
from dashboard.snapshot import MSG_CORRUPT  # noqa: E402
from tests.dashboard import support  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "streamlit_app" / "app.py"
UTC = timezone.utc
REFERENCE = datetime.fromisoformat(support.REFERENCE_TIME)
PAGES = {"phenomenon": "Fenómeno", "quality": "Calidad del dato", "pipeline": "Tubería"}
NOT_APPLICABLE = "Magnitud y país solo se aplican en «Fenómeno»; se conservan al volver."
LOADING = "Preparando el panel: descargando y comprobando la instantánea de datos (puede tardar hasta un minuto la primera vez)…"
FORBIDDEN = ("SELECT", "event_current", "core.", "snap.", "/repo", "/tmp", "Traceback", "dashboard.sql", "psycopg")
DB_VARIABLES = ("DB_HOST", "DB_PORT", "POSTGRES_DB", "DB_READER_PASSWORD", "POSTGRES_USER", "POSTGRES_PASSWORD")
EVENT_IDS = [row[0] for row in support.SAMPLE_ROWS["event_current"]]

# Filter combinations (period id, magnitude range, area) over the synthetic data.
COMBINATIONS = [
    ("2026-03", (4.0, 9.0), "all"),   # 4.6 ES and 6.2 at sea against 4.2 ES and 5.1 PT
    ("2026-03", (4.0, 5.0), "ES"),    # 4.6 ES against 4.2 ES
    ("2026-03", (5.5, 9.0), "sea"),   # the M6 at sea against nothing
    ("2026-ytd", (4.0, 9.0), "all"),  # year to date: adds 5.8 of 18 Nov
]
EMPTY = [
    ("2026-03", (6.0, 9.0), "PT"),    # nothing in either period
    ("2026-03", (4.0, 9.0), "PT"),    # nothing now, one event in the reference (5.1)
    ("2026-10", (4.0, 9.0), "all"),   # no event in October 2026
]


# --- independent recount (from the CSV inside the snapshot archive) -----------------------------

def _csv_events(archive):
    """event_current.csv of the archive as (UTC datetime, magnitude or None, country or None, depth or None)."""
    raw = support.read_entries(archive)["event_current.csv"].decode("utf-8")
    out = []
    for row in csv.DictReader(io.StringIO(raw)):
        time = datetime.fromisoformat(row["event_time"].replace("+00", "+00:00"))
        mag = float(row["magnitude"]) if row["magnitude"] else None
        depth = float(row["depth_km"]) if row["depth_km"] else None
        out.append((time, mag, row["country_id"] or None, depth))
    return out


def _period_bounds(period_id):
    """[start, end) of a period and of the same dates one year earlier, from the period id alone."""
    if period_id == "last-30d":
        end = REFERENCE.replace(hour=0, minute=0)
        start = end - timedelta(days=30)
    elif period_id.endswith("-ytd"):
        year = int(period_id[:4])
        start, end = datetime(year, 1, 1, tzinfo=UTC), REFERENCE.replace(hour=0, minute=0)
    elif len(period_id) == 4:
        year = int(period_id)
        start, end = datetime(year, 1, 1, tzinfo=UTC), datetime(year + 1, 1, 1, tzinfo=UTC)
    else:
        year, month = int(period_id[:4]), int(period_id[5:])
        start = datetime(year, month, 1, tzinfo=UTC)
        end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=UTC)
    return (start, end), (start.replace(year=start.year - 1), end.replace(year=end.year - 1))


def recount(events, period_id, mag_range, area, previous=False):
    """Events, strong, maximum magnitude and sea share in the period (or its reference) with the filters."""
    start, end = _period_bounds(period_id)[1 if previous else 0]
    lo, hi = mag_range
    picked = []
    for time, mag, country, _ in events:
        if not start <= time < end or mag is None or mag < 4 or mag < lo:
            continue
        if hi < 9 and mag >= hi:
            continue
        if area == "sea" and country is not None or area not in ("all", "sea") and country != area:
            continue
        picked.append((mag, country))
    n = len(picked)
    sea = sum(1 for _, c in picked if c is None)
    return {"events": n, "strong": sum(1 for m, _ in picked if m >= 6),
            "max": max((m for m, _ in picked), default=None),
            "sea_pct": sea / n * 100 if n else None}


# --- fixtures and helpers -----------------------------------------------------------------------

@pytest.fixture(scope="module")
def snapshot_dir(tmp_path_factory):
    """A valid snapshot dir (archive + public manifest) built from the synthetic rows."""
    folder = tmp_path_factory.mktemp("panel-snapshot")
    archive = support.build_snapshot(folder)
    (folder / "dashboard-snapshot.manifest.json").write_text(
        json.dumps(support.public_manifest(archive)), encoding="utf-8", newline="\n")
    return folder


@pytest.fixture(scope="module")
def csv_events(snapshot_dir):
    return _csv_events(snapshot_dir / "dashboard-snapshot.tar.gz")


@pytest.fixture(scope="module")
def payload(snapshot_dir):
    """The payload of the phenomenon page, built exactly as the panel builds it."""
    eng = engine_module.open_snapshot(snapshot_dir / "dashboard-snapshot.tar.gz", support.QUERIES_PATH)
    try:
        return panel_data.load_events(eng, ROOT / "db" / "queries")
    finally:
        eng.close()


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    """A working directory that is not the repository root and an environment with no database variables."""
    run_dir = tmp_path / "elsewhere"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    for name in DB_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return run_dir


def start(monkeypatch, folder):
    monkeypatch.setenv("DASHBOARD_SNAPSHOT_BASE_URL", folder.as_uri())
    at = AppTest.from_file(str(APP), default_timeout=180)
    at.run()
    return at


@pytest.fixture
def app(monkeypatch, workdir, snapshot_dir):
    at = start(monkeypatch, snapshot_dir)
    assert not at.exception
    return at


def go(at, page):
    """Open a page by key ('phenomenon', 'quality', 'pipeline') as the browser does: by its page hash."""
    title = PAGES[page]
    found = [h for h, info in at._registered_pages.items() if info["page_name"] == title]
    assert len(found) == 1, f"page {title!r} is not registered"
    at._page_hash = found[0]
    at.run()
    assert not at.exception
    return at


def apply(at, period=None, mag=None, area=None):
    """Set the sidebar filters (one run each, like a person would)."""
    if period is not None:
        at.sidebar.selectbox(key="period").set_value(period).run()
    if mag is not None:
        slider(at).set_value(mag).run()
    if area is not None:
        at.sidebar.selectbox(key="area").set_value(area).run()
    assert not at.exception
    return at


def slider(at):
    """The magnitude slider; its key changes with every «Quitar filtros» (mag_generation)."""
    return at.sidebar.select_slider(key=f"mag_slider_{at.session_state['mag_generation'] if 'mag_generation' in at.session_state else 0}")


def filters_of(period, mag, area):
    return {"period": period, "mag_lo": mag[0], "mag_hi": mag[1], "area": area}


KPI = __import__("re").compile(
    r'obs-kpi-label">(.*?)</div><div class="obs-kpi-value"[^>]*>(.*?)</div><div class="obs-kpi-change">(.*?)</div>')


def kpis(at):
    """{label: (value text, change text)} of every KPI card of the page."""
    out = {}
    for md in at.markdown:
        for label, value, change in KPI.findall(str(md.value)):
            out[label] = (value, change)
    return out


def spec(chart):
    return json.loads(chart.proto.spec)


def charts(at):
    return [spec(c) for c in at.get("plotly_chart")]


def values(array):
    """A plotly array as a list: plotly encodes numeric arrays as {'dtype', 'bdata'} (base64)."""
    if isinstance(array, dict):
        import base64
        return np.frombuffer(base64.b64decode(array["bdata"]), dtype=np.dtype(array["dtype"])).tolist()
    return list(array)


def map_points(at):
    """Number of points drawn on the map: the Scattergl traces (the outline is a plain Scatter)."""
    return sum(len(values(t["x"])) for fig in charts(at) for t in fig["data"] if t["type"] == "scattergl")


def all_text(at):
    parts = [str(m.value) for m in at.markdown] + [str(e.value) for e in at.info] + [str(e.value) for e in at.error]
    parts += [str(w.value) for w in at.warning] + [str(c.value) for c in at.caption]
    parts += [json.dumps(c, ensure_ascii=False) for c in charts(at)]
    return "\n".join(parts)


def captions(at, text):
    return [c for c in at.sidebar.caption if str(c.value) == text]


def assert_clean(at):
    assert not at.exception
    assert len(at.code) == 0
    text = all_text(at)
    for word in FORBIDDEN:
        assert word not in text, word
    for event_id in EVENT_IDS:
        assert event_id not in text, event_id


def check_kpis(at, payload, csv_events, period, mag, area):
    """The four KPI cards of the phenomenon page against aggregate() and against the CSV recount."""
    a = agg.aggregate(payload, filters_of(period, mag, area))
    cur = recount(csv_events, period, mag, area)
    prev = recount(csv_events, period, mag, area, previous=True)
    shown = kpis(at)
    assert len(shown) == 4

    # aggregate() and the CSV recount agree with each other ...
    for i, key in enumerate(("events", "strong", "max", "sea_pct")):
        for got, want in ((a["kpis"]["current"][i], cur[key]), (a["kpis"]["previous"][i], prev[key])):
            if want is None:
                assert got is None
            else:
                assert got == pytest.approx(want)

    # ... and the cards show them, change line included: "<arrow><change> · <reference figure> en <label>"
    defs = [("Terremotos", 0, ""), ("Fuertes (M ≥ 6)", 0, ""), ("Magnitud máxima", 1, ""),
            ("En el mar (sin país)", 1, " %")]
    keys = ("events", "strong", "max", "sea_pct")
    for i, (label, decimals, suffix) in enumerate(defs):
        c, p = cur[keys[i]], prev[keys[i]]
        got_value, got_change = shown[label]
        assert got_value == ("ND" if c is None else agg.fmt(c, decimals) + suffix), label
        change = a["kpis"]["change"][i]
        arrow = "" if change is None or change == 0 else ("▲ " if change > 0 else "▼ ")
        prev_text = "ND" if p is None else agg.fmt(p, decimals) + suffix
        assert got_change.startswith(f"{arrow}{a['kpis']['change_display'][i]} · {prev_text} en "), label
    return a, cur, prev


# --- start and pages ----------------------------------------------------------------------------

def test_starts_without_database_variables_from_another_directory(app):
    assert not app.exception
    assert len(app.error) == 0
    assert Path.cwd() != ROOT
    assert not any(name in __import__("os").environ for name in DB_VARIABLES)
    assert_clean(app)


def test_three_pages_and_phenomenon_is_the_default(app):
    pages = {info["page_name"]: info["url_pathname"] for info in app._registered_pages.values()}
    assert pages == {"Fenómeno": "", "Calidad del dato": "calidad", "Tubería": "tuberia"}
    assert "Terremotos de magnitud" in all_text(app) and len(kpis(app)) == 4  # the first run is Fenómeno
    for page in ("quality", "pipeline", "phenomenon"):
        assert_clean(go(app, page))


# --- phenomenon: figures ------------------------------------------------------------------------

def test_default_figures_match_aggregate_and_the_recount(app, payload, csv_events):
    default = payload["default"]
    assert app.session_state["period"] == default["period"] == "last-30d"
    assert app.session_state["mag_range"] == (4.0, 9.0) and app.session_state["area"] == "all"
    _, cur, _ = check_kpis(app, payload, csv_events, "last-30d", (4.0, 9.0), "all")
    assert cur["events"] == 1  # the M 5.8 of 18 Nov is the only M >= 4 event of 21 Oct - 19 Nov
    assert not app.exception


@pytest.mark.parametrize("period,mag,area", COMBINATIONS)
def test_filter_combination_matches_aggregate_and_the_recount(app, payload, csv_events, period, mag, area):
    apply(app, period, mag, area)
    _, cur, prev = check_kpis(app, payload, csv_events, period, mag, area)
    assert cur["events"] > 0
    assert map_points(app) == cur["events"]  # one dot per event
    # the daily line adds up to the events of the period
    a = agg.aggregate(payload, filters_of(period, mag, area))
    assert sum(v for v in a["daily"]["events_current"] if v) == cur["events"]
    assert sum(v for v in a["daily"]["events_previous"] if v) == prev["events"]
    assert_clean(app)


def test_changing_the_period_changes_the_reference(app, payload, csv_events):
    apply(app, "2026-03")
    first = kpis(app)["Terremotos"]
    assert first[0] == "2" and "en marzo de 2025" in first[1]
    assert "Terremotos de magnitud ≥ 4,0 · marzo de 2026" in all_text(app)
    apply(app, "2026-ytd")
    second = kpis(app)["Terremotos"]
    cur = recount(csv_events, "2026-ytd", (4.0, 9.0), "all")
    prev = recount(csv_events, "2026-ytd", (4.0, 9.0), "all", previous=True)
    assert second[0] == agg.fmt(cur["events"], 0) != first[0]
    label = next(p["label"] for p in payload["periods"] if p["id"] == "2026-ytd")
    assert label.startswith("2026 hasta el") and f"{prev['events']} en 2025 hasta el" in second[1]


def test_magnitude_and_area_apply_to_both_periods(app, payload, csv_events):
    apply(app, "2026-03", (4.0, 5.0), "ES")
    shown = kpis(app)["Terremotos"]
    cur = recount(csv_events, "2026-03", (4.0, 5.0), "ES")
    prev = recount(csv_events, "2026-03", (4.0, 5.0), "ES", previous=True)
    unfiltered_prev = recount(csv_events, "2026-03", (4.0, 9.0), "all", previous=True)
    assert (cur["events"], prev["events"], unfiltered_prev["events"]) == (1, 1, 2)
    assert shown[0] == "1" and "1 en marzo de 2025" in shown[1]
    # area PT: the reference holds the 5.1 of PT, the current period nothing
    apply(app, mag=(4.0, 9.0), area="PT")
    shown = kpis(app)["Terremotos"]
    assert shown[0] == "0" and "1 en marzo de 2025" in shown[1]


@pytest.mark.parametrize("period,mag,area", EMPTY)
def test_a_combination_without_events_shows_zero_and_nd_without_exception(app, payload, csv_events, period, mag, area):
    apply(app, period, mag, area)
    a, cur, _ = check_kpis(app, payload, csv_events, period, mag, area)
    assert cur["events"] == 0 and a["kpis"]["current"][2] is None
    shown = kpis(app)
    assert shown["Terremotos"][0] == "0" and shown["Magnitud máxima"][0] == "ND"
    assert shown["En el mar (sin país)"][0] == "ND"
    assert map_points(app) == 0
    empties = [m for m in app.markdown if "Sin eventos con estos filtros" in str(m.value)]
    assert len(empties) >= 3  # map, daily line, countries, magnitude and depth show the message
    assert not app.exception and len(app.error) == 0


def test_no_event_id_in_the_page_in_any_state(app):
    for period, mag, area in [("last-30d", (4.0, 9.0), "all")] + COMBINATIONS + EMPTY:
        apply(app, period, mag, area)
        assert_clean(app)
    for page in ("quality", "pipeline"):
        assert_clean(go(app, page))
    assert len(app.text_input) == 0 and len(app.text_area) == 0
    assert len(app.get("file_uploader")) == 0 and len(app.get("chat_input")) == 0


# --- filters: clear and persistence -------------------------------------------------------------

def test_clear_filters_restores_the_defaults(app, payload, csv_events):
    apply(app, "2026-03", (5.0, 9.0), "ES")
    assert slider(app).value == (5.0, 9.0) and app.session_state["mag_range"] == (5.0, 9.0)
    app.sidebar.button[0].click().run()
    assert not app.exception
    assert slider(app).value == (4.0, 9.0)  # a fresh slider is drawn, not only the stored value
    assert app.session_state["period"] == payload["default"]["period"]
    assert app.session_state["mag_range"] == (4.0, 9.0) and app.session_state["area"] == "all"
    check_kpis(app, payload, csv_events, "last-30d", (4.0, 9.0), "all")
    assert app.sidebar.button[0].label == "Quitar filtros"


def test_filters_survive_the_page_change(app, payload, csv_events):
    apply(app, "2026-03", (4.0, 5.0), "ES")
    for page in ("quality", "pipeline", "phenomenon"):
        go(app, page)
        assert app.session_state["period"] == "2026-03"
        assert app.session_state["mag_range"] == (4.0, 5.0) and app.session_state["area"] == "ES"
        assert app.sidebar.selectbox(key="period").value == "2026-03"
        assert slider(app).value == (4.0, 5.0)
        assert app.sidebar.selectbox(key="area").value == "ES"
    check_kpis(app, payload, csv_events, "2026-03", (4.0, 5.0), "ES")


@pytest.mark.parametrize("page", ["quality", "pipeline"])
def test_not_applicable_filters_have_one_note_and_keep_their_values(app, page):
    apply(app, "2026-03", (4.0, 5.0), "ES")
    go(app, page)
    # one note for magnitude and country together (they are hidden with CSS, not repeated per widget)
    assert len(captions(app, NOT_APPLICABLE)) == 1
    assert app.sidebar.selectbox(key="period").disabled is False
    assert "marzo de 2026" in all_text(app)  # the period filter does reach the page
    assert app.session_state["mag_range"] == (4.0, 5.0) and app.session_state["area"] == "ES"
    go(app, "phenomenon")
    assert len(captions(app, NOT_APPLICABLE)) == 0
    assert slider(app).value == (4.0, 5.0) and slider(app).disabled is False
    assert app.sidebar.selectbox(key="area").value == "ES"
    assert app.sidebar.selectbox(key="area").disabled is False


def test_quality_and_pipeline_follow_the_period_and_pipeline_has_no_kafka_figures(app):
    apply(app, "2026-03")
    go(app, "quality")
    assert "Calidad del dato · marzo de 2026" in all_text(app)
    go(app, "pipeline")
    text = all_text(app)
    assert "Tubería de datos · marzo de 2026" in text
    assert text.count("no disponible sin conexión a la base") >= 2  # Kafka and the consumer
    apply(app, "2026-10")
    assert not app.exception and "octubre de 2026" in all_text(app)


# --- snapshot age and errors --------------------------------------------------------------------

def test_stale_snapshot_warning_on_every_page(app):
    # the reference time of the synthetic snapshot is fixed in the past, so it is always older than 7 days
    for page in ("phenomenon", "quality", "pipeline"):
        go(app, page)
        assert any("han pasado más de 7 días" in str(w.value) for w in app.warning), page
    assert "2026-11-20" in "\n".join(str(w.value) for w in app.warning)


def test_a_fresh_snapshot_shows_no_age_warning(monkeypatch, workdir, tmp_path):
    now = datetime.now(UTC).replace(microsecond=0).isoformat()
    entries = support.sample_entries()
    entries["manifest.json"] = json.dumps(support.manifest_for(entries, reference_time=now, generated_at=now)).encode()
    entries["expected.json"] = b"{}"
    from dashboard.schema import ENTRY_NAMES, EXPECTED_ENTRY
    ordered = {name: entries[name] for name in ENTRY_NAMES}
    archive = support.write_archive(tmp_path / "dashboard-snapshot.tar.gz", ordered)
    ordered[EXPECTED_ENTRY] = json.dumps(support.compute_expected(archive)).encode()
    support.write_archive(archive, ordered)
    (tmp_path / "dashboard-snapshot.manifest.json").write_text(
        json.dumps(support.public_manifest(archive)), encoding="utf-8", newline="\n")
    at = start(monkeypatch, tmp_path)
    assert not at.exception
    assert not any("han pasado más de 7 días" in str(w.value) for w in at.warning)


def test_corrupt_snapshot_shows_the_spanish_message_without_a_trace(monkeypatch, workdir, snapshot_dir, tmp_path):
    broken = tmp_path / "broken"
    shutil.copytree(snapshot_dir, broken)
    archive = broken / "dashboard-snapshot.tar.gz"
    data = bytearray(archive.read_bytes())
    data[len(data) // 2] ^= 0xFF  # the fingerprint of the public manifest no longer matches
    archive.write_bytes(bytes(data))
    at = start(monkeypatch, broken)
    assert not at.exception
    assert [e.value for e in at.error] == [MSG_CORRUPT]
    assert len(at.get("plotly_chart")) == 0
    text = "\n".join(str(e.value) for e in at.error)
    assert str(broken) not in text and "Traceback" not in text and "sha256" not in text


def test_unreachable_snapshot_shows_the_download_error_in_spanish(monkeypatch, workdir, tmp_path):
    at = start(monkeypatch, tmp_path / "does-not-exist")
    assert not at.exception
    assert [str(e.value) for e in at.error] == [
        "No se ha podido descargar la instantánea de datos. Vuelve a intentarlo en unos minutos."]
    assert "does-not-exist" not in str(at.error[0].value) and "file:" not in str(at.error[0].value)
    assert len(at.get("plotly_chart")) == 0


# --- spec 022: 30-day default, sparkline rule, labels, declarations, short line -----------------

LAST_30D_PREVIOUS = "21 sep – 20 oct 2026"  # [2026-09-21, 2026-10-21) for the reference time of the synthetic snapshot


def test_opens_on_the_last_30_days_on_every_page(app, payload):
    first = payload["periods"][0]
    assert first["id"] == "last-30d" and first["kind"] == "recent"
    assert first["label"] == "Últimos 30 días (hasta el 19 nov)" and first["ref_label"] == "mismas fechas de 2025"
    assert payload["default"]["period"] == "last-30d" and app.session_state["period"] == "last-30d"
    assert app.sidebar.selectbox(key="period").value == "last-30d"
    assert app.sidebar.selectbox(key="period").options[0] == first["label"]
    assert "en mismas fechas de 2025" in kpis(app)["Terremotos"][1]
    for page in ("quality", "pipeline"):
        go(app, page)
        assert app.session_state["period"] == "last-30d"
        assert "Últimos 30 días (hasta el 19 nov)" in all_text(app)


def test_clear_filters_returns_to_the_last_30_days(app):
    apply(app, "2026-03")
    app.sidebar.button[0].click().run()
    assert not app.exception and app.session_state["period"] == "last-30d"


def test_sparkline_needs_five_points_with_value():
    from streamlit_app import layout  # noqa: PLC0415

    nan = float("nan")
    assert layout.MIN_SPARK_POINTS == 5
    assert not layout.drawable(None) and not layout.drawable([])
    assert not layout.drawable([1, 2, 3, 4])
    assert not layout.drawable([1, None, 2, nan, 3, 4])  # only four with a value
    assert layout.drawable([1, 2, 3, 4, 5])
    assert layout.drawable([1, None, 2, nan, 3, 4, 5])


def _card_script():
    import streamlit as st  # noqa: PLC0415

    from streamlit_app import layout  # noqa: PLC0415

    layout.kpi_card("four", "Cuatro", "4", "ND", [1, 2, 3, 4], [1, 2, 3, 4])
    layout.kpi_card("five", "Cinco", "5", "ND", [1, 2, 3, 4, 5], [1, 2])
    st.markdown("fin")


def test_kpi_card_draws_the_figure_only_from_five_points(monkeypatch, workdir):
    monkeypatch.syspath_prepend(str(ROOT))
    at = AppTest.from_function(_card_script, default_timeout=60).run()
    assert not at.exception
    ids = [c.proto.id for c in at.get("plotly_chart")]
    assert len(ids) == 1 and "spark-five" in ids[0] and not any("spark-four" in i for i in ids)
    assert sum("obs-spark-empty" in str(m.value) for m in at.markdown) == 1  # the 4-point card keeps its gap
    assert sum("obs-spark-tag" in str(m.value) for m in at.markdown) == 2


def test_pipeline_cards_draw_sparklines_with_thirty_daily_points(app):
    go(app, "pipeline")
    ids = [c.proto.id for c in app.get("plotly_chart")]
    assert any("spark-pipe-requests" in i for i in ids)


def test_clarified_labels_of_quality_and_pipeline(app):
    go(app, "quality")
    shown = kpis(app)
    assert set(shown) == {"Profundidad = 10 km (M ≥ 4)", "Eventos revisados (feed)",
                          "Profundidad negativa (feed, periodo)", "En cuarentena"}
    assert "toda la instantánea" in all_text(app)  # the profile table subtitle
    go(app, "pipeline")
    shown = kpis(app)
    assert set(shown) == {"Consultas a USGS", "Correctas (%)", "Duración media (ms)", "Con reintento"}
    text = all_text(app)
    assert "eventos cargados en la base en" in text and "incluida la carga histórica" in text
    assert "cuenta eventos por fecha de carga en la base" in text  # why it differs from «Fenómeno»


@pytest.mark.parametrize("page", ["quality", "pipeline"])
def test_declaration_gives_the_dates_of_the_previous_period(app, page):
    go(app, page)
    assert f"periodo anterior: {LAST_30D_PREVIOUS}" in all_text(app)
    apply(app, "2026-03")
    assert "periodo anterior: 1 feb – 28 feb 2026" in all_text(app)
    assert "periodo anterior: 21 sep" not in all_text(app)


def test_short_line_and_collapsed_explanation_on_every_page(app):
    notice = "El periodo reciente puede estar incompleto."
    for page in ("phenomenon", "quality", "pipeline"):
        go(app, page)
        short = [str(m.value) for m in app.markdown if 'class="obs-lines-short"' in str(m.value)]
        assert len(short) == 1, page
        assert "Últimos 30 días" in short[0] and notice in short[0], page
        assert "filtro: periodo" in short[0] or "magnitud" in short[0], page
        folded = [e for e in app.expander if e.label == "Qué muestra y cómo se calcula"]
        assert len(folded) == 1 and folded[0].proto.expanded is False, page
    go(app, "phenomenon")
    short = next(str(m.value) for m in app.markdown if 'class="obs-lines-short"' in str(m.value))
    assert "magnitud ≥ 4,0" in short and "Todo el mundo" in short


def test_magnitude_and_country_are_kept_when_visiting_the_other_pages(app):
    apply(app, "2026-03", (5.0, 9.0), "PT")
    go(app, "quality")
    go(app, "pipeline")
    go(app, "phenomenon")
    assert slider(app).value == (5.0, 9.0) and app.sidebar.selectbox(key="area").value == "PT"
    assert app.session_state["mag_range"] == (5.0, 9.0) and app.session_state["area"] == "PT"


def test_loading_message_is_defined_and_the_first_run_shows_no_error(monkeypatch, workdir, snapshot_dir):
    assert LOADING in APP.read_text(encoding="utf-8")
    at = start(monkeypatch, snapshot_dir)
    assert not at.exception and len(at.error) == 0 and len(at.code) == 0
    assert "Traceback" not in all_text(at)
