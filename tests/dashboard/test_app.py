"""Behaviour of the Streamlit panel (spec 018, T021), with streamlit.testing.v1.AppTest.

Run with tests/dashboard/run_app_tests.sh (Streamlit has its own image). The panel runs over a
snapshot built in memory by support.py and read through DASHBOARD_SNAPSHOT_BASE_URL=file://, from a
working directory that is not the repository root and with no database variable at all.

Figures are checked against an independent recount of the snapshot rows made in this file. The
click on a chart cannot be simulated by AppTest: it is tested through the pure functions of
dashboard.params and by the author in the browser.
"""

import base64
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

from dashboard.snapshot import MSG_CORRUPT
from tests.dashboard import support

APP = Path(__file__).resolve().parents[2] / "streamlit_app" / "app.py"
UTC = timezone.utc
REFERENCE = datetime(2026, 11, 20, 12, tzinfo=UTC)

# The snapshot of support.py plus M >= 4 events of 2025 (the baseline of the comparison) and one
# event of 2026-11-17 so that the 7 and 30 day windows hold more than one day.
EXTRA_EVENTS = [
    ["h2025a", "usgs_catalog", "2025-03-01 10:00:00+00", "4.6", "mb", "10", "ES", "{}", "2026-11-19 00:00:00+00", "40", "-3", ""],
    ["h2025b", "usgs_catalog", "2025-07-01 10:00:00+00", "5.0", "mb", "12", "PT", "{}", "2026-11-19 00:00:00+00", "38", "-9", ""],
    ["h2025c", "usgs_catalog", "2025-09-01 10:00:00+00", "4.1", "mb", "12", "", "{}", "2026-11-19 00:00:00+00", "0", "0", ""],
    ["us0005", "usgs_feed", "2026-11-17 15:00:00+00", "3.0", "ml", "8", "PT", "{}", "2026-11-17 15:05:00+00", "38", "-9", ""],
]
ROWS = {"event_current": support.SAMPLE_ROWS["event_current"] + EXTRA_EVENTS}

FORBIDDEN = ("SELECT", "event_current", "core.", "snap.", "/repo", "/tmp", "Traceback", "dashboard.sql", "psycopg")
DB_VARIABLES = ("DB_HOST", "DB_PORT", "POSTGRES_DB", "DB_READER_PASSWORD", "POSTGRES_USER", "POSTGRES_PASSWORD")


# --- independent recount -----------------------------------------------------------------------

def _events():
    """Real events of the snapshot as (time, magnitude or None, country or None)."""
    out = []
    for row in ROWS["event_current"]:
        time = datetime.fromisoformat(row[2].replace("+00", "+00:00"))
        out.append((time, float(row[3]) if row[3] else None, row[6] or None))
    return out


def count(start, end, min_mag=None, country=None, interval=None, known_magnitude=False, window=None):
    """Events in [start, end) that pass the filters; country may be '__none__'; window is [start, end)."""
    total = 0
    for time, mag, cid in _events():
        if not start <= time < end:
            continue
        if min_mag is not None and (mag is None or mag < min_mag):
            continue
        if country == "__none__" and cid is not None:
            continue
        if country not in (None, "__none__") and cid != country:
            continue
        if interval is not None and (mag is None or not interval[0] <= mag < interval[1]):
            continue
        if known_magnitude and mag is None:
            continue
        if window is not None and not window[0] <= time < window[1]:
            continue
        total += 1
    return total


def window_for(hours, end=None):
    """The default window of the panel: ends at the current hour (24 h) or the UTC midnight (7, 30 days)."""
    if end is None:
        end = REFERENCE.replace(minute=0) if hours == 24 else REFERENCE.replace(hour=0)
    return end - timedelta(hours=hours), end


# --- helpers -----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def snapshot_dir(tmp_path_factory):
    """A valid snapshot dir (archive + public manifest) with the 2025 baseline events."""
    folder = tmp_path_factory.mktemp("panel-snapshot")
    archive = support.build_snapshot(folder, ROWS)
    (folder / "dashboard-snapshot.manifest.json").write_text(
        json.dumps(support.public_manifest(archive)), encoding="utf-8", newline="\n"
    )
    return folder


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


def spec(chart):
    return json.loads(chart.proto.spec)


def charts(at):
    """The figures of the page in order: phenomenon KPI, window, country, magnitude, then the other views."""
    return [spec(c) for c in at.get("plotly_chart")]


def indicator_values(figure):
    return [t.get("value") for t in figure["data"] if t["type"] == "indicator"]


