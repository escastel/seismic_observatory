# Experiment B (spec 018 plan): embedded real PostgreSQL (pgserver) + dashboard.sql UNCHANGED.
# The reference time is a fake now() in a schema placed before pg_catalog in the search_path.
import json
import os
import resource
import tempfile
import time

import psycopg
import pgserver

from common import load_queries, norm, report

SNAP = "/snap"
t0 = time.perf_counter()
ref = open(f"{SNAP}/ref.txt").read().strip()
expected = json.load(open(f"{SNAP}/expected.json"))

pgdata = tempfile.mkdtemp(prefix="pgdata_")
srv = pgserver.get_server(pgdata)
t_start = time.perf_counter() - t0
uri = srv.get_uri()
print("whoami uid", os.getuid(), "| server up in %.1fs" % t_start)

DDL = """
CREATE SCHEMA core;
CREATE TABLE core.event_current (event_id text, source text, event_time timestamptz, magnitude double precision,
  mag_type text, depth_km double precision, country_id text, quality_flags text[], first_ingested_at timestamptz);
CREATE TABLE core.event_version (event_id text);
CREATE TABLE core.extraction (extraction_id bigint, source text, purpose text, requested_at timestamptz, outcome text,
  duration_ms integer, attempt_count smallint);
CREATE TABLE core.quarantine (is_synthetic boolean, quarantined_at timestamptz);
CREATE TABLE core.dim_country (country_id text, name_es text);
CREATE SCHEMA snap;
"""
conn = psycopg.connect(uri, autocommit=True)
conn.execute(DDL)
t1 = time.perf_counter()
for tbl in ("event_current", "event_version", "extraction", "quarantine", "dim_country"):
    with open(f"{SNAP}/{tbl}.csv", "rb") as fh, conn.cursor().copy(f"COPY core.{tbl} FROM STDIN WITH CSV HEADER") as cp:
        while block := fh.read(1 << 20):
            cp.write(block)
conn.execute("ANALYZE")
print("load %.2fs" % (time.perf_counter() - t1))
conn.execute(f"CREATE FUNCTION snap.now() RETURNS timestamptz LANGUAGE sql STABLE AS $$ SELECT timestamptz '{ref}' $$")
conn.execute("SET search_path = snap, pg_catalog")

actual, errors = {}, {}
t2 = time.perf_counter()
for name, sql in load_queries().items():
    try:
        cur = conn.execute(sql)
        cols = [c.name for c in cur.description]
        actual[name] = [{c: norm(v) for c, v in zip(cols, r)} for r in cur.fetchall()]
    except Exception as exc:  # noqa: BLE001
        errors[name] = exc
print("19 queries %.2fs" % (time.perf_counter() - t2))
print("fake now() visible:", conn.execute("SELECT now()").fetchone()[0])
report(expected, actual, errors)
print("total %.1fs, peak RSS python %d MiB" % (time.perf_counter() - t0, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024))
