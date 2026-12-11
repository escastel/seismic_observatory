# Cuadernos de análisis

Esta carpeta contiene los cuadernos de Jupyter del proyecto. El cuaderno de ejemplo,
`01-current-state.ipynb`, muestra el estado actual de los datos de sismos: el total de eventos,
la tabla por país, un gráfico de magnitudes y una comprobación de que la conexión no puede escribir.

Los cuadernos se ejecutan en el contenedor `jupyter`, que tiene su propio perfil `notebook`. Por eso
`docker compose up` no lo arranca: solo se levanta cuando se pide explícitamente.

## Antes de arrancarlo: el token

El acceso se protege con el valor de `JUPYTER_TOKEN`, que defines tú en tu `.env` local. Copia
`.env.example` a `.env` si aún no lo tienes y sustituye `CHANGE_ME_LOCALLY` por un valor propio y largo.
El token no está en el cuaderno ni en la imagen, y no debe subirse a Git.

Si cambias el token, vuelve a ejecutar la orden de arranque para que el contenedor lea el nuevo valor.

## Cómo arrancarlo

Modo local (la base del propio equipo, predeterminado):

```bash
docker compose --profile notebook up --build -d jupyter
```

Modo remoto (la base de la máquina remota, a través del túnel SSH):

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter
```

En modo remoto el servicio espera a que el túnel `db-tunnel` esté sano antes de conectarse.

Después, abre en el navegador la dirección siguiente, sustituyendo `<JUPYTER_TOKEN>` por tu token:

```
http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>
```

Para parar el cuaderno sin tocar el resto del stack:

```bash
docker compose --profile notebook stop jupyter
```

## Qué puede y qué no puede hacer

- La conexión usa el rol de solo lectura `observatory_reader`, el mismo que la API. Cualquier intento
  de escritura lo rechaza PostgreSQL por privilegios. Si una celda muestra ese rechazo, es el resultado
  correcto de la comprobación, no un fallo.
- El servicio solo se publica en `127.0.0.1:8888` del equipo. No es accesible desde otros equipos de la
  red y no se expone por ngrok.
- Los cuadernos se editan y se guardan en esta carpeta, que está montada dentro del contenedor.

## Cuadro de mando: `02-dashboard.ipynb`

Cuaderno estático con tres vistas: **fenómeno** (evaluación y análisis de los sismos), **tubería**
(operación de la carga desde USGS) y **fuente** (calidad del dato). Las métricas se leen de
`db/queries/dashboard.sql`, que está montado en solo lectura dentro del contenedor en `/queries`; el
cuaderno solo les da forma y no escribe en la base. Muestra descripciones, no predicciones ni evaluaciones
de riesgo.

Se abre igual que `01-current-state.ipynb`: arranca el contenedor `jupyter` con una de las órdenes de
«Cómo arrancarlo», entra en la dirección con tu token y abre `02-dashboard.ipynb` desde la carpeta de
cuadernos.

Comprobación automática del cuaderno ejecutado (sale con 0 solo si cumple las reglas de presentación y
no aparece ningún secreto ni dirección en las salidas). Requiere el stack levantado:

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -e CHECK_FORBIDDEN_WORDS='<cuenta de administración>' jupyter \
    python -I - < tests/notebook/check_dashboard.py
```

`CHECK_FORBIDDEN_WORDS` (opcional, separadas por comas) son palabras que no pueden aparecer en ninguna
salida, como el nombre de la cuenta de administración de la máquina remota. Se dan al ejecutar y nunca
se escriben en el repositorio.

Exportación a HTML, ejecutando el cuaderno dentro del contenedor. Los scripts externos quedan desactivados
(`--HTMLExporter.mathjax_url=` y `--HTMLExporter.require_js_url=`). El resultado va a `data/exports/`, que
Git ignora; crea esa carpeta si no existe:

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T jupyter jupyter nbconvert --to html --execute --no-input --stdout \
    --HTMLExporter.mathjax_url= --HTMLExporter.require_js_url= 02-dashboard.ipynb \
    > data/exports/02-dashboard-<AAAAMMDD-HHMM>.html
