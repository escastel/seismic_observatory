"""Generate, verify and download the data snapshot (spec 018, contracts/snapshot-format.md).

Only psycopg and the standard library are used: it must load in the jupyter container, on Colab
and in the panel. The embedded engine (step 7 of the verification) lives in dashboard.engine.
"""

import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import posixpath
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from psycopg import IsolationLevel, sql

from dashboard import queries as queries_module
from dashboard.schema import (
    ENTRY_NAMES,
    EXPECTED_ENTRY,
    MANIFEST_ENTRY,
    SCHEMA_VERSION,
    TABLES,
    column_names,
)

RELEASE_BASE_URL = "https://github.com/escastel/seismic_observatory/releases/download/snapshot-v2/"
MAX_ARCHIVE_BYTES = 10 * 1000 * 1000
BASE_URL_ENV = "DASHBOARD_SNAPSHOT_BASE_URL"
ARCHIVE_NAME = "dashboard-snapshot.tar.gz"
MANIFEST_NAME = "dashboard-snapshot.manifest.json"

# Real events only (data-model section 1): neither the id prefix nor the quality flag.
REAL_EVENT = "NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY (quality_flags))"

# Table -> WHERE clause of its projection. The columns come from schema.TABLES, never from here.
PROJECTION_FILTERS = {
    "event_current": REAL_EVENT,
    "event_version": "event_id IN (SELECT event_id FROM core.event_current WHERE " + REAL_EVENT + ")",
    "extraction": None,
    "quarantine": "NOT is_synthetic",
    "dim_country": None,
}

MSG_CORRUPT = "La instantánea está corrupta o incompleta (la huella no coincide)"
MSG_ENTRIES = "El archivo contiene entradas inesperadas"
MSG_SYNTHETIC = "La instantánea contiene datos sintéticos"
MSG_COORDINATES = "La tabla core.event_current tiene coordenadas fuera de rango"
MSG_TOO_BIG = "La instantánea supera 10 MB"


class SnapshotError(RuntimeError):
    """A snapshot cannot be generated, verified or downloaded (Spanish message)."""


# --- helpers ---------------------------------------------------------------------------------

def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_csv(data):
    """(header, rows) of a CSV entry."""
    reader = csv.reader(io.StringIO(data.decode("utf-8"), newline=""))
    header = next(reader, [])
    return header, list(reader)


def _parse_flags(text):
    """PostgreSQL text[] literal ('{}', '{a,b}') as a list of strings."""
    inner = text.strip()[1:-1] if text.startswith("{") else text
    return [part.strip().strip('"') for part in inner.split(",") if part.strip()]


def _safe_member(name):
    """A root-level plain name: no absolute path, no '..', no sub-directory."""
    return bool(name) and name == posixpath.basename(name) and name not in (".", "..") and "\\" not in name


def _load_manifest(manifest):
    if manifest is None or isinstance(manifest, dict):
        return manifest
    try:
        return json.loads(Path(manifest).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SnapshotError("No se puede leer el manifiesto público de la instantánea") from exc


def _check_columns(entries):
    """Step 4: the header of every CSV is exactly the data-model one, in order."""
    for table in TABLES:
        header, _ = _read_csv(entries[f"{table}.csv"])
        if header != column_names(table):
            raise SnapshotError(f"La tabla {table} no tiene las columnas esperadas")


def _check_not_synthetic(entries):
    """Step 5: no synthetic event by id prefix or by flag, and quarantine.is_synthetic always false."""
    header, rows = _read_csv(entries["event_current.csv"])
    id_at, flags_at = header.index("event_id"), header.index("quality_flags")
    for row in rows:
        if row[id_at].startswith("synthetic-") or "synthetic" in _parse_flags(row[flags_at]):
            raise SnapshotError(MSG_SYNTHETIC)
    header, rows = _read_csv(entries["quarantine.csv"])
    at = header.index("is_synthetic")
    if any(row[at].lower() not in ("f", "false") for row in rows):
        raise SnapshotError(MSG_SYNTHETIC)


def _check_coordinates(entries):
    """Step 4b: latitude and longitude present and inside [-90, 90] / [-180, 180]."""
    header, rows = _read_csv(entries["event_current.csv"])
    lat_at, lon_at = header.index("latitude"), header.index("longitude")
    for row in rows:
        try:
            lat, lon = float(row[lat_at]), float(row[lon_at])
        except ValueError:
            raise SnapshotError(MSG_COORDINATES) from None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):  # also rejects NaN
            raise SnapshotError(MSG_COORDINATES)


