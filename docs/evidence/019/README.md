# Evidencia de la spec 019: datos actualizados y comparables

Escenarios de [quickstart.md](../../../specs/019-fresh-comparable-data/quickstart.md). V1–V12 se ejecutan en modo local; V13–V14 los ejecuta la autora contra la base en uso.

## Estado de partida (T001, 2026-12-11)

- El stack estaba arrancado en **modo de base remota** (`db-tunnel` sano): el consumidor escribía en la base en uso. Por eso las pruebas de código se hicieron contra la base de pruebas local (`compose.dev.yaml`, `--no-deps`) y los escenarios que necesitan el pipeline completo, en modo local.
- Instantánea de referencia del diagnóstico: `data/snapshots/20261202-2235/` (35.294 eventos reales, versión 1).

| # | Escenario | Estado | Evidencia |
|---|-----------|--------|-----------|
| V1 | Diagnóstico de profundidades negativas | superado (instantánea y base local) | [v1-negative-depth.md](v1-negative-depth.md), [v2-v3](v2-v3-reflag-local.txt) |
| V2 | `quality-reflag` en simulación | superado | [v2-v3-reflag-local.txt](v2-v3-reflag-local.txt) |
| V3 | `quality-reflag --apply` e idempotencia | superado | [v2-v3-reflag-local.txt](v2-v3-reflag-local.txt) |
| V4 | Cargar un mes de 2024 en local | superado | [v4-v5-v7](v4-v5-v7-load-2024-local.md) |
| V5 | Repetir la carga | superado | [v4-v5-v7](v4-v5-v7-load-2024-local.md) |
| V6 | 2024 no altera las referencias de 2025 | superado | [v6-2024-vs-2025.txt](v6-2024-vs-2025.txt) |
| V7 | Cobertura por día | superado | [v4-v5-v7](v4-v5-v7-load-2024-local.md) |
| V8 | `--since-last` | superado | [v8-since-last-local.md](v8-since-last-local.md) |
| V9 | Instantánea v2 | superado | [v9-v10-v11](v9-v10-v11-snapshot-and-task-local.md) |
| V10 | Rechazo de la versión 1 | superado | [v9-v10-v11](v9-v10-v11-snapshot-and-task-local.md) |
| V11 | Tarea con el stack arrancado | superado | [v9-v10-v11](v9-v10-v11-snapshot-and-task-local.md) |
| V12 | Stack parado, instantánea corrupta, USGS caído y secretos | superado | [v12-refresh-negative-checks.md](v12-refresh-negative-checks.md) |
| V13 | (autora) 2024 y marcas en la base en uso | superado | [v13-v14](v13-v14-azure-and-first-publication.md) |
| V14 | (autora) Tarea real y `snapshot-v2` | superado | [v13-v14](v13-v14-azure-and-first-publication.md) |

Suite completa: [t028-full-suite.txt](t028-full-suite.txt). El stack se devolvió a modo remoto al terminar las pruebas locales (todos los servicios con `DB_HOST=db-tunnel` y sanos).
