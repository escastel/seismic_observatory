"""The embedded engine against a real PostgreSQL (pgserver), spec 018 (T014).

Run inside the `tests` container (root). Snapshots come from support.py; nothing here touches the
project database.
"""

import datetime as dt
import json

import psycopg
import pytest

from dashboard import engine
from dashboard.schema import EXPECTED_ENTRY
from tests.dashboard import support

REFERENCE = dt.datetime.fromisoformat(support.REFERENCE_TIME)


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    """A valid example snapshot, built once (starts the embedded server)."""
    return support.build_snapshot(tmp_path_factory.mktemp("good"))


@pytest.fixture(scope="module")
def eng(good):
    opened = engine.open_snapshot(good, support.QUERIES_PATH)
    yield opened
    opened.close()


def _value(columns, rows, column):
    return rows[0][columns.index(column)]


# --- start, selfcheck and parameterised queries ----------------------------------------------

def test_engine_starts_and_passes_selfcheck(eng):
    assert len(eng.queries) == 22
    eng.selfcheck()


def test_query_without_settings_counts_the_sample(eng):
    columns, rows = eng.run("phenomenon-summary")
    assert _value(columns, rows, "events") == 3
    assert _value(columns, rows, "events_m4") == 1


def test_query_answers_with_parameters(eng):
    columns, rows = eng.run("phenomenon-summary", {"min_mag": 4.0})
    assert _value(columns, rows, "events") == 1
    columns, rows = eng.run("phenomenon-summary", {"country": "PT"})
    assert _value(columns, rows, "events") == 1
    columns, rows = eng.run("phenomenon-summary", {"country": "PT", "min_mag": 4.0})
    assert _value(columns, rows, "events") == 0


def test_parameters_do_not_leak_between_interactions(eng):
    eng.run("phenomenon-summary", {"country": "PT"})
    columns, rows = eng.run("phenomenon-summary")
    assert _value(columns, rows, "events") == 3


# --- selfcheck detects a changed figure ------------------------------------------------------

def test_selfcheck_fails_with_altered_expected(good, tmp_path):
    entries = support.read_entries(good)
    expected = json.loads(entries[EXPECTED_ENTRY])
    expected["phenomenon-summary"][0]["events"] += 5
    entries[EXPECTED_ENTRY] = json.dumps(expected).encode("utf-8")
    altered = support.write_archive(tmp_path / "altered.tar.gz", entries)
    opened = engine.open_snapshot(altered, support.QUERIES_PATH)
    try:
        with pytest.raises(engine.EngineError) as info:
            opened.selfcheck()
    finally:
        opened.close()
    message = str(info.value)
    assert message.startswith("La consulta phenomenon-summary no da el resultado esperado")
    assert "fila 1" in message and "columna events" in message


# --- Python version check --------------------------------------------------------------------

@pytest.mark.parametrize("version", [(3, 9), (2, 7)])
def test_python_version_below_the_minimum_is_rejected(version):
    with pytest.raises(engine.EngineError) as info:
        engine.check_python(version)
    message = str(info.value)
    assert "3.10 o superior" in message
    assert f"{version[0]}.{version[1]}" in message


@pytest.mark.parametrize("version", [(3, 10), (3, 11), (3, 12), (3, 13), (3, 14)])
def test_python_version_from_the_minimum_is_accepted(version):
    engine.check_python(version)


@pytest.mark.parametrize("version, helper", [((3, 10), False), ((3, 12), False), ((3, 13), True), ((3, 14), True)])
def test_newer_pythons_use_the_helper_interpreter(version, helper):
    """pgserver has no wheels for 3.13+ (Colab): the server then runs in a helper 3.12."""
    assert engine.uses_helper_python(version) is helper


def test_helper_requirements_are_pinned():
    assert all("==" in requirement for requirement in engine.HELPER_REQUIREMENTS)
    assert engine.HELPER_REQUIREMENTS[0].startswith("pgserver==")


# --- read-only connections and the reference clock -------------------------------------------

def test_connections_are_read_only(eng):
    with eng.connect() as conn:
        # Even if the transaction were switched to read-write, the role has no write privileges.
        conn.execute("SET TRANSACTION READ WRITE")
        assert conn.execute("SELECT current_user").fetchone()[0] == engine.READER_ROLE
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("INSERT INTO core.dim_country (country_id, name_es) VALUES ('XX', 'Nada')")


def test_writes_are_refused_by_default(eng):
    with eng.connect() as conn:
        with pytest.raises(psycopg.errors.DatabaseError):
            conn.execute("INSERT INTO core.dim_country (country_id, name_es) VALUES ('XX', 'Nada')")
    with eng.connect() as conn:
        with pytest.raises(psycopg.errors.DatabaseError):
            conn.execute("CREATE TABLE core.intruder (x integer)")


def test_now_is_the_reference_time(eng):
    with eng.connect() as conn:
        assert conn.execute("SELECT now()").fetchone()[0] == REFERENCE
        assert conn.execute("SELECT date_trunc('hour', now())").fetchone()[0] == REFERENCE


def test_other_time_sources_give_another_time(eng):
    """Proves the checks above can tell now() from any other clock: CURRENT_TIMESTAMP is the real one."""
    with eng.connect() as conn:
        real = conn.execute("SELECT CURRENT_TIMESTAMP").fetchone()[0]
        assert real != REFERENCE
        assert abs(real - REFERENCE) > dt.timedelta(minutes=1)
        assert conn.execute("SELECT pg_catalog.now()").fetchone()[0] != REFERENCE
