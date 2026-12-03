"""Embedded PostgreSQL over a data snapshot (spec 018, research R1, R2 and R9).

The unchanged db/queries/dashboard.sql runs against a real PostgreSQL started inside the process
(pgserver), loaded from the snapshot CSVs. The "current time" is the snapshot reference time:
a now() function in a schema placed BEFORE pg_catalog in the search_path, so the SQL file stays
untouched and any other time source in it would make the parity tests fail.

pgserver is imported lazily: the jupyter image (snapshot generation) does not need it.
"""

import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import warnings
from pathlib import Path

import psycopg

from dashboard import queries as queries_module
from dashboard.schema import (
    CSV_ENTRIES,
    ENTRY_NAMES,
    EXPECTED_ENTRY,
    MANIFEST_ENTRY,
    SCHEMA_VERSION,
    TABLES,
    column_names,
)

PYTHON_MIN = (3, 10)
IN_PROCESS_MAX = (3, 12)  # pgserver ships wheels for CPython 3.9 to 3.12 only
HELPER_PYTHON = "3.12"
# What the helper interpreter needs: pgserver and its dependencies, pinned like the rest.
HELPER_REQUIREMENTS = ("pgserver==0.1.4", "fasteners==0.20", "platformdirs==4.14.9", "psutil==7.2.2")
HELPER_TIMEOUT_SECONDS = 600
READER_ROLE = "dash_reader"
RELATIVE_TOLERANCE = 1e-6


class EngineError(RuntimeError):
    """A snapshot cannot be loaded or does not give the expected results (Spanish message)."""

    def __init__(self, message, detail=None):
        super().__init__(message)
        self.detail = detail


def check_python(version=None):
    """Python 3.10 or newer. From 3.13 the embedded server runs in a helper 3.12 interpreter."""
    major, minor = (version or sys.version_info[:2])[:2]
    if (major, minor) < PYTHON_MIN:
        raise EngineError(
            f"Este panel necesita Python {PYTHON_MIN[0]}.{PYTHON_MIN[1]} o superior "
            f"y se está ejecutando con {major}.{minor}."
        )


def uses_helper_python(version=None):
    """True when the running Python is newer than the ones pgserver supports (Colab runs 3.13)."""
    return tuple((version or sys.version_info[:2])[:2]) > IN_PROCESS_MAX


class _HelperServer:
    """The embedded server running in a helper interpreter; closing its stdin stops it."""

    def __init__(self, process, venv):
        self._process = process
        self._venv = venv

    def cleanup(self):
        try:
            if self._process.stdin and not self._process.stdin.closed:
                self._process.stdin.close()
            self._process.wait(timeout=30)
        except Exception:  # noqa: BLE001 - best effort, then force it
            self._process.kill()
        self._venv.cleanup()


_HELPER_CODE = chr(10).join([
    "import sys, warnings",
    "warnings.filterwarnings('ignore')",
    "import pgserver",
    "server = pgserver.get_server(sys.argv[1], cleanup_mode='stop')",
    "print(server.get_uri(), flush=True)",
    "sys.stdin.read()",  # blocks until the parent closes the pipe or dies: then the server stops
])


def _helper_error(detail=""):
    return EngineError(
        f"No se pudo preparar el intérprete auxiliar de Python {HELPER_PYTHON} que necesita este entorno "
        "(¿hay conexión a Internet?)" + (f": {detail}" if detail else "")
    )


def _uv_command():
    """The uv launcher, installing it with pip when it is not there (Colab)."""
    found = shutil.which("uv")
    if found:
        return [found]
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "uv"], check=True,
                       capture_output=True, timeout=HELPER_TIMEOUT_SECONDS)
    except (subprocess.SubprocessError, OSError) as exc:
        raise _helper_error("no se pudo instalar uv") from exc
    return [shutil.which("uv")] if shutil.which("uv") else [sys.executable, "-m", "uv"]


