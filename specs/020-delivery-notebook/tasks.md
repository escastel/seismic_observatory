---

description: "Task list for feature 020: single delivery notebook 03-entrega.ipynb (RA2 rubric), self-contained filterable dashboard, two modes, new Colab tag"
---

# Tasks: Cuaderno de entrega

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/delivery-queries.md](contracts/delivery-queries.md), [contracts/delivery-page.md](contracts/delivery-page.md), [contracts/delivery-notebook.md](contracts/delivery-notebook.md), [quickstart.md](quickstart.md)

**Tests**: pedidas por la spec (FR-031, SC-005, principio IX). Comprueban comportamiento con datos conocidos, no la presencia de texto.

**Reglas**: código, identificadores, ficheros y comentarios en inglés; Markdown del cuaderno, documentación y textos visibles en español. LF en todo; desde Python en Windows, `newline="\n"`. **Nunca** leer ni imprimir `.env` ni ejecutar `docker compose config`. `MSYS_NO_PATHCONV=1` delante de las órdenes con rutas de contenedor. En este equipo `python3` no existe: `py`. Los ficheros largos se escriben con la herramienta Write.

**Azure**: la sesión y los agentes trabajan **solo contra la base local**: nunca `-f compose.remote-db.yaml`. Los contenedores de un solo uso fijan la base local de forma explícita (`-e DB_HOST=postgres -e DB_PORT=5432` en `jupyter`; `-e PGHOST=postgres -e PGPORT=5432` en `tests`). Lo que va contra la base en uso lo ejecuta la autora (etiqueta `[AUT]`).

**Confirmación expresa cada vez**: commit, push, PR, merge, crear o subir la etiqueta `dashboard-colab-3`, cambiar el stack de modo y `docker compose down -v` (nunca).

**Concurrencia**: nunca dos ejecuciones de `tests/db` a la vez. Cada agente ejecuta solo sus ficheros; la suite completa la ejecuta la sesión principal una vez (T036).

**Agentes** (norma de `CLAUDE.md`: nuevos, en segundo plano, prompt corto que apunta a este fichero y al contrato; sin commit; sin tocar `.env`; informe de menos de 200 palabras):

- `[A0]` sesión principal: `db/queries/delivery.sql`, el cuaderno, Docker, base local, evidencias, guía local, memoria e integración.
- `[S1]` Sonnet: `dashboard/delivery.py`, `tests/unit/test_delivery_page.py`.
- `[S2]` Sonnet: `dashboard/assets/delivery_aggregate.js`, `dashboard/assets/delivery.js`, `dashboard/assets/delivery.css`, `tests/notebook/aggregate_cli.js`.
- `[S3]` Sonnet: `tests/notebook/check_delivery.py`, `tests/notebook/run_snapshot_mode.sh`, `deploy/export-delivery.sh`.
- `[H1]` Haiku: `dashboard/build_world_outline.py`, `dashboard/assets/world_outline.json`, `tests/unit/test_world_outline.py`.
- `[H2]` Haiku: `tests/db/test_delivery_queries.py`.
- `[H3]` Haiku: `jupyter/requirements.in`, `jupyter/requirements.txt`, `dashboard/requirements-colab.txt`.
- `[H4]` Haiku: `README.md`, `notebooks/README.md`, `docs/report.md`, comentarios de `dashboard/figures.py`, `streamlit_app/app.py`, `streamlit_app/views.py` y cabecera de `db/queries/dashboard.sql`.

S1, S2, H1 y H3 no comparten ficheros y pueden ir a la vez. H2 empieza cuando A0 termina `delivery.sql` (T005). S3 empieza cuando existe un primer cuaderno ejecutable (T018). H4 va al final (T032), cuando los nombres son definitivos.

## Phase 1: Setup

