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
# Spec 021: the rows after the first block of each table (March 2025 and March 2026, outside the 720 h
# window of the reference time) give the three panel pages their cases.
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
        # March 2025 (same month as 2026): 2 land events, 1 sea event (no country)
        ["us2025a", "usgs_feed", "2025-03-10 08:00:00+00", "4.2", "mb", "10", "ES", "{}", "2025-03-10 08:03:00+00",
         "36.9", "-4.5", "Málaga"],
        ["us2025b", "usgs_feed", "2025-03-15 14:30:00+00", "5.1", "mww", "25", "PT", "{}", "2025-03-15 14:34:00+00",
         "37.1", "-8.9", "Algarve"],
        ["us2025c", "usgs_catalog", "2025-03-20 02:10:00+00", "2.8", "ml", "8", "", "{}", "2025-03-21 00:00:00+00",
         "35", "-15", "Atlántico Norte"],
        # March 2026: 3 versions, 10 km, negative depth with and without the flag, no magnitude, M6 at sea
        ["us2026a", "usgs_feed", "2026-03-10 08:00:00+00", "4.6", "mb", "10", "ES", "{}", "2026-03-10 08:03:00+00",
         "36.7", "-4.4", "Málaga"],
        ["us2026b", "usgs_feed", "2026-03-12 11:00:00+00", "3.3", "ml", "-2", "ES", "{negative_depth}",
         "2026-03-12 11:04:00+00", "40", "-5", "Toledo"],
        ["us2026c", "usgs_catalog", "2026-03-18 06:00:00+00", "2", "ml", "-1.5", "PT", "{}",
         "2026-03-19 00:00:00+00", "38.5", "-9", "Lisboa"],
        ["us2026d", "usgs_catalog", "2026-03-22 21:00:00+00", "", "", "12", "ES", "{}", "2026-03-23 00:00:00+00",
         "41.4", "2.2", "Barcelona"],
        ["us2026e", "usgs_feed", "2026-03-25 17:45:00+00", "6.2", "mww", "15", "", "{}", "2026-03-25 17:48:00+00",
         "34", "-12", "Atlántico Norte"],
    ],
    "event_version": [["us0001"], ["us0001"], ["us0002"], ["us0003"], ["us0004"],
                      ["us2025a"], ["us2025b"], ["us2025c"],
                      ["us2026a"], ["us2026a"], ["us2026a"], ["us2026b"], ["us2026c"], ["us2026d"], ["us2026e"]],
    "extraction": [
        ["1", "usgs_feed", "feed_cycle", "2026-11-20 11:55:00+00", "success", "310", "1", "", ""],
        ["2", "usgs_feed", "feed_cycle", "2026-11-20 11:50:00+00", "failure", "", "3", "", ""],
        ["3", "usgs_catalog", "catalog_load", "2026-11-19 00:00:00+00", "success", "1200", "1",
         "2026-11-01 00:00:00+00", "2026-11-19 00:00:00+00"],
        # live-feed queries and a replay selection (March 2026, outside the 720 h window)
        ["4", "usgs_feed", "live", "2026-03-10 08:05:00+00", "ok", "250", "1", "", ""],
        ["5", "usgs_feed", "live", "2026-03-10 09:05:00+00", "not_modified", "90", "1", "", ""],
        ["6", "usgs_feed", "live", "2026-03-10 10:05:00+00", "timeout", "", "3", "", ""],
        ["7", "usgs_feed", "live", "2026-03-10 11:05:00+00", "ok", "300", "2", "", ""],
        ["8", "usgs_catalog", "replay_selection", "2026-03-11 00:00:00+00", "ok", "500", "1",
         "2026-03-01 00:00:00+00", "2026-03-10 00:00:00+00"],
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
