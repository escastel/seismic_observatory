# Cuaderno de entrega

Esta carpeta contiene `03-entrega.ipynb`, el cuaderno de entrega (spec 020). Lee los terremotos que
el observatorio guarda en su base de datos (datos públicos del USGS, cruzados con los países de Natural
Earth), revisa su calidad, los prepara y construye un cuadro de mando de divulgación con filtros.
Sustituye a los cuadernos anteriores: `01-current-state.ipynb` (spec 016) y `02-dashboard.ipynb`
(specs 017 y 018), que se retiraron en la spec 020.

Los cuadernos se ejecutan en el contenedor `jupyter`, que tiene su propio perfil `notebook`. Por eso
`docker compose up` no lo arranca: solo se levanta cuando se pide explícitamente.

## Qué contiene

Cinco fases, en este orden, cada una con su etiqueta de celda:

0. **Objetivo y audiencia.** Qué responde el cuadro de mando y para quién (divulgación).
1. **Extracción.** Conexión de solo lectura y una consulta con nombre de `db/queries/delivery.sql`.
2. **Calidad y limpieza.** Perfil de los datos antes de tocarlos, decisiones justificadas y antes y después.
3. **Cuadro de mando.** Cuatro KPI con su comparación con el año anterior, mapa, serie diaria, países,
   magnitud, profundidad y filtros (periodo, rango de magnitud, país o «En el mar (sin país)»).
4. **Conclusiones.** Frases generadas con las cifras de los mismos conjuntos agregados del cuadro de mando.

El aviso del cuaderno es el mismo que el de todo el proyecto: son datos **descriptivos**, no una
predicción ni una evaluación de riesgo.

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

Después, abre en el navegador la dirección siguiente, sustituyendo `<JUPYTER_TOKEN>` por tu token, y abre
`03-entrega.ipynb` desde la carpeta de cuadernos:

```
http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>
```

Para parar el cuaderno sin tocar el resto del stack:

```bash
docker compose --profile notebook stop jupyter
```

## Qué puede y qué no puede hacer

- La conexión usa el rol de solo lectura `observatory_reader`, el mismo que la API. Cualquier intento
  de escritura lo rechaza PostgreSQL por privilegios. Cada transacción se abre además en modo solo
  lectura, y la fase 1 comprueba que la base rechaza una escritura: ese rechazo es el resultado
  correcto de la comprobación, no un fallo.
- El servicio solo se publica en `127.0.0.1:8888` del equipo. No es accesible desde otros equipos de la
  red y no se expone por ngrok.
- Los cuadernos se editan y se guardan en esta carpeta, que está montada dentro del contenedor.

## Modo base: contra la base del observatorio

Es el modo de la entrega. Con las cuatro variables de la base presentes (`DB_HOST`, `DB_PORT`,
`POSTGRES_DB`, `DB_READER_PASSWORD`) el cuaderno se conecta por SQLAlchemy y lee con `observatory_reader`.
Se ejecuta en el contenedor `jupyter`, en modo local o remoto según la orden de arranque.

El cuaderno no imprime nunca las credenciales ni el URL de conexión. Solo dice «modo local»
(`DB_HOST=postgres`), «modo remoto, por el túnel» (`DB_HOST=db-tunnel`) o «modo personalizado».

## Modo instantánea y Colab

Sin variables de base, el cuaderno pasa al **modo instantánea**: no necesita base de datos ni credenciales.
Clona la etiqueta fija del repositorio, instala las dependencias fijadas, descarga y verifica la
instantánea pública y ejecuta las mismas consultas SQL sobre una copia local de la base cargada con ella.
Declara en cada vista de dónde salen los datos y su hora de referencia.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-3/notebooks/03-entrega.ipynb)

Enlace directo: <https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-3/notebooks/03-entrega.ipynb>

- **No necesita credenciales ni acceso a la base.** Hace falta una cuenta de Google propia y conexión a Internet.
- La etiqueta `dashboard-colab-3` la crea la autora al publicar el cuaderno. Hasta que exista, la celda de
  clonado fallará y el enlace no abre el cuaderno ejecutable.
