---

description: "Task list for feature 021: Streamlit panel in three pages (Fenómeno, Calidad del dato, Tubería) over snapshot v2, same figures as the delivery notebook"
---

# Tasks: Panel de Streamlit en tres páginas

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/aggregate.md](contracts/aggregate.md), [contracts/panel-queries.md](contracts/panel-queries.md), [contracts/panel-ui.md](contracts/panel-ui.md), [quickstart.md](quickstart.md)

**Tests**: pedidas por la spec (FR-009, FR-038, SC-001, SC-006, SC-008, principio IX). Comprueban cifras frente a una referencia independiente (JS del cuaderno o recuento sobre los CSV), no la presencia de texto.

**Reglas**: código, identificadores, ficheros y comentarios en inglés; textos visibles y documentación en español. LF en todo; desde Python en Windows, `newline="\n"`. **Nunca** leer ni imprimir `.env` ni ejecutar `docker compose config`. `MSYS_NO_PATHCONV=1` delante de las órdenes con rutas de contenedor. En este equipo `python3` no existe: `py`. Ficheros largos con la herramienta Write. **No tocar** `db/queries/dashboard.sql`, `db/queries/delivery.sql`, `notebooks/`, `notebook-html/` ni el formato de la instantánea. Nada contra Azure: solo la instantánea local de `data/snapshots/` y la sintética de las pruebas. Nunca la imagen Docker de Playwright.

**Confirmación expresa cada vez**: commit, push, PR, merge y cualquier publicación. El despliegue en Streamlit Community Cloud lo hace la autora (`[AUT]`).

**Concurrencia**: nunca dos ejecuciones de `tests/db` a la vez; los agentes no ejecutan `tests/db`. La suite completa la ejecuta la sesión principal una vez (T036). Dos ejecuciones de `run_app_tests.sh` a la vez sí pueden ir (contenedores sin estado compartido).

**Agentes** (norma de `CLAUDE.md`: nuevos, en segundo plano, prompt corto que apunta a este fichero y al contrato; sin commit; sin tocar `.env`; informe de menos de 200 palabras):

- `[A0]` sesión principal: `tests/dashboard/run_app_tests.sh`, revisión de `panel.sql` contra la instantánea real, `docs/evidence/021/` (incluido `capture.mjs`), guía local, memoria e integración.
- `[S1]` Sonnet: `dashboard/aggregate.py`, `tests/dashboard/test_aggregate.py`.
- `[S2]` Sonnet: `dashboard/panel_data.py`, `tests/dashboard/test_panel_data.py`.
- `[S3]` Sonnet: `streamlit_app/app.py`, `streamlit_app/layout.py`, `streamlit_app/style.css`.
- `[S4]` Sonnet: `streamlit_app/phenomenon.py`.
- `[S5]` Sonnet: `streamlit_app/quality.py`.
- `[S6]` Sonnet: `streamlit_app/pipeline.py`.
- `[S7]` Sonnet: `tests/dashboard/support.py`, `tests/dashboard/test_app.py`.
- `[H1]` Haiku: `db/queries/panel.sql`, `tests/dashboard/test_panel_queries.py`.
- `[H2]` Haiku: borrar `streamlit_app/views.py` y `dashboard/figures.py`; `README.md`, `docs/snapshot.md`, `docs/report.md` (solo las menciones al panel).

S1, H1 y la parte de `support.py` de S7 (T005) no comparten ficheros y van a la vez. S2 empieza cuando H1 termina (T006). S3 empieza tras T005; S4, S5 y S6 van a la vez cuando S3 termina (T011) y cada una cuando su capa de datos está lista. S7 (`test_app.py`) cuando las tres páginas existen. H2 al final.

## Phase 1: Setup

