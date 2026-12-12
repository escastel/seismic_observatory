-- Consultas del cuaderno de entrega notebooks/03-entrega.ipynb (spec 020).
-- Contrato: specs/020-delivery-notebook/contracts/delivery-queries.md. El panel de la spec C puede
-- adoptarlas para compartir la definición con el cuaderno.
--
-- Van aparte de dashboard.sql a propósito: el generador de la instantánea guarda en expected.json el
-- resultado de cada consulta de dashboard.sql, y estas devuelven decenas de miles de filas o leen el
-- JSON original, que la instantánea no lleva (research.md R4 de la spec 020).
--
-- Cada consulta va precedida de su comentario de nombre, de una línea con su denominador y de otra con
-- los modos en que se ejecuta (base: la base del observatorio; instantánea: el motor embebido de la
-- spec 018 sobre la instantánea pública).
-- Ejecución: psql -f db/queries/delivery.sql  (o copiar una consulta concreta).
-- Sin parámetros, sin SET, tablas calificadas con core. Nunca se lee replay.
--
-- Reglas comunes:
--   * Evento real: ni el prefijo 'synthetic-' en event_id ni la marca 'synthetic' en quality_flags
--     (la misma regla que la API y la instantánea).
--   * Desde el 1 de enero de 2024 (UTC): el año anterior del primer periodo elegible (enero de 2025).
--   * Los países se cruzan con LEFT JOIN: un evento sin polígono de país conserva su fila con el país
--     vacío; el cuaderno lo presenta como «En el mar (sin país)».
--   * now() es el reloj de la base o, en la instantánea, la hora de referencia (snap.now()).

-- name: delivery-events-json
-- Denominador: eventos reales con ocurrencia desde 2024-01-01 UTC (todas las magnitudes, también sin magnitud).
-- Modos: base. Las coordenadas se extraen del GeoJSON original de USGS de la versión actual de cada evento
-- (payload -> 'geometry' -> 'coordinates' = [longitud, latitud, profundidad]).
SELECT e.event_id,
       e.event_time,
       e.magnitude,
       e.mag_type,
       e.depth_km,
       (v.payload -> 'geometry' -> 'coordinates' ->> 1)::double precision AS latitude,
       (v.payload -> 'geometry' -> 'coordinates' ->> 0)::double precision AS longitude,
       e.place,
       e.country_id,
       c.name_es AS country_name,
       e.quality_flags
FROM core.event_current e
JOIN core.event_version v
  ON v.event_id = e.event_id AND v.updated_at = e.updated_at
LEFT JOIN core.dim_country c
  ON c.country_id = e.country_id
WHERE NOT starts_with(e.event_id, 'synthetic-')
  AND NOT ('synthetic' = ANY (e.quality_flags))
  AND e.event_time >= timestamptz '2024-01-01 00:00:00+00'
ORDER BY e.event_time, e.event_id;

-- name: delivery-events
-- Denominador: eventos reales con ocurrencia desde 2024-01-01 UTC (todas las magnitudes, también sin magnitud).
-- Modos: base e instantánea. Igual que delivery-events-json, con las coordenadas de las columnas que el
-- consumidor copió del mismo JSON al ingerir (la instantánea no lleva el JSON original).
SELECT e.event_id,
       e.event_time,
       e.magnitude,
       e.mag_type,
       e.depth_km,
       e.latitude,
       e.longitude,
       e.place,
       e.country_id,
       c.name_es AS country_name,
       e.quality_flags
FROM core.event_current e
LEFT JOIN core.dim_country c
  ON c.country_id = e.country_id
WHERE NOT starts_with(e.event_id, 'synthetic-')
  AND NOT ('synthetic' = ANY (e.quality_flags))
  AND e.event_time >= timestamptz '2024-01-01 00:00:00+00'
ORDER BY e.event_time, e.event_id;

-- name: delivery-coordinates-check
-- Denominador: eventos reales desde 2024-01-01 UTC; mismatches cuenta los que no tienen versión actual o cuya
-- coordenada del JSON falta o difiere de la columna en más de 1e-9 grados. Se espera 0.
-- Modos: base.
SELECT count(*) AS events,
       count(*) FILTER (
           WHERE v.event_id IS NULL
              OR (v.payload -> 'geometry' -> 'coordinates' ->> 0) IS NULL
              OR (v.payload -> 'geometry' -> 'coordinates' ->> 1) IS NULL
              OR abs((v.payload -> 'geometry' -> 'coordinates' ->> 0)::double precision - e.longitude) > 1e-9
              OR abs((v.payload -> 'geometry' -> 'coordinates' ->> 1)::double precision - e.latitude) > 1e-9
       ) AS mismatches
