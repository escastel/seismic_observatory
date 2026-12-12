# Contrato: consultas con nombre de `db/queries/panel.sql`

Formato igual que `delivery.sql`: comentario `-- name: <nombre>`, línea `-- Denominador: …`, línea `-- Modos: instantánea
(y base)`. Sin parámetros, sin `SET`, tablas calificadas con `core`, nunca `replay`. Reglas comunes:

- **Evento real**: `NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY (quality_flags))`.
- **Desde 2024-01-01 UTC** en todo lo que va por día de ocurrencia.
- **Día UTC**: `(event_time AT TIME ZONE 'UTC')::date` (lo mismo para `requested_at`, `first_ingested_at`, `quarantined_at`).
- Solo columnas que lleva la instantánea v2 (ver manifiesto): deben ejecutarse en el motor embebido sobre la instantánea y,
  por compatibilidad, también en la base.

| Nombre | Denominador | Columnas (en este orden) |
|---|---|---|
| `panel-quality-daily` | eventos reales por día UTC desde 2024-01-01 (días sin eventos no aparecen; el panel rellena con 0) | `day`, `events_m4`, `depth10_m4`, `feed_events`, `feed_revised`, `feed_negative_depth`, `feed_negative_flagged` |
| `panel-mag-types-daily` | eventos reales con M ≥ 4 por día UTC y tipo de magnitud (`mag_type` vacío → `'(sin tipo)'`) | `day`, `mag_type`, `events` |
| `panel-quarantine-daily` | entradas de cuarentena reales (`NOT is_synthetic`) por día UTC de `quarantined_at` | `day`, `entries` |
| `panel-profile` | todos los eventos reales de la instantánea (todas las magnitudes y orígenes); una fila por campo | `field`, `sort_order`, `data_type`, `total`, `missing`, `min_text`, `max_text`, `distinct_values`, `anomaly_count`, `anomaly_label` |
| `panel-profile-totals` | eventos reales y sus versiones | `events`, `versions`, `duplicated_ids`, `revised_events`, `negative_depth`, `negative_depth_flagged`, `depth10`, `no_country`, `no_magnitude`, `negative_magnitude`, `mag_types` |
| `panel-extractions-daily` | consultas a USGS registradas, por día UTC de `requested_at`, origen y propósito, sin `replay_selection` | `day`, `source`, `purpose`, `requests`, `succeeded`, `failed`, `retried`, `duration_ms_sum`, `duration_ms_median`, `no_duration` |
| `panel-ingestion-daily` | eventos reales por día UTC de `first_ingested_at` y origen | `day`, `source`, `events` |
| `panel-pipeline-totals` | totales de la instantánea | `requests`, `first_request`, `last_request`, `events`, `versions`, `quarantine` |

Notas de definición:

- `feed_*`: `source = 'usgs_feed'`. `feed_revised`: eventos con más de una fila en `event_version`.
  `feed_negative_flagged`: de los negativos, los que llevan `'negative_depth' = ANY (quality_flags)`.
- `succeeded`: `outcome IN ('ok', 'not_modified')`; `failed`: el resto; `retried`: `attempt_count > 1`; `no_duration`: `duration_ms IS NULL`.
  La duración media del panel es `sum(duration_ms_sum) / (sum(requests) − sum(no_duration))`, exacta para cualquier periodo.
- `panel-profile` cubre `event_id` (anomalía: eventos con > 1 versión, «revisados»), `event_time` (rango de fechas),
  `magnitude` (negativas), `mag_type` (escalas distintas), `depth_km` (negativas y = 10 km, en dos filas de anomalía dentro
  del texto), `latitude`/`longitude` (fuera de ±90/±180) y `country_id` (sin país). `data_type` es el tipo en la base
  (`format_type`), traducido a texto legible por el panel (texto, fecha UTC, decimal).
- `duplicated_ids`: `count(*) − count(DISTINCT event_id)` en el estado actual (se espera 0).
- La semana de la línea del 10 km se calcula en el panel a partir de `panel-quality-daily` (semana ISO, lunes UTC).

**Reutilizada sin cambios**: `source-depth-10km-by-magnitude` de `dashboard.sql` (todo el histórico, tres bandas).

## Pruebas (`tests/dashboard/test_panel_data.py`)

Cada consulta se ejecuta en el motor embebido sobre la instantánea sintética y se compara con un recuento independiente hecho
en Python sobre los mismos CSV (0 diferencias); y, cuando está montada, sobre la real. Las sumas por periodo de `panel_data`
se comprueban frente al mismo recuento filtrado por fechas.
