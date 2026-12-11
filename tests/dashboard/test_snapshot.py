"""Snapshot generation, verification (steps 1 to 6) and download (spec 018, contracts/snapshot-format.md).

No project database: archives are built in memory (support.py) and, for generate(), a private
embedded server plays the source database.
"""

import json
import shutil

import psycopg
import pytest

from dashboard import __main__ as cli
from dashboard import engine, snapshot
from dashboard.schema import EXPECTED_ENTRY, MANIFEST_ENTRY, TABLES
from tests.dashboard import support


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    """A valid example snapshot, built once per module (starts the embedded server)."""
    return support.build_snapshot(tmp_path_factory.mktemp("good"))


@pytest.fixture
def mutate(good, tmp_path):
    """mutate(fn) copies the valid entries, lets fn change them, writes a new archive and returns its path."""
    counter = iter(range(1000))

    def _mutate(fn, extra_members=()):
        entries = support.read_entries(good)
        fn(entries)
        return support.write_archive(tmp_path / f"s{next(counter)}.tar.gz", entries, extra_members)

    return _mutate


def fails(archive, message, manifest=None):
    with pytest.raises(snapshot.SnapshotError) as info:
        snapshot.verify(archive, manifest)
    assert str(info.value) == message


# --- verify: the table of the contract, one case per failure ---------------------------------

def test_valid_snapshot_verifies_and_passes_selfcheck(good):
    inner = snapshot.verify(good, support.public_manifest(good))
    assert inner["schema_version"] == 2
    eng = engine.open_snapshot(good, support.QUERIES_PATH)
    try:
        eng.selfcheck()
    finally:
        eng.close()


def test_step1_altered_archive_changes_fingerprint(good, tmp_path):
    public = support.public_manifest(good)
    altered = tmp_path / "altered.tar.gz"
    shutil.copy(good, altered)
    with open(altered, "ab") as handle:
        handle.write(b"x")
    fails(altered, snapshot.MSG_CORRUPT, public)


def test_step1_wrong_fingerprint_in_manifest(good):
    public = support.public_manifest(good)
    public["archive"]["sha256"] = "0" * 64
    fails(good, "La instantánea está corrupta o incompleta (la huella no coincide)", public)


def test_step1_unreadable_archive(tmp_path):
    broken = tmp_path / "broken.tar.gz"
    broken.write_bytes(b"not a gzip at all")
    fails(broken, snapshot.MSG_CORRUPT)


def test_step2_extra_entry(mutate):
    fails(mutate(lambda e: e.update({"extra.txt": b"x"})), "El archivo contiene entradas inesperadas")


def test_step2_missing_entry(mutate):
    fails(mutate(lambda e: e.pop("dim_country.csv")), "El archivo contiene entradas inesperadas")


@pytest.mark.parametrize("name", ["../evil.csv", "/etc/evil.csv", "sub/dim_country.csv"])
def test_step2_path_leaving_the_root(mutate, name):
    # Seven entries are present, so only the hostile name can make it fail.
    def swap(entries):
        entries[name] = entries.pop("dim_country.csv")

    fails(mutate(swap), "El archivo contiene entradas inesperadas")


def test_step2_duplicate_entry(mutate):
    fails(mutate(lambda e: None, extra_members=[("dim_country.csv", b"x")]), "El archivo contiene entradas inesperadas")


def test_step3_other_schema_version(mutate):
    def bump(entries):
        entries[MANIFEST_ENTRY] = json.dumps(support.manifest_for(entries, schema_version=3)).encode()

    fails(mutate(bump), "Esta instantánea es de la versión 3 y este cuaderno espera la 2")


def test_step4_extra_column(mutate):
    def add(entries):
        entries["dim_country.csv"] = support.csv_bytes(["country_id", "name_es", "geom"], [["ES", "España", "x"]])

    fails(mutate(add), "La tabla dim_country no tiene las columnas esperadas")


def test_step4_missing_column(mutate):
    def drop(entries):
        entries["quarantine.csv"] = support.csv_bytes(["is_synthetic"], [["f"]])

    fails(mutate(drop), "La tabla quarantine no tiene las columnas esperadas")


def test_step4_columns_out_of_order(mutate):
    def swap(entries):
        entries["dim_country.csv"] = support.csv_bytes(["name_es", "country_id"], [["España", "ES"]])

    fails(mutate(swap), "La tabla dim_country no tiene las columnas esperadas")


