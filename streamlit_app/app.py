"""Read-only interactive panel over a public data snapshot (spec 021).

Three pages (Fenómeno, Calidad del dato, Tubería) with shared sidebar filters (period, magnitude
range, area) kept in st.session_state. The panel shows only results: no code, no SQL, no paths, no
free text input. The only SQL is db/queries/dashboard.sql and db/queries/delivery.sql, run through
the embedded snapshot engine.

Run from any working directory:  streamlit run streamlit_app/app.py
"""

import datetime as dt
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # the host runs the file from another working directory
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from dashboard import engine as engine_module  # noqa: E402
from dashboard import panel_data  # noqa: E402
from dashboard import snapshot  # noqa: E402
from streamlit_app import layout, phenomenon, pipeline, quality  # noqa: E402

QUERIES_PATH = ROOT / "db" / "queries" / "dashboard.sql"
MANIFEST_TTL_SECONDS = 15 * 60  # how often the public manifest is checked for a newer snapshot
STALE_DAYS = 7
GENERIC_ERROR = "No se ha podido mostrar el cuadro de mando. Vuelve a intentarlo en unos minutos."
DOWNLOAD_ERROR = "No se ha podido descargar la instantánea de datos. Vuelve a intentarlo en unos minutos."
SOURCES = "USGS · Natural Earth"
AREA_ALL, AREA_SEA = "all", "sea"
MAG_STEP = 0.5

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


class PanelError(RuntimeError):
    """An error whose message is already in Spanish and has no technical detail."""


def get_engine():
    """The engine for the current snapshot and its fingerprint; raises with a message safe to show."""
    base = snapshot.base_url()
    sha = _current_sha(base)
    try:
        with st.spinner("Preparando el panel: descargando y comprobando la instantánea de datos (puede tardar hasta un minuto la primera vez)…"):
            return _load_engine(base, sha), sha
    except (snapshot.SnapshotError, engine_module.EngineError) as exc:
        if _ENGINES.get(base) is not None:
            return _ENGINES[base], sha  # a newer snapshot failed: keep the one already loaded
        message = str(exc)
        raise PanelError(DOWNLOAD_ERROR if message.startswith("No se pudo descargar") else message) from exc


# --- event payload -----------------------------------------------------------------------------

def _load_events(engine):
    """delivery.pack payload of the snapshot."""
    return panel_data.load_events(engine, ROOT / "db" / "queries")


@st.cache_resource(show_spinner=False)
def _payload(_engine, sha):
    """One payload per process and snapshot fingerprint."""
    del sha  # only part of the cache key
    return _load_events(_engine)


# --- context passed to every page --------------------------------------------------------------

@dataclass(frozen=True)
class PanelContext:
    engine: object            # engine_module.Engine of the verified snapshot
    payload: dict             # delivery.pack payload (periods, countries, events)
    reference_time: dt.datetime  # snapshot reference time, UTC aware
    filters: dict             # {"period": id, "mag_lo": float, "mag_hi": float, "area": "all"|"sea"|country_id}
    fingerprint: str | None   # sha256 of the snapshot archive (cache key for page computations)


# --- filters (sidebar) -------------------------------------------------------------------------

DEFAULT_RANGE = (4.0, 9.0)

# Which filters each page uses.
APPLIES = {
    "phenomenon": {"period": True, "mag_range": True, "area": True},
    "quality": {"period": True, "mag_range": False, "area": False},
    "pipeline": {"period": True, "mag_range": False, "area": False},
}


def _defaults(payload):
    default = payload["default"]
    return {"period": default["period"], "mag_range": (float(default["mag_lo"]), float(default["mag_hi"])),
            "area": default["area"]}


def _mag_options():
    n = round((DEFAULT_RANGE[1] - DEFAULT_RANGE[0]) / MAG_STEP)
    return [DEFAULT_RANGE[0] + i * MAG_STEP for i in range(n + 1)]


def _area_options(payload):
    return [AREA_ALL, AREA_SEA] + [cid for cid, _ in payload["countries"]]


def _init_filters(payload):
    """Valid values for the three keys: first visit or a value no longer in the payload."""
    ss, defaults = st.session_state, _defaults(payload)
    if ss.get("period") not in {p["id"] for p in payload["periods"]}:
        ss["period"] = defaults["period"]
    rng = ss.get("mag_range")
    options = _mag_options()
    if not (isinstance(rng, (tuple, list)) and len(rng) == 2 and rng[0] < rng[1]
            and rng[0] in options and rng[1] in options):
        ss["mag_range"] = defaults["mag_range"]
    if ss.get("area") not in _area_options(payload):
        ss["area"] = AREA_ALL