def _check_size(path):
    """Step 4c: the archive is under 10 MB."""
    if Path(path).stat().st_size >= MAX_ARCHIVE_BYTES:
        raise SnapshotError(MSG_TOO_BIG)


def _check_integrity(entries):
    """Step 6: every event_version.event_id and every non-null country_id exists."""
    header, rows = _read_csv(entries["event_current.csv"])
    id_at, country_at = header.index("event_id"), header.index("country_id")
    event_ids = {row[id_at] for row in rows}
    countries = {row[0] for row in _read_csv(entries["dim_country.csv"])[1]}
    if any(row[country_at] and row[country_at] not in countries for row in rows):
        raise SnapshotError("Referencia rota en event_current")
    version_ids = [row[0] for row in _read_csv(entries["event_version.csv"])[1]]
    if any(event_id not in event_ids for event_id in version_ids):
        raise SnapshotError("Referencia rota en event_version")


# --- verify ----------------------------------------------------------------------------------

def verify(archive, manifest=None):
    """Steps 1 to 6 of the contract, in order; the first failure raises SnapshotError.

    archive   path of the .tar.gz
    manifest  optional public manifest (path or dict) holding the archive fingerprint
    Returns the manifest stored inside the archive. Step 7 is engine.Engine.selfcheck().
    """
    archive = Path(archive)
    public = _load_manifest(manifest)
    expected_sha = ((public or {}).get("archive") or {}).get("sha256")
    try:
        actual_sha = _file_sha256(archive)
    except OSError as exc:
        raise SnapshotError(MSG_CORRUPT) from exc
    if expected_sha is not None and expected_sha != actual_sha:
        raise SnapshotError(MSG_CORRUPT)

    entries = _read_entries(archive)
    _check_size(archive)  # step 4c, early: an oversized archive is never parsed

    inner = json.loads(entries[MANIFEST_ENTRY])
    version = inner.get("schema_version")
    if version != SCHEMA_VERSION:
        raise SnapshotError(f"Esta instantánea es de la versión {version} y este cuaderno espera la {SCHEMA_VERSION}")
    _check_columns(entries)
    _check_coordinates(entries)
    _check_not_synthetic(entries)
    _check_integrity(entries)
    return inner


def _read_entries(archive):
    """Step 2: exactly the 7 entries, plain files at the root; read by name, never extracted."""
    try:
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            names = [m.name for m in members]
            if (
                not all(m.isfile() and _safe_member(m.name) for m in members)
                or len(set(names)) != len(names)
                or sorted(names) != sorted(ENTRY_NAMES)
            ):
                raise SnapshotError(MSG_ENTRIES)
            return {name: tar.extractfile(name).read() for name in ENTRY_NAMES}
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise SnapshotError(MSG_CORRUPT) from exc


# --- generate --------------------------------------------------------------------------------

def _copy_projection(conn, table):
    columns = column_names(table)
    where = PROJECTION_FILTERS[table]
    query = sql.SQL("SELECT {cols} FROM {table}").format(
        cols=sql.SQL(", ").join(sql.Identifier(c) for c in columns),
        table=sql.Identifier("core", table),
    )
    if where:
        query = sql.SQL("{} WHERE {}").format(query, sql.SQL(where))
    buffer = bytearray()
    with conn.cursor().copy(sql.SQL("COPY ({}) TO STDOUT WITH CSV HEADER").format(query)) as copy:
        for chunk in copy:
            buffer += bytes(chunk)
    data = bytes(buffer)
    # Fail instead of shipping a column that is not in the contract.
    if _read_csv(data)[0] != columns:
        raise SnapshotError(f"La tabla {table} no tiene las columnas esperadas")
    return data


