# Data Model: Cuadro de mando del observatorio en el cuaderno de análisis

**Feature**: `017-notebook-dashboard` · **Fecha**: 2026-12-01

Esta feature **no crea tablas, vistas, esquemas ni funciones**. El único cambio posible en el modelo físico es un índice secundario si la medición de US6 lo justifica (research R10). Este documento define los **conjuntos y reglas comunes** que usan todas las consultas de `db/queries/dashboard.sql`; la lista de consultas y sus columnas está en [contracts/dashboard-queries.md](contracts/dashboard-queries.md).

## Tablas que se leen

| Tabla | Para qué | Índices que ya usa |
|-------|----------|--------------------|
| `core.event_current` | Vistas 1 y 3: eventos, magnitud, profundidad, país, marcas, `first_ingested_at` | `event_current_event_time_idx`, `event_current_magnitude_event_time_idx`, `event_current_country_event_time_idx` (spec 002/008) |
| `core.event_version` | Vista 3: eventos revisados (más de una versión) | clave primaria `(event_id, updated_at)` |
| `core.dim_country` | Vista 1: nombre del país en español | clave primaria |
| `core.extraction` | Vista 2: frescura, ciclos, fallos, duración, reintentos, ejecuciones continuas | clave primaria y `extraction_last_ok_feed_idx` (parcial, `requested_at` de las consultas correctas del feed) |
| `core.quarantine` | Vista 2: cuarentena nueva | clave primaria y la única `(kafka_topic, kafka_partition, kafka_offset)` |

No se lee `replay.*` (principio VI) ni `core.message_log` (ninguna métrica final lo necesita; research R10).

## Conjuntos comunes

### Evento real

Fila de `core.event_current` que **no** es sintética por ninguna de sus dos marcas:

```text
NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY(quality_flags))
```

Es la misma regla que la API (`api/app/filters.py`, `SYNTHETIC_SQL`). Todas las consultas de eventos parten de este conjunto. `core.event_current` solo contiene terremotos: los demás tipos se excluyen en el consumidor (`core.excluded_event`), así que el filtro de tipo ya está aplicado y es el mismo en todos los periodos.

### Consulta del feed en vivo

Fila de `core.extraction` con `source = 'usgs_feed' AND purpose = 'live'`. Las cargas históricas, la recuperación de huecos y la selección de reproducción no son ciclos del productor y quedan fuera de la vista 2.

- **Correcta**: `outcome IN ('ok', 'not_modified')`.
- **Fallo definitivo**: cualquier otro `outcome` (`http_error`, `timeout`, `invalid_json`, `invalid_structure`). Cada fila ya resume todos los intentos (`attempt_count`, hasta `USGS_MAX_ATTEMPTS`), así que una fila con error es un ciclo perdido.

### Ejecución continua del productor

Secuencia máxima de consultas del feed en vivo ordenadas por `requested_at` en la que ningún hueco entre dos consecutivas supera **180 s** (la edad máxima de la comprobación de salud del productor). Empieza en su primera consulta y termina en la última. Se calcula con `lag()` y una suma acumulada de rupturas; no se guarda.

Un evento real del feed **cuenta para el retardo** si su `event_time` cae dentro de una ejecución continua: `[inicio, fin)` de la ejecución. Los ocurridos con el productor parado se recuperan al arrancar con horas de retraso que no son de la tubería (research R6).

### Sin valor

| Campo | Regla | Cómo se presenta |
|-------|-------|------------------|
| `magnitude IS NULL` | Se excluye de la distribución de magnitudes y de los filtros de magnitud; se cuenta aparte | «Sin magnitud: N» en la línea de declaración y junto al gráfico |
| `depth_km IS NULL` | Se excluye del denominador de «profundidad = 10 km»; se cuenta aparte | «Sin profundidad: N» |
| `country_id IS NULL` | Es la categoría «Sin país asignado»; **no** es un valor ausente ni un defecto (principio IV) | Barra propia en el reparto por país, siempre visible |
| Media de 2025 = 0 | La razón no existe | `ratio = NULL` y `ratio_display = 'ND'` |
| Denominador 0 en un porcentaje | El porcentaje no existe | `NULL` y `'ND'` en su columna `*_display` |

## Ventanas