FROM core.event_current e
LEFT JOIN core.event_version v
  ON v.event_id = e.event_id AND v.updated_at = e.updated_at
WHERE NOT starts_with(e.event_id, 'synthetic-')
  AND NOT ('synthetic' = ANY (e.quality_flags))
  AND e.event_time >= timestamptz '2024-01-01 00:00:00+00';

-- name: delivery-count
-- Denominador: eventos reales desde 2024-01-01 UTC. in_scope: con magnitud >= 4 (ámbito del cuadro de mando).
-- Modos: base e instantánea.
SELECT count(*) AS events,
       count(*) FILTER (WHERE e.magnitude >= 4) AS in_scope,
       count(*) FILTER (WHERE e.magnitude IS NULL) AS no_magnitude,
       count(*) FILTER (WHERE e.country_id IS NULL) AS no_country
FROM core.event_current e
WHERE NOT starts_with(e.event_id, 'synthetic-')
  AND NOT ('synthetic' = ANY (e.quality_flags))
  AND e.event_time >= timestamptz '2024-01-01 00:00:00+00';

-- name: delivery-versions
-- Denominador: eventos reales desde 2024-01-01 UTC, agrupados por número de versiones observadas (3 = «3 o más»).
-- Modos: base e instantánea (en la instantánea, core.event_version solo tiene event_id, suficiente para contar).
SELECT least(n.versions, 3) AS versions,
       count(*) AS events
FROM (
    SELECT e.event_id, count(v.event_id) AS versions
    FROM core.event_current e
    LEFT JOIN core.event_version v ON v.event_id = e.event_id
    WHERE NOT starts_with(e.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (e.quality_flags))
      AND e.event_time >= timestamptz '2024-01-01 00:00:00+00'
    GROUP BY e.event_id
) n
GROUP BY 1
ORDER BY 1;

-- name: delivery-default-summary
-- Denominador: eventos reales con magnitud >= 4 en el periodo por defecto (el último mes natural UTC completo
-- respecto a now()) y en el mismo mes del año anterior; todo el mundo. sea_pct es NULL si no hay eventos.
-- Modos: base e instantánea. El cuaderno exige que coincida con sus agregados de pandas (FR-027).
WITH w AS (
    SELECT (date_trunc('month', now() AT TIME ZONE 'UTC') - interval '1 month') AT TIME ZONE 'UTC' AS period_start,
           date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS period_end
),
e AS (
    SELECT ev.event_time, ev.magnitude, ev.country_id
    FROM core.event_current ev
    WHERE NOT starts_with(ev.event_id, 'synthetic-')
      AND NOT ('synthetic' = ANY (ev.quality_flags))
      AND ev.magnitude >= 4
),
cur AS (
    SELECT count(*) AS events,
           count(*) FILTER (WHERE e.magnitude >= 6) AS strong,
           max(e.magnitude) AS max_magnitude,
           count(*) FILTER (WHERE e.country_id IS NULL) AS sea_events
    FROM e, w
    WHERE e.event_time >= w.period_start AND e.event_time < w.period_end
),
prev AS (
    SELECT count(*) AS events,
           count(*) FILTER (WHERE e.magnitude >= 6) AS strong,
           max(e.magnitude) AS max_magnitude,
           count(*) FILTER (WHERE e.country_id IS NULL) AS sea_events
    FROM e, w
    WHERE e.event_time >= w.period_start - interval '1 year' AND e.event_time < w.period_end - interval '1 year'
)
SELECT w.period_start,
       w.period_end,
       cur.events,
       cur.strong,
       cur.max_magnitude,
       cur.sea_events,
       round(100.0 * cur.sea_events / nullif(cur.events, 0), 6)::double precision AS sea_pct,
       prev.events AS previous_events,
       prev.strong AS previous_strong,
       prev.max_magnitude AS previous_max_magnitude,
       prev.sea_events AS previous_sea_events,
       round(100.0 * prev.sea_events / nullif(prev.events, 0), 6)::double precision AS previous_sea_pct
FROM w, cur, prev;
