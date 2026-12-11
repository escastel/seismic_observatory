"""Shared constants of the snapshot contract (spec 018, data-model sections 1 and 2).

Single source for the tables, their columns and types, the archive entries and the schema
version, so that the generator, the verifier and the embedded engine cannot drift apart.
No imports: it must load anywhere (Colab, the jupyter container, tests).
"""

SCHEMA_VERSION = 2  # 2 (spec 019): event_current gains latitude, longitude and place

# Table -> ordered (column, PostgreSQL type). The CSV header must be exactly these names, in order.
TABLES = {
    "event_current": (
        ("event_id", "text NOT NULL"),
        ("source", "text NOT NULL"),
        ("event_time", "timestamptz NOT NULL"),
        ("magnitude", "double precision"),
        ("mag_type", "text"),
        ("depth_km", "double precision"),
        ("country_id", "text"),
        ("quality_flags", "text[] NOT NULL"),
        ("first_ingested_at", "timestamptz NOT NULL"),
        ("latitude", "double precision NOT NULL"),  # in [-90, 90]
        ("longitude", "double precision NOT NULL"),  # in [-180, 180]
        ("place", "text"),  # as in the database, UTF-8; empty when missing
    ),
    "event_version": (
        ("event_id", "text NOT NULL"),
    ),
    "extraction": (
        ("extraction_id", "bigint NOT NULL"),
        ("source", "text NOT NULL"),
        ("purpose", "text NOT NULL"),
        ("requested_at", "timestamptz NOT NULL"),
        ("outcome", "text NOT NULL"),
        ("duration_ms", "integer"),
        ("attempt_count", "smallint NOT NULL"),
        ("window_start", "timestamptz"),
        ("window_end", "timestamptz"),
    ),
    "quarantine": (
        ("is_synthetic", "boolean NOT NULL"),
        ("quarantined_at", "timestamptz NOT NULL"),
    ),
    "dim_country": (
        ("country_id", "text NOT NULL"),
        ("name_es", "text NOT NULL"),
    ),
}

MANIFEST_ENTRY = "manifest.json"
EXPECTED_ENTRY = "expected.json"
CSV_ENTRIES = tuple(f"{table}.csv" for table in TABLES)
ENTRY_NAMES = (MANIFEST_ENTRY, EXPECTED_ENTRY) + CSV_ENTRIES

# Names of the optional session variables read by db/queries/dashboard.sql (contract of the
# parameters, "Variables de sesión"). Anything else is rejected.
SETTING_NAMES = (
    "window_hours",
    "window_end",
    "min_mag",
    "country",
    "sel_start",
    "sel_end",
    "mag_lo",
    "mag_hi",
)


def column_names(table):
    """Ordered column names of a snapshot table."""
    return [name for name, _ in TABLES[table]]
