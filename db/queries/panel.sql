-- Consultas del panel de datos y de calidad de la spec 021 (páginas Streamlit de la instantánea).
-- Contrato: specs/021-streamlit-pages/contracts/panel-queries.md. Las pruebas en
-- tests/dashboard/test_panel_queries.py las comparan con un recuento independiente hecho en Python.
--
-- Van aparte de dashboard.sql y de delivery.sql a propósito: son consultas de calidad y de
-- procedencia, con filas por día y por campo, que no forman parte de las métricas del cuadro de mando.
--
-- Cada consulta va precedida de su comentario de nombre, de una línea con su denominador y de otra con
-- los modos en que se ejecuta (base: la base del observatorio; instantánea: el motor embebido de la
-- spec 018 sobre la instantánea pública).
-- Ejecución: psql -f db/queries/panel.sql  (o copiar una consulta concreta).
-- Sin parámetros, sin SET, tablas calificadas con core. Nunca se lee replay.
-- Solo usan columnas que lleva la instantánea v2 (dashboard/schema.py).
--
-- Reglas comunes:
--   * Evento real: ni el prefijo 'synthetic-' en event_id ni la marca 'synthetic' en quality_flags
--     (la misma regla que la API y la instantánea).
--   * Desde el 1 de enero de 2024 (UTC) en todo lo que va por día de ocurrencia (event_time).
--   * Día UTC: (instante AT TIME ZONE 'UTC')::date, para event_time, requested_at, first_ingested_at
--     y quarantined_at.
--   * Un valor vacío de texto (mag_type, country_id) cuenta como ausente: '' equivale a NULL.

-- name: panel-quality-daily
-- Denominador: eventos reales por día UTC desde 2024-01-01 (días sin eventos no aparecen; el panel rellena con 0).
-- Modos: instantánea (y base).
WITH ev AS (
    SELECT e.event_id, e.source, e.event_time, e.magnitude, e.depth_km, e.quality_flags
    FROM core.event_current e
    WHERE NOT starts_with(e.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (e.quality_flags))
      AND e.event_time >= timestamptz '2024-01-01 00:00:00+00'
),
nv AS (
    SELECT v.event_id, count(*) AS versions
    FROM core.event_version v
    GROUP BY v.event_id
)
SELECT (ev.event_time AT TIME ZONE 'UTC')::date AS day,
       count(*) FILTER (WHERE ev.magnitude >= 4) AS events_m4,
       count(*) FILTER (WHERE ev.magnitude >= 4 AND ev.depth_km = 10) AS depth10_m4,
       count(*) FILTER (WHERE ev.source = 'usgs_feed') AS feed_events,
       count(*) FILTER (WHERE ev.source = 'usgs_feed' AND coalesce(nv.versions, 0) > 1) AS feed_revised,
       count(*) FILTER (WHERE ev.source = 'usgs_feed' AND ev.depth_km < 0) AS feed_negative_depth,
       count(*) FILTER (WHERE ev.source = 'usgs_feed' AND ev.depth_km < 0
                        AND 'negative_depth' = ANY (ev.quality_flags)) AS feed_negative_flagged
FROM ev
LEFT JOIN nv ON nv.event_id = ev.event_id
GROUP BY 1
ORDER BY 1;

-- name: panel-mag-types-daily
-- Denominador: eventos reales con M ≥ 4 por día UTC desde 2024-01-01 y tipo de magnitud (vacío → '(sin tipo)').
-- Modos: instantánea (y base).
WITH ev AS (
    SELECT e.event_time, e.magnitude, e.mag_type
    FROM core.event_current e
    WHERE NOT starts_with(e.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (e.quality_flags))
      AND e.event_time >= timestamptz '2024-01-01 00:00:00+00'
)
SELECT (ev.event_time AT TIME ZONE 'UTC')::date AS day,
       coalesce(nullif(ev.mag_type, ''), '(sin tipo)') AS mag_type,
       count(*) AS events
FROM ev
WHERE ev.magnitude >= 4
GROUP BY 1, 2
ORDER BY 1, 2;

-- name: panel-quarantine-daily
-- Denominador: entradas de cuarentena reales (NOT is_synthetic) por día UTC de quarantined_at.
-- Modos: instantánea (y base).
SELECT (q.quarantined_at AT TIME ZONE 'UTC')::date AS day,
       count(*) AS entries
FROM core.quarantine q
WHERE NOT q.is_synthetic
GROUP BY 1
ORDER BY 1;

