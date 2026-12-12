# Research: Cuaderno de entrega (spec 020)

Decisiones que el plan necesita antes del diseño. Cada una con lo elegido, el porqué y lo descartado.

## R1 · Filtros que funcionan en el HTML exportado (criterio 6)

**Problema.** La rúbrica pide filtros (periodo, rango de magnitud, país o mar) que actualicen **todo** el cuadro de mando, y la
entrega es el cuaderno ejecutado más el cuadro de mando «en el cuaderno o exportado a HTML». Un HTML exportado no tiene núcleo de
Python: lo que dependa del núcleo deja de funcionar al abrirlo.

| Opción | Filtros en el HTML exportado | Filtros en Colab | Coste y riesgos | ¿Cuenta para la rúbrica? |
|---|---|---|---|---|
| **A. Componente HTML autónomo en el cuaderno** (plotly.js incrustado + datos del periodo como JSON + JS pequeño que filtra y agrega) | **Sí**, sin servidor ni red | Sí | Agregación duplicada en JS (se mitiga con prueba de equivalencia, R7). ~8 MB de HTML. En Jupyter, un `.ipynb` ejecutado abierto de nuevo no ejecuta JS hasta «Confiar en el cuaderno» | **Sí**: está en el cuaderno y en el HTML |
| B. `ipywidgets` | **No** (necesita núcleo) | Sí | Ninguna biblioteca nueva, pero falla el requisito principal | Parcial: el HTML se queda estático |
| C. `updatemenus` de Plotly (botones dentro de cada figura) | Sí | Sí | Cada botón cambia **una** figura; para que cambie todo habría que precalcular todas las combinaciones (≈ 25 periodos × 45 rangos × 150 países ≈ 170 000 estados): inviable. Con pocos estados no es un filtro útil | Se quedaría en «Bueno» (el filtro no actualiza todo) |
| D. Panel de Streamlit (spec C) | No aplica (no es HTML exportado) | No aplica | Ya existe y la spec C lo rehace | **Dudoso**: la rúbrica califica el cuaderno y su cuadro de mando; el panel es otra superficie y no se da por hecho que cuente |
| E. Voilà / Panel / Dash | No sin servidor | No | Biblioteca y servidor nuevos (principio de stack: solo si el enunciado lo exige) | Igual que D |

**Decisión: A**, con dos salidas del mismo componente: dentro del cuaderno (celda de la fase 3) y como fichero autónomo
`data/exports/03-entrega-cuadro-<AAAAMMDD-HHMM>.html` a pantalla completa. Streamlit (spec C) queda como complemento, no como
pieza calificada.

**Por qué.** Es la única opción que cumple a la vez «filtros que actualizan todo» y «funciona en el HTML exportado», sin
bibliotecas nuevas (plotly.js ya viene dentro del paquete `plotly` fijado) y sin servidor. El volumen cabe de sobra: unos 45 000
eventos de M ≥ 4 desde 2024 en columnas compactas son unos 3 MB de JSON, y filtrar y agregar 45 000 filas en JS tarda milisegundos.

**Mitigaciones.**
- La lógica de agregación en JS es un módulo puro (`delivery_aggregate.js`, sin DOM) y la prueba R7 compara sus resultados con
  los de pandas en el periodo por defecto y en al menos 5 combinaciones (FR-031, SC-005).
- Las cifras de pandas se contrastan además con una consulta SQL de resumen del periodo por defecto (R4), así que SQL, pandas y JS
  dan lo mismo.
- Aviso de confianza: la guía y el README dicen que, si se abre el `.ipynb` ejecutado en Jupyter, hay que pulsar «Confiar en el
  cuaderno» o abrir el HTML; las tablas agregadas de la fase 2 se ven siempre, sin JS.

## R2 · Mapa sin servicios externos

`scattergeo` de plotly.js descarga el mapa base (topojson) de `cdn.plot.ly` al dibujarse: el HTML exportado dependería de la red y
el paquete de Python no trae ese fichero. **Decisión**: mapa de puntos en ejes cartesianos (longitud, latitud; proyección
equirrectangular, relación de aspecto fija) con `scattergl`, más una traza de contorno de países generada **una vez** a partir de la
copia versionada de Natural Earth (`frontend/public/datos/paises.geojson`, 177 países, ~10 600 vértices) por un script pequeño
(`dashboard/build_world_outline.py`, solo biblioteca estándar, coordenadas redondeadas a 2 decimales). El resultado,
`dashboard/assets/world_outline.json` (~150 KB), se versiona: es un derivado de un fichero ya versionado y de dominio público.

**Alternativas**: `scattergeo` con topojson por CDN (falla sin red); incrustar el topojson de Plotly mediante un gancho interno no
documentado (`window.PlotlyGeoAssets`, frágil entre versiones); `scattermap` con teselas (necesita red). `scattergl` además dibuja
15 000 puntos (vista anual) con fluidez.

## R3 · Conexión con SQLAlchemy en los dos modos (criterio 1)

