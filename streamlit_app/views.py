"""Figures and texts of the three views of the panel (spec 018, T020).

Pure functions: they take DataFrames that come from the named queries and give plotly figures or
Spanish text. No Streamlit, no database and no calculation of any figure: they only give shape to
numbers the engine returned (FR-006). The design is the one of the former notebook 02-dashboard (spec 017,
retired in spec 020), split in one figure per block so that a later task can make each chart clickable.
"""

import textwrap

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from dashboard import params
from dashboard.figures import ALERT, GRAY, GRAY_LIGHT, INK, NO_COUNTRY_TONE, OK, bullet, es, kpi, style, utc

NOTICE_PHENOMENON = (
    "El periodo reciente puede estar incompleto: USGS añade y revisa eventos durante horas y el feed solo se "
    "ingiere con el equipo encendido. Son datos descriptivos: no son una predicción ni una evaluación de riesgo."
)
WINDOW_LABELS = {24: "24 horas", 168: "7 días", 720: "30 días"}
MIN_MAG_LABELS = {None: "Todas", 2.5: "≥ 2,5", 4.0: "≥ 4"}
NO_COUNTRY_LABEL = "Sin país asignado"
ALL_COUNTRIES_LABEL = "Todos"
NOTE_NO_BASELINE = "El histórico de 2025 solo contiene eventos de M ≥ 4"
NOTE_NOT_COMPARABLE = "La comparación es de periodos completos"


def to_frame(result):
    """A (columns, rows) result of the engine as a DataFrame."""
    columns, rows = result
    return pd.DataFrame(rows, columns=columns)


def _hour_label(value):
    return pd.Timestamp(value).tz_convert("UTC").strftime("%H:00")


def _day_label(value):
    return pd.Timestamp(value).tz_convert("UTC").strftime("%d-%m")


# --- texts -----------------------------------------------------------------------------------

def origin_notice(reference_time, age_days):
    """The fixed origin banner (text only; the app decides how to highlight it)."""
    days = "hoy" if age_days < 1 else f"hace {age_days} día" + ("" if age_days == 1 else "s")
    return f"Datos de una instantánea del {utc(reference_time)} ({days}); no son los de la base en vivo."


def active_filters(state, countries):
    """Spanish list of the filters that are on (window and minimum magnitude always count)."""
    parts = [f"ventana de {WINDOW_LABELS[state.window_hours]}"]
    if state.min_mag is not None:
        parts.append(f"magnitud {MIN_MAG_LABELS[state.min_mag]}")
    if state.country is not None:
        parts.append("país: " + country_label(state.country, countries))
    if state.sel is not None:
        kind, start, _end = state.sel
        parts.append(("hora " + _hour_label(start)) if kind == "hour" else ("día " + start.strftime("%Y-%m-%d")))
    if state.interval is not None:
        lo, hi = state.interval
        parts.append(f"magnitud entre {es(lo, 1)} y {es(hi, 1)}")
    return parts


def country_label(country, countries):
    """Display name of a country id: `countries` maps country_id -> name_es."""
    if country is None:
        return ALL_COUNTRIES_LABEL
    if country == params.NO_COUNTRY:
        return NO_COUNTRY_LABEL
    return countries.get(country, country)


def phenomenon_declaration(summary, vs2025, state, countries):
    """Declaration line of the phenomenon view: period, filters, unit, records without value."""
    return (
        "**Periodo:** " + utc(summary["period_start"]) + " a " + utc(summary["period_end"])
        + " (UTC, fin excluido).  \n"
        "**Filtros:** " + "; ".join(active_filters(state, countries)) + ", sin eventos sintéticos "
        "(referencia: " + vs2025["filters_display"] + ").  \n"
        "**Unidad:** eventos (el gráfico de magnitudes cuenta solo los eventos con magnitud).  \n"
        "**Sin valor:** " + es(summary["magnitude_null"]) + " sin magnitud y " + es(summary["depth_null"])
        + " sin profundidad; no se cuentan como 0."
    )


