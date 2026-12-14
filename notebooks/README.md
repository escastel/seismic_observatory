# Cuaderno del cuadro de mando

Esta carpeta contiene `dashboard.ipynb`. Lee los terremotos que el observatorio guarda en su base de datos
(datos públicos del USGS, cruzados con los países de Natural Earth), revisa su calidad, los prepara y
construye un cuadro de mando de divulgación con filtros.

El cuaderno está versionado **ejecutado** contra la base en uso, con sus salidas, y sus dos HTML están en
[`../notebook-html/`](../notebook-html/): `dashboard.html` (el cuaderno completo) y `dashboard-cuadro.html`
(el cuadro de mando a pantalla completa, con los filtros). Descárgalos y ábrelos en el navegador; no
necesitan conexión.

El cuaderno se ejecuta en el contenedor `jupyter`, que tiene su propio perfil `notebook`. Por eso
`docker compose up` no lo arranca: solo se levanta cuando se pide explícitamente.

## Qué contiene

Cinco fases, en este orden, cada una con su etiqueta de celda:

0. **Objetivo y audiencia.** Qué responde el cuadro de mando y para quién (divulgación).
1. **Extracción.** Conexión de solo lectura y una consulta con nombre de `db/queries/delivery.sql`.
2. **Calidad y limpieza.** Perfil de los datos antes de tocarlos, decisiones justificadas y variables derivadas.
3. **Cuadro de mando.** Cuatro KPI con su comparación con el año anterior, mapa, serie diaria, países,
   magnitud, profundidad y filtros (periodo, rango de magnitud, país o «En el mar (sin país)»).
4. **Conclusiones.** Frases generadas con las cifras de los mismos conjuntos agregados del cuadro de mando.

Son datos **descriptivos**: no son una predicción ni una evaluación de riesgo.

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
`dashboard.ipynb` desde la carpeta de cuadernos:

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
- El cuaderno se edita y se guarda en esta carpeta, que está montada dentro del contenedor.

## Modo base: contra la base del observatorio

Es el modo principal. Con las cuatro variables de la base presentes (`DB_HOST`, `DB_PORT`,
`POSTGRES_DB`, `DB_READER_PASSWORD`) el cuaderno se conecta por SQLAlchemy y lee con `observatory_reader`.
Se ejecuta en el contenedor `jupyter`, en modo local o remoto según la orden de arranque.

El cuaderno no imprime nunca las credenciales ni el URL de conexión. Solo dice «modo local»
(`DB_HOST=postgres`), «modo remoto, por el túnel» (`DB_HOST=db-tunnel`) o «modo personalizado».

## Modo instantánea y Colab

Sin variables de base, el cuaderno pasa al **modo instantánea**: no necesita base de datos ni credenciales.
Clona la etiqueta fija del repositorio, instala las dependencias fijadas, descarga y verifica la
instantánea pública y ejecuta las mismas consultas SQL sobre una copia local de la base cargada con ella.
Declara de dónde salen los datos y su hora de referencia. Cómo se genera la instantánea:
[docs/snapshot.md](../docs/snapshot.md).

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-4/notebooks/dashboard.ipynb)

Enlace directo: <https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-4/notebooks/dashboard.ipynb>

- **No necesita credenciales ni acceso a la base.** Hace falta una cuenta de Google propia y conexión a Internet.
- El enlace funciona cuando existe la etiqueta `dashboard-colab-4`.
- La primera ejecución tarda un minuto largo. Ejecuta todas las celdas en orden.
- Las cifras son las de la hora de referencia de la instantánea, que el cuaderno muestra; no son las de la
  base en vivo.

## Nota para la entrega

- Streamlit Community Cloud duerme el panel tras unas 12 horas sin tráfico. Despertarlo tarda unos minutos:
  abre el enlace unos minutos antes de enseñarlo.
- Desde la spec 022 el cuaderno ofrece el periodo «Últimos 30 días» y abre en él (cambio intencionado, igual
  que en el panel). La salida versionada ya es la de ese periodo: se ejecutó contra la base en uso el 13-12-2026
  (hora de referencia 23:51 UTC), ver [docs/evidence/022/delivery-run.md](../docs/evidence/022/delivery-run.md).
