# Data Model: Panel de Streamlit en tres páginas

Sin tablas ni columnas nuevas y sin cambio del formato de la instantánea v2. Estas son las estructuras en memoria del panel.

## 1. Instantánea v2 (entrada, sin cambios)

Paquete verificado del release `snapshot-v2` (formato de la spec 019): `manifest.json` (`schema_version = 2`,
`reference_time`, `generated_at`, `archive.sha256`), `expected.json` y los CSV `event_current` (con `source`, `quality_flags`,
`first_ingested_at`, `latitude`, `longitude`, `place`), `event_version` (solo `event_id`), `extraction`, `quarantine`
(`is_synthetic`, `quarantined_at`) y `dim_country`. El motor embebido la carga y ejecuta la autocomprobación de
`dashboard.sql` antes de servir.

## 2. Estado de filtros (`st.session_state`)

| Clave | Tipo | Valores | Por defecto | Aplica en |
|---|---|---|---|---|
| `period` | texto | identificador de `delivery.periods(reference_time)`: `AAAA-MM` (mes completo desde 2025-01) o `AAAA` (2025; 2026 hasta el último día completo) | `delivery.default_filters()["period"]` (último mes completo) | Fenómeno, Calidad, Tubería |
| `mag_range` | par de decimales | 4,0–9,0 en pasos de 0,5; `lo < hi` | (4,0; 9,0) | Fenómeno |
| `area` | texto | `"all"`, `"sea"` o un `country_id` presente en el payload | `"all"` | Fenómeno |

Reglas: el estado sobrevive al cambio de página; «Quitar filtros» repone los tres valores por defecto; un `country_id` que
no está en el payload vuelve a `"all"`. La conversión a los filtros de `aggregate()` es la misma que hace la página HTML
del cuaderno ([contracts/aggregate.md](contracts/aggregate.md)).

## 3. Payload de eventos (Fenómeno)

El que produce `delivery.pack(events, reference_time, origin="snapshot")` sobre el resultado de `delivery-events`: `periods`,
`default`, `countries` (`[country_id, nombre]` ordenados) y `events` en columnas (`t` segundos UTC, `m`, `d`, `lat`, `lon`,
`c` índice de país o −1 = mar, `p` lugar). Solo M ≥ 4. Sin `event_id`.

## 4. Resumen del fenómeno (salida de `aggregate(payload, filters)`)

Igual que en JS: `kpis` (`kpi`, `current`, `previous`, `change`, `change_kind`, `change_display` para `events`, `strong`,
`max_mag`, `sea_pct`), `daily` (alineado por posición: `day_*`, `events_*`, `max_mag_*`, `strong_cum_*`, `sea_pct_*` actual y
anterior), `map_points` (mapa), `countries` (los 8 primeros sin mar, por valor), `sea`, `magnitude_hist` (tramos de 0,5),
`depth_bands` (< 70, 70–300, > 300 km), `missing` (sin profundidad, fuera de ámbito) y `meta` (límites del periodo y de la referencia, días).
Detalle de campos en el contrato.

## 5. Datos de «Calidad del dato»

- **Serie diaria de calidad** (`panel-quality-daily`): por día UTC desde 2024-01-01: eventos M ≥ 4, de ellos con profundidad
  = 10 km; eventos del feed, revisados (> 1 versión), con profundidad negativa y cuántos de esos llevan `negative_depth`.
- **Tipos de magnitud por día** (`panel-mag-types-daily`): día, `mag_type`, eventos M ≥ 4.
- **Cuarentena por día** (`panel-quarantine-daily`): día de `quarantined_at`, entradas reales.
- **Perfil** (`panel-profile`): una fila por campo (`event_id`, `event_time`, `magnitude`, `mag_type`, `depth_km`,
  `latitude`/`longitude`, `country_id`) con `data_type`, `missing`, `total`, `range_text` (mínimo–máximo o distintos) y
  recuentos de anomalías; más totales: eventos, versiones, duplicados en el estado actual, eventos con > 1 versión.
- **10 km según la magnitud**: `source-depth-10km-by-magnitude` de `dashboard.sql` (todo el histórico).
- **KPI de calidad del periodo**: valor actual, referencia (año anterior o periodo anterior, R5), tipo de referencia,
  variación (pp o absoluta) o ND, y serie para la minigráfica.
- **Decisión por campo**: texto fijo del contrato de la interfaz (las del cuaderno).

## 6. Datos de «Tubería»

- **Consultas por día** (`panel-extractions-daily`): día UTC de `requested_at`, `source`, `purpose`, consultas, correctas
  (`ok` y `not_modified`), fallidas, con reintento (`attempt_count > 1`), suma y mediana de `duration_ms`. Sin
  `replay_selection`.
- **Ingesta por día** (`panel-ingestion-daily`): día UTC de `first_ingested_at`, eventos reales nuevos y su origen.
- **Totales** (`panel-pipeline-totals`): consultas, eventos, versiones, cuarentena, primera y última consulta registrada.
  Las versiones solo se muestran como total de la instantánea (no llevan fecha propia) y el diagrama lo dice.
- **Frescura**: `reference_time`, `generated_at` y antigüedad en días (aviso > 7).

## 7. Transiciones

Ninguna persistente. Al publicarse una instantánea nueva, la siguiente comprobación del manifiesto (cada 15 min) carga otra
huella; las cachés se indexan por huella, así que los resúmenes se recalculan solos.
