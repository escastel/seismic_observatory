# Investigación (fase 0): pulido del panel de Streamlit

Todas las incógnitas del contexto técnico quedan resueltas aquí. Fuentes: el código de `main`
(`streamlit_app/`, `dashboard/delivery.py`, `dashboard/aggregate.py`, `dashboard/panel_data.py`,
`dashboard/assets/delivery*.js`), las capturas de `docs/evidence/021/screens/` y el paquete de Streamlit 1.68.0
instalado en la imagen `observatory-panel-tests:clean`.

## R1 · Selectores de Streamlit 1.68 (M1, M11, M12)

Comprobado con `grep` sobre `streamlit/static/static/js/*.js` dentro de la imagen de pruebas (Streamlit 1.68.0):
`stExpandSidebarButton`, `stSidebarCollapseButton`, `stHeader`, `stMain`, `stAppViewContainer` y `stExpander`
existen; `stSidebarCollapsedControl` (nombre de versiones antiguas) ya no existe.

- **Decision**: CSS en `streamlit_app/style.css`:
  - `@media (min-width: 1025px)`: `[data-testid="stSidebarCollapseButton"] { display: none }`. El lateral no se
    puede plegar en escritorio. Se mantiene `stExpandSidebarButton` visible siempre (si el lateral llega plegado
    de una sesión en móvil y se ensancha la ventana, sigue habiendo forma de abrirlo).
  - `stExpandSidebarButton`: fondo blanco, borde `#d5d9df`, radio 8 px y sombra suave; `pointer-events: auto`.
  - Espacio reservado: `[data-testid="stAppViewContainer"]:has([data-testid="stExpandSidebarButton"]) .block-container
    { padding-top: 3.2rem }`. Solo cuando el botón existe, es decir, con el lateral plegado.
- **Rationale**: no hay API de Streamlit para esto; los `data-testid` son la interfaz estable que ya usa la spec 021.
  `:has` lo admiten Chrome, Edge, Safari y Firefox actuales.
- **Alternatives considered**: devolver la cabecera opaca (ocupa 3,75 rem siempre, también en escritorio, y empeora
  M10); `initial_sidebar_state="expanded"` (no evita que el usuario la pliegue ni arregla el móvil).
- **Riesgo**: un cambio de versión de Streamlit puede renombrar los `data-testid`. La prueba del botón (quickstart V2)
  lo detecta; la versión está fijada en `streamlit_app/requirements.txt`.

## R2 · Periodo «últimos 30 días completos» (M2)

- **Decision**: `dashboard.delivery.periods()` añade un periodo con `id = "last-30d"`, `start = hoy_UTC − 30 días`,
  `end = hoy_UTC` (medianoche UTC del día de la hora de referencia, excluida), **el primero de la lista**, y
  `default_filters()` lo devuelve como periodo de apertura. Cada periodo lleva dos campos nuevos:
  - `kind`: `"recent"`, `"month"`, `"year"` o `"ytd"`. `panel_data.period_info` deja de deducir el tipo por la longitud
    del identificador y usa `kind`. Para `"recent"`, el periodo anterior es el intervalo de 30 días inmediatamente
    anterior (`start − 30 días`, `start`).
  - `ref_label`: el rótulo de la referencia. Para `recent`, «mismas fechas de <año − 1>»; para el resto, el mismo
    resultado que hoy da `_ref_label` / `refLabel` (sustituir el primer año por el anterior), calculado ahora en Python.
  - Etiqueta: «Últimos 30 días (hasta el <d> <mes>)», con el último día completo.
- **Referencia del año anterior**: la de siempre (`period_bounds` desplaza `start` y `end` un año con la misma regla del
  29 de febrero en Python y JavaScript), así que la paridad panel–cuaderno no necesita lógica nueva.
- **Cuaderno**: `delivery.js` usa `period.ref_label` si existe (si no, su `refLabel` de siempre: compatibilidad con
  HTML ya exportados). El cuaderno abre en el mismo periodo porque lee `payload.default`. Cambio intencionado, anotado
  en `notebooks/README.md`; la salida versionada de `dashboard.ipynb` queda desfasada hasta que la autora lo vuelva a
  ejecutar contra la base en uso.
- **Rationale**: 30 días UTC completos cumplen el principio VII (días completos, mismos filtros, ND con referencia 0 ya
  lo dan `aggregate._change` y `panel_data._kpi`). Un campo `kind` explícito evita el error de deducir el tipo por la
  longitud del identificador.
- **Alternatives considered**: `id = "last30"` y seguir con la longitud (frágil: «last30» mide 6 y caería en la rama del
  año); ventana móvil de 30 × 24 h hasta la hora de referencia (incumple «días UTC completos»); añadirlo solo al panel
  (descartado en la aclaración).
- **Formato**: `periods` vive en el payload que se calcula al cargar la instantánea, no en la instantánea. El formato de
  la instantánea y `snapshot-v2` no cambian.