- [X] T001 [A0] Crear `docs/evidence/021/README.md` con la tabla P1–P16 vacía (escenario, esperado, observado, evidencia) según [quickstart.md](quickstart.md)
- [X] T002 [A0] Añadir `nodejs` (paquete de Debian, `apt-get install --no-install-recommends`) a la imagen de `tests/dashboard/run_app_tests.sh`; montar `data/snapshots/` en `/snapshots:ro` cuando exista (variable `PANEL_REAL_SNAPSHOT=/snapshots/<carpeta más reciente con dashboard-snapshot.tar.gz>`); ejecutar todos los ficheros `tests/dashboard/test_app.py`, `test_aggregate.py`, `test_panel_data.py` y `test_panel_queries.py` (los que existan); comprobar que la imagen se construye y que `node --version` responde

## Phase 2: Foundational (bloquea las historias)

- [X] T003 [P] [S1] Escribir `dashboard/aggregate.py` según [contracts/aggregate.md](contracts/aggregate.md): traducción literal de `dashboard/assets/delivery_aggregate.js` (`aggregate`, `period_bounds`, `fmt`, `signed`), misma estructura de salida (`kpis`, `daily`, `map_points`, `countries`, `sea`, `magnitude_hist`, `depth_bands`, `missing`, `meta`), `None` donde JS da `null`, sin dependencias fuera de la biblioteca estándar
- [X] T004 [P] [S1] Escribir `tests/dashboard/test_aggregate.py`: paridad con `node tests/notebook/aggregate_cli.js` en las 9 combinaciones del contrato sobre un payload de `delivery.pack()` hecho con eventos sintéticos (incluye 29-feb, M ≥ 6, sin profundidad, profundidad negativa, mar, país sin eventos el año anterior) y, si `PANEL_REAL_SNAPSHOT` existe, sobre la instantánea real cargada con `dashboard.engine.open_snapshot` y `delivery-events`; falla (no se salta) si falta `node`
- [X] T005 [P] [S7] Ampliar la instantánea sintética de `tests/dashboard/support.py` para las tres páginas: eventos con `latitude`, `longitude`, `place` y país/mar en 2025 y 2026 (mismo mes en ambos años), eventos del feed con 1 y 3 versiones, profundidades negativas con y sin `negative_depth`, profundidad 10 km, un evento sin magnitud, consultas `extraction` con `ok`, `not_modified`, `timeout` y `attempt_count > 1` y una `replay_selection`, y 1 entrada de cuarentena real; `compute_expected` y las pruebas existentes (`test_snapshot*.py`, `test_engine.py`) deben seguir pasando
- [X] T006 [P] [H1] Escribir `db/queries/panel.sql` con las 8 consultas de [contracts/panel-queries.md](contracts/panel-queries.md) (nombres, denominador, columnas en el orden del contrato, reglas comunes de evento real y desde 2024-01-01, sin `replay_selection`)
- [X] T007 [H1] Escribir `tests/dashboard/test_panel_queries.py`: cada consulta de `panel.sql` en el motor embebido sobre la instantánea sintética frente a un recuento independiente con `csv` sobre los mismos CSV (0 diferencias); y sobre la real si `PANEL_REAL_SNAPSHOT` existe
- [X] T008 [A0] Ejecutar `panel.sql` sobre la instantánea real local y revisar que las cifras son coherentes con el manifiesto de esa instantánea (51 917 eventos, 54 709 versiones, 61 con `negative_depth`, 2 en cuarentena, 9 523 consultas; el mockup usaba una instantánea anterior con 35 312 eventos); anotar las cifras en `docs/evidence/021/p11-quality-counts.md`
- [X] T009 [S2] Escribir `dashboard/panel_data.py`: `load_events(engine)` (`delivery-events` → DataFrame con `in_scope` → `delivery.pack(..., origin="snapshot")`), `run_named(engine, path, name)`, sumas por periodo y por periodo de referencia (R5: año anterior para métricas del catálogo; periodo anterior de la misma duración para feed y cuarentena), serie semanal ISO del 10 km, perfil con decisiones fijas de [contracts/panel-ui.md](contracts/panel-ui.md), resumen de tubería (KPI, consultas por día, frescura con aviso > 7 días); sin Streamlit
- [X] T010 [S2] Escribir `tests/dashboard/test_panel_data.py`: sumas por periodo y referencia frente a recuentos filtrados por fecha sobre la instantánea sintética; ND cuando la referencia es 0; periodo sin consultas registradas; frescura y antigüedad
- [X] T011 [S3] Reescribir `streamlit_app/app.py` (carga, verificación, autocomprobación y recarga de la 018 sin cambios; `st.navigation` con las 3 páginas por funciones, «Fenómeno» por defecto; lateral con filtros en `st.session_state` claves `period`, `mag_range`, `area` según [data-model.md](data-model.md) §2: «`mag_range` 4,0–9,0 en pasos de 0,5; `lo < hi`», «un `country_id` que no está en el payload vuelve a `"all"`»; «Quitar filtros»; nota «No aplica en esta página»; pie con la hora de referencia y las fuentes; aviso > 7 días; mensajes de error en español) y crear `streamlit_app/layout.py` (paleta R8, cabecera con leyenda, declaración, tarjeta KPI con minigráfica, gráfico vacío «Sin eventos con estos filtros», inyección de CSS) y `streamlit_app/style.css` (R7: compacto, letra grande, `flex-wrap` ≤ 1280 px). Páginas como funciones vacías con su título para poder arrancar