- El botón «Abrir en Colab» usa la etiqueta `dashboard-colab-4`, que incluye la spec 022. El cuaderno clona el
  código de esa misma etiqueta (`REPO_REF`), así que Colab abre también en «Últimos 30 días». Las etiquetas
  anteriores (`dashboard-colab-1` a `-3`) se conservan y abren en el último mes completo.

## Comprobador automático

`tests/notebook/check_delivery.py` comprueba el cuaderno **ejecutado**: que las salidas guardadas en el
fichero versionado no contienen secretos, que la ejecución termina sin errores, que están las cinco fases
en orden, que las salidas y el HTML no contienen secretos ni direcciones externas, que el cuadro de mando
es válido y que su cálculo coincide con el de pandas. Sale con 0 solo si todo pasa. Requiere el stack
levantado:

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -e CHECK_FORBIDDEN_WORDS='<cuenta de administración>' jupyter \
    python -I - < tests/notebook/check_delivery.py
```

`CHECK_FORBIDDEN_WORDS` (opcional, separadas por comas) son palabras que no pueden aparecer en ninguna
salida, como el nombre de la cuenta de administración de la máquina remota. Se dan al ejecutar y nunca
se escriben en el repositorio. En modo local, quita `-f compose.remote-db.yaml`.

La prueba del modo instantánea (sin red, sin variables de base) está en `tests/notebook/run_snapshot_mode.sh`.

## Exportar y publicar la copia ejecutada

`deploy/export-delivery.sh` ejecuta el cuaderno dentro del contenedor, aplica el comprobador de secretos y,
**solo si pasa**, escribe tres ficheros en `data/exports/` (ignorado por Git) con la misma marca de tiempo:
el cuaderno ejecutado, su HTML (sin MathJax ni require.js externos) y el cuadro de mando autónomo.

`deploy/publish_delivery.py` lleva la última copia al repositorio. Comprueba que el código de la copia
coincide con el del cuaderno versionado, que todas las celdas se ejecutaron sin errores y que ningún
fichero contiene una IPv4, una palabra prohibida ni un recurso externo; solo entonces copia:

| Copia en `data/exports/` | Fichero versionado |
|---|---|
| `dashboard-<marca>.ipynb` | `notebooks/dashboard.ipynb` |
| `dashboard-<marca>.html` | `notebook-html/dashboard.html` |
| `dashboard-cuadro-<marca>.html` | `notebook-html/dashboard-cuadro.html` |

```bash
bash deploy/export-delivery.sh --remote                                           # 1. exportar
CHECK_FORBIDDEN_WORDS='<cuenta>,<máquina>,<ip>' py deploy/publish_delivery.py     # 2. publicar
```

Sin `--remote`, la exportación usa la base local; en Linux, `python3` en lugar de `py`; con `--check-only`,
`publish_delivery.py` solo comprueba. Si editas el cuaderno, vuelve a exportar y a publicar: si el código
no coincide con la copia, no publica nada. Solo se versiona la última ejecución (constitución, enmienda 2.5.0).

Códigos de salida de la exportación: 0 correcto; 1 la ejecución falló; 2 apareció un secreto o un recurso
externo (no se escribe nada); 3 el contenedor no está en marcha.

En Git Bash (Windows), antepón `MSYS_NO_PATHCONV=1` a las órdenes que pasen rutas de contenedor, para que
no se conviertan en rutas de Windows.

## «Confiar en el cuaderno»

El cuadro de mando es un componente HTML con JavaScript. Al abrir de nuevo el `.ipynb` ejecutado en
Jupyter, el navegador no ejecuta ese JavaScript hasta que confías en el cuaderno: Jupyter lo indica con el
aviso de «no confiable». Usa **Confiar en el cuaderno** (en JupyterLab, desde el indicador de confianza)
para que los filtros funcionen, o abre `notebook-html/dashboard-cuadro.html`.

## Antes de guardar el cuaderno

- No guardes salidas de celdas que muestren configuración (variables de entorno, rutas, nombres de
  servidor) ni credenciales, tokens o direcciones.
- Los puntos de control `.ipynb_checkpoints/` se generan solos y no se versionan.
