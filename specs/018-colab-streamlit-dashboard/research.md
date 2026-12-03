# Research: Cuadro de mando publicable (Colab y panel interactivo) sobre una instantánea

**Feature**: `018-colab-streamlit-dashboard` · **Fecha**: 2026-12-02

Las decisiones de alcance (Colab para ejecutar, Streamlit como extra con filtros, la misma instantánea, clic para desglosar y control temporal, Metabase aparcado) se tomaron con la autora antes del plan. Este documento resuelve lo que quedaba abierto, **con experimentos reales** repetibles que están en [docs/evidence/018/plan-experiments/](../../docs/evidence/018/plan-experiments/README.md): datos reales de la base de la nube, tomados en una transacción de solo lectura (referencia `2026-12-02T21:11:00Z`), y un contenedor Linux limpio como entorno de Colab y de Streamlit Cloud.

---

## R1. Motor SQL sobre la instantánea

- **Decision**: **PostgreSQL real embebido**, con `pgserver==0.1.4` (PostgreSQL 16.2 en una rueda de 11 MB). El motor carga la instantánea y evalúa `db/queries/dashboard.sql` **sin cambiar el SQL**.
- **Medido**:
  - 19 de 19 consultas idénticas a las de la base (experimento B): arranque del servidor 3,9 s, carga 0,30 s, las 19 consultas 0,15 s, total 4,3 s.
  - Como usuario sin privilegios, con 32 MB de memoria compartida y 512 MiB de RAM: 19 de 19 y 5,5 s (B′).
- **Rationale**: es la única opción que mantiene **una sola definición** sin capa de traducción: el fichero usa `percentile_cont ... WITHIN GROUP`, `to_char`, `FILTER`, `generate_series` con `timestamptz`, `AT TIME ZONE`, `ANY (array)` y `current_setting`, todo nativo. Y sirve igual en Colab (corre como root) y en el panel.
- **Alternatives considered**:

| Alternativa | Resultado | Por qué no |
|-------------|-----------|------------|
| DuckDB 2.0.1 | 16 de 19 sin cambios; fallan 3 por `to_char`; una macro puede sustituir `now()` | Pide una capa de compatibilidad (`to_char`, `current_setting`, `make_interval =>`) que habría que mantener y probar con cada consulta nueva: dos dialectos, no una definición. Es el plan B si PostgreSQL embebido no funciona donde hay que desplegar |
| SQLite | no probado | No tiene `percentile_cont`, `generate_series` de fechas ni `FILTER` en ventanas |
| pandas reescribiendo las métricas | — | Rompe «una definición, varios front-ends» (FR-004 de la 017, FR-006) |
| PostgreSQL del sistema (`apt`) | — | Es el plan B de PostgreSQL embebido: mismo dialecto, mantenido, pero en Colab añade 1-2 minutos de `apt install` y en Streamlit Cloud exige `packages.txt` |

- **Riesgos conocidos** (se declaran, no se esconden):
  1. `pgserver` **no se publica desde 2024-06-08** y no tiene rueda para **Python 3.13** (sí 3.10, 3.11 y 3.12). Colab o Streamlit Cloud con Python 3.13 no podrían instalarlo.
  2. No se ha probado en Colab ni en Streamlit Cloud, solo en Docker (Linux): se prueba en un *spike* antes de construir el resto (tarea de arranque).
  3. La base de la nube es PostgreSQL 16.4 y el motor embebido es 16.2; el autocomprobador de R5 lo detecta si alguna salida cambiara.
- **Mitigación**: el arranque del servidor queda aislado en una sola función (`dashboard/engine.py`), de modo que el plan B (PostgreSQL del sistema) es un cambio local y no toca ni el SQL ni la presentación. Se implementa **solo si el spike falla**. Dependencia fijada a versión exacta y comprobación de la versión de Python al arrancar, con un mensaje claro.

## R2. Hora de referencia

