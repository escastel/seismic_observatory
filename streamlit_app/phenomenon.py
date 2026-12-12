"""Page «Fenómeno»: how many earthquakes, where, when, how big and how deep (spec 021, FR-010 to FR-019)."""

import datetime as dt
import json
import math
import re
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from dashboard import aggregate as agg
from streamlit_app import layout
from streamlit_app.layout import ACCENT, CURRENT, MUTED, REFERENCE, TEXT

OUTLINE_PATH = Path(__file__).resolve().parents[1] / "dashboard" / "assets" / "world_outline.json"
GOAL = ("Para el público general: cuántos terremotos hubo, dónde, cuándo, de qué tamaño y a qué profundidad, "
        "frente al mismo periodo del año anterior.")
GRID = "#e8ebef"
H_MAP, H_DAY, H_BARS = 205, 205, 190
FONT = {"size": 16, "color": TEXT}


@st.cache_resource(show_spinner=False)
def _outline():
    return json.loads(OUTLINE_PATH.read_text(encoding="utf-8"))


# --- text helpers (same wording as the notebook page) ------------------------------------------

def _dt(iso):
    return dt.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")


def _short_date(iso):
    d = _dt(iso if "T" in iso else iso + "T00:00:00Z")
    return f"{d.day} {agg.MONTHS[d.month - 1]}"


def _date_time(iso):
    d = _dt(iso)
    return f"{d.day} {agg.MONTHS[d.month - 1]} {d.year}, {d:%H:%M} UTC"


def _range_label(start_iso, end_iso):
    """«1–31 oct 2026» or «1 ene – 12 dic 2026»; the end is exclusive."""
    s = _dt(start_iso)
    e = _dt(end_iso) - dt.timedelta(days=1)
    m = agg.MONTHS
    if s.year == e.year and s.month == e.month:
        return f"{s.day}–{e.day} {m[e.month - 1]} {e.year}"
    return (f"{s.day} {m[s.month - 1]}" + (f" {s.year}" if s.year != e.year else "")
            + f" – {e.day} {m[e.month - 1]} {e.year}")


def _ref_label(label):
    return re.sub(r"\d{4}", lambda y: str(int(y.group()) - 1), label, count=1)


def _mag_text(lo, hi):
    return f"≥ {agg.fmt(lo, 1)}" if hi >= 9 else f"{agg.fmt(lo, 1)} a {agg.fmt(hi, 1)}"


def _change_text(a, i, decimals, suffix, ref):
    k = a["kpis"]
    ch, prev = k["change"][i], k["previous"][i]
    arrow = "" if ch is None or ch == 0 else ("▲ " if ch > 0 else "▼ ")
    prev_text = "ND" if prev is None else agg.fmt(prev, decimals) + suffix
    return f"{arrow}{k['change_display'][i]} · {prev_text} en {ref}"


def _base_layout(height, **extra):
    fig_layout = {"height": height, "margin": {"l": 10, "r": 10, "t": 6, "b": 6}, "showlegend": False,
                  "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)", "font": FONT}
    fig_layout.update(extra)
    return fig_layout


def _title(text):
    st.markdown(f'<h3 class="obs-chart-title">{text}</h3>', unsafe_allow_html=True)


# --- charts --------------------------------------------------------------------------------------

def _map_figure(a, outline):
    p = a["map_points"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=outline["lon"], y=outline["lat"], mode="lines", connectgaps=False,
                             line={"color": "#c9ced6", "width": 0.8}, hoverinfo="skip"))
    for strong, color, opacity in ((False, CURRENT, 0.5), (True, ACCENT, 0.9)):
        idx = [i for i, s in enumerate(p["is_strong"]) if s == strong]
        fig.add_trace(go.Scattergl(
            x=[p["longitude"][i] for i in idx], y=[p["latitude"][i] for i in idx], mode="markers",
            marker={"color": color, "opacity": opacity,
                    "size": [max(4, 3 + (p["magnitude"][i] - 3.5) * 3.2) for i in idx]},
            text=[f"<b>{p['place'][i] or 'Sin lugar'}</b><br>{_date_time(p['event_time'][i])}"
                  f"<br>Magnitud {agg.fmt(p['magnitude'][i], 1)} · Profundidad "
                  + ("ND" if p["depth_km"][i] is None else agg.fmt(p["depth_km"][i], 1) + " km") for i in idx],
            hoverinfo="text"))
    fig.update_layout(**_base_layout(
        H_MAP, hovermode="closest",
        xaxis={"range": [-183, 183], "visible": False, "fixedrange": True},
        yaxis={"range": [-60, 85], "visible": False, "fixedrange": True}))
    return fig


