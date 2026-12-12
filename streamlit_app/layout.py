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

NOT_APPLICABLE = "No aplica en esta página"
EMPTY_MESSAGE = "Sin eventos con estos filtros"
CHART_CONFIG = {"displayModeBar": False}
CSS_PATH = Path(__file__).with_name("style.css")


def inject_css():
    """Inject style.css once per run."""
    st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def header(title, declaration, legend=("periodo actual", "referencia"), goal=None):
    """Large title on the left, colour legend on the right, grey declaration line below and an
    optional small goal line."""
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
        f'<div class="obs-lines">{lines}</div>',
        unsafe_allow_html=True,
    )


def sparkline(series, reference=None, color=CURRENT, height=38):
    """A small axis-less line figure; the reference series (if any) is drawn in grey underneath."""
    fig = go.Figure()
    if reference:
        fig.add_scatter(y=list(reference), mode="lines", line={"color": REFERENCE, "width": 1.5}, hoverinfo="skip")
    fig.add_scatter(y=list(series), mode="lines", line={"color": color, "width": 2}, hoverinfo="skip")
    fig.update_layout(height=height, margin={"l": 0, "r": 0, "t": 0, "b": 0}, showlegend=False,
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
        if series:
            show_figure(sparkline(series, reference, color), f"spark-{key}")
            st.markdown(f'<div class="obs-spark-tag">{html.escape(spark_label)}</div>', unsafe_allow_html=True)


def empty_message():
    """The message that replaces a chart with no data."""
    st.markdown(f'<div class="obs-empty">{EMPTY_MESSAGE}</div>', unsafe_allow_html=True)


def show_figure(fig, key, height=None):
    """Show a plotly figure at container width, without the mode bar."""
    if height is not None:
        fig.update_layout(height=height)
    st.plotly_chart(fig, width="stretch", theme=None, config=CHART_CONFIG, key=key)
