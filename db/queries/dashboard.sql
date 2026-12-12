-- Métricas del cuadro de mando (spec 017): la definición única que usan el antiguo cuaderno
-- 02-dashboard (retirado en la spec 020), las pruebas tests/db/test_dashboard_queries.py, el banco
-- tests/benchmark/dashboard_benchmark.py, el panel Streamlit y el motor embebido de la spec 018
-- (y, más adelante, Metabase). La consulta de extracción del cuaderno de entrega (spec 020) está
-- en db/queries/delivery.sql.
-- Contrato: specs/017-notebook-dashboard/contracts/dashboard-queries.md y, para los parámetros
-- dash.*, specs/018-colab-streamlit-dashboard/contracts/dashboard-parameters.md.
-- Reglas comunes: specs/017-notebook-dashboard/data-model.md.
--
-- Cada consulta va precedida de su comentario de nombre, de una línea con su denominador y de
-- otra con su familia, su vista y su objetivo (o por qué no lo tiene).
-- Ejecución: psql -f db/queries/dashboard.sql  (o copiar una consulta concreta).
-- Cada consulta es autosuficiente: sin parámetros obligatorios, sin SET, tablas calificadas con core.
-- Las de la vista 1 leen, además, variables de sesión OPCIONALES dash.* (con current_setting(...,
-- true)): sin definirlas dan exactamente los resultados de la 017 (psql -f, el cuaderno contra la
-- base). Se fijan con set_config('dash.<nombre>', <valor>, true) y siempre como valor enlazado.
--
-- Reglas comunes:
--   * Evento real: ni el prefijo 'synthetic-' en event_id ni la marca 'synthetic' en
--     quality_flags (la misma regla que la API). Nunca se lee replay.
--   * Sin contadores acumulados: todo se calcula de lo almacenado.
--   * Los instantes se alinean en UTC con AT TIME ZONE 'UTC', sin depender de la zona de la
--     sesión. Ventanas con inicio incluido y fin excluido.
--   * Un valor que no existe (denominador cero, media cero) es NULL y 'ND' en *_display.
--   * Los objetivos son literales del CTE cfg, con su origen en target_source; la prueba
--     test_targets_match_default_configuration los compara con compose.yaml.

-- ---------------------------------------------------------------------------------------------
-- Vista 1 · Fenómeno. Periodo por omisión: las 24 horas UTC completas anteriores a la hora en
-- curso. Parametrizable con las variables de sesión dash.* (spec 018, contrato
-- specs/018-colab-streamlit-dashboard/contracts/dashboard-parameters.md); sin ninguna, los
-- resultados son los de la 017. Cada reparto no aplica el filtro de su propia dimensión.
-- ---------------------------------------------------------------------------------------------

-- name: phenomenon-summary
-- Denominador: eventos reales con ocurrencia en el periodo de la vista 1 (y que pasan los filtros dash.* activos); magnitude_null cuenta los que no tienen magnitud sin aplicar filtros de magnitud.
-- Familia: fenómeno. Vista 1. Sin objetivo: un terremoto no está bien ni mal.
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
),
e AS (
    SELECT ev.*,
           ((p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
            AND (p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo)
            AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi)) AS mag_ok
    FROM core.event_current ev
    CROSS JOIN w
    CROSS JOIN p
    WHERE ev.event_time >= w.period_start AND ev.event_time < w.period_end
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)
      AND (p.sel_start IS NULL OR (ev.event_time >= p.sel_start AND ev.event_time < p.sel_end))
)
SELECT w.period_start,
       w.period_end,
       count(e.event_id) FILTER (WHERE e.mag_ok) AS events,
       count(e.event_id) FILTER (WHERE e.mag_ok AND e.magnitude >= 4) AS events_m4,
       count(e.event_id) FILTER (WHERE e.magnitude IS NULL) AS magnitude_null,
       count(e.event_id) FILTER (WHERE e.mag_ok AND e.depth_km IS NULL) AS depth_null,
       count(e.event_id) FILTER (WHERE e.mag_ok AND e.country_id IS NULL) AS no_country,
       round(100.0 * count(e.event_id) FILTER (WHERE e.mag_ok AND e.country_id IS NULL)
             / nullif(count(e.event_id) FILTER (WHERE e.mag_ok), 0), 2) AS no_country_pct,
       max(e.magnitude) FILTER (WHERE e.mag_ok) AS max_magnitude,
       coalesce(replace(to_char(max(e.magnitude) FILTER (WHERE e.mag_ok), 'FM990.0'), '.', ','), 'ND') AS max_magnitude_display
FROM w
LEFT JOIN e ON true
GROUP BY w.period_start, w.period_end;

