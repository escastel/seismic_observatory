- Observado (UTC): 2026-12-01T10:45:06Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q17 · Coste de cada consulta con el volumen real de la nube (T021, segunda mitad)

- **Equipo**: la máquina virtual de Azure de la spec 016 (1 GiB de RAM), PostgreSQL 16.4; consulta lanzada desde el contenedor `jupyter` a través de `db-tunnel`.
- **Procedimiento**: para cada consulta de `db/queries/dashboard.sql`, `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` como `observatory_reader` en modo solo lectura: una ejecución de calentamiento y la mediana de las tres siguientes. Script desechable `cloud_plans.py`, ejecutado con `python -I -` en el contenedor.
- **Latencia del túnel**: `Execution Time` y `Planning Time` los mide el servidor, así que **no** incluyen la red. Los tiempos de ida y vuelta de Q3 (133-1.043 ms) sí la incluyen; la diferencia es el túnel, no el modelo (caso límite de la spec 016).
- **Tamaño** (`reltuples`):
  `{'event_current': 35719, 'event_version': 36483, 'extraction': 2581, 'quarantine': 18}`

| Consulta | Ejecución (ms, mediana de 3) | Planificación (ms) | Buffers hit/read | Accesos a tablas |
|----------|------------------------------|--------------------|------------------|------------------|
| `phenomenon-summary` | 0.3 | 0.3 | 102/0 | Index Scan event_current (event_current_event_time_idx) |
| `phenomenon-vs-2025` | 10.1 | 0.3 | 8878/0 | Index Scan event_current (event_current_event_time_idx) |
| `phenomenon-hourly` | 9.0 | 0.2 | 159/0 | Index Scan event_current (event_current_event_time_idx) |
| `phenomenon-by-country` | 0.4 | 0.4 | 104/0 | Index Scan event_current (event_current_event_time_idx); Seq Scan dim_country |
| `phenomenon-magnitude-bins` | 0.3 | 0.2 | 102/0 | Index Scan event_current (event_current_event_time_idx) |
| `pipeline-freshness` | 0.0 | 0.2 | 3/0 | Index Scan extraction (extraction_last_ok_feed_idx) |
| `pipeline-cycles` | 0.7 | 0.2 | 93/0 | Seq Scan extraction |
| `pipeline-cycles-hourly` | 7.5 | 0.2 | 93/0 | Seq Scan extraction |
| `pipeline-failures` | 0.6 | 0.2 | 93/0 | Seq Scan extraction |
| `pipeline-ingestion-delay` | 1.9 | 0.5 | 188/0 | Index Scan event_current (event_current_event_time_idx); Seq Scan extraction |
| `pipeline-request-duration` | 1.0 | 0.2 | 93/0 | Seq Scan extraction |
| `pipeline-retries` | 1.0 | 0.2 | 93/0 | Seq Scan extraction |
| `pipeline-new-quarantine` | 0.0 | 0.1 | 2/0 | Seq Scan quarantine |
| `source-depth-10km` | 10.5 | 0.4 | 8966/0 | Index Scan event_current (event_current_event_time_idx) |
| `source-missing-magnitude` | 12.0 | 0.3 | 845/0 | Seq Scan event_current |
| `source-revised` | 23.4 | 0.4 | 1272/0 | Index Only Scan event_version (event_version_pkey); Seq Scan event_current |
| `source-negative-depth` | 11.7 | 0.3 | 845/0 | Seq Scan event_current |
| `source-mag-types` | 10.8 | 0.3 | 845/0 | Seq Scan event_current |
| `source-depth-10km-by-magnitude` | 17.4 | 0.2 | 845/0 | Seq Scan event_current |

Repetida con el SQL **definitivo**, después de las tres reescrituras de T022 (`pipeline-ingestion-delay`, `source-revised` y `source-depth-10km-by-magnitude`); la base de la nube **todavía no** tiene el índice nuevo.

## Lectura

- Ninguna consulta pasa de 40 ms con el volumen actual; el cuadro de mando completo cuesta menos de 150 ms de servidor.
- Las consultas de la vista 1 usan `event_current_event_time_idx` (specs 002 y 008). `phenomenon-vs-2025` y `source-depth-10km` leen todo 2025 por ese índice (≈ 8.900 buffers).
- Las seis consultas de la vista 2 sobre `core.extraction` hacen **Seq Scan** (2.581 filas, 91 buffers): con este tamaño es lo más barato y el planificador acierta. Si crece hasta justificar un índice lo dice el banco (Q16, Q18), no esta medición.
- Las de la vista 3 que miran el feed completo hacen Seq Scan de `event_current` (845 buffers): leen casi toda la tabla por diseño (línea base = todo el feed anterior).