- **Decision**: la instantánea lleva su hora de referencia (el `now()` de la transacción que la generó), y el motor **sustituye `now()`** con una función de un esquema `snap` colocado **delante de `pg_catalog`** en el `search_path` de cada conexión: `SET search_path = snap, pg_catalog`. El SQL no se toca.
- **Medido**: con `snap.now()` fijado a `2026-12-02T21:11:00.37Z`, las 19 consultas dan lo mismo que la base evaluada en ese instante (experimento B).
- **Rationale**: `now()` es una función normal (no una palabra reservada como `current_timestamp`) y se puede ocultar con el orden de búsqueda. Así el fichero de consultas sigue siendo el de la 017 y Metabase lo podrá usar tal cual.
- **Limitación y cómo se vigila**: solo se oculta `now()`. Si una consulta usara `current_timestamp`, `clock_timestamp()` o `statement_timestamp()`, daría la hora real y no la de referencia. La prueba de paridad lo detecta por comportamiento: se ejecuta con una hora de referencia **anterior** a la hora real, y cualquier otra fuente de tiempo cambiaría el resultado frente a lo guardado en `expected.json` (R5).
- **Alternatives considered**: reescribir el texto de las consultas (`now()` → literal): funciona pero es una transformación del SQL, que es justo lo que se quiere evitar; macros de DuckDB: dependen de R1.

## R3. Parametrización de los filtros con variables de sesión

- **Decision**: las consultas del fenómeno aceptan **parámetros opcionales** como variables de sesión `dash.*` leídas con `current_setting('dash.x', true)`. **Si no hay ninguno, dan exactamente los resultados de la 017.** El panel los fija con `set_config(nombre, valor, true)` dentro de una transacción (alcance local: no se filtra entre sesiones) y con parámetros enlazados, nunca con texto compuesto.
- **Medido** (experimento D): con el fichero parametrizado y sin parámetros, 19 de 19 idénticas; con 13 combinaciones de filtros (ventanas de 24 h, 7 y 30 días, magnitud mínima, país y «sin país», intervalo de magnitud, selección de una hora, final en otras fechas y combinaciones) frente a recuentos independientes en pandas, **0 discrepancias**.
- **Variables** (detalle en [contracts/dashboard-parameters.md](contracts/dashboard-parameters.md)): `window_hours` (24, 168, 720), `window_end`, `min_mag`, `country` (`__none__` = sin país), `sel_start`/`sel_end` (selección de una hora o un día) y `mag_lo`/`mag_hi` (intervalo de magnitud).
- **Filtrado cruzado**: cada reparto **no aplica el filtro de su propia dimensión**, para que tras un clic el gráfico siga mostrando todas las barras y se pueda cambiar de selección (esto corrige la spec, FR-018). El KPI de comparación con 2025 conserva su umbral fijo de M ≥ 4 y aplica los demás filtros.
- **Efecto en la 017**: el contrato de la 017 decía «consultas sin parámetros» (FR-002). Pasa a «sin parámetros **obligatorios**»: por omisión las consultas no cambian, y las pruebas de la 017 (`tests/db/test_dashboard_queries.py`) deben seguir en verde con los mismos datos. Se añaden tres consultas con nombre (de 19 a 22): `phenomenon-daily` (el recuento por día UTC de las ventanas de 7 y 30 días), `phenomenon-coverage` (R4) y `filter-countries` (los países que alimentan el selector: ningún SQL se escribe fuera del fichero único).
- **Rationale**: una sola definición con parámetros opcionales en vez de dos ficheros con las mismas métricas. Para una herramienta que no fije variables (Metabase, el cuaderno contra la base) el comportamiento es el de siempre.
- **Alternatives considered**: un segundo fichero con variantes parametrizadas del fenómeno (dos definiciones de la misma métrica que pueden divergir); parámetros posicionales `$1` (exigen que el cliente los pase y rompen `psql -f`).

## R4. Cobertura de datos y control temporal

