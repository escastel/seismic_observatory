"""Read-only interactive panel over a public data snapshot (spec 018, T020).

Three tabs (Fenómeno, Tubería, Fuente) with the same metrics and design as
the former notebook 02-dashboard (spec 017, retired in spec 020). The panel shows only results: no code, no SQL, no paths, no free
text input. Every value passed to the engine comes from dashboard.params and is run with
dashboard.queries.run (through Engine.run); the only SQL is db/queries/dashboard.sql.

Run from any working directory:  streamlit run streamlit_app/app.py
"""

import datetime as dt
import functools
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # the host runs the file from another working directory
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from dashboard import engine as engine_module  # noqa: E402
from dashboard import params, snapshot  # noqa: E402
from streamlit_app import views  # noqa: E402

QUERIES_PATH = ROOT / "db" / "queries" / "dashboard.sql"
MANIFEST_TTL_SECONDS = 15 * 60  # how often the public manifest is checked for a newer snapshot
STALE_DAYS = 7
GENERIC_ERROR = "No se ha podido mostrar el cuadro de mando. Vuelve a intentarlo en unos minutos."
DOWNLOAD_ERROR = "No se ha podido descargar la instantánea de datos. Vuelve a intentarlo en unos minutos."
CHART_CONFIG = {"displayModeBar": False}
ENABLE_PLAY = False  # automatic playback: only on if a step measures under 1 s in the deployment (T025)
PLAY_INTERVAL_SECONDS = 1.0

# Last snapshot fingerprint seen and engine in use, per source: a failed check or reload keeps
# serving what is already loaded.
_LAST_SHA = {}
_ENGINES = {}


# --- loading the snapshot ----------------------------------------------------------------------

@st.cache_data(ttl=MANIFEST_TTL_SECONDS, show_spinner=False)
def _manifest_sha(base):
    return snapshot.fetch_manifest(base)["archive"]["sha256"]


def _current_sha(base):
    try:
        _LAST_SHA[base] = _manifest_sha(base)
    except (snapshot.SnapshotError, KeyError, TypeError):
        pass  # keep the last known fingerprint; the loader reports a real failure
    return _LAST_SHA.get(base)


@st.cache_resource(show_spinner=False)
def _load_engine(base, sha):
    """Download, verify and load one snapshot; one engine per process and fingerprint."""
    del sha  # only part of the cache key: a new snapshot is a new key
    with tempfile.TemporaryDirectory(prefix="panel-snapshot-") as tmp:
        archive, manifest = snapshot.download(base, tmp)
        snapshot.verify(archive, manifest)
        loaded = engine_module.open_snapshot(archive, QUERIES_PATH)
    try:
        loaded.selfcheck()
    except Exception:
        loaded.close()
        raise
    previous = _ENGINES.get(base)
    _ENGINES[base] = loaded
    if previous is not None:
        previous.close()
    return loaded


def get_engine():
    """The engine for the current snapshot; raises with a message that is safe to show."""
    base = snapshot.base_url()
    sha = _current_sha(base)
    try:
        with st.spinner("Cargando la instantánea…"):
            return _load_engine(base, sha)
    except (snapshot.SnapshotError, engine_module.EngineError) as exc:
        if _ENGINES.get(base) is not None:
            return _ENGINES[base]  # a newer snapshot failed: keep the one already loaded
        message = str(exc)
        raise PanelError(DOWNLOAD_ERROR if message.startswith("No se pudo descargar") else message) from exc


class PanelError(RuntimeError):
    """An error whose message is already in Spanish and has no technical detail."""


# --- queries -----------------------------------------------------------------------------------

def _settings(state):
    """params.to_settings names the variables 'dash.<name>'; queries.run wants '<name>'."""
    return {key.removeprefix("dash."): value for key, value in params.to_settings(state).items()}


def run(engine, name, state=None):
    """One named query as a DataFrame; with a state, with its filters as session variables."""
    return views.to_frame(engine.run(name, None if state is None else _settings(state)))


def one(engine, name, state=None):
    """The single row of a one-row query as a dict."""
    frame = run(engine, name, state)
    return frame.iloc[0].astype(object).where(frame.iloc[0].notna(), None).to_dict()


def show(fig, key):
    st.plotly_chart(fig, width="stretch", config=CHART_CONFIG, key=key)


# --- state and controls ------------------------------------------------------------------------

def _end_key(hours):
    return f"end-{hours}"


