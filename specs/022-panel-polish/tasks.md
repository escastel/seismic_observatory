---

description: "Task list for feature 022: polish of the Streamlit panel (M1–M15), new opening period last-30d shared with the delivery notebook"
---

# Tasks: Pulido del panel de Streamlit

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/periods.md](contracts/periods.md), [contracts/panel-ui.md](contracts/panel-ui.md), [quickstart.md](quickstart.md)

**Tests**: pedidas por la spec (FR-036): periodo nuevo y su referencia, ND con referencia 0, regla de «sin minigráfica con pocos puntos» y rótulos aclarados; más medidas y capturas (FR-028, quickstart V1–V14). Las pruebas comprueban comportamiento (fechas, cifras, presencia o ausencia de la figura), no solo texto.

**Reglas**: código, identificadores, ficheros y comentarios en inglés; textos visibles y documentación en español. LF en todo; desde Python en Windows, `newline="\n"`. **Nunca** leer ni imprimir `.env` ni ejecutar `docker compose config`. `MSYS_NO_PATHCONV=1` delante de las órdenes con rutas de contenedor. En este equipo `python3` no existe: `py -3`. Ficheros largos con la herramienta Write. **No tocar** `db/queries/*.sql`, `notebooks/*.ipynb`, `notebook-html/`, `docs/evidence/021/` ni el formato de la instantánea. Nada contra Azure ni con `compose.remote-db.yaml`: solo la instantánea local de `data/snapshots/` y la sintética de las pruebas. Nunca la imagen Docker de Playwright. Si algo exige datos nuevos en la instantánea: parar y avisar a la autora.

**Confirmación expresa cada vez**: commit, push, PR y merge. El redespliegue en Streamlit Community Cloud y volver a ejecutar el cuaderno contra la base en uso los hace la autora (`[AUT]`).

**Concurrencia**: los agentes no ejecutan `tests/db`. Cada agente ejecuta solo su fichero de pruebas con `bash tests/dashboard/run_app_tests.sh <fichero>`; la suite completa la ejecuta la sesión principal una vez (T040).

**Agentes** (norma de `CLAUDE.md`: nuevos, en segundo plano, prompt corto que apunta a este fichero y a los contratos; sin commit; sin tocar `.env`; informe de menos de 200 palabras):

- `[A0]` sesión principal: `dashboard/delivery.py`, `dashboard/panel_data.py`, `dashboard/assets/delivery.js`, `tests/unit/test_delivery_page.py`, panel local, capturas y medidas, `docs/evidence/022/` (salvo `capture.mjs`), comprobación de noviembre, suite completa, memoria e integración.
- `[S1]` Sonnet: `streamlit_app/layout.py`, `streamlit_app/style.css`, `streamlit_app/app.py`.
- `[S2]` Sonnet: `streamlit_app/phenomenon.py`.
- `[S3]` Sonnet: `streamlit_app/quality.py`, `streamlit_app/pipeline.py`.
- `[S4]` Sonnet: `tests/dashboard/test_app.py`, `tests/dashboard/test_panel_data.py`, `tests/dashboard/test_aggregate.py` (y `tests/dashboard/support.py` si hace falta).
- `[H1]` Haiku: `docs/evidence/022/capture.mjs`.
- `[H2]` Haiku: `README.md`, `notebooks/README.md`.

S1, S2 y S3 no comparten ficheros y van a la vez tras la fase 2: `layout.kpi_card` no cambia de firma y `layout.header` y `layout.show_figure` solo ganan parámetros opcionales (`short=None`, `config=None`), así que S2 y S3 pueden llamarlos antes de que S1 termine (la regla de 5 puntos y el desplegable viven dentro de `layout.py`). H1 va en la fase 1. S4 cuando terminan S1, S2, S3 y T005–T008. H2 cuando hay medidas (T035).

## Phase 1: Setup