- La primera ejecución tarda un minuto largo. Ejecuta todas las celdas en orden.
- Las cifras son las de la hora de referencia de la instantánea, que el cuaderno muestra; no son las de la
  base en vivo.

## Comprobador automático

`tests/notebook/check_delivery.py` comprueba el cuaderno **ejecutado**: que está sin salidas en el fichero
versionado, que la ejecución termina sin errores, que están las cinco fases en orden, que las salidas y el
HTML no contienen secretos ni direcciones externas, que el cuadro de mando es válido y que su cálculo
coincide con el de pandas. Sale con 0 solo si todo pasa. Requiere el stack levantado:

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -e CHECK_FORBIDDEN_WORDS='<cuenta de administración>' jupyter \
    python -I - < tests/notebook/check_delivery.py
```

`CHECK_FORBIDDEN_WORDS` (opcional, separadas por comas) son palabras que no pueden aparecer en ninguna
salida, como el nombre de la cuenta de administración de la máquina remota. Se dan al ejecutar y nunca
se escriben en el repositorio. En modo local, quita `-f compose.remote-db.yaml`.

La prueba del modo instantánea (sin red, sin variables de base) está en `tests/notebook/run_snapshot_mode.sh`.

## Exportación: `deploy/export-delivery.sh`

Ejecuta el cuaderno dentro del contenedor, aplica el comprobador de secretos y, **solo si pasa**, escribe
tres ficheros en `data/exports/` (ignorado por Git) con la misma marca de tiempo:

- el cuaderno ejecutado con sus salidas;
- su HTML de nbconvert, sin MathJax ni require.js externos;
- el cuadro de mando autónomo a pantalla completa.

```bash
bash deploy/export-delivery.sh --remote    # base remota; sin --remote, la base local
```

Códigos de salida: 0 correcto; 1 la ejecución falló; 2 apareció un secreto o un recurso externo (no se
escribe nada); 3 el contenedor no está en marcha.

En Git Bash (Windows), antepón `MSYS_NO_PATHCONV=1` a las órdenes que pasen rutas de contenedor, para que
no se conviertan en rutas de Windows.

## «Confiar en el cuaderno»

El cuadro de mando es un componente HTML con JavaScript. Al abrir de nuevo un `.ipynb` ejecutado (o su
HTML), el navegador no ejecuta ese JavaScript hasta que confías en el cuaderno: Jupyter lo indica con el
aviso de «no confiable». Usa **Confiar en el cuaderno** (en JupyterLab, desde el indicador de confianza)
para que los filtros funcionen. Confía solo en cuadernos que tú hayas ejecutado.

## Versionado sin salidas

El cuaderno se versiona **sin salidas**. Antes de cada commit, límpialas dentro del contenedor (no hace falta
tener Jupyter en el equipo; `notebooks/` está montado, así que el cambio queda en el fichero del repositorio):

```bash
MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T jupyter jupyter nbconvert --clear-output --inplace 03-entrega.ipynb
```

En modo local, la misma orden sin `-f compose.remote-db.yaml`. La copia ejecutada va a `data/exports/`, nunca a Git.

## Antes de guardar un cuaderno

- No guardes salidas de celdas que muestren configuración (variables de entorno, rutas, nombres de
  servidor) ni credenciales, tokens o direcciones. Si una salida lo contiene, bórrala con
  **Edit > Clear All Outputs** antes de guardar.
- Los datos que muestran los cuadernos son descriptivos. No son una predicción ni una evaluación de riesgo.
- Los puntos de control `.ipynb_checkpoints/` se generan solos y no se versionan.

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

La publicación del release `snapshot-latest`, la creación de la etiqueta `dashboard-colab-3` y los despliegues (panel en Streamlit Cloud, Colab con la etiqueta) los hace la autora, o se hacen con su confirmación expresa cada vez. Este README describe los pasos; no los ejecuta nadie por su cuenta.
