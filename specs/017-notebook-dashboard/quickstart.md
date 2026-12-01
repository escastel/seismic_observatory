# Quickstart: verificar el cuadro de mando (spec 017)

Guía de validación con el sistema real. La evidencia de cada escenario (esperado, observado, salida) va en `docs/evidence/017/`, con el método de la skill `verify-stack`. En Git Bash, anteponer `MSYS_NO_PATHCONV=1` a las órdenes que pasan rutas de contenedor.

## Requisitos previos

- Modo remoto en marcha y sano (la base de la nube es la que está en uso):

  ```text
  docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d
  docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter
  ```

  `db-tunnel` debe llegar a `healthy`. Si queda reintentando con `Connection refused`, lo primero es comprobar si la IP doméstica cambió y actualizar la regla del NSG (memoria de la 016).
- `JUPYTER_TOKEN` definido en `.env` (la imagen no arranca sin él).
- Para las pruebas y el banco: modo **local** (`compose.yaml` + `compose.dev.yaml`), que arranca el `postgres` local; nunca dos ejecuciones de `tests/db` a la vez.
- Directorio de exportaciones: `mkdir -p data/exports` (ignorado por Git).

Abreviaturas usadas abajo:

```text
REMOTE = docker compose -f compose.yaml -f compose.remote-db.yaml
NB     = $REMOTE --profile notebook exec -T jupyter
TESTS  = docker compose -f compose.yaml -f compose.dev.yaml run --rm tests
```

## Escenarios

| Id | Qué se comprueba | Orden | Esperado | Historia / requisito |
|----|------------------|-------|----------|----------------------|
| Q1 | La dependencia nueva está fijada y la imagen se construye | `$REMOTE --profile notebook build jupyter`; `$NB python -c "import plotly; print(plotly.__version__)"` | `7.1.0`; `requirements.txt` regenerado con la orden de su cabecera, sin rangos | FR-026 |
| Q2 | El fichero de consultas cumple el contrato | `$TESTS pytest tests/db/test_dashboard_queries.py -v` | Todos en verde: nombres, denominador, invariantes, sintéticos y reproducción fuera, fin excluido, ND, objetivos = configuración | US5, FR-029 |
| Q3 | Cada consulta se ejecuta tal cual con el rol de solo lectura en la base de la nube | script que ejecuta cada `-- name:` con `observatory_reader` desde el contenedor `jupyter` y anota filas y tiempo | Todas responden; las de una fila devuelven una; ningún error de permisos | FR-002, FR-028 |
| Q4 | El cuaderno se ejecuta de principio a fin contra la nube | `$NB jupyter nbconvert --to notebook --execute --stdout 02-dashboard.ipynb > /dev/null` | Código de salida 0; tiempo de ejecución anotado (objetivo del plan: < 60 s) | SC-005 |
| Q5 | Forma y contenido del cuaderno ejecutado | `$NB python -I - < tests/notebook/check_dashboard.py` | Salida 0; por vista ≤ 4 KPI y ≤ 3 gráficos (regla de recuento del contrato del cuaderno); color de alerta solo donde `meets = false` (SC-009); solo `bar` e `indicator` con `bullet`; cero secretos, IPv4 o la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar) | SC-002, SC-006, FR-019, FR-020 |
| Q6 | Exportación estática | orden de exportación de `contracts/dashboard-notebook.md`; abrir el HTML con la red desactivada | Fichero en `data/exports/`; sin `<script src="http`; se ven las tres vistas con sus gráficos sin núcleo ni conexión; tamaño y SHA-256 anotados | FR-023, FR-024 |
| Q7 | Vista 1 frente a recuentos independientes | `count(*)` directo en la nube para el mismo periodo y filtros; comparar con la línea de declaración y los KPI | Coinciden exactamente; repartos suman el total; «Sin país asignado» presente | US1, SC-004 |
| Q8 | Comparación con 2025 | leer `phenomenon-vs-2025` | M ≥ 4 en los dos periodos; 365 días; `ratio_display` numérico o `ND` | US1-2, FR-008 |
| Q9 | Estados de la tubería con el stack sano | ejecutar la vista 2 | Cada `meets` coincide con lo que dicen sus datos; con menos de 24 h de productor en marcha los ciclos **no cumplen** y es lo correcto | US2, SC-003 |
| Q10 | La frescura cambia de estado | `$REMOTE stop producer`; esperar > 3 min; reejecutar la vista 2; `$REMOTE start producer` | Frescura «no cumple», en el color de alerta; tras arrancar vuelve a cumplir en menos de 3 min | US2-2, SC-003 |
| Q11 | Vista 3 con filtros equivalentes | leer `source-depth-10km` y `source-depth-10km-by-magnitude` | M ≥ 4 en los dos periodos; la banda < 2,5 tiene una proporción de 10 km muy inferior a la de ≥ 4 (explica el filtro); sin color de estado | US3, FR-016 |
| Q12 | No se rompe nada: cuaderno de la 016 | `$NB jupyter nbconvert --to notebook --execute --stdout 01-current-state.ipynb > /dev/null` | Código de salida 0 | US4-1 |
| Q13 | No se rompe nada: suite completa | `$TESTS pytest -q` (una sola vez, sesión principal) | Cero fallos nuevos respecto a `main` | US4-2, SC-007 |
| Q14 | No se rompe nada: configuración efectiva | `tests/startup/check_exposure.sh` en los dos modos y comparación de servicios, puertos y variables con `main` **sin volcar** la configuración completa (filtrando claves, nunca valores) | Sin diferencias en servicios, puertos publicados ni variables; solo el volumen `./db/queries:/queries:ro` nuevo en `jupyter` | US4-3, FR-027 |
| Q15 | El cuadro de mando no escribe | ejecutar cada consulta de `dashboard.sql` como `observatory_reader` en una transacción `READ ONLY` (prueba de Q2) y el cuaderno con el rol de solo lectura | Todas se ejecutan en solo lectura; el rol no tiene privilegios de escritura (ya probado en la 016) | US4-4, FR-028 |
| Q16 | Coste medido en tres tamaños | `$TESTS python -m tests.benchmark.dashboard_benchmark` | `docs/evidence/017/dashboard-benchmark.md` y `.json` con plan y tiempo de cada consulta en 10k, 100k y 1M; esquema `bench` borrado al terminar | US6-1, FR-030 |
| Q17 | Coste con el volumen real | `EXPLAIN (ANALYZE, BUFFERS)` de cada consulta en la nube como `observatory_reader` | Tiempo y plan por consulta; se declara que incluye el túnel | US6-1, US6-5 |
| Q18 | Índices justificados | aplicar el criterio de research R10 a Q16 | Para cada candidato: medición antes y después y decisión; si se conserva, `062_dashboard_indexes.sql` aplicado a una base nueva (pruebas) y a la nube **tras confirmación** | US6-2, US6-3, FR-031 |
| Q19 | Sin secretos en lo versionado | revisión de `git diff main --stat` y de los ficheros nuevos; el cuaderno se versiona sin salidas | Cero contraseñas, tokens, direcciones o cuentas; los apuntes del curso no están en el repositorio | SC-006 |

## Notas

- Las cifras de las vistas cambian con los datos vivos; la evidencia guarda el instante de ejecución y el periodo declarado, y compara con recuentos independientes del mismo instante.
- `EXPLAIN ANALYZE` a través del túnel suma latencia de red; no se compara con las mediciones locales del banco.
- El banco nunca se ejecuta contra la nube (1 GiB de RAM y datos vivos).