- [X] T001 [A0] Marcar `[X]` la tarea T032 en `specs/019-fresh-comparable-data/tasks.md` (push y merge de la 019 ya hechos, PR #25)
- [X] T002 [A0] Añadir `docs/evidence/*/author-steps.md` a `.gitignore` y crear `docs/evidence/020/README.md` con la tabla N1–N16 vacía (quickstart)
- [X] T003 [P] [H3] Añadir `SQLAlchemy==2.1.10` a `jupyter/requirements.in`, regenerar `jupyter/requirements.txt` con la orden `pip-compile` de su cabecera (dentro de un contenedor `python:3.11-slim`, sin tocar otras versiones salvo las dependencias nuevas de SQLAlchemy) y añadir `SQLAlchemy==2.1.10` a `dashboard/requirements-colab.txt` con un comentario «delivery notebook (spec 020): connection required by the RA2 rubric»
- [X] T004 [A0] Reconstruir la imagen de `jupyter` (`docker compose --profile notebook build jupyter`) y comprobar `import sqlalchemy` en un contenedor de un solo uso, sin arrancar el servicio en modo remoto

## Phase 2: Foundational (bloquea las historias)

- [X] T005 [A0] Escribir `db/queries/delivery.sql` según [contracts/delivery-queries.md](contracts/delivery-queries.md): `delivery-events-json`, `delivery-events`, `delivery-coordinates-check`, `delivery-count`, `delivery-versions`, `delivery-default-summary`; columnas exactas «`event_id, event_time, magnitude, mag_type, depth_km, latitude, longitude, place, country_id, country_name, quality_flags`», evento real, `event_time >= timestamptz '2024-01-01 00:00:00+00'`, LEFT JOIN con `core.dim_country`, sin `SELECT *`. Validar cada consulta en la base local con el rol `observatory_reader` (`docker compose exec -T postgres psql …`, solo lectura)
- [X] T006 [H2] Escribir `tests/db/test_delivery_queries.py` (fixture de `tests/db`): columnas y orden exactos de `delivery-events` y `delivery-events-json`; un evento sin país sigue presente con `country_name` nulo; un sintético no aparece; coordenadas del JSON = columnas y `delivery-coordinates-check.mismatches = 0`; un payload con coordenadas distintas da `mismatches = 1`; `delivery-count` coherente con las filas; `delivery-default-summary` con referencia 0 da `previous_sea_pct` NULL. Ejecutar solo este fichero con `-e PGHOST=postgres -e PGPORT=5432`
- [X] T007 [P] [H1] Escribir `dashboard/build_world_outline.py` (solo biblioteca estándar): lee `frontend/public/datos/paises.geojson`, escribe `dashboard/assets/world_outline.json` con `{"lon": [...], "lat": [...]}` (anillos separados por `null`, coordenadas redondeadas a 2 decimales, `newline="\n"`); generarlo y escribir `tests/unit/test_world_outline.py` (177 países → anillos ≥ 177, todas las coordenadas en rango, tamaño < 300 KB)
- [X] T008 [P] [S1] Escribir `dashboard/delivery.py` según [contracts/delivery-page.md](contracts/delivery-page.md) y el modelo de datos §4 y §6: `periods(reference_time)` (meses completos desde `2025-01`, `2025`, `2026-ytd`; etiquetas en español), `default_filters`, `pack(events, reference_time, origin)` (solo `magnitude >= 4`; columnas `t, m, d, lat, lon, c, p`; `c = -1` en el mar; sin `event_id`), `render(payload, standalone)` (incrusta plotly.js de `plotly.offline.get_plotlyjs()`, CSS, JS, contorno y carga; `uid` aleatorio; nada externo) y `make_engine(mode, snapshot_engine=None)` (R3; importa SQLAlchemy dentro). Pruebas en `tests/unit/test_delivery_page.py`: periodos con fecha de referencia fija (incluido febrero bisiesto y el cambio de año), carga sin `event_id`, HTML sin `src="http`/`href="http`/`@import`, `place` con `<script>` escapado, dos `render` con `uid` distintos
- [X] T009 [P] [S2] Escribir `dashboard/assets/delivery_aggregate.js` (puro, sin DOM; `module.exports` y `window.DeliveryAggregate`) con las reglas del modelo de datos §4–§5 y de [contracts/delivery-page.md](contracts/delivery-page.md) («`desde ≤ M < hasta`, salvo `hasta = 9,0`»; días sin eventos = 0; alineación por posición; ND con referencia 0), `dashboard/assets/delivery.js` (lateral, KPI con minigráfica, mapa `scattergl` con contorno, línea diaria, países top 8 con «Además, N en el mar», histograma con año anterior escalonado, bandas de profundidad; `Plotly.react` en cada cambio; textos de datos como texto) y `dashboard/assets/delivery.css` (prefijo `dlv-`, paleta de 4 colores, rejilla del mockup, una pantalla a 1920×1080, dos columnas por debajo de 1100 px). Y `tests/notebook/aggregate_cli.js`: lee de la entrada estándar `{"payload": …, "filters": [...]}` y escribe los agregados en JSON

**Checkpoint**: consultas validadas y componente listo para integrarse en el cuaderno.

## Phase 3: User Story 1 · Extraer sin perder eventos (P1) 🎯 MVP

**Goal**: el cuaderno se conecta con SQLAlchemy, extrae con LEFT JOIN y coordenadas del JSON, comprueba recuento y solo lectura y libera la conexión.

**Independent Test**: N1, N8 y N9 del quickstart.

- [X] T010 [US1] [A0] Crear `notebooks/03-entrega.ipynb` (con un script de scratch que escribe las celdas; sin salidas) con la celda `[intro]` (título, insignia de Colab con `dashboard-colab-3`, cómo ejecutarlo en los dos modos, aviso) y `[phase-0]` (objetivo, audiencia divulgación, preguntas: cuántos, dónde, cuándo, de qué tamaño, a qué profundidad, más o menos que el año anterior; por qué esos 4 KPI)
- [X] T011 [US1] [A0] Celda `[setup]`: modo por variables de entorno; en modo instantánea reutilizar la lógica de clonado, instalación, descarga, verificación, arranque del motor y aviso de antigüedad de la antigua celda de origen de 02 (con `REPO_REF = "dashboard-colab-3"`); nunca imprimir host, usuario ni contraseña
- [X] T012 [US1] [A0] `[phase-1]` y `[extract]`: Markdown con la explicación (SQLAlchemy + psycopg, variables de entorno, solo columnas necesarias, LEFT JOIN, dónde están las coordenadas en el JSON); mostrar el SQL ejecutado en un bloque de código; `make_engine`; `events_raw = pd.read_sql(text(sql), engine)`; comprobación con `delivery-count` (parar si difiere o es 0); en modo base, `delivery-coordinates-check` y la comprobación de solo lectura (conexión sin la opción de solo lectura, `DELETE FROM core.event_current WHERE false`, esperar `InsufficientPrivilege`); en modo instantánea, la explicación de por qué se usan las columnas; `engine.dispose()` (y `ENGINE.close()` al final del cuaderno)
- [X] T013 [US1] [A0] Ejecutar las fases 0–1 en un contenedor de un solo uso contra la base local (`docker compose --profile notebook run --rm -e DB_HOST=postgres -e DB_PORT=5432 jupyter …`) y guardar `docs/evidence/020/n01-delivery-queries.txt` (salida de T006), `n08-extraction.txt` y `n09-read-only.txt`

## Phase 4: User Story 2 · Calidad antes de limpiar (P1)

**Goal**: perfil completo antes de transformar, decisiones justificadas, variables derivadas y un agregado por visualización.

**Independent Test**: la fase 2 se ejecuta, `len(events) == len(events_raw)` y cada visualización tiene su DataFrame.

- [X] T014 [US2] [A0] `[phase-2]` y `[profile]`: tabla `quality_profile` (tipos, nulos, rangos, duplicados de `event_id`, `delivery-versions`, anomalías «magnitud < 0; profundidad < 0; profundidad = 10 km exactos; sin país; fuera del ámbito») con denominador y nota; Markdown que lo interpreta para divulgación
- [X] T015 [US2] [A0] `[clean]`: Markdown con cada decisión justificada («En el mar (sin país)» nunca se borra ni se asigna al país más cercano y agrupa todo punto fuera de los 177 polígonos; negativas conservadas y señaladas; 10 km señalado sin cambiar; nulos como ND; ámbito M ≥ 4 y por qué); código del modelo de datos §3 (`event_time` UTC, `day`, `month`, `country_label`, `is_sea`, `mag_bin`, `depth_band` «< 70 km (incluye negativas), 70–300 km, > 300 km», marcas, `in_scope`); tabla antes y después con `assert len(events) == len(events_raw)`
- [X] T016 [US2] [A0] `[aggregate]`: función `aggregate(events, filters)` visible (modelo de datos §5) y sus siete tablas del periodo por defecto mostradas; contraste con `delivery-default-summary` (parar si difiere)

## Phase 5: User Story 3 · El cuadro de mando de un vistazo (P1)

**Goal**: componente con el diseño del mockup, 4 KPI con contexto y 5 visualizaciones; conclusiones al final.

**Independent Test**: N6 y N11; las cifras por defecto coinciden con `aggregate()`.

- [X] T017 [US3] [A0] `[phase-3]` y `[dashboard]`: Markdown con las decisiones de diseño (lectura en Z, KPI con año anterior y minigráfica, por qué cada gráfico, barras desde cero, sin sectores ni 3D, paleta de 4 colores con significado, mapa sin servicios externos, filtros) y el aviso de «Confiar en el cuaderno»; `display(HTML(render(pack(...), standalone=False)))`; si existe `DELIVERY_EXPORT_DIR`, escribir allí `03-entrega-cuadro-<ts>.html` con `standalone=True`
- [X] T018 [US3] [A0] `[conclusions]`: al menos 3 conclusiones en Markdown generado con cifras de `aggregate()` (periodo por defecto y 2025 frente a 2024: total y variación, peso del mar, países con más eventos, predominio de superficiales < 70 km, caída del número de eventos por cada 0,5 de magnitud), con la advertencia de periodo incompleto y de que no son predicción ni evaluación de riesgo; cierre `ENGINE.close()` en modo instantánea
- [X] T019 [US3] [A0] Ejecutar el cuaderno completo contra la base local, abrir el HTML autónomo y revisar contra el mockup; corregir con S2 (por SendMessage) lo que no encaje

## Phase 6: User Story 6 · Copia de entrega sin secretos (P1)

**Goal**: comprobador y exportación que dejan la copia en `data/exports/` solo si no hay secretos.

**Independent Test**: N3, N7 y N10.

- [X] T020 [P] [US6] [S3] Escribir `tests/notebook/check_delivery.py` según [contracts/delivery-notebook.md](contracts/delivery-notebook.md) (puntos 1–9; reutilizar de `tests/notebook/check_dashboard.py` la detección de IPv4 que salta el bloque de plotly.js, la de secretos y `CHECK_FORBIDDEN_WORDS`; la equivalencia añade una celda solo en memoria que vuelca `pack(...)` y `aggregate()` de las 7 combinaciones y llama a `node tests/notebook/aggregate_cli.js` si existe)
- [X] T021 [P] [US6] [S3] Escribir `deploy/export-delivery.sh [--remote]` según el contrato (R9): ejecución en el contenedor `jupyter`, comprobaciones 2, 4 y 5, salida por `tar` en la salida estándar, escritura en `data/exports/` solo si pasan, códigos 0/1/2/3, nunca imprime variables; funciona en Git Bash y Linux
- [X] T022 [US6] [A0] Ejecutar el comprobador contra la base local en un contenedor de un solo uso y `deploy/export-delivery.sh` en modo local; guardar `n03-no-outputs.txt`, `n07-local-mode.txt` y `n10-export-local.txt`, con la duración de la ejecución completa (objetivo < 3 min) y el tamaño del HTML autónomo (objetivo < 12 MB)
- [X] T023 [US6] [A0] Escribir la guía local no versionada `docs/evidence/020/author-steps.md`: pasos exactos para la autora (comprobar túnel sano, `bash deploy/export-delivery.sh --remote`, comprobador con `CHECK_FORBIDDEN_WORDS`, qué ficheros entregar, qué anotar en `n13-author-export.md`)
- [X] T024 [US6] [AUT] La autora ejecuta la guía contra la base en uso y anota `docs/evidence/020/n13-author-export.md` (N13)

## Phase 7: User Story 4 · Filtrar sin perder el contexto (P2)

**Goal**: filtros que actualizan todo, iguales en pandas y JS, también en el HTML autónomo.

**Independent Test**: N5 y N12.

- [X] T025 [US4] [A0] Tras T028 (necesita Node, que solo está en la imagen del modo instantánea): extraer de su salida la equivalencia (punto 8 del comprobador, con `CHECK_REQUIRE_NODE=1`) y guardar `n05-equivalence.txt`
- [X] T026 [US4] [A0] Capturas del HTML autónomo con Chromium sin interfaz (imagen `mcr.microsoft.com/playwright/python`, script de scratch): defecto a 1920×1080 con `scrollHeight` (`n11-one-screen.png` + `.txt`, con el tiempo de redibujado tras elegir «2025», objetivo < 0,5 s) y tras cambiar periodo, magnitud, un país, el mar y «Quitar filtros» (`n12-filters-*.png` + `n12-filters.txt` con lo que cambia en cada una)

## Phase 8: User Story 5 · Colab sin base de datos (P2)

**Goal**: el cuaderno corre de principio a fin sobre la instantánea v2 y abre desde la etiqueta nueva.

**Independent Test**: N4 y N15.

- [X] T027 [US5] [S3] Adaptar `tests/notebook/run_snapshot_mode.sh` a `notebooks/03-entrega.ipynb` y `check_delivery.py`; la imagen añade `nodejs` de Debian y `SQLAlchemy==2.1.10`; sigue sin red ni variables de la base
- [X] T028 [US5] [A0] Ejecutar `bash tests/notebook/run_snapshot_mode.sh` con la instantánea v2 local y guardar `n04-snapshot-mode.txt` y `n06-chart-rules.txt`
- [X] T029 [US5] [A0] **Pedir permiso** a la autora para crear y subir la etiqueta `dashboard-colab-3` (sobre el commit final de la rama o de `main` tras el merge, según elija); solo con permiso, crearla y subirla
- [X] T030 [US5] [AUT] La autora abre el enlace de Colab de la etiqueta en una sesión nueva, ejecuta todo y anota `docs/evidence/020/n15-colab.md`

## Phase 9: User Story 7 · Un solo cuaderno (P3)

**Goal**: solo `03-entrega.ipynb` y todo apunta a él.

**Independent Test**: N14.

- [X] T031 [US7] [A0] Borrar `notebooks/01-current-state.ipynb`, `notebooks/02-dashboard.ipynb`, `notebooks/.ipynb_checkpoints/` (no versionado; comprobar antes) y `tests/notebook/check_dashboard.py` con `git rm` (ficheros uno a uno)
- [X] T032 [US7] [H4] Actualizar `README.md` (sección del cuaderno y enlace de Colab a `blob/dashboard-colab-3/notebooks/03-entrega.ipynb`), `notebooks/README.md` (reescrito para 03: arranque, modos, comprobador, exportación con `deploy/export-delivery.sh`, Colab, aviso de «Confiar en el cuaderno»), `docs/report.md` (sección nueva «Cuaderno de entrega (spec 020)» que dice qué sustituye; las secciones de 016–018 se dejan como historia con una nota de que 01 y 02 se retiraron) y los comentarios de `dashboard/figures.py`, `streamlit_app/app.py`, `streamlit_app/views.py` y la cabecera de `db/queries/dashboard.sql` (que además cite `delivery.sql`)
- [X] T033 [US7] [A0] Comprobar con `ls notebooks/` y `grep -rn "01-current-state\|02-dashboard\|check_dashboard"` fuera de `specs/01[6-9]*` y `docs/evidence/01[6-9]` que no queda ninguna mención; guardar `n14-single-notebook.txt`

## Phase 10: Polish

- [X] T034 [A0] Comprobar que el cuaderno versionado no tiene salidas (`check_delivery.py` punto 1) y que `git status` no incluye nada de `data/`, `docs/design/`, `resources/` ni la guía local
- [X] T035 [A0] Revisar los textos del cuaderno para divulgación (sin jerga sin explicar; magnitud, profundidad y «en el mar» explicados) y la constitución (principio VII: periodo, filtros, unidad y sin valor en la declaración)
- [X] T036 [A0] Ejecutar la suite completa una vez: `tests/unit` y `tests/dashboard` con `--no-deps`, y `tests/db` con `-e PGHOST=postgres -e PGPORT=5432`; guardar `docs/evidence/020/n02-unit.txt` (unidad) y el resumen en `docs/evidence/020/README.md`
- [X] T037 [A0] Escribir `docs/evidence/020/n16-rubric.md`: tabla de cumplimiento de los 7 criterios de la rúbrica con el nivel alcanzado y la evidencia de cada uno (enlaces a N1–N15)
- [X] T038 [A0] Actualizar la memoria del proyecto (estado de la 020, decisiones de la autora, lo pendiente de la autora)
- [X] T039 [A0] Enseñar a la autora `git status` y la lista de ficheros a añadir uno a uno; **pedir permiso** para el commit, el push y el PR

## Phase 11: Copia ejecutada en el repositorio (enmienda 2.5.0, rama `020-executed-notebook`)

Petición de la autora tras el merge del PR #26: versionar el cuaderno ejecutado y sus HTML en una carpeta cuyo nombre no
mencione la entrega. Sustituye a FR-034 en lo que contradiga (el cuaderno ya no se versiona sin salidas).

- [X] T040 [A0] Enmienda 2.5.0 de la constitución: `notebooks/03-entrega.ipynb` PUEDE versionarse ejecutado contra la base en uso, con sus HTML en `notebook-html/`; solo la última ejecución, salida de la exportación y con el mismo código que el cuaderno versionado (aprobada por la autora el 2026-12-12)
- [X] T041 [A0] `deploy/publish_delivery.py` (solo biblioteca estándar): copia la última copia de `data/exports/` a `notebooks/` y `notebook-html/` si el código coincide, no hay celdas sin ejecutar ni errores, y no hay IPv4, palabras prohibidas ni recursos externos; `--check-only`
- [X] T042 [A0] `tests/notebook/check_delivery.py` punto 1: acepta un cuaderno versionado con salidas si estas no filtran nada, y las vacía antes de ejecutar
- [X] T043 [A0] Publicar la copia de Azure `20261212-0108`, comprobar el cuaderno publicado en modo base local y en modo instantánea, y guardar `docs/evidence/020/n17-published-copy.txt`
- [X] T044 [A0] Actualizar `README.md`, `notebooks/README.md`, `docs/report.md`, `plan.md`, la guía local de la autora y la memoria
- [X] T046 [A0] Renombrar a petición de la autora: `notebooks/03-entrega.ipynb` → `notebooks/dashboard.ipynb`, y los HTML a `notebook-html/dashboard.html` y `notebook-html/dashboard-cuadro.html` (copias en `data/exports/` como `dashboard-<marca>.*`); el texto del cuaderno deja de hablar de «entrega»; `notebooks/README.md` describe solo este cuaderno y la instantánea y el panel pasan a `docs/snapshot.md`
- [X] T047 [AUT] Volver a exportar contra la base en uso y publicar con `deploy/publish_delivery.py` (el código cambió con el nombre, la copia 0108 ya no coincide)
- [X] T045 [A0] **Pedir permiso** para el commit, el push y el PR; después del merge, para la etiqueta `dashboard-colab-3` sobre `main`

## Dependencies & Execution Order

- Setup (T001–T004) → Foundational (T005–T009) → US1 → US2 → US3 (el cuaderno se escribe en orden de fases) → US6 → US4 → US5 → US7 → Polish.
- T006 depende de T005. T008 y T009 comparten solo el contrato. T012 necesita T005 y T008 (`make_engine`). T017 necesita T007, T008 y T009.
- T025 se ejecuta después de T028.
- T020–T021 pueden empezar con el contrato y probarse cuando existe T018. T027 depende de T020. T029 va después de T039 si la etiqueta se pone sobre `main`.
- T032 (H4) espera a que el enlace y los nombres sean definitivos (después de T029 la decisión de dónde va la etiqueta; el nombre `dashboard-colab-3` ya es fijo, así que puede ir antes).

## Parallel Example

```text
A la vez, tras T005:  S1 (T008) · S2 (T009) · H1 (T007) · H2 (T006, único en tests/db)
A la vez, tras T018:  S3 (T020, T021, T027) · H4 (T032)
```

## Implementation Strategy

1. **MVP** = US1 + US2 + US3 con el periodo por defecto: ya cubre los criterios 1–5 y 7 en modo base local.
2. Añadir US6 (copia sin secretos) y la guía para que la autora pueda entregar.
3. Añadir US4 (equivalencia y capturas de filtros) y US5 (modo instantánea y Colab).
4. US7 y Polish: un solo cuaderno, documentación, suite completa, tabla de la rúbrica.
