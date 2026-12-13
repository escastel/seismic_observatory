"""Page "Calidad del dato" (spec 021, FR-020 to FR-026): KPI, weekly 10 km line, magnitude types,
quality profile before cleaning and 10 km by magnitude. Only the period filter applies."""

import datetime as dt
import html
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from dashboard import panel_data
from streamlit_app import layout

QUERIES_DIR = Path(__file__).resolve().parents[1] / "db" / "queries"
MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
SNAPSHOT_SCOPE = "toda la instantánea"
CHART_FONT = {"size": 16, "color": layout.TEXT}


@st.cache_resource(show_spinner=False)
def _frames(_engine, fingerprint):
    """The nine panel frames, once per process and snapshot fingerprint."""
    del fingerprint  # only part of the cache key
    return panel_data.load_frames(_engine, QUERIES_DIR)


# --- formatting ----------------------------------------------------------------------------------

def _num(value, decimals=0):
    if value is None or value != value:
        return "ND"
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _pct(value, decimals=1):
    return "ND" if value is None or value != value else f"{_num(value, decimals)} %"


def _day_text(day):
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def _kpi_value(kpi):
    return _pct(kpi["current"]) if kpi["percent"] else _num(kpi["current"])


def _kpi_change(kpi, period_label):
    """"▲ +3,2 pp · 41,0 % en el año anterior" or "ND · ..." when there is nothing to compare."""
    ref = kpi["reference"]
    ref_text = _pct(ref) if kpi["percent"] else _num(ref)
    where = "el año anterior" if kpi["reference_kind"] == panel_data.YEAR_AGO else "el periodo anterior"
    change = kpi["change"]
    if change is None or change != change or ref is None:
        return f"ND · sin datos en {where}"
    arrow = "▲" if change > 0 else ("▼" if change < 0 else "■")
    unit = " pp" if kpi["change_unit"] == "pp" else " %"
    return f"{arrow} {_num(change, 1)}{unit} · {ref_text} en {where}"


def _has_values(series):
    return bool(series) and any(v is not None and v == v and v != 0 for v in series)


def _plot_series(series):
    """The series when it has non-zero values and enough points (layout.drawable), else None."""
    return series if _has_values(series) and layout.drawable(series) else None


def _range_text(bounds):
    """«14 oct – 12 nov 2026» from (start, exclusive end); the end shown is end - 1 day."""
    start, end = (b.date() if isinstance(b, dt.datetime) else b for b in bounds)
    last = end - dt.timedelta(days=1)
    first = f"{start.day} {MONTHS[start.month - 1]}" + (f" {start.year}" if start.year != last.year else "")
    return f"{first} – {last.day} {MONTHS[last.month - 1]} {last.year}"


# --- texts ---------------------------------------------------------------------------------------

def _incomplete_note(info, reference_time):
    """How incomplete the period is, from the snapshot reference time; None when it is complete."""
    ref_day = reference_time.date()
    if reference_time.replace(tzinfo=None) >= dt.datetime.combine(info["end"], dt.time()):
        return None
    if ref_day < info["start"]:
        return None
    missing = (info["end"] - ref_day).days - 1
    last = f"{reference_time.strftime('%H:%M')} UTC del {_day_text(ref_day)}"
    text = f"el último día solo llega hasta las {last}"
    if missing > 0:
        text += f" y faltan {missing} día{'s' if missing != 1 else ''} del periodo"
    return text


def _declaration(info, prof, reference_time):
    totals = prof["totals"]
    depth_missing = next((r["missing"] for r in prof["rows"] if r["field"] == "depth_km"), 0)
    return (
        f"{_num(totals.get('events', 0))} eventos y {_num(totals.get('versions', 0))} versiones en la instantánea · "
        "se analiza antes de limpiar: tipos, ausentes, rangos y duplicados · "
        f"filtro: periodo ({info['label']}) · periodo anterior: {_range_text(info['previous'])} · "
        f"año anterior: {_range_text(info['year_ago'])} · unidades: eventos y % · "
        f"sin magnitud: {_num(totals.get('no_magnitude', 0))}, sin profundidad: {_num(depth_missing)}. "
        "El periodo reciente puede estar incompleto"
    )


def _finding(prof, info, reference_time):
    """The line at the foot: the most relevant anomaly with its figures, plus the incomplete period."""
    t = prof["totals"]
    events = int(t.get("events", 0))
    neg, flagged = int(t.get("negative_depth", 0)), int(t.get("negative_depth_flagged", 0))
    depth10 = int(t.get("depth10", 0))
    parts = []
    if neg:
        if flagged >= neg:
            parts.append(f"{_num(neg)} profundidades negativas, todas con la marca de calidad, de {_num(events)} eventos")
        else:
            parts.append(f"{_num(neg)} profundidades negativas, {_num(neg - flagged)} sin marca de calidad "
                         f"(marcadas: {_num(flagged)}), de {_num(events)} eventos")
    if depth10 and events:
        parts.append(f"{_num(depth10)} eventos ({_pct(100.0 * depth10 / events)}) tienen exactamente 10 km de profundidad, "
                     "valor por defecto habitual de USGS")
    if not parts:
        parts.append("no se han encontrado anomalías relevantes en el perfil")
    note = _incomplete_note(info, reference_time)
    tail = f"; periodo incompleto: {note}" if note else "; el periodo elegido está completo en la instantánea"
    return "Hallazgo: " + "; ".join(parts) + tail + "."