def generate(connect, out_dir, queries_path, now_schema=None):
    """Write the snapshot archive and its public manifest into out_dir; return their paths.

    connect       callable returning a psycopg connection (the read-only role); it is closed here
    now_schema    TESTS ONLY: a schema of the source database holding a fixed now(), put in front of
                  pg_catalog so expected.json and the reference time are evaluated at that instant
    Nothing is written to the database: a single REPEATABLE READ read-only transaction.
    """
    queries = queries_module.load_queries(queries_path)
    queries_sha = _sha256(Path(queries_path).read_bytes())
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    conn = connect()
    try:
        conn.isolation_level = IsolationLevel.REPEATABLE_READ
        conn.read_only = True
        if now_schema:
            conn.execute(sql.SQL("SET LOCAL search_path = {}, pg_catalog").format(sql.Identifier(now_schema)))
        reference = queries_module.normalize(conn.execute("SELECT now()").fetchone()[0])
        server_version = conn.execute("SHOW server_version").fetchone()[0]

        entries = {f"{table}.csv": _copy_projection(conn, table) for table in TABLES}
        expected = {}
        for name in queries:
            columns, rows = queries_module.run(conn, queries, name)
            expected[name] = [dict(zip(columns, row)) for row in rows]
        conn.rollback()
    finally:
        conn.close()

    # Same guards as the verification, before anything is written.
    _check_columns(entries)
    _check_coordinates(entries)
    _check_not_synthetic(entries)

    generated_at = dt.datetime.now(dt.timezone.utc).isoformat()
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "reference_time": reference,
        "generated_at": generated_at,
        "source_server_version": server_version,
        "tables": {
            table: {
                "rows": len(_read_csv(entries[f"{table}.csv"])[1]),
                "columns": column_names(table),
                "csv_bytes": len(entries[f"{table}.csv"]),
            }
            for table in TABLES
        },
        "query_count": len(queries),
        "queries_file_sha256": queries_sha,
        "contains": {"synthetic": False, "replay": False},
    }
    entries[MANIFEST_ENTRY] = _dump(manifest)
    entries[EXPECTED_ENTRY] = _dump(expected)

    archive = out_dir / ARCHIVE_NAME
    # Step 4c before publishing anything: build aside, check the size, then move into place.
    partial = archive.with_name(archive.name + ".partial")
    try:
        _write_archive(partial, entries)
        _check_size(partial)
        os.replace(partial, archive)
    finally:
        partial.unlink(missing_ok=True)
    public = dict(manifest)
    public["archive"] = {"name": ARCHIVE_NAME, "bytes": archive.stat().st_size, "sha256": _file_sha256(archive)}
    manifest_path = out_dir / MANIFEST_NAME
    manifest_path.write_bytes(_dump(public))

    verify(archive, manifest_path)
    return archive, manifest_path


def _dump(value):
    return (json.dumps(value, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _write_archive(path, entries):
    """Exactly the 7 entries in the contract order; mtime 0 so the same content gives the same bytes."""
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for name in ENTRY_NAMES:
                info = tarfile.TarInfo(name)
                info.size = len(entries[name])
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(entries[name]))


# --- download --------------------------------------------------------------------------------

def base_url(override=None):
    """The release URL, replaceable with the environment variable (file:// is accepted)."""
    url = override or os.environ.get(BASE_URL_ENV) or RELEASE_BASE_URL
    return url if url.endswith("/") else url + "/"


def _fetch(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - https or file only
            return response.read()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        raise SnapshotError(f"No se pudo descargar la instantánea desde {url} ({reason})") from exc


def fetch_manifest(url=None):
    """The public manifest as a dict (small: the panel polls it to detect a refresh)."""
    try:
        return json.loads(_fetch(base_url(url) + MANIFEST_NAME))
    except ValueError as exc:
        raise SnapshotError("El manifiesto público de la instantánea no es válido") from exc


def download(url=None, dest_dir=None):
    """Download the archive and its manifest; return (archive_path, manifest_path). Not verified here."""
    root = base_url(url)
    dest = Path(dest_dir) if dest_dir else Path(tempfile.mkdtemp(prefix="dashboard-snapshot-"))
    dest.mkdir(parents=True, exist_ok=True)
    archive, manifest = dest / ARCHIVE_NAME, dest / MANIFEST_NAME
    manifest.write_bytes(_fetch(root + MANIFEST_NAME))
    archive.write_bytes(_fetch(root + ARCHIVE_NAME))
    return archive, manifest
