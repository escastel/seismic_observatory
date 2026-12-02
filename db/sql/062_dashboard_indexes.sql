-- Secondary indexes of the dashboard queries (spec 017, US6, research.md R10).
-- Not a template: core.extraction exists only in core.
--
-- Only indexes whose query was at least 2 times faster (median) with 1 000 000
-- synthetic events survive, the same rule as 060_indexes.sql. Measurement:
-- docs/evidence/017/dashboard-benchmark.md, by tests/benchmark/dashboard_benchmark.py.
-- IF NOT EXISTS: also applied to an existing database with
--   db/sql/apply.sh <database> 062_dashboard_indexes.sql

-- Live feed queries of a window (pipeline-* queries of db/queries/dashboard.sql):
--   WHERE source = 'usgs_feed' AND purpose = 'live'
--     AND requested_at >= $1 AND requested_at < $2
-- Measured with 1M rows: pipeline-cycles x597, pipeline-retries x336,
-- pipeline-request-duration x295, pipeline-failures x155, pipeline-cycles-hourly x21;
-- 39 MiB. The partial extraction_last_ok_feed_idx of 060 stays for last_ingestion.
CREATE INDEX IF NOT EXISTS extraction_source_purpose_requested_at_idx
    ON core.extraction (source, purpose, requested_at);