# --- figures -------------------------------------------------------------------------------------

def _style(fig, height, **layout_kw):
    base = {"showlegend": False, "margin": {"l": 8, "r": 8, "t": 8, "b": 8}}
    base.update(layout_kw)
    fig.update_layout(height=height, font=CHART_FONT, paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", **base)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    fig.update_traces(selector={"type": "bar"}, constraintext="none", textfont={"size": 14})
    return fig


def _weekly_figure(weekly):
    fig = go.Figure()
    weeks = weekly["weeks"]
    fig.add_scatter(x=weeks, y=weekly["previous"], mode="lines", name=str(weekly["year"] - 1),
                    line={"color": layout.REFERENCE, "width": 2}, connectgaps=False,
                    hovertemplate="semana %{x}: %{y:.1f} %<extra></extra>")
    fig.add_scatter(x=weeks, y=weekly["current"], mode="lines", name=str(weekly["year"]),
                    line={"color": layout.CURRENT, "width": 3}, connectgaps=False,
                    hovertemplate="semana %{x}: %{y:.1f} %<extra></extra>")
    if weekly["last_week"] is not None:
        fig.add_annotation(x=weekly["last_week"], y=weekly["last_value"], text=f"<b>{_pct(weekly['last_value'])}</b>",
                           showarrow=False, yshift=0, xanchor="left", xshift=10, font={"size": 16, "color": layout.CURRENT})
    prev_seen = [w for w, v in zip(weeks, weekly["previous"]) if v is not None]
    if prev_seen:
        fig.add_annotation(x=prev_seen[-1], y=weekly["previous"][prev_seen[-1] - 1], text=str(weekly["year"] - 1),
                           showarrow=False, yshift=-22, font={"size": 16, "color": layout.MUTED})
    _style(fig, 240)
    fig.update_xaxes(title_text="semana del año", title_font={"size": 16}, range=[1, 57], gridcolor="#eceef1")
    fig.update_yaxes(rangemode="tozero", ticksuffix=" %", gridcolor="#eceef1")
    return fig


def _types_figure(rows):
    rows = rows[:8]
    names = [r["mag_type"] or "ND" for r in rows]
    fig = go.Figure()
    for side, color, name in (("current", layout.CURRENT, "periodo"), ("reference", layout.REFERENCE, "año anterior")):
        values = [r[side] for r in rows]
        fig.add_bar(x=names, y=[v or 0 for v in values], name=name, marker_color=color,
                    text=[_num(v, 1) if v is not None else "ND" for v in values], textposition="outside", cliponaxis=False,
                    hovertemplate="%{x}: %{y:.1f} %<extra></extra>")
    _style(fig, 240, barmode="group", showlegend=True, margin={"l": 8, "r": 8, "t": 40, "b": 8}, legend={"orientation": "h", "y": 1.12, "font": {"size": 16}})
    fig.update_yaxes(rangemode="tozero", ticksuffix=" %", gridcolor="#eceef1")
    return fig


def _bands_figure(bands):
    fig = go.Figure()
    fig.add_bar(x=[b["band"] for b in bands], y=[b["pct_10km"] or 0 for b in bands], marker_color=layout.CURRENT,
                text=[_num(b["pct_10km"], 1) for b in bands], textposition="outside", cliponaxis=False,
                customdata=[b["events"] for b in bands],
                hovertemplate="%{x}: %{y:.1f} % de %{customdata} eventos<extra></extra>")
    _style(fig, 230)
    fig.update_yaxes(rangemode="tozero", ticksuffix=" %", gridcolor="#eceef1")
    return fig


def _signed(value, decimals):
    return _num(value, decimals).replace("-", "\u2212")


def _range(r):
    """Observed range in Spanish number format ("\u22121,26 a 8,8", "\u22123,17 a 683,578 km")."""
    parts = r["range_text"].split(" \u2013 ")
    if len(parts) != 2:
        count, _, word = r["range_text"].partition(" ")
        return f"{_num(int(count))} {word}" if count.isdigit() else r["range_text"]
    try:
        nums = [(float(p), len(p.split(".")[1]) if "." in p else 0) for p in parts]
    except ValueError:
        return r["range_text"].replace(" \u2013 ", " a ")
    text = " a ".join(_signed(v, d) for v, d in nums)
    return text + (" km" if r["field"] == "depth_km" else "")


def _anomaly(r, totals):
    n = r["anomaly_count"]
    if not n:
        return r["anomaly_text"]
    if r["field"] == "depth_km":
        neg, flagged = int(totals.get("negative_depth", 0)), int(totals.get("negative_depth_flagged", 0))
        d10 = int(totals.get("depth10", n - neg))
        return (f"{_num(neg)} negativas ({_num(flagged)} marcadas) \u00b7 {_num(d10)} de 10 km "
                f"(de {_num(r['total'])}) (toda la instantánea)")
    rest = r["anomaly_text"].split(" ", 1)[1] if " " in r["anomaly_text"] else ""
    return f"{_num(n)} {rest} (de {_num(r['total'])})"


def _profile_table(rows, totals):
    head = "".join(f"<th>{h}</th>" for h in ("Campo", "Tipo", "Ausentes", "Rango observado", "Anomal\u00edas", "Decisi\u00f3n"))
    body = []
    for r in rows:
        missing = _num(r["missing"])
        if r["highlight"]:
            missing = f'<span style="color:{layout.ACCENT};font-weight:700">{missing}</span>'
        cells = (html.escape(r["field"]), html.escape(str(r["data_type"])), missing, html.escape(_range(r)),
                 html.escape(_anomaly(r, totals)), html.escape(r["decision"]))
        body.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    style = ("<style>.obs-profile-wrap{overflow-x:auto;max-width:100%}"
             ".obs-profile{width:100%;border-collapse:collapse;font-size:1rem}"
             ".obs-profile th{text-align:left;color:#6b7280;font-weight:600;border-bottom:1px solid #d5d9de;padding:.3rem .5rem}"
             ".obs-profile td:nth-child(4){white-space:nowrap}"
             ".obs-profile td{border-bottom:1px solid #eceef1;padding:.3rem .5rem;vertical-align:top}</style>")
    return (f'{style}<div class="obs-profile-wrap"><table class="obs-profile"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


# --- page ----------------------------------------------------------------------------------------

def _subtitle(text, scope=None):
    scope_html = f' <span style="color:{layout.MUTED};font-size:1rem;font-weight:400">· {html.escape(scope)}</span>' if scope else ""
    st.markdown(f'<div style="font-size:1.3rem;font-weight:600;color:{layout.TEXT}">{html.escape(text)}{scope_html}</div>',
                unsafe_allow_html=True)


def render(ctx):
    period_id = ctx.filters["period"]
    reference_time = ctx.reference_time
    info = panel_data.period_info(reference_time, period_id)
    frames = _frames(ctx.engine, ctx.fingerprint)
    prof = panel_data.profile(frames)

    short = f"{info['label']} · filtro: periodo · El periodo reciente puede estar incompleto."
    layout.header(f"Calidad del dato · {info['label']}", _declaration(info, prof, reference_time), short=short)

    # Row 1: four KPI.
    kpis = panel_data.quality_kpis(frames, reference_time, period_id)
    for col, kpi in zip(st.columns(4), kpis):
        with col:
            series = _plot_series(kpi["spark_current"])
            ref = _plot_series(kpi["spark_reference"])
            label = "Profundidad negativa (feed, periodo)" if kpi["key"] == "negative_depth" else kpi["label"]
            layout.kpi_card(kpi["key"], label, _kpi_value(kpi), _kpi_change(kpi, info["label"]),
                            series, ref, spark_label=f"por {kpi['step']}")

    # Row 2: weekly 10 km line and magnitude types.
    left, right = st.columns(2)
    with left:
        weekly = panel_data.depth10_weekly(frames, reference_time, period_id)
        _subtitle("Profundidad de 10 km por semana (M ≥ 4)", f"{weekly['year']} frente a {weekly['year'] - 1}")
        if weekly["last_week"] is None and not any(v is not None for v in weekly["previous"]):
            layout.empty_message()
        else:
            layout.show_figure(_weekly_figure(weekly), "quality-weekly")
    with right:
        types = panel_data.mag_types(frames, reference_time, period_id)
        _subtitle("Tipos de magnitud (M ≥ 4, %)", "periodo frente al año anterior")
        if not types:
            layout.empty_message()
        else:
            layout.show_figure(_types_figure(types), "quality-types")

    # Row 3: profile table and 10 km by magnitude.
    left, right = st.columns([3, 2])
    with left:
        _subtitle("Perfil de calidad antes de limpiar", SNAPSHOT_SCOPE)
        st.markdown(_profile_table(prof["rows"], prof["totals"]), unsafe_allow_html=True)
    with right:
        bands = panel_data.depth10_by_magnitude(frames)
        _subtitle("10 km según la magnitud", SNAPSHOT_SCOPE)
        if not bands:
            layout.empty_message()
        else:
            layout.show_figure(_bands_figure(bands), "quality-bands")

    st.markdown(f'<div style="color:{layout.ACCENT};font-size:1.05rem;font-weight:600;margin-top:.5rem">'
                f'{html.escape(_finding(prof, info, reference_time))}</div>', unsafe_allow_html=True)