- **Hallazgo** (experimento E, regla exacta sobre `extraction`): el feed mira 24 horas atrás, así que un suceso de la hora `t` solo se captura si hay una consulta correcta en `[t, t + 24 h]`. Con el equipo apagado hay huecos que no se recuperan. Desde el 2026-11-14 **solo 7 de 18 días tienen cobertura completa** de magnitudes menores de 4; los días 24, 25 y 26 de noviembre tienen **0 eventos de cualquier magnitud**, y el 30 de noviembre y el 1 de diciembre son parciales. Antes del 14 de noviembre no hay eventos de M < 4.
- **Decision**:
  - Una consulta nueva, **`phenomenon-coverage`**, devuelve por día UTC dos indicadores calculados con esa regla: `m4_covered` (eventos de M ≥ 4) y `all_covered` (todas las magnitudes). Antes del fin de la carga del catálogo, `m4_covered` es verdadero por construcción; después, depende del feed.
  - El control temporal **no se limita**: se permiten todas las posiciones y se **marca** la falta de cobertura (barras de los días sin cobertura rayadas y una nota «N de M días de la ventana sin cobertura completa»). La spec admite limitar o marcar (FR-025).
- **Rationale**: limitar dejaría el deslizador casi vacío con magnitud menor de 4 (7 días sueltos, ninguna ventana de 7 o 30 días), y quien lo mueva querría ver por qué. Marcar enseña el hueco sin presentarlo como una caída de actividad. La consulta es un dato como los demás, así que vive en el fichero único.
- **Consecuencia para la instantánea**: `extraction` necesita además `window_start` y `window_end` (para el fin de la carga del catálogo): 9 columnas, no 7 (data-model).
- **Consecuencia fuera de esta feature**: la cobertura de M ≥ 4 tampoco es completa tras el 2026-11-15, porque la recuperación de huecos del catálogo solo se ejecutó una vez. Es un hecho de los datos, no de esta spec; se anota en la memoria y no se corrige aquí.

## R5. Formato de la instantánea y autocomprobación

- **Decision**: **un solo archivo `.tar.gz`** con: 5 ficheros CSV (uno por tabla, solo las columnas de R6/data-model), `manifest.json` y `expected.json`. Aparte, un **manifiesto** público con la huella SHA-256 del archivo, para comprobarlo antes de abrirlo.
- **Medido**: los CSV pesan 4,0 MB en bruto y **0,84 MB comprimidos** (35.294 eventos). Muy por debajo del tope de 10 MB.
- **`expected.json`**: los resultados de las 22 consultas con parámetros por omisión, evaluadas **sobre la base completa** en la misma transacción que generó la instantánea. Al cargar, el motor ejecuta las 22 consultas a la hora de referencia y las compara con `expected.json`: si algo difiere, **se detiene** con un mensaje que dice cuál. Es la comprobación de paridad (FR-008) **en el propio entorno donde se despliega** (Colab o panel), no solo en las pruebas, y detecta una diferencia de versión del motor.
- **Alternatives considered**: Parquet (añade `pyarrow` al panel y al cuaderno sin necesidad); volcado SQL de `pg_dump` (acopla a la versión de PostgreSQL); fichero SQLite (obliga a otro motor); CSV sueltos (5 descargas y 5 huellas).

## R6. Generación y publicación de la instantánea

- **Decision**: la genera `python -m dashboard snapshot generate`, ejecutado **dentro del contenedor `jupyter`** (rol `observatory_reader`, que ya tiene esa credencial y no se añade ninguna), en **una transacción `REPEATABLE READ READ ONLY`**: la hora de referencia es su `now()`, las proyecciones y `expected.json` salen de la misma foto de la base. Escribe en `/tmp/snapshots/` del contenedor, que no monta `./data`, y se copia a `data/snapshots/` (ignorado por Git) con `docker cp`. Un segundo comando, `snapshot verify`, comprueba un archivo ya generado (huella, versión, columnas, ausencia de sintéticos).
- **Qué entra** (R5 y data-model): solo eventos reales (los dos criterios de sintético, como la API); `event_version` solo con `event_id`; `extraction` sin URL ni parámetros de la petición; `quarantine` solo filas reales y solo dos columnas; `dim_country` con el nombre en español. **Nunca** `payload`, `raw_text`, URL de peticiones, geometrías ni nada de configuración.
- **Publicación**: un **GitHub Release** del repositorio público con la etiqueta fija `snapshot-latest` y dos recursos con nombre fijo (`dashboard-snapshot.tar.gz` y `dashboard-snapshot.manifest.json`); se sustituyen con `gh release upload --clobber`. Además se conserva una copia con fecha (`dashboard-snapshot-AAAAMMDD.tar.gz`) para reproducir una evidencia. Es una acción **hacia el exterior** y la hace la autora, o yo con su confirmación expresa cada vez.
- **Rationale**: el historial de Git no crece con cada refresco (una instantánea por commit serían decenas de MB en el historial); los recursos de un release se descargan sin credenciales desde Colab y desde el panel; la constitución V se cumple (nada de datos descargables en Git, con el procedimiento para regenerarlos).
- **Límites de la integridad**: la huella protege de una descarga corrupta o a medias, no de que alguien con acceso de escritura al release sustituya los dos recursos. Es la misma confianza que en el propio repositorio.

