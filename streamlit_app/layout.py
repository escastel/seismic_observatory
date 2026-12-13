"""Shared look of the three pages: palette, CSS, header, KPI card and chart helpers (spec 021)."""

import html
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

CURRENT = "#1f4e79"    # current period
REFERENCE = "#aeb4bc"  # reference (previous year / period)
ACCENT = "#d97a1c"     # M >= 6, findings, failures
TEXT = "#3a3f47"
MUTED = "#6b7280"

NOT_APPLICABLE = "Magnitud y país solo se aplican en «Fenómeno»; se conservan al volver."
MIN_SPARK_POINTS = 5   # fewer points than this draw no sparkline
SPARK_HEIGHT = 46
EMPTY_MESSAGE = "Sin eventos con estos filtros"
CHART_CONFIG = {"displayModeBar": False}
CSS_PATH = Path(__file__).with_name("style.css")


def inject_css():
    """Inject style.css once per run."""
    st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def header(title, declaration, legend=("periodo actual", "referencia"), goal=None, short=None):
    """Large title on the left, colour legend on the right. Declaration and goal lines show in full on
    wide screens; at <= 640 px they fold into an expander and only the short line (period, filters,
    incomplete-period notice) stays visible."""
    cur, ref = (html.escape(text) for text in legend)
    lines = ""
    if declaration:
        lines += f'<div class="obs-decl">{html.escape(declaration)}</div>'
    if goal:
        lines += f'<div class="obs-goal">{html.escape(goal)}</div>'
    st.markdown(
        f'<div class="obs-head"><h1 class="obs-title">{html.escape(title)}</h1>'
        f'<div class="obs-legend"><span style="color:{CURRENT}">■</span> {cur}'
        f'&nbsp;&nbsp;<span style="color:{REFERENCE}">■</span> {ref}</div></div>'
        f'<div class="obs-lines obs-lines-wide">{lines}</div>',
        unsafe_allow_html=True,
    )
    with st.container(key="obs-lines-narrow"):
        if short:
            st.markdown(f'<div class="obs-lines-short">{html.escape(short)}</div>', unsafe_allow_html=True)
        if lines:
            with st.expander("Qué muestra y cómo se calcula", expanded=False):
                st.markdown(f'<div class="obs-lines">{lines}</div>', unsafe_allow_html=True)


def drawable(series):
    """True if the series has at least MIN_SPARK_POINTS values that are neither None nor NaN."""
    if not series:
        return False
    good = [v for v in series if v is not None and v == v]
    return len(good) >= MIN_SPARK_POINTS


def sparkline(series, reference=None, color=CURRENT, height=SPARK_HEIGHT):
    """A small axis-less line figure; the reference series (if any) is drawn in grey underneath."""
    fig = go.Figure()
    if reference:
        fig.add_scatter(y=list(reference), mode="lines", line={"color": REFERENCE, "width": 1.5}, hoverinfo="skip")
    # A series with gaps (days without a value) gets small markers so isolated values are not lost.
    gaps = any(v is None or v != v for v in series)
    fig.add_scatter(y=list(series), mode="lines+markers" if gaps else "lines", line={"color": color, "width": 2},
                    marker={"size": 3, "color": color}, hoverinfo="skip")
    fig.update_layout(height=height, margin={"l": 0, "r": 0, "t": 6, "b": 4}, showlegend=False,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      xaxis={"visible": False}, yaxis={"visible": False})
    return fig


def kpi_card(key, label, value, change_text, series=None, reference=None, color=CURRENT, spark_label="por día"):
    """One KPI: label, large figure (in `color`), change line ("▲ 12 % · 340 en <referencia>" or "ND")
    and a sparkline with a small tag. `key` must be unique on the page."""
    with st.container(border=False, key=f"kpi-{key}"):
        st.markdown(
            f'<div class="obs-kpi-label">{html.escape(label)}</div>'
            f'<div class="obs-kpi-value" style="color:{color}">{html.escape(str(value))}</div>'
            f'<div class="obs-kpi-change">{html.escape(change_text)}</div>',
            unsafe_allow_html=True,
        )
        if drawable(series):
            ref = reference if drawable(reference) else None
            with st.container(key=f"spark-box-{key}"):
                show_figure(sparkline(series, ref, color), f"spark-{key}")
        else:
            st.markdown('<div class="obs-spark-empty"></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="obs-spark-tag">{html.escape(spark_label)}</div>', unsafe_allow_html=True)


def empty_message():
    """The message that replaces a chart with no data."""
    st.markdown(f'<div class="obs-empty">{EMPTY_MESSAGE}</div>', unsafe_allow_html=True)


def show_figure(fig, key, height=None, config=None):
    """Show a plotly figure at container width; `config` defaults to CHART_CONFIG (no mode bar)."""
    if height is not None:
        fig.update_layout(height=height)
    st.plotly_chart(fig, width="stretch", theme=None, config=config or CHART_CONFIG, key=key)
