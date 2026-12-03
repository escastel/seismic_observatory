# Experiment E (spec 018 plan): which UTC days have homogeneous coverage of magnitudes < 4?
# The live feed only looks back 24 h, so an event at time t is captured only if some successful live query
# happened in [t, t + 24 h]. A day D is uncovered when a gap between consecutive successful queries
# (a, b) longer than 24 h hides some event time of D: a < D + 24 h AND b - 24 h > D.
import tempfile

import pgserver
import psycopg

SNAP = "/snap"
ref = open(f"{SNAP}/ref.txt").read().strip()
srv = pgserver.get_server(tempfile.mkdtemp(prefix="pgdata_"))
conn = psycopg.connect(srv.get_uri(), autocommit=True)
conn.execute("""CREATE SCHEMA core;
CREATE TABLE core.extraction (extraction_id bigint, source text, purpose text, requested_at timestamptz, outcome text,
  duration_ms integer, attempt_count smallint);
CREATE TABLE core.event_current (event_id text, source text, event_time timestamptz, magnitude double precision,
  mag_type text, depth_km double precision, country_id text, quality_flags text[], first_ingested_at timestamptz);""")
for tbl in ("extraction", "event_current"):
    with open(f"{SNAP}/{tbl}.csv", "rb") as fh, conn.cursor().copy(f"COPY core.{tbl} FROM STDIN WITH CSV HEADER") as cp:
        cp.write(fh.read())

SQL = f"""
WITH q AS (
    SELECT requested_at AS t FROM core.extraction
    WHERE source = 'usgs_feed' AND purpose = 'live' AND outcome IN ('ok', 'not_modified')
),
g AS (
    SELECT lag(t) OVER (ORDER BY t) AS a, t AS b FROM q
    UNION ALL SELECT NULL, min(t) FROM q                        -- before the first query
    UNION ALL SELECT max(t), timestamptz '{ref}' + interval '24 hours' FROM q   -- after the last query
),
big AS (SELECT coalesce(a, timestamptz '2000-01-01') AS a, b FROM g WHERE a IS NULL OR b - a > interval '24 hours'),
days AS (SELECT gs::date AS day FROM generate_series(timestamptz '2026-11-10', timestamptz '{ref}', interval '1 day') gs),
ev AS (
    SELECT (event_time AT TIME ZONE 'UTC')::date AS day,
           count(*) FILTER (WHERE magnitude < 4) AS low_events,
           count(*) FILTER (WHERE magnitude >= 4) AS m4_events,
           count(*) FILTER (WHERE source = 'usgs_feed') AS feed_events
    FROM core.event_current GROUP BY 1
)
SELECT d.day,
       NOT EXISTS (SELECT 1 FROM big WHERE big.a < d.day + interval '24 hours' AND big.b - interval '24 hours' > d.day) AS low_mag_covered,
       coalesce(ev.low_events, 0) AS low_events, coalesce(ev.m4_events, 0) AS m4_events, coalesce(ev.feed_events, 0) AS feed_events
FROM days d LEFT JOIN ev ON ev.day = d.day ORDER BY d.day
"""
rows = conn.execute(SQL).fetchall()
print("day        covered  M<4  M>=4  feed")
for day, cov, low, m4, feed in rows:
    print(f"{day}  {'yes' if cov else 'NO ':3}     {low:4} {m4:4} {feed:5}")
