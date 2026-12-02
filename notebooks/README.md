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
