---

description: "Task list for feature 017: static dashboard in the analysis notebook, with metrics defined once in SQL"
---

# Tasks: Cuadro de mando del observatorio en el cuaderno de análisis

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/dashboard-queries.md](contracts/dashboard-queries.md),
[contracts/dashboard-notebook.md](contracts/dashboard-notebook.md), [quickstart.md](quickstart.md)

**Tests**: pedidas por la spec (US5, FR-029, principio IX). `tests/db/test_dashboard_queries.py` prueba las consultas con datos conocidos; `tests/notebook/check_dashboard.py` prueba el cuaderno **ejecutado** (sus salidas, no su código); `tests/benchmark/dashboard_benchmark.py` mide el coste. El resto se verifica con el sistema real y evidencia en `docs/evidence/017/` (quickstart Q1–Q19).

**Reglas**: código, identificadores, nombres de fichero y comentarios en inglés; documentación y textos del cuaderno en español. LF en todo; al escribir desde Python en Windows, `newline="\n"`. **Nunca** leer ni imprimir `.env`, ni ejecutar `docker compose config` fuera de `tests/startup/check_exposure.sh`. En Git Bash, `MSYS_NO_PATHCONV=1` delante de las órdenes con rutas de contenedor. `tests/db` solo en **modo local** y **nunca dos ejecuciones a la vez** (comparten `observatory_test`). El banco **nunca** contra la nube. Los ficheros largos se escriben con la herramienta Write, nunca con heredocs. Los apuntes del curso (fuera del repositorio) **no** se copian a él. Aplicar un índice a la base de la nube, `docker compose down -v`, `git push`, el PR y el merge piden **confirmación expresa** de la usuaria.

**No se cambia**: el modelo de datos (salvo un índice si US6 lo justifica), los roles, productor, consumidor, API y su contrato, el panel, `notebooks/01-current-state.ipynb`, las variables de entorno y los puertos publicados.

**Agentes** (etiqueta `[A#]`, norma «Orquestación de agentes» de `CLAUDE.md`):

- `[A0]` sesión principal: `db/queries/dashboard.sql` (es el contrato con la 018 y su corrección decide todo lo demás), `jupyter/requirements.in`, `jupyter/requirements.txt` (pip-compile), `compose.yaml`, `db/sql/062_dashboard_indexes.sql` si procede, todo lo que toca Docker, la nube o la base local, la suite completa, `docs/report.md`, `docs/evidence/017/`, la memoria y la integración.
- `[A1]` agente nuevo en segundo plano, **Sonnet**: `tests/db/test_dashboard_queries.py`.
- `[A2]` agente nuevo en segundo plano, **Sonnet**: `notebooks/02-dashboard.ipynb`.
- `[A3]` agente nuevo en segundo plano, **Sonnet**: `tests/notebook/__init__.py`, `tests/notebook/check_dashboard.py`.
- `[A4]` agente nuevo en segundo plano, **Sonnet**: `tests/benchmark/dashboard_benchmark.py`.
- `[A5]` agente nuevo en segundo plano, **Haiku**: `notebooks/README.md` y `docs/evidence/017/README.md` (este último a partir de la evidencia ya guardada; nunca inventa cifras).

A1, A2, A3 y A4 no comparten ningún fichero y pueden ir a la vez, pero **solo A1 ejecuta `tests/db`**, y solo su fichero. Ningún agente hace commit, toca `.env`, ejecuta `down -v` ni escribe en la nube (A2 y A3 pueden **ejecutar** el cuaderno en el contenedor `jupyter`, que solo lee con `observatory_reader`); cada uno recibe un prompt corto que apunta a este fichero y a los contratos (nunca `fork`) e informa en menos de 200 palabras.

## Format: `[ID] [P?] [Story] [A#] Descripción con ficheros`

Marcas: `[X]` hecha y verificada, `[ ]` pendiente, `[~]` cerrada sin ejecutar por decisión expresa de la autora, con el motivo en la propia tarea.

---

## Phase 1: Setup