def _daily_figure(a):
    d = a["daily"]
    pos = d["position"]
    cur = d["events_current"]
    peak_value = max(v for v in cur if v is not None)
    peak = cur.index(peak_value)
    top = max(peak_value, max([v for v in d["events_previous"] if v is not None] + [0])) * 1.18 or 1
    n = a["meta"]["days_current"]
    step = 7 if n <= 35 else math.ceil(n / 6)
    ticks = list(range(0, n, step))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pos, y=d["events_previous"], mode="lines", line={"color": REFERENCE, "width": 2},
                             customdata=[_short_date(s) if s else "" for s in d["day_previous"]],
                             hovertemplate="%{customdata}: %{y}<extra>Referencia</extra>"))
    fig.add_trace(go.Scatter(x=pos, y=cur, mode="lines", line={"color": CURRENT, "width": 2.5},
                             customdata=[_short_date(s) if s else "" for s in d["day_current"]],
                             hovertemplate="%{customdata}: %{y}<extra>Periodo</extra>"))
    fig.update_layout(**_base_layout(
        H_DAY, margin={"l": 40, "r": 12, "t": 10, "b": 28}, hovermode="x unified",
        xaxis={"tickvals": [i + 1 for i in ticks], "ticktext": [_short_date(d["day_current"][i]) for i in ticks],
               "range": [0.5, len(pos) + 0.5], "showgrid": False, "zeroline": False, "fixedrange": True,
               "showline": True, "linecolor": "#c9ced6"},
        yaxis={"range": [0, top], "gridcolor": GRID, "zeroline": False, "fixedrange": True, "tickformat": ",d"},
        annotations=[{"x": pos[peak], "y": peak_value, "showarrow": False, "yshift": 12,
                      "text": f"<b>{_short_date(d['day_current'][peak])}: {agg.fmt(peak_value, 0)}</b>",
                      "xanchor": "right" if peak > len(pos) * 0.85 else "center",
                      "font": {"color": CURRENT, "size": 16}}]))
    return fig


def _bars_h(labels, cur, prev, ref):
    top = max(list(cur) + list(prev) + [1])
    fig = go.Figure()
    for name, values, color, size in (("Periodo", cur, CURRENT, 14), (ref, prev, REFERENCE, 14)):
        fig.add_trace(go.Bar(
            y=labels, x=values, orientation="h", marker={"color": color},
            text=[agg.fmt(v, 0) for v in values], textposition="outside", cliponaxis=False, constraintext="none",
            textfont={"size": size, "color": TEXT if color == CURRENT else MUTED},
            hovertemplate="%{y}: %{x}<extra>" + name + "</extra>"))
    fig.update_layout(**_base_layout(
        H_BARS, margin={"l": 10, "r": 40, "t": 6, "b": 6}, barmode="group", bargap=0.25, bargroupgap=0.04,
        xaxis={"visible": False, "range": [0, top * 1.18], "fixedrange": True},
        yaxis={"autorange": "reversed", "automargin": True, "fixedrange": True, "tickfont": {"size": 14}, "ticksuffix": "  "}))
    return fig


def _hist_figure(a):
    h = a["magnitude_hist"]
    bins = h["mag_bin"]
    top = max(h["events_current"] + h["events_previous"] + [1])
    step_x = bins + [bins[-1] + 0.5]
    step_y = h["events_previous"] + [h["events_previous"][-1]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=[b + 0.25 for b in bins], y=h["events_current"], width=[0.5] * len(bins), customdata=h["label"],
        marker={"color": CURRENT, "line": {"color": "#ffffff", "width": 1}},
        text=[agg.fmt(v, 0) for v in h["events_current"]], textposition="outside", cliponaxis=False,
        constraintext="none", textfont={"size": 16, "color": TEXT}, hovertemplate="M %{customdata}: %{y}<extra>Periodo</extra>"))
    fig.add_trace(go.Scatter(x=step_x, y=step_y, mode="lines", line={"color": REFERENCE, "width": 2, "shape": "hv"},
                             hoverinfo="skip"))
    fig.update_layout(**_base_layout(
        H_BARS - 20, margin={"l": 10, "r": 10, "t": 18, "b": 28},
        xaxis={"tickvals": bins, "ticktext": [agg.fmt(b, 0 if b % 1 == 0 else 1) for b in bins],
               "showgrid": False, "zeroline": False, "fixedrange": True, "tickfont": {"size": 16}},
        yaxis={"visible": False, "range": [0, top * 1.15], "fixedrange": True}))
    return fig