## R3 · Mapa (M4)

- **Decision**: seguir con `go.Scatter` sobre el contorno local `world_outline.json` (sin peticiones externas) y fijar
  la proporción con `yaxis.scaleanchor = "x"`, `scaleratio = 1` y `constrain = "domain"` (equirrectangular, 1° = 1°).
  Rango inicial: longitud `[-180, 180]`; latitud `[min(−60, lat_min − 5), max(85, lat_max + 5)]` recortado a
  `[−90, 90]`. Zoom con la rueda y desplazamiento con arrastre (`dragmode = "pan"`, `scrollZoom = true`), y una barra
  de modo mínima con solo «restablecer vista» (`modeBarButtonsToRemove` con todo lo demás, `displaylogo = false`).
  Leyenda del tamaño: tres círculos de referencia (M 4, M 5, M 6+) como trazas de leyenda o como anotación HTML bajo
  el mapa, con «naranja = M ≥ 6». Altura `H_MAP` entre 250 y 280 px según la medida de M10.
- **Rationale**: `Scattergeo` con `natural earth` daría mejor proyección pero Plotly descarga el mapa base de
  `cdn.plot.ly` en el navegador: dependencia externa nueva y distinta del cuaderno. `scaleanchor` corrige el
  aplastamiento con el mismo contorno que ya usan panel y cuaderno.
- **Alternatives considered**: `Scattergeo` (CDN externo, más peso); mantener ejes libres con altura mayor (la proporción
  seguiría dependiendo del ancho de la columna).
- **Coste conocido**: con la proporción fija, el mapa no llena el ancho de su columna en pantallas anchas (queda centrado
  con márgenes). Se acepta: una forma correcta pesa más que llenar el hueco.

## R4 · Minigráfica de los KPI (M3, M8)

- **Decision**: `layout.sparkline` con `height = 46`, `margin t = 6, b = 4` y un margen superior CSS de 0,35 rem en el
  contenedor de la figura; la etiqueta («por día») pasa a una línea propia debajo, sin el `margin-top` negativo actual.
  Regla de pocos puntos: `layout.drawable(series)` devuelve verdadero si la serie tiene al menos `MIN_SPARK_POINTS = 5`
  valores no nulos y no NaN. Si no, se pinta un hueco vacío de la misma altura (`<div class="obs-spark-empty">`) para que
  las tarjetas de una fila queden alineadas. La regla vive en `streamlit_app/layout.py` y la usan las tres páginas.
- **Rationale**: el cruce viene de `margin: 0` y `margin-top: -0.4rem` de la etiqueta. Con 1 a 4 puntos (p. ej., un
  periodo con registro de consultas recién empezado) Plotly dibuja un pico suelto o nada.
- **Alternatives considered**: dibujar marcadores en series cortas (sigue sin leerse como tendencia).
- **Nota**: «Calidad del dato» usa hoy `_has_values` (descarta series todas a 0); se conserva y se combina con la regla.

## R5 · Filtros que no aplican (M12)

- **Decision**: los widgets se siguen dibujando siempre (Streamlit borra el estado de un widget con `key` que deja de
  dibujarse). En las páginas donde no aplican, magnitud y país van dentro de `st.container(key="obs-na-filters")`, que el
  CSS oculta (`display: none`), y se muestra una única nota: «Magnitud y país solo se aplican en «Fenómeno»; se conservan
  al volver.».
- **Rationale**: conserva los valores (requisito) sin dos controles grises con la misma frase.
- **Alternatives considered**: dejar de dibujar y guardar los valores a mano en claves sombra (más código y más casos);
  dejarlos desactivados con una sola nota (sigue ocupando espacio en el lateral).

## R6 · Cabecera plegada en móvil (M11)

- **Decision**: `layout.header` dibuja la declaración y el objetivo dos veces: el bloque de siempre (clase
  `obs-lines-wide`, oculto con CSS a ≤ 640 px) y un `st.expander("Qué muestra y cómo se calcula")` dentro de
  `st.container(key="obs-lines-narrow")`, oculto a > 640 px. Fuera del desplegable, y solo a ≤ 640 px, queda visible una línea corta (`obs-lines-short`) con el periodo, los filtros aplicados y «El periodo reciente puede estar incompleto.» para cumplir el principio VII (todo resultado indica periodo y filtros y avisa del periodo incompleto) sin desplegar nada. En móvil el título baja a 1,6 rem para que quepa en dos
  líneas (la letra del cuerpo no baja de 14 px).
- **Rationale**: el servidor no conoce el ancho de la pantalla; duplicar y ocultar con CSS es lo habitual en Streamlit.
- **Alternatives considered**: expander en todos los anchos (esconde la declaración en escritorio, contra el principio
  VII de mostrar periodo y filtros); JavaScript que mida el ancho (`components.html` en iframe, no puede tocar la página).

