# Research: Cuadro de mando del observatorio en el cuaderno de análisis

**Feature**: `017-notebook-dashboard` · **Fecha**: 2026-12-01

Las decisiones de diseño (tres familias, umbrales, tipos de gráfico, estático, SQL compartido con la 018) se tomaron con la usuaria antes de la spec y no se reabren aquí. Este documento resuelve lo que quedaba abierto para implementarlas y recoge **las mediciones del 2026-12-01 contra la base de la nube** que obligaron a precisar tres definiciones.

Todas las mediciones de este documento son del 2026-12-01 hacia las 10:15 UTC, con el rol `observatory_reader` desde el contenedor `jupyter`, a través de `db-tunnel` (sano). Base: 36.007 filas en `core.event_current` (1.013 sintéticas), 2.667 en `core.extraction`, 36.824 en `core.message_log`, 18 en `core.quarantine` (16 sintéticas).

---

## R1. Biblioteca de gráficos y versión

- **Decision**: Plotly **7.1.0**, fijada en `jupyter/requirements.in` y recompilada con `pip-compile` en `jupyter/requirements.txt`, con la misma orden de su cabecera. Trae `narwhals` como dependencia transitiva, que también queda fijada.
- **Rationale**: `go.Indicator` (número con referencia) y su modo `gauge.shape = "bullet"` dan los bullet graph que matplotlib no tiene, y `make_subplots` con `specs` de tipo `indicator`/`xy` es lo que enseñan los apuntes (D2, D9). La 7.2.0 se publicó el 2026-11-24, hace solo 7 días; la 7.1.0 (2026-09-15) es la última versión con más de dos semanas, y declara compatibilidad con pandas 3 (extra `dev-pandas3`), que es la versión fijada del servicio (3.1.1).
- **Alternatives considered**: matplotlib (ya instalado): no tiene bullet graph ni indicador, y habría que dibujarlos a mano. Altair/Vega: otra dependencia sin indicador nativo. Dash, Streamlit, Panel: fuera de alcance por la spec.
- **Riesgo**: el renderizado de la exportación (R2) se comprueba en la primera tarea de implementación; si 7.1.0 fallara con pandas 3.1.1, se baja a la 6.x más reciente con la misma comprobación y se deja escrito.

## R2. Estático y exportable

- **Decision**: el cuaderno muestra cada figura con una función `show(fig)` que hace `display(HTML(fig.to_html(full_html=False, include_plotlyjs=<solo la primera vez>, include_mathjax=False)))`: cada figura sale como `text/html`, plotly.js se incrusta **una sola vez** y las demás figuras usan el objeto global `Plotly`. La exportación se hace con `jupyter nbconvert --to html --execute --HTMLExporter.mathjax_url= --HTMLExporter.require_js_url=`, que deja vacíos los dos scripts de CDN que añade la plantilla de nbconvert (`require.js` y MathJax 2), y se ve completa sin núcleo y sin conexión. No se usa `ipywidgets`, `FigureWidget` ni ningún control que necesite núcleo.
- **Hallazgo de T005 (2026-12-01)**: el renderizador `"notebook"` de Plotly 7.1.0 fija `include_mathjax="cdn"` en el código (`plotly/io/_base_renderers.py`, `NotebookRenderer.to_mimebundle`) y no se puede desactivar, así que cada figura cargaría MathJax 3 desde cdnjs; y la plantilla de nbconvert añade `require.js` y MathJax 2 desde cdnjs. Comprobado con un cuaderno desechable en el contenedor: con `show()` y los dos URL vacíos, el HTML (5,1 MB) tiene **una** copia de plotly.js, una llamada `Plotly.newPlot` por figura y **ningún** `<script src="http`. El cuadro de mando no tiene fórmulas, así que MathJax no hace falta.
- **Rationale**: el renderizador por omisión en JupyterLab guarda la figura como `application/vnd.plotly.v1+json`, que el exportador HTML de nbconvert no dibuja; `notebook_connected` carga plotly.js de un CDN y no se ve sin conexión (caso límite de la spec). `"notebook"` es el único que cumple las dos condiciones de FR-024.
- **Consecuencia sobre Git**: plotly.js pesa unos 4–5 MB. El cuaderno se versiona **sin salidas** (se limpia antes de cada commit con `jupyter nbconvert --clear-output --inplace`) y la exportación HTML **no se versiona**: se genera bajo demanda en `data/exports/` (ya ignorado por Git). La evidencia registra la orden, el tamaño, la huella SHA-256 y las comprobaciones de R9, no el fichero. Así el repositorio no crece 5 MB con cada ejecución y la salida, que cambia con los datos vivos, no deja datos de un día concreto en el historial.
- **Alternatives considered**: el renderizador `"notebook"` (carga MathJax de un CDN, ver el hallazgo); guardar el cuaderno con salidas (como el de la 016): inflaría el repositorio y su historial con cada ejecución. Exportar a PNG con kaleido: necesita un Chrome dentro de la imagen y pierde el tooltip; los apuntes piden exportación a HTML.
- **Interactividad futura**: si algún día hace falta (p. ej. cambiar de ventana), se hará con `updatemenus` de Plotly, que va dentro de la figura y sobrevive al HTML; nunca con `ipywidgets` (FR-023).

