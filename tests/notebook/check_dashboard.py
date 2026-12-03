"""Check the EXECUTED dashboard notebook (spec 017, research R9, contracts/dashboard-notebook.md).

Usage (from the repository root, with the stack in remote-db mode):

    docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
        exec -T jupyter python -I - < tests/notebook/check_dashboard.py

The script is self-contained (nbformat, nbclient, nbconvert, plotly's JSON output, stdlib) and
runs with cwd /notebooks. It executes 02-dashboard.ipynb in memory (never written back, timeout
300 s per cell), exports it with HTMLExporter(mathjax_url="", require_js_url="") and checks:

 (a) every Plotly figure in the outputs (text/html from fig.to_html, or
     application/vnd.plotly.v1+json) has only "bar" or "indicator" traces, and every indicator
     with a "gauge" has gauge.shape == "bullet";
 (b) per tag view-1/view-2/view-3 (cell metadata tags): at most 4 KPI and 3 charts.
     KPI = indicator trace whose domain.y starts in the top row of the figure (the highest
     y-start among all indicator domains and xy-axis domains). Chart = each distinct (xaxis,
     yaxis) pair used by a bar trace, plus each cluster of indicators below the KPI row whose
     x-domains overlap (indicators sharing a make_subplots cell, e.g. the three bullet graphs
     of view 2, are one chart);
 (c) no output (nor the exported HTML) contains DB_READER_PASSWORD or JUPYTER_TOKEN from the
     environment (never printed), a literal IPv4 address (versions such as 7.1.0 do not match;
     the embedded plotly.js bundle, any <script> over 1 MB, is skipped for this one test) or
     any word listed in env CHECK_FORBIDDEN_WORDS (comma separated, given at run time with
     docker compose exec -e, e.g. the name of the remote admin account, which must never be
     written in the repository); an error output also fails;
 (d) the exported HTML has no <script src="http...">;
 (e) SC-009, view-2 only: the alert colour is used only on metrics with meets = false.
     ASSUMPTIONS: the alert colour is any reddish colour (hex/rgb/named, red channel dominant
     and clearly above green and blue); neutral greys and muted tones do not count. A trace
     that uses it must declare its state in trace.meta: {"meets": true|false|null} (or a string
     containing "meets=false" / "meets=true" / "meets=null"); a title containing "sin datos"
     counts as null. An alert-coloured trace with meets != false, or with no declared state,
     fails. Views 1 and 3 must not use the alert colour at all (no state colour there).

Snapshot mode (spec 018, T018): with env CHECK_ORIGIN=snapshot the script runs in a clean
container WITHOUT the database variables (see tests/notebook/run_snapshot_mode.sh) and also checks
 (f) none of DB_HOST, DB_PORT, DB_READER_PASSWORD, POSTGRES_DB is set, and the executed notebook
     reports the snapshot origin (and never the database connection);
 (g) the numbers of the KPI indicators of each view equal the ones in expected.json of the
     snapshot (the database results at the reference time): the same values, in the same order.
     The archive is DASHBOARD_SNAPSHOT_BASE_URL (file://) + dashboard-snapshot.tar.gz.

Hidden option: the notebook path is argv[1] (python -I - <path>) or env CHECK_NOTEBOOK; default
02-dashboard.ipynb. Exit code 0 only if everything passes. Secret values are never printed.
"""

import json
import os
import re
import sys
import tarfile
import urllib.parse
import urllib.request

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter

ALLOWED_TRACES = {"bar", "indicator"}
MAX_KPI = 4
MAX_CHARTS = 3
VIEWS = ("view-1", "view-2", "view-3")
EPS = 1e-6
NAMED_ALERT = {"red", "crimson", "firebrick", "darkred", "orangered", "tomato", "indianred"}

DB_VARS = ("DB_HOST", "DB_PORT", "DB_READER_PASSWORD", "POSTGRES_DB")
RELATIVE_TOLERANCE = 1e-6

# View -> (query, column) of each KPI indicator, in figure order (trace order = left to right).
KPI_SOURCES = {
    "view-1": [
        ("phenomenon-summary", "events"), ("phenomenon-vs-2025", "recent_m4"),
        ("phenomenon-summary", "max_magnitude"), ("phenomenon-summary", "no_country_pct"),
    ],
    "view-2": [
        ("pipeline-freshness", "age_seconds"), ("pipeline-cycles", "pct"),
        ("pipeline-failures", "definitive_failures"), ("pipeline-new-quarantine", "rows"),
        ("pipeline-ingestion-delay", "median_minutes"), ("pipeline-request-duration", "p95_ms"),
        ("pipeline-retries", "mean_attempts"),
    ],
    "view-3": [
        ("source-depth-10km", "recent_pct"), ("source-missing-magnitude", "recent_pct"),
        ("source-revised", "recent_pct"), ("source-negative-depth", "recent_pct"),
    ],
}