- [X] T001 [A0] Comprobar la rama `017-notebook-dashboard`, que `.specify/feature.json` apunta a `specs/017-notebook-dashboard`, que `db-tunnel` está `healthy` y que la nube responde con `observatory_reader` (hecho el 2026-12-01 al abrir la feature: 36.007 eventos, última extracción correcta hace 12 s); crear `docs/evidence/017/` y `data/exports/` (este último ignorado por Git)
- [X] T002 [A0] Tomar el estado «antes» para US4, **antes de cambiar nada**: ejecutar `notebooks/01-current-state.ipynb` contra la nube (`jupyter nbconvert --to notebook --execute --stdout ... > /dev/null`, código de salida) y `bash tests/startup/check_exposure.sh` en los dos modos; guardar en `docs/evidence/017/q12-q14-baseline.md`. La suite **no** se ejecuta aquí (CLAUDE.md: la suite completa, una sola vez): la referencia de `main` es la evidencia Y14 de la 016 (suite en verde al mergear el PR #18, `5bf1b1a`), que se cita en el fichero; si T026 da algún fallo, se comprueba si también falla en `main` ejecutando solo esa prueba en un worktree de `main`

---

## Phase 2: Foundational (bloquea todas las historias)

- [X] T003 [A0] Añadir `plotly==7.1.0` a `jupyter/requirements.in` (research R1) y regenerar `jupyter/requirements.txt` con la orden exacta de su cabecera (pip-tools 7.4.1 dentro de `python:3.11.10-slim-bookworm`, desde la raíz); comprobar que el diff solo añade `plotly` y sus dependencias nuevas (`narwhals`) sin mover ninguna versión ya fijada
- [X] T004 [A0] En `compose.yaml`, servicio `jupyter`: añadir el volumen `./db/queries:/queries:ro` con un comentario en inglés (research R3). Ningún otro cambio
- [X] T005 [A0] Reconstruir y arrancar `jupyter` en modo remoto; comprobar `import plotly` → `7.1.0`, que `/queries/quality.sql` se lee y que escribir en `/queries` falla (solo lectura). Validar R2 con un cuaderno de prueba desechable **fuera del repositorio** (en el contenedor, en `/tmp`): una figura con `go.Bar` y un `go.Indicator` bullet, renderizador `"notebook"`, exportada con `nbconvert --to html --execute`; comprobar que el HTML no tiene `<script src="http` y se ve sin conexión. Si 7.1.0 falla con pandas 3.1.1, aplicar la alternativa de R1 y anotarlo. Evidencia: `docs/evidence/017/q1-dependency.md`
- [X] T006 [A0] Escribir `db/queries/dashboard.sql` con las **19 consultas** de `contracts/dashboard-queries.md`, en ese orden y con esos nombres y columnas exactos, siguiendo el formato del contrato (cabecera; `-- name:`, `-- Denominador:`, `-- Familia:` por consulta; un único `SELECT`/`WITH` sin parámetros; tablas calificadas con `core.`) y las reglas de `data-model.md`: evento real = «`NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY(quality_flags))`»; ventanas exactas de la tabla «Ventanas»; ejecución continua con hueco máximo de 180 s; objetivos como columnas literales con su `target_source` de la tabla «Objetivos y líneas base»; «`meets = NULL`» cuando no hay datos; `NULL` y `'ND'` en `*_display` cuando no hay denominador; nunca `replay.*` ni `core.message_log`
- [X] T007 [A0] Ejecutar cada consulta de `dashboard.sql` en la nube con `observatory_reader` desde el contenedor `jupyter` (script desechable que la parte por `-- name:`, sin imprimir credenciales): número de filas, tiempo y primeras columnas; comprobar a mano los cuatro invariantes de la vista 1 con un `count(*)` directo del mismo instante. Evidencia: `docs/evidence/017/q3-queries-cloud.md` (cubre Q3 y la primera mitad de Q7)

**Checkpoint**: Plotly fijado, el SQL existe y responde en la nube. A partir de aquí A1–A4 pueden ir en paralelo.

---

## Phase 3: User Story 1 - Ver de un vistazo qué ha hecho la Tierra en las últimas 24 horas (Priority: P1) 🎯 MVP

**Goal**: vista 1 del cuaderno con línea de declaración, 4 KPI y 3 gráficos, todo desde las consultas `phenomenon-*`.

**Independent Test**: ejecutar la vista contra la nube y comparar con recuentos independientes (Q7, Q8).

- [X] T008 [US1] [A2] Crear `notebooks/02-dashboard.ipynb` con las celdas 1–4 de `contracts/dashboard-notebook.md`: introducción en español (público por vista; las tres familias y el test «si este número se pone mal, ¿de quién es la culpa y qué hago?»; justificación escrita de barras y bullet graph frente a la tarta y el velocímetro del ejemplo de clase, con los argumentos de research R11; fuera de alcance: móvil, interactividad con núcleo, Metabase; aviso de que no es predicción ni evaluación de riesgo); conexión **copiada en comportamiento** de `notebooks/01-current-state.ipynb` (mismas variables, rol `observatory_reader`, modo «local» o «remoto, a través del túnel», nunca la dirección; error claro y parada si falta algo o la base no responde); carga de `/queries/dashboard.sql` por marcas `-- name:` con la misma regla que `tests/db/test_quality_queries.py::load_queries`, con comprobación de que están los 19 nombres; función `run(name)` que devuelve un DataFrame; plantilla visual común (research R11) y la función `show(fig)` de research R2 (`display(HTML(fig.to_html(full_html=False, include_plotlyjs=<solo la primera vez>, include_mathjax=False)))`); **nunca** `fig.show()`, porque el renderizador `"notebook"` carga MathJax desde un CDN
- [X] T009 [US1] [A2] En `notebooks/02-dashboard.ipynb`, celdas de la vista 1 con la etiqueta de metadatos `view-1`: Markdown generado con la línea de declaración (periodo de `phenomenon-summary` en UTC con fin excluido, filtros «ninguno salvo excluir sintéticos», unidad «eventos», sin magnitud / sin profundidad, público, aviso de periodo incompleto y diferencia con «últimas 24 h» del panel) y **una** figura `make_subplots` con: KPI eventos; bullet graph M ≥ 4 frente a la media diaria de 2025 con la media como marca de **referencia** y sin color de estado, más `ratio_display`; magnitud máxima (`max_magnitude_display`); % sin país asignado; barras de las 24 ventanas (`phenomenon-hourly`); barras horizontales por país ordenadas por valor con «Sin país asignado» en su tono propio (`phenomenon-by-country`); barras por intervalo de magnitud con «Sin magnitud: N» anotado (`phenomenon-magnitude-bins`). Ejes desde 0, etiqueta directa, sin rejilla. El cuaderno **no calcula** ninguna cifra: solo lee columnas
- [X] T010 [US1] [A0] Ejecutar la vista 1 contra la nube y compararla con recuentos independientes del mismo instante (Q7) y con `phenomenon-vs-2025` (Q8: M ≥ 4 en los dos periodos, 365 días, ND si procede). Evidencia: `docs/evidence/017/q7-q8-phenomenon.md`

**Checkpoint**: la vista 1 se puede enseñar sola.

---

## Phase 4: User Story 2 - Saber si la tubería funciona y qué hay que arreglar (Priority: P1)

**Goal**: vista 2 con 4 KPI con objetivo y estado y 2 gráficos, desde las consultas `pipeline-*`.

**Independent Test**: Q9 (estados coherentes con los datos) y Q10 (la frescura cambia de estado al parar el productor).

- [X] T011 [US2] [A2] En `notebooks/02-dashboard.ipynb`, celdas de la vista 2 con la etiqueta `view-2`: línea de declaración (ventana de `pipeline-cycles` en UTC con fin en el instante de la consulta, filtros «feed en vivo; cuarentena sin sintéticos», unidad de cada métrica (s, %, consultas, min, ms, intentos, filas), registros sin valor (métricas con `meets = NULL` por falta de datos), público «operación», origen de cada objetivo desde `target_source`) y una figura con: KPI frescura (`pipeline-freshness`), ciclos en % de los esperados (`pipeline-cycles`), fallos definitivos (`pipeline-failures`) y cuarentena nueva (`pipeline-new-quarantine`), cada uno con su objetivo y su estado; barras de ciclos por hora frente al esperado con la hora en curso marcada como parcial (`pipeline-cycles-hourly`); bullet graphs de mediana del retardo (`pipeline-ingestion-delay`), p95 de la duración (`pipeline-request-duration`) y reintentos medios (`pipeline-retries`), cada uno con su objetivo como marca. Color de alerta **solo** para «`meets = false`»; «`meets = true`» en tono discreto; «`meets = NULL`» en gris con «sin datos». Si los ciclos no cumplen porque el productor lleva menos de 24 h en marcha, la línea de declaración lo explica
- [X] T012 [US2] [A0] Verificar Q9 (cada `meets` coincide con sus datos y su objetivo) y Q10: `stop producer`, esperar más de 3 min, reejecutar la vista 2 (frescura «no cumple» en el color de alerta), `start producer` y comprobar que vuelve a cumplir en menos de 3 min. Evidencia: `docs/evidence/017/q9-q10-pipeline.md`

---

## Phase 5: User Story 3 - Detectar si USGS ha cambiado lo que publica (Priority: P2)

**Goal**: vista 3 con 4 KPI con línea base y 2 gráficos, sin estado, desde las consultas `source-*`.

**Independent Test**: Q11 (filtros equivalentes, sin color de estado).

- [X] T013 [US3] [A2] En `notebooks/02-dashboard.ipynb`, celdas de la vista 3 con la etiqueta `view-3`: línea de declaración (7 días recientes en UTC con fin excluido, filtros de cada métrica desde `filters_display`, unidad «% de eventos» y «puntos porcentuales» para la diferencia, registros sin valor (`depth_null` de `source-depth-10km`, fuera del denominador), advertencia de muestra pequeña y de cobertura parcial del feed, explicación de que 10 km es el valor por defecto de USGS y no una medición) y una figura con: KPI % profundidad = 10 km con M ≥ 4 frente a 2025 (`source-depth-10km`), % sin magnitud (`source-missing-magnitude`), % revisados (`source-revised`) y % con profundidad negativa (`source-negative-depth`), cada uno con `baseline_pct` como referencia y `diff_pp` en puntos porcentuales, **sin color de estado**; barras agrupadas de tipos de magnitud reciente frente a línea base en dos grises (`source-mag-types`); barras de % de 10 km por banda de magnitud (`source-depth-10km-by-magnitude`). «Sin país asignado» no aparece en esta vista
- [X] T014 [US3] [A0] Verificar Q11 en la nube y guardar `docs/evidence/017/q11-source.md`

---

## Phase 6: User Story 4 - Añadir el cuadro de mando sin romper nada (Priority: P1)

**Goal**: el cuaderno ejecutado cumple el contrato de forma y de secretos, y nada de lo existente cambia.

**Independent Test**: Q4, Q5, Q6, Q12, Q14, Q15 y Q19 (Q13 se ejecuta en la fase final).

- [X] T015 [P] [US4] [A3] Crear `tests/notebook/__init__.py` (vacío) y `tests/notebook/check_dashboard.py` según research R9 y `contracts/dashboard-notebook.md`: pensado para ejecutarse con `python -I -` dentro del contenedor `jupyter` desde `/notebooks`; ejecuta `02-dashboard.ipynb` con `nbclient` (tiempo máximo 300 s) y lo exporta en memoria con `nbconvert.HTMLExporter(mathjax_url="", require_js_url="")`; comprueba (a) que toda figura de Plotly en las salidas (`text/html` con el JSON de la figura, o `application/vnd.plotly.v1+json` si lo hubiera) solo tiene trazas `bar` o `indicator` y que todo `indicator` con `gauge` tiene `shape == "bullet"`; (b) que por etiqueta `view-1`, `view-2`, `view-3` hay como máximo 4 KPI y 3 gráficos, contando como **KPI** cada traza `indicator` cuyo `domain.y` empieza en la fila superior de la figura (la fila de KPI) y como **gráfico** cada eje `xy` distinto más cada bloque de `indicator` situados por debajo de la fila de KPI que comparten celda de `make_subplots` (los bullet graph de la vista 2 son un solo gráfico); (c) que ninguna salida contiene el valor de `DB_READER_PASSWORD` ni de `JUPYTER_TOKEN` del entorno (sin imprimirlos nunca), ninguna IPv4 literal (excluyendo versiones como `7.1.0`) ni la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar); (d) que el HTML no contiene `<script src="http`. Imprime un resumen por vista en español sin valores sensibles y sale con 0 solo si todo pasa. Docstring en inglés con la orden de uso
- [X] T016 [US4] [A0] **Pendiente de la autora (decisión del 2026-12-01): abrir la exportación HTML con la red desactivada y confirmar a ojo que se ven las tres vistas; lo automático de Q6 está superado.** Ejecutar Q4 (el cuaderno de principio a fin contra la nube, anotando su tiempo de ejecución frente al objetivo de < 60 s del plan), Q5 (`check_dashboard.py`) y Q6 (exportación a `data/exports/02-dashboard-<AAAAMMDD-HHMM>.html`, apertura con la red desactivada, tamaño y SHA-256); corregir con A2/A3 lo que falle. Evidencia: `docs/evidence/017/q4-q6-notebook.md`
- [X] T017 [US4] [A0] Q12, Q14 y Q15: volver a ejecutar `01-current-state.ipynb` y `check_exposure.sh` en los dos modos y compararlos con T002 (única diferencia esperada: el volumen `./db/queries:/queries:ro` de `jupyter`); confirmar que todas las consultas de `dashboard.sql` se ejecutan en una transacción `READ ONLY` (lo prueba T018). Evidencia: `docs/evidence/017/q12-q15-no-regression.md`

