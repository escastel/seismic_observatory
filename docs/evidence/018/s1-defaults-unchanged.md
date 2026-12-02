- Observado (UTC): 2026-12-02T21:53:08Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (cambios sin commit)
- Motor: PostgreSQL embebido pgserver 0.1.4 (16.2) en la imagen de los experimentos; verdad = base de la nube (16.4)

# S1 · Las 19 consultas de la 017 no cambian (T006 y T007)

**Método**: la «verdad» (`expected.json`) se calcula sobre la base de la nube, en una transacción `REPEATABLE READ READ ONLY`, con el `dashboard.sql` **antiguo** (el de `HEAD`, 19 consultas) y el `now()` real; las proyecciones (con `window_start` y `window_end` de `extraction`) se cargan en el motor embebido, donde se ejecuta el `dashboard.sql` **nuevo** (22 consultas) con `now()` fijado a esa hora.

| Comprobación | Esperado | Observado |
|--------------|----------|-----------|
| 19 consultas de la 017, sin parámetros, fichero nuevo vs verdad de la nube (`pg_exp.py`) | 19/19 idénticas | **19/19 idénticas** (consultas 0,27 s) |
| Mismo experimento con el fichero real y 13 combinaciones de filtros frente a recuentos independientes en pandas (`plan-experiments/param_real.py`) | 0 discrepancias | **0 discrepancias** en 13 combinaciones (24 h, 7 y 30 días, magnitud mínima, país, sin país, intervalo, selección de una hora, finales de ventana en otras fechas y una combinación) |
| `phenomenon-coverage` frente a la regla de data-model §5 escrita aparte con bucles de Python (`plan-experiments/cov_check.py`) | 0 diferencias | **0 diferencias** en 701 días. Con cobertura completa de todas las magnitudes: 15, 16, 17, 20, 21, 22 y 28 de noviembre (los 7 días del experimento E); fin de la carga del catálogo: 2026-11-15 00:00 UTC |
| `tests/db/test_dashboard_queries.py` de la 017, **sin tocarlo** | en verde salvo la lista de 19 nombres | **71 pasan, 1 falla**: `test_query_file_has_the_nineteen_contract_names` por las 3 consultas nuevas; T009 la actualiza a 22 |

Orden de la prueba: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db/test_dashboard_queries.py -q`.

Nota: la instantánea del experimento original no traía `window_end` de `extraction`; se regeneró con las columnas del contrato (T011). Los scripts ejecutan sobre CSV de `/snap`, que no se versionan.

## Corrección posterior (T009)

La prueba de A1 destapó que `phenomenon-daily` y `phenomenon-coverage` usaban `interval '1 day'` sobre `timestamptz`, que sigue la zona horaria de la sesión (un día de 23 h con `Europe/Madrid` al cruzar el cambio de hora). Se sustituyó por `interval '24 hours'`. Tras el cambio: `tests/db/test_dashboard_queries.py` **202 pasan**; 19/19, 0 discrepancias en 13 combinaciones y 0 diferencias de cobertura se repitieron en verde.