```

`--no-input` oculta el código en el HTML: el cuadro de mando enseña las figuras y los textos, no su fuente.

En Git Bash (Windows), antepón `MSYS_NO_PATHCONV=1` a las órdenes que pasen rutas de contenedor, por
ejemplo `MSYS_NO_PATHCONV=1 docker compose ...`, para que no se conviertan en rutas de Windows.

El cuaderno se versiona **sin salidas**. Antes de cada commit, límpialas dentro del contenedor (no hace falta tener Jupyter en el equipo; `notebooks/` está montado, así que el cambio queda en el fichero del repositorio):

```bash
MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T jupyter jupyter nbconvert --clear-output --inplace 02-dashboard.ipynb
```

En modo local, la misma orden sin `-f compose.remote-db.yaml`.

## Antes de guardar un cuaderno

- No guardes salidas de celdas que muestren configuración (variables de entorno, rutas, nombres de
  servidor) ni credenciales, tokens o direcciones. Si una salida lo contiene, bórrala con
  **Edit > Clear All Outputs** antes de guardar.
- Los datos que muestran los cuadernos son descriptivos. No son una predicción ni una evaluación de riesgo.
- Los puntos de control `.ipynb_checkpoints/` se generan solos y no se versionan.

## Ejecutar `02-dashboard.ipynb` en Colab

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/escastel/seismic_observatory/blob/main/notebooks/02-dashboard.ipynb)

Enlace directo: <https://colab.research.google.com/github/escastel/seismic_observatory/blob/main/notebooks/02-dashboard.ipynb>

- **No necesita credenciales ni acceso a la base.** Hace falta una cuenta de Google propia y conexión a Internet.
- El cuaderno clona el repositorio en la etiqueta fija `dashboard-colab-2` (constante `REPO_REF` de la celda de configuración). Instala las dependencias de `dashboard/requirements-colab.txt`, descarga la **instantánea pública** y calcula las métricas sobre ella.
- Las cifras son las de la hora de referencia de la instantánea, que el cuaderno muestra en cada vista; no son las de la base en vivo.
- La primera ejecución tarda un minuto largo. Ejecuta todas las celdas en orden.
- La etiqueta `dashboard-colab-2` la crea la autora al publicar. Si todavía no existe, la celda de clonado fallará; el estado de la comprobación en Colab está en [docs/evidence/018/README.md](../docs/evidence/018/README.md).

## Ejecutar `02-dashboard.ipynb` contra la base

Igual que en la sección «Cuadro de mando» de arriba: arranca el contenedor `jupyter` (modo local o remoto), entra con tu `JUPYTER_TOKEN` y abre `02-dashboard.ipynb`. Las consultas son las de `db/queries/dashboard.sql` y la conexión es de solo lectura.

## Generar, verificar y refrescar la instantánea

La instantánea es el archivo `dashboard-snapshot.tar.gz` con su manifiesto público (`dashboard-snapshot.manifest.json`). Es lo que lee Colab y el panel. El formato, las comprobaciones y la URL de descarga están en [contracts/snapshot-format.md](../specs/018-colab-streamlit-dashboard/contracts/snapshot-format.md) y, para la **versión 2** (spec 019: latitud, longitud y lugar de cada evento, y 2024), en [contracts/snapshot-v2.md](../specs/019-fresh-comparable-data/contracts/snapshot-v2.md).

**Dos releases.** El código actual lee la versión 2 del release `snapshot-v2`. El release `snapshot-latest` (versión 1) queda **congelado**: lo sigue leyendo la etiqueta `dashboard-colab-2`, que trae su propio código de la versión 1, y no se vuelve a tocar.

En los comandos, el modo remoto lleva `-f compose.remote-db.yaml`; en local, quítalo. En Git Bash, `MSYS_NO_PATHCONV=1` evita que las rutas de contenedor se conviertan en rutas de Windows.

**1. Generar.** Usa el rol `observatory_reader` en una transacción de solo lectura; no escribe en la base. Deja el resultado en `/tmp/snapshots/AAAAMMDD-HHMM/` dentro del contenedor y ya lo comprueba con `verify`:

```bash
MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -w /opt/observatory jupyter python -m dashboard snapshot generate
```

**2. Copiar a `data/snapshots/`** (ignorado por Git):

```bash
MSYS_NO_PATHCONV=1 docker cp seismic_observatory-jupyter-1:/tmp/snapshots/AAAAMMDD-HHMM/. data/snapshots/AAAAMMDD-HHMM/
```

**3. Verificar** el archivo generado (pasos 1 a 6 de la tabla del contrato; sin motor, y no muestra cifras si falla):

```bash
MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -w /opt/observatory jupyter python -m dashboard snapshot verify \
    /tmp/snapshots/AAAAMMDD-HHMM/dashboard-snapshot.tar.gz