---

## Phase 7: User Story 5 - Poder fiarse de las cifras porque están probadas (Priority: P1)

**Goal**: pruebas de invariantes con datos conocidos para las 19 consultas.

**Independent Test**: Q2.

- [X] T018 [P] [US5] [A1] Crear `tests/db/test_dashboard_queries.py` siguiendo `tests/db/test_quality_queries.py` (mismo `load_queries`, `rows_of`, `one_row`, fixtures de `tests/db/conftest.py` y ayudas de `tests/db/helpers.py`) y research R13. Datos conocidos construidos **relativos a `now()` dentro de la misma transacción**, con: eventos reales del feed y del catálogo en el periodo de la vista 1, uno exactamente en `date_trunc('hour', now())` (fin excluido: no cuenta en el periodo) y otro en el inicio de una ventana horaria; eventos sintéticos por cada una de las dos marcas por separado; eventos sin magnitud, sin profundidad y sin país; eventos de 2025 con M ≥ 4 y uno con M < 4; filas en `replay.event_current` que no deben aparecer; filas de `core.extraction` del feed en vivo con dos ejecuciones continuas separadas por un hueco de más de 180 s, un fallo definitivo, `attempt_count` > 1 y duraciones conocidas, más filas `historical_load` que no deben contar; filas reales y sintéticas de `core.quarantine`; versiones extra en `core.event_version` para los revisados. Pruebas: (1) `set(QUERIES)` = los 19 nombres del contrato; (2) cada bloque tiene una línea `-- Denominador:` y una `-- Familia:` (formato del contrato), y **cada consulta se ejecuta con éxito como `observatory_reader` dentro de una transacción `READ ONLY`** (comportamiento: ninguna escribe ni necesita privilegios de escritura); (3) los cuatro invariantes de la vista 1; (4) los dos invariantes de `pipeline-cycles-hourly`; (5) cada KPI coincide con un `count(*)` independiente de los datos conocidos; (6) sintéticos y reproducción nunca cuentan; (7) el evento en el fin excluido cae fuera; (8) con un segundo conjunto sin eventos reales de 2025 (solo uno sintético) `ratio` es `NULL` y `ratio_display = 'ND'`; (9) `meets` es `NULL` sin datos en la ventana; (10) el retardo solo cuenta los eventos dentro de una ejecución continua; (11) `diff_pp = recent_pct - baseline_pct` en las cuatro de la vista 3; (12) `test_targets_match_default_configuration`: lee de `compose.yaml` los valores por omisión de `PRODUCER_INTERVAL_SECONDS`, `USGS_TIMEOUT_SECONDS` y `USGS_MAX_ATTEMPTS` (expresiones `${VAR:-valor}` del servicio `producer`) y el `--max-age` del healthcheck del productor, y comprueba que coinciden con `interval_seconds`, `target_ms / 1000` y `target_seconds` de las consultas. Ejecutar **solo este fichero**: `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db/test_dashboard_queries.py -v`
- [X] T019 [US5] [A0] Revisar lo que entregue A1 (que las pruebas prueban comportamiento y que un cambio deliberado en una consulta las hace fallar: invertir un fin excluido en una copia local temporal y comprobar que falla, sin commitear la copia), corregir `dashboard.sql` si una prueba destapa un error y guardar la salida de pytest en `docs/evidence/017/q2-invariants.md`