## R7. Organización del código: un paquete compartido

- **Decision**: un paquete Python sin servicio de Compose, **`dashboard/`**, en la raíz del repositorio:
  - `engine.py`: arranque del motor (R1), carga, `now()` de referencia (R2), rol de solo lectura y autocomprobación (R5);
  - `queries.py`: lectura de `dashboard.sql` por nombre y ejecución con parámetros;
  - `params.py`: los filtros acotados, su traducción a variables de sesión y las transiciones del clic (funciones puras, probadas);
  - `snapshot.py`: generar, verificar, descargar y manifiesto;
  - `figures.py`: las funciones de plantilla visual de la 017 (`kpi`, `bullet`, `style`, formato español) compartidas por el cuaderno y el panel.
- **Quién lo usa**: el cuaderno (origen base y origen instantánea) importa `dashboard`; en Colab lo trae un `git clone --depth 1` de una **etiqueta fija** del repositorio; el panel lo importa desde su propia copia del repositorio; el contenedor `jupyter` lo monta en solo lectura (`./dashboard:/opt/observatory/dashboard:ro`, mismo patrón que `./db/queries`).
- **Rationale**: la plantilla visual, las reglas de diseño y el formato de las cifras no se duplican entre el cuaderno y el panel; el arranque del motor está en un solo sitio (el plan B de R1 es local).
- **Coste**: el cuaderno deja de contener el código de `kpi()` y `bullet()` en sus celdas y lo importa. Quien lea el cuaderno en Colab abre el paquete en el repositorio. Las celdas de cada vista (el código de las figuras) **sí** se quedan en el cuaderno, que es lo que se lee y se modifica.

## R8. Cuaderno en Colab

- **Decision**: el mismo `notebooks/02-dashboard.ipynb` con una **celda de origen** nueva. Si hay variables de la base (`DB_HOST`, `DB_READER_PASSWORD`...), usa la base como en la 017; si no, es el modo instantánea:
  1. comprueba la versión de Python (3.10-3.12) y para con un mensaje claro si no;
  2. `git clone --depth 1 --branch <etiqueta fija>` del repositorio e `pip install` de un fichero de dependencias **con versiones exactas** (`pgserver`, `psycopg[binary]`, `plotly`, y lo que haga falta);
  3. descarga el manifiesto y el archivo, comprueba la huella y la versión de esquema, arranca el motor y pasa la autocomprobación (R5);
  4. define `run(name)` igual que en modo base, de modo que **las celdas de las vistas no cambian** (FR-009).
- **Pantalla de cada vista**: la línea de declaración añade «instantánea del AAAA-MM-DD HH:MM UTC (hace N días)».
- **Colab** necesita una cuenta de Google para **ejecutar** (no para leer el cuaderno): es la cuenta de quien lo usa, no del proyecto.
- **Riesgos**: Python 3.13 en Colab (R1); que `display(HTML(...))` con plotly.js incrustado se vea en Colab (no se ha probado: lo comprueba la autora en una sesión nueva, S9); el tiempo de instalación (11 MB de rueda más las demás dependencias).
- **Alternatives considered**: un cuaderno aparte para Colab (dos cuadros de mando que divergen); pegar el motor en las celdas (ruido para quien lee); `pip install` desde Git del paquete (más frágil que clonar una etiqueta).