def _mag_widget_key():
    """Key of the magnitude slider; the filter itself lives in "mag_range". The key changes on «Quitar
    filtros» so the browser draws a new slider at the default range instead of keeping its own value."""
    return f"mag_slider_{st.session_state.get('mag_generation', 0)}"


def _clear_filters(defaults):
    for key, value in defaults.items():
        st.session_state[key] = value
    st.session_state.pop(_mag_widget_key(), None)
    st.session_state["mag_generation"] = st.session_state.get("mag_generation", 0) + 1


def _on_magnitude():
    st.session_state["mag_range"] = tuple(float(v) for v in st.session_state[_mag_widget_key()])


def _area_label(value, names):
    return {AREA_ALL: "Todo el mundo", AREA_SEA: "En el mar (sin país)"}.get(value) or names.get(value, value)


def sidebar_filters(payload, reference_time, applies):
    """Draw the filters; every widget is always drawn (so its value survives page changes) and the
    ones that do not apply are hidden with CSS and replaced by one note. Returns the filters dict."""
    names = dict(payload["countries"])
    labels = {p["id"]: p["label"] for p in payload["periods"]}
    with st.sidebar:
        st.subheader("Filtros")
        st.selectbox("Periodo (UTC)", list(labels), key="period", format_func=labels.get,
                     disabled=not applies["period"])
        # A range select_slider needs value=(lo, hi): without it Streamlit 1.68 treats it as a single value
        # and drops the range the browser sends. Its own key avoids setting a widget value twice.
        # Where magnitude and area do not apply they are drawn inside a CSS-hidden container so their
        # values survive page changes.
        hidden = not (applies["mag_range"] and applies["area"])
        with st.container(key="obs-na-filters") if hidden else st.container():
            st.select_slider("Magnitud", options=_mag_options(), value=tuple(st.session_state["mag_range"]),
                             key=_mag_widget_key(), on_change=_on_magnitude,
                             format_func=lambda v: f"{v:.1f}".replace(".", ","))
            st.selectbox("País o mar", _area_options(payload), key="area",
                         format_func=lambda v: _area_label(v, names))
        if hidden:
            st.caption(layout.NOT_APPLICABLE)
        st.button("Quitar filtros", on_click=_clear_filters, args=(_defaults(payload),))
        st.caption(f"Datos: instantánea del {reference_time.strftime('%Y-%m-%d %H:%M')} UTC. Fuente: {SOURCES}.")
    lo, hi = st.session_state["mag_range"]
    return {"period": st.session_state["period"], "mag_lo": float(lo), "mag_hi": float(hi),
            "area": st.session_state["area"]}


def stale_warning(reference_time):
    age_days = (dt.datetime.now(dt.timezone.utc) - reference_time).days
    if age_days > STALE_DAYS:
        st.warning(f"Los datos son del {reference_time.strftime('%Y-%m-%d')}: han pasado más de {STALE_DAYS} días "
                   "y las cifras pueden estar desfasadas.")


# --- page ---------------------------------------------------------------------------------------

def _pages(ctx_holder):
    def make(module, key):
        def page():
            stale_warning(ctx_holder["ctx"].reference_time)
            module.render(ctx_holder["ctx"])
        page.__name__ = key
        return page

    return {
        "phenomenon": st.Page(make(phenomenon, "phenomenon"), title="Fenómeno", url_path="", default=True),
        "quality": st.Page(make(quality, "quality"), title="Calidad del dato", url_path="calidad"),
        "pipeline": st.Page(make(pipeline, "pipeline"), title="Tubería", url_path="tuberia"),
    }


def main():
    st.set_page_config(page_title="Observatorio Sísmico", layout="wide", initial_sidebar_state="auto")
    layout.inject_css()
    try:
        engine, sha = get_engine()
        payload = _payload(engine, sha)
        reference_time = dt.datetime.fromisoformat(engine.reference_time.replace("Z", "+00:00"))
        if reference_time.tzinfo is None:
            reference_time = reference_time.replace(tzinfo=dt.timezone.utc)
        _init_filters(payload)
        holder = {}
        pages = _pages(holder)
        current = st.navigation(list(pages.values()), position="sidebar")
        key = next(k for k, p in pages.items() if p is current)
        filters = sidebar_filters(payload, reference_time, APPLIES[key])
        holder["ctx"] = PanelContext(engine, payload, reference_time, filters, sha)
        current.run()
    except PanelError as exc:
        st.error(str(exc))
    except Exception:  # noqa: BLE001 - never show a trace or technical detail
        st.error(GENERIC_ERROR)


main()