---

## Phase 8: User Story 6 - Coste medido e índices justificados por la medición (Priority: P2)

**Goal**: plan y tiempo de cada consulta en tres tamaños más el real, e índice solo si la medición lo pide.

**Independent Test**: Q16, Q17 y Q18.

- [X] T020 [P] [US6] [A4] Crear `tests/benchmark/dashboard_benchmark.py` con el método de `tests/benchmark/index_benchmark.py` (misma conexión, mismo `measure` con mediana de 5 `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` tras un calentamiento, misma cabecera de equipo y versión; los `shared hit/read` de `BUFFERS` y el tamaño de cada tabla e índice con `pg_total_relation_size` son la medida de memoria y E/S del principio IX, como en la 008) y research R10: esquema desechable `bench` creado con `CREATE TABLE bench.<t> (LIKE core.<t> INCLUDING ALL)` para `event_current`, `event_version`, `extraction` y `quarantine`, llenado según la tabla «Medición de coste» de `data-model.md` para 10.000, 100.000 y 1.000.000 eventos (`--sizes` configurable); las 19 consultas de `db/queries/dashboard.sql` reescritas de `core.<tabla>` a `bench.<tabla>` **solo** para esas cuatro tablas; candidatos `bench.extraction (source, purpose, requested_at)` y `bench.quarantine (quarantined_at)`, medidos sin y con cada uno; regla fijada antes de medir: candidata si con el tamaño mayor el plan tiene `Seq Scan` sobre más de 100.000 filas y tarda más de 50 ms; se conserva si es al menos 2 veces más rápida (`KEEP_RATIO = 2.0`). Escribe `docs/evidence/017/dashboard-benchmark.md` (español) y `.json`, y borra `bench` al terminar, también si falla. **No** lo ejecuta contra la nube; el agente solo lo prueba con `--sizes 1000` en modo local
- [X] T021 [US6] [A0] Ejecutar el banco completo en modo local (Q16) y medir cada consulta con el volumen real en la nube con `EXPLAIN (ANALYZE, BUFFERS)` como `observatory_reader` (Q17), anotando que incluye el túnel. Evidencia: `docs/evidence/017/dashboard-benchmark.md` y `docs/evidence/017/q17-cloud-plans.md`
- [X] T022 [US6] [A0] Aplicar el criterio de R10 (Q18). Si ningún candidato lo cumple, documentar la medición y **no** crear índice. Si alguno lo cumple: crear `db/sql/062_dashboard_indexes.sql` con `CREATE INDEX IF NOT EXISTS` y comentario de la medición que lo justifica; comprobar que `db/sql/apply.sh` lo aplica en una base nueva (las pruebas de `tests/db` crean `observatory_test` desde cero) y que `apply.sh <base> 062_dashboard_indexes.sql` es idempotente; **pedir confirmación** a la usuaria antes de aplicarlo a la nube, aplicarlo y medir otra vez con el volumen real. Si se crea, actualizar las pruebas de índices que existan (`tests/db/test_indexes.py`) para incluirlo. Evidencia: `docs/evidence/017/q18-indexes.md`