def build_state(ss, reference_time):
    """The State described by the session (widgets and click results); no widget is created here."""
    state = params.set_window(params.State(), ss.get("window", 24))
    positions = params.end_positions(reference_time, state.window_hours)
    end = ss.get(_end_key(state.window_hours))
    if end is not None and end != positions[-1]:  # the last position is the default end
        state = params.set_end(state, end)
    state = params.set_min_mag(state, ss.get("min_mag"))
    state = params.set_country(state, ss.get("country"), ss.get("_countries"))
    return replace(state, sel=ss.get("sel"), interval=ss.get("interval"))


def _stop_playing():
    st.session_state["playing"] = False


def _on_window_or_end_change():
    """A new window or end drops the window selection (it no longer belongs to the window)."""
    st.session_state["sel"] = None
    st.session_state["notice"] = None
    _stop_playing()


def _clear_filters():
    """'Quitar filtros': country, window selection and magnitude interval; the rest stays."""
    st.session_state["country"] = None
    st.session_state["sel"] = None
    st.session_state["interval"] = None
    st.session_state["notice"] = None
    _stop_playing()


def _clear_one(key):
    st.session_state[key] = None
    st.session_state["notice"] = None
    _stop_playing()


def _on_click(chart, key):
    """A click on a bar: params.apply_click gives the new state; the chart is then recreated (new
    epoch) so that a second click on the same bar is a new selection and removes the filter."""
    ss = st.session_state
    try:
        points = ss[key]["selection"]["points"]
    except (KeyError, TypeError):
        return
    if not points:
        return
    ss["epoch"] = ss.get("epoch", 0) + 1
    ss["notice"] = None
    _stop_playing()
    payload = points[0].get("customdata")
    try:
        if chart == "country":
            payload = payload[0] if isinstance(payload, (list, tuple)) else payload
        elif chart == "window":
            kind, start, end = payload
            payload = (kind, dt.datetime.fromisoformat(start), dt.datetime.fromisoformat(end))
        else:
            payload = tuple(payload)
        state, notice = params.apply_click(build_state(ss, ss["_reference"]), chart, payload, ss.get("_countries"))
    except (ValueError, TypeError):
        return  # a stale or malformed click changes nothing
    ss["country"], ss["sel"], ss["interval"], ss["notice"] = state.country, state.sel, state.interval, notice


def show_clickable(fig, chart):
    """A chart whose bars can be clicked; the key carries the epoch (see _on_click)."""
    key = f"chart-{chart}-{st.session_state.get('epoch', 0)}"
    st.plotly_chart(
        fig, width="stretch", config=CHART_CONFIG, key=key, selection_mode="points",
        on_select=functools.partial(_on_click, chart, key),
    )


def controls(countries, reference_time):
    """The control row, above the phenomenon view. Returns the State the widgets describe."""
    ss = st.session_state
    ss["_countries"], ss["_reference"] = countries, reference_time
    ids = [None, params.NO_COUNTRY] + list(countries)
    if ss.get("country") not in ids:
        ss["country"] = None
    columns = st.columns([2, 2, 3, 1.4], vertical_alignment="bottom")
    columns[0].radio("Ventana", params.WINDOW_HOURS, key="window", horizontal=True,
                     format_func=views.WINDOW_LABELS.get, on_change=_on_window_or_end_change)
    columns[1].radio("Magnitud mínima", params.MIN_MAGS, key="min_mag", horizontal=True,
                     format_func=views.MIN_MAG_LABELS.get)
    columns[2].selectbox("País", ids, key="country", placeholder="Todos",
                         format_func=lambda cid: views.country_label(cid, countries))
    columns[3].button("Quitar filtros", on_click=_clear_filters)

    hours = ss["window"]
    positions = params.end_positions(reference_time, hours)
    if ss.get(_end_key(hours)) not in positions:
        ss[_end_key(hours)] = positions[-1]
    time_column, play_column = st.columns([6, 1], vertical_alignment="bottom")
    time_column.select_slider(
        "Final de la ventana (UTC)", options=positions, key=_end_key(hours),
        format_func=lambda value: value.strftime("%Y-%m-%d %H:%M"), on_change=_on_window_or_end_change,
    )
    if ENABLE_PLAY:
        play_column.toggle("Reproducir", key="playing")

    state = build_state(ss, reference_time)
    active = views.chips(state, countries)
    if active:
        chip_columns = st.columns(max(len(active), 3))
        for column, (key, label) in zip(chip_columns, active):
            column.button("✕ " + label, key=f"chip-{key}", on_click=_clear_one, args=(key,))
    if ss.get("notice"):
        st.info(ss["notice"])
    return state, positions


def _play_step(positions, hours):
    """Advance the time control one position; stop at the end."""
    ss = st.session_state
    if not ss.get("playing"):
        return
    current = ss.get(_end_key(hours))
    index = positions.index(current) if current in positions else len(positions) - 1
    if index + 1 >= len(positions):
        ss["playing"] = False
    else:
        ss[_end_key(hours)] = positions[index + 1]
        ss["sel"] = None
    st.rerun()