def _start_helper_server(data_dir):
    """Run pgserver in a helper CPython 3.12 (made with uv) and connect to it over its local socket."""
    uv = _uv_command()
    venv = tempfile.TemporaryDirectory(prefix="dashboard-pg-venv-")
    try:
        python = Path(venv.name) / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
        for command in (uv + ["venv", "--python", HELPER_PYTHON, venv.name],
                        uv + ["pip", "install", "--python", str(python), "--quiet", *HELPER_REQUIREMENTS]):
            result = subprocess.run(command, capture_output=True, text=True, timeout=HELPER_TIMEOUT_SECONDS)
            if result.returncode != 0:
                raise _helper_error()
        process = subprocess.Popen([str(python), "-c", _HELPER_CODE, str(data_dir)], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        uri = process.stdout.readline().strip()
        if not uri:
            process.kill()
            raise _helper_error("el servidor no arrancó")
    except (subprocess.SubprocessError, OSError) as exc:
        venv.cleanup()
        raise _helper_error() from exc
    except EngineError:
        venv.cleanup()
        raise
    return _HelperServer(process, venv), uri


def _start_server(data_dir):
    """Start the embedded server and return (handle, connection URI).

    The ONLY place that knows how the server is started. In process when pgserver supports the
    running Python; in a helper 3.12 interpreter otherwise (plan B for Colab, which runs 3.13).
    """
    if uses_helper_python():
        return _start_helper_server(data_dir)
    with warnings.catch_warnings():
        # platformdirs warns when XDG_RUNTIME_DIR is unset (containers, Colab): harmless noise for a reader.
        warnings.filterwarnings("ignore", module="platformdirs")
        try:
            import pgserver  # noqa: PLC0415 - lazy on purpose
        except ImportError as exc:
            raise EngineError("Falta el paquete pgserver, que arranca la base de datos embebida.") from exc
        server = pgserver.get_server(str(data_dir), cleanup_mode="stop")
        return server, server.get_uri()


def _stop_server(server):
    if server is not None:
        server.cleanup()


def _read_archive(archive):
    """Read the 7 expected entries by name (never extract to disk, never trust a path)."""
    try:
        with tarfile.open(archive, "r:gz") as tar:
            names = tar.getnames()
            if sorted(names) != sorted(ENTRY_NAMES):
                raise EngineError("El archivo contiene entradas inesperadas")
            return {name: tar.extractfile(name).read() for name in ENTRY_NAMES}
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise EngineError("La instantánea está corrupta o incompleta (no se puede leer el archivo)") from exc


def _create_schema(conn, tables_present):
    exists = conn.execute("SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname IN ('core', 'snap'))").fetchone()[0]
    if exists:
        raise EngineError("La base de destino ya tiene los esquemas core o snap: se necesita una base vacía.")
    conn.execute("CREATE SCHEMA core")
    conn.execute("CREATE SCHEMA snap")
    for table, columns in TABLES.items():
        body = ", ".join(f"{name} {sql_type}" for name, sql_type in columns)
        conn.execute(f"CREATE TABLE core.{table} ({body})")
    del tables_present


def _load_tables(conn, entries):
    for table in TABLES:
        data = entries[f"{table}.csv"]
        header = data.split(b"\n", 1)[0].decode("utf-8").strip().split(",")
        if header != column_names(table):
            raise EngineError(f"La tabla {table} no tiene las columnas esperadas")
        columns = ", ".join(header)
        with conn.cursor().copy(f"COPY core.{table} ({columns}) FROM STDIN WITH CSV HEADER") as copy:
            copy.write(data)


def _create_reference_clock_and_role(conn, reference_time):
    # The reference time comes from the manifest and is validated as a timestamp before it is
    # used as a literal: it is not user input, but it is still never concatenated unchecked.
    reference = dt.datetime.fromisoformat(reference_time).astimezone(dt.timezone.utc).isoformat()
    conn.execute(
        f"CREATE FUNCTION snap.now() RETURNS timestamptz LANGUAGE sql STABLE AS $$ SELECT timestamptz '{reference}' $$"
    )
    conn.execute(f"CREATE ROLE {READER_ROLE} NOLOGIN")
    conn.execute(f"GRANT USAGE ON SCHEMA core, snap TO {READER_ROLE}")
    conn.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA core TO {READER_ROLE}")
    conn.execute(f"GRANT EXECUTE ON FUNCTION snap.now() TO {READER_ROLE}")
    conn.execute("ANALYZE")


class Engine:
    """A loaded snapshot: short read-only connections, the named queries and the expected results."""

    def __init__(self, uri, reference_time, queries, expected, manifest, server=None, workdir=None):
        self.uri = uri
        self.reference_time = reference_time
        self.queries = queries
        self.expected = expected
        self.manifest = manifest
        self._server = server
        self._workdir = workdir

    def connect(self):
        """One short connection per interaction: cheap on a local socket, and no pool to keep alive.

        Every connection reads as the read-only role, with the reference clock in front of
        pg_catalog; a write is refused by privileges and by the read-only transaction mode.
        """
        conn = psycopg.connect(self.uri, autocommit=True)
        try:
            conn.execute(f"SET ROLE {READER_ROLE}")
            conn.execute("SET search_path = snap, pg_catalog")
            conn.execute("SET default_transaction_read_only = on")
            conn.autocommit = False
        except Exception:
            conn.close()
            raise
        return conn

    def run(self, name, settings=None):
        """Run a named query with optional dash.* settings; returns (columns, rows)."""
        with self.connect() as conn:
            return queries_module.run(conn, self.queries, name, settings)

    def selfcheck(self):
        """Run every query at the reference time and compare with expected.json (step 7 of the contract)."""
        missing = sorted(set(self.queries) - set(self.expected))
        if missing:
            raise EngineError(f"La consulta {missing[0]} no está en los resultados esperados")
        with self.connect() as conn:
            for name in self.queries:
                columns, rows = queries_module.run(conn, self.queries, name)
                _compare(name, columns, rows, self.expected[name])

    def close(self):
        """Stop the embedded server (a no-op when the engine uses an existing server)."""
        _stop_server(self._server)
        self._server = None
        if self._workdir is not None:
            self._workdir.cleanup()
            self._workdir = None


def _close_enough(expected, got):
    numeric = (int, float)
    if isinstance(expected, numeric) and isinstance(got, numeric) and not isinstance(expected, bool) and not isinstance(got, bool):
        return abs(expected - got) <= RELATIVE_TOLERANCE * max(1.0, abs(expected), abs(got))
    return expected == got


def _compare(name, columns, rows, expected_rows):
    where = "filas" if len(rows) != len(expected_rows) else None
    if where:
        raise EngineError(
            f"La consulta {name} no da el resultado esperado: número de filas",
            detail={"query": name, "expected_rows": len(expected_rows), "rows": len(rows)},
        )
    for index, (row, want) in enumerate(zip(rows, expected_rows), start=1):
        if list(want) != columns:
            raise EngineError(
                f"La consulta {name} no da el resultado esperado: columnas", detail={"query": name}
            )
        for column, value in zip(columns, row):
            if not _close_enough(want[column], value):
                raise EngineError(
                    f"La consulta {name} no da el resultado esperado: fila {index}, columna {column}",
                    detail={"query": name, "row": index, "column": column, "expected": want[column], "got": value},
                )


def open_snapshot(archive, queries_path, uri=None, workdir=None):
    """Load a snapshot archive into a PostgreSQL and return an Engine.

    archive       the .tar.gz (verified beforehand with dashboard.snapshot.verify)
    queries_path  db/queries/dashboard.sql of the checkout the snapshot is used with
    uri           an EXISTING, EMPTY database (tests); by default a private embedded server is started
    workdir       where the embedded server keeps its data (a temporary directory by default)
    """
    entries = _read_archive(archive)
    manifest = json.loads(entries[MANIFEST_ENTRY])
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise EngineError(
            f"Esta instantánea es de la versión {manifest.get('schema_version')} y este cuaderno espera la {SCHEMA_VERSION}"
        )
    expected = json.loads(entries[EXPECTED_ENTRY])
    queries = queries_module.load_queries(queries_path)

    server = None
    temp = None
    if uri is None:
        check_python()
        if workdir is None:
            temp = tempfile.TemporaryDirectory(prefix="dashboard-pg-")
            workdir = temp.name
        server, uri = _start_server(Path(workdir))
    try:
        with psycopg.connect(uri, autocommit=True) as conn:
            _create_schema(conn, CSV_ENTRIES)
            _load_tables(conn, entries)
            _create_reference_clock_and_role(conn, manifest["reference_time"])
    except Exception:
        _stop_server(server)
        if temp is not None:
            temp.cleanup()
        raise
    return Engine(uri, manifest["reference_time"], queries, expected, manifest, server=server, workdir=temp)