**Checkpoint**: el panel arranca con tres páginas vacías y filtros compartidos; agregación y consultas probadas.

## Phase 3: User Story 1 - Entender de un vistazo qué ha pasado en un periodo (Priority: P1) 🎯 MVP

**Goal**: «Fenómeno» con el diseño del mockup y las mismas cifras que el cuaderno.

**Independent Test**: panel con la instantánea local y periodo por defecto: 4 KPI con referencia y minigráfica, 5 visualizaciones, cifras = JS del cuaderno.

- [X] T012 [S4] Escribir `streamlit_app/phenomenon.py` según [contracts/panel-ui.md](contracts/panel-ui.md) §Fenómeno: título, declaración, objetivo, 4 KPI (cifra de M ≥ 6 en naranja), mapa `Scattergl` sobre `dashboard/assets/world_outline.json` con tooltip (lugar, fecha y hora UTC, magnitud, profundidad o ND), línea diaria con año anterior y etiqueta del máximo, países por valor con referencia y nota del mar, histograma con escalera de referencia, bandas de profundidad; todo desde `aggregate.aggregate(payload, filters)`; barras desde cero; alturas fijas para 1920×1080
- [X] T013 [A0] Comprobar P3 (paridad sobre la instantánea real) y P4–P5 con el panel servido en local; evidencia en `docs/evidence/021/p03-parity.md`, `p04-kpis.md`, `p05-charts.md`

**Checkpoint**: MVP: «Fenómeno» completa y verificada.

## Phase 4: User Story 2 - Saber si los datos son fiables (Priority: P1)

**Goal**: «Calidad del dato» según el mockup, con denominadores y decisiones.

**Independent Test**: cada cifra con denominador y = recuento independiente.

- [X] T014 [P] [S5] Escribir `streamlit_app/quality.py` según [contracts/panel-ui.md](contracts/panel-ui.md) §Calidad: declaración con eventos y versiones, 4 KPI con referencia escrita (año anterior o periodo anterior), línea semanal del 10 km, tipos de magnitud ordenados por valor, tabla del perfil (ausentes > 0 en naranja), 10 km según magnitud (`source-depth-10km-by-magnitude`), línea de hallazgo con cifras calculadas; declaración con filtros, unidades, sin valor y aviso de periodo incompleto (FR-020); solo aplica el periodo (FR-020a)
- [X] T015 [A0] Comprobar P10–P11 con el panel servido en local; evidencia en `docs/evidence/021/p10-quality.md` y completar `p11-quality-counts.md`