-- name: phenomenon-vs-2025
-- Denominador: eventos reales de magnitud ≥ 4 del periodo de la vista 1 frente a los de 2025 entre 365 días (también los días sin eventos); el umbral M ≥ 4 es fijo, el país y el intervalo se aplican a los dos periodos y no hay comparación con una selección de ventana.
-- Familia: fenómeno. Vista 1. Sin objetivo: la media de 2025 es una referencia, no una meta; ND si es cero, no disponible con selección de ventana.
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
),
recent AS (
    SELECT count(*) AS n
    FROM core.event_current ev
    CROSS JOIN w
    CROSS JOIN p
    WHERE ev.event_time >= w.period_start AND ev.event_time < w.period_end
      AND ev.magnitude >= 4
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)
      AND (p.sel_start IS NULL OR (ev.event_time >= p.sel_start AND ev.event_time < p.sel_end))
      AND (p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
      AND (p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo)
      AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi)
),
baseline AS (
    SELECT count(*) AS n
    FROM core.event_current ev
    CROSS JOIN p
    WHERE ev.event_time >= timestamptz '2025-01-01 00:00:00+00'
      AND ev.event_time < timestamptz '2026-01-01 00:00:00+00'
      AND ev.magnitude >= 4
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)
      AND (p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
      AND (p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo)
      AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi)
)
SELECT w.period_start AS recent_start,
       w.period_end AS recent_end,
       recent.n AS recent_m4,
       2025 AS baseline_year,
       baseline.n AS baseline_events,
       365 AS baseline_days,
       round(baseline.n / 365.0, 2) AS daily_mean,
       CASE WHEN p.sel_start IS NOT NULL OR baseline.n = 0 THEN NULL
            ELSE round((recent.n / (w.hours / 24.0)) / (baseline.n / 365.0), 2) END AS ratio,
       CASE WHEN p.sel_start IS NOT NULL THEN 'no disponible'
            WHEN baseline.n = 0 THEN 'ND'
            ELSE replace(to_char(round((recent.n / (w.hours / 24.0)) / (baseline.n / 365.0), 2), 'FM9999990.00'), '.', ',') END AS ratio_display,
       'Magnitud ≥ 4 en los dos periodos; solo terremotos; sin sintéticos; '
         || CASE WHEN p.country IS NULL THEN 'todo el mundo'
                 WHEN p.country = '__none__' THEN 'sin país asignado'
                 ELSE 'país ' || p.country END AS filters_display
FROM w
CROSS JOIN p
CROSS JOIN recent
CROSS JOIN baseline;

-- name: phenomenon-hourly
-- Denominador: eventos reales del periodo de la vista 1, por ventana fija de 1 hora UTC (fin excluido); las ventanas vacías dan 0. No aplica la selección de ventana (es su dimensión).
-- Familia: fenómeno. Vista 1. Sin objetivo.
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
),
h AS (
    SELECT gs AS window_start, gs + interval '1 hour' AS window_end
    FROM w, generate_series(w.period_start, w.period_end - interval '1 hour', interval '1 hour') AS gs
),
ev_f AS (
    SELECT ev.event_id, ev.event_time
    FROM core.event_current ev
    CROSS JOIN w
    CROSS JOIN p
    WHERE ev.event_time >= w.period_start AND ev.event_time < w.period_end
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)
      AND (p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
      AND (p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo)
      AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi)
)
SELECT h.window_start,
       h.window_end,
       count(ev_f.event_id) AS events
FROM h
LEFT JOIN ev_f ON ev_f.event_time >= h.window_start AND ev_f.event_time < h.window_end
GROUP BY h.window_start, h.window_end
ORDER BY h.window_start;

-- name: phenomenon-daily
-- Denominador: eventos reales del periodo de la vista 1 por día UTC (fin excluido); los días vacíos dan 0. Solo con ventanas de días enteros (dash.window_hours de 168 o 720). No aplica la selección de ventana (es su dimensión).
-- Familia: fenómeno. Vista 1. Sin objetivo.
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
),
d AS (
    SELECT gs AS day_start, gs + interval '24 hours' AS day_end
    FROM w, generate_series(w.period_start, w.period_end - interval '24 hours', interval '24 hours') AS gs
),
ev_f AS (
    SELECT ev.event_id, ev.event_time
    FROM core.event_current ev
    CROSS JOIN w
    CROSS JOIN p
    WHERE ev.event_time >= w.period_start AND ev.event_time < w.period_end
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)
      AND (p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
      AND (p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo)
      AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi)
)
SELECT d.day_start,
       d.day_end,
       count(ev_f.event_id) AS events
FROM d
LEFT JOIN ev_f ON ev_f.event_time >= d.day_start AND ev_f.event_time < d.day_end
GROUP BY d.day_start, d.day_end
ORDER BY d.day_start;