def values(array):
    """A plotly array as a list: plotly encodes numeric arrays as {'dtype', 'bdata'} (base64)."""
    if isinstance(array, dict):
        return np.frombuffer(base64.b64decode(array["bdata"]), dtype=np.dtype(array["dtype"])).tolist()
    return list(array)


def bar_total(figure):
    trace = figure["data"][0]
    return sum(v for v in values(trace["x"] if trace.get("orientation") == "h" else trace["y"]) if v)


def flat(figure):
    """A figure as text with the line breaks of its notes turned into spaces."""
    return json.dumps(figure, ensure_ascii=False).replace("<br>", " ")


def all_text(at):
    """Every text the page shows, figures included."""
    parts = [str(m.value) for m in at.markdown] + [str(e.value) for e in at.info] + [str(e.value) for e in at.error]
    parts += [str(w.value) for w in at.warning] + [str(c.value) for c in at.caption]
    parts += [json.dumps(c, ensure_ascii=False) for c in charts(at)]
    return "\n".join(parts)


def assert_clean(at):
    assert not at.exception
    assert len(at.code) == 0
    text = all_text(at)
    for word in FORBIDDEN:
        assert word not in text, word


def phenomenon(at):
    kpis, window, country, magnitude = charts(at)[:4]
    return kpis, window, country, magnitude


# --- start-up ----------------------------------------------------------------------------------

def test_starts_without_database_variables_from_another_directory(app):
    assert not app.exception
    assert [t.label for t in app.tabs] == ["Fenómeno", "Tubería", "Fuente"]
    assert len(app.get("plotly_chart")) == 10
    assert_clean(app)


def test_fixed_notice_and_origin_banner(app):
    notice = ("El periodo reciente puede estar incompleto: USGS añade y revisa eventos durante horas y el feed solo "
              "se ingiere con el equipo encendido. Son datos descriptivos: no son una predicción ni una evaluación "
              "de riesgo.")
    assert notice in [i.value for i in app.info]
    banner = [str(w.value) for w in app.warning] + [str(c.value) for c in app.caption]
    assert any("2026-11-20 12:00 UTC" in b and "no son los de la base en vivo" in b for b in banner)
    # The reference is far in the past: the highlighted warning appears.
    assert any("más de 7 días" in str(w.value) for w in app.warning)


def test_pipeline_and_source_declare_that_filters_do_not_apply(app):
    markdown = "\n".join(str(m.value) for m in app.markdown)
    assert "Estado de la tubería el 2026-11-20 12:00 UTC, no ahora" in markdown
    assert "Los filtros del fenómeno no afectan" in markdown
    assert markdown.count("Los filtros del fenómeno no afectan") == 2


def test_default_figures_match_an_independent_recount(app):
    kpis, window, country, magnitude = phenomenon(app)
    start_, end = window_for(24)
    events = count(start_, end)
    assert indicator_values(kpis)[0] == events == 3
    assert indicator_values(kpis)[1] == count(start_, end, min_mag=4.0)
    assert bar_total(window) == events
    assert len(values(window["data"][0]["y"])) == 24
    assert bar_total(country) == events
    assert bar_total(magnitude) == count(start_, end, known_magnitude=True)


# --- filters -----------------------------------------------------------------------------------

@pytest.mark.parametrize("hours,bars", [(24, 24), (168, 7), (720, 30)])
def test_window_change_matches_recount_and_adds_up_the_days(app, hours, bars):
    app.radio(key="window").set_value(hours).run()
    assert not app.exception
    kpis, window, country, magnitude = phenomenon(app)
    start_, end = window_for(hours)
    events = count(start_, end)
    assert indicator_values(kpis)[0] == events
    assert len(values(window["data"][0]["y"])) == bars
    assert bar_total(window) == events
    assert bar_total(country) == events
    assert_clean(app)


@pytest.mark.parametrize("min_mag", [2.5, 4.0])
def test_minimum_magnitude_matches_recount(app, min_mag):
    app.radio(key="window").set_value(720).run()
    app.radio(key="min_mag").set_value(min_mag).run()
    assert not app.exception
    kpis, window, country, magnitude = phenomenon(app)
    start_, end = window_for(720)
    events = count(start_, end, min_mag=min_mag)
    assert indicator_values(kpis)[0] == events
    assert bar_total(window) == events
    assert bar_total(country) == events
    assert bar_total(magnitude) == events  # a known magnitude is implied by the filter
    # The comparison KPI keeps its M >= 4 threshold whatever the minimum magnitude.
    assert indicator_values(kpis)[1] == count(start_, end, min_mag=4.0)