def _event_rows(*extra):
    return [*support.SAMPLE_ROWS["event_current"], *extra]


def test_step5_synthetic_by_id_prefix(mutate):
    row = ["synthetic-1", "usgs_feed", "2026-11-20 10:00:00+00", "3", "ml", "5", "ES", "{}", "2026-11-20 10:01:00+00",
           "1", "1", ""]
    entries = support.sample_entries({"event_current": _event_rows(row)})
    fails(mutate(lambda e: e.update(entries)), snapshot.MSG_SYNTHETIC)


def test_step5_synthetic_by_flag(mutate):
    row = ["us0777", "usgs_feed", "2026-11-20 10:00:00+00", "3", "ml", "5", "ES", '{negative_depth,synthetic}',
           "2026-11-20 10:01:00+00", "1", "1", ""]
    entries = support.sample_entries({"event_current": _event_rows(row)})
    fails(mutate(lambda e: e.update(entries)), "La instantánea contiene datos sintéticos")


def test_step5_synthetic_quarantine_row(mutate):
    entries = support.sample_entries({"quarantine": [["t", "2026-11-19 10:00:00+00"]]})
    fails(mutate(lambda e: e.update(entries)), "La instantánea contiene datos sintéticos")


def test_step6_orphan_event_version(mutate):
    entries = support.sample_entries({"event_version": [["us0001"], ["us-missing"]]})
    fails(mutate(lambda e: e.update(entries)), "Referencia rota en event_version")


def test_step6_unknown_country(mutate):
    rows = [list(r) for r in support.SAMPLE_ROWS["event_current"]]
    rows[0][6] = "ZZ"
    entries = support.sample_entries({"event_current": rows})
    fails(mutate(lambda e: e.update(entries)), "Referencia rota en event_current")


def test_failures_are_reported_in_contract_order(mutate):
    """A snapshot that breaks steps 2 and 3 reports step 2."""

    def both(entries):
        entries["extra.txt"] = b"x"
        entries[MANIFEST_ENTRY] = json.dumps(support.manifest_for(entries, schema_version=9)).encode()

    fails(mutate(both), snapshot.MSG_ENTRIES)


# --- command line ----------------------------------------------------------------------------

def test_cli_verify_ok_and_failure(good, mutate, capsys):
    assert cli.main(["snapshot", "verify", str(good)]) == 0
    assert "correcta" in capsys.readouterr().out
    bad = mutate(lambda e: e.update({"extra.txt": b"x"}))
    assert cli.main(["snapshot", "verify", str(bad)]) == 1
    assert snapshot.MSG_ENTRIES in capsys.readouterr().err


# --- download --------------------------------------------------------------------------------

def _serve_dir(good, tmp_path):
    root = tmp_path / "release"
    root.mkdir()
    shutil.copy(good, root / snapshot.ARCHIVE_NAME)
    (root / snapshot.MANIFEST_NAME).write_text(json.dumps(support.public_manifest(good)), encoding="utf-8")
    return root


def test_download_file_url_then_verify(good, tmp_path):
    root = _serve_dir(good, tmp_path)
    archive, manifest = snapshot.download(root.as_uri(), tmp_path / "dest")
    assert archive.read_bytes() == good.read_bytes()
    snapshot.verify(archive, manifest)
    assert snapshot.fetch_manifest(root.as_uri())["archive"]["sha256"] == support.sha256_of(good)


def test_download_uses_environment_variable(good, tmp_path, monkeypatch):
    monkeypatch.setenv(snapshot.BASE_URL_ENV, _serve_dir(good, tmp_path).as_uri())
    archive, _ = snapshot.download(dest_dir=tmp_path / "dest")
    assert archive.exists()