-- name: phenomenon-by-country
-- Denominador: eventos reales del periodo de la vista 1: los 10 países con más eventos, «Otros países» (el resto) y «Sin país asignado» (siempre presente). No aplica el filtro de país (es su dimensión).
-- Familia: fenómeno. Vista 1. Sin objetivo. «Sin país asignado» no es un defecto (principio IV).
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
),
ev_f AS (
    SELECT ev.country_id
    FROM core.event_current ev
    CROSS JOIN w
    CROSS JOIN p
    WHERE ev.event_time >= w.period_start AND ev.event_time < w.period_end
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.sel_start IS NULL OR (ev.event_time >= p.sel_start AND ev.event_time < p.sel_end))
      AND (p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
      AND (p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo)
      AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi)
),
counts AS (
    SELECT ev_f.country_id, count(*) AS events
    FROM ev_f
    GROUP BY ev_f.country_id
),
ranked AS (
    SELECT c.country_id, c.events, row_number() OVER (ORDER BY c.events DESC, c.country_id) AS rn
    FROM counts c
    WHERE c.country_id IS NOT NULL
),
labelled AS (
    SELECT coalesce(d.name_es, r.country_id) AS country, r.events, false AS is_no_country, false AS is_other
    FROM ranked r
    LEFT JOIN core.dim_country d ON d.country_id = r.country_id
    WHERE r.rn <= 10
    UNION ALL
    SELECT 'Otros países', sum(r.events)::bigint, false, true
    FROM ranked r
    WHERE r.rn > 10
    HAVING count(*) > 0
    UNION ALL
    SELECT 'Sin país asignado', coalesce((SELECT c.events FROM counts c WHERE c.country_id IS NULL), 0), true, false
)
SELECT row_number() OVER (ORDER BY l.is_other, l.events DESC, l.country) AS sort_order,
       l.country,
       l.events,
       l.is_no_country,
       l.is_other
FROM labelled l
ORDER BY sort_order;

-- name: phenomenon-magnitude-bins
-- Denominador: eventos reales del periodo de la vista 1 con magnitud, en intervalos de 0,5; los que no tienen magnitud están en phenomenon-summary.magnitude_null. No aplica el intervalo de magnitud (es su dimensión).
-- Familia: fenómeno. Vista 1. Sin objetivo.
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
),
b AS (
    SELECT floor(ev.magnitude * 2) / 2 AS bin_from
    FROM core.event_current ev
    CROSS JOIN w
    CROSS JOIN p
    WHERE ev.event_time >= w.period_start AND ev.event_time < w.period_end
      AND ev.magnitude IS NOT NULL
      AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND (p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)
      AND (p.sel_start IS NULL OR (ev.event_time >= p.sel_start AND ev.event_time < p.sel_end))
      AND (p.min_mag IS NULL OR ev.magnitude >= p.min_mag)
)
SELECT b.bin_from,
       b.bin_from + 0.5 AS bin_to,
       replace(to_char(b.bin_from, 'FM990.0'), '.', ',') || '–' || replace(to_char(b.bin_from + 0.5, 'FM990.0'), '.', ',') AS bin_display,
       count(*) AS events
FROM b
GROUP BY b.bin_from
ORDER BY b.bin_from;

