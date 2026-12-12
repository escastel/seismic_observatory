"""Publish the latest delivery copy into the repository (constitution 2.5.0, spec 020).

    py deploy/publish_delivery.py [STAMP] [--check-only]        (Windows)
    python3 deploy/publish_delivery.py [STAMP] [--check-only]   (Linux)

Takes the trio written by deploy/export-delivery.sh in data/exports/ (the newest one, or the one with
the given STAMP, e.g. 20261212-0108) and copies it, byte for byte, to:

    data/exports/dashboard-STAMP.ipynb        -> notebooks/dashboard.ipynb
    data/exports/dashboard-STAMP.html         -> notebook-html/dashboard.html
    data/exports/dashboard-cuadro-STAMP.html  -> notebook-html/dashboard-cuadro.html

Before copying it checks, and copies nothing if any check fails:
  1. the code and Markdown of the executed copy equal those of notebooks/dashboard.ipynb (the copy
     is not stale); every code cell was executed and none has an error output;
  2. no literal IPv4 (the large inline plotly.js bundle is skipped), no word of CHECK_FORBIDDEN_WORDS
     (comma separated, given only on the command line) and no external <script src>/<link href>.
The export already compared the actual database variables inside the container; this script never
reads .env. Standard library only. Exit codes: 0 published (or checked); 1 a check failed; 2 usage.
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPORTS = ROOT / "data" / "exports"
NOTEBOOK = ROOT / "notebooks" / "dashboard.ipynb"
HTML_DIR = ROOT / "notebook-html"

IPV4 = re.compile(r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])")
SCRIPT = re.compile(r"<script[^>]*>.*?</script>", re.S)
EXTERNAL_SCRIPT = re.compile(r"<script[^>]*\ssrc\s*=\s*[\"']?\s*(?:https?:)?//", re.I)
EXTERNAL_LINK = re.compile(r"<link[^>]*\shref\s*=\s*[\"']?\s*(?:https?:)?//", re.I)
STAMP = re.compile(r"^dashboard-(\d{8}-\d{4})\.ipynb$")

problems = []


def fail(message):
    problems.append(message)
    print("FALLO: " + message)


def sources(nb):
    return [(c["cell_type"], "".join(c["source"])) for c in nb["cells"]]


def scan(text, label):
    stripped = SCRIPT.sub(lambda m: "" if len(m.group(0)) > 1_000_000 else m.group(0), text)
    if IPV4.search(stripped):
        fail(f"{label}: contiene una dirección IPv4 literal")
    low = text.lower()
    words = [w.strip().lower() for w in os.environ.get("CHECK_FORBIDDEN_WORDS", "").split(",") if w.strip()]
    if any(w in low for w in words):
        fail(f"{label}: contiene una palabra prohibida de CHECK_FORBIDDEN_WORDS")
    if EXTERNAL_SCRIPT.search(stripped) or EXTERNAL_LINK.search(stripped):
        fail(f"{label}: carga un recurso externo")


def main(argv):
    check_only = "--check-only" in argv
    args = [a for a in argv if a != "--check-only"]
    if len(args) > 1 or (args and not re.fullmatch(r"\d{8}-\d{4}", args[0])):
        print("Uso: publish_delivery.py [AAAAMMDD-HHMM] [--check-only]", file=sys.stderr)
        return 2
    stamps = sorted(m.group(1) for p in EXPORTS.glob("dashboard-*.ipynb") if (m := STAMP.match(p.name)))
    stamp = args[0] if args else (stamps[-1] if stamps else None)
    if not stamp:
        print("No hay ninguna copia en data/exports/: ejecuta antes deploy/export-delivery.sh.", file=sys.stderr)
        return 1
    trio = {
        EXPORTS / f"dashboard-{stamp}.ipynb": NOTEBOOK,
        EXPORTS / f"dashboard-{stamp}.html": HTML_DIR / "dashboard.html",
        EXPORTS / f"dashboard-cuadro-{stamp}.html": HTML_DIR / "dashboard-cuadro.html",
    }
    missing = [p.name for p in trio if not p.exists()]
    if missing:
        print("Faltan ficheros de la copia " + stamp + ": " + ", ".join(missing), file=sys.stderr)
        return 1
    print(f"Copia {stamp}")

    executed = json.loads((EXPORTS / f"dashboard-{stamp}.ipynb").read_text(encoding="utf-8"))
    versioned = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    if sources(executed) != sources(versioned):
        fail("el código o el texto de la copia no coincide con notebooks/dashboard.ipynb: vuelve a exportar")
    code = [c for c in executed["cells"] if c["cell_type"] == "code"]
    if any(c.get("execution_count") is None for c in code):
        fail("la copia tiene celdas de código sin ejecutar")
    if any(o.get("output_type") == "error" for c in code for o in c.get("outputs", [])):
        fail("la copia tiene salidas de error")

    for src in trio:
        scan(src.read_text(encoding="utf-8"), src.name)

    if problems:
        print(f"No se publica nada ({len(problems)} problemas).")
        return 1
    if check_only:
        print("OK: comprobaciones superadas (--check-only, no se copia nada)")
        return 0
    HTML_DIR.mkdir(exist_ok=True)
    for src, dst in trio.items():
        shutil.copyfile(src, dst)
        print(f"  {src.relative_to(ROOT).as_posix()} -> {dst.relative_to(ROOT).as_posix()} "
              f"({dst.stat().st_size / 1_000_000:.1f} MB)")
    print("OK: publicada. Revisa git status y añade los tres ficheros uno a uno.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