- **Base**: `sqlalchemy.create_engine(URL.create("postgresql+psycopg", username="observatory_reader", password=…, host=…,
  port=…, database=…), connect_args={"connect_timeout": 10, "options": "-c default_transaction_read_only=on"})`, con los valores
  tomados de `DB_HOST`, `DB_PORT`, `POSTGRES_DB` y `DB_READER_PASSWORD`. El URL nunca se imprime (`engine.url` se muestra con la
  contraseña oculta, pero tampoco se muestra; el cuaderno solo dice «modo local» o «modo remoto por el túnel»).
- **Instantánea**: `create_engine("postgresql+psycopg://", creator=ENGINE.connect)`: el motor embebido de la 018 ya entrega
  conexiones con el rol de solo lectura, el reloj de referencia y el modo solo lectura. Así **el mismo código de extracción**
  (`pd.read_sql(text(sql), engine)`) sirve en los dos modos.
- **Cierre**: `engine.dispose()` al final de la extracción y, en modo instantánea, también `ENGINE.close()`.
- **Comprobación de solo lectura** (heredada de 01): una conexión **sin** la opción de solo lectura ejecuta
  `DELETE FROM core.event_current WHERE false` y espera `InsufficientPrivilege` (si se usara la conexión de solo lectura, el error
  sería otro y no probaría el privilegio).
- **Versión**: `SQLAlchemy==2.1.10` (última estable, comprobada con `pip index versions`), fijada en `jupyter/requirements.in`/`.txt`
  y en `dashboard/requirements-colab.txt`. Resuelve un requisito literal de la rúbrica (stack: «una biblioteca nueva solo si resuelve
  un requisito del enunciado»).

## R4 · Dónde viven las consultas («mismas consultas SQL que el panel»)

**Hallazgo**: si las consultas nuevas fueran a `db/queries/dashboard.sql`, el generador de la instantánea guardaría sus resultados en
`expected.json` (≈ 55 000 filas del conjunto de eventos: rompe el tope de 10 MB) y la autocomprobación del motor fallaría con la
consulta que lee el JSON (la instantánea no lo lleva).

**Decisión**: fichero nuevo **`db/queries/delivery.sql`**, con el mismo formato de nombres (`-- name:`), denominador y comentario, y
que la spec C usará para el panel (así cuaderno y panel comparten la definición). Consultas:

| Nombre | Modos | Para qué |
|---|---|---|
| `delivery-events-json` | base | Extracción principal: columnas necesarias, LEFT JOIN con `core.dim_country`, coordenadas **extraídas del JSON** (`payload -> 'geometry' -> 'coordinates'`) de la versión actual (`core.event_version` por `(event_id, updated_at)`) |
| `delivery-events` | base e instantánea | La misma extracción con las coordenadas de las columnas (la instantánea no lleva el JSON) |
| `delivery-coordinates-check` | base | Cuántos eventos tienen coordenadas del JSON distintas de las columnas (se espera 0) |
| `delivery-count` | ambos | Recuento SQL de eventos reales desde 2024 (debe igualar las filas extraídas) |
| `delivery-versions` | ambos | Distribución del número de versiones por evento |
| `delivery-default-summary` | ambos | KPI del periodo por defecto y del mismo periodo del año anterior calculados en SQL (contraste con pandas y JS) |

`dashboard.sql` no cambia salvo su comentario de cabecera. Las vistas de 24 h / 7 d / 30 d de la 017–018 no sirven para meses y años
con año anterior; la spec C decidirá si el panel pasa a `delivery.sql`.

## R5 · Periodos, alineación y ámbito

- **Ámbito del cuadro de mando: M ≥ 4.** 2024 solo está completo para M ≥ 4 (catálogo); el feed en vivo añade magnitudes menores
  solo los días con el equipo encendido. Comparar con el año anterior exige el mismo filtro (principio VII). La extracción trae todos
  los eventos reales desde el 1 de enero de 2024 (también los de M < 4 y sin magnitud) para que el perfil de calidad los vea; la fase 2
  los cuenta y los deja fuera del cuadro de mando de forma explícita (no se borran).
- **Periodos elegibles** (aclaración Q1): cada mes natural completo desde enero de 2025 hasta el último completo, «2025» completo y
  «2026 hasta la fecha» (1 de enero al último día UTC completo). Por defecto, el último mes completo (hoy, noviembre de 2026).
- **Referencia**: el mismo intervalo del calendario un año antes (febrero de 2025 frente a febrero de 2024, que tiene 29 días; el año
  2025 frente a 2024 bisiesto). Se indica en la línea de declaración cuando los días difieren.
- **Serie diaria**: recuento por día UTC = suma de sus 24 ventanas horarias (fin excluido); los días sin eventos valen 0. El año
  anterior se alinea por posición dentro del periodo (día 1 con día 1).
- **Rango de magnitud**: dos desplegables «desde / hasta» de 4,0 a 9,0 en pasos de 0,5; `desde ≤ M < hasta`, salvo `hasta = 9,0`,
  que incluye 9,0 y mayores.