## Phase 5: User Story 3 - Filtrar sin perder el contexto (Priority: P1)

**Goal**: filtros del lateral que actualizan la página y se conservan entre páginas.

**Independent Test**: cambiar cada filtro y cambiar de página con `AppTest`.

- [X] T016 [S7] Reescribir `tests/dashboard/test_app.py` con `AppTest`: arranque sin variables de base desde otro directorio; 3 páginas y «Fenómeno» por defecto; cifras de KPI por defecto y con 3 combinaciones = `aggregate()` (y este = recuento independiente); cambiar periodo cambia la referencia; magnitud y área se aplican a ambos periodos; combinación sin eventos da 0/ND sin excepción; «Quitar filtros»; los filtros sobreviven al cambio de página; «No aplica en esta página» en Calidad (magnitud, país) y Tubería; aviso de instantánea > 7 días; error de descarga en español; ningún `event_id` en la página
- [X] T017 [A0] Medir el tiempo de redibujado tras un filtro (< 3 s) con el panel servido en local y comprobar P6–P7; evidencia en `docs/evidence/021/p06-filters.md` y `p07-filters-pages.md`

## Phase 6: User Story 4 - Verlo bien en tableta y móvil (Priority: P2)

**Goal**: una pantalla a 1920×1080 y lectura apilada en tableta y móvil.

**Independent Test**: capturas a 1920×1080, 1024×768 y 390×844 con medidas.

- [X] T018 [A0] Escribir `docs/evidence/021/capture.mjs` (playwright-core del scratchpad, `executablePath` del Chrome instalado, sin secretos): abre cada página en los 3 tamaños, espera a que terminen los gráficos, guarda captura PNG y `scrollHeight`, `innerHeight`, `scrollWidth`, `innerWidth` en JSON
- [X] T019 [S3] Ajustar `streamlit_app/style.css` y las alturas de `streamlit_app/layout.py` con las medidas de T018 hasta que «Fenómeno» quepa a 1920×1080, «Calidad del dato» quepa o deje solo la tabla bajo el pliegue (FR-035) y no haya desplazamiento horizontal en 1024×768 ni 390×844 (el agente recibe las medidas y capturas en `docs/evidence/021/screens/`)
- [X] T020 [A0] Repetir las capturas; incluida «Calidad del dato» a 1920×1080; evidencia P8–P9 en `docs/evidence/021/p08-one-screen.md` y `p09-responsive.md`

## Phase 7: User Story 5 - Entender cómo llegan los datos (Priority: P2)

**Goal**: «Tubería» con diagrama, frescura y consultas a USGS.

**Independent Test**: cifras = recuento independiente; Kafka y consumidor «no disponible sin conexión a la base».

- [X] T021 [P] [S6] Escribir `streamlit_app/pipeline.py` según [contracts/panel-ui.md](contracts/panel-ui.md) §Tubería: 4 KPI con referencia «periodo anterior» o ND, diagrama de 6 cajas en HTML con cifra o «no disponible sin conexión a la base», consultas por día (correctas azul, fallidas naranja, desde cero), frescura, mensaje cuando el periodo es anterior al 15 nov 2026; versiones como total de la instantánea; declaración con filtro, unidades, sin duración y aviso de periodo incompleto (FR-028); solo aplica el periodo
- [X] T022 [A0] Comprobar P12 con el panel servido en local; evidencia en `docs/evidence/021/p12-pipeline.md`

## Phase 8: User Story 6 - Desplegar y comprobar el panel (Priority: P2)

**Goal**: guía de despliegue, evidencia completa y tabla de la rúbrica.

**Independent Test**: la autora despliega con la guía y las tres páginas abren.

