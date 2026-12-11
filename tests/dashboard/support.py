"""Small snapshot archives for the tests of the dashboard (spec 018): built in memory, no database of the project.

The expected.json of a built snapshot is computed by loading it into the embedded engine and running
the real db/queries/dashboard.sql, exactly as the generator does on the real database.
"""

import csv
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

from dashboard import engine
from dashboard.schema import ENTRY_NAMES, EXPECTED_ENTRY, MANIFEST_ENTRY, SCHEMA_VERSION, TABLES, column_names

QUERIES_PATH = Path(__file__).resolve().parents[2] / "db" / "queries" / "dashboard.sql"
REFERENCE_TIME = "2026-11-20T12:00:00+00:00"

# Example rows, in the column order of schema.TABLES; "" is NULL.
SAMPLE_ROWS = {
    "event_current": [
        ["us0001", "usgs_feed", "2026-11-20 11:10:00+00", "4.5", "mb", "10", "ES", "{}", "2026-11-20 11:12:00+00",
         "40.4", "-3.7", "Península Ibérica"],
        ["us0002", "usgs_feed", "2026-11-20 09:00:00+00", "2.1", "ml", "5.5", "PT", "{}", "2026-11-20 09:02:00+00",
         "38.7", "-9.1", "10 km N of Lisboa"],
        ["us0003", "usgs_catalog", "2026-11-19 20:30:00+00", "", "", "", "", "{negative_depth}", "2026-11-20 00:00:00+00",
         "0", "0", ""],
        ["us0004", "usgs_feed", "2026-11-18 03:00:00+00", "5.8", "mww", "33", "ES", "{}", "2026-11-18 03:05:00+00",
         "-90", "180", "Océano"],
    ],
    "event_version": [["us0001"], ["us0001"], ["us0002"], ["us0003"], ["us0004"]],
    "extraction": [
        ["1", "usgs_feed", "feed_cycle", "2026-11-20 11:55:00+00", "success", "310", "1", "", ""],
        ["2", "usgs_feed", "feed_cycle", "2026-11-20 11:50:00+00", "failure", "", "3", "", ""],
        ["3", "usgs_catalog", "catalog_load", "2026-11-19 00:00:00+00", "success", "1200", "1",
         "2026-11-01 00:00:00+00", "2026-11-19 00:00:00+00"],
    ],
    "quarantine": [["f", "2026-11-19 10:00:00+00"]],
    "dim_country": [["ES", "España"], ["PT", "Portugal"]],
}


def csv_bytes(header, rows):
    """A CSV as PostgreSQL COPY ... CSV HEADER writes it (LF line ends, empty field for NULL)."""
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def sample_entries(rows=None):
    """The 5 CSV entries (name -> bytes) of the example snapshot, optionally with other rows per table."""
    rows = {**SAMPLE_ROWS, **(rows or {})}
    return {f"{table}.csv": csv_bytes(column_names(table), rows[table]) for table in TABLES}


def manifest_for(entries, **overrides):
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "reference_time": REFERENCE_TIME,
        "generated_at": REFERENCE_TIME,
        "source_server_version": "16.0",
        "tables": {
            table: {"rows": len(entries[f"{table}.csv"].splitlines()) - 1, "columns": column_names(table),
                    "csv_bytes": len(entries[f"{table}.csv"])}
            for table in TABLES
        },
        "query_count": 22,
        "queries_file_sha256": "0" * 64,
        "contains": {"synthetic": False, "replay": False},
    }
    manifest.update(overrides)
    return manifest


def write_archive(path, entries, extra_members=()):
    """Write a .tar.gz with the given entries (any names), in the order given.

    extra_members: (name, bytes) pairs appended as they are, to build hostile archives.
    """
    with gzip.GzipFile(path, "wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as tar:
        for name, data in list(entries.items()) + list(extra_members):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return Path(path)


def read_entries(path):
    with tarfile.open(path, "r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers()}


def sha256_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def public_manifest(archive, **overrides):
    """The public manifest of an archive: the inner one plus the archive fingerprint."""
    manifest = json.loads(read_entries(archive)[MANIFEST_ENTRY])
    manifest["archive"] = {"name": Path(archive).name, "bytes": Path(archive).stat().st_size, "sha256": sha256_of(archive)}
    manifest.update(overrides)
    return manifest


def compute_expected(archive):
    """Load the archive into the embedded engine and run every query of dashboard.sql."""
    eng = engine.open_snapshot(archive, QUERIES_PATH)
    try:
        expected = {}
        for name in eng.queries:
            columns, rows = eng.run(name)
            expected[name] = [dict(zip(columns, row)) for row in rows]
        return expected
    finally:
        eng.close()


def build_snapshot(dest_dir, rows=None):
    """A valid example snapshot in dest_dir/dashboard-snapshot.tar.gz; returns its path.

    Starts the embedded server once to compute expected.json (a few seconds): build it once per
    module and copy it, mutating the copies.
    """
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    entries = sample_entries(rows)
    entries[MANIFEST_ENTRY] = json.dumps(manifest_for(entries)).encode("utf-8")
    entries[EXPECTED_ENTRY] = b"{}"
    ordered = {name: entries[name] for name in ENTRY_NAMES}
    archive = write_archive(dest_dir / "dashboard-snapshot.tar.gz", ordered)
    ordered[EXPECTED_ENTRY] = json.dumps(compute_expected(archive)).encode("utf-8")
    return write_archive(archive, ordered)
