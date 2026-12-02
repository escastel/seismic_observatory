"""THROWAWAY spike (spec 018, T029 / S17): does the embedded PostgreSQL run on the host?

Delete this file after the test; it is never merged. It needs no snapshot download and no
credentials: it builds the tiny example snapshot of tests/dashboard/support.py, starts the embedded
server, loads it, runs SELECT version() and one query of db/queries/dashboard.sql, and prints the
start-up times, the Python version, the user and the memory used.

Main file on the host: streamlit_app/spike.py, Python 3.12.
"""

import getpass
import os
import platform
import resource
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Spike del motor embebido")
st.title("Spike: motor embebido")
st.caption("Prueba desechable de la spec 018. No muestra datos reales.")

rows = [("Python", sys.version.split()[0]), ("Usuario", getpass.getuser()), ("uid", os.getuid()),
        ("Sistema", platform.platform())]
try:
    with open("/sys/fs/cgroup/memory.max") as handle:
        rows.append(("Límite de memoria (cgroup)", handle.read().strip()))
except OSError:
    rows.append(("Límite de memoria (cgroup)", "no disponible"))
st.table([(k, str(v)) for k, v in rows])


@st.cache_resource(show_spinner="Arrancando el motor embebido…")
def start():
    started = time.perf_counter()
    result = {}
    try:
        from dashboard import engine
        from tests.dashboard import support

        work = Path(tempfile.mkdtemp(prefix="spike-"))
        t = time.perf_counter()
        archive = support.build_snapshot(work / "snap")  # starts the server once to compute expected.json
        result["build_s"] = round(time.perf_counter() - t, 1)
        t = time.perf_counter()
        eng = engine.open_snapshot(archive, support.QUERIES_PATH)
        result["open_s"] = round(time.perf_counter() - t, 1)
        t = time.perf_counter()
        eng.selfcheck()
        result["selfcheck_s"] = round(time.perf_counter() - t, 2)
        with eng.connect() as conn:
            result["version"] = conn.execute("SELECT version()").fetchone()[0]
            result["now"] = str(conn.execute("SELECT now()").fetchone()[0])
        columns, data = eng.run("phenomenon-summary", {"window_hours": 168})
        result["query"] = dict(zip(columns, data[0]))
        result["queries"] = len(eng.queries)
    except Exception as exc:  # noqa: BLE001 - the spike reports the failure, whatever it is
        result["error"] = f"{type(exc).__name__}: {exc}"
    result["total_s"] = round(time.perf_counter() - started, 1)
    result["peak_rss_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    return result


outcome = start()
if "error" in outcome:
    st.error("El motor NO arrancó: " + outcome["error"])
else:
    st.success(f"El motor arrancó y las {outcome['queries']} consultas dieron el resultado esperado.")
st.json(outcome)
st.caption("Pico de memoria del proceso de Streamlit (MiB, sin contar el servidor PostgreSQL hijo): "
           f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}")
