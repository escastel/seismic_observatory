- Observado (UTC): 2026-12-01T11:55:30Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q13 · Suite completa, una sola vez (T026)

- **Orden**: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest -q -p no:randomly` (modo local; ninguna otra ejecución de `tests/db` en curso).
- **Esperado**: cero fallos nuevos respecto a `main`, que estaba en verde al mergear el PR #18 (evidencia Y14 de la 016).
- **Observado**: código de salida **0**; **`991 passed in 307.31s (0:05:07)`**, 0 fallidas, 0 omitidas. Incluye las 72 pruebas nuevas de `tests/db/test_dashboard_queries.py` y la nueva de `tests/db/test_indexes.py`, que comprueba que el planificador usa `extraction_source_purpose_requested_at_idx`. **Superada.**