# --- page ----------------------------------------------------------------------------------------

def render(ctx):
    f = ctx.filters
    a = agg.aggregate(ctx.payload, f)
    period = next(p for p in ctx.payload["periods"] if p["id"] == f["period"])
    ref = _ref_label(period["label"])
    names = dict(ctx.payload["countries"])
    total = a["kpis"]["current"][0]
    meta = a["meta"]

    area_suffix = {"all": "", "sea": " en el mar"}.get(f["area"], " en " + names.get(f["area"], f["area"]))
    area_text = {"all": "todo el mundo", "sea": "en el mar (sin país)"}.get(f["area"], names.get(f["area"], f["area"]))
    title = f"Terremotos de magnitud {_mag_text(f['mag_lo'], f['mag_hi'])} · {period['label']}{area_suffix}"
    days = ""
    if meta["days_current"] != meta["days_previous"]:
        days = f" ({meta['days_current']} frente a {meta['days_previous']} días)"
    decl = (f"{_range_label(meta['start'], meta['end'])} (UTC) · {agg.fmt(total, 0)} eventos · comparados con "
            f"{_range_label(meta['ref_start'], meta['ref_end'])}{days} · {area_text} · magnitud "
            f"{_mag_text(f['mag_lo'], f['mag_hi'])} · sin profundidad: {agg.fmt(a['missing']['no_depth_current'], 0)}. "
            "El periodo reciente puede estar incompleto; no es una predicción ni una evaluación de riesgo.")
    layout.header(title, decl, legend=(period["label"], ref), goal=GOAL)

    # row 1: KPIs
    k, d = a["kpis"], a["daily"]
    defs = [
        ("events", "Terremotos", 0, "", CURRENT, "events", "por día"),
        ("strong", "Fuertes (M ≥ 6)", 0, "", ACCENT, "strong_cum", "acumulado"),
        ("max", "Magnitud máxima", 1, "", CURRENT, "max_mag", "máximo por día"),
        ("sea", "En el mar (sin país)", 1, " %", CURRENT, "sea_pct", "por día"),
    ]
    for col, (i, (key, label, dec, suffix, color, spark, tag)) in zip(st.columns(4), enumerate(defs)):
        with col:
            value = k["current"][i]
            layout.kpi_card(
                key, label, "ND" if value is None else agg.fmt(value, dec) + suffix,
                _change_text(a, i, dec, suffix, ref), d[spark + "_current"], d[spark + "_previous"], color, tag)

    # row 2: map and daily line
    left, right = st.columns([3, 2])
    with left:
        _title("Dónde: un punto por terremoto")
        if total:
            layout.show_figure(_map_figure(a, _outline()), "map")
        else:
            layout.empty_message()
        pct = k["current"][3]
        st.caption(f"En el mar (sin país): {agg.fmt(a['sea']['sea_current'], 0)} eventos, "
                   f"{agg.fmt(pct, 1)} % del total · naranja = M ≥ 6")
    with right:
        _title("Cuándo: terremotos por día")
        if total:
            layout.show_figure(_daily_figure(a), "daily")
        else:
            layout.empty_message()

    # row 3: countries, magnitude, depth
    c1, c2, c3 = st.columns(3)
    with c1:
        _title("Países con más terremotos")
        c = a["countries"]
        if total and c["country_label"]:
            layout.show_figure(_bars_h(c["country_label"], c["events_current"], c["events_previous"], ref),
                               "countries")
        else:
            layout.empty_message()
        st.caption(f"Además, {agg.fmt(a['sea']['sea_current'], 0)} en el mar "
                   f"({ref}: {agg.fmt(a['sea']['sea_previous'], 0)}).")
    with c2:
        _title("Magnitud (histograma)")
        if total and a["magnitude_hist"]["mag_bin"]:
            layout.show_figure(_hist_figure(a), "hist")
        else:
            layout.empty_message()
        st.caption(f"Línea gris: {ref}.")
    with c3:
        _title("Profundidad")
        dp = a["depth_bands"]
        if total:
            layout.show_figure(_bars_h(dp["depth_band"], dp["events_current"], dp["events_previous"], ref), "depth")
        else:
            layout.empty_message()
        st.caption("Superficiales (< 70 km): los que más se sienten. Sin profundidad: "
                   f"{agg.fmt(a['missing']['no_depth_current'], 0)}. Barras grises: {ref}.")