- [X] T001 [A0] Crear `docs/evidence/022/README.md` con la tabla de mejoras M1–M15 y de escenarios V1–V14 vacía (escenario, esperado, observado, evidencia) según [quickstart.md](quickstart.md)
- [X] T002 [P] [H1] Crear `docs/evidence/022/capture.mjs` a partir de `docs/evidence/021/capture.mjs` (que no se toca): siete tamaños `1920×1080, 1920×950, 1536×730, 1366×768, 1024×768, 768×1024, 390×844`; argumento de etiqueta (`before`/`after`) en el nombre de la captura; por página y tamaño, `mainScrollHeight`, `mainClientHeight`, `fitsHeight` (`mainScrollHeight ≤ mainClientHeight`), `docScrollWidth`, `innerWidth`, `fitsWidth`, `charts` (`.js-plotly-plot`), `exceptions` (`[data-testid="stException"]`), `pageErrors`, `loadMs` en `measures.json` (forma de [data-model.md](data-model.md) §4); y un modo `sidebar` (argumento de página `sidebar`) que en 1920×950 y 390×844 registra `collapseButtonVisible`, `expandButtonVisible`, `expandButtonBox` y `overlapsText` (con `document.elementsFromPoint` en las esquinas y el centro del botón, elementos de texto de `stMain` bajo él) en las fases `inicial`, `tras-scroll` (plegar si se puede y desplazar `stMain` 600 px), `tras-abrir` (pulsar el botón; `sidebarOpenAfterClick`) `tras-recargar-plegado` (plegar, recargar, repetir) y `tras-ensanchar` (solo desde 390×844: con el lateral plegado, cambiar la ventana a 1920×950 con `page.setViewportSize`, comprobar que `stExpandSidebarButton` está visible y que al pulsarlo se abre el lateral), con captura en cada fase y `sidebar/sidebar.json` (§5). Solo `playwright-core` y el Chrome local; ninguna dirección salvo la URL local del argumento
- [X] T003 [A0] Arrancar el panel local sobre la instantánea más reciente de `data/snapshots/` (como en `docs/evidence/021/p08-p09-layout.md`) y guardar las capturas y medidas «antes» con `node docs/evidence/022/capture.mjs http://localhost:8501 docs/evidence/022/screens-before` y el modo `sidebar` en `docs/evidence/022/sidebar-before/`

## Phase 2: Foundational (periodo nuevo; bloquea US2 y las pruebas)

- [X] T004 [A0] En `dashboard/delivery.py`, `periods()` añade primero `{"id": "last-30d", "kind": "recent", "label": "Últimos 30 días (hasta el <d> <mes corto>)", "ref_label": "mismas fechas de <año de start − 1>", "start": hoy − 30 días, "end": hoy}` con `hoy` = medianoche UTC del día de `reference_time` (último día incluido: `hoy − 1 día`); cada periodo existente gana `kind` (`month`/`year`/`ytd`) y `ref_label` (su `label` con el primer año − 1), sin cambiar `id`, `label`, `start` ni `end`; `default_filters()` devuelve `{"period": "last-30d", "mag_lo": 4.0, "mag_hi": 9.0, "area": "all"}` ([contracts/periods.md](contracts/periods.md))
- [X] T005 [A0] En `dashboard/panel_data.py`, `period_info` elige por `kind` y no por `len(period_id)`: `recent` → `previous = (start − 30 días, start)`, `weekly = False`; `month`, `year` e `ytd` sin cambios; añadir `kind` y `ref_label` a la salida
- [X] T006 [A0] En `dashboard/assets/delivery.js`, el rótulo de la referencia es `period.ref_label` si existe y, si no, `refLabel(period.label)` (HTML ya exportados)
- [X] T007 [A0] Ampliar `tests/unit/test_delivery_page.py`: `last-30d` primero con `[2026-11-13, 2026-12-13)` y etiqueta «Últimos 30 días (hasta el 12 dic)» para `reference_time = 2026-12-13T06:30Z`; `reference_time` a las 00:00:00 UTC (termina el día anterior); referencia con 29 de febrero; periodos existentes con los mismos `id`, `label`, `start` y `end` que antes; `default_filters` → `last-30d`; `kind` y `ref_label` en todos. Ejecutar solo ese fichero en el contenedor `tests`
- [X] T008 [A0] Comprobar en local que `aggregate.aggregate` y `delivery_aggregate.js` dan lo mismo para `last-30d` con la instantánea real (`bash tests/dashboard/run_app_tests.sh test_aggregate.py`) antes de lanzar S4

