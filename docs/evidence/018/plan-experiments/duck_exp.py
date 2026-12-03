# Experiment A (spec 018 plan): DuckDB running dashboard.sql. now() is replaced by the reference literal.
import json
import re
import time

import duckdb

from common import load_queries, norm, report

SNAP = "/snap"
ref = open(f"{SNAP}/ref.txt").read().strip()
expected = json.load(open(f"{SNAP}/expected.json"))
con = duckdb.connect()
con.execute("SET TimeZone='UTC'")
con.execute("CREATE SCHEMA core")
con.execute(f"""CREATE TABLE core.event_current AS SELECT event_id, source, event_time::TIMESTAMPTZ AS event_time, magnitude,
  mag_type, depth_km, country_id,
  CASE WHEN quality_flags = '{{}}' THEN []::VARCHAR[] ELSE string_split(trim(quality_flags, '{{}}'), ',') END AS quality_flags,
  first_ingested_at::TIMESTAMPTZ AS first_ingested_at
  FROM read_csv('{SNAP}/event_current.csv', header=true, all_varchar=false, types={{'quality_flags':'VARCHAR'}})""")
con.execute(f"CREATE TABLE core.event_version AS SELECT * FROM read_csv('{SNAP}/event_version.csv')")
con.execute(f"CREATE TABLE core.extraction AS SELECT * FROM read_csv('{SNAP}/extraction.csv')")
con.execute(f"CREATE TABLE core.quarantine AS SELECT * FROM read_csv('{SNAP}/quarantine.csv')")
con.execute(f"CREATE TABLE core.dim_country AS SELECT * FROM read_csv('{SNAP}/dim_country.csv')")

# Try first to shadow now() with a macro (no SQL rewrite); fall back to a literal substitution.
mode = "macro"
try:
    con.execute(f"CREATE OR REPLACE MACRO main.now() AS TIMESTAMPTZ '{ref}'")
    probe = con.execute("SELECT now()").fetchone()[0]
    if str(probe).startswith(ref[:10]) and "21:11:00" in str(probe):
        print("macro now() works:", probe)
    else:
        mode = "literal"
        print("macro did NOT shadow the builtin now():", probe)
except Exception as exc:  # noqa: BLE001
    mode = "literal"
    print("macro failed:", str(exc)[:120])

actual, errors = {}, {}
t = time.perf_counter()
for name, sql in load_queries().items():
    if mode == "literal":
        sql = sql.replace("now()", f"TIMESTAMPTZ '{ref}'")
    try:
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        actual[name] = [{c: norm(v) for c, v in zip(cols, r)} for r in cur.fetchall()]
    except Exception as exc:  # noqa: BLE001
        errors[name] = exc
print("mode", mode, "| %.2fs" % (time.perf_counter() - t))
report(expected, actual, errors)