failures = []


def fail(msg):
    failures.append(msg)


# ---------------------------------------------------------------- figure extraction


def figures_from_output(out):
    """Return a list of (data, layout) found in one notebook output."""
    figs = []
    if out.get("output_type") not in ("display_data", "execute_result"):
        return figs
    data = out.get("data", {})
    pj = data.get("application/vnd.plotly.v1+json")
    if isinstance(pj, dict):
        figs.append((pj.get("data", []), pj.get("layout", {})))
    html = data.get("text/html")
    if html:
        if isinstance(html, list):
            html = "".join(html)
        figs.extend(figures_from_html(html))
    return figs


def figures_from_html(html):
    """Parse the arguments of every Plotly.newPlot("id", data, layout, config) call."""
    dec = json.JSONDecoder()
    figs = []
    for m in re.finditer(r"Plotly\.newPlot\(\s*[\"']([^\"']+)[\"']\s*,\s*", html):
        pos = m.end()
        try:
            first, pos = dec.raw_decode(html, pos)
            if isinstance(first, dict) and "data" in first:  # single-object form
                figs.append((first.get("data", []), first.get("layout", {})))
                continue
            comma = re.compile(r"\s*,\s*").match(html, pos)
            layout = {}
            if comma:
                layout, pos = dec.raw_decode(html, comma.end())
            figs.append((first, layout if isinstance(layout, dict) else {}))
        except ValueError:
            continue  # e.g. the call text inside the plotly.js bundle
    return figs


# ---------------------------------------------------------------- structure


def axis_key(prefix, ref):
    """'x' -> 'xaxis', 'x2' -> 'xaxis2'."""
    ref = ref or prefix
    return prefix + "axis" + ref[1:]


def y_domain(layout, ref):
    return (layout.get(axis_key("y", ref)) or {}).get("domain", [0, 1])


def x_domain(layout, ref):
    return (layout.get(axis_key("x", ref)) or {}).get("domain", [0, 1])


def structure(data, layout):
    """Return (kpis, charts) for one figure."""
    indicators = []
    bar_pairs = set()
    tops = []
    for tr in data:
        if tr.get("type") == "indicator":
            dom = tr.get("domain") or {}
            y = dom.get("y", [0, 1])
            x = dom.get("x", [0, 1])
            indicators.append((y[0], tuple(x)))
            tops.append(y[0])
        elif tr.get("type") == "bar":
            pair = (tr.get("xaxis") or "x", tr.get("yaxis") or "y")
            bar_pairs.add(pair)
    for pair in bar_pairs:
        tops.append(y_domain(layout, pair[1])[0])
    top = max(tops) if tops else 0
    kpis = [i for i in indicators if i[0] >= top - EPS]
    below = [i for i in indicators if i[0] < top - EPS]
    # cluster the indicators below the KPI row by overlapping x-domains
    clusters = []
    for _, (x0, x1) in below:
        merged = [c for c in clusters if x0 < c[1] - EPS and x1 > c[0] + EPS]
        lo = min([x0] + [c[0] for c in merged])
        hi = max([x1] + [c[1] for c in merged])
        clusters = [c for c in clusters if c not in merged] + [(lo, hi)]
    return len(kpis), len(bar_pairs) + len(clusters)


# ---------------------------------------------------------------- colours (SC-009)


def parse_colour(value):
    v = value.strip().lower()
    if v in NAMED_ALERT:
        return (200, 30, 30)
    m = re.fullmatch(r"#([0-9a-f]{6})([0-9a-f]{2})?", v)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"#([0-9a-f]{3})", v)
    if m:
        return tuple(int(c * 2, 16) for c in m.group(1))
    m = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", v)
    if m:
        return tuple(int(g) for g in m.groups())
    return None


def is_alert(value):
    rgb = parse_colour(value) if isinstance(value, str) else None
    if rgb is None:
        return False
    r, g, b = rgb
    return r >= 150 and r >= 1.5 * g and r >= 1.5 * b