```

**4. Publicar.** Es una acción hacia el exterior. Se publica en el release `snapshot-v2` del repositorio público, que la autora crea una vez como **pre-release** para que no sea «el último release» del proyecto:

```bash
gh release create snapshot-v2 --prerelease    # solo la primera vez, la autora
```

Después lo publica la tarea diaria (abajo), en este orden: copia con fecha `dashboard-snapshot-AAAAMMDD.tar.gz`, archivo y, al final, el manifiesto. Conserva las copias con fecha de los últimos 14 días y las de [deploy/daily/keep-snapshots.txt](../deploy/daily/keep-snapshots.txt), que citan las evidencias. Los recursos se descargan sin credenciales desde `https://github.com/escastel/seismic_observatory/releases/download/snapshot-v2/<recurso>`.

**Refresco.** Desde la spec 019 lo hace cada día la tarea programada [deploy/daily/refresh.sh](../deploy/daily/README.md), que encadena la generación, la verificación y la publicación de estos pasos (y antes completa el catálogo); también se puede lanzar a mano. El panel detecta la instantánea nueva en 15 minutos como máximo y recarga; Colab la usa en su siguiente ejecución. La hora de referencia se muestra siempre, y con más de 7 días el panel muestra un aviso de que los datos no son recientes.

## Panel de la instantánea en local

El panel (`streamlit_app/app.py`) es de solo lectura: no pide credenciales ni usa variables de la base. Se ejecuta con Python 3.12 y las dependencias de `streamlit_app/requirements.txt` y `dashboard/requirements-colab.txt`.

Para leer una instantánea local en lugar de la publicada, apunta `DASHBOARD_SNAPSHOT_BASE_URL` a la carpeta con `file://` y barras normales (la carpeta debe contener `dashboard-snapshot.tar.gz` y `dashboard-snapshot.manifest.json`):

```bash
DASHBOARD_SNAPSHOT_BASE_URL="file:///C:/ruta/a/seismic_observatory/data/snapshots/AAAAMMDD-HHMM/" \
    streamlit run streamlit_app/app.py
```

Sin esa variable, el panel descarga la instantánea del release. Las pruebas del panel se hacen en un contenedor Linux, sin red, con la instantánea construida en memoria:

```bash
bash tests/dashboard/run_app_tests.sh
```

El script construye la imagen `observatory-panel-tests:clean` con las versiones fijadas del panel y sale con 0 solo si todas las pruebas pasan. Requiere Docker en marcha.

## Quién publica y despliega

La publicación del release `snapshot-latest`, la creación de la etiqueta `dashboard-colab-2` y los despliegues (panel en Streamlit Cloud, Colab con la etiqueta) los hace la autora, o se hacen con su confirmación expresa cada vez. Este README describe los pasos; no los ejecuta nadie por su cuenta.