def comparison_note(vs2025, state):
    """The text of the comparison KPI (contract, table 'Comparación con 2025')."""
    display = vs2025["ratio_display"]
    if display == "no disponible":
        return NOTE_NOT_COMPARABLE
    if display == "ND":
        return NOTE_NO_BASELINE
    return f"{display} veces la media diaria de {vs2025['baseline_year']}"


def chips(state, countries):
    """Active list/click filters as (session key, label); each one can be removed on its own."""
    out = []
    if state.country is not None:
        out.append(("country", "País: " + country_label(state.country, countries)))
    if state.sel is not None:
        kind, start, _end = state.sel
        out.append(("sel", ("Hora " + _hour_label(start)) if kind == "hour" else ("Día " + start.strftime("%Y-%m-%d"))))
    if state.interval is not None:
        out.append(("interval", f"Magnitud {es(state.interval[0], 1)} a {es(state.interval[1], 1)}"))
    return out


def coverage_marks(window, coverage, min_mag, hourly):
    """(hatched bar positions, days without coverage, days of the window) from phenomenon-coverage.

    The column follows the minimum magnitude: m4_covered for M >= 4, all_covered below.
    """
    column = "m4_covered" if (min_mag is not None and min_mag >= 4) else "all_covered"
    status = {str(day): bool(ok) for day, ok in zip(coverage["day"], coverage[column])}
    first = window["window_start" if hourly else "day_start"]
    days = [pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%d") for t in first]
    bad = {d for d in days if d in status and not status[d]}
    return [i for i, d in enumerate(days) if d in bad], len(bad), len(set(days))


def coverage_note(missing, total, min_mag):
    """The note under the declaration line; None when every day is covered."""
    if not missing:
        return None
    what = "magnitudes M ≥ 4" if (min_mag is not None and min_mag >= 4) else "todas las magnitudes"
    return (f"{missing} de {total} días de la ventana sin cobertura completa de {what}: "
            "sus recuentos subestiman lo ocurrido. No es una caída de actividad.")


def _no_fade(fig):
    """Clicking must not dim the bars on its own: the highlight is drawn from the state."""
    fig.update_traces(selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1)))


# --- phenomenon view ---------------------------------------------------------------------------

def _wrap(text, width=30):
    """Break a note into lines that fit a KPI cell (plotly titles do not wrap)."""
    return "<br>".join(textwrap.wrap(text, width))


def _kpi_figure(height=170):
    fig = make_subplots(rows=1, cols=4, specs=[[{"type": "indicator"}] * 4])
    return fig, height


def phenomenon_kpis(summary, vs2025, state):
    """The four KPI of the phenomenon view (one row)."""
    fig, height = _kpi_figure(300)
    days = state.window_hours // 24
    daily_mean = vs2025["daily_mean"]
    reference = None if daily_mean is None else daily_mean * days  # the bar is the window, so is the mark
    kpi(fig, 1, 1, "Eventos del periodo", summary["events"], note="eventos reales")
    note = _wrap(comparison_note(vs2025, state))
    if daily_mean is not None:
        mark = f"{es(daily_mean, 2)} al día" if days == 1 else f"{es(reference, 1)} en {days} días"
        note = f"marca: {vs2025['baseline_year']}, {mark}<br>{note}"
    bullet(fig, 1, 2, "Eventos de magnitud ≥ 4", vs2025["recent_m4"], reference, decimals=0, note=note)
    kpi(fig, 1, 3, "Magnitud máxima", summary["max_magnitude"], decimals=1, note=summary["max_magnitude_display"])
    kpi(fig, 1, 4, NO_COUNTRY_LABEL, summary["no_country_pct"], suffix=" %", decimals=1,
        note=f"{es(summary['no_country'])} eventos")
    style(fig, height)
    fig.update_layout(margin=dict(l=30, r=30, t=105, b=45))  # room above the bullet for title and note
    return fig