## R3. Cómo llega el SQL al cuaderno

- **Decision**: el servicio `jupyter` monta `./db/queries` en `/queries` **en solo lectura**. El cuaderno lee `/queries/dashboard.sql`, lo parte por las marcas `-- name:` con la misma regla que `tests/db/test_quality_queries.py` y ejecuta cada consulta por su nombre.
- **Rationale**: es una sola definición de las métricas, la misma que leen las pruebas y que copiará la 018 a Metabase (FR-001, FR-004). Montarlo, en vez de copiarlo a la imagen, evita reconstruir la imagen al editar una consulta, y en solo lectura el cuaderno no puede cambiarlo.
- **Impacto sobre la configuración efectiva**: añade un volumen al servicio `jupyter`, que tiene perfil propio y no arranca con `docker compose up`. Servicios, puertos publicados y variables de los dos modos no cambian (FR-027, SC-007); la comparación de la evidencia lo muestra.
- **Alternatives considered**: `COPY` en el Dockerfile (obliga a reconstruir con cada cambio); pegar el SQL en celdas del cuaderno (dos definiciones que divergen: es lo que la 018 no puede permitirse).

## R4. Consultas autosuficientes y portables a Metabase

- **Decision**: cada consulta es un único `SELECT` (con `WITH` si hace falta) sin parámetros, con todas las tablas calificadas por esquema (`core.`), anclada en `now()` y con los objetivos como columnas literales. Los valores no disponibles se devuelven como `NULL` numérico **y** como texto `'ND'` en una columna `*_display`, para que una herramienta sin código (Metabase) muestre ND sin lógica propia.
- **Rationale**: Metabase ejecuta SQL nativo tal cual; un parámetro del cuaderno, una función de Python o una tabla temporal no se transfieren. Calificar por esquema evita depender del `search_path` de cada cliente.
- **Exclusión de lo sintético**: se usan **las dos marcas**, igual que la API (`api/app/filters.py`): `event_id` con prefijo `synthetic-` **o** `'synthetic' = ANY(quality_flags)`. En la base de la nube hoy coinciden, pero `quality.sql` solo mira la marca; usar las dos no cuesta nada y cierra el caso en el que solo esté una.
- **Reproducción**: las consultas solo leen `core`; nunca `replay` (principio VI). El cuadro de mando no tiene sección de reproducción.

## R5. Ventanas fijas

- **Decision**:
  - Vista 1 (fenómeno): `[date_trunc('hour', now()) - 24 h, date_trunc('hour', now()))`, las 24 horas UTC completas anteriores a la hora en curso; las 24 ventanas salen de `generate_series`, así que las vacías aparecen con 0.
  - Vista 2 (tubería): `[date_trunc('hour', now()) - 23 h, now())`, porque mide el estado de un sistema en marcha y la hora en curso es la que más importa; empezar en una hora en punto hace que los ciclos por hora sumen el total, y los ciclos esperados se calculan con los segundos realmente transcurridos. La frescura no tiene ventana (es la edad de la última consulta correcta).
  - Vista 3 (fuente): `[date_trunc('day', now()) - 7 días, date_trunc('day', now()))`, los 7 días UTC completos anteriores al día en curso.
  - Comparación con 2025: `[2025-01-01, 2026-01-01)`, 365 días en el denominador.
- **Rationale**: el principio VII pide ventanas fijas de una hora UTC sobre la ocurrencia y extremo final excluido; alinearlas a la hora hace que dos ejecuciones dentro de la misma hora den las mismas ventanas. En la vista 3, 24 horas con magnitud ≥ 4 son unos 40 eventos (62 en 7 días el 2026-12-01): una proporción sobre 40 eventos se mueve 2,5 puntos por un solo evento, y una semana es el mínimo que da una cifra legible.
- **Diferencia con el panel**: el panel usa «últimas 24 horas» hasta el instante de la consulta; la vista 1 termina al empezar la hora en curso. Se declara en la línea de periodo (FR-006).