## R7 · Gráficas (M7, M9, M13, M14, M15)

- **M7**: barras de países con `H_BARS = 220` (de 190) y `bargap = 0.3`; la etiqueta de la referencia va dentro del
  extremo de la barra cuando cabe (`textposition = "auto"`) y fuera cuando no. Si a 220 px aún se pisan en 1366×768,
  se muestran 6 países en lugar de 8 (cambio solo del panel: `aggregate` sigue devolviendo los mismos países).
- **M9**: sin título de eje; la unidad va en el título de la gráfica («Consultas a USGS por día (consultas)»), leyenda
  con `traceorder = "normal"` y en orden Correctas → Fallidas; `margin-top` de 1 rem antes del bloque siguiente.
- **M13**: `xaxis.ticklabelstandoff` / `yaxis.ticklabelstandoff` de 6 px y rango x desde 0,3; si no basta, se oculta la
  marca 0 (`tickvals` desde el primer escalón).
- **M14**: en el histograma, `text` vacío para los 0; la línea de referencia en `layer = "below"` del contorno: se dibuja
  primero la línea y después las barras, con contorno blanco de 1 px.
- **M15**: `margin-bottom` de 1 rem en el párrafo `obs-decl` de «Tubería».
- **Rationale**: arreglos locales en cada figura, sin tocar los datos.

## R8 · Arranque en frío (M5)

- **Decision**: el `st.spinner` de `get_engine` pasa a «Preparando el panel: descargando y comprobando la instantánea de
  datos (puede tardar hasta un minuto la primera vez)…». Se comprueba en local arrancando el contenedor del panel con la
  caché vacía y capturando a los 2 s y al terminar. La pantalla «Zzzz / this app has gone to sleep» de Streamlit Community
  Cloud es del alojamiento y solo se documenta en `README.md` y en `notebooks/README.md` (nota para la entrega: abrir el
  enlace unos minutos antes).
- **Alternatives considered**: un pinger externo para mantenerla despierta (fuera de alcance, constitución 2.3.0: nada de
  servicios nuevos; además va contra el uso justo del alojamiento).

## R9 · Medidas de pantalla y prueba del botón (M10, M1)

- **Decision**: `docs/evidence/022/capture.mjs` (copia ampliada de la de la spec 021, que no se toca) con siete tamaños
  (1920×1080, 1920×950, 1536×730, 1366×768, 1024×768, 768×1024 y 390×844), modo `measure` (alto de `stMain` frente a
  `clientHeight`, desplazamiento horizontal, número de gráficas `.js-plotly-plot`, excepciones `stException` y errores de
  página) y modo `sidebar` (en 1920×950 y 390×844: plegar si se puede, desplazar 600 px, comprobar con
  `document.elementsFromPoint` que el botón no cae sobre texto, pulsarlo, recargar plegado y repetir; capturas en cada
  paso). Usa `playwright-core` y el Chrome instalado, como en la spec 021.
- **Rationale**: reutiliza lo que ya funcionó y deja la evidencia en `docs/evidence/022/`.

## R10 · Comprobación de noviembre de 2026 (FR-032, FR-033)

- **Decision**: `docs/evidence/022/november-coverage.md` con las órdenes exactas para la autora (perfil `notebook`,
  `MSYS_NO_PATHCONV=1`, como en `docs/evidence/019/author-steps.md`), contra la base en uso:
  - `python -m dashboard quality catalog-coverage-by-day --start 2026-11-01T00:00:00Z --end 2026-12-01T00:00:00Z`
    (esperado si la cobertura está completa: `(0 filas)`; cada fila es un día sin cubrir entero).
  - `python -m dashboard quality completeness` y `events-by-flag` como contexto.
  - Interpretación de la caída de −15,4 % y del pico de 113 el día 30 según el resultado.
  En local: recuento de eventos del catálogo por día de noviembre de 2026 en la instantánea más reciente de
  `data/snapshots/` (motor embebido, solo lectura), con la lista de días con 0 eventos.
- **Nota**: la orden exacta con el fichero de Compose de la base en uso la completa la autora (no se nombra aquí
  `compose.remote-db.yaml` como algo que un agente ejecute).

## R11 · Pruebas

- Unitarias (contenedor `tests`, `tests/unit/test_delivery_page.py`): periodo `last-30d` (fechas, etiqueta, `kind`,
  `ref_label`, primero en la lista, apertura), periodos existentes sin cambios, frontera a medianoche y 29 de febrero.
- Panel (`bash tests/dashboard/run_app_tests.sh`): `test_panel_data.py` (periodo anterior de 30 días, ND con referencia
  0 en KPI), `test_aggregate.py` (paridad Python–JavaScript con `last-30d`), `test_app.py` (apertura en `last-30d`, regla
  de 5 puntos, rótulos aclarados, nota única de filtros, valores conservados al cambiar de página).
- La suite completa la ejecuta la sesión principal una sola vez al final.