@pytest.mark.parametrize("country", ["ES", "PT", "__none__"])
def test_country_matches_recount_and_the_country_chart_keeps_all_countries(app, country):
    app.radio(key="window").set_value(720).run()
    app.selectbox(key="country").set_value(country).run()
    assert not app.exception
    kpis, window, country_chart, magnitude = phenomenon(app)
    start_, end = window_for(720)
    assert indicator_values(kpis)[0] == count(start_, end, country=country)
    assert bar_total(window) == count(start_, end, country=country)
    assert bar_total(country_chart) == count(start_, end)  # a chart does not apply its own filter
    assert bar_total(magnitude) == count(start_, end, country=country, known_magnitude=True)
    text = "\n".join(str(m.value) for m in app.markdown)
    label = {"ES": "España", "PT": "Portugal", "__none__": "Sin país asignado"}[country]
    assert "país: " + label in text


def test_clear_filters_keeps_window_and_minimum_magnitude(app):
    app.radio(key="window").set_value(168).run()
    app.radio(key="min_mag").set_value(2.5).run()
    app.selectbox(key="country").set_value("ES").run()
    next(b for b in app.button if b.label == "Quitar filtros").click().run()
    assert not app.exception
    assert app.selectbox(key="country").value is None
    assert app.radio(key="window").value == 168 and app.radio(key="min_mag").value == 2.5
    start_, end = window_for(168)
    assert indicator_values(charts(app)[0])[0] == count(start_, end, min_mag=2.5)


def test_declaration_line_names_period_filters_unit_and_missing_values(app):
    app.radio(key="window").set_value(720).run()
    app.radio(key="min_mag").set_value(2.5).run()
    text = "\n".join(str(m.value) for m in app.markdown)
    for expected in ("**Periodo:**", "2026-10-21 00:00 UTC a 2026-11-20 00:00 UTC", "ventana de 30 días",
                     "magnitud ≥ 2,5", "**Unidad:**", "**Sin valor:**"):
        assert expected in text


# --- comparison with 2025 ----------------------------------------------------------------------

def test_comparison_uses_m4_and_the_normal_text(app):
    kpis = phenomenon(app)[0]
    text = flat(kpis)
    assert "veces la media diaria de 2025" in text
    bullet = next(t for t in kpis["data"] if t["type"] == "indicator" and t["mode"] == "number+gauge")
    start_, end = window_for(24)
    assert bullet["value"] == count(start_, end, min_mag=4.0)
    assert bullet["gauge"]["threshold"]["value"] == pytest.approx(3 / 365, abs=0.01)  # 3 events of 2025


def test_comparison_says_nd_when_the_baseline_has_no_events(app):
    # An interval below M 4 leaves the 2025 baseline (only M >= 4) empty: ND with its reason.
    app.session_state["interval"] = (2.0, 2.5)
    app.run()
    assert not app.exception
    text = flat(phenomenon(app)[0])
    assert "El histórico de 2025 solo contiene eventos de M ≥ 4" in text


def test_comparison_is_not_available_with_a_window_selection(app):
    start_, end = window_for(24)
    hour = (end - timedelta(hours=3), end - timedelta(hours=2))
    app.session_state["sel"] = ("hour", *hour)
    app.run()
    assert not app.exception
    kpis, window, *_ = phenomenon(app)
    assert "La comparación es de periodos completos" in flat(kpis)
    assert indicator_values(kpis)[0] == count(start_, end, window=hour)
    assert bar_total(window) == count(start_, end)  # the window chart does not apply its own selection


# --- nothing technical on screen ---------------------------------------------------------------

def test_no_code_sql_paths_or_traces_in_any_state(app):
    assert_clean(app)
    for hours in (168, 720):
        app.radio(key="window").set_value(hours).run()
        assert_clean(app)
    app.selectbox(key="country").set_value("ES").run()
    assert_clean(app)


def test_there_is_no_free_text_input_or_upload(app):
    assert len(app.text_input) == 0 and len(app.text_area) == 0
    assert len(app.get("file_uploader")) == 0 and len(app.get("chat_input")) == 0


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
    assert len(at.tabs) == 0 and len(at.get("plotly_chart")) == 0
    text = "\n".join(str(e.value) for e in at.error)
    assert str(broken) not in text and "Traceback" not in text and "sha256" not in text


