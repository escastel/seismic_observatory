"""«Tubería»: how the data reach the panel (spec 021, FR-027 to FR-031). Only the period filter applies."""

import datetime as dt
import html
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from dashboard import panel_data
from streamlit_app import layout

QUERIES_DIR = Path(__file__).resolve().parents[1] / "db" / "queries"
OFFLINE = "no disponible sin conexión a la base"


@st.cache_resource(show_spinner=False)
def _frames(_engine, fingerprint):
    del fingerprint  # only part of the cache key
    return panel_data.load_frames(_engine, QUERIES_DIR)


def _num(value):
    return f"{value:,.0f}".replace(",", ".")


def _value_text(kpi):
    value = kpi["current"]
    if value is None:
        return "ND"
    if kpi["percent"]:
        return f"{value:.1f} %".replace(".", ",")
    return _num(value)


def _change_text(kpi):
    change, ref = kpi["change"], kpi["reference"]
    if ref is None:
        return "ND frente al periodo anterior"
    ref_text = f"{ref:.1f} %".replace(".", ",") if kpi["percent"] else _num(ref)
    if change is None:
        return f"ND · {ref_text} en el periodo anterior"
    arrow = "▲" if change > 0 else "▼" if change < 0 else "■"
    amount = f"{abs(change):.1f}".replace(".", ",")
    return f"{arrow} {amount} {kpi['change_unit']} · {ref_text} en el periodo anterior"


def _series(values):
    return [v for v in values] if values and any(v is not None for v in values) else None


def _boxes(totals, fresh, period_label):
    ref, gen = fresh["reference_time"], fresh["generated_at"]
    return [
        ("USGS", "Publica los terremotos del mundo.", f"{_num(totals['requests'])} consultas en {period_label}"),
        ("Kafka", "Cola de mensajes: reparte cada evento.", OFFLINE),
        ("Consumidor", "Lee la cola, valida y guarda.", OFFLINE),
        ("PostgreSQL", "Guarda eventos y sus versiones.",
         f"{_num(totals['events_ingested'])} eventos cargados en la base en {period_label}, incluida la carga histórica · "
         f"{_num(totals['versions_total'])} versiones en total (sin fecha propia) · "
         f"{_num(totals['quarantine'])} en cuarentena"),
        ("Instantánea", "Copia pública de solo lectura.",
         f"Referencia {ref:%Y-%m-%d %H:%M} UTC · generada {gen:%Y-%m-%d %H:%M} UTC"),
        ("Panel", "Lee la instantánea, no la base.", "Esta página"),
    ]


def _diagram(boxes):
    cells = []
    for i, (name, text, figure) in enumerate(boxes):
        muted = " obs-pipe-off" if figure == OFFLINE else ""
        cells.append(
            f'<div class="obs-pipe-box"><div class="obs-pipe-name">{html.escape(name)}</div>'
            f'<div class="obs-pipe-text">{html.escape(text)}</div>'
            f'<div class="obs-pipe-fig{muted}">{html.escape(figure)}</div></div>')
        if i < len(boxes) - 1:
            cells.append('<div class="obs-pipe-arrow">→</div>')
    style = (
        "<style>.obs-pipe{display:flex;flex-wrap:wrap;align-items:stretch;gap:.4rem;margin:.9rem 0 1.6rem 0}"
        ".obs-pipe-box{flex:1 1 9rem;border:1px solid #d5d9df;border-radius:8px;padding:.6rem .7rem;"
        f"border-top:4px solid {layout.CURRENT}}}"
        f".obs-pipe-name{{font-size:1.15rem;font-weight:700;color:{layout.CURRENT}}}"
        f".obs-pipe-text{{font-size:1rem;color:{layout.TEXT};margin-bottom:.4rem}}"
        f".obs-pipe-fig{{font-size:1rem;font-weight:600;color:{layout.TEXT}}}"
        f".obs-pipe-off{{font-weight:400;font-style:italic;color:{layout.MUTED}}}"
        f".obs-pipe-arrow{{align-self:center;font-size:1.8rem;color:{layout.MUTED}}}"
        "@media (max-width:640px){.obs-pipe{flex-direction:column}.obs-pipe-arrow{transform:rotate(90deg);"
        "align-self:center}.obs-pipe-box{flex:1 1 auto}}</style>")
    st.markdown(style + f'<div class="obs-pipe">{"".join(cells)}</div>', unsafe_allow_html=True)


MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _range_text(bounds):
    """«14 oct – 12 nov 2026» from (start, exclusive end); the end shown is end - 1 day."""
    start, end = (b.date() if isinstance(b, dt.datetime) else b for b in bounds)
    last = end - dt.timedelta(days=1)
    first = f"{start.day} {MONTHS[start.month - 1]}" + (f" {start.year}" if start.year != last.year else "")
    return f"{first} – {last.day} {MONTHS[last.month - 1]} {last.year}"


def _requests_chart(rows):
    fig = go.Figure()
    days = [r["day"] for r in rows]
    fig.add_bar(x=days, y=[r["succeeded"] for r in rows], name="Correctas", marker_color=layout.CURRENT)
    fig.add_bar(x=days, y=[r["failed"] for r in rows], name="Fallidas", marker_color=layout.ACCENT)
    step = max(1, -(-len(days) // 8))
    ticks = days[::step]
    fig.update_layout(barmode="stack", height=250, margin={"l": 0, "r": 0, "t": 40, "b": 0},
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend={"orientation": "h", "y": 1.14, "font": {"size": 16}, "traceorder": "normal"}, font={"size": 16, "color": layout.TEXT},
                      yaxis={"automargin": True, "rangemode": "tozero", "title": None},
                      xaxis={"automargin": True, "title": None, "tickvals": ticks, "ticktext": [f"{d.day} {MONTHS[d.month - 1]}" for d in ticks]})
    return fig


def render(ctx):
    period = ctx.filters["period"]
    ref_time = ctx.reference_time
    generated = ctx.engine.manifest.get("generated_at") if getattr(ctx.engine, "manifest", None) else None
    fresh = panel_data.freshness(ref_time, generated)
    frames = _frames(ctx.engine, ctx.fingerprint)
    info = panel_data.period_info(ref_time.isoformat(), period)
    label = info["label"]
    kp = panel_data.pipeline_kpis(frames, ref_time.isoformat(), period)
    totals = panel_data.pipeline_totals(frames, ref_time.isoformat(), period)

    layout.header(
        f"Tubería de datos · {label}",
        f"Cómo llegan los datos al panel · datos de la instantánea del {ref_time:%Y-%m-%d %H:%M} UTC · "
        f"filtro: periodo · periodo anterior: {_range_text(info['previous'])} · "
        f"unidades: consultas, % y ms · sin duración: {kp['no_duration']}. "
        "El periodo reciente puede estar incompleto.",
        legend=("periodo actual", "periodo anterior"),
        short=f"{label} · filtro: periodo · El periodo reciente puede estar incompleto.")

    if not kp["has_requests"]:
        st.info(kp["no_requests_text"])
    else:
        cols = st.columns(4)
        for col, kpi in zip(cols, kp["kpis"]):
            with col:
                layout.kpi_card(f"pipe-{kpi['key']}", kpi["label"], _value_text(kpi), _change_text(kpi),
                                _series(kpi["spark_current"]), _series(kpi["spark_reference"]),
                                spark_label="por semana" if kpi["step"] == "semana" else "por día")

    st.markdown('<div class="obs-chart-title">Recorrido del dato</div>', unsafe_allow_html=True)
    _diagram(_boxes(totals, fresh, label))
    st.markdown(
        '<div class="obs-decl">El panel lee una instantánea pública y no la base de datos, así que no depende '
        "de ninguna conexión y puede alojarse fuera. La instantánea se publica una vez al día; Kafka y el "
        "consumidor solo existen dentro de la base, por eso no tienen cifras aquí. La cifra de PostgreSQL cuenta "
        "eventos por fecha de carga en la base y de cualquier magnitud; «Fenómeno» cuenta terremotos de magnitud 4 o "
        "más por la fecha en que ocurrieron.</div>", unsafe_allow_html=True)
    st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)  # room before the next title (M15)

    left, right = st.columns([3, 2])
    with left:
        st.markdown('<div class="obs-chart-title">Consultas a USGS por día</div>', unsafe_allow_html=True)
        if kp["has_requests"]:
            layout.show_figure(_requests_chart(panel_data.requests_per_day(frames, ref_time.isoformat(), period)),
                               "pipe-requests")
        else:
            st.markdown(f'<div class="obs-empty">{html.escape(kp["no_requests_text"])}</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="obs-chart-title">Frescura</div>', unsafe_allow_html=True)
        st.markdown(
            f"- Hora de referencia de los datos: **{fresh['reference_time']:%Y-%m-%d %H:%M} UTC**\n"
            f"- Generación de la instantánea: **{fresh['generated_at']:%Y-%m-%d %H:%M} UTC**\n"
            f"- Antigüedad: **{fresh['age_days']} días**\n"
            "- Se publica una vez al día")
        if fresh["stale"]:
            st.warning("Han pasado más de 7 días desde la generación: las cifras pueden estar desfasadas.")
    st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