## R9. Panel interactivo (Streamlit)

- **Decision**: una aplicación en `streamlit_app/` con tres pestañas (fenómeno, tubería y fuente), las mismas métricas y el mismo diseño que el cuaderno (≤ 4 KPI y ≤ 3 gráficos por vista, barras y bullet graph), solo resultados, **sin ninguna celda de código ni consulta**. `streamlit==1.68.0`, Python 3.12 en el alojamiento.
- **Datos**: el panel descarga la instantánea del release y arranca el motor **una vez por proceso** (`st.cache_resource`), con una comprobación ligera del manifiesto cada 15 minutos: si hay una instantánea nueva, recarga. El arranque en frío cuesta unos 5 s.
- **Conexión y seguridad**: una conexión corta por interacción (barata en el socket local, sin pool), cada una en una transacción con `set_config(..., true)` y parámetros enlazados, ejecutada con un **rol de solo lectura** (`SET ROLE`) creado al arrancar. No hay entrada libre: solo listas cerradas y selecciones de barras.
- **Despliegue**: Streamlit Community Cloud desde el repositorio público. Es lo que obliga a la enmienda 2.3.0 (R12), y **nada se despliega antes de que esté aprobada** (SC-010).
- **Versiones** (`pip install --dry-run`): `streamlit==1.68.0`, `plotly==7.1.0`, `pandas==3.1.1`, `psycopg[binary]==3.2.3` y `pgserver==0.1.4` son compatibles entre sí; las tres intermedias son las que ya fija la 017.
- **Alternatives considered**: Dash o Panel (la spec 017 los dejó fuera y Streamlit es lo que pidió la autora); FastAPI propia (sería publicar una API nueva: justo lo que el principio I no permite).

## R10. Clic para desglosar

- **Decision**: `st.plotly_chart(fig, on_select="rerun", selection_mode="points")` (Streamlit 1.68.0 lo admite, comprobado con la firma de la función). Cada barra lleva en `customdata` lo que identifica su selección (`country_id` o `__none__`, el inicio de la ventana, el `bin_from`), y una **función pura** (`params.apply_click`) traduce el clic a un cambio de filtros: es lo que se prueba con datos conocidos.
- **Reglas** (US5): un clic en la misma barra quita el filtro; los filtros se acumulan por intersección y se quitan uno a uno o todos; «Otros países» no se puede seleccionar; la barra seleccionada se resalta y las demás se atenúan.
- **Lo que no se puede automatizar**: `AppTest` simula widgets (listas, deslizadores, botones) pero **no** la selección por clic dentro de una figura. El clic se prueba en dos partes: la función pura, con pruebas automáticas, y la integración con el navegador, que comprueba la autora (S12).
- **Plan B**: si el clic fallara en el despliegue, se sustituye por listas cerradas equivalentes (selector de país, de hora/día y de intervalo) sin cambiar ningún requisito de la spec.

## R11. Control temporal y reproducción

- **Decision**: un `st.select_slider` sobre los **finales de ventana** posibles: la hora de referencia y cada medianoche UTC dentro del rango de la instantánea (desde el 2025-01-01 más la longitud de la ventana). Recalcula la vista del fenómeno con `window_end` (R3). La falta de cobertura se marca (R4).
- **Reproducción automática**: `@st.fragment(run_every=...)` (existe en Streamlit 1.68.0) avanza una posición por paso. Se ofrece **solo si** cada paso tarda menos de 1 s (SC-012), medido en el despliegue; si no, se quita y se documenta.
- **Rendimiento esperado**: una interacción son 8 variables de sesión y unas 7 consultas; las 19 consultas completas tardaron 0,15 s en total (B), así que el coste de la base es de decenas de ms y el del repintado de las figuras domina. Se mide en S13.

## R12. Enmienda de la constitución a 2.3.0 (borrador)

La spec exige declarar la enmienda, sin diluir la constitución. **Ningún despliegue público antes de que la responsable la apruebe.** El borrador, que se aplica a `.specify/memory/constitution.md` en una tarea propia:

