"""Command line: python -m dashboard snapshot generate|verify (spec 018) and quality <name> (spec 019)."""

import argparse
import datetime as dt
import os
import sys
from pathlib import Path

import psycopg

from dashboard import queries as queries_module

from dashboard import snapshot

READER_ROLE = "observatory_reader"
REQUIRED_VARS = ("DB_HOST", "DB_PORT", "POSTGRES_DB", "DB_READER_PASSWORD")
# /queries is where the jupyter container mounts db/queries; the second is a plain checkout.
QUERIES_CANDIDATES = (Path("/queries/dashboard.sql"), Path(__file__).resolve().parent.parent / "db" / "queries" / "dashboard.sql")
QUALITY_CANDIDATES = (Path("/queries/quality.sql"), Path(__file__).resolve().parent.parent / "db" / "queries" / "quality.sql")


def _default_out():
    return Path("/tmp/snapshots") / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M")


def _default_queries():
    return next((p for p in QUERIES_CANDIDATES if p.exists()), QUERIES_CANDIDATES[0])


def _connect():
    missing = [name for name in REQUIRED_VARS if not os.environ.get(name)]
    if missing:
        raise snapshot.SnapshotError("Faltan variables de entorno: " + ", ".join(missing))
    try:
        return psycopg.connect(
            host=os.environ["DB_HOST"],
            port=os.environ["DB_PORT"],
            dbname=os.environ["POSTGRES_DB"],
            user=READER_ROLE,
            password=os.environ["DB_READER_PASSWORD"],
            connect_timeout=10,
        )
    except psycopg.Error as exc:
        raise snapshot.SnapshotError(f"La base de datos no responde o rechazó la conexión ({type(exc).__name__})") from None


def _build_parser():
    parser = argparse.ArgumentParser(prog="python -m dashboard")
    groups = parser.add_subparsers(dest="group", required=True)
    sub = groups.add_parser("snapshot").add_subparsers(dest="action", required=True)
    qual = groups.add_parser("quality", help="ejecuta una consulta con nombre de quality.sql, solo lectura")
    qual.add_argument("name", help="nombre de la consulta (por ejemplo negative-depth-diagnosis)")
    qual.add_argument("--start", help="inicio para catalog-coverage-by-day (ISO, UTC)")
    qual.add_argument("--end", help="fin, excluido, para catalog-coverage-by-day (ISO, UTC)")
    gen = sub.add_parser("generate", help="genera la instantánea con el rol de solo lectura")
    gen.add_argument("--out", type=Path, default=None, help="directorio de salida (por omisión /tmp/snapshots/AAAAMMDD-HHMM/)")
    gen.add_argument("--queries", type=Path, default=None, help="fichero dashboard.sql")
    ver = sub.add_parser("verify", help="comprueba un archivo (pasos 1 a 6 del contrato)")
    ver.add_argument("archive", type=Path)
    ver.add_argument("manifest", type=Path, nargs="?", default=None)
    return parser


def run_quality(connect, name, start=None, end=None, path=None, out=print):
    """Run one named query of quality.sql in a read-only transaction and print its rows."""
    path = path or next((p for p in QUALITY_CANDIDATES if p.exists()), QUALITY_CANDIDATES[0])
    queries = queries_module.load_queries(path)
    if name not in queries:
        raise snapshot.SnapshotError(f"No existe la consulta {name}. Disponibles: {', '.join(sorted(queries))}")
    with connect() as conn:
        conn.read_only = True
        if start or end:
            conn.execute("SELECT set_config('dash.coverage_start', %s, false), set_config('dash.coverage_end', %s, false)",
                         (start, end))
        cursor = conn.execute(queries[name])
        columns = [c.name for c in cursor.description or []]
        rows = cursor.fetchall()
    out(" | ".join(columns))
    for row in rows:
        out(" | ".join("" if v is None else str(v) for v in row))
    out(f"({len(rows)} filas)")
    return rows


def main(argv=None):
    args = _build_parser().parse_args(argv)
    try:
        if args.group == "quality":
            run_quality(_connect, args.name, args.start, args.end)
        elif args.action == "generate":
            archive, manifest = snapshot.generate(_connect, args.out or _default_out(), args.queries or _default_queries())
            print(f"Instantánea generada y verificada: {archive}\nManifiesto público: {manifest}")
        else:
            inner = snapshot.verify(args.archive, args.manifest)
            print(f"Instantánea correcta (versión {inner['schema_version']}, hora de referencia {inner['reference_time']}).")
    except snapshot.SnapshotError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except psycopg.Error as exc:
        print(f"Error de base de datos ({type(exc).__name__}); no se ha cambiado nada.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
