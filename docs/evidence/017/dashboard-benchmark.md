# Medición del coste de las consultas del cuadro de mando (Q16)

- Fecha (UTC): 2026-12-01T11:45:44Z
- Servidor: PostgreSQL 16.4 (Debian 16.4-1.pgdg120+2) on x86_64-pc-linux-gnu, compiled by gcc (Debian 12.2.0-14) 12.2.0, 64-bit; shared_buffers 128MB, work_mem 4MB
- Cliente: Linux 6.18.58.1-microsoft-standard-WSL2 x86_64, Python 3.11.10; 12 CPU y 7.6 GiB visibles en el contenedor
- Orden: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m tests.benchmark.dashboard_benchmark`
- Base: la **local**; el banco rechaza cualquier otro servidor y no toca la nube.

## Procedimiento

1. Se crea el esquema desechable `bench` con `CREATE TABLE bench.<t> (LIKE core.<t> INCLUDING ALL)` para `event_current`, `event_version`, `extraction` y `quarantine`; así hereda los índices que existen hoy y «sin índice nuevo» es el estado actual del modelo.
2. Las 19 consultas de `db/queries/dashboard.sql` se reescriben de `core.<tabla>` a `bench.<tabla>` solo para esas cuatro tablas; `dim_country` y `dim_date` se leen de `core`.
3. Para cada tamaño (10.000, 100.000, 1.000.000 eventos) se cargan datos sintéticos generados en SQL, con el último dato en el instante de arranque de la carga: un evento y una consulta del feed por minuto; el 70 % más antiguo de los eventos del catálogo y el resto del feed; un 2 % sin magnitud (Gutenberg-Richter con b = 1 desde M1, tope en M8), un 1 % sin profundidad y un 40 % con profundidad de 10 km; un 30 % sin país; un 3 % sintéticos (mitad por el prefijo del identificador y mitad por la marca de calidad); `first_ingested_at` de 1 a 9 minutos tras el evento en los del feed y un día tras el evento en los del catálogo; una versión por evento más una revisión para el 2 %; `extraction` con un 0,5 % de peticiones de catálogo, 88 % `ok`, 10 % `not_modified`, 1,5 % `http_error`, 0,3 % `timeout` y 0,2 % `invalid_json`, y `attempt_count` 1 (98 %), 2 (1,5 %) o 3 (0,5 %); `quarantine` con N / 1.000 filas repartidas en el periodo. Las proporciones de origen, de resultados y de intentos no vienen fijadas por el modelo de datos y son una suposición de este banco. Después, `VACUUM (ANALYZE)`.
4. Cada consulta se ejecuta con `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`: un calentamiento y 5 medidas; se anota la mediana del tiempo y los búferes compartidos `hit` (en caché) y `read` (leídos) del nodo superior de la ejecución mediana. El tamaño de cada tabla (con sus índices) y de cada índice sale de `pg_total_relation_size` y `pg_relation_size`.
5. Primero con los índices actuales; después se crea cada candidato (`extraction (source, purpose, requested_at)` y `quarantine (quarantined_at)`), se analiza la tabla, se miden las consultas que leen esa tabla y se elimina.
6. Regla fijada antes de medir (research R10): una consulta es candidata si con el tamaño mayor su plan tiene `Seq Scan` sobre una tabla de más de 100.000 filas y tarda más de 50 ms; el índice se conserva si es al menos 2 veces más rápida con él.
7. El esquema `bench` se elimina al terminar, también si la medición falla.

## Consultas candidatas con 1.000.000 eventos

| Consulta | Mediana (ms) | Seq Scan sobre más de 100.000 filas | Candidata |
|---|---:|---|---|
| `phenomenon-summary` | 0,651 | — | no |
| `phenomenon-vs-2025` | 0,029 | — | no |
| `phenomenon-hourly` | 99,603 | — | no |
| `phenomenon-by-country` | 0,672 | — | no |
| `phenomenon-magnitude-bins` | 0,602 | — | no |
| `pipeline-freshness` | 0,018 | — | no |
| `pipeline-cycles` | 171,730 | `extraction` | sí |
| `pipeline-cycles-hourly` | 2348,877 | `extraction` | sí |
| `pipeline-failures` | 59,190 | `extraction` | sí |
| `pipeline-ingestion-delay` | 260,121 | `extraction` | sí |
| `pipeline-request-duration` | 105,577 | `extraction` | sí |
| `pipeline-retries` | 105,889 | `extraction` | sí |
| `pipeline-new-quarantine` | 0,202 | — | no |
| `source-depth-10km` | 0,049 | — | no |
| `source-missing-magnitude` | 245,128 | `event_current` | sí |
| `source-revised` | 616,062 | `event_current` | sí |
| `source-negative-depth` | 188,156 | `event_current` | sí |
| `source-mag-types` | 174,718 | `event_current` | sí |
| `source-depth-10km-by-magnitude` | 151,923 | `event_current` | sí |

## Decisión de índices con 1.000.000 eventos

| Índice | Consultas | Sin índice / con índice | Decisión |
|---|---|---|---|
| `extraction_source_purpose_requested` | `pipeline-freshness`, `pipeline-cycles`, `pipeline-cycles-hourly`, `pipeline-failures`, `pipeline-ingestion-delay`, `pipeline-request-duration`, `pipeline-retries` | `pipeline-freshness` ×0,9; `pipeline-cycles` ×506,6; `pipeline-cycles-hourly` ×22,3; `pipeline-failures` ×160,0; `pipeline-ingestion-delay` ×47,3; `pipeline-request-duration` ×283,0; `pipeline-retries` ×315,1 | conservar: la mejor consulta candidata es ×506,6 más rápida (umbral ×2) |
| `event_current_source_event_time` | `phenomenon-summary`, `phenomenon-vs-2025`, `phenomenon-hourly`, `phenomenon-by-country`, `phenomenon-magnitude-bins`, `pipeline-ingestion-delay`, `source-depth-10km`, `source-missing-magnitude`, `source-revised`, `source-negative-depth`, `source-mag-types`, `source-depth-10km-by-magnitude` | `phenomenon-summary` ×1,0; `phenomenon-vs-2025` ×0,8; `phenomenon-hourly` ×1,0; `phenomenon-by-country` ×1,0; `phenomenon-magnitude-bins` ×1,0; `pipeline-ingestion-delay` ×0,9; `source-depth-10km` ×1,1; `source-missing-magnitude` ×1,8; `source-revised` ×1,1; `source-negative-depth` ×1,2; `source-mag-types` ×1,4; `source-depth-10km-by-magnitude` ×1,0 | descartar: la mejor consulta candidata solo es ×1,8 más rápida (umbral ×2) |
| `quarantine_quarantined_at` | `pipeline-new-quarantine` | `pipeline-new-quarantine` ×13,5 | descartar: ninguna consulta cumple la regla de candidata (Seq Scan sobre más de 100.000 filas y más de 50 ms) |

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
| 10.000 | índices actuales | 0,581 | 37 | 0 | — | Aggregate → Nested Loop → Result → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 0,672 | 37 | 0 | 0,41 MiB | Aggregate → Nested Loop → Result → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 0,599 | 36 | 0 | — | Aggregate → Nested Loop → Result → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 0,666 | 36 | 0 | 3,90 MiB | Aggregate → Nested Loop → Result → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 0,651 | 38 | 0 | — | Aggregate → Nested Loop → Result → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 0,683 | 38 | 0 | 38,76 MiB | Aggregate → Nested Loop → Result → Index Scan using event_current_event_time_idx |

### `phenomenon-vs-2025`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,037 | 4 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 10.000 | `event_current_source_event_time` | 0,037 | 4 | 0 | 0,41 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 100.000 | índices actuales | 0,030 | 6 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 100.000 | `event_current_source_event_time` | 0,036 | 6 | 0 | 3,90 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 1.000.000 | índices actuales | 0,029 | 6 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 0,037 | 6 | 0 | 38,76 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Scan using event_current_magnitude_event_time_idx |

### `phenomenon-hourly`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,739 | 105 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 0,659 | 105 | 0 | 0,41 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 85,987 | 104 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 105,252 | 104 | 0 | 3,90 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 99,603 | 130 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 99,096 | 130 | 0 | 38,76 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using event_current_event_time_idx |

### `phenomenon-by-country`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,587 | 39 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx → WindowAgg → CTE Scan → Result → Append → Hash Join → Seq Scan → Hash |
| 10.000 | `event_current_source_event_time` | 0,570 | 39 | 0 | 0,41 MiB | Sort → Aggregate → Index Scan using event_current_event_time_idx → WindowAgg → CTE Scan → Result → Append → Hash Join → Seq Scan → Hash |
| 100.000 | índices actuales | 0,690 | 38 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx → WindowAgg → CTE Scan → Result → Append → Hash Join → Seq Scan → Hash |
| 100.000 | `event_current_source_event_time` | 0,665 | 38 | 0 | 3,90 MiB | Sort → Aggregate → Index Scan using event_current_event_time_idx → WindowAgg → CTE Scan → Result → Append → Hash Join → Seq Scan → Hash |
| 1.000.000 | índices actuales | 0,672 | 40 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx → WindowAgg → CTE Scan → Result → Append → Hash Join → Seq Scan → Hash |
| 1.000.000 | `event_current_source_event_time` | 0,688 | 40 | 0 | 38,76 MiB | Sort → Aggregate → Index Scan using event_current_event_time_idx → WindowAgg → CTE Scan → Result → Append → Hash Join → Seq Scan → Hash |

### `phenomenon-magnitude-bins`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,549 | 37 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 0,518 | 37 | 0 | 0,41 MiB | Sort → Aggregate → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 0,602 | 36 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 0,831 | 36 | 0 | 3,90 MiB | Sort → Aggregate → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 0,602 | 38 | 0 | — | Sort → Aggregate → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 0,603 | 38 | 0 | 38,76 MiB | Sort → Aggregate → Index Scan using event_current_event_time_idx |

### `pipeline-freshness`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,027 | 3 | 0 | — | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 10.000 | `extraction_source_purpose_requested` | 0,026 | 3 | 0 | 0,41 MiB | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 100.000 | índices actuales | 0,016 | 3 | 0 | — | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 100.000 | `extraction_source_purpose_requested` | 0,018 | 3 | 0 | 3,90 MiB | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 1.000.000 | índices actuales | 0,018 | 4 | 0 | — | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |
| 1.000.000 | `extraction_source_purpose_requested` | 0,019 | 4 | 0 | 38,76 MiB | Subquery Scan → Result → Limit → Index Scan using extraction_requested_at_idx |

### `pipeline-cycles`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 1,700 | 205 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,351 | 10 | 0 | 0,41 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Only Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 16,020 | 2.041 | 0 | — | Nested Loop → Result → CTE Scan → Aggregate → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,321 | 11 | 0 | 3,90 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Only Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 171,730 | 4.978 | 15.431 | — | Nested Loop → Result → CTE Scan → Aggregate → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,339 | 11 | 0 | 38,76 MiB | Nested Loop → Result → CTE Scan → Aggregate → Index Only Scan using ix_bench_extraction_spr |

### `pipeline-cycles-hourly`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 19,767 | 205 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Materialize → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,679 | 108 | 0 | 0,41 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 333,969 | 2.041 | 0 | — | Sort → Aggregate → Nested Loop → Function Scan → Materialize → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 8,526 | 131 | 0 | 3,90 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 2348,877 | 5.202 | 15.207 | — | Sort → Aggregate → Nested Loop → Function Scan → Materialize → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 105,242 | 131 | 0 | 38,76 MiB | Sort → Aggregate → Nested Loop → Function Scan → Index Scan using ix_bench_extraction_spr |

### `pipeline-failures`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,982 | 205 | 0 | — | Aggregate → Sort → Nested Loop → Result → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,319 | 39 | 0 | 0,41 MiB | Aggregate → Sort → Nested Loop → Result → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 22,820 | 2.041 | 0 | — | Aggregate → Sort → Nested Loop → Result → Gather → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,322 | 40 | 0 | 3,90 MiB | Aggregate → Sort → Nested Loop → Result → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 59,190 | 5.714 | 14.695 | — | Aggregate → Sort → Nested Loop → Result → Gather → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,370 | 40 | 0 | 38,76 MiB | Aggregate → Sort → Nested Loop → Result → Index Scan using ix_bench_extraction_spr |

### `pipeline-ingestion-delay`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 7,855 | 241 | 0 | — | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 10.000 | `extraction_source_purpose_requested` | 6,038 | 46 | 0 | 0,41 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Index Only Scan using ix_bench_extraction_spr → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 10.000 | `event_current_source_event_time` | 7,493 | 241 | 0 | 0,41 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 100.000 | índices actuales | 33,801 | 2.077 | 0 | — | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 100.000 | `extraction_source_purpose_requested` | 5,491 | 47 | 0 | 3,90 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Index Only Scan using ix_bench_extraction_spr → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 100.000 | `event_current_source_event_time` | 31,032 | 2.077 | 0 | 3,90 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 1.000.000 | índices actuales | 260,121 | 6.103 | 14.343 | — | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 1.000.000 | `extraction_source_purpose_requested` | 5,503 | 48 | 0 | 38,76 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Index Only Scan using ix_bench_extraction_spr → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |
| 1.000.000 | `event_current_source_event_time` | 297,374 | 4.542 | 15.904 | 38,76 MiB | Nested Loop → Result → WindowAgg → Sort → CTE Scan → Seq Scan → Aggregate → Subquery Scan → Append → Index Scan using event_current_event_time_idx |

### `pipeline-request-duration`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,663 | 205 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,345 | 39 | 0 | 0,41 MiB | Subquery Scan → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 24,226 | 2.041 | 0 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,377 | 40 | 0 | 3,90 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 105,577 | 6.482 | 13.927 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,373 | 40 | 0 | 38,76 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |

### `pipeline-retries`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,676 | 205 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `extraction_source_purpose_requested` | 0,334 | 39 | 0 | 0,41 MiB | Subquery Scan → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_extraction_spr |
| 100.000 | índices actuales | 24,253 | 2.041 | 0 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 100.000 | `extraction_source_purpose_requested` | 0,340 | 40 | 0 | 3,90 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |
| 1.000.000 | índices actuales | 105,889 | 6.962 | 13.447 | — | Subquery Scan → Aggregate → Gather → Seq Scan |
| 1.000.000 | `extraction_source_purpose_requested` | 0,336 | 40 | 0 | 38,76 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_extraction_spr |

### `pipeline-new-quarantine`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,026 | 1 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `quarantine_quarantined_at` | 0,015 | 1 | 0 | 0,02 MiB | Subquery Scan → Aggregate → Seq Scan |
| 100.000 | índices actuales | 0,043 | 3 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 100.000 | `quarantine_quarantined_at` | 0,032 | 3 | 0 | 0,02 MiB | Subquery Scan → Aggregate → Seq Scan |
| 1.000.000 | índices actuales | 0,202 | 22 | 0 | — | Subquery Scan → Aggregate → Seq Scan |
| 1.000.000 | `quarantine_quarantined_at` | 0,015 | 3 | 0 | 0,04 MiB | Subquery Scan → Aggregate → Index Scan using ix_bench_quarantine_at |

### `source-depth-10km`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 0,056 | 4 | 0 | — | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 10.000 | `event_current_source_event_time` | 0,047 | 4 | 0 | 0,41 MiB | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 100.000 | índices actuales | 0,041 | 6 | 0 | — | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 100.000 | `event_current_source_event_time` | 0,057 | 6 | 0 | 3,90 MiB | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 1.000.000 | índices actuales | 0,049 | 6 | 0 | — | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 0,043 | 6 | 0 | 38,76 MiB | Nested Loop → Result → Aggregate → Index Scan using event_current_magnitude_event_time_idx → CTE Scan |

### `source-missing-magnitude`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 3,716 | 205 | 0 | — | Nested Loop → Aggregate → Seq Scan → CTE Scan |
| 10.000 | `event_current_source_event_time` | 2,409 | 61 | 0 | 0,41 MiB | Nested Loop → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 100.000 | índices actuales | 38,246 | 2.041 | 0 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 100.000 | `event_current_source_event_time` | 29,737 | 747 | 0 | 3,90 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 1.000.000 | índices actuales | 245,128 | 320 | 20.610 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 139,346 | 7.586 | 0 | 38,76 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |

### `source-revised`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 7,356 | 295 | 0 | — | Nested Loop → Aggregate → Hash Join → Index Only Scan using event_version_pkey → Hash → Seq Scan → CTE Scan |
| 10.000 | `event_current_source_event_time` | 5,457 | 151 | 0 | 0,41 MiB | Nested Loop → Aggregate → Hash Join → Index Only Scan using event_version_pkey → Hash → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 100.000 | índices actuales | 86,672 | 3.809 | 0 | — | Nested Loop → Aggregate → Gather → Hash Join → Seq Scan → Hash → Index Only Scan using event_version_pkey → CTE Scan |
| 100.000 | `event_current_source_event_time` | 65,739 | 2.486 | 0 | 3,90 MiB | Nested Loop → Aggregate → Gather → Hash Join → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → Hash → Index Only Scan using event_version_pkey → CTE Scan |
| 1.000.000 | índices actuales | 616,062 | 319.239 | 20.034 | — | Nested Loop → Aggregate → Gather → Hash Join → Seq Scan → Hash → Index Only Scan using event_version_pkey → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 561,151 | 325.871 | 0 | 38,76 MiB | Nested Loop → Aggregate → Gather → Hash Join → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → Hash → Index Only Scan using event_version_pkey → CTE Scan |

### `source-negative-depth`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 3,739 | 205 | 0 | — | Nested Loop → Aggregate → Seq Scan → CTE Scan |
| 10.000 | `event_current_source_event_time` | 2,490 | 61 | 0 | 0,41 MiB | Nested Loop → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 100.000 | índices actuales | 40,097 | 2.041 | 0 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 100.000 | `event_current_source_event_time` | 28,313 | 747 | 0 | 3,90 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |
| 1.000.000 | índices actuales | 188,156 | 1.280 | 19.650 | — | Nested Loop → Aggregate → Gather → Seq Scan → CTE Scan |
| 1.000.000 | `event_current_source_event_time` | 151,733 | 7.586 | 0 | 38,76 MiB | Nested Loop → Aggregate → Gather → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan |

### `source-mag-types`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,884 | 205 | 0 | — | Sort → Aggregate → Seq Scan → CTE Scan → Nested Loop |
| 10.000 | `event_current_source_event_time` | 1,858 | 61 | 0 | 0,41 MiB | Sort → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan → Nested Loop |
| 100.000 | índices actuales | 30,585 | 2.049 | 0 | — | Sort → Aggregate → Gather Merge → Seq Scan → CTE Scan → Nested Loop |
| 100.000 | `event_current_source_event_time` | 23,038 | 747 | 0 | 3,90 MiB | Sort → Aggregate → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan → Nested Loop |
| 1.000.000 | índices actuales | 174,718 | 2.256 | 18.690 | — | Sort → Aggregate → Gather Merge → Seq Scan → CTE Scan → Nested Loop |
| 1.000.000 | `event_current_source_event_time` | 122,689 | 7.602 | 0 | 38,76 MiB | Sort → Aggregate → Gather Merge → Bitmap Heap Scan → Bitmap Index Scan using ix_bench_event_current_set → CTE Scan → Nested Loop |

### `source-depth-10km-by-magnitude`

| Filas | Índice | Mediana (ms) | Búferes hit | Búferes read | Tamaño del índice | Plan |
|---:|---|---:|---:|---:|---:|---|
| 10.000 | índices actuales | 2,866 | 205 | 0 | — | Merge Join → Sort → Values Scan → Subquery Scan → Aggregate → Seq Scan |
| 10.000 | `event_current_source_event_time` | 2,766 | 205 | 0 | 0,41 MiB | Merge Join → Sort → Values Scan → Subquery Scan → Aggregate → Seq Scan |
| 100.000 | índices actuales | 28,135 | 2.048 | 0 | — | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |
| 100.000 | `event_current_source_event_time` | 28,527 | 2.048 | 0 | 3,90 MiB | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |
| 1.000.000 | índices actuales | 151,923 | 2.734 | 18.210 | — | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |
| 1.000.000 | `event_current_source_event_time` | 153,005 | 6.148 | 14.796 | 38,76 MiB | Merge Join → Sort → Values Scan → Aggregate → Gather Merge → Seq Scan |

