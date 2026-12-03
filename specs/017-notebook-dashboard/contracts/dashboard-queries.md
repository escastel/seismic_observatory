# Contrato: `db/queries/dashboard.sql`

Es la **definición única** de las métricas del cuadro de mando. La consumen el cuaderno `notebooks/02-dashboard.ipynb`, las pruebas `tests/db/test_dashboard_queries.py`, el banco `tests/benchmark/dashboard_benchmark.py` y, en la spec 018, Metabase. Cambiar un nombre o una columna es un cambio de contrato: actualiza este documento y las pruebas en el mismo cambio.

> **Nota (spec 018)**: las cinco consultas de la vista 1 admiten ahora variables de sesión opcionales `dash.*` y hay tres consultas nuevas (`phenomenon-daily`, `phenomenon-coverage`, `filter-countries`; 22 en total). La regla «sin parámetros» pasa a ser «sin parámetros **obligatorios**»: sin definir ninguna variable, los resultados son los de este contrato. Detalle en [contracts/dashboard-parameters.md de la 018](../../018-colab-streamlit-dashboard/contracts/dashboard-parameters.md).

## Formato

Igual que `db/queries/quality.sql`:

```sql
-- name: <slug-en-inglés>
-- Denominador: <conjunto sobre el que se cuenta, en español>.
-- Familia: <fenómeno | tubería | fuente>. Vista <1|2|3>. <Objetivo y origen, o «Sin objetivo: …»>.
SELECT ...;
```

- Cabecera del fichero: propósito, orden de ejecución (`psql -f` o una consulta suelta) y las reglas comunes (evento real, ventanas, sin contadores acumulados), con enlace a `specs/017-notebook-dashboard/data-model.md`.
- Una sentencia por bloque, terminada en `;`, sin parámetros, sin `SET`, sin tablas temporales ni funciones nuevas.
- Todas las tablas calificadas con `core.`.
- Nombres de columnas en inglés, `snake_case`. Columnas de texto para mostrar con sufijo `_display`.
- Instantes como `timestamptz`; duraciones en la unidad que dice el nombre (`_seconds`, `_minutes`, `_ms`); porcentajes de 0 a 100 redondeados a 2 decimales con `_pct`; diferencias en puntos porcentuales con `_pp`.

## Consultas

Las columnas en **negrita** son las que dibuja el cuaderno; el resto son contexto de la línea de declaración o de la evidencia.

### Vista 1 · Fenómeno (sin objetivo)

| Nombre | Filas | Columnas | Denominador |
|--------|-------|----------|-------------|
| `phenomenon-summary` | 1 | `period_start`, `period_end`, **`events`**, `events_m4`, `magnitude_null`, `depth_null`, **`no_country`**, **`no_country_pct`**, **`max_magnitude`**, `max_magnitude_display` | Eventos reales del periodo de la vista 1 |
| `phenomenon-vs-2025` | 1 | `recent_start`, `recent_end`, **`recent_m4`**, `baseline_year`, `baseline_events`, `baseline_days`, **`daily_mean`**, `ratio`, **`ratio_display`**, `filters_display` | Eventos reales de magnitud ≥ 4 del periodo y de 2025; 365 días, también los que no tuvieron eventos |
| `phenomenon-hourly` | 24 | `window_start`, `window_end`, **`events`** | Eventos reales del periodo, por ventana de 1 hora UTC, fin excluido |
| `phenomenon-by-country` | ≤ 12 | `sort_order`, **`country`**, **`events`**, `is_no_country`, `is_other` | Eventos reales del periodo: los 10 países con más eventos, «Otros países» (el resto agregado) y «Sin país asignado» |
| `phenomenon-magnitude-bins` | variable | `bin_from`, `bin_to`, **`bin_display`**, **`events`** | Eventos reales del periodo **con magnitud**, en intervalos de 0,5 |

Invariantes (pruebas): `sum(hourly.events) = summary.events`; `sum(by-country.events) = summary.events`; `sum(magnitude-bins.events) + summary.magnitude_null = summary.events`; `vs-2025.recent_m4 = summary.events_m4`.

### Vista 2 · Tubería (con objetivo y estado)