def player(positions, hours):
    """Optional automatic playback: one fragment that moves the time control one step per tick."""
    if ENABLE_PLAY and st.session_state.get("playing"):
        st.fragment(run_every=PLAY_INTERVAL_SECONDS)(_play_step)(positions, hours)


# --- the three views ---------------------------------------------------------------------------

def phenomenon_tab(engine):
    countries_frame = run(engine, "filter-countries")
    countries = dict(zip(countries_frame["country_id"], countries_frame["name_es"]))
    country_ids = {name: cid for cid, name in countries.items()}

    state, positions = controls(countries, dt.datetime.fromisoformat(engine.reference_time))
    hourly = state.window_hours == 24
    summary = one(engine, "phenomenon-summary", state)
    vs2025 = one(engine, "phenomenon-vs-2025", state)
    window = run(engine, "phenomenon-hourly" if hourly else "phenomenon-daily", state)
    by_country = run(engine, "phenomenon-by-country", state)
    bins = run(engine, "phenomenon-magnitude-bins", state)
    uncovered, missing, total = views.coverage_marks(window, run(engine, "phenomenon-coverage"), state.min_mag, hourly)

    st.markdown(views.phenomenon_declaration(summary, vs2025, state, countries))
    note = views.coverage_note(missing, total, state.min_mag)
    if note:
        st.warning(note)
    st.info(views.NOTICE_PHENOMENON)
    show(views.phenomenon_kpis(summary, vs2025, state), "kpis-phenomenon")
    show_clickable(views.window_chart(window, state, uncovered), "window")
    left, right = st.columns(2)
    with left:
        show_clickable(views.country_chart(by_country, state, country_ids), "country")
        st.caption("«Otros países» agrupa varios países y no se puede seleccionar.")
    with right:
        show_clickable(views.magnitude_chart(bins, summary, state), "interval")
    player(positions, state.window_hours)


def pipeline_tab(engine):
    rows = {
        "freshness": one(engine, "pipeline-freshness"), "cycles": one(engine, "pipeline-cycles"),
        "failures": one(engine, "pipeline-failures"), "delay": one(engine, "pipeline-ingestion-delay"),
        "duration": one(engine, "pipeline-request-duration"), "retries": one(engine, "pipeline-retries"),
        "quarantine": one(engine, "pipeline-new-quarantine"),
    }
    st.markdown(views.pipeline_declaration(rows, engine.reference_time))
    show(views.pipeline_kpis(rows), "kpis-pipeline")
    left, right = st.columns([5, 4])
    with left:
        show(views.pipeline_cycles_chart(run(engine, "pipeline-cycles-hourly")), "chart-cycles")
    with right:
        show(views.pipeline_bullets(rows), "chart-bullets")


def source_tab(engine):
    rows = {
        "depth10": one(engine, "source-depth-10km"), "missing_mag": one(engine, "source-missing-magnitude"),
        "revised": one(engine, "source-revised"), "negative": one(engine, "source-negative-depth"),
    }
    st.markdown(views.source_declaration(rows, engine.reference_time))
    show(views.source_kpis(rows), "kpis-source")
    left, right = st.columns(2)
    with left:
        show(views.source_types_chart(run(engine, "source-mag-types")), "chart-types")
    with right:
        show(views.source_depth_chart(run(engine, "source-depth-10km-by-magnitude")), "chart-depth")


# --- page --------------------------------------------------------------------------------------

def origin_banner(engine):
    reference = dt.datetime.fromisoformat(engine.reference_time)
    age_days = max(0, (dt.datetime.now(dt.timezone.utc) - reference).days)
    text = views.origin_notice(engine.reference_time, age_days)
    if age_days > STALE_DAYS:
        st.warning(text + " Han pasado más de 7 días: las cifras pueden estar desfasadas.")
    else:
        st.caption(text)


def main():
    st.set_page_config(page_title="Observatorio Sísmico", layout="wide")
    st.title("Observatorio Sísmico: cuadro de mando")
    try:
        engine = get_engine()
        origin_banner(engine)
        tabs = st.tabs(["Fenómeno", "Tubería", "Fuente"])
        with tabs[0]:
            phenomenon_tab(engine)
        with tabs[1]:
            pipeline_tab(engine)
        with tabs[2]:
            source_tab(engine)
    except PanelError as exc:
        st.error(str(exc))
    except Exception:  # noqa: BLE001 - never show a trace or technical detail
        st.error(GENERIC_ERROR)


main()
