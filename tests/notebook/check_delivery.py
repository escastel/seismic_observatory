"""Check the EXECUTED delivery notebook (spec 020, contracts/delivery-notebook.md, checker points 1-9).

Usage (from the repository root, inside the `jupyter` service):

    docker compose --profile notebook exec -T jupyter python -I - < tests/notebook/check_delivery.py

The script is self-contained (nbformat, nbclient, nbconvert, stdlib) and runs with the notebook's
folder as cwd. Hidden option: the notebook path is argv[1] or env CHECK_NOTEBOOK (default
dashboard.ipynb). It executes the notebook IN MEMORY (never written back, 600 s per cell) with
DELIVERY_EXPORT_DIR pointing to a temporary folder, so the standalone dashboard HTML is produced too.

Points: 1 the versioned file has no outputs or, if it is the published executed copy (constitution 2.5.0),
its saved outputs leak nothing; 2 execution without errors; 3 tags in order; 4 no secrets,
literal IPv4 (the plotly.js bundle is skipped) or CHECK_FORBIDDEN_WORDS in outputs, nbconvert HTML and
standalone HTML; 5 no external <script src>/<link href>; 6 valid payload and 5-7 charts; 7 rows =
delivery-count and pandas (last complete month) = delivery-default-summary; 8 JS/pandas equivalence in 8 filter combinations
(needs node; env CHECK_REQUIRE_NODE=1 makes its absence a failure); 9 with CHECK_ORIGIN=snapshot no
database variable and the notebook declares the snapshot origin.

Point 6 note (principle IX, behaviour and not source text): the drawn charts are counted from the
aggregate tables that feed them (map_points, daily, countries, magnitude_hist, depth_bands), each
required to be present. Pie/3D traces and bars from zero are verified on the rendered page by the
browser run (T026), not here. Secret values are never printed. Exit code 0 only if everything passes.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter

REQUIRED_TAGS = ["intro", "phase-0", "setup", "phase-1", "extract", "phase-2", "profile", "clean",
                 "aggregate", "phase-3", "dashboard", "conclusions"]
CHART_TABLES = ["map_points", "daily", "countries", "magnitude_hist", "depth_bands"]
DB_VARS = ("DB_HOST", "DB_PORT", "DB_READER_PASSWORD", "POSTGRES_DB")
ALLOWED_HOSTS = ("postgres", "db-tunnel")
CELL_TIMEOUT = 600
FLOAT_TOL = 1e-9

failures = []
notes = []


def fail(msg):
    failures.append(msg)


# ---------------------------------------------------------------- text checks (from the spec 018 checker)

IPV4 = re.compile(r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])")
SCRIPT = re.compile(r"<script[^>]*>.*?</script>", re.S)
EXTERNAL_SCRIPT = re.compile(r"<script[^>]*\ssrc\s*=\s*[\"']?\s*(?:https?:)?//", re.I)
EXTERNAL_LINK = re.compile(r"<link[^>]*\shref\s*=\s*[\"']?\s*(?:https?:)?//", re.I)


def forbidden_words():
    raw = os.environ.get("CHECK_FORBIDDEN_WORDS", "")
    return [w.strip().lower() for w in raw.split(",") if w.strip()]


def secret_values():
    """Values that must never appear anywhere (never printed)."""
    secrets = {k: os.environ.get(k, "") for k in ("DB_READER_PASSWORD", "JUPYTER_TOKEN")}
    host = os.environ.get("DB_HOST", "")
    if host and host not in ALLOWED_HOSTS:
        secrets["DB_HOST"] = host
    return secrets


def leaks(text, label):
    for name, val in secret_values().items():
        if val and (val in text or json.dumps(val)[1:-1] in text):
            fail(f"{label}: contiene el valor de {name}")
    low = text.lower()
    for word in forbidden_words():
        if word in low:
            fail(f"{label}: contiene una palabra prohibida de CHECK_FORBIDDEN_WORDS")
    if IPV4.search(SCRIPT.sub(lambda m: "" if len(m.group(0)) > 1000000 else m.group(0), text)):
        fail(f"{label}: contiene una dirección IPv4 literal")


def external_resources(text, label):
    if EXTERNAL_SCRIPT.search(text):
        fail(f'{label}: carga un <script src="http...">')
    if EXTERNAL_LINK.search(text):
        fail(f'{label}: carga un <link href="http...">')


# ---------------------------------------------------------------- equivalence cell (point 8)

DUMP_CELL = r'''
import json as _json
import math as _math

def _plain(v):
    if v is None:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and _math.isnan(v):
        return None
    if not isinstance(v, (int, float, str, bool)):
        return str(v)
    return v

def _rows(df, columns):
    return [{c: _plain(r[c]) for c in columns} for _, r in df.iterrows()]

def _plain_agg(t):
    kp = t["kpis"].set_index("kpi")
    return {
        "kpis": {k: {"current": _plain(kp.loc[k, "current"]), "previous": _plain(kp.loc[k, "previous"])} for k in kp.index},
        "daily": _rows(t["daily"], ["position", "events_current", "events_previous", "max_mag_current", "max_mag_previous",
                                    "strong_cum_current", "strong_cum_previous", "sea_pct_current", "sea_pct_previous"]),
        "countries": _rows(t["countries"], ["country_id", "events_current", "events_previous"]),
        "sea": {"current": _plain(t["sea"].iloc[0]["sea_current"]), "previous": _plain(t["sea"].iloc[0]["sea_previous"])},
        "magnitude_hist": _rows(t["magnitude_hist"], ["bin", "events_current", "events_previous"]),
        "depth_bands": _rows(t["depth_bands"], ["depth_band", "events_current", "events_previous"]),
        "missing": {k: _plain(t["missing"].iloc[0][k]) for k in ("no_depth_current", "no_depth_previous")},
        "map_points_count": len(t["map_points"]),
    }

_ids = list(PERIODS)
_months = [i for i in _ids if len(i) == 7 and i[4] == "-" and i[5:].isdigit()]
_other = next((m for m in reversed(_months) if m != DEFAULT["period"]), DEFAULT["period"])
_ytd = next((i for i in _ids if i.endswith("-ytd")), None)
_land = events[events["in_scope"] & ~events["is_sea"]]
_country = _land["country_id"].value_counts().index[0] if len(_land) else payload["countries"][0][0]
_base = dict(DEFAULT)
_combos = [dict(_base)]
_combos.append(dict(_base, period=_other))
if "2025" in PERIODS:
    _combos.append(dict(_base, period="2025"))
if _ytd:
    _combos.append(dict(_base, period=_ytd))
_combos.append(dict(_base, mag_lo=6.0, mag_hi=9.0))
_combos.append(dict(_base, area=_country, period="2025" if "2025" in PERIODS else _base["period"]))
_combos.append(dict(_base, area="sea"))
_empty = dict(_base, mag_lo=8.5, mag_hi=9.0, area="sea")
_combos.append(_empty)

_pandas = [_plain_agg(aggregate(events, f)) for f in _combos]
_summary = {k: _plain(v) for k, v in default_summary.items()}
_dump = {
    "payload": payload, "filters": _combos, "pandas": _pandas,
    "meta": {"raw_rows": int(len(events_raw)), "sql_events": int(sql_count["events"]),
             "default_summary": _summary, "empty_events": _pandas[-1]["kpis"]["events"]["current"],
             # delivery-default-summary covers the last complete month; since spec 022 DEFAULT is last-30d.
             "contrast_period": _months[-1] if _months else DEFAULT["period"]},
}
with open(__DUMP_PATH__, "w", encoding="utf-8", newline="\n") as _fh:
    _json.dump(_dump, _fh)
'''


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= FLOAT_TOL * max(1.0, abs(a), abs(b))


def diff(path, want, got, out):
    """Collect differences between pandas (want) and JS (got); lists are compared position by position."""
    if isinstance(want, dict):
        if not isinstance(got, dict) or set(want) != set(got):
            out.append(f"{path}: claves distintas")
            return
        for k in want:
            diff(f"{path}.{k}", want[k], got[k], out)
    elif isinstance(want, list):
        if not isinstance(got, list) or len(want) != len(got):
            out.append(f"{path}: longitud {len(want)} frente a {len(got) if isinstance(got, list) else '?'}")
            return
        for i, (w, g) in enumerate(zip(want, got)):
            diff(f"{path}[{i}]", w, g, out)
    elif isinstance(want, str) or isinstance(got, str):
        if want != got:
            out.append(f"{path}: {want!r} frente a {got!r}")
    elif not close(want, got):
        out.append(f"{path}: pandas {want} frente a JS {got}")


def find_node_cli():
    candidates = [os.environ.get("CHECK_NODE_CLI", "")]
    for base in (os.environ.get("DASHBOARD_REPO_PATH", ""), "/repo", "/opt/observatory"):
        if base:
            candidates.append(os.path.join(base, "tests", "notebook", "aggregate_cli.js"))
    return next((c for c in candidates if c and os.path.exists(c)), None)


def check_equivalence(dump):
    require = os.environ.get("CHECK_REQUIRE_NODE") == "1"
    node, cli = shutil.which("node"), find_node_cli()
    if not node or not cli or not os.path.exists(
            os.path.join(os.path.dirname(cli), "..", "..", "dashboard", "assets", "delivery_aggregate.js")):
        notes.append("Punto 8 (equivalencia JS/pandas): no ejecutado (no hay node o aggregate_cli.js en este contenedor)")
        if require:
            fail("punto 8: no se pudo ejecutar node y CHECK_REQUIRE_NODE=1")
        return
    proc = subprocess.run([node, cli], input=json.dumps({"payload": dump["payload"], "filters": dump["filters"]}),
                          capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        fail("punto 8: node terminó con error: " + proc.stderr.strip()[-300:])
        return
    js = json.loads(proc.stdout)
    for agg in js:  # the CLI names the depth band column `band`
        agg["depth_bands"] = [{"depth_band": r["band"], "events_current": r["events_current"],
                               "events_previous": r["events_previous"]} for r in agg["depth_bands"]]
    if len(js) != len(dump["pandas"]):
        fail("punto 8: el número de combinaciones difiere")
        return
    total_bad = 0
    for i, (pd_agg, js_agg) in enumerate(zip(dump["pandas"], js)):
        out = []
        diff("agg", pd_agg, js_agg, out)
        f = dump["filters"][i]
        label = f"combinación {i} ({f['period']}, {f['mag_lo']}-{f['mag_hi']}, {f['area']})"
        if out:
            total_bad += 1
            fail(f"punto 8, {label}: {len(out)} diferencia(s); primeras: " + "; ".join(out[:4]))
    notes.append(f"Punto 8: {len(js) - total_bad} de {len(js)} combinaciones iguales entre JS y pandas "
                 "(recuentos exactos, decimales a 1e-9)")


# ---------------------------------------------------------------- payload (point 6) and SQL (point 7)


def check_payload(payload, dump):
    keys = {"schema", "reference_time", "origin", "default", "periods", "countries", "events"}
    if not isinstance(payload, dict) or set(payload) != keys:
        fail("punto 6: la carga no tiene exactamente las claves del modelo de datos")
        return
    ev = payload["events"]
    cols = ["t", "m", "d", "lat", "lon", "c", "p"]
    if set(ev) != set(cols):
        fail("punto 6: las columnas de events no son las del modelo de datos")
        return
    n = len(ev["t"])
    if n == 0 or any(len(ev[c]) != n for c in cols):
        fail("punto 6: las columnas de events están vacías o tienen longitudes distintas")
    if payload["schema"] != 1:
        fail("punto 6: schema distinto de 1")
    if payload["origin"] not in ("base", "snapshot"):
        fail("punto 6: origin no es base ni snapshot")
    ncountries = len(payload["countries"])
    if ev["c"] and not all(-1 <= c < ncountries for c in ev["c"]):
        fail("punto 6: hay índices de país fuera de rango")
    if payload["default"]["period"] not in {p["id"] for p in payload["periods"]}:
        fail("punto 6: el periodo por defecto no está en la lista de periodos")
    if ev["t"] != sorted(ev["t"]):
        fail("punto 6: los eventos no están ordenados por fecha")
    # Charts: each of the five drawn charts needs its aggregate table, and the default view must have data.
    first = dump["pandas"][0]
    present = [t for t in CHART_TABLES if t in ("map_points",) and first["map_points_count"] > 0
               or t == "daily" and first["daily"] or t == "countries" and first["countries"]
               or t == "magnitude_hist" and first["magnitude_hist"] or t == "depth_bands" and first["depth_bands"]]
    if not 5 <= len(present) <= 7:
        fail(f"punto 6: {len(present)} gráficos con datos en el periodo por defecto (deben ser entre 5 y 7)")
    notes.append(f"Punto 6: carga válida ({n} eventos, {ncountries} países); {len(present)} gráficos con datos "
                 "(cuenta por tablas de agregación; trazas y barras desde cero: ver T026)")


def check_sql(dump):
    meta = dump["meta"]
    if meta["raw_rows"] != meta["sql_events"]:
        fail(f"punto 7: filas extraídas {meta['raw_rows']} distintas de delivery-count.events {meta['sql_events']}")
    contrast = meta.get("contrast_period")
    idx = next((i for i, f in enumerate(dump["filters"])
                if f["period"] == contrast and {k: v for k, v in f.items() if k != "period"}
                == {k: v for k, v in dump["filters"][0].items() if k != "period"}), 0)
    ds, kp = meta["default_summary"], dump["pandas"][idx]["kpis"]
    for kpi, cur, prev in (("events", "events", "previous_events"), ("strong", "strong", "previous_strong"),
                           ("max_magnitude", "max_magnitude", "previous_max_magnitude"),
                           ("sea_pct", "sea_pct", "previous_sea_pct")):
        for got, want in ((kp[kpi]["current"], ds[cur]), (kp[kpi]["previous"], ds[prev])):
            if not (got is None and want is None) and (got is None or want is None or abs(got - want) > 1e-6):
                fail(f"punto 7: el KPI {kpi} de pandas no coincide con delivery-default-summary")
    notes.append(f"Punto 7: {meta['raw_rows']} filas = delivery-count; los 4 KPI de pandas ({contrast}) = delivery-default-summary")
    if meta["empty_events"] not in (0, None) and meta["empty_events"] != 0:
        fail("punto 8: la combinación «sin eventos» tiene eventos; hay que cambiar sus filtros")


# ---------------------------------------------------------------- main


def stream_text(cell):
    return "".join(o.get("text", "") for o in cell.get("outputs", []) if o.get("output_type") == "stream")


def main():
    path = (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None) \
        or os.environ.get("CHECK_NOTEBOOK") or "dashboard.ipynb"
    nb = nbformat.read(path, as_version=4)

    # 1. the versioned file: without outputs, or the published executed copy (constitution 2.5.0), whose
    #    saved outputs must pass the same leak checks as a fresh run; they are cleared before executing
    saved = [c for c in nb.cells if c.cell_type == "code" and (c.get("outputs") or c.get("execution_count"))]
    if saved:
        leaks("\n".join(json.dumps(o, default=str) for c in saved for o in c.get("outputs", [])), "salidas guardadas")
        print(f"  Punto 1: copia ejecutada publicada ({len(saved)} celdas con salidas guardadas), revisadas sin secretos")
        for cell in nb.cells:
            if cell.cell_type == "code":
                cell.outputs = []
                cell.execution_count = None

    # 3. tags in order
    tags = [t for c in nb.cells for t in c.metadata.get("tags", [])]
    positions = [tags.index(t) if t in tags else -1 for t in REQUIRED_TAGS]
    missing = [t for t, p in zip(REQUIRED_TAGS, positions) if p < 0]
    if missing:
        fail("punto 3: faltan las etiquetas " + ", ".join(missing))
    elif positions != sorted(positions):
        fail("punto 3: las etiquetas no están en el orden del contrato")

    # 2. execute in memory (plus the dump cell, only in memory)
    export_dir = tempfile.mkdtemp(prefix="delivery-export-")
    os.environ["DELIVERY_EXPORT_DIR"] = export_dir
    dump_path = os.path.join(export_dir, "dump.json")
    nb.cells.append(nbformat.v4.new_code_cell(DUMP_CELL.replace("__DUMP_PATH__", repr(dump_path)),
                                              metadata={"tags": ["check-dump"]}))
    kernel = (nb.metadata.get("kernelspec") or {}).get("name") or "python3"
    executed = True
    try:
        NotebookClient(nb, timeout=CELL_TIMEOUT, kernel_name=kernel,
                       resources={"metadata": {"path": os.path.dirname(os.path.abspath(path))}}).execute()
    except Exception as exc:  # noqa: BLE001 - report the class only, the message may carry values
        executed = False
        fail(f"punto 2: la ejecución falló ({type(exc).__name__})")
    for i, cell in enumerate(nb.cells):
        for out in cell.get("outputs", []) if cell.cell_type == "code" else []:
            if out.get("output_type") == "error":
                fail(f"punto 2: celda {i}: salida de error ({out.get('ename')})")

    dump = None
    if os.path.exists(dump_path):
        try:
            with open(dump_path, encoding="utf-8") as fh:
                dump = json.load(fh)
        except ValueError:
            fail("la celda de volcado del comprobador falló a medias")
    check_cells = [c for c in nb.cells if "check-dump" in c.metadata.get("tags", [])]
    nb.cells = [c for c in nb.cells if "check-dump" not in c.metadata.get("tags", [])]
    del check_cells

    # 4, 5. leaks and external resources in the outputs, the nbconvert HTML and the standalone HTML
    leaks("\n".join(json.dumps(o, default=str) for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", [])),
          "salidas")
    body, _ = HTMLExporter(mathjax_url="", require_js_url="").from_notebook_node(nb)
    leaks(body, "HTML exportado")
    external_resources(body, "HTML exportado")
    standalone = sorted(Path(export_dir).glob("dashboard-cuadro-*.html"))
    if executed and not standalone:
        fail("el cuaderno no escribió el cuadro de mando autónomo en DELIVERY_EXPORT_DIR")
    for f in standalone:
        text = f.read_text(encoding="utf-8")
        leaks(text, "cuadro autónomo")
        external_resources(text, "cuadro autónomo")
        notes.append(f"Cuadro autónomo: {len(text) / 1e6:.1f} MB; HTML de nbconvert: {len(body) / 1e6:.1f} MB")

    # 6, 7, 8
    if dump is None:
        if executed:
            fail("la celda de volcado del comprobador no produjo datos")
    else:
        check_payload(dump["payload"], dump)
        check_sql(dump)
        check_equivalence(dump)

    # 9. snapshot mode
    if os.environ.get("CHECK_ORIGIN") == "snapshot":
        present = [n for n in DB_VARS if os.environ.get(n)]
        if present:
            fail("punto 9: hay variables de la base en el entorno (" + ", ".join(present) + ")")
        origin = "".join(stream_text(c) for c in nb.cells if "setup" in c.metadata.get("tags", []))
        if "Origen de los datos: instantánea" not in origin:
            fail("punto 9: el cuaderno no declara el origen «instantánea»")
        if "base de datos del observatorio" in origin:
            fail("punto 9: el cuaderno informa de una conexión a la base")
        if dump is not None and dump["payload"].get("origin") != "snapshot":
            fail("punto 9: la carga no declara origin = snapshot")
        notes.append("Punto 9: sin variables de la base; origen instantánea declarado")

    shutil.rmtree(export_dir, ignore_errors=True)
    print(f"Cuaderno ejecutado: {os.path.basename(path)}")
    for n in notes:
        print("  " + n)
    if failures:
        print(f"FALLO: {len(failures)} comprobación(es) no superada(s)")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("OK: todas las comprobaciones superadas")
    return 0


sys.exit(main())