- **País o mar**: «Todos», «En el mar (sin país)» y los países con al menos un evento en el conjunto, por nombre.
- **Variación**: relativa (%) para terremotos; absoluta para M ≥ 6 y magnitud máxima; puntos porcentuales para el % en el mar; ND si la
  referencia es 0 o no existe.

## R6 · Diseño (mockup de Fenómeno) en el cuaderno y a pantalla completa

- Rejilla CSS: lateral de filtros fijo a la izquierda (≈ 300 px); a la derecha título y declaración, fila de 4 KPI, fila central
  (mapa ≈ 60 %, línea diaria ≈ 40 %) y fila de detalle (países, histograma, profundidad). Lectura en Z.
- Paleta de 4 colores con significado: azul oscuro = periodo elegido; gris = año anterior; naranja = M ≥ 6; tinta gris oscuro para
  textos. Sin fondos de gráfico, sin rejillas salvo una guía tenue en la línea, sin bordes. Etiquetas directas sobre barras.
- Letra base 16 px en el fichero autónomo (KPI 44 px). En la celda del cuaderno, que es más estrecha, la misma rejilla se adapta con
  `clamp()` y pasa a dos columnas por debajo de 1100 px.
- 5 visualizaciones (mapa, línea, países, histograma, profundidad) más las minigráficas de los KPI, que forman parte de cada KPI.
- Clases CSS con prefijo `dlv-` para no chocar con los estilos de Jupyter o Colab.
- Comprobación de «una pantalla»: captura sin desplazamiento a 1920×1080 del fichero autónomo con Chromium sin interfaz (imagen
  `mcr.microsoft.com/playwright/python`, fuera del repositorio; R7).

## R7 · Pruebas y evidencias

- **Unidad** (contenedor `tests`): `dashboard/delivery.py` (empaquetado de datos, lista de periodos, HTML sin recursos externos) y el
  script del contorno.
- **SQL** (`tests/db`, base de pruebas): columnas exactas de `delivery-events`, LEFT JOIN conserva los eventos sin país, sintéticos
  excluidos, coordenadas del JSON iguales a las columnas, `delivery-default-summary` coherente.
- **Cuaderno**: `tests/notebook/check_delivery.py` sustituye a `check_dashboard.py`. Ejecuta `03-entrega.ipynb` en memoria, exporta
  el HTML y comprueba: sin errores; fases presentes; el cuaderno versionado sin salidas; sin secretos ni IP (también el nombre de
  cuenta pasado en `CHECK_FORBIDDEN_WORDS`); sin `<script src="http…">`; entre 5 y 7 visualizaciones, sin `pie` ni 3D, barras desde
  cero; filas extraídas = recuento SQL; pandas = SQL en el periodo por defecto. Añade al final, solo en memoria, una celda que vuelca
  los agregados de pandas de 6 combinaciones de filtros y los datos incrustados; si hay `node`, ejecuta `delivery_aggregate.js` con
  esas combinaciones y exige igualdad (SC-005).
- **Modo instantánea**: `tests/notebook/run_snapshot_mode.sh` pasa a `03-entrega.ipynb` y a `check_delivery.py`, y su imagen añade
  `nodejs` de Debian y `SQLAlchemy`; sin red ni variables de la base.
- **Modo local**: el comprobador en el contenedor `jupyter` con el stack en modo local (requiere permiso de la autora para cambiar
  de modo y volver a remoto).
- **Base en uso (Azure)**: la autora sigue la guía local y lanza `deploy/export-delivery.sh`, que ejecuta, comprueba y deja la copia
  en `data/exports/`.

## R8 · Etiqueta de Colab y enlaces

- Etiqueta nueva **`dashboard-colab-3`** sobre el commit final de la rama (o de `main` tras el merge, lo que la autora prefiera); la
  constante `REPO_REF` del cuaderno vale `dashboard-colab-3`. Enlace:
  `https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-3/notebooks/03-entrega.ipynb`.
- `dashboard-colab-2` y `snapshot-latest` no se tocan (el Colab antiguo sigue funcionando sobre su etiqueta).
- Crear y subir la etiqueta **requiere permiso explícito** de la autora (FR-036).

## R9 · Exportación de la copia de entrega

`deploy/export-delivery.sh [--remote]` (Bash, Git Bash y Linux): ejecuta dentro del contenedor `jupyter` un script de Python que
ejecuta el cuaderno en memoria, genera el `.ipynb` con salidas, el HTML de nbconvert (sin MathJax ni require.js externos) y el
cuadro de mando autónomo, pasa las mismas comprobaciones de secretos del comprobador y, **solo si pasan**, los escribe en
`data/exports/` con fecha en el nombre. El contenedor no tiene montado `data/`: el script devuelve los ficheros por la salida
estándar como un `tar` que el lado del equipo extrae. Nunca imprime variables de entorno.
