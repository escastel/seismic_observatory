# Contrato: consultas del cuaderno de entrega (`db/queries/delivery.sql`)

Fichero nuevo con el formato de `dashboard.sql` y `quality.sql`: cada consulta va precedida de `-- name: <nombre>`, una línea
`-- Denominador:` y una línea `-- Modos:` (base, instantánea o ambos). Sin `SELECT *`, tablas calificadas con `core.`, sin `SET`,
sin parámetros obligatorios (se ejecuta con `psql -f`). Nunca lee `replay`. `now()` es el reloj de la base o, en la instantánea, el de
referencia (`snap.now()`).

**Evento real** (la misma regla que la API y la instantánea): `NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY
(quality_flags))`. **Desde**: `event_time >= timestamptz '2024-01-01 00:00:00+00'`.

## `delivery-events-json` · modo base

Columnas, en este orden: `event_id, event_time, magnitude, mag_type, depth_km, latitude, longitude, place, country_id, country_name,
quality_flags`.

- `FROM core.event_current e JOIN core.event_version v ON v.event_id = e.event_id AND v.updated_at = e.updated_at` (la versión
  actual; la clave primaria garantiza una fila).
- `LEFT JOIN core.dim_country c ON c.country_id = e.country_id` (conserva los eventos sin país, con `country_name` nulo).
- `latitude = (v.payload -> 'geometry' -> 'coordinates' ->> 1)::double precision`,
  `longitude = (v.payload -> 'geometry' -> 'coordinates' ->> 0)::double precision`.
- Orden: `event_time, event_id`.

## `delivery-events` · base e instantánea

Mismas columnas y orden; `latitude` y `longitude` de `core.event_current`; sin `core.event_version`.

## `delivery-coordinates-check` · modo base

Una fila: `events` (eventos reales desde 2024), `mismatches` (eventos cuya coordenada del JSON difiere de la columna en más de
1e-9 o falta). Se espera `mismatches = 0`.

## `delivery-count` · ambos

Una fila: `events` (eventos reales desde 2024), `in_scope` (con `magnitude >= 4`), `no_magnitude`, `no_country`.

## `delivery-versions` · ambos

Filas `versions` (1, 2, 3 = «3 o más») y `events`; denominador: eventos reales desde 2024. En la instantánea, `core.event_version`
solo tiene `event_id`, suficiente para contar.

## `delivery-default-summary` · ambos

Una fila con el periodo por defecto (último mes UTC completo respecto a `now()`) y su referencia un año antes, ámbito M ≥ 4, todo
el mundo: `period_start, period_end, events, strong, max_magnitude, sea_events, sea_pct, previous_events, previous_strong,
previous_max_magnitude, previous_sea_events, previous_sea_pct`. `sea_pct` y `previous_sea_pct` son NULL si el denominador es 0.
El cuaderno exige que coincidan con `aggregate(events, default)["kpis"]` (FR-027).

## Privilegios

El rol `observatory_reader` (base) y `dash_reader` (instantánea) tienen `SELECT` sobre `core.*`, incluidos `event_version.payload`;
no hace falta ningún permiso nuevo.