## R6. Retardo de ocurrencia a ingesta: qué eventos cuentan

- **Medición**: mediana de `first_ingested_at - event_time` de los eventos reales del feed:
  - todos los eventos del feed (2.462): **437,9 min**; p95 1.318,5 min;
  - solo los ocurridos **dentro de una ejecución continua** del productor (entre su primer y su último ciclo, sin huecos entre ciclos de más de 180 s): **3,32 min** de mediana, p75 17,8 min, p95 940 min, sobre 365 eventos en 22 ejecuciones.
  - El equipo tuvo el productor en marcha **42,4 horas en 15 días** (24 ejecuciones).
- **Decision**: la métrica se limita a los eventos ocurridos dentro de una ejecución continua (el hueco máximo entre ciclos es la edad máxima de la comprobación de salud del productor, 180 s). Se mide la **mediana**, no el p95.
- **Rationale**: al arrancar, el productor recupera del feed de 24 horas todo lo ocurrido con el equipo apagado; ese retardo es del apagado, no de la tubería, y con él la mediana sería de horas y el KPI no diría nada. El p95 lo dominan redes sísmicas que publican en USGS con horas de retraso: es una característica de la fuente, no del software. La línea base de 3,3 min justifica el objetivo acordado de **< 5 min** (FR-012) con margen para la variación entre días.
- **Alternatives considered**: medir de `produced_at` a `processed_at` en `message_log` (solo el consumidor; deja fuera el productor, que es la mitad de la tubería); medir sobre todos los eventos (mide el horario de encendido del equipo).

## R7. Líneas base de la vista 3: filtros equivalentes

- **Medición**: proporción con `depth_km = 10`:
  - 2025, magnitud ≥ 4 (18.302 eventos): **45,12 %**;
  - feed, todas las magnitudes (2.462): **4,1 %**; por día, entre 0 % y 9,7 %;
  - últimos 7 días completos, magnitud ≥ 4 (62 eventos): 30,65 %.
  - Magnitud ausente: 0 en el feed y 0 en el catálogo (el catálogo se cargó con `minmagnitude = 4`, así que no puede tener magnitudes ausentes).
- **Decision**: la profundidad de 10 km se compara **con 2025 y con magnitud ≥ 4 en los dos periodos**; la magnitud ausente, **solo dentro del feed**: el periodo reciente frente a todo el feed anterior. Las dos líneas base se calculan en la consulta, nunca escritas a mano (FR-016).
- **Rationale**: la cifra del 41,1 % de la memoria de diseño es una mezcla de fuentes dominada por el catálogo M ≥ 4; comparar 7 días del feed (≈ 4 %) con ella daría una caída de 37 puntos que no es ningún cambio de USGS, sino de filtro. Es exactamente la comparación no equivalente que prohíbe el principio VII.
- **Advertencia que la vista declara**: la base solo tiene feed de los días en que el equipo estuvo encendido, y el catálogo de 2026 llega hasta el 2026-11-14; 62 eventos en 7 días es una muestra pequeña.

## R8. Objetivos de la tubería y su origen

| Métrica | Objetivo | Origen | Observado 2026-12-01 |
|---------|----------|--------|----------------------|
| Frescura | < 180 s | `--max-age 180` del healthcheck del productor (`compose.yaml`) | 55 s |
| Ciclos registrados / esperados | ≥ 95 % de 86.400 / `PRODUCER_INTERVAL_SECONDS` (60) = 1.440 | `PRODUCER_INTERVAL_SECONDS` | 68 (stack en marcha desde hace ~1 h) |
| Fallos definitivos | 0 | `USGS_MAX_ATTEMPTS` = 4: una fila con resultado de error ya agotó los intentos | 0 |
| Mediana del retardo | < 5 min | Línea base R6 | 2,9 min en la ejecución actual |
| p95 de la duración de la consulta | < 30.000 ms | `USGS_TIMEOUT_SECONDS` = 30 | 1.089 ms |
| Reintentos medios por ciclo | ≤ 1,1 | Línea base: 1,00–1,02 todos los días salvo el 2026-11-15 (1,10, día de las pruebas de fallo de la 003) | 1,00 |
| Cuarentena nueva | 0 | Línea base: 2 filas reales en todo el histórico, ambas del 2026-11-15 | 0 |