| Nombre | Filas | Columnas | Denominador |
|--------|-------|----------|-------------|
| `pipeline-freshness` | 1 | `last_ok_at`, **`age_seconds`**, `target_seconds`, **`meets`**, `target_source` | Consultas correctas del feed en vivo (la más reciente) |
| `pipeline-cycles` | 1 | `window_start`, `window_end`, **`registered`**, **`expected`**, **`pct`**, `interval_seconds`, `target_pct`, **`meets`**, `target_source` | Consultas del feed en vivo de la ventana de la vista 2 frente a `segundos transcurridos / intervalo` |
| `pipeline-cycles-hourly` | 24 | `window_start`, `window_end`, **`registered`**, **`expected`**, `is_partial` | Igual, por hora; la última hora es la hora en curso (`is_partial = true`) y su esperado es proporcional a lo transcurrido |
| `pipeline-failures` | 1 | **`definitive_failures`**, `by_outcome_display`, `target`, **`meets`**, `target_source` | Consultas del feed en vivo de la ventana con resultado distinto de correcto |
| `pipeline-ingestion-delay` | 1 | **`events`**, `runs`, **`median_minutes`**, `target_minutes`, **`meets`**, `target_source` | Eventos reales del feed ocurridos dentro de una ejecución continua del productor en la ventana |
| `pipeline-request-duration` | 1 | `requests`, `p50_ms`, **`p95_ms`**, `target_ms`, **`meets`**, `target_source` | Consultas del feed en vivo de la ventana (duración total con reintentos) |
| `pipeline-retries` | 1 | `cycles`, **`mean_attempts`**, `target`, **`meets`**, `target_source` | Consultas del feed en vivo de la ventana |
| `pipeline-new-quarantine` | 1 | **`rows`**, `target`, **`meets`**, `target_source` | Filas reales (no sintéticas) de `core.quarantine` de la ventana |

Invariantes (pruebas): `sum(cycles-hourly.registered) = cycles.registered`; `sum(cycles-hourly.expected) = cycles.expected` (redondeo aparte); `meets` es `NULL` cuando no hay datos en la ventana; cada `target*` coincide con `compose.yaml` (research R8).

### Vista 3 · Fuente (con línea base, sin estado)

| Nombre | Filas | Columnas | Denominador |
|--------|-------|----------|-------------|
| `source-depth-10km` | 1 | `recent_start`, `recent_end`, `recent_events`, `recent_10km`, **`recent_pct`**, `baseline_year`, `baseline_events`, `baseline_10km`, **`baseline_pct`**, **`diff_pp`**, `depth_null`, `filters_display` | Eventos reales de magnitud ≥ 4 con profundidad, de los 7 días recientes y de 2025 |
| `source-missing-magnitude` | 1 | `recent_events`, `recent_null`, **`recent_pct`**, `baseline_events`, `baseline_null`, **`baseline_pct`**, **`diff_pp`**, `filters_display` | Eventos reales del feed de los 7 días recientes y anteriores a ellos |
| `source-revised` | 1 | `recent_events`, `recent_revised`, **`recent_pct`**, `baseline_events`, `baseline_revised`, **`baseline_pct`**, **`diff_pp`** | Eventos reales del feed con más de una versión en `core.event_version`, mismos periodos |
| `source-negative-depth` | 1 | `recent_events`, `recent_flagged`, **`recent_pct`**, `baseline_events`, `baseline_flagged`, **`baseline_pct`**, **`diff_pp`** | Eventos reales del feed con la marca `negative_depth`, mismos periodos |
| `source-mag-types` | variable | **`mag_type`**, `recent_events`, **`recent_pct`**, `baseline_events`, **`baseline_pct`** | Eventos reales del feed con tipo de magnitud, mismos periodos; los tipos con menos del 1 % en los dos periodos se agregan en «otros» |
| `source-depth-10km-by-magnitude` | 3 | `sort_order`, **`band`**, `events`, **`pct_10km`** | Eventos reales con profundidad de todo el histórico, por banda de magnitud (< 2,5; 2,5–4; ≥ 4): explica por qué la línea base exige el mismo filtro |

Invariantes (pruebas): `diff_pp = recent_pct - baseline_pct`; `sum(mag-types.recent_pct) = 100` (redondeo aparte); ninguna consulta cuenta sintéticos ni reproducción.

## Reglas para quien consuma el fichero (cuaderno, Metabase)

- No recalcular ninguna métrica: si hace falta otra cifra, se añade una consulta aquí.
- Mostrar `*_display` tal cual cuando exista (trae `ND`).
- Dibujar `meets` solo en la vista 2; `meets = NULL` es «sin datos», nunca «cumple».
- Repetir la línea de declaración: periodo (`*_start`, `*_end`, UTC, fin excluido), filtros (`filters_display` o «Ninguno salvo excluir sintéticos»), unidad y registros sin valor.
