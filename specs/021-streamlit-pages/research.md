# Research: Panel de Streamlit en tres páginas

Decisiones de la fase 0. Cada una: decisión, razón y alternativas descartadas.

## R1. Páginas y filtros compartidos

**Decisión**: `st.navigation` con tres `st.Page` construidas a partir de funciones (`phenomenon.render`, `quality.render`,
`pipeline.render`), navegación en el lateral (`position="sidebar"`) y, debajo, los filtros dibujados por `app.py` antes de
`page.run()`. El estado vive en `st.session_state` con claves fijas (`period`, `mag_range`, `area`); cada página declara qué
filtros le aplican y el lateral pinta una nota «No aplica en esta página» junto a los demás (FR-008, FR-020a, FR-031).

**Razón**: una sola carga de la instantánea por proceso y unos filtros que sobreviven al cambio de página sin ficheros en
`pages/`. Las funciones son importables y se pueden probar con `AppTest`.

**Alternativas**: carpeta `pages/` clásica (cada página recarga y los widgets del lateral se duplican); pestañas `st.tabs`
(no hay páginas ni URL por página, y todas se calculan a la vez).

## R2. Las mismas cifras que el cuaderno

**Decisión**: `dashboard/aggregate.py`, traducción literal de `dashboard/assets/delivery_aggregate.js` (periodos, año
anterior con 29-feb → 28-feb, selección, serie diaria por ventanas, resumen, variaciones, ND, bandas y tramos de 0,5) que
recibe el **mismo payload** que produce `delivery.pack()` y devuelve la **misma estructura** que `aggregate()` en JS. Prueba
`tests/dashboard/test_aggregate.py`: para el periodo por defecto y ≥ 6 combinaciones (un año, un mes con año bisiesto, rango de
magnitud 6–9, un país, «En el mar», combinación sin eventos) ejecuta `node tests/notebook/aggregate_cli.js` y compara campo a
campo con la salida de Python (tolerancia 1e-9 en decimales), sobre la instantánea sintética y, si existe, sobre la real de
`data/snapshots/` (montada en solo lectura).

**Razón**: el comprobador de la 020 (punto 8) ya demuestra que el pandas del cuaderno da lo mismo que el JS; si Python = JS,
el panel da lo mismo que el cuaderno sin tocar el cuaderno entregado (que está ejecutado contra Azure y versionado; tocarlo
obligaría a la autora a reejecutarlo).

**Alternativas**:
- Incrustar el componente HTML del cuaderno en el panel (`st.components.v1.html`): sus filtros viven dentro del iframe (no en
  el lateral ni compartidos entre páginas), cada cambio reenviaría ~5 MB (plotly.js + datos) y la altura del iframe no se
  adapta. Descartada.
- Llamar a Node desde el panel: Streamlit Community Cloud no lo trae. Descartada.
- Sacar el código de agregación del cuaderno a un módulo y que el cuaderno lo importe: es lo más limpio, pero cambia el
  cuaderno entregado. Se propone como mejora futura, fuera de esta spec.

## R3. Carga de eventos

**Decisión**: `panel_data.load_events(engine)` ejecuta `delivery-events` (de `delivery.sql`) con la conexión del motor
embebido y `dashboard.queries.run`, construye el DataFrame con las columnas que espera `delivery.pack()` (incluida
`in_scope = magnitude >= 4`), y `pack()` da el payload. Se cachea con `st.cache_data` por huella de la instantánea.

**Razón**: misma consulta y mismas reglas de ámbito que el cuaderno en modo instantánea; sin SQLAlchemy en el panel.

**Alternativas**: leer los CSV de la instantánea directamente (dos caminos de datos; rompe «una definición»).

## R4. Consultas de «Calidad» y «Tubería»

**Decisión**: fichero nuevo `db/queries/panel.sql` con consultas con nombre **sin parámetros**, a granularidad de día UTC
(o de todo el histórico para el perfil), que el panel suma por periodo en `panel_data`. Mismas reglas que `delivery.sql`
(evento real, desde 2024-01-01, tablas calificadas con `core`). Lista y columnas en [contracts/panel-queries.md](contracts/panel-queries.md).

**Razón**: `dashboard.sql` no se puede tocar: la instantánea publicada guarda `queries_file_sha256` y el resultado de cada
consulta en `expected.json`, y la autocomprobación del panel fallaría con la instantánea ya publicada. `delivery.sql` es el
contrato del cuaderno entregado. Las consultas diarias evitan parámetros y variables de sesión, y el reparto por periodo es
una suma en pandas que se prueba frente a recuentos independientes.

**Alternativas**: variables de sesión `dash.*` como en la 018 (más SQL y más acoplamiento); consultas por periodo generadas
con texto (entrada a SQL construida; innecesaria).

## R5. Referencias de los KPI de «Calidad»

**Decisión**: las métricas del catálogo (profundidad de 10 km con M ≥ 4, tipos de magnitud) se comparan con el **mismo
periodo del año anterior**; las del feed en vivo (eventos revisados, profundidades negativas del feed) y la cuarentena, con el
**periodo anterior de la misma duración** (el mes anterior, o el año anterior completo si el periodo es un año), porque el
feed y la cuarentena empiezan el 2026-11-14/15. El texto del KPI dice cuál es la referencia; ND si la referencia es 0 o no hay
datos. Las minigráficas son diarias (semanales en la vista anual) con la referencia en gris.