- **Decision**: los objetivos van como columnas literales en la consulta de cada métrica, con un comentario que dice de qué variable o línea base salen. Una prueba (`tests/db/test_dashboard_queries.py`) lee los valores por omisión de `compose.yaml` (las expresiones `${VAR:-valor}` y el argumento `--max-age` del healthcheck) y comprueba que coinciden con los de la consulta (FR-014, US5-6).
- **Rationale**: SQL no puede leer variables de entorno, y Metabase tampoco se las pasaría. Si alguien cambia la configuración por omisión sin cambiar el objetivo, la prueba falla. Es una prueba de comportamiento (lo que devuelve la consulta frente a lo que arranca el sistema), no de presencia de texto.
- **Por qué no `docker compose config`**: vuelca las contraseñas; está prohibido por `CLAUDE.md`.

## R9. Comprobación del cuaderno ejecutado

- **Decision**: un script `tests/notebook/check_dashboard.py`, ejecutado dentro del contenedor `jupyter` (`docker compose exec -T jupyter python -I - < ...`), ejecuta el cuaderno con `nbclient` (dependencia de nbconvert, ya instalada) y comprueba sobre **las salidas**:
  1. que cada figura de Plotly solo tiene trazas `bar` o `indicator`, y que todo `indicator` con `gauge` usa `shape = "bullet"` (cero velocímetros, tartas, donuts, dispersión, polares o 3D);
  2. que cada vista (celdas con la etiqueta `view-1`, `view-2`, `view-3`) tiene como máximo 4 KPI (indicadores de la fila superior) y 3 gráficos (ejes `xy` y bloques de bullet graph bajo esa fila); y, en la vista 2, que el color de alerta solo aparece en las métricas con `meets = false` (SC-009);
  3. que ninguna salida contiene el valor de `DB_READER_PASSWORD` ni de `JUPYTER_TOKEN` (leídos del entorno del contenedor, nunca impresos), ninguna dirección IPv4 literal, ni la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar);
  4. que el HTML exportado no carga scripts de fuera (`<script src="http...">`).
- **Rationale**: SC-002 y SC-006 se prueban sobre lo que el cuaderno produce, no sobre su código fuente (principio IX). El contenedor `jupyter` tiene los secretos en su entorno, así que puede compararlos sin que salgan nunca de él.
- **Alternatives considered**: ejecutar el cuaderno desde el contenedor `tests` (no tiene Plotly ni Jupyter, y añadirlos cambia su imagen); revisar a mano (no repetible).

## R10. Medición del coste y criterio de índices

- **Decision**: un módulo nuevo `tests/benchmark/dashboard_benchmark.py`, con el mismo método que `tests/benchmark/index_benchmark.py` de la 008: esquema desechable `bench` en la base **local**, mediana de 5 `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` tras una ejecución de calentamiento (los buffers y `pg_total_relation_size` de tablas e índices son la medida de memoria y E/S que pide el principio IX), tamaños **10.000, 100.000 y 1.000.000** de eventos (con `extraction` proporcional: una fila por minuto, igual que el productor) y borrado del esquema al terminar, también si falla. Las consultas de `dashboard.sql` se reescriben de `core.<tabla>` a `bench.<tabla>` solo para las tablas que se llenan (`event_current`, `event_version`, `extraction`, `quarantine`); `dim_country` y `dim_date` se leen de `core`.
- **Tamaño actual**: además, cada consulta se mide una vez con su volumen real en la base de la nube (`EXPLAIN ANALYZE` es de solo lectura y lo puede hacer `observatory_reader`), declarando que incluye el túnel. Con los tres tamaños sintéticos se cumplen los tres tamaños del principio IX; la medición real da el punto de partida.
- **Criterio de índice** (fijado **antes** de medir): una consulta es candidata si, con 1.000.000 de eventos, su plan tiene un `Seq Scan` sobre una tabla de más de 100.000 filas **y** tarda más de 50 ms. El índice se conserva si la consulta es **al menos 2 veces más rápida** con él en el tamaño mayor (`KEEP_RATIO = 2.0`, el mismo de la 008); si no, se documenta la medición y no se crea.
- **Candidatos a medir**: `core.extraction (source, purpose, requested_at)` (ciclos, fallos, duración y reintentos filtran por esas tres columnas; hoy solo hay un índice parcial sobre `requested_at` para la última consulta correcta) y `core.quarantine (quarantined_at)`. `message_log` no lo lee ninguna consulta del cuadro de mando (las revisiones salen de `event_version`, cuya clave primaria empieza por `event_id`), así que no se le añade nada; la memoria de diseño lo nombraba como posible tabla de las vistas 2 y 3 y la definición final de las métricas no la necesita.
- **Resultado (T021-T022, 2026-12-01)**: se conserva `extraction (source, purpose, requested_at)` (×506 en `pipeline-cycles` con 1M). Tras la primera ejecución se añadió el candidato `event_current (source, event_time)`, porque las consultas `source-*` también cumplían la regla de candidata: se descarta (×1,8 como máximo). Se descarta `quarantine (quarantined_at)` (ninguna consulta es candidata). Tres consultas se reescribieron por su forma, no con índices (`pipeline-ingestion-delay`, `source-revised` y `source-depth-10km-by-magnitude`). Detalle de las cuatro ejecuciones en `docs/evidence/017/q16-q18-indexes.md`.
- **Si un índice se conserva**: va en un fichero nuevo `db/sql/062_dashboard_indexes.sql` con `CREATE INDEX IF NOT EXISTS`, que `db/sql/apply.sh` aplica al crear una base y que se aplica a una base existente con `apply.sh <base> 062_dashboard_indexes.sql` (el modo de un solo fichero que ya existe para cambios idempotentes). Aplicarlo a la **base de la nube** es un cambio en la base viva y **pide confirmación expresa de la usuaria** antes de ejecutarlo. Su justificación se añade a `docs/data-dictionary.md` o al apartado de índices de la memoria, junto a los de la 002 y la 008.
- **Por qué no en la nube**: la VM tiene 1 GiB de RAM; un millón de filas la agotaría (caso límite de la 016) y mezclaría sintéticos con la base viva.