| Vista | Periodo | Extremos | Por qué |
|-------|---------|----------|---------|
| 1. Fenómeno | 24 horas UTC completas anteriores a la hora en curso | `[date_trunc('hour', now()) - interval '24 hours', date_trunc('hour', now()))` | Ventanas fijas de una hora con fin excluido (principio VII); reproducible dentro de la misma hora |
| 1. Ventanas horarias | 24 ventanas de 1 hora dentro del periodo | `generate_series` sobre los extremos; las vacías dan 0 | Recuento por ventanas fijas (enunciado §8.2) |
| 1. Referencia | Año 2025 | `['2025-01-01', '2026-01-01')`, 365 días en el denominador | Comparación equivalente (enunciado §8.4) |
| 2. Tubería | Desde 23 horas antes del inicio de la hora en curso hasta ahora | `[date_trunc('hour', now()) - interval '23 hours', now())` | Incluye la hora en curso, que es la que más importa en operación, y permite que los ciclos por hora sumen el total; los ciclos esperados se calculan con los segundos realmente transcurridos |
| 2. Frescura | Sin ventana | edad de la última consulta correcta del feed en vivo | Es un instante, no un periodo |
| 3. Fuente | 7 días UTC completos anteriores al día en curso | `[date_trunc('day', now()) - interval '7 days', date_trunc('day', now()))` | Con magnitud ≥ 4, 24 horas son unos 40 eventos; una semana da una proporción legible (research R5) |
| 3. Línea base de profundidad 10 km | Año 2025, magnitud ≥ 4 | igual que la referencia de la vista 1 | Mismo filtro en los dos periodos (research R7) |
| 3. Línea base del feed | Todos los eventos reales del feed anteriores al periodo reciente | `event_time < inicio del periodo reciente AND source = 'usgs_feed'` | El catálogo no puede tener magnitudes ausentes (se cargó con magnitud mínima) |

Todas las comparaciones de tiempo usan `timestamptz`; `date_trunc` sobre `now()` se hace en la zona de la sesión, que es UTC en el servidor (`timezone = 'Etc/UTC'`, comprobado al medir). Las consultas lo fijan igualmente con `AT TIME ZONE 'UTC'` donde el resultado depende de ello, para no depender de la zona del cliente (Metabase).

## Objetivos y líneas base

Los objetivos son columnas literales de la consulta de cada métrica, con su origen en un comentario y en una columna de texto `target_source` (research R8). La prueba `test_targets_match_default_configuration` los compara con `compose.yaml`.

| Métrica | Columna de objetivo | Valor | `target_source` |
|---------|---------------------|-------|-----------------|
| Frescura | `target_seconds` | 180 | `healthcheck --max-age del productor` |
| Ciclos | `interval_seconds`, `target_pct` | 60, 95 | `PRODUCER_INTERVAL_SECONDS` |
| Fallos definitivos | `target` | 0 | `USGS_MAX_ATTEMPTS (cada fila ya agota los intentos)` |
| Mediana del retardo | `target_minutes` | 5 | `línea base medida 2026-12-01: 3,3 min` |
| p95 de la duración | `target_ms` | 30000 | `USGS_TIMEOUT_SECONDS` |
| Reintentos medios | `target` | 1.1 | `línea base medida: 1,00-1,02 por día` |
| Cuarentena nueva | `target` | 0 | `línea base: 2 filas reales en todo el histórico` |

Regla de estado: `meets = valor cumple el objetivo`; si el valor no existe (sin datos en la ventana), `meets = NULL` y la vista lo muestra como «sin datos», nunca como «cumple». Un **recuento** (ciclos, fallos, filas de cuarentena) siempre existe: 0 ciclos en la ventana es un valor y da `meets = false`. `NULL` se reserva para la frescura sin ninguna consulta correcta y para las medias y percentiles sin observaciones (retardo, duración, reintentos).

## Medición de coste (US6)

Entidad de la evidencia, no de la base: una fila por consulta, tamaño e índice en `docs/evidence/017/dashboard-benchmark.json`, con los mismos campos que `docs/evidence/002/index-benchmark.json` (consulta, tamaño, índice, mediana y muestras en ms, buffers, nodos del plan) y el equipo y la versión de PostgreSQL en la cabecera. Los datos sintéticos viven en el esquema desechable `bench` de la base local y se borran al terminar.

Generación de `bench` para un tamaño N de eventos:

| Tabla | Filas | Contenido |
|-------|-------|-----------|
| `bench.event_current` | N | Eventos repartidos uniformemente en el tiempo, con la proporción real de `source`, magnitud, profundidad = 10 km, sin país y sintéticos (≈ 3 %), con `first_ingested_at` coherente |
| `bench.event_version` | ≈ 1,02 · N | Una versión por evento más un 2 % de revisiones |
| `bench.extraction` | N | Una consulta del feed en vivo por minuto, con la proporción real de resultados y de `attempt_count`, terminando en `now()` |
| `bench.quarantine` | N / 1.000 | Filas repartidas en el tiempo |

`bench` se crea con `CREATE TABLE bench.<t> (LIKE core.<t> INCLUDING ALL)`, que copia también los índices que ya existen, así que la medición «sin índice nuevo» es el estado actual del modelo.