-- name: panel-profile
-- Denominador: todos los eventos reales de la instantánea (todas las magnitudes y orígenes); una fila por campo.
-- Modos: instantánea (y base). Las anomalías de cada campo van en anomaly_count y anomaly_label.
WITH ev AS (
    SELECT e.*
    FROM core.event_current e
    WHERE NOT starts_with(e.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (e.quality_flags))
),
nv AS (
    SELECT v.event_id, count(*) AS versions
    FROM core.event_version v
    GROUP BY v.event_id
),
types AS (
    SELECT a.attname::text AS field,
           CASE format_type(a.atttypid, a.atttypmod)
                WHEN 'text' THEN 'texto'
                WHEN 'timestamp with time zone' THEN 'fecha UTC'
                WHEN 'double precision' THEN 'decimal'
                ELSE format_type(a.atttypid, a.atttypmod)
           END AS data_type
    FROM pg_attribute a
    WHERE a.attrelid = 'core.event_current'::regclass
      AND a.attnum > 0
      AND NOT a.attisdropped
),
fields AS (
    SELECT 'event_id'::text AS field, 1 AS sort_order,
           count(*) AS total,
           count(*) FILTER (WHERE ev.event_id IS NULL OR ev.event_id = '') AS missing,
           min(ev.event_id COLLATE "C")::text AS min_text,
           max(ev.event_id COLLATE "C")::text AS max_text,
           count(DISTINCT ev.event_id) AS distinct_values,
           count(*) FILTER (WHERE coalesce(nv.versions, 0) > 1) AS anomaly_count,
           'eventos con más de una versión (revisados)'::text AS anomaly_label
    FROM ev
    LEFT JOIN nv ON nv.event_id = ev.event_id
    UNION ALL
    SELECT 'event_time'::text, 2,
           count(*),
           count(*) FILTER (WHERE ev.event_time IS NULL),
           to_char(min(ev.event_time) AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
           to_char(max(ev.event_time) AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
           count(DISTINCT ev.event_time),
           0::bigint,
           NULL::text
    FROM ev
    UNION ALL
    SELECT 'magnitude'::text, 3,
           count(*),
           count(*) FILTER (WHERE ev.magnitude IS NULL),
           min(ev.magnitude)::text,
           max(ev.magnitude)::text,
           count(DISTINCT ev.magnitude),
           count(*) FILTER (WHERE ev.magnitude < 0),
           'magnitud negativa'::text
    FROM ev
    UNION ALL
    SELECT 'mag_type'::text, 4,
           count(*),
           count(*) FILTER (WHERE coalesce(ev.mag_type, '') = ''),
           min(nullif(ev.mag_type, '') COLLATE "C")::text,
           max(nullif(ev.mag_type, '') COLLATE "C")::text,
           count(DISTINCT nullif(ev.mag_type, '')),
           count(*) FILTER (WHERE coalesce(ev.mag_type, '') = ''),
           'sin tipo de magnitud (escalas distintas en distinct_values)'::text
    FROM ev
    UNION ALL
    SELECT 'depth_km'::text, 5,
           count(*),
           count(*) FILTER (WHERE ev.depth_km IS NULL),
           min(ev.depth_km)::text,
           max(ev.depth_km)::text,
           count(DISTINCT ev.depth_km),
           count(*) FILTER (WHERE ev.depth_km < 0 OR ev.depth_km = 10),
           'profundidad negativa o de exactamente 10 km'::text
    FROM ev
    UNION ALL
    SELECT 'latitude'::text, 6,
           count(*),
           count(*) FILTER (WHERE ev.latitude IS NULL),
           min(ev.latitude)::text,
           max(ev.latitude)::text,
           count(DISTINCT ev.latitude),
           count(*) FILTER (WHERE ev.latitude < -90 OR ev.latitude > 90),
           'fuera de ±90'::text
    FROM ev
    UNION ALL
    SELECT 'longitude'::text, 7,
           count(*),
           count(*) FILTER (WHERE ev.longitude IS NULL),
           min(ev.longitude)::text,
           max(ev.longitude)::text,
           count(DISTINCT ev.longitude),
           count(*) FILTER (WHERE ev.longitude < -180 OR ev.longitude > 180),
           'fuera de ±180'::text
    FROM ev
    UNION ALL
    SELECT 'country_id'::text, 8,
           count(*),
           count(*) FILTER (WHERE coalesce(ev.country_id, '') = ''),
           min(nullif(ev.country_id, '') COLLATE "C")::text,
           max(nullif(ev.country_id, '') COLLATE "C")::text,
           count(DISTINCT nullif(ev.country_id, '')),
           count(*) FILTER (WHERE coalesce(ev.country_id, '') = ''),
           'sin país'::text
    FROM ev
)
SELECT f.field,
       f.sort_order,
       t.data_type,
       f.total,
       f.missing,
       f.min_text,
       f.max_text,
       f.distinct_values,
       f.anomaly_count,
       f.anomaly_label
FROM fields f
JOIN types t ON t.field = f.field
ORDER BY f.sort_order;

-- name: panel-profile-totals
-- Denominador: eventos reales y sus versiones (una fila).
-- Modos: instantánea (y base). duplicated_ids se espera 0: count(*) − count(DISTINCT event_id) en el estado actual.
WITH ev AS (
    SELECT e.*
    FROM core.event_current e
    WHERE NOT starts_with(e.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (e.quality_flags))
),
nv AS (
    SELECT v.event_id, count(*) AS versions
    FROM core.event_version v
    GROUP BY v.event_id
)
SELECT count(*) AS events,
       (SELECT count(*) FROM core.event_version v JOIN ev ON ev.event_id = v.event_id) AS versions,
       count(*) - count(DISTINCT ev.event_id) AS duplicated_ids,
       count(*) FILTER (WHERE coalesce(nv.versions, 0) > 1) AS revised_events,
       count(*) FILTER (WHERE ev.depth_km < 0) AS negative_depth,
       count(*) FILTER (WHERE ev.depth_km < 0 AND 'negative_depth' = ANY (ev.quality_flags)) AS negative_depth_flagged,
       count(*) FILTER (WHERE ev.depth_km = 10) AS depth10,
       count(*) FILTER (WHERE coalesce(ev.country_id, '') = '') AS no_country,
       count(*) FILTER (WHERE ev.magnitude IS NULL) AS no_magnitude,
       count(*) FILTER (WHERE ev.magnitude < 0) AS negative_magnitude,
       count(DISTINCT nullif(ev.mag_type, '')) AS mag_types
FROM ev
LEFT JOIN nv ON nv.event_id = ev.event_id;

-- name: panel-extractions-daily
-- Denominador: consultas a USGS registradas, por día UTC de requested_at, origen y propósito, sin replay_selection.
-- Modos: instantánea (y base).
SELECT (x.requested_at AT TIME ZONE 'UTC')::date AS day,
       x.source,
       x.purpose,
       count(*) AS requests,
       count(*) FILTER (WHERE x.outcome IN ('ok', 'not_modified')) AS succeeded,
       count(*) FILTER (WHERE x.outcome NOT IN ('ok', 'not_modified')) AS failed,
       count(*) FILTER (WHERE x.attempt_count > 1) AS retried,
       sum(x.duration_ms) AS duration_ms_sum,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY x.duration_ms) AS duration_ms_median,
       count(*) FILTER (WHERE x.duration_ms IS NULL) AS no_duration
FROM core.extraction x
WHERE x.purpose <> 'replay_selection'
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;

-- name: panel-ingestion-daily
-- Denominador: eventos reales por día UTC de first_ingested_at y origen.
-- Modos: instantánea (y base).
SELECT (e.first_ingested_at AT TIME ZONE 'UTC')::date AS day,
       e.source,
       count(*) AS events
FROM core.event_current e
WHERE NOT starts_with(e.event_id, 'synthetic-')
  AND NOT ('synthetic' = ANY (e.quality_flags))
GROUP BY 1, 2
ORDER BY 1, 2;

-- name: panel-pipeline-totals
-- Denominador: totales de la instantánea (una fila): consultas sin replay_selection, eventos y versiones reales,
-- entradas de cuarentena reales.
-- Modos: instantánea (y base).
WITH ev AS (
    SELECT e.event_id
    FROM core.event_current e
    WHERE NOT starts_with(e.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (e.quality_flags))
)
SELECT (SELECT count(*) FROM core.extraction x WHERE x.purpose <> 'replay_selection') AS requests,
       (SELECT min(x.requested_at) FROM core.extraction x WHERE x.purpose <> 'replay_selection') AS first_request,
       (SELECT max(x.requested_at) FROM core.extraction x WHERE x.purpose <> 'replay_selection') AS last_request,
       (SELECT count(*) FROM ev) AS events,
       (SELECT count(*) FROM core.event_version v JOIN ev ON ev.event_id = v.event_id) AS versions,
       (SELECT count(*) FROM core.quarantine q WHERE NOT q.is_synthetic) AS quarantine;