**Checkpoint**: periodos nuevos en `dashboard/`; las historias pueden empezar.

## Phase 3: User Story 1 - Leer el panel sin que nada tape el contenido (P1) 🎯 MVP

**Goal**: ningún control flota sobre el contenido, la minigráfica no cruza el texto y los filtros que no aplican se ven como una sola nota (M1, M3, M12).

**Independent Test**: quickstart V2, V3 y V11 en 1920×950 y 390×844.

- [X] T009 [P] [US1] [S1] En `streamlit_app/style.css` (M1, research R1): `@media (min-width: 1025px) { [data-testid="stSidebarCollapseButton"] { display: none } }`; `[data-testid="stExpandSidebarButton"]` con `pointer-events: auto`, fondo blanco, borde `#d5d9df`, radio 8 px y sombra suave; `[data-testid="stAppViewContainer"]:has([data-testid="stExpandSidebarButton"]) .block-container { padding-top: 3.2rem }`
- [X] T010 [P] [US1] [S1] En `streamlit_app/layout.py` y `streamlit_app/style.css` (M3, R4): `sparkline` con `height = 46` y `margin t = 6, b = 4`; contenedor de la figura con margen superior de 0,35 rem; la etiqueta del paso (`obs-spark-tag`) en su propia línea, sin `margin-top` negativo; la línea nunca cruza `obs-kpi-change`; además, `show_figure(fig, key, height=None, config=None)` acepta una configuración propia (por defecto `CHART_CONFIG`) para el mapa de T015
- [X] T011 [P] [US1] [S1] En `streamlit_app/app.py` y `streamlit_app/style.css` (M12, R5): en las páginas donde no aplican, magnitud y país se dibujan dentro de `st.container(key="obs-na-filters")` oculto con CSS (`display: none`), sin `disabled` ni la nota repetida; una única nota «Magnitud y país solo se aplican en «Fenómeno»; se conservan al volver.»; el periodo sigue igual. `layout.NOT_APPLICABLE` se sustituye por la nota nueva

**Checkpoint**: V2, V3 y V11 se pueden comprobar.

## Phase 4: User Story 2 - Abrir el panel con datos recientes (P1)

**Goal**: el panel y el cuaderno abren en «Últimos 30 días (hasta el …)», comparado con las mismas fechas del año anterior (M2).

**Independent Test**: quickstart V1 y apertura del panel sin filtros previos.

- [X] T012 [P] [US2] [S2] En `streamlit_app/phenomenon.py`, el rótulo de la referencia sale de `period["ref_label"]` (con respaldo a `_ref_label(period["label"])`), en la leyenda, en las líneas de cambio de los KPI y en los pies de las gráficas; y pasa a `layout.header` la línea corta `short` de T028 (periodo · magnitud · ámbito · aviso de periodo incompleto)
- [X] T013 [US2] [A0] Comprobar en el panel local que abre en `last-30d`, que la declaración da `13 nov – 12 dic 2026` frente a `13 nov – 12 dic 2025` (o las fechas de la instantánea usada) y que un periodo guardado que ya no existe vuelve a `last-30d`; captura en `docs/evidence/022/`

## Phase 5: User Story 3 - Ver en el mapa dónde fueron los terremotos (P1)

**Goal**: mapa con proporción correcta, sin eventos cortados, con zoom, restablecer y leyenda (M4).

**Independent Test**: quickstart V4.

- [X] T014 [US3] [S2] En `streamlit_app/phenomenon.py` (`_map_figure`, R3): `yaxis.scaleanchor = "x"`, `scaleratio = 1`, `constrain = "domain"`; longitud `[-180, 180]`; latitud `[max(-90, min(-60, lat_min − 5)), min(90, max(85, lat_max + 5))]`; `dragmode = "pan"`; sin `fixedrange` en el mapa; `H_MAP` entre 250 y 280 px (se ajusta con las medidas de T035); mantener el contorno local (sin `Scattergeo` ni CDN)
- [X] T015 [US3] [S2] En `streamlit_app/phenomenon.py`, mostrar el mapa con su propia configuración: `scrollZoom: true`, `displayModeBar: true`, `displaylogo: false` y `modeBarButtonsToRemove` con todo salvo `resetScale2d`; el resto de gráficas siguen con `layout.CHART_CONFIG`. Usa el parámetro `config` que S1 añade a `layout.show_figure` en T010 (S2 no toca `layout.py`)
- [X] T016 [US3] [S2] En `streamlit_app/phenomenon.py`, leyenda mínima de tamaño (M 4, M 5, M 6+ con el mismo tamaño de punto del mapa) y «naranja = M ≥ 6» en el pie del mapa; el detalle de cada punto sigue con lugar, fecha y hora UTC, magnitud y profundidad (ND si falta)