def uses_alert(node, key=""):
    if isinstance(node, dict):
        return any(uses_alert(v, k) for k, v in node.items() if k != "meta")
    if isinstance(node, list):
        return any(uses_alert(v, key) for v in node)
    return key.endswith("color") and is_alert(node)


def declared_meets(trace):
    """True/False/None, or 'undeclared' when the trace says nothing about its state."""
    meta = trace.get("meta")
    if isinstance(meta, dict) and "meets" in meta:
        return meta["meets"]
    if isinstance(meta, str):
        low = meta.lower().replace(" ", "")
        for token, val in (("meets=false", False), ("meets=true", True), ("meets=null", None)):
            if token in low:
                return val
    title = trace.get("title")
    text = title.get("text", "") if isinstance(title, dict) else (title or "")
    if "sin datos" in str(text).lower():
        return None
    return "undeclared"


# ---------------------------------------------------------------- text checks

IPV4 = re.compile(r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])")
SCRIPT = re.compile(r"<script[^>]*>.*?</script>", re.S)
EXTERNAL_SCRIPT = re.compile(r"<script[^>]*\ssrc\s*=\s*[\"']?\s*(?:https?:)?//", re.I)


def forbidden_words():
    """Words that must not appear in any output, from env CHECK_FORBIDDEN_WORDS (never printed)."""
    raw = os.environ.get("CHECK_FORBIDDEN_WORDS", "")
    return [w.strip().lower() for w in raw.split(",") if w.strip()]


def leaks(text, secrets, label):
    for name, val in secrets.items():
        if val and (val in text or json.dumps(val)[1:-1] in text):
            fail(f"{label}: contiene el valor de {name}")
    for word in forbidden_words():
        if word in text.lower():
            fail(f"{label}: contiene una palabra prohibida de CHECK_FORBIDDEN_WORDS")
    if IPV4.search(SCRIPT.sub(lambda m: "" if len(m.group(0)) > 1000000 else m.group(0), text)):
        fail(f"{label}: contiene una dirección IPv4 literal")


# ---------------------------------------------------------------- snapshot mode (f), (g)


def snapshot_expected():
    """expected.json of the snapshot archive named by DASHBOARD_SNAPSHOT_BASE_URL (file://)."""
    url = os.environ.get("DASHBOARD_SNAPSHOT_BASE_URL", "")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "file":
        fail("modo instantánea: DASHBOARD_SNAPSHOT_BASE_URL debe ser file:// para la comprobación")
        return None
    archive = os.path.join(urllib.request.url2pathname(parsed.path), "dashboard-snapshot.tar.gz")
    with tarfile.open(archive, "r:gz") as tar:
        return json.load(tar.extractfile("expected.json"))


def close_enough(want, got):
    if want is None or got is None:
        return want is None and got is None
    return abs(want - got) <= RELATIVE_TOLERANCE * max(1.0, abs(want), abs(got))


def indicator_values(nb):
    """view -> list of the value of every indicator trace, in cell and trace order."""
    values = {v: [] for v in VIEWS}
    for cell in nb.cells:
        if cell.cell_type != "code":
            continue
        view = next((v for v in VIEWS if v in set(cell.metadata.get("tags", []))), None)
        if view is None:
            continue
        for out in cell.get("outputs", []):
            for data, _layout in figures_from_output(out):
                values[view].extend(tr.get("value") for tr in data if tr.get("type") == "indicator")
    return values


def check_snapshot_mode(nb):
    present = [name for name in DB_VARS if os.environ.get(name)]
    if present:
        fail("modo instantánea: hay variables de la base en el entorno (" + ", ".join(present) + ")")
    origin_text = ""
    for cell in nb.cells[:4]:
        if cell.cell_type == "code":
            origin_text += "".join(
                out.get("text", "") for out in cell.get("outputs", []) if out.get("output_type") == "stream"
            )
    if "modo instantánea" not in origin_text:
        fail("modo instantánea: el cuaderno no declara el origen de la instantánea")
    if "Conexión establecida" in origin_text or "Rol:" in origin_text:
        fail("modo instantánea: el cuaderno informa de una conexión a la base")
    expected = snapshot_expected()
    if expected is None:
        return
    got = indicator_values(nb)
    for view, sources in KPI_SOURCES.items():
        want = [expected[query][0][column] for query, column in sources]
        if len(got[view]) != len(want) or not all(close_enough(w, g) for w, g in zip(want, got[view])):
            fail(f"{view}: los KPI no coinciden con expected.json (esperados {want}, obtenidos {got[view]})")
        else:
            print(f"{view}: {len(want)} KPI iguales a expected.json")