---

## Phase 9: Polish & Cross-Cutting

- [X] T023 [P] [A5] Actualizar `notebooks/README.md`: qué es `02-dashboard.ipynb`, cómo abrirlo, ejecutarlo y exportarlo (órdenes de `contracts/dashboard-notebook.md`), que se versiona sin salidas y que las exportaciones van a `data/exports/` sin versionar
- [X] T024 [A0] Añadir a `docs/report.md` el apartado «Cuadro de mando (spec 017)», después del de la 016: familias y el test de la culpa; umbrales y su origen (tabla de research R8); las tres precisiones medidas (R6, R7, ciclos); justificación de barras y bullet graph frente a tarta y velocímetro (FR-021); estático y exportable; fuera de alcance; resultados del banco y decisión de índices en el apartado de índices existente; enlaces a `docs/evidence/017/`
- [X] T025 [A0] Limpiar las salidas del cuaderno antes de versionarlo (`jupyter nbconvert --clear-output --inplace 02-dashboard.ipynb` en el contenedor) y comprobar que el fichero queda en LF
- [X] T026 [A0] Q13: suite completa **una sola vez** en modo local, `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest -q`; cero fallos nuevos respecto a `main`. Evidencia: `docs/evidence/017/q13-full-suite.md`
- [X] T027 [A0] Q19: revisión de lo versionado (`git status`, `git diff main --stat`, búsqueda de secretos, IPv4 y la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar) en los ficheros nuevos; confirmar que no hay apuntes del curso, exportaciones HTML ni salidas de cuaderno). Evidencia: `docs/evidence/017/q19-public-repo.md`
- [X] T028 [P] [A5] Crear `docs/evidence/017/README.md`: índice de los escenarios Q1–Q19 con esperado, observado y enlace a cada fichero de evidencia, **solo** a partir de la evidencia guardada
- [X] T029 [A0] Actualizar la memoria del proyecto (`spec-017-dashboard-plan.md` → estado de la 017, hallazgos de R6/R7 y lo que hereda la 018) y marcar las tareas hechas en este fichero; preparar el commit y **preguntar** antes de hacerlo