def test_unreachable_snapshot_shows_a_generic_message_without_address_or_path(monkeypatch, workdir, tmp_path):
    at = start(monkeypatch, tmp_path / "does-not-exist")
    assert not at.exception
    assert len(at.error) == 1
    shown = str(at.error[0].value)
    assert "descargar" in shown and "does-not-exist" not in shown and "file:" not in shown
    assert len(at.tabs) == 0


# --- time control (T024) -----------------------------------------------------------------------

def move_end(app, hours, end):
    app.radio(key="window").set_value(hours).run()
    app.select_slider(key=f"end-{hours}").set_value(end).run()
    assert not app.exception


@pytest.mark.parametrize("hours,end", [
    (24, datetime(2026, 11, 18, tzinfo=UTC)),
    (24, datetime(2026, 11, 20, 12, tzinfo=UTC)),
    (168, datetime(2026, 11, 19, tzinfo=UTC)),
    (168, datetime(2026, 11, 18, tzinfo=UTC)),
    (720, datetime(2026, 11, 18, tzinfo=UTC)),
    (720, datetime(2026, 11, 19, tzinfo=UTC)),
])
def test_time_control_moves_the_window_with_exact_counts(app, hours, end):
    move_end(app, hours, end)
    kpis, window, country, magnitude = phenomenon(app)
    start_, end_ = window_for(hours, end)
    events = count(start_, end_)
    assert indicator_values(kpis)[0] == events
    assert bar_total(window) == events and bar_total(country) == events
    # one bar per hour (24 h) or per whole day (7 and 30 days): the days add up exactly
    assert len(values(window["data"][0]["y"])) == (24 if hours == 24 else hours // 24)
    starts = [datetime.fromisoformat(c[1]) for c in window["data"][0]["customdata"]]
    assert starts[0] == start_ and starts[-1] + timedelta(hours=1 if hours == 24 else 24) == end_


def test_time_control_declares_the_new_period(app):
    move_end(app, 168, datetime(2026, 11, 19, tzinfo=UTC))
    text = "\n".join(str(m.value) for m in app.markdown)
    assert "2026-11-12 00:00 UTC a 2026-11-19 00:00 UTC" in text


def test_time_control_works_with_the_lists(app):
    move_end(app, 720, datetime(2026, 11, 19, tzinfo=UTC))
    app.radio(key="min_mag").set_value(2.5).run()
    app.selectbox(key="country").set_value("PT").run()
    start_, end = window_for(720, datetime(2026, 11, 19, tzinfo=UTC))
    assert indicator_values(charts(app)[0])[0] == count(start_, end, min_mag=2.5, country="PT")


def test_moving_the_control_drops_the_window_selection(app):
    app.session_state["sel"] = ("hour", datetime(2026, 11, 20, 9, tzinfo=UTC), datetime(2026, 11, 20, 10, tzinfo=UTC))
    app.run()
    assert [b.label for b in app.button if b.label.startswith("✕")] == ["✕ Hora 09:00"]
    app.select_slider(key="end-24").set_value(datetime(2026, 11, 19, tzinfo=UTC)).run()
    assert not app.exception
    assert app.session_state["sel"] is None
    assert [b.label for b in app.button if b.label.startswith("✕")] == []


# --- filter labels -----------------------------------------------------------------------------

def test_active_filters_are_labels_removed_one_by_one(app):
    app.selectbox(key="country").set_value("ES").run()
    app.session_state["interval"] = (4.5, 5.0)
    app.run()
    labels = [b.label for b in app.button if b.label.startswith("✕")]
    assert labels == ["✕ País: España", "✕ Magnitud 4,5 a 5,0"]
    app.button(key="chip-interval").click().run()
    assert [b.label for b in app.button if b.label.startswith("✕")] == ["✕ País: España"]
    assert app.session_state["interval"] is None and app.selectbox(key="country").value == "ES"
    app.button(key="chip-country").click().run()
    assert not [b for b in app.button if b.label.startswith("✕")]
    assert app.selectbox(key="country").value is None


def test_other_countries_is_not_selectable_and_says_so(app):
    notes = [str(c.value) for c in app.caption]
    assert "«Otros países» agrupa varios países y no se puede seleccionar." in notes


# --- coverage ----------------------------------------------------------------------------------

def feed_snapshot(folder, hole=None):
    """Same events; the live feed queried every 12 h from 2026-11-10, optionally with a hole (start, end)."""
    rows = [["1000", "usgs_catalog", "historical_load", "2026-11-09 00:00:00+00", "ok", "1200", "1",
             "2026-11-01 00:00:00+00", "2026-11-09 00:00:00+00"]]
    when = datetime(2026, 11, 10, tzinfo=UTC)
    while when <= REFERENCE:
        if hole is None or not hole[0] < when < hole[1]:
            rows.append([str(len(rows) + 1000), "usgs_feed", "live", when.strftime("%Y-%m-%d %H:%M:%S+00"),
                         "ok", "300", "1", "", ""])
        when += timedelta(hours=12)
    archive = support.build_snapshot(folder, {**ROWS, "extraction": rows})
    (folder / "dashboard-snapshot.manifest.json").write_text(
        json.dumps(support.public_manifest(archive)), encoding="utf-8", newline="\n")
    return folder


@pytest.fixture(scope="module")
def continuous_dir(tmp_path_factory):
    """No gap of more than 24 h between feed queries since 2026-11-10."""
    return feed_snapshot(tmp_path_factory.mktemp("panel-continuous"))


@pytest.fixture(scope="module")
def gap_dir(tmp_path_factory):
    """A hole of three days (2026-11-14 12:00 to 11-17 12:00) in the feed queries."""
    return feed_snapshot(tmp_path_factory.mktemp("panel-gap"),
                         hole=(datetime(2026, 11, 14, 12, tzinfo=UTC), datetime(2026, 11, 17, 12, tzinfo=UTC)))


def hatched(figure):
    shapes = figure["data"][0]["marker"].get("pattern", {}).get("shape", [])
    return [i for i, shape in enumerate(shapes) if shape]


def coverage_warning(at):
    return [str(w.value) for w in at.warning if "sin cobertura completa" in str(w.value)]


def test_coverage_note_and_hatching_appear_with_a_feed_gap(app):
    app.radio(key="window").set_value(168).run()
    notes = coverage_warning(app)
    assert len(notes) == 1
    window = phenomenon(app)[1]
    # Before the first feed query there is no coverage of all magnitudes: the 7 days are in the gap.
    assert notes[0].startswith("7 de 7 días de la ventana sin cobertura completa de todas las magnitudes")
    assert "sus recuentos subestiman lo ocurrido" in notes[0]
    assert hatched(window) == list(range(7))
    # M >= 4 is covered by the catalog until its load ends: fewer hatched days or none, never more.
    app.radio(key="min_mag").set_value(4.0).run()
    assert len(hatched(phenomenon(app)[1])) <= 7
    assert not app.exception


def test_coverage_note_does_not_appear_without_a_gap(monkeypatch, workdir, continuous_dir):
    at = start(monkeypatch, continuous_dir)
    assert not at.exception
    assert coverage_warning(at) == [] and hatched(phenomenon(at)[1]) == []
    at.radio(key="window").set_value(168).run()
    # 2026-11-13 to 11-19 sit inside the continuous feed (from 11-10): covered.
    assert coverage_warning(at) == [] and hatched(phenomenon(at)[1]) == []
    at.radio(key="window").set_value(720).run()
    assert 0 < len(hatched(phenomenon(at)[1])) < 30  # days before the feed began have no coverage of small events
    assert len(coverage_warning(at)) == 1
    at.radio(key="min_mag").set_value(4.0).run()
    assert coverage_warning(at) == []  # M >= 4 comes from the catalog before 11-09 and from the feed after
    assert_clean(at)


def test_a_feed_hole_hatches_exactly_its_days(monkeypatch, workdir, gap_dir):
    at = start(monkeypatch, gap_dir)
    at.radio(key="window").set_value(168).run()  # days 2026-11-13 to 11-19
    assert not at.exception
    # Days 11-14, 11-15 and 11-16 cannot have been captured by the feed.
    assert hatched(phenomenon(at)[1]) == [1, 2, 3]
    notes = coverage_warning(at)
    assert len(notes) == 1 and notes[0].startswith("3 de 7 días de la ventana sin cobertura completa de todas")
    at.radio(key="min_mag").set_value(4.0).run()
    assert hatched(phenomenon(at)[1]) == [1, 2, 3]
    assert coverage_warning(at)[0].startswith("3 de 7 días de la ventana sin cobertura completa de magnitudes M ≥ 4")
    # A day count that does not include the hole: the window ending at 2026-11-14 has none of it.
    at.select_slider(key="end-168").set_value(datetime(2026, 11, 14, tzinfo=UTC)).run()
    assert coverage_warning(at) == [] and hatched(phenomenon(at)[1]) == []
