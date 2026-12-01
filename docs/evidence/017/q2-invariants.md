- Observado (UTC): 2026-12-01T10:56:49Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q2 · Invariantes de las cifras con datos conocidos (T018, T019)

## Pruebas

- **Orden**: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db/test_dashboard_queries.py tests/db/test_indexes.py -q` (modo local, base `observatory_test`, ninguna otra ejecución de `tests/db` en curso).
- **Esperado**: todas en verde.
- **Observado**: `76 passed in 29.00s`: las 72 de `test_dashboard_queries.py` y las 4 de `test_indexes.py`, entre ellas la nueva, que comprueba que el planificador usa `extraction_source_purpose_requested_at_idx`. Ejecutado **después** de reescribir tres consultas tras el banco (T022), así que cubre la versión final del SQL. **Superada.**

Qué cubren (T018, de (1) a (12)), con tres conjuntos de datos conocidos construidos dentro de una sola transacción, de modo que `now()` es constante:

- los 19 nombres del contrato, y las líneas `-- Denominador:` y `-- Familia:` de cada bloque;
- cada consulta ejecutada como `observatory_reader` en una transacción `READ ONLY` (con `transaction_read_only = on` comprobado);
- los cuatro invariantes de la vista 1 y los dos de los ciclos por hora;
- cada KPI frente a un `count(*)` independiente;
- sintéticos (por cada una de sus dos marcas) y `replay.event_current` que nunca cuentan;
- el evento justo en el fin excluido del periodo, que queda fuera;
- `ratio = NULL` y `ratio_display = 'ND'` cuando 2025 solo tiene un evento sintético;
- `meets = NULL` sin datos en frescura, duración, reintentos y retardo;
- el retardo, que solo cuenta los eventos dentro de una ejecución continua;
- `diff_pp = recent_pct - baseline_pct` en las cuatro consultas de la vista 3;
- los objetivos, que coinciden con los valores por omisión de `compose.yaml`.

**Decisión sobre una ambigüedad señalada por el autor de las pruebas**: con la ventana vacía, `pipeline-cycles` da `pct = 0` y `meets = false`, no `NULL`. Es lo correcto: un recuento de 0 ciclos es un valor (no hubo ingesta), no la ausencia de datos. `meets = NULL` se reserva para medias y percentiles sin observaciones. Anotado en `data-model.md`.

## Las pruebas detectan un error real (T019)

- **Procedimiento**: copia de `db/queries/dashboard.sql` en el scratchpad de la sesión; en `phenomenon-summary` se cambió `e.event_time < w.period_end` por `<=` (fin incluido); se ejecutaron las pruebas; se restauró la copia y se comprobó con `cmp` que el fichero es idéntico al original. Nada de esto se versiona.
- **Esperado**: fallan las pruebas que dependen del fin excluido.
- **Observado**: `4 failed, 68 passed`: `test_phenomenon_summary_matches_independent_counts`, `test_view_one_invariants`, `test_event_at_the_excluded_end_falls_outside_the_period` y `test_synthetic_and_replay_never_count_in_view_one`. Después, `restored-identical`. **Superada**: las pruebas comprueban comportamiento, no texto.