**Razón**: es lo que hace el mockup («semana anterior» para el feed) adaptado a los periodos de mes o año del cuaderno, y
cumple el principio VII (mismos filtros, ND con referencia 0).

**Alternativas**: comparar todo con el año anterior (el feed saldría siempre ND); sin referencia (KPI sin contexto).

## R6. Contenido de «Tubería»

**Decisión** (aclaración del 2026-12-12): diagrama de seis cajas en HTML/CSS (USGS → Kafka → consumidor → PostgreSQL →
instantánea → panel) con, bajo cada caja, su cifra del periodo cuando la hay (consultas a USGS; eventos ingeridos por primera vez en el periodo;
versiones: total de la instantánea, porque no llevan fecha propia; cuarentena; hora de referencia y de generación de la instantánea) y «no disponible
sin conexión a la base» en Kafka y el consumidor. Cuatro KPI (consultas, % correctas, duración media, consultas con
reintento) y una visualización: consultas por día, correctas y fallidas (barras desde cero, azul y naranja). Se excluyen las
consultas de selección para la reproducción. Antes del 2026-11-15 no hay registro de consultas: la página lo dice en vez de
mostrar ceros.

**Razón**: todo sale de la instantánea v2 sin cambiar su formato; responde «¿de dónde salen y de cuándo son los datos?».

**Alternativas**: ampliar la instantánea con mensajes y lag (descartado en clarify); solo texto (sin cifras ni contexto).

## R7. Una pantalla a 1920×1080 y responsivo

**Decisión**: `streamlit_app/style.css` inyectado una vez: márgenes compactos del bloque principal, cabecera de Streamlit
oculta, tamaños de letra fijos (título 2,4 rem, cifras de KPI 3 rem, texto ≥ 1 rem), alturas de gráficos fijadas en Python
para que KPI + centro + detalle sumen ≤ 1080 px menos márgenes; media queries: ≤ 1280 px las filas de columnas pasan a 2
columnas (`flex-wrap`), ≤ 640 px Streamlit apila en una (comportamiento propio) y el lateral se pliega. La comprobación es
medida: `playwright-core` abre cada página a 1920×1080, 1024×768 y 390×844 y guarda captura, `scrollHeight`, `innerHeight` y
`scrollWidth`.

**Razón**: Streamlit no da una rejilla responsiva intermedia; el CSS sobre `data-testid` estables es la vía habitual y se
verifica con capturas reales.

**Alternativas**: componente HTML propio por página (pierde los widgets de Streamlit); aceptar el apilado solo en móvil (la
tableta quedaría con columnas estrechas y textos cortados).

## R8. Paleta

**Decisión**: la del cuaderno (`dashboard/assets/delivery.css`): `#1f4e79` periodo actual, `#aeb4bc` referencia, `#d97a1c`
M ≥ 6 y hallazgos o fallos, `#3a3f47` texto y `#6b7280` texto secundario (neutros). Cuatro colores con significado, los
mismos en las tres páginas.

**Razón**: coherencia con el cuaderno y con los mockups; FR-018 y SC-007.

## R9. Mapa

**Decisión**: `plotly` `Scattergl` sobre el contorno de `dashboard/assets/world_outline.json` (el mismo del cuaderno), ejes
ocultos y proporción fija; tooltip con lugar, fecha y hora UTC, magnitud y profundidad (ND si falta). Puntos naranjas para
M ≥ 6, azules para el resto.

**Razón**: sin teselas ni servicios externos (FR-015) y el mismo aspecto que el cuaderno.

## R10. Pruebas en el contenedor del panel

**Decisión**: `run_app_tests.sh` añade `nodejs` (Debian) a su imagen y monta `data/snapshots/` en solo lectura cuando existe;
la instantánea sintética de `support.py` pasa a v2 (lat, lon, place, versiones repetidas, consultas con fallos, cuarentena)
para cubrir las tres páginas. `test_app.py` se reescribe con `AppTest` (páginas, filtros, ND, sin eventos, filtros que no
aplican, aviso de antigüedad). La paridad y los recuentos van en ficheros propios.

**Razón**: sin red y con los mismos pines que el alojamiento (spec 018).

## R11. Capturas

**Decisión**: el panel se sirve con un contenedor de un solo uso de la imagen del panel (`docker run --rm -p 8501:8501`,
repo en solo lectura, `DASHBOARD_SNAPSHOT_BASE_URL=file:///repo/data/snapshots/<carpeta>/`), y un script
`docs/evidence/021/capture.mjs` (versionado, sin secretos) con `playwright-core` instalado en el scratchpad y
`executablePath` del Chrome del equipo hace las capturas y las medidas. Nunca la imagen Docker de Playwright (llenó el disco
en la 020).

## R12. Retirada del diseño de la 018 y despliegue

**Decisión**: se borran `streamlit_app/views.py` y las funciones de ventanas, clics y reproducción de `app.py`, y las pruebas
que solo cubrían eso; `dashboard/figures.py` se borra si nadie más lo importa (se comprueba con `grep`). Se mantienen
`dashboard.sql`, `params.py`, `engine.py`, `snapshot.py` y sus pruebas. Streamlit Community Cloud: fichero principal
`streamlit_app/app.py`, Python 3.12, sin secretos; la guía va en `docs/evidence/021/author-steps.md` (ignorada).