## R11. Diseño visual

- **Decision**: una plantilla propia derivada de `plotly_white` sin rejilla ni fondo, con: un gris neutro para todos los datos; un único color de alerta para «no cumple» (solo en la vista 2); el estado «cumple» en un tono discreto, no en verde saturado; etiquetas directas en las barras (`texttemplate`), barras ordenadas por valor y ejes desde cero; sin leyenda cuando hay una sola serie. «Sin país asignado» lleva siempre el mismo tono en todos los gráficos donde aparece (D6, «mismo color para la misma entidad»). La paleta se comprueba con la habilidad `dataviz` al implementar.
- **Rationale**: D3, D4, D6 y D10. El color solo tiene dos significados: «no cumple» y la identidad de «Sin país asignado».
- **Por qué no tarta ni velocímetro (FR-021)**: el ejemplo de clase usa una tarta para la distribución por categoría y un velocímetro para «ventas frente al objetivo». Aquí: la distribución por país tiene más de 100 categorías y la tarta solo permite comparar áreas, mal y con más de 2 valores; las barras ordenadas con etiqueta directa se leen por longitud. El velocímetro ocupa un círculo para un número y una marca; el bullet graph da lo mismo (valor, objetivo, escala) en una línea y permite poner tres indicadores uno debajo de otro y compararlos. El texto de esta justificación va en la celda de introducción del cuaderno y en la memoria.

## R12. Estructura del cuaderno

- **Decision**: `notebooks/02-dashboard.ipynb`, con: una introducción (público, familias, decisiones de diseño, fuera de alcance: móvil y Metabase), una celda de conexión igual que la de `01-current-state.ipynb` (variables de entorno, error claro si falta algo o la base no responde), una celda que carga el fichero de consultas y una sección por vista. Cada vista es **una figura** de `make_subplots` (fila de KPI arriba, gráficos debajo) precedida de su línea de declaración en Markdown generado; las celdas de cada vista llevan la etiqueta `view-N` en sus metadatos para R9.
- **Rationale**: una figura por vista hace que cada vista sea una pantalla y se lea en Z (D8, D9). La celda de conexión se copia de la 016 porque ya resuelve el modo, el error de conexión y la ausencia de secretos.
- **No se toca** `notebooks/01-current-state.ipynb`.

## R13. Pruebas de invariantes

- **Decision**: `tests/db/test_dashboard_queries.py`, siguiendo `tests/db/test_quality_queries.py`: carga `db/queries/dashboard.sql` por nombre, construye un conjunto de datos pequeño y totalmente conocido en `observatory_test` (con eventos sintéticos, de reproducción, sin magnitud, sin país, en el extremo final de una ventana, de 2025, y filas de `extraction` y `quarantine` con tiempos relativos a `now()`), y comprueba cada invariante de FR-029. Como las consultas usan `now()`, los datos se construyen relativos a `now()` dentro de la misma transacción (en PostgreSQL `now()` es constante dentro de una transacción), lo que hace las pruebas deterministas.
- **ND con media cero**: se comprueba con un segundo conjunto de datos conocido que no tiene ningún evento real de magnitud ≥ 4 en 2025 (solo uno sintético, que no debe contar); la consulta se ejecuta tal cual, sin reescribir su texto.
- **Sin duplicar definiciones**: la prueba no recalcula las métricas con otra fórmula salvo en el «recuento independiente» que pide US5-2, que es un `count(*)` directo sobre los datos conocidos.
