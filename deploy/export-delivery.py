"""Run inside the `jupyter` container by deploy/export-delivery.sh (spec 020, research R9).

    python -I - < deploy/export-delivery.py > delivery.tar

Executes /notebooks/03-entrega.ipynb in memory with DELIVERY_EXPORT_DIR set to a temporary folder,
applies checker points 2, 4 and 5 (no error output, no secrets / IPv4 / CHECK_FORBIDDEN_WORDS, no external
script or link) and, only if they pass, writes a tar on stdout with the three files of data-model section 7.
All messages go to stderr; no environment value is ever printed.

Exit codes: 0 correct; 1 the execution failed; 2 a secret or an external resource appeared (nothing written).
"""

import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter

NOTEBOOK = os.environ.get("EXPORT_NOTEBOOK", "/notebooks/03-entrega.ipynb")
STEM = "03-entrega"
ALLOWED_HOSTS = ("postgres", "db-tunnel")

IPV4 = re.compile(r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])")
SCRIPT = re.compile(r"<script[^>]*>.*?</script>", re.S)
EXTERNAL_SCRIPT = re.compile(r"<script[^>]*\ssrc\s*=\s*[\"']?\s*(?:https?:)?//", re.I)
EXTERNAL_LINK = re.compile(r"<link[^>]*\shref\s*=\s*[\"']?\s*(?:https?:)?//", re.I)

problems = []


def say(msg):
    print(msg, file=sys.stderr, flush=True)


def leaks(text, label):
    secrets = {k: os.environ.get(k, "") for k in ("DB_READER_PASSWORD", "JUPYTER_TOKEN")}
    host = os.environ.get("DB_HOST", "")
    if host and host not in ALLOWED_HOSTS:
        secrets["DB_HOST"] = host
    for name, val in secrets.items():
        if val and (val in text or json.dumps(val)[1:-1] in text):
            problems.append(f"{label}: contiene el valor de {name}")
    low = text.lower()
    for word in (w.strip().lower() for w in os.environ.get("CHECK_FORBIDDEN_WORDS", "").split(",")):
        if word and word in low:
            problems.append(f"{label}: contiene una palabra prohibida de CHECK_FORBIDDEN_WORDS")
    if IPV4.search(SCRIPT.sub(lambda m: "" if len(m.group(0)) > 1000000 else m.group(0), text)):
        problems.append(f"{label}: contiene una dirección IPv4 literal")
    if label != "salidas":
        if EXTERNAL_SCRIPT.search(text):
            problems.append(f'{label}: carga un <script src="http...">')
        if EXTERNAL_LINK.search(text):
            problems.append(f'{label}: carga un <link href="http...">')


def main():
    work = tempfile.mkdtemp(prefix="delivery-export-")
    os.environ["DELIVERY_EXPORT_DIR"] = work
    started = time.time()
    nb = nbformat.read(NOTEBOOK, as_version=4)
    kernel = (nb.metadata.get("kernelspec") or {}).get("name") or "python3"
    try:
        NotebookClient(nb, timeout=600, kernel_name=kernel,
                       resources={"metadata": {"path": os.path.dirname(os.path.abspath(NOTEBOOK))}}).execute()
    except Exception as exc:  # noqa: BLE001 - only the class: the message may carry values
        say(f"La ejecución del cuaderno falló ({type(exc).__name__}).")
        shutil.rmtree(work, ignore_errors=True)
        return 1
    errors = [o.get("ename") for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", [])
              if o.get("output_type") == "error"]
    if errors:
        say("El cuaderno tiene salidas de error: " + ", ".join(map(str, errors)))
        shutil.rmtree(work, ignore_errors=True)
        return 1
    dashboards = sorted(Path(work).glob(f"{STEM}-cuadro-*.html"))
    if not dashboards:
        say("El cuaderno no escribió el cuadro de mando autónomo.")
        shutil.rmtree(work, ignore_errors=True)
        return 1
    stamp = dashboards[-1].stem.rsplit("-", 2)[-2] + "-" + dashboards[-1].stem.rsplit("-", 1)[-1]
    dashboard_html = dashboards[-1].read_text(encoding="utf-8")

    body, _ = HTMLExporter(mathjax_url="", require_js_url="").from_notebook_node(nb)
    notebook_text = nbformat.writes(nb)
    leaks("\n".join(json.dumps(o, default=str) for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", [])),
          "salidas")
    leaks(body, "HTML exportado")
    leaks(dashboard_html, "cuadro autónomo")
    if problems:
        say("No se escribe nada: " + "; ".join(problems))
        shutil.rmtree(work, ignore_errors=True)
        return 2

    files = {f"{STEM}-{stamp}.ipynb": notebook_text, f"{STEM}-{stamp}.html": body,
             f"{STEM}-cuadro-{stamp}.html": dashboard_html}
    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as tar:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = int(time.time())
            tar.addfile(info, io.BytesIO(data))
    sys.stdout.buffer.flush()
    say(f"Ejecución y comprobaciones correctas en {time.time() - started:.0f} s; cuadro autónomo de "
        f"{len(dashboard_html) / 1e6:.1f} MB.")
    shutil.rmtree(work, ignore_errors=True)
    return 0


sys.exit(main())
