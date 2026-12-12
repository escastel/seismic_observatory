# Instantánea pública y panel de Streamlit

La instantánea pública de los datos la usan el modo instantánea del cuaderno [`notebooks/dashboard.ipynb`](../notebooks/dashboard.ipynb)
(en Colab) y el panel de Streamlit, ninguno de los dos con acceso a la base. Este documento explica cómo se genera, se
verifica, se publica y se prueba.

## Generar, verificar y refrescar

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

El panel (`streamlit_app/app.py`) es de solo lectura: no pide credenciales ni usa variables de la base. Tiene tres páginas: «Fenómeno» (la que se abre primero, con las mismas cifras que el cuaderno para los mismos filtros), «Calidad del dato» y «Tubería». Los filtros del lateral izquierdo son los del cuaderno: periodo (un mes completo desde enero de 2025 o un año), magnitud de 4,0 a 9,0 y país o «En el mar (sin país)». Lee solo la instantánea pública v2 y la verifica antes de usarla. Se ejecuta con Python 3.12 y las dependencias de `streamlit_app/requirements.txt` y `dashboard/requirements-colab.txt`.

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

La publicación de la instantánea, la creación de las etiquetas de Colab y los despliegues (panel en Streamlit Cloud, Colab con la etiqueta) los hace la autora, o se hacen con su confirmación expresa cada vez. Este documento describe los pasos; no los ejecuta nadie por su cuenta.