---

## Dependencies & Execution Order

- **Setup (T001–T002)** → **Foundational (T003–T007)**: bloquea todo. T006 (SQL) es la pieza de la que dependen todas las historias.
- **Orden real de ejecución** (no el de los números): T001 → T002 → T003 → T004 → T005 → T006 → T007 → en paralelo **A1 (T018)**, **A2 (T008 → T009 → T011 → T013)**, **A3 (T015)** y **A4 (T020)** → T019 → T010 → T012 → T014 → T016 → T017 → T021 → T022 → T023/T028 → T024 → T025 → T026 → T027 → T029.
- US5 (T018–T019) se valida **antes** que las vistas, aunque vaya después en el documento: si una prueba destapa un error en el SQL, se corrige antes de mirar los gráficos.
- US1 → US2 → US3 comparten `notebooks/02-dashboard.ipynb`: las hace el mismo agente A2 en ese orden.
- US4 (T016–T017) necesita las tres vistas y `check_dashboard.py`.
- US6 (T020–T022) solo necesita T006; T022 puede añadir `062_dashboard_indexes.sql`, que obliga a repetir T018 antes de T026.

### Parallel Opportunities

```text
Tras T007, a la vez (ficheros disjuntos):
  A1  tests/db/test_dashboard_queries.py          (único que ejecuta tests/db)
  A2  notebooks/02-dashboard.ipynb                  (T008 → T009 → T011 → T013)
  A3  tests/notebook/__init__.py, check_dashboard.py
  A4  tests/benchmark/dashboard_benchmark.py        (prueba con --sizes 1000; no ejecuta tests/db)
Al final, a la vez:
  A5  notebooks/README.md, docs/evidence/017/README.md
```

A4 usa la base local pero en el esquema `bench` de la base principal, no `observatory_test`; aun así, A1 y A4 no ejecutan sus pruebas a la vez que la suite completa de T026.

## Implementation Strategy

1. **MVP**: Foundational + US5 + US1 (las cifras del fenómeno, probadas). Ya es un cuadro de mando enseñable.
2. **Incremento 2**: US2 (tubería) y US4 (no romper nada, forma y secretos del cuaderno ejecutado).
3. **Incremento 3**: US3 (fuente) y US6 (coste e índices).
4. **Cierre**: memoria, suite completa, revisión del repositorio público, evidencia y memoria del proyecto.
