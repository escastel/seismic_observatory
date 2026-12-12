"""Visual template and figure helpers shared by the notebook and the panel (spec 018, T016).

Moved unchanged from the template cell of the former notebook 02-dashboard (spec 017, retired in
spec 020). They only give
shape to numbers that come from the named queries: no figure is calculated here.
"""

import pandas as pd
import plotly.graph_objects as go

# One neutral gray for data; a single alert colour (view 2, "does not meet"); a muted tone for
# "meets"; and one own tone for "Sin país asignado" (same entity, same colour everywhere).
INK = '#1f2937'
GRAY = '#7b828c'
GRAY_LIGHT = '#c3c8cf'
ALERT = '#c8321f'
OK = '#4b6b5f'
NO_COUNTRY_TONE = '#2a6f97'

_first_figure = [True]


def show(fig):
    """Show a figure as static HTML: plotly.js is embedded once, never fetched from a CDN."""
    from IPython.display import HTML, display  # lazy: the panel does not need IPython

    html = fig.to_html(
        full_html=False,
        include_plotlyjs=True if _first_figure[0] else False,
        include_mathjax=False,
    )
    _first_figure[0] = False
    display(HTML(html))


def style(fig, height):
    """Common visual template: white, no grid, thin marks, Spanish number separators."""
    fig.update_layout(
        height=height,
        paper_bgcolor='#ffffff',
        plot_bgcolor='#ffffff',
        font=dict(family='Arial, sans-serif', size=12, color=INK),
        margin=dict(l=60, r=30, t=60, b=50),
        separators=',.',
        showlegend=False,
        bargap=0.25,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=GRAY_LIGHT)
    fig.update_yaxes(showgrid=False, zeroline=False, linecolor=GRAY_LIGHT)
    fig.update_annotations(font=dict(size=13, color=INK))
    return fig


def es(value, decimals=0):
    """Spanish number format: 1.234,5 (display only)."""
    text = f'{value:,.{decimals}f}'
    return text.replace(',', '\x00').replace('.', ',').replace('\x00', '.')


def utc(ts):
    """Timestamp as UTC text."""
    ts = pd.Timestamp(ts)
    ts = ts.tz_localize('UTC') if ts.tzinfo is None else ts.tz_convert('UTC')
    return ts.strftime('%Y-%m-%d %H:%M UTC')


def kpi(fig, row, col, label, value, *, note='', suffix='', decimals=0, color=INK, empty='ND', meets=None):
    """Number indicator; the note goes under the label. NULL value: the label says it."""
    title = f"{label}<br><span style='font-size:11px;color:{GRAY}'>{note if value is not None else empty}</span>"
    fig.add_trace(go.Indicator(
        mode='number',
        value=value,
        number=dict(suffix=suffix, valueformat=f',.{decimals}f', font=dict(size=34, color=color)),
        title=dict(text=title, font=dict(size=13)),
        meta=dict(meets=meets),
    ), row=row, col=col)


def bullet(fig, row, col, label, value, reference, *, note='', suffix='', decimals=2, color=GRAY, meets=None):
    """Bullet graph: bar = value, black mark = reference (target or baseline), axis from 0.

    The label goes in an annotation centred above the bar: the title of a bullet indicator is drawn
    to the left of the bar and overlaps whatever is next to its cell.
    """
    top = max(v for v in (value, reference) if v is not None) if (value is not None or reference is not None) else 1
    fig.add_trace(go.Indicator(
        mode='number+gauge',
        value=value,
        number=dict(suffix=suffix, valueformat=f',.{decimals}f', font=dict(size=20, color=INK)),
        gauge=dict(
            shape='bullet',
            axis=dict(range=[0, (top or 1) * 1.3], tickfont=dict(size=10)),
            bar=dict(color=color, thickness=0.6),
            bgcolor='#eceef1',
            borderwidth=0,
            threshold=dict(line=dict(color=INK, width=3), thickness=0.8, value=reference),
        ),
        meta=dict(meets=meets),
    ), row=row, col=col)
    x0, x1 = fig.data[-1].domain.x
    fig.add_annotation(
        text=f"{label}<br><span style='font-size:11px;color:{GRAY}'>{note}</span>",
        xref='paper', yref='paper', x=(x0 + x1) / 2, y=fig.data[-1].domain.y[1],
        xanchor='center', yanchor='bottom', showarrow=False, align='center',
        font=dict(size=12, color=INK),
    )