def window_chart(window, state, uncovered=()):
    """Events per hour (24 h window) or per day (7 and 30 days).

    uncovered: row positions drawn hatched (days without full coverage, prepared for the coverage mark).
    The clicked window is identified by customdata (kind, start, end); with a selection the chosen
    bar stays and the others fade.
    """
    hourly = state.window_hours == 24
    start_col, end_col = ("window_start", "window_end") if hourly else ("day_start", "day_end")
    labels = [(_hour_label if hourly else _day_label)(t) for t in window[start_col]]
    kind = "hour" if hourly else "day"
    selected = None if state.sel is None else pd.Timestamp(state.sel[1])
    colors = [
        GRAY if selected is None or pd.Timestamp(t) == selected else GRAY_LIGHT for t in window[start_col]
    ]
    uncovered = set(uncovered)
    marker = dict(color=colors)
    if uncovered:
        marker["pattern"] = dict(shape=["/" if i in uncovered else "" for i in range(len(labels))], fgcolor="#ffffff")
    fig = go.Figure(go.Bar(
        x=labels, y=window["events"], marker=marker, text=window["events"], textposition="outside",
        cliponaxis=False, customdata=[[kind, s, e] for s, e in zip(window[start_col], window[end_col])],
        hovertemplate="%{x}: %{y} eventos<extra></extra>",
    ))
    fig.update_yaxes(rangemode="tozero", visible=False)
    fig.update_xaxes(type="category", tickfont=dict(size=10))
    title = "Eventos por ventana horaria (UTC)" if hourly else "Eventos por día (UTC)"
    style(fig, 300)
    fig.update_layout(title=dict(text=title, font=dict(size=13)))
    _no_fade(fig)
    return fig