- **Stack y límites, componentes permitidos**: añadir «un panel interactivo de solo lectura (Streamlit) sobre una instantánea pública de datos, y Google Colab como superficie de ejecución de cuadernos de solo lectura».
- **Stack y límites, excepción**: junto a la excepción de la máquina virtual de la base, una **segunda excepción acotada** al límite de servicios cloud permanentes: un servicio gestionado gratuito que aloje **únicamente** ese panel, **sin credenciales**, **sin conexión a ninguna base, broker ni API**, **sin más datos que la instantánea pública** y sin entrada libre.
- **Intacto**: el principio I (solo la API sale por el túnel público; la base, el broker y el Jupyter propio no se publican nunca) y el principio VI (la instantánea no contiene sintéticos ni reproducción).
- **Versión**: 2.3.0 (MINOR: componente y excepción nuevos). Se actualiza también `CLAUDE.md` (alcance de Netlify y ngrok: «el backend es local; solo una aplicación de solo lectura sobre una instantánea pública puede alojarse fuera»).

## R13. Pruebas

- **Instantánea** (`tests/dashboard/test_snapshot.py`): con datos conocidos (incluidos sintéticos por las dos marcas, filas de reproducción y columnas que no deben salir), el archivo generado tiene exactamente las columnas esperadas, ningún sintético, ninguna columna prohibida, la huella correcta y el tamaño bajo el tope; `verify` rechaza un archivo alterado, de otra versión de esquema o con una columna de más.
- **Paridad** (`tests/db/test_dashboard_snapshot_parity.py`, en la base de pruebas): las 22 consultas dan lo mismo sobre la base y sobre la instantánea cargada **con una hora de referencia anterior a la hora real**, y `expected.json` coincide. Incluye `NULL` y `ND`.
- **Filtros** (`tests/dashboard/test_filters.py`): con datos conocidos, cada combinación de filtros, clics y posiciones coincide con un recuento independiente; cada reparto suma el total filtrado por los demás; la comparación usa M ≥ 4 y da ND/«no disponible» donde toca; la cobertura marca los días con hueco.
- **Motor** (`tests/dashboard/test_engine.py`): arranca el motor real, como root y como usuario sin privilegios, y pasa la autocomprobación.
- **Panel** (`tests/dashboard/test_app.py`): `AppTest` arranca la aplicación sobre una instantánea de prueba, cambia cada lista y el deslizador y comprueba que las cifras coinciden con los recuentos, y que **ninguna pantalla** contiene código, `SELECT` ni rutas. El clic: función pura (arriba).
- **Cuaderno** (`tests/notebook/check_dashboard.py`, ampliado): ejecuta el cuaderno en **modo instantánea** dentro de un contenedor Linux limpio y comprueba lo mismo que en la 017 más que no hay credenciales ni direcciones.
- **La 017 no se rompe**: `tests/db/test_dashboard_queries.py` sigue en verde con los resultados por omisión (la lista de nombres pasa de 19 a 22 y se añaden pruebas de parámetros).

## R14. Seguridad

- **Qué se publica**: la instantánea (datos públicos de USGS y nombres de países de Natural Earth, ambos de dominio público), el cuaderno y el panel. **Nada** de la base, de su túnel, del Jupyter propio ni de credenciales.
- **Colab**: ejecuta código arbitrario **en la sesión de quien lo abre**, no en el equipo de la autora. No hay credenciales que robar porque no existe ninguna.
- **Panel**: sin entrada libre; listas cerradas y selecciones de barras; parámetros enlazados; rol de solo lectura en el motor embebido (defensa en profundidad, porque el panel solo ejecuta consultas fijas). El motor escucha solo en un socket local del proceso.
- **Cadena de suministro**: todas las dependencias con versión exacta; en Colab, el código viene de una etiqueta fija del repositorio.
- **Revisión previa a publicar**: la misma de la 017 (T027): cero contraseñas, tokens, direcciones y nombres de cuenta en lo versionado, en la instantánea y en lo que se publique; `.gitignore` cubre `data/snapshots/` en el mismo cambio.