## Phase 6: User Story 4 - Saber qué esperar si el panel está dormido (P1)

**Goal**: mensaje de carga claro en frío y documentación del despertar (M5).

**Independent Test**: quickstart V5 y lectura de los dos README.

- [X] T017 [P] [US4] [S1] En `streamlit_app/app.py`, el `st.spinner` de `get_engine` dice «Preparando el panel: descargando y comprobando la instantánea de datos (puede tardar hasta un minuto la primera vez)…»
- [X] T018 [US4] [A0] Arranque en frío en local (reiniciar el panel con la caché vacía): capturas a los 2 s y al terminar en `docs/evidence/022/cold-start/`; comprobar que no aparece `stException` ni traza
- [X] T019 [P] [US4] [H2] En `README.md` (sección del panel) y en `notebooks/README.md` (nota para la entrega): Streamlit Community Cloud duerme el panel tras unas 12 horas sin tráfico; despertarlo tarda unos minutos; abrir el enlace unos minutos antes de enseñarlo. En `notebooks/README.md`, anotar además el cambio intencionado del cuaderno (periodo «Últimos 30 días» y apertura en él, spec 022) y que su salida versionada queda desfasada hasta volver a ejecutarlo contra la base en uso. Sin IP, cuentas ni rutas propias

## Phase 7: User Story 5 - Entender cifras que parecen contradecirse (P2)

**Goal**: rótulos con ámbito y sin minigráficas de pocos puntos (M6, M8).

**Independent Test**: quickstart V3 y V6.

- [X] T020 [P] [US5] [S1] En `streamlit_app/layout.py` (M8, R4): `MIN_SPARK_POINTS = 5`; `drawable(series)` verdadero si la serie tiene al menos 5 valores no `None` y no NaN; `kpi_card` solo dibuja la minigráfica si la serie actual es `drawable` (la de referencia solo si también lo es) y, si no, un `<div class="obs-spark-empty">` de 46 px más la etiqueta del paso, para alinear la fila
- [X] T021 [P] [US5] [S3] En `streamlit_app/pipeline.py` (M6): caja PostgreSQL «N eventos cargados en la base en <periodo>, incluida la carga histórica · …»; una frase bajo el diagrama que explique que esa cifra cuenta eventos por fecha de carga en la base y de cualquier magnitud, y que «Fenómeno» cuenta terremotos M ≥ 4 por fecha en que ocurrieron. Además (FR-010), la declaración dice con fechas el periodo anterior (`info["previous"]`) y la página pasa a `layout.header` la línea corta `short` de T028
- [X] T022 [P] [US5] [S3] En `streamlit_app/quality.py` (M6): el KPI se muestra como «Profundidad negativa (feed, periodo)» (cambio solo de presentación en la página: si el rótulo viene de `panel_data.quality_kpis`, sustituirlo en `quality.py`, sin tocar `dashboard/`); la tabla de perfil mantiene el subtítulo «toda la instantánea» y su fila de profundidad dice «(toda la instantánea)» en la columna de anomalías; `_has_values` se conserva y se combina con la regla de `layout.drawable`. Además (FR-010), la declaración de la página dice con fechas el periodo anterior con el que se comparan los KPI de «periodo anterior» (`info["previous"]`, p. ej., «periodo anterior: 14 oct – 12 nov 2026») y el del año anterior (`info["year_ago"]`); y pasa a `layout.header` la línea corta `short` de T028 (periodo · filtro: periodo · aviso)

## Phase 8: User Story 6 - Leer gráficas sin textos que se pisen (P2/P3)

**Goal**: sin etiquetas superpuestas en barras, consultas, diaria e histograma; espacio entre bloques (M7, M9, M13, M14, M15).