def country_chart(by_country, state, country_ids):
    """Events per country, ordered by value; "Sin país asignado" in its own tone.

    country_ids maps the displayed name to the id that a click selects (the query returns names).
    """
    countries = by_country.sort_values("sort_order")
    ids = []
    for name, is_none, is_other in zip(countries["country"], countries["is_no_country"], countries["is_other"]):
        ids.append(params.OTHER_COUNTRIES if is_other else params.NO_COUNTRY if is_none else country_ids.get(name))
    colors = []
    for cid, is_none in zip(ids, countries["is_no_country"]):
        tone = NO_COUNTRY_TONE if is_none else GRAY
        colors.append(tone if state.country is None or cid == state.country else GRAY_LIGHT)
    fig = go.Figure(go.Bar(
        x=countries["events"], y=countries["country"], orientation="h", marker_color=colors,
        text=countries["events"], textposition="outside", cliponaxis=False, customdata=ids,
        hovertemplate="%{y}: %{x} eventos<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(rangemode="tozero", visible=False)
    style(fig, 420)
    fig.update_layout(title=dict(text="Eventos por país", font=dict(size=13)))
    _no_fade(fig)
    return fig


def magnitude_chart(bins, summary, state):
    """Magnitude distribution in intervals of 0.5, with the events without magnitude annotated."""
    selected = state.interval
    colors = [
        GRAY if selected is None or abs(lo - selected[0]) < 1e-9 else GRAY_LIGHT for lo in bins["bin_from"]
    ]
    fig = go.Figure(go.Bar(
        x=bins["bin_display"], y=bins["events"], marker_color=colors, text=bins["events"],
        textposition="outside", cliponaxis=False,
        customdata=[[lo, hi] for lo, hi in zip(bins["bin_from"], bins["bin_to"])],
        hovertemplate="M %{x}: %{y} eventos<extra></extra>",
    ))
    fig.update_yaxes(rangemode="tozero", visible=False)
    fig.update_xaxes(type="category", tickfont=dict(size=10))
    fig.add_annotation(
        text=f"Sin magnitud: {es(summary['magnitude_null'])}", xref="x domain", yref="y domain",
        x=1, y=1, xanchor="right", yanchor="top", showarrow=False, font=dict(size=12, color=INK),
    )
    style(fig, 420)
    fig.update_layout(title=dict(text="Distribución de magnitudes", font=dict(size=13)))
    _no_fade(fig)
    return fig


# --- pipeline view -----------------------------------------------------------------------------

def status(meets):
    """meets -> (text, colour): alert only for False, muted for True, gray 'sin datos' for NULL."""
    if meets is None:
        return "sin datos", GRAY
    return ("cumple", OK) if meets else ("NO CUMPLE", ALERT)


def pipeline_metrics(rows):
    """rows: dict of the one-row results. Returns the (label, row) pairs in display order."""
    return {
        "Frescura": rows["freshness"], "Ciclos": rows["cycles"], "Fallos definitivos": rows["failures"],
        "Cuarentena nueva": rows["quarantine"], "Mediana del retardo": rows["delay"],
        "p95 de la duración": rows["duration"], "Reintentos medios": rows["retries"],
    }


def pipeline_declaration(rows, reference_time):
    metrics = pipeline_metrics(rows)
    no_value = [name for name, m in metrics.items() if m["meets"] is None]
    sources = "".join(f"- **{name}:** {m['target_source']}.  \n" for name, m in metrics.items())
    cycles = rows["cycles"]
    text = (
        f"**Estado de la tubería el {utc(reference_time)}, no ahora.** Los filtros del fenómeno no afectan a esta vista.  \n"
        "**Periodo:** " + utc(cycles["window_start"]) + " a " + utc(cycles["window_end"])
        + " (UTC; el fin se excluye).  \n"
        "**Filtros:** consultas del feed en vivo; la cuarentena cuenta solo filas reales (sin sintéticos).  \n"
        "**Unidad:** segundos (frescura), % de las consultas esperadas (ciclos), consultas (fallos), filas "
        "(cuarentena), minutos (retardo), milisegundos (duración), intentos por consulta (reintentos).  \n"
        "**Sin valor:** " + (", ".join(no_value) if no_value else "ninguna métrica")
        + " (sin datos en la ventana: se muestra «sin datos», nunca «cumple»).  \n"
        "**Público:** operación.  \n\n**Origen de cada objetivo:**  \n" + sources
    )
    if cycles["meets"] is False:
        text += (
            "\nLos ciclos no cumplen: el productor no hizo todas las consultas esperadas en la ventana. Si el "
            "equipo estuvo apagado o el productor arrancó hace menos de 24 h, esas horas no tienen ingesta."
        )
    return text


def pipeline_kpis(rows):
    freshness, cycles, failures, quarantine = rows["freshness"], rows["cycles"], rows["failures"], rows["quarantine"]
    fig, height = _kpi_figure(190)
    text, colour = status(freshness["meets"])
    kpi(fig, 1, 1, "Frescura", freshness["age_seconds"], suffix=" s", color=colour, empty="sin datos",
        meets=freshness["meets"], note=f"{text} · objetivo < {es(freshness['target_seconds'])} s")
    text, colour = status(cycles["meets"])
    kpi(fig, 1, 2, "Ciclos (% de los esperados)", cycles["pct"], suffix=" %", decimals=1, color=colour,
        empty="sin datos", meets=cycles["meets"],
        note=f"{text} · objetivo ≥ {es(cycles['target_pct'])} % · {es(cycles['registered'])} de {es(cycles['expected'])}")
    text, colour = status(failures["meets"])
    kpi(fig, 1, 3, "Fallos definitivos", failures["definitive_failures"], color=colour, empty="sin datos",
        meets=failures["meets"], note=f"{text} · objetivo {es(failures['target'])} · {failures['by_outcome_display']}")
    text, colour = status(quarantine["meets"])
    kpi(fig, 1, 4, "Cuarentena nueva", quarantine["rows"], color=colour, empty="sin datos",
        meets=quarantine["meets"], note=f"{text} · objetivo {es(quarantine['target'])} filas")
    style(fig, height)
    fig.update_layout(margin=dict(l=30, r=30, t=50, b=10))
    return fig


def pipeline_cycles_chart(cycles_hourly):
    """Queries registered per hour; the black mark of each bar is the expected number."""
    labels = [
        _hour_label(t) + (" (parcial)" if partial else "")
        for t, partial in zip(cycles_hourly["window_start"], cycles_hourly["is_partial"])
    ]
    fig = go.Figure(go.Bar(
        x=labels, y=cycles_hourly["registered"], name="Registradas",
        marker=dict(color=GRAY, pattern=dict(shape=["/" if p else "" for p in cycles_hourly["is_partial"]],
                                             fgcolor="#ffffff")),
        text=cycles_hourly["registered"], textposition="outside", cliponaxis=False,
        customdata=cycles_hourly["expected"],
        hovertemplate="%{x}: %{y} registradas (esperadas: %{customdata:.0f})<extra></extra>",
    ))
    for i, expected in enumerate(cycles_hourly["expected"]):
        fig.add_shape(type="line", x0=i - 0.45, x1=i + 0.45, y0=expected, y1=expected, line=dict(color=INK, width=2))
    fig.update_yaxes(range=[0, float(cycles_hourly["expected"].max()) * 1.15], visible=False)
    fig.update_xaxes(type="category", tickangle=-60, tickfont=dict(size=10))
    style(fig, 520)
    fig.update_layout(title=dict(text="Consultas registradas por hora (UTC); la marca negra es lo esperado",
                                 font=dict(size=13)))
    return fig


def pipeline_bullets(rows):
    """Three bullet graphs, each with its target as the mark."""
    delay, duration, retries = rows["delay"], rows["duration"], rows["retries"]
    fig = make_subplots(rows=3, cols=1, specs=[[{"type": "indicator"}]] * 3, vertical_spacing=0.2)
    text, colour = status(delay["meets"])
    bullet(fig, 1, 1, "Mediana del retardo", delay["median_minutes"], delay["target_minutes"], suffix=" min",
           decimals=2, color=colour, meets=delay["meets"],
           note=f"{text} · objetivo < {es(delay['target_minutes'])} min · {es(delay['events'])} eventos")
    text, colour = status(duration["meets"])
    bullet(fig, 2, 1, "p95 de la duración", duration["p95_ms"], duration["target_ms"], suffix=" ms", decimals=0,
           color=colour, meets=duration["meets"],
           note=f"{text} · objetivo < {es(duration['target_ms'])} ms · {es(duration['requests'])} consultas")
    text, colour = status(retries["meets"])
    bullet(fig, 3, 1, "Reintentos medios", retries["mean_attempts"], retries["target"], suffix="",
           color=colour, meets=retries["meets"],
           note=f"{text} · objetivo ≤ {es(retries['target'], 1)} intentos · {es(retries['cycles'])} consultas")
    style(fig, 520)
    fig.update_layout(margin=dict(l=40, r=40, t=30, b=30))
    return fig


# --- source view -------------------------------------------------------------------------------

def _pp(value):
    return "ND" if value is None else ("+" if value >= 0 else "−") + es(abs(value), 2) + " pp"


def _baseline_note(row, label="línea base"):
    base = "ND" if row["baseline_pct"] is None else es(row["baseline_pct"], 2) + " %"
    return f"{label}: {base} · diferencia {_pp(row['diff_pp'])}"


def source_declaration(rows, reference_time):
    depth10, missing_mag = rows["depth10"], rows["missing_mag"]
    return (
        f"**Línea base del origen, evaluada el {utc(reference_time)}.** Los filtros del fenómeno no afectan a esta vista.  \n"
        "**Periodo reciente:** " + utc(depth10["recent_start"]) + " a " + utc(depth10["recent_end"])
        + " (UTC, fin excluido: los 7 días completos anteriores al día en curso). La línea base de la profundidad es "
        + str(depth10["baseline_year"]) + "; la de las demás métricas es el feed anterior a ese periodo.  \n"
        "**Filtros:**  \n"
        "- Profundidad = 10 km: " + depth10["filters_display"] + ".  \n"
        "- Sin magnitud: " + missing_mag["filters_display"] + ".  \n"
        "- Revisados, profundidad negativa y tipos de magnitud: solo el feed, sin sintéticos.\n\n"
        "**Unidad:** % de eventos; la diferencia, en puntos porcentuales (pp).  \n"
        "**Sin valor:** " + es(depth10["depth_null"]) + " eventos de magnitud ≥ 4 sin profundidad quedan fuera del "
        "denominador de «profundidad = 10 km».  \n"
        "**Público:** calidad del dato.  \n\n"
        "*Muestra pequeña:* con pocos eventos en 7 días un porcentaje se mueve mucho. *Cobertura parcial:* el feed "
        "en vivo solo cubre desde que arrancó el productor; la línea base de las métricas del feed puede ser corta.  \n"
        "*Profundidad de 10 km:* es el valor por defecto de USGS cuando no calcula la profundidad, no una medición; "
        "por eso se vigila su proporción y se compara con el mismo filtro (magnitud ≥ 4) en 2025."
    )


def source_kpis(rows):
    depth10, missing_mag, revised, negative = rows["depth10"], rows["missing_mag"], rows["revised"], rows["negative"]
    fig, height = _kpi_figure(190)
    kpi(fig, 1, 1, "Profundidad = 10 km (M ≥ 4)", depth10["recent_pct"], suffix=" %", decimals=1,
        note=_baseline_note(depth10, "línea base 2025"))
    kpi(fig, 1, 2, "Sin magnitud (feed)", missing_mag["recent_pct"], suffix=" %", decimals=1,
        note=_baseline_note(missing_mag))
    kpi(fig, 1, 3, "Revisados (feed)", revised["recent_pct"], suffix=" %", decimals=1, note=_baseline_note(revised))
    kpi(fig, 1, 4, "Profundidad negativa (feed)", negative["recent_pct"], suffix=" %", decimals=1,
        note=_baseline_note(negative))
    style(fig, height)
    fig.update_layout(margin=dict(l=30, r=30, t=50, b=10))
    return fig


def source_types_chart(mag_types):
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=mag_types["mag_type"], y=mag_types["recent_pct"], name="Últimos 7 días", marker_color=GRAY,
        text=mag_types["recent_pct"], texttemplate="%{text:.1f} %", textposition="outside", cliponaxis=False,
        hovertemplate="%{x}: %{y} %<extra>Últimos 7 días</extra>",
    ))
    fig.add_trace(go.Bar(
        x=mag_types["mag_type"], y=mag_types["baseline_pct"], name="Línea base", marker_color=GRAY_LIGHT,
        text=mag_types["baseline_pct"], texttemplate="%{text:.1f} %", textposition="outside", cliponaxis=False,
        hovertemplate="%{x}: %{y} %<extra>Línea base</extra>",
    ))
    fig.update_yaxes(rangemode="tozero", visible=False)
    fig.update_xaxes(type="category")
    style(fig, 420)
    fig.update_layout(showlegend=True, barmode="group", legend=dict(orientation="h", y=-0.15, x=0),
                      title=dict(text="Tipos de magnitud: reciente frente a línea base", font=dict(size=13)))
    return fig


def source_depth_chart(by_band):
    fig = go.Figure(go.Bar(
        x=by_band["band"], y=by_band["pct_10km"], marker_color=GRAY, showlegend=False,
        text=by_band["pct_10km"], texttemplate="%{text:.1f} %", textposition="outside", cliponaxis=False,
        hovertemplate="%{x}: %{y} % a 10 km<extra></extra>",
    ))
    fig.update_yaxes(range=[0, 100], visible=False)
    fig.update_xaxes(type="category")
    style(fig, 420)
    fig.update_layout(title=dict(text="Profundidad = 10 km por banda de magnitud (histórico)", font=dict(size=13)))
    return fig