# ---------------------------------------------------------------- main


def main():
    path = (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None) \
        or os.environ.get("CHECK_NOTEBOOK") or "02-dashboard.ipynb"
    secrets = {k: os.environ.get(k, "") for k in ("DB_READER_PASSWORD", "JUPYTER_TOKEN")}

    nb = nbformat.read(path, as_version=4)
    kernel = (nb.metadata.get("kernelspec") or {}).get("name") or "python3"
    NotebookClient(
        nb, timeout=300, kernel_name=kernel,
        resources={"metadata": {"path": os.path.dirname(os.path.abspath(path))}},
    ).execute()

    per_view = {v: {"figs": 0, "kpi": 0, "charts": 0, "traces": {}} for v in VIEWS}
    all_outputs_text = []

    for idx, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        tags = set(cell.metadata.get("tags", []))
        view = next((v for v in VIEWS if v in tags), None)
        for out in cell.get("outputs", []):
            all_outputs_text.append(json.dumps(out, default=str))
            if out.get("output_type") == "error":
                fail(f"celda {idx}: salida de error ({out.get('ename')})")
            for data, layout in figures_from_output(out):
                label = f"celda {idx}" + (f" ({view})" if view else "")
                # (a) trace types and gauge shapes
                for tr in data:
                    t = tr.get("type", "scatter")
                    if t not in ALLOWED_TRACES:
                        fail(f"{label}: traza no permitida '{t}'")
                    if t == "indicator" and "gauge" in tr:
                        shape = (tr["gauge"] or {}).get("shape")
                        if shape != "bullet":
                            fail(f"{label}: indicador con gauge.shape = {shape!r}, debe ser 'bullet'")
                if view is None:
                    continue
                kpi, charts = structure(data, layout)
                pv = per_view[view]
                pv["figs"] += 1
                pv["kpi"] += kpi
                pv["charts"] += charts
                for tr in data:
                    t = tr.get("type", "scatter")
                    pv["traces"][t] = pv["traces"].get(t, 0) + 1
                    # (e) SC-009
                    if uses_alert(tr):
                        if view != "view-2":
                            fail(f"{label}: color de alerta fuera de la vista 2")
                        else:
                            state = declared_meets(tr)
                            if state is not False:
                                fail(f"{label}: color de alerta en una métrica con meets = "
                                     f"{'sin declarar' if state == 'undeclared' else state}")

    # (b) per-view limits
    for v in VIEWS:
        pv = per_view[v]
        if pv["figs"] == 0:
            fail(f"{v}: no hay ninguna figura en las celdas con esa etiqueta")
        if pv["kpi"] > MAX_KPI:
            fail(f"{v}: {pv['kpi']} KPI (máximo {MAX_KPI})")
        if pv["charts"] > MAX_CHARTS:
            fail(f"{v}: {pv['charts']} gráficos (máximo {MAX_CHARTS})")

    # (c) leaks in outputs, and in the exported HTML
    leaks("\n".join(all_outputs_text), secrets, "salidas")
    body, _ = HTMLExporter(mathjax_url="", require_js_url="").from_notebook_node(nb)
    leaks(body, secrets, "HTML exportado")
    # (d) external scripts
    if EXTERNAL_SCRIPT.search(body):
        fail('HTML exportado: carga un <script src="http...">')
    # (f), (g) snapshot mode
    if os.environ.get("CHECK_ORIGIN") == "snapshot":
        check_snapshot_mode(nb)

    # summary (no sensitive values)
    print(f"Cuaderno ejecutado: {os.path.basename(path)}; HTML exportado en memoria "
          f"({len(body) / 1e6:.1f} MB)")
    for v in VIEWS:
        pv = per_view[v]
        kinds = ", ".join(f"{k}={n}" for k, n in sorted(pv["traces"].items())) or "sin trazas"
        print(f"{v}: {pv['figs']} figura(s), {pv['kpi']} KPI (máx. {MAX_KPI}), "
              f"{pv['charts']} gráfico(s) (máx. {MAX_CHARTS}); trazas: {kinds}")
    if failures:
        print(f"FALLO: {len(failures)} comprobación(es) no superada(s)")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("OK: todas las comprobaciones superadas")
    return 0


sys.exit(main())
