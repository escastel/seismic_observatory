# Medición del coste de las consultas del cuadro de mando (Q16)

- Fecha (UTC): 2026-12-02T23:23:03Z
- Servidor: PostgreSQL 16.4 (Debian 16.4-1.pgdg120+2) on x86_64-pc-linux-gnu, compiled by gcc (Debian 12.2.0-14) 12.2.0, 64-bit; shared_buffers 128MB, work_mem 4MB
- Cliente: Linux 6.18.58.1-microsoft-standard-WSL2 x86_64, Python 3.11.10; 12 CPU y 7.6 GiB visibles en el contenedor
- Orden: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m tests.benchmark.dashboard_benchmark`
- Base: la **local**; el banco rechaza cualquier otro servidor y no toca la nube.

## Procedimiento

1. Se crea el esquema desechable `bench` con `CREATE TABLE bench.<t> (LIKE core.<t> INCLUDING ALL)` para `event_current`, `event_version`, `extraction` y `quarantine`; así hereda los índices que existen hoy y «sin índice nuevo» es el estado actual del modelo.
2. Las 22 consultas de `db/queries/dashboard.sql` se reescriben de `core.<tabla>` a `bench.<tabla>` solo para esas cuatro tablas; `dim_country` y `dim_date` se leen de `core`.
3. Para cada tamaño (10.000, 100.000, 1.000.000 eventos) se cargan datos sintéticos generados en SQL, con el último dato en el instante de arranque de la carga: un evento y una consulta del feed por minuto; el 70 % más antiguo de los eventos del catálogo y el resto del feed; un 2 % sin magnitud (Gutenberg-Richter con b = 1 desde M1, tope en M8), un 1 % sin profundidad y un 40 % con profundidad de 10 km; un 30 % sin país; un 3 % sintéticos (mitad por el prefijo del identificador y mitad por la marca de calidad); `first_ingested_at` de 1 a 9 minutos tras el evento en los del feed y un día tras el evento en los del catálogo; una versión por evento más una revisión para el 2 %; `extraction` con un 0,5 % de peticiones de catálogo, 88 % `ok`, 10 % `not_modified`, 1,5 % `http_error`, 0,3 % `timeout` y 0,2 % `invalid_json`, y `attempt_count` 1 (98 %), 2 (1,5 %) o 3 (0,5 %); `quarantine` con N / 1.000 filas repartidas en el periodo. Las proporciones de origen, de resultados y de intentos no vienen fijadas por el modelo de datos y son una suposición de este banco. Después, `VACUUM (ANALYZE)`.
4. Cada consulta se ejecuta con `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`: un calentamiento y 5 medidas; se anota la mediana del tiempo y los búferes compartidos `hit` (en caché) y `read` (leídos) del nodo superior de la ejecución mediana. El tamaño de cada tabla (con sus índices) y de cada índice sale de `pg_total_relation_size` y `pg_relation_size`.
5. Primero con los índices actuales; después se crea cada candidato (`extraction (source, purpose, requested_at)` y `quarantine (quarantined_at)`), se analiza la tabla, se miden las consultas que leen esa tabla y se elimina.
6. Regla fijada antes de medir (research R10): una consulta es candidata si con el tamaño mayor su plan tiene `Seq Scan` sobre una tabla de más de 100.000 filas y tarda más de 50 ms; el índice se conserva si es al menos 2 veces más rápida con él.
7. El esquema `bench` se elimina al terminar, también si la medición falla.

## Consultas candidatas con 1.000.000 eventos

| Consulta | Mediana (ms) | Seq Scan sobre más de 100.000 filas | Candidata |
|---|---:|---|---|
| `phenomenon-summary` | 1,070 | — | no |
| `phenomenon-vs-2025` | 0,063 | — | no |
| `phenomenon-hourly` | 3,579 | — | no |
| `phenomenon-daily` | 1,128 | — | no |
| `phenomenon-by-country` | 0,877 | — | no |
| `phenomenon-magnitude-bins` | 0,812 | — | no |
| `phenomenon-coverage` | 1023,328 | `extraction` | sí |
| `filter-countries` | 247,275 | `event_current` | sí |
| `pipeline-freshness` | 0,022 | — | no |
| `pipeline-cycles` | 173,642 | `extraction` | sí |
| `pipeline-cycles-hourly` | 2402,175 | `extraction` | sí |
| `pipeline-failures` | 66,818 | `extraction` | sí |
| `pipeline-ingestion-delay` | 272,115 | `extraction` | sí |
| `pipeline-request-duration` | 112,109 | `extraction` | sí |
| `pipeline-retries` | 105,586 | `extraction` | sí |
| `pipeline-new-quarantine` | 0,196 | — | no |
| `source-depth-10km` | 0,039 | — | no |
| `source-missing-magnitude` | 193,957 | `event_current` | sí |
| `source-revised` | 602,557 | `event_current` | sí |
| `source-negative-depth` | 204,729 | `event_current` | sí |
| `source-mag-types` | 161,850 | `event_current` | sí |
| `source-depth-10km-by-magnitude` | 160,261 | `event_current` | sí |
| `phenomenon-summary@720h-m4-country` | 31,086 | — | no |

## Decisión de índices con 1.000.000 eventos

| Índice | Consultas | Sin índice / con índice | Decisión |
|---|---|---|---|
| `extraction_source_purpose_requested` | `phenomenon-coverage`, `pipeline-freshness`, `pipeline-cycles`, `pipeline-cycles-hourly`, `pipeline-failures`, `pipeline-ingestion-delay`, `pipeline-request-duration`, `pipeline-retries` | `phenomenon-coverage` ×1,0; `pipeline-freshness` ×1,1; `pipeline-cycles` ×523,0; `pipeline-cycles-hourly` ×23,3; `pipeline-failures` ×222,7; `pipeline-ingestion-delay` ×53,0; `pipeline-request-duration` ×325,0; `pipeline-retries` ×318,0 | conservar: la mejor consulta candidata es ×523,0 más rápida (umbral ×2) |
| `event_current_source_event_time` | `phenomenon-summary`, `phenomenon-vs-2025`, `phenomenon-hourly`, `phenomenon-daily`, `phenomenon-by-country`, `phenomenon-magnitude-bins`, `phenomenon-coverage`, `filter-countries`, `pipeline-ingestion-delay`, `source-depth-10km`, `source-missing-magnitude`, `source-revised`, `source-negative-depth`, `source-mag-types`, `source-depth-10km-by-magnitude`, `phenomenon-summary@720h-m4-country` | `phenomenon-summary` ×1,0; `phenomenon-vs-2025` ×0,6; `phenomenon-hourly` ×1,0; `phenomenon-daily` ×0,8; `phenomenon-by-country` ×0,8; `phenomenon-magnitude-bins` ×0,8; `phenomenon-coverage` ×1,0; `filter-countries` ×1,0; `pipeline-ingestion-delay` ×1,0; `source-depth-10km` ×0,8; `source-missing-magnitude` ×1,4; `source-revised` ×1,1; `source-negative-depth` ×1,2; `source-mag-types` ×1,4; `source-depth-10km-by-magnitude` ×1,1; `phenomenon-summary@720h-m4-country` ×1,0 | descartar: la mejor consulta candidata solo es ×1,4 más rápida (umbral ×2) |
| `quarantine_quarantined_at` | `pipeline-new-quarantine` | `pipeline-new-quarantine` ×13,1 | descartar: ninguna consulta cumple la regla de candidata (Seq Scan sobre más de 100.000 filas y más de 50 ms) |

## Tamaño de tablas e índices

### 10.000 eventos

| Tabla | Filas | Tabla con índices y TOAST | Solo la tabla | Índices |
|---|---:|---:|---:|---|
| `event_current` | 10.000 | 3,05 MiB | 1,60 MiB | `event_current_country_id_event_time_idx` 0,32 MiB; `event_current_event_time_idx` 0,23 MiB; `event_current_magnitude_event_time_idx` 0,32 MiB; `event_current_pkey` 0,53 MiB |
| `event_version` | 10.209 | 5,44 MiB | 4,70 MiB | `event_version_pkey` 0,70 MiB |
| `extraction` | 10.000 | 2,11 MiB | 1,60 MiB | `extraction_pkey` 0,23 MiB; `extraction_requested_at_idx` 0,23 MiB |
| `quarantine` | 10 | 0,08 MiB | 0,01 MiB | `quarantine_kafka_topic_kafka_partition_kafka_offset_key` 0,02 MiB; `quarantine_pkey` 0,02 MiB |

### 100.000 eventos

| Tabla | Filas | Tabla con índices y TOAST | Solo la tabla | Índices |
|---|---:|---:|---:|---|
| `event_current` | 100.000 | 29,48 MiB | 15,95 MiB | `event_current_country_id_event_time_idx` 3,03 MiB; `event_current_event_time_idx` 2,16 MiB; `event_current_magnitude_event_time_idx` 3,03 MiB; `event_current_pkey` 5,28 MiB |
| `event_version` | 101.982 | 56,31 MiB | 49,51 MiB | `event_version_pkey` 6,76 MiB |
| `extraction` | 100.000 | 20,30 MiB | 15,95 MiB | `extraction_pkey` 2,16 MiB; `extraction_requested_at_idx` 2,16 MiB |
| `quarantine` | 100 | 0,09 MiB | 0,02 MiB | `quarantine_kafka_topic_kafka_partition_kafka_offset_key` 0,02 MiB; `quarantine_pkey` 0,02 MiB |

### 1.000.000 eventos

| Tabla | Filas | Tabla con índices y TOAST | Solo la tabla | Índices |
|---|---:|---:|---:|---|
| `event_current` | 1.000.000 | 296,89 MiB | 163,52 MiB | `event_current_country_id_event_time_idx` 30,10 MiB; `event_current_event_time_idx` 21,45 MiB; `event_current_magnitude_event_time_idx` 30,10 MiB; `event_current_pkey` 51,65 MiB |
| `event_version` | 1.020.216 | 566,04 MiB | 497,86 MiB | `event_version_pkey` 68,02 MiB |
| `extraction` | 1.000.000 | 202,41 MiB | 159,45 MiB | `extraction_pkey` 21,45 MiB; `extraction_requested_at_idx` 21,45 MiB |
| `quarantine` | 1.000 | 0,31 MiB | 0,17 MiB | `quarantine_kafka_topic_kafka_partition_kafka_offset_key` 0,06 MiB; `quarantine_pkey` 0,04 MiB |

## Mediciones

### `phenomenon-summary`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,890 | 36 | 0 | — | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 1,177 | 36 | 0 | 0,41 MiB | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 0,955 | 36 | 0 | — | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 1,301 | 36 | 0 | 3,90 MiB | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 1,070 | 37 | 0 | — | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 1,038 | 37 | 0 | 38,76 MiB | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |

### `phenomenon-vs-2025`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,049 | 4 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 10.000 | `event_current_source_event_time` | 0,078 | 4 | 0 | 0,41 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 100.000 | índices actuales | 0,049 | 6 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 100.000 | `event_current_source_event_time` | 0,105 | 6 | 0 | 3,90 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 1.000.000 | índices actuales | 0,063 | 6 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 0,100 | 6 | 0 | 38,76 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |

### `phenomenon-hourly`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 3,372 | 36 | 0 | — | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 3,948 | 36 | 0 | 0,41 MiB | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 3,520 | 36 | 0 | — | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 4,007 | 36 | 0 | 3,90 MiB | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 3,579 | 37 | 0 | — | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 3,676 | 37 | 0 | 38,76 MiB | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |

### `phenomenon-daily`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 1,068 | 36 | 0 | — | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 1,072 | 36 | 0 | 0,41 MiB | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 1,106 | 36 | 0 | — | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 1,421 | 36 | 0 | 3,90 MiB | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 1,128 | 37 | 0 | — | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 1,434 | 37 | 0 | 38,76 MiB | Sort → Result → CTE Scan → Aggregate → Nested Loop → Function Scan → Materialize → Index Scan using event_current_event_time_idx |

### `phenomenon-by-country`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,853 | 38 | 0 | — | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx → WindowAgg → Append → Hash Join → Seq Scan → Hash |
| 10.000 | `event_current_source_event_time` | 0,830 | 38 | 0 | 0,41 MiB | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx → WindowAgg → Append → Hash Join → Seq Scan → Hash |
| 100.000 | índices actuales | 0,877 | 38 | 0 | — | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx → WindowAgg → Append → Hash Join → Seq Scan → Hash |
| 100.000 | `event_current_source_event_time` | 0,992 | 38 | 0 | 3,90 MiB | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx → WindowAgg → Append → Hash Join → Seq Scan → Hash |
| 1.000.000 | índices actuales | 0,877 | 39 | 0 | — | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx → WindowAgg → Append → Hash Join → Seq Scan → Hash |
| 1.000.000 | `event_current_source_event_time` | 1,122 | 39 | 0 | 38,76 MiB | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx → WindowAgg → Append → Hash Join → Seq Scan → Hash |

### `phenomenon-magnitude-bins`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,767 | 36 | 0 | — | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 0,735 | 36 | 0 | 0,41 MiB | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 0,791 | 36 | 0 | — | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 0,858 | 36 | 0 | 3,90 MiB | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 0,812 | 37 | 0 | — | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 0,983 | 37 | 0 | 38,76 MiB | Sort → Result → Aggregate → Nested Loop → CTE Scan → Index Scan using event_current_event_time_idx |

### `phenomenon-coverage`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 9,407 | 413 | 0 | — | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 10.000 | `extraction_source_purpose_requested` | 8,697 | 259 | 0 | 0,41 MiB | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Index Scan using ix_bench_extraction_spr → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 10.000 | `event_current_source_event_time` | 9,083 | 413 | 0 | 0,41 MiB | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 100.000 | índices actuales | 95,567 | 4.085 | 0 | — | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 100.000 | `extraction_source_purpose_requested` | 91,491 | 2.539 | 0 | 3,90 MiB | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Index Scan using ix_bench_extraction_spr → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 100.000 | `event_current_source_event_time` | 95,802 | 4.085 | 0 | 3,90 MiB | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 1.000.000 | índices actuales | 1023,328 | 11.046 | 29.776 | — | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Gather → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 1051,622 | 8.158 | 32.664 | 38,76 MiB | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Gather → Limit → Index Scan using event_current_event_time_idx → Function Scan |
| 1.000.000 | `event_current_source_event_time` | 1051,477 | 9.752 | 31.070 | 38,76 MiB | Sort → Seq Scan → Result → Append → Subquery Scan → WindowAgg → CTE Scan → Aggregate → Nested Loop → Gather → Limit → Index Scan using event_current_event_time_idx → Function Scan |

### `filter-countries`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 4,499 | 207 | 0 | — | Sort → Aggregate → Hash Join → Seq Scan → Hash |
| 10.000 | `event_current_source_event_time` | 4,604 | 207 | 0 | 0,41 MiB | Sort → Aggregate → Hash Join → Seq Scan → Hash |
| 100.000 | índices actuales | 31,834 | 2.056 | 0 | — | Sort → Aggregate → Gather Merge → Hash Join → Seq Scan → Hash |
| 100.000 | `event_current_source_event_time` | 38,023 | 2.056 | 0 | 3,90 MiB | Sort → Aggregate → Gather Merge → Hash Join → Seq Scan → Hash |
| 1.000.000 | índices actuales | 247,275 | 605 | 20.353 | — | Sort → Aggregate → Gather Merge → Hash Join → Seq Scan → Hash |
| 1.000.000 | `event_current_source_event_time` | 236,896 | 2.583 | 18.375 | 38,76 MiB | Sort → Aggregate → Gather Merge → Hash Join → Seq Scan → Hash |

### `pipeline-freshness`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,018 | 3 | 0 | — | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 10.000 | `extraction_source_purpose_requested` | 0,015 | 3 | 0 | 0,41 MiB | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 100.000 | índices actuales | 0,017 | 3 | 0 | — | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 100.000 | `extraction_source_purpose_requested` | 0,019 | 3 | 0 | 3,90 MiB | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 1.000.000 | índices actuales | 0,022 | 4 | 0 | — | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 1.000.000 | `extraction_source_purpose_requested` | 0,020 | 4 | 0 | 38,76 MiB | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |

### `pipeline-cycles`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 1,532 | 205 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,303 | 10 | 0 | 0,41 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Only Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 15,382 | 2.041 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,325 | 11 | 0 | 3,90 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Only Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 173,642 | 5.857 | 14.552 | — | Nested Loop → Result → CTE Scan → Aggregate → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,332 | 11 | 0 | 38,76 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Only Scan using ix_bench_extraction_spr |

### `pipeline-cycles-hourly`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 18,497 | 205 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Materialize → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,614 | 108 | 0 | 0,41 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 308,761 | 2.041 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Materialize → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 7,562 | 131 | 0 | 3,90 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 2402,175 | 6.017 | 14.392 | — | Sort → Aggregate → Nested Loop → Function Scan → Materialize → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 103,283 | 131 | 0 | 38,76 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using ix_bench_extraction_spr |

### `pipeline-failures`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,838 | 205 | 0 | — | Aggregate → Sort → Nested Loop → Result → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,294 | 39 | 0 | 0,41 MiB | Aggregate → Sort → Nested Loop → Result → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 23,966 | 2.041 | 0 | — | Aggregate → Sort → Nested Loop → Result → Gather → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,304 | 39 | 0 | 3,90 MiB | Aggregate → Sort → Nested Loop → Result → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 66,818 | 6.593 | 13.816 | — | Aggregate → Sort → Nested Loop → Result → Gather → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,300 | 40 | 0 | 38,76 MiB | Aggregate → Sort → Nested Loop → Result → Index Scan using ix_bench_extraction_spr |

### `pipeline-ingestion-delay`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 6,949 | 241 | 0 | — | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 10.000 | `extraction_source_purpose_requested` | 5,495 | 46 | 0 | 0,41 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Index Only Scan using ix_bench_extraction_spr → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 7,336 | 241 | 0 | 0,41 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 29,095 | 2.076 | 0 | — | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 100.000 | `extraction_source_purpose_requested` | 4,992 | 46 | 0 | 3,90 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Index Only Scan using ix_bench_extraction_spr → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 27,766 | 2.076 | 0 | 3,90 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 272,115 | 6.758 | 13.688 | — | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 1.000.000 | `extraction_source_purpose_requested` | 5,131 | 48 | 0 | 38,76 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Index Only Scan using ix_bench_extraction_spr → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 262,869 | 5.279 | 15.167 | 38,76 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |

### `pipeline-request-duration`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,195 | 205 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,384 | 39 | 0 | 0,41 MiB | Subquery Scan → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 23,329 | 2.041 | 0 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,327 | 39 | 0 | 3,90 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 112,109 | 7.169 | 13.240 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,345 | 40 | 0 | 38,76 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |

### `pipeline-retries`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,250 | 205 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,308 | 39 | 0 | 0,41 MiB | Subquery Scan → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 22,334 | 2.041 | 0 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,314 | 39 | 0 | 3,90 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 105,586 | 7.937 | 12.472 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,332 | 40 | 0 | 38,76 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |

### `pipeline-new-quarantine`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,016 | 1 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `quarantine_quarantined_at` | 0,020 | 1 | 0 | 0,02 MiB | Subquery Scan → Aggregate → Seq Scan |
| 100.000 | índices actuales | 0,031 | 3 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 100.000 | `quarantine_quarantined_at` | 0,030 | 3 | 0 | 0,02 MiB | Subquery Scan → Aggregate → Seq Scan |
| 1.000.000 | índices actuales | 0,196 | 22 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 1.000.000 | `quarantine_quarantined_at` | 0,015 | 3 | 0 | 0,04 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_quarantine_at |

### `source-depth-10km`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,038 | 4 | 0 | — | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 10.000 | `event_current_source_event_time` | 0,045 | 4 | 0 | 0,41 MiB | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 100.000 | índices actuales | 0,038 | 6 | 0 | — | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 100.000 | `event_current_source_event_time` | 0,050 | 6 | 0 | 3,90 MiB | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 1.000.000 | índices actuales | 0,039 | 6 | 0 | — | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 0,046 | 6 | 0 | 38,76 MiB | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |

### `source-missing-magnitude`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,826 | 201 | 0 | — | Nested Loop → Aggregate → Index Scan using event_current_event_time_idx → CTE Scan |
| 10.000 | `event_current_source_event_time` | 1,624 | 44 | 0 | 0,41 MiB | Nested Loop → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 100.000 | índices actuales | 32,104 | 2.041 | 0 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 100.000 | `event_current_source_event_time` | 29,185 | 729 | 0 | 3,90 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 1.000.000 | índices actuales | 193,957 | 1.153 | 19.777 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 136,355 | 7.569 | 0 | 38,76 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |

### `source-revised`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 6,368 | 291 | 0 | — | Nested Loop → Aggregate → Hash Join → Index Only Scan using event_version_pkey → Hash → Index Scan using event_current_event_time_idx → CTE Scan |
| 10.000 | `event_current_source_event_time` | 4,674 | 134 | 0 | 0,41 MiB | Nested Loop → Aggregate → Hash Join → Index Only Scan using event_version_pkey → Hash → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 100.000 | índices actuales | 66,242 | 3.809 | 0 | — | Nested Loop → Aggregate → Gather → Hash Join → Seq Scan → Hash → Index Only Scan using event_version_pkey → CTE Scan |
| 100.000 | `event_current_source_event_time` | 64,169 | 2.468 | 0 | 3,90 MiB | Nested Loop → Aggregate → Gather → Hash Join → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → Hash → Index Only Scan using event_version_pkey → CTE Scan |
| 1.000.000 | índices actuales | 602,557 | 319.976 | 19.297 | — | Nested Loop → Aggregate → Gather → Hash Join → Seq Scan → Hash → Index Only Scan using event_version_pkey → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 544,236 | 325.854 | 0 | 38,76 MiB | Nested Loop → Aggregate → Gather → Hash Join → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → Hash → Index Only Scan using event_version_pkey → CTE Scan |

### `source-negative-depth`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,774 | 201 | 0 | — | Nested Loop → Aggregate → Index Scan using event_current_event_time_idx → CTE Scan |
| 10.000 | `event_current_source_event_time` | 1,652 | 44 | 0 | 0,41 MiB | Nested Loop → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 100.000 | índices actuales | 31,651 | 2.041 | 0 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 100.000 | `event_current_source_event_time` | 31,010 | 729 | 0 | 3,90 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 1.000.000 | índices actuales | 204,729 | 2.209 | 18.721 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 176,710 | 7.569 | 0 | 38,76 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |

### `source-mag-types`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,290 | 201 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx → CTE Scan → Nested Loop |
| 10.000 | `event_current_source_event_time` | 1,241 | 44 | 0 | 0,41 MiB | Sort → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan → Nested Loop |
| 100.000 | índices actuales | 30,192 | 2.049 | 0 | — | Sort → Aggregate → Gather Merge → Seq Scan → CTE Scan → Nested Loop |
| 100.000 | `event_current_source_event_time` | 22,651 | 729 | 0 | 3,90 MiB | Sort → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan → Nested Loop |
| 1.000.000 | índices actuales | 161,850 | 2.513 | 18.433 | — | Sort → Aggregate → Gather Merge → Seq Scan → CTE Scan → Nested Loop |
| 1.000.000 | `event_current_source_event_time` | 116,470 | 7.585 | 0 | 38,76 MiB | Sort → Aggregate → Gather Merge → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan → Nested Loop |

### `source-depth-10km-by-magnitude`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,810 | 205 | 0 | — | Merge Join → Sort → Values Scan → Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `event_current_source_event_time` | 2,826 | 205 | 0 | 0,41 MiB | Merge Join → Sort → Values Scan → Subquery Scan → Aggregate → Seq Scan |
| 100.000 | índices actuales | 27,123 | 2.048 | 0 | — | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |
| 100.000 | `event_current_source_event_time` | 28,296 | 2.048 | 0 | 3,90 MiB | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |
| 1.000.000 | índices actuales | 160,261 | 3.375 | 17.569 | — | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |
| 1.000.000 | `event_current_source_event_time` | 144,814 | 6.245 | 14.699 | 38,76 MiB | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |

### `phenomenon-summary@720h-m4-country`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 5,514 | 201 | 0 | — | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 5,843 | 201 | 0 | 0,41 MiB | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 28,545 | 1.003 | 0 | — | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 29,536 | 1.003 | 0 | 3,90 MiB | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 31,086 | 1.004 | 0 | — | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 30,533 | 1.004 | 0 | 38,76 MiB | Aggregate → Result → CTE Scan → Nested Loop → Index Scan using event_current_event_time_idx |