def test_download_missing_resource_gives_clear_message(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(snapshot.SnapshotError) as info:
        snapshot.download(empty.as_uri(), tmp_path / "dest")
    assert str(info.value).startswith("No se pudo descargar la instantánea desde ")


def test_default_base_url_is_the_public_release(monkeypatch):
    monkeypatch.delenv(snapshot.BASE_URL_ENV, raising=False)
    assert snapshot.base_url() == "https://github.com/escastel/seismic_observatory/releases/download/snapshot-v2/"


# --- generate --------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def origin(tmp_path_factory):
    """A private embedded server standing in for the source database, with real and synthetic rows."""
    pgserver = pytest.importorskip("pgserver")
    server = pgserver.get_server(str(tmp_path_factory.mktemp("origin")), cleanup_mode="stop")
    uri = server.get_uri()
    synthetic = ["synthetic-1", "usgs_feed", "2026-11-20 10:00:00+00", "3", "ml", "5", "ES", "{}", "2026-11-20 10:01:00+00",
                 "1", "1", ""]
    flagged = ["us0555", "usgs_feed", "2026-11-20 10:00:00+00", "3", "ml", "5", "ES", "{synthetic}", "2026-11-20 10:01:00+00",
               "1", "1", ""]
    rows = {
        "event_current": [*support.SAMPLE_ROWS["event_current"], synthetic, flagged],
        "event_version": [*support.SAMPLE_ROWS["event_version"], ["synthetic-1"], ["us0555"]],
        "quarantine": [*support.SAMPLE_ROWS["quarantine"], ["t", "2026-11-19 11:00:00+00"]],
    }
    with psycopg.connect(uri, autocommit=True) as conn:
        conn.execute("CREATE SCHEMA core")
        conn.execute("CREATE SCHEMA fixed")
        conn.execute(f"CREATE FUNCTION fixed.now() RETURNS timestamptz LANGUAGE sql STABLE AS "
                     f"$$ SELECT timestamptz '{support.REFERENCE_TIME}' $$")
        for table, columns in TABLES.items():
            conn.execute(f"CREATE TABLE core.{table} ({', '.join(f'{n} {t}' for n, t in columns)})")
        # Columns the snapshot must never carry.
        conn.execute("ALTER TABLE core.event_current ADD COLUMN payload text DEFAULT 'secret'")
        conn.execute("ALTER TABLE core.extraction ADD COLUMN request_url text DEFAULT 'http://x'")
        conn.execute("ALTER TABLE core.quarantine ADD COLUMN raw_text text DEFAULT 'raw'")
        for table in TABLES:
            source = {**support.SAMPLE_ROWS, **rows}[table]
            header = [n for n, _ in TABLES[table]]
            with conn.cursor().copy(f"COPY core.{table} ({', '.join(header)}) FROM STDIN WITH CSV HEADER") as copy:
                copy.write(support.csv_bytes(header, source))
    yield uri
    server.cleanup()


def test_generate_projects_real_data_only_and_matches_expected(origin, tmp_path):
    archive, manifest_path = snapshot.generate(
        lambda: psycopg.connect(origin), tmp_path / "out", support.QUERIES_PATH, now_schema="fixed")
    assert archive.name == snapshot.ARCHIVE_NAME and manifest_path.name == snapshot.MANIFEST_NAME

    entries = support.read_entries(archive)
    assert sorted(entries) == sorted(support.sample_entries() | {MANIFEST_ENTRY: 0, EXPECTED_ENTRY: 0})
    for table in TABLES:  # same rows as the real part of the source, same columns, no extras
        assert entries[f"{table}.csv"] == support.sample_entries()[f"{table}.csv"]
    assert b"secret" not in b"".join(entries.values())

    public = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert public["reference_time"] == support.REFERENCE_TIME
    assert public["query_count"] == 22 and len(json.loads(entries[EXPECTED_ENTRY])) == 22
    assert public["tables"]["event_current"]["rows"] == len(support.SAMPLE_ROWS["event_current"])
    assert public["contains"] == {"synthetic": False, "replay": False}
    assert public["archive"]["sha256"] == support.sha256_of(archive)
    snapshot.verify(archive, manifest_path)

    # Step 7: the embedded engine reproduces the 22 results at the reference time.
    eng = engine.open_snapshot(archive, support.QUERIES_PATH)
    try:
        eng.selfcheck()
    finally:
        eng.close()


def test_generate_does_not_write_to_the_source(origin, tmp_path):
    def count():
        with psycopg.connect(origin) as conn:
            return conn.execute("SELECT (SELECT count(*) FROM core.event_current), (SELECT count(*) FROM core.quarantine)").fetchone()

    before = count()
    snapshot.generate(lambda: psycopg.connect(origin), tmp_path / "out", support.QUERIES_PATH, now_schema="fixed")
    assert count() == before