**Independent Test**: quickstart V7, V8 y V12.

- [X] T023 [P] [US6] [S2] En `streamlit_app/phenomenon.py` (M7, R7): `_bars_h` con `H_BARS = 220`, `bargap = 0.3` y la cifra de la referencia dentro del extremo de la barra cuando cabe (`textposition = "auto"`) y fuera cuando no, letra de 14 px; si en 1366×768 aún se pisan, mostrar 6 países (solo en el panel; `aggregate` no cambia)
- [X] T024 [P] [US6] [S3] En `streamlit_app/pipeline.py` (M9): sin título de eje en la gráfica de consultas (la unidad pasa al título «Consultas a USGS por día»), `legend.traceorder = "normal"` con Correctas antes que Fallidas, y 1 rem de margen antes del bloque siguiente
- [X] T025 [P] [US6] [S2] En `streamlit_app/phenomenon.py` (M13): en `_daily_figure`, separar la marca «0» del eje vertical y la primera fecha (`ticklabelstandoff` de 6 px o rango x desde 0,3; si no basta, sin marca 0)
- [X] T026 [P] [US6] [S2] En `streamlit_app/phenomenon.py` (M14): en `_hist_figure`, texto vacío en las barras con 0 y la línea gris de referencia dibujada antes que las barras para que no tape su contorno
- [X] T027 [P] [US6] [S3] En `streamlit_app/pipeline.py` (M15): 1 rem de margen inferior en el párrafo `obs-decl` de «Tubería» antes de la gráfica siguiente

## Phase 9: User Story 7 - Ver lo importante sin desplazarse en portátiles y móviles (P2)

**Goal**: alturas medidas y ajustadas, cabecera plegada en móvil (M10, M11).

**Independent Test**: quickstart V9 y V10.

- [X] T028 [P] [US7] [S1] En `streamlit_app/layout.py` y `streamlit_app/style.css` (M11, R6): `header` dibuja la declaración y el objetivo en `obs-lines-wide` (oculto a ≤ 640 px) y dentro de `st.container(key="obs-lines-narrow")` con `st.expander("Qué muestra y cómo se calcula", expanded=False)` (oculto a > 640 px); fuera del desplegable y solo a ≤ 640 px, una línea corta siempre visible (`obs-lines-short`) con el periodo, los filtros aplicados y «El periodo reciente puede estar incompleto.» (principio VII); `header` recibe esa línea como parámetro opcional `short=None` y, si no llega, la omite; título a 1,6 rem a ≤ 640 px; la letra del cuerpo no baja de 14 px
- [X] T029 [US7] [S2] En `streamlit_app/phenomenon.py` (M10): con las medidas «antes» de T003, ajustar `H_MAP`, `H_DAY`, `H_BARS` y márgenes para acercar «Fenómeno» a 1366×768 y 1536×730 sin bajar la letra ni deshacer T014 y T023

## Phase 10: Polish, evidencia y cierre

