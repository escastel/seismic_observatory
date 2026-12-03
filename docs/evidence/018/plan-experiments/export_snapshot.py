# Throwaway experiment for spec 018 (plan phase). Runs INSIDE the jupyter container, read only.
# One REPEATABLE READ READ ONLY transaction: reference time, the 5 projections the 19 queries read,
# and the 19 results evaluated with the real now() (that is the parity "truth").
import csv
import datetime as dt
import decimal
import io
import json
import os
import re

import psycopg

OUT = "/tmp/snap"
os.makedirs(OUT, exist_ok=True)
conn = psycopg.connect(host=os.environ["DB_HOST"], port=os.environ["DB_PORT"], dbname=os.environ["POSTGRES_DB"],
                       user="observatory_reader", password=os.environ["DB_READER_PASSWORD"], connect_timeout=10)
conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
conn.read_only = True

REAL = "NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))"
PROJECTIONS = {
    "event_current": f"SELECT e.event_id, e.source, e.event_time, e.magnitude, e.mag_type, e.depth_km, e.country_id, "
                     f"e.quality_flags, e.first_ingested_at FROM core.event_current e WHERE {REAL}",
    "event_version": f"SELECT v.event_id FROM core.event_version v JOIN core.event_current e USING (event_id) WHERE {REAL}",
    "extraction": "SELECT x.extraction_id, x.source, x.purpose, x.requested_at, x.outcome, x.duration_ms, x.attempt_count "
                  "FROM core.extraction x",
    "quarantine": "SELECT q.is_synthetic, q.quarantined_at FROM core.quarantine q WHERE NOT q.is_synthetic",
    "dim_country": "SELECT d.country_id, d.name_es FROM core.dim_country d",
}


def norm(v):
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, dt.datetime):
        return v.astimezone(dt.timezone.utc).isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


with conn.transaction():
    ref = conn.execute("SELECT now()").fetchone()[0]
    open(f"{OUT}/ref.txt", "w").write(ref.astimezone(dt.timezone.utc).isoformat())
    for name, sql in PROJECTIONS.items():
        with open(f"{OUT}/{name}.csv", "wb") as fh, conn.cursor().copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as cp:
            for block in cp:
                fh.write(bytes(block))
    text = open("/queries/dashboard.sql", encoding="utf-8").read()
    expected = {}
    for part in re.split(r"^-- name: ", text, flags=re.MULTILINE)[1:]:
        slug, _, body = part.partition("\n")
        cur = conn.execute(body)
        cols = [c.name for c in cur.description]
        expected[slug.strip()] = [{c: norm(v) for c, v in zip(cols, r)} for r in cur.fetchall()]
    json.dump(expected, open(f"{OUT}/expected.json", "w"), indent=1, ensure_ascii=False)
    counts = {n: conn.execute(f"SELECT count(*) FROM ({s}) t").fetchone()[0] for n, s in PROJECTIONS.items()}
print("ref", ref, counts)
print({k: len(v) for k, v in expected.items()})