-- name: phenomenon-coverage
-- Denominador: un día UTC por fila, desde el primer día con eventos reales hasta el día de la referencia. Un día tiene cobertura completa de todas las magnitudes (all_covered) solo si el feed en vivo existía y no hubo un hueco de más de 24 h entre consultas correctas que oculte sucesos de ese día (el feed solo mira 24 h atrás); m4_covered es verdadero por construcción antes del fin de la carga del catálogo (core.extraction con purpose = 'historical_load') y después sigue la misma regla. El tramo posterior a la última consulta solo cuenta como hueco si la última consulta correcta tiene más de 24 h.
-- Familia: fenómeno. Vista 1 (control temporal). Sin objetivo: marca días con datos incompletos, no mide ningún defecto. Independiente de los filtros dash.*.
WITH q AS (
    SELECT x.requested_at AS t
    FROM core.extraction x
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.outcome IN ('ok', 'not_modified')
),
g AS (
    SELECT lag(q.t) OVER (ORDER BY q.t) AS a, q.t AS b FROM q
    UNION ALL
    SELECT NULL::timestamptz, min(q.t) FROM q
    UNION ALL
    -- After the last query: only a gap when the last query is more than 24 h old (and then it hides
    -- the events from that query up to now). Otherwise the stretch up to now is the normal
    -- "not ingested yet" lag, already declared by the fixed warning of the panel.
    SELECT max(q.t), now() + interval '24 hours' FROM q HAVING now() - max(q.t) > interval '24 hours'
),
big AS MATERIALIZED (  -- computed once: inlined, it would be re-run (a sort of the whole feed) for every day
    SELECT coalesce(g.a, timestamptz '2000-01-01 00:00:00+00') AS a, g.b
    FROM g
    WHERE g.a IS NULL OR g.b - g.a > interval '24 hours'
),
cat AS (
    SELECT max(x.window_end) AS load_end
    FROM core.extraction x
    WHERE x.purpose = 'historical_load'
),
bounds AS (
    SELECT date_trunc('day', min(ev.event_time) AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS first_day,
           date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS ref_day
    FROM core.event_current ev
    WHERE NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
),
days AS (
    SELECT gs AS day_start
    FROM bounds, generate_series(bounds.first_day, bounds.ref_day, interval '24 hours') AS gs
),
feed AS (
    SELECT d.day_start,
           EXISTS (SELECT 1 FROM q)
           AND NOT EXISTS (SELECT 1 FROM big
                           WHERE big.a < d.day_start + interval '24 hours'
                             AND big.b - interval '24 hours' > d.day_start) AS ok
    FROM days d
)
SELECT (f.day_start AT TIME ZONE 'UTC')::date AS day,
       (cat.load_end IS NOT NULL AND f.day_start + interval '24 hours' <= cat.load_end) OR f.ok AS m4_covered,
       f.ok AS all_covered
FROM feed f
CROSS JOIN cat
ORDER BY f.day_start;

-- name: filter-countries
-- Denominador: eventos reales de todo el histórico por país, solo los países con al menos un evento, de más a menos; «Sin país asignado» no está (el panel lo ofrece aparte).
-- Familia: fenómeno. Vista 1 (lista de filtros). Sin objetivo. Independiente de los filtros dash.*.
SELECT ev.country_id,
       coalesce(d.name_es, ev.country_id) AS name_es,
       count(*) AS events
FROM core.event_current ev
LEFT JOIN core.dim_country d ON d.country_id = ev.country_id
WHERE ev.country_id IS NOT NULL
  AND NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))
GROUP BY ev.country_id, d.name_es
ORDER BY count(*) DESC, ev.country_id;

-- ---------------------------------------------------------------------------------------------
-- Vista 2 · Tubería. Ventana: desde 23 horas antes del inicio de la hora en curso hasta ahora.
-- Consulta del feed en vivo: core.extraction con source = 'usgs_feed' y purpose = 'live'.
-- ---------------------------------------------------------------------------------------------

-- name: pipeline-freshness
-- Denominador: consultas correctas (ok o not_modified) del feed en vivo; se toma la más reciente.
-- Familia: tubería. Vista 2. Objetivo: menos de 180 s, la edad máxima de la comprobación de salud del productor.
WITH cfg AS (
    SELECT 180 AS target_seconds  -- compose.yaml, producer healthcheck: --max-age 180
),
last_ok AS (
    SELECT max(x.requested_at) AS last_ok_at
    FROM core.extraction x
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.outcome IN ('ok', 'not_modified')
)
SELECT last_ok.last_ok_at,
       round(extract(epoch FROM now() - last_ok.last_ok_at))::integer AS age_seconds,
       cfg.target_seconds,
       CASE WHEN last_ok.last_ok_at IS NULL THEN NULL
            ELSE extract(epoch FROM now() - last_ok.last_ok_at) < cfg.target_seconds END AS meets,
       'Edad máxima de la comprobación de salud del productor (--max-age 180 en compose.yaml)' AS target_source
FROM last_ok, cfg;