- [X] T030 [S4] Pruebas en `tests/dashboard/test_panel_data.py`: `period_info` de `last-30d` (`previous` de 30 días, diario); KPI de calidad y tubería con referencia 0 → `change` `None` (ND) con `last-30d`
- [X] T031 [S4] Pruebas en `tests/dashboard/test_aggregate.py`: paridad Python–JavaScript con `last-30d` (sintética y real si existe `PANEL_REAL_SNAPSHOT`); ND cuando la referencia tiene 0 eventos con los filtros elegidos
- [X] T032 [S4] Pruebas en `tests/dashboard/test_app.py` (AppTest): apertura en `last-30d`; regla de 5 puntos (4 puntos → sin figura `spark-*`, 5 → con figura); rótulos aclarados de «Tubería» y «Calidad del dato»; fechas del periodo anterior en la declaración de ambas con `last-30d` (`[2026-10-14, 2026-11-13)` para la referencia de T007); línea corta con periodo, filtros y aviso presente en las tres páginas; nota única de filtros en «Calidad del dato» y valores de magnitud y país conservados al volver a «Fenómeno»; spinner sin excepción
- [X] T033 [A0] Comprobar lo entregado por S1, S2, S3 y S4 (revisión del diff contra [contracts/panel-ui.md](contracts/panel-ui.md)); corregir solapes de `layout.show_figure` si los hay
- [X] T034 [A0] Capturas «después» y prueba del botón: `node docs/evidence/022/capture.mjs http://localhost:8501 docs/evidence/022/screens` y modo `sidebar` en `docs/evidence/022/sidebar/`; comparar con T003 (V2, V3, V4, V7, V8, V10, V12)
- [X] T035 [A0] Tabla de medidas en `docs/evidence/022/measures.md` desde `measures.json` (21 filas): en qué tamaños cabe cada página sin desplazamiento; 0 px horizontales y 0 excepciones (SC-006); si hace falta, volver a T029 y repetir T034
- [X] T036 [H2] En `README.md` y en la documentación del panel, sustituir cualquier «una sola pantalla» por los tamaños en que la medida de T035 lo confirma (SC-007)
- [X] T037 [A0] Recuento local de eventos del catálogo por día de noviembre de 2026 con la instantánea más reciente (motor embebido, solo lectura) y lista de días con 0 eventos en `docs/evidence/022/november-coverage.md`
- [X] T038 [A0] En `docs/evidence/022/november-coverage.md`, las órdenes exactas para la autora contra la base en uso (perfil `notebook`, `MSYS_NO_PATHCONV=1`, como en `docs/evidence/019/author-steps.md`): `python -m dashboard quality catalog-coverage-by-day --start 2026-11-01T00:00:00Z --end 2026-12-01T00:00:00Z` (esperado `(0 filas)` si la cobertura está completa; cada fila es un día sin cubrir) y `python -m dashboard quality completeness`; cómo interpretar el −15,4 % y el pico de 113 del día 30 según el resultado. Sin IP ni nombres de cuenta
- [X] T039 [A0] Comprobación de seguridad del repositorio público: `git status`, `git diff --stat` y búsqueda de IP, tokens y rutas propias en los ficheros nuevos o cambiados
- [X] T040 [A0] Suite completa una sola vez: `bash tests/dashboard/run_app_tests.sh` y todo `tests/unit` en el contenedor `tests` (incluye los usuarios de `dashboard/delivery.py`: `deploy/publish_delivery.py` y `deploy/export-delivery.py`, cuyo periodo por defecto cambia); salidas en `docs/evidence/022/v14-tests.txt`
- [X] T041 [A0] Rellenar `docs/evidence/022/README.md` (M1–M15 hecho, parcial o descartado con su evidencia; V1–V14), la lista de lo que depende de la autora (`[AUT]`: redespliegue, comprobación en vivo del quickstart, volver a ejecutar el cuaderno, órdenes de noviembre) y actualizar la memoria del proyecto

## Dependencies & Execution Order

- Fase 1: T001 y T002 a la vez; T003 tras T002.
- Fase 2 (T004–T008) bloquea US2 y S4; las historias US1, US3, US4, US6 y US7 no dependen de ella y S1, S2 y S3 pueden empezar tras T003.
- S1 (T009, T010, T011, T017, T020, T028), S2 (T012, T014–T016, T023, T025, T026, T029) y S3 (T021, T022, T024, T027) a la vez; T015 depende del parámetro `config` de T010.
- S4 (T030–T032) tras S1–S3 y la fase 2.
- T033 → T034 → T035 → (T029 si hace falta) → T036; T037–T039 en cualquier momento tras la fase 2; T040 al final, una sola vez; T041 el último.

## Parallel Example

```text
Tras T003 y la fase 2:
  S1: T009, T010, T011, T017, T020, T028  (layout.py, style.css, app.py)
  S2: T012, T014, T015, T016, T023, T025, T026, T029  (phenomenon.py)
  S3: T021, T022, T024, T027  (quality.py, pipeline.py)
Mientras: A0 con T013, T018, T037, T038.
```

## Implementation Strategy

- **MVP**: fase 2 + US1 + US2 (botón, minigráfica, filtros y periodo de apertura): lo que más se nota al abrir el panel.
- Después US3 y US4 (mapa y arranque en frío), que completan las P1, y luego US5–US7.
- Cada historia se valida con su escenario del quickstart antes de pasar a la siguiente; la suite completa solo una vez al final.