- [X] T023 [A0] Escribir la guía local `docs/evidence/021/author-steps.md` (ignorada; comprobar con `git check-ignore`): requisitos, cuenta de Streamlit Community Cloud con GitHub, repositorio y rama, fichero principal `streamlit_app/app.py`, Python 3.12, sin secretos, comprobación de las 3 páginas, qué anotar en P16
- [X] T024 [A0] Comprobar P13 (instantánea de > 7 días copiada con `reference_time` antiguo en el scratchpad, y URL inexistente) y P14 (paleta, textos, sin `event_id`); evidencia en `docs/evidence/021/p13-errors.md` y `p14-palette.md`
- [X] T025 [A0] Escribir `docs/evidence/021/p16-rubric.md`: tabla de los 7 criterios (nivel que alcanza el panel, por qué, evidencia enlazada; el 1 «no aplica: sin conexión a la base por la constitución 2.3.0»)
- [ ] T026 [AUT] Desplegar el panel en Streamlit Community Cloud con la guía y pasar la URL; la sesión principal la anota en P16

## Phase 9: Polish & Cross-Cutting Concerns

- [X] T027 [H2] Borrar `streamlit_app/views.py` y `dashboard/figures.py` con `git rm` tras confirmar con `grep` que nadie más los importa; los pines de `streamlit_app/requirements.*` no cambian
- [X] T028 [H2] Actualizar las menciones al panel en `README.md`, `docs/snapshot.md` y `docs/report.md`: tres páginas, mismos filtros que el cuaderno, sin ventanas de 24 h/7 días/30 días ni filtros por clic (sin tocar otras secciones)
- [X] T029 [A0] Ejecutar `bash tests/dashboard/run_app_tests.sh` completo (P1); evidencia en `docs/evidence/021/p01-tests.md`
- [X] T030 [A0] Comprobar P2 (navegación y arranque) y P15 (búsqueda de IP, claves y `CHECK_FORBIDDEN_WORDS` sobre los ficheros versionados de la spec; `git status` sin mockups ni rúbrica); evidencia en `p02-pages.md` y `p15-secrets.md`
- [X] T031 [A0] Ejecutar la suite general una sola vez (contenedor `tests` con `-e PGHOST=postgres`, sin cambiar el stack de modo; `tests/db` sin otra ejecución en paralelo) y anotar el resultado en `p01-tests.md`
- [X] T032 [A0] Completar `docs/evidence/021/README.md`, marcar las tareas y actualizar la memoria del proyecto; enseñar `git status` a la autora y pedir permiso para el commit (ficheros uno a uno)

## Dependencies & Execution Order

- Setup (T001–T002) → Foundational (T003–T011) → historias.
- T003/T004 (S1), T005 (S7), T006 (H1) en paralelo. T007 tras T006. T008 tras T006. T009/T010 (S2) tras T006. T011 (S3) tras T005.
- US1 (T012) necesita T003 y T011. US2 (T014) necesita T009 y T011. US5 (T021) necesita T009 y T011. T012, T014 y T021 van a la vez (ficheros distintos).
- US3 (T016) necesita T012, T014 y T021. US4 (T018–T020) necesita T012, T014 y T021. US6 al final. Polish T027–T028 tras T016; T029–T032 al final.

## Parallel Example

```text
Ronda 1: S1 (T003, T004) · H1 (T006, luego T007) · S7 (T005)
Ronda 2: S2 (T009, T010) · S3 (T011)
Ronda 3: S4 (T012) · S5 (T014) · S6 (T021)
Ronda 4: S7 (T016) · A0 (T018) → S3 (T019) · H2 (T027, T028)
```

## Implementation Strategy

MVP = Phase 1 + 2 + US1 («Fenómeno» con las mismas cifras que el cuaderno). Después Calidad (US2) y filtros probados (US3), que completan las historias P1; luego responsivo, Tubería y despliegue. Cada fase deja evidencia antes de pasar a la siguiente.
