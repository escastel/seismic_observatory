- Observado (UTC): 2026-12-01T11:46:33Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q16 y Q18 · Coste medido en tres tamaños e índices justificados (T021, T022)

Informe completo del banco, generado automáticamente: [dashboard-benchmark.md](dashboard-benchmark.md) y [.json](dashboard-benchmark.json). Orden: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m tests.benchmark.dashboard_benchmark` (base local, esquema desechable `bench`; el banco rechaza cualquier servidor que no sea local). Última ejecución: 103 s, código 0. Volumen real de la nube: [q17-cloud-plans.md](q17-cloud-plans.md).

**Supuesto declarado**: el modelo de datos no fija las proporciones de origen, resultados e intentos de los datos sintéticos, así que el banco las supone (70 % catálogo, 2 % sin magnitud, 40 % a 10 km, 88 % `ok`, ...; detalle en el informe). Afectan a la selectividad, no al orden de magnitud de las mediciones.

## Cuatro ejecuciones y lo que cambió en cada una

La regla se fijó antes de medir y no cambió (research R10): una consulta es candidata si con 1.000.000 de eventos tiene un `Seq Scan` sobre más de 100.000 filas y tarda más de 50 ms; un índice se conserva si la consulta es al menos 2 veces más rápida con él.

| Ejecución | Cambio | Resultado |
|-----------|--------|-----------|
| 1 | SQL de T006; candidatos `extraction (source, purpose, requested_at)` y `quarantine (quarantined_at)` | Índice de `extraction`: ×597. Cinco consultas `source-*` candidatas por Seq Scan de `event_current`, sin candidato de índice que medir. Tres consultas caras por su forma: `pipeline-ingestion-delay` 553 ms (compara cada evento con todos los huecos), `source-revised` 1.906 ms (cuenta las versiones de cada evento) y `source-depth-10km-by-magnitude` 887 ms (una pasada por banda) |
| 2 | Candidato nuevo `event_current (source, event_time)`; `pipeline-ingestion-delay` con dos búsquedas `LATERAL` por evento | **Detenida a mano**: sin el índice de `extraction`, cada búsqueda `LATERAL` recorre la tabla entera, **261 s** por ejecución con 1M (con el índice, 25 ms). Una consulta cuyo coste depende tanto de un índice no es aceptable mientras el índice no esté en todas las bases |
| 3 | `pipeline-ingestion-delay` en una sola pasada ordenada (eventos y consultas mezclados, funciones de ventana); `source-depth-10km-by-magnitude` en una pasada con `CASE` | 135 s. Profundidad por banda 887 → 158 ms. Retardo ≈ 190 ms con cualquier tamaño (el `min()` sobre las filas siguientes se recalculaba por fila) |
| 4 | Retardo con el orden invertido (los dos marcos acumulan); `source-revised` agrupando las versiones una sola vez | 103 s. **Resultado final**, abajo |

Las pruebas de Q2 (72) pasaron después de cada reescritura, y las cifras de la nube no cambiaron salvo por el paso del tiempo.

## Resultado final con 1.000.000 de eventos (ejecución 4)

| Índice candidato | Mejor mejora | Decisión |
|------------------|--------------|----------|
| `core.extraction (source, purpose, requested_at)` | `pipeline-cycles` ×506,6; `pipeline-retries` ×315,1; `pipeline-request-duration` ×283,0; `pipeline-failures` ×160,0; `pipeline-ingestion-delay` ×47,3; `pipeline-cycles-hourly` ×22,3 | **Se conserva** → `db/sql/062_dashboard_indexes.sql` (39 MiB con 1M) |
| `core.event_current (source, event_time)` | `source-missing-magnitude` ×1,8 (el resto, ≤ ×1,4) | **Se descarta**: no llega a ×2. Las consultas `source-*` leen por diseño casi todo el feed (su línea base es todo el feed anterior) y un índice no evita leerlo |
| `core.quarantine (quarantined_at)` | ×13,5, pero 0,2 ms | **Se descarta**: ninguna consulta es candidata (la tabla tiene N/1.000 filas) |

Coste de las consultas reescritas, con 1M: `pipeline-ingestion-delay` 553 → 260 ms sin el índice nuevo y ≈ 5,5 ms con él; `source-revised` 1.906 → 616 ms; `source-depth-10km-by-magnitude` 887 → 152 ms.

Lo que sigue siendo lineal y se acepta: las consultas `source-*` (150-620 ms con 1M) leen todo el feed real porque su línea base es «todo el feed anterior» (research R7). Con 100 millones de filas habría que acotar la línea base a una ventana fija (por ejemplo, las 4 semanas anteriores) o mantener agregados diarios; queda como propuesta, no se hace ahora porque cambiaría una decisión de diseño acordada.

## Q18 · El índice en bases nuevas y existentes

- **Base nueva**: `test_core_has_the_measured_indexes` y `test_dashboard_window_queries_use_the_extraction_index` (en `tests/db/test_indexes.py`) pasan sobre `observatory_test`, creada desde cero por `db/sql/apply.sh`, que aplica `062` en su orden.
- **Base existente**: base desechable `observatory_idx_check` con el modelo completo y después `bash db/sql/apply.sh observatory_idx_check 062_dashboard_indexes.sql` **dos veces**: las dos terminan con `data model applied`, con `NOTICE: relation "extraction_source_purpose_requested_at_idx" already exists, skipping`; `pg_indexes` muestra `extraction_last_ok_feed_idx`, `extraction_pkey` y `extraction_source_purpose_requested_at_idx`; la base se borró al terminar (`dropped`). Idempotente y sin pérdida de datos (`CREATE INDEX IF NOT EXISTS` no toca filas).
- **Base de la nube**: aplicado el 2026-12-01 **con la confirmación expresa de la usuaria**, con `docker compose -f compose.yaml -f compose.remote-db.yaml --profile tools run --rm -T db-migrate psql --no-psqlrc --set ON_ERROR_STOP=1 --single-transaction -f - < db/sql/062_dashboard_indexes.sql` (las mismas opciones de `psql` que usa `apply.sh`, con el fichero por la entrada estándar porque `db-migrate` no monta `db/sql/`). Salida `CREATE INDEX`, código 0; el índice ocupa 128 kB con 2.736 filas. La base local real, congelada desde la 016, no se toca.

Consultas de la vista 2 en la nube **con** el índice (`EXPLAIN (ANALYZE, BUFFERS)`, mediana de 3, ms de servidor). El planificador ya lo usa con el volumen actual: `pipeline-cycles-hourly` baja de 7,2 a 0,2 ms y `pipeline-cycles` de 0,7 a 0,2 ms (compárese con [q17-cloud-plans.md](q17-cloud-plans.md), medido sin él):

| Consulta | Ejecución (ms) | Planificación (ms) | Buffers hit/read | Accesos a tablas |
|---|---|---|---|---|
| `pipeline-freshness` | 0.0 | 0.3 | 3/0 | Index Scan extraction (extraction_last_ok_feed_idx) |
| `pipeline-cycles` | 0.2 | 0.2 | 9/0 | Index Only Scan extraction (extraction_source_purpose_requested_at_idx) |
| `pipeline-cycles-hourly` | 0.2 | 0.2 | 56/0 | Index Scan extraction (extraction_source_purpose_requested_at_idx) |
| `pipeline-failures` | 0.1 | 0.2 | 8/0 | Bitmap Heap Scan extraction |
| `pipeline-ingestion-delay` | 1.1 | 0.5 | 104/0 | Index Only Scan extraction (extraction_source_purpose_requested_at_idx); Index Scan event_current (event_current_event_time_idx) |
| `pipeline-request-duration` | 0.1 | 0.2 | 8/0 | Bitmap Heap Scan extraction |
| `pipeline-retries` | 0.1 | 0.2 | 8/0 | Bitmap Heap Scan extraction |
| `pipeline-new-quarantine` | 0.0 | 0.1 | 2/0 | Seq Scan quarantine |

Tras aplicarlo, `tests/notebook/check_dashboard.py` vuelve a salir con 0 contra la nube.