-- name: pipeline-cycles
-- Denominador: consultas del feed en vivo de la ventana de la vista 2 frente a las esperadas (segundos transcurridos / intervalo del productor).
-- Familia: tubería. Vista 2. Objetivo: al menos el 95 % de las esperadas con PRODUCER_INTERVAL_SECONDS = 60.
WITH cfg AS (
    SELECT 60 AS interval_seconds,  -- compose.yaml: PRODUCER_INTERVAL_SECONDS default
           95 AS target_pct
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
c AS (
    SELECT count(*) AS registered
    FROM core.extraction x, w
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.requested_at >= w.window_start AND x.requested_at < w.window_end
),
e AS (
    SELECT extract(epoch FROM w.window_end - w.window_start) / cfg.interval_seconds AS expected
    FROM w, cfg
)
SELECT w.window_start,
       w.window_end,
       c.registered,
       round(e.expected, 2) AS expected,
       round(100.0 * c.registered / e.expected, 2) AS pct,
       cfg.interval_seconds,
       cfg.target_pct,
       100.0 * c.registered / e.expected >= cfg.target_pct AS meets,
       'Intervalo del productor (PRODUCER_INTERVAL_SECONDS = 60 en compose.yaml): 1.440 consultas al día' AS target_source
FROM w, c, e, cfg;

-- name: pipeline-cycles-hourly
-- Denominador: consultas del feed en vivo por hora de la ventana de la vista 2 frente a las esperadas; la última es la hora en curso (is_partial).
-- Familia: tubería. Vista 2. Objetivo: el de pipeline-cycles (una consulta cada 60 s).
WITH cfg AS (
    SELECT 60 AS interval_seconds  -- compose.yaml: PRODUCER_INTERVAL_SECONDS default
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
h AS (
    SELECT gs AS window_start,
           least(gs + interval '1 hour', w.window_end) AS window_end,
           gs + interval '1 hour' > w.window_end AS is_partial
    FROM w, generate_series(w.window_start, w.window_end, interval '1 hour') AS gs
    WHERE gs < w.window_end
)
SELECT h.window_start,
       h.window_end,
       count(x.extraction_id) AS registered,
       round(extract(epoch FROM h.window_end - h.window_start) / cfg.interval_seconds, 2) AS expected,
       h.is_partial
FROM h
CROSS JOIN cfg
LEFT JOIN core.extraction x
       ON x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.requested_at >= h.window_start AND x.requested_at < h.window_end
GROUP BY h.window_start, h.window_end, h.is_partial, cfg.interval_seconds
ORDER BY h.window_start;

-- name: pipeline-failures
-- Denominador: consultas del feed en vivo de la ventana de la vista 2 con un resultado distinto de ok o not_modified (cada fila ya agotó los intentos).
-- Familia: tubería. Vista 2. Objetivo: 0 fallos definitivos (USGS_MAX_ATTEMPTS = 4 intentos por consulta).
WITH cfg AS (
    SELECT 0 AS target
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
f AS (
    SELECT x.outcome, count(*) AS n
    FROM core.extraction x, w
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.requested_at >= w.window_start AND x.requested_at < w.window_end
      AND x.outcome NOT IN ('ok', 'not_modified')
    GROUP BY x.outcome
)
SELECT coalesce(sum(f.n), 0)::bigint AS definitive_failures,
       coalesce(string_agg(f.outcome || ': ' || f.n, ', ' ORDER BY f.outcome), 'ninguno') AS by_outcome_display,
       cfg.target,
       coalesce(sum(f.n), 0) <= cfg.target AS meets,
       'Cada consulta registrada ya agotó sus reintentos (USGS_MAX_ATTEMPTS = 4 en compose.yaml): un error es un ciclo perdido' AS target_source
FROM cfg
LEFT JOIN f ON true
GROUP BY cfg.target;

-- name: pipeline-ingestion-delay
-- Denominador: eventos reales del feed ocurridos en la ventana de la vista 2 dentro de una ejecución continua del productor (huecos entre consultas de 180 s o menos).
-- Familia: tubería. Vista 2. Objetivo: mediana menor de 5 min (línea base medida el 2026-12-01: 3,3 min).
WITH cfg AS (
    SELECT 5 AS target_minutes,
           interval '180 seconds' AS max_gap  -- compose.yaml, producer healthcheck: --max-age 180
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
live AS (
    SELECT x.requested_at,
           lag(x.requested_at) OVER (ORDER BY x.requested_at) AS prev_at
    FROM core.extraction x, w, cfg
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.requested_at >= w.window_start - cfg.max_gap AND x.requested_at < w.window_end
),
runs AS (
    SELECT count(*) AS n
    FROM live l, w, cfg
    WHERE l.requested_at >= w.window_start
      AND (l.prev_at IS NULL OR l.requested_at - l.prev_at > cfg.max_gap)
),
-- An event is inside a continuous run when the feed queries just before (at or before its
-- occurrence) and just after it are at most max_gap apart. One sorted pass over the window's
-- queries and events, with or without an index (spec 017, US6).
stream AS (
    SELECT l.requested_at AS t, true AS is_query, NULL::numeric AS minutes
    FROM live l
    UNION ALL
    SELECT e.event_time, false, extract(epoch FROM e.first_ingested_at - e.event_time) / 60.0
    FROM core.event_current e, w
    WHERE e.source = 'usgs_feed'
      AND e.event_time >= w.window_start AND e.event_time < w.window_end
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
),
marked AS (
    -- Queries sort before events at the same instant: they count as "before", never "after".
    SELECT s.is_query, s.minutes,
           max(s.t) FILTER (WHERE s.is_query) OVER (ORDER BY s.t, s.is_query DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS prev_at,
           -- Reverse order, so both frames start at the partition edge and accumulate.
           min(s.t) FILTER (WHERE s.is_query) OVER (ORDER BY s.t DESC, s.is_query
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS next_at
    FROM stream s
),
ev AS (
    SELECT m.minutes
    FROM marked m, cfg
    WHERE NOT m.is_query AND m.next_at - m.prev_at <= cfg.max_gap
),
m AS (
    SELECT count(*) AS events,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY ev.minutes) AS median_minutes
    FROM ev
)
SELECT m.events,
       runs.n AS runs,
       round(m.median_minutes::numeric, 2) AS median_minutes,
       cfg.target_minutes,
       CASE WHEN m.events = 0 THEN NULL ELSE m.median_minutes < cfg.target_minutes END AS meets,
       'Línea base medida el 2026-12-01: mediana de 3,3 min en 365 eventos de 22 ejecuciones continuas (research R6)' AS target_source
FROM m, runs, cfg;

-- name: pipeline-request-duration
-- Denominador: consultas del feed en vivo de la ventana de la vista 2 con duración registrada (duración total, reintentos incluidos).
-- Familia: tubería. Vista 2. Objetivo: p95 por debajo de 30.000 ms (USGS_TIMEOUT_SECONDS = 30).
WITH cfg AS (
    SELECT 30000 AS target_ms  -- compose.yaml: USGS_TIMEOUT_SECONDS default (30) in ms
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
d AS (
    SELECT count(x.duration_ms) AS requests,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY x.duration_ms) AS p50,
           percentile_cont(0.95) WITHIN GROUP (ORDER BY x.duration_ms) AS p95
    FROM core.extraction x, w
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.requested_at >= w.window_start AND x.requested_at < w.window_end
)
SELECT d.requests,
       round(d.p50::numeric) AS p50_ms,
       round(d.p95::numeric) AS p95_ms,
       cfg.target_ms,
       CASE WHEN d.requests = 0 THEN NULL ELSE d.p95 < cfg.target_ms END AS meets,
       'Tiempo máximo de espera de la consulta a USGS (USGS_TIMEOUT_SECONDS = 30 en compose.yaml)' AS target_source
FROM d, cfg;

-- name: pipeline-retries
-- Denominador: consultas del feed en vivo de la ventana de la vista 2; media de intentos por consulta.
-- Familia: tubería. Vista 2. Objetivo: media de 1,1 intentos o menos (línea base: 1,00-1,02 por día).
WITH cfg AS (
    SELECT 1.1 AS target
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
r AS (
    SELECT count(*) AS cycles, avg(x.attempt_count) AS mean_attempts
    FROM core.extraction x, w
    WHERE x.source = 'usgs_feed' AND x.purpose = 'live'
      AND x.requested_at >= w.window_start AND x.requested_at < w.window_end
)
SELECT r.cycles,
       round(r.mean_attempts, 2) AS mean_attempts,
       cfg.target,
       CASE WHEN r.cycles = 0 THEN NULL ELSE r.mean_attempts <= cfg.target END AS meets,
       'Línea base medida: entre 1,00 y 1,02 intentos por consulta cada día (research R8)' AS target_source
FROM r, cfg;

-- name: pipeline-new-quarantine
-- Denominador: filas reales (no sintéticas) de core.quarantine con quarantined_at en la ventana de la vista 2.
-- Familia: tubería. Vista 2. Objetivo: 0 (línea base: 2 filas reales en todo el histórico).
WITH cfg AS (
    SELECT 0 AS target
),
w AS (
    SELECT (date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '23 hours' AS window_start,
           now() AS window_end
),
q AS (
    SELECT count(*) AS n
    FROM core.quarantine q, w
    WHERE NOT q.is_synthetic
      AND q.quarantined_at >= w.window_start AND q.quarantined_at < w.window_end
)
SELECT q.n AS rows,
       cfg.target,
       q.n <= cfg.target AS meets,
       'Línea base: 2 filas reales en todo el histórico, ambas del 2026-11-15 (research R8)' AS target_source
FROM q, cfg;

-- ---------------------------------------------------------------------------------------------
-- Vista 3 · Fuente. Periodo reciente: los 7 días UTC completos anteriores al día en curso.
-- Línea base con los mismos filtros que el periodo reciente (research R7). Sin estado.
-- ---------------------------------------------------------------------------------------------

-- name: source-depth-10km
-- Denominador: eventos reales de magnitud ≥ 4 con profundidad, de los 7 días recientes y de 2025.
-- Familia: fuente. Vista 3. Sin objetivo: 10 km es el valor por defecto de USGS, se vigila el cambio frente a 2025 con el mismo filtro.
WITH w AS (
    SELECT (date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '7 days' AS recent_start,
           date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS recent_end
),
r AS (
    SELECT count(*) FILTER (WHERE e.depth_km IS NOT NULL) AS events,
           count(*) FILTER (WHERE e.depth_km = 10) AS d10,
           count(*) FILTER (WHERE e.depth_km IS NULL) AS dnull
    FROM core.event_current e, w
    WHERE e.event_time >= w.recent_start AND e.event_time < w.recent_end
      AND e.magnitude >= 4
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
),
b AS (
    SELECT count(*) FILTER (WHERE e.depth_km IS NOT NULL) AS events,
           count(*) FILTER (WHERE e.depth_km = 10) AS d10
    FROM core.event_current e
    WHERE e.event_time >= timestamptz '2025-01-01 00:00:00+00'
      AND e.event_time < timestamptz '2026-01-01 00:00:00+00'
      AND e.magnitude >= 4
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
),
p AS (
    SELECT round(100.0 * r.d10 / nullif(r.events, 0), 2) AS recent_pct,
           round(100.0 * b.d10 / nullif(b.events, 0), 2) AS baseline_pct
    FROM r, b
)
SELECT w.recent_start,
       w.recent_end,
       r.events AS recent_events,
       r.d10 AS recent_10km,
       p.recent_pct,
       2025 AS baseline_year,
       b.events AS baseline_events,
       b.d10 AS baseline_10km,
       p.baseline_pct,
       p.recent_pct - p.baseline_pct AS diff_pp,
       r.dnull AS depth_null,
       'Magnitud ≥ 4 en los dos periodos; solo terremotos; sin sintéticos; sin profundidad fuera del denominador' AS filters_display
FROM w, r, b, p;

-- name: source-missing-magnitude
-- Denominador: eventos reales del feed de los 7 días recientes frente a los eventos reales del feed anteriores a ese periodo.
-- Familia: fuente. Vista 3. Sin objetivo: el catálogo se cargó con magnitud mínima y no puede tener magnitudes ausentes, por eso solo el feed.
WITH w AS (
    SELECT (date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '7 days' AS recent_start,
           date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS recent_end
),
c AS (
    SELECT count(*) FILTER (WHERE e.event_time >= w.recent_start) AS recent_events,
           count(*) FILTER (WHERE e.event_time >= w.recent_start AND e.magnitude IS NULL) AS recent_null,
           count(*) FILTER (WHERE e.event_time < w.recent_start) AS baseline_events,
           count(*) FILTER (WHERE e.event_time < w.recent_start AND e.magnitude IS NULL) AS baseline_null
    FROM core.event_current e, w
    WHERE e.source = 'usgs_feed'
      AND e.event_time < w.recent_end
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
),
p AS (
    SELECT round(100.0 * c.recent_null / nullif(c.recent_events, 0), 2) AS recent_pct,
           round(100.0 * c.baseline_null / nullif(c.baseline_events, 0), 2) AS baseline_pct
    FROM c
)
SELECT c.recent_events,
       c.recent_null,
       p.recent_pct,
       c.baseline_events,
       c.baseline_null,
       p.baseline_pct,
       p.recent_pct - p.baseline_pct AS diff_pp,
       'Solo el feed en los dos periodos; solo terremotos; sin sintéticos' AS filters_display
FROM c, p;

-- name: source-revised
-- Denominador: eventos reales del feed de los 7 días recientes frente a los anteriores; revisado = más de una versión en core.event_version.
-- Familia: fuente. Vista 3. Sin objetivo: USGS revisa sus eventos; se vigila el cambio frente a la línea base.
WITH w AS (
    SELECT (date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '7 days' AS recent_start,
           date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS recent_end
),
-- Events with more than one stored version, grouped once (spec 017, US6).
revised AS (
    SELECT v.event_id
    FROM core.event_version v
    GROUP BY v.event_id
    HAVING count(*) > 1
),
ev AS (
    SELECT e.event_time >= w.recent_start AS is_recent,
           r.event_id IS NOT NULL AS is_revised
    FROM core.event_current e
    CROSS JOIN w
    LEFT JOIN revised r ON r.event_id = e.event_id
    WHERE e.source = 'usgs_feed'
      AND e.event_time < w.recent_end
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
),
c AS (
    SELECT count(*) FILTER (WHERE ev.is_recent) AS recent_events,
           count(*) FILTER (WHERE ev.is_recent AND ev.is_revised) AS recent_revised,
           count(*) FILTER (WHERE NOT ev.is_recent) AS baseline_events,
           count(*) FILTER (WHERE NOT ev.is_recent AND ev.is_revised) AS baseline_revised
    FROM ev
),
p AS (
    SELECT round(100.0 * c.recent_revised / nullif(c.recent_events, 0), 2) AS recent_pct,
           round(100.0 * c.baseline_revised / nullif(c.baseline_events, 0), 2) AS baseline_pct
    FROM c
)
SELECT c.recent_events,
       c.recent_revised,
       p.recent_pct,
       c.baseline_events,
       c.baseline_revised,
       p.baseline_pct,
       p.recent_pct - p.baseline_pct AS diff_pp
FROM c, p;

-- name: source-negative-depth
-- Denominador: eventos reales del feed de los 7 días recientes frente a los anteriores; marcados = con la marca negative_depth.
-- Familia: fuente. Vista 3. Sin objetivo: una profundidad negativa se conserva y se señala, no es un error (principio III).
WITH w AS (
    SELECT (date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '7 days' AS recent_start,
           date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS recent_end
),
c AS (
    SELECT count(*) FILTER (WHERE e.event_time >= w.recent_start) AS recent_events,
           count(*) FILTER (WHERE e.event_time >= w.recent_start AND 'negative_depth' = ANY (e.quality_flags)) AS recent_flagged,
           count(*) FILTER (WHERE e.event_time < w.recent_start) AS baseline_events,
           count(*) FILTER (WHERE e.event_time < w.recent_start AND 'negative_depth' = ANY (e.quality_flags)) AS baseline_flagged
    FROM core.event_current e, w
    WHERE e.source = 'usgs_feed'
      AND e.event_time < w.recent_end
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
),
p AS (
    SELECT round(100.0 * c.recent_flagged / nullif(c.recent_events, 0), 2) AS recent_pct,
           round(100.0 * c.baseline_flagged / nullif(c.baseline_events, 0), 2) AS baseline_pct
    FROM c
)
SELECT c.recent_events,
       c.recent_flagged,
       p.recent_pct,
       c.baseline_events,
       c.baseline_flagged,
       p.baseline_pct,
       p.recent_pct - p.baseline_pct AS diff_pp
FROM c, p;

-- name: source-mag-types
-- Denominador: eventos reales del feed con tipo de magnitud, de los 7 días recientes y anteriores; los tipos con menos del 1 % en los dos periodos van a «otros».
-- Familia: fuente. Vista 3. Sin objetivo: el tipo de magnitud depende de la red que publica (conclusión Q6 de la 008).
WITH w AS (
    SELECT (date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') - interval '7 days' AS recent_start,
           date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS recent_end
),
t AS (
    SELECT e.mag_type,
           count(*) FILTER (WHERE e.event_time >= w.recent_start) AS r,
           count(*) FILTER (WHERE e.event_time < w.recent_start) AS b
    FROM core.event_current e, w
    WHERE e.source = 'usgs_feed'
      AND e.mag_type IS NOT NULL
      AND e.event_time < w.recent_end
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
    GROUP BY e.mag_type
),
tot AS (
    SELECT sum(t.r) AS rt, sum(t.b) AS bt FROM t
),
labelled AS (
    SELECT CASE WHEN coalesce(100.0 * t.r / nullif(tot.rt, 0) >= 1, false)
                  OR coalesce(100.0 * t.b / nullif(tot.bt, 0) >= 1, false)
                THEN t.mag_type ELSE 'otros' END AS mag_type,
           t.r, t.b
    FROM t, tot
)
SELECT l.mag_type,
       sum(l.r)::bigint AS recent_events,
       round(100.0 * sum(l.r) / nullif(tot.rt, 0), 2) AS recent_pct,
       sum(l.b)::bigint AS baseline_events,
       round(100.0 * sum(l.b) / nullif(tot.bt, 0), 2) AS baseline_pct
FROM labelled l, tot
GROUP BY l.mag_type, tot.rt, tot.bt
ORDER BY recent_events DESC, l.mag_type;

-- name: source-depth-10km-by-magnitude
-- Denominador: eventos reales de todo el histórico con magnitud y profundidad, por banda de magnitud.
-- Familia: fuente. Vista 3. Sin objetivo: muestra que la proporción de 10 km depende de la magnitud, y por qué la línea base exige el mismo filtro.
-- One pass over the table, banded with CASE; the three bands always appear (spec 017, US6).
WITH bands (sort_order, band) AS (
    VALUES (1, 'M < 2,5'), (2, '2,5 ≤ M < 4'), (3, 'M ≥ 4')
),
c AS (
    SELECT CASE WHEN e.magnitude < 2.5 THEN 1 WHEN e.magnitude < 4 THEN 2 ELSE 3 END AS sort_order,
           count(*) AS events,
           count(*) FILTER (WHERE e.depth_km = 10) AS d10
    FROM core.event_current e
    WHERE e.magnitude IS NOT NULL AND e.depth_km IS NOT NULL
      AND NOT starts_with(e.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (e.quality_flags))
    GROUP BY 1
)
SELECT b.sort_order,
       b.band,
       coalesce(c.events, 0) AS events,
       round(100.0 * c.d10 / nullif(c.events, 0), 2) AS pct_10km
FROM bands b
LEFT JOIN c ON c.sort_order = b.sort_order
ORDER BY b.sort_order;
