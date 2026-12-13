<div align="center">

# 🌍 Observatorio Sísmico

**Pipeline de streaming ETL con datos reales de terremotos: USGS → Kafka → PostgreSQL → API → panel con mapa.**

[![Panel en Netlify](https://img.shields.io/badge/Panel-Netlify-00C7B7?logo=netlify&logoColor=white)](https://seismicobservatoryecr.netlify.app/)
[![API en ngrok](https://img.shields.io/badge/API-ngrok-1F1E37?logo=ngrok&logoColor=white)](https://modular-guidance-daybreak.ngrok-free.dev/docs)
[![Vídeo en YouTube](https://img.shields.io/badge/V%C3%ADdeo-YouTube-FF0000?logo=youtube&logoColor=white)](https://youtu.be/cmCGFibHajk)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Kafka](https://img.shields.io/badge/Apache-Kafka-231F20?logo=apachekafka&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11-009688?logo=fastapi&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-20-DD0031?logo=angular&logoColor=white)

<a href="https://seismicobservatoryecr.netlify.app/"><img src="docs/img/panel-light.png" alt="Panel del Observatorio Sísmico: barra de estado, filtros y mapa con los terremotos de las últimas 24 horas" width="820"></a>

▶️ **[Ver el vídeo de defensa (5 min)](https://youtu.be/cmCGFibHajk)**

</div>

Proyecto académico de Sistemas de Big Data. Recoge los terremotos que publica USGS, los valida, los cruza con
un catálogo de países y los sirve por una API que consulta un panel con mapa, gráficos y tabla. Responde a la
pregunta: **¿dónde se está registrando actividad sísmica y cómo se compara con un periodo histórico equivalente?**

## 🔗 Instancia de demostración

| Qué | Dónde | Notas |
|---|---|---|
| 🎬 **Vídeo de defensa** | <https://youtu.be/cmCGFibHajk> | Recorrido del sistema en unos 5 minutos |
| 🗺️ **Panel** (mapa, gráficos y tabla) | <https://seismicobservatoryecr.netlify.app/> | Alojado en **Netlify**; siempre carga |
| 📖 **Documentación interactiva de la API** (Swagger UI, con «Probar») | <https://modular-guidance-daybreak.ngrok-free.dev/docs> | Pasa por **ngrok**; la raíz del dominio redirige aquí |
| 💓 Estado del servicio | <https://modular-guidance-daybreak.ngrok-free.dev/api/salud> | `ok` o `degraded` |
| 📄 Contrato OpenAPI | <https://modular-guidance-daybreak.ngrok-free.dev/api/openapi.json> | Solo lectura: `GET` |

> [!IMPORTANT]
> **El backend se ejecuta en un equipo local** con Docker Compose y se publica con un túnel de ngrok; Netlify solo
> sirve el panel. Si el equipo o el túnel están apagados, el panel sigue cargando pero muestra un aviso de «backend
> inaccesible» con la última lectura, y los enlaces de ngrok no responden: es una limitación de diseño, no un fallo.
>
> La primera visita a un dominio gratuito de ngrok desde un navegador muestra una página intermedia: pulsa **«Visit Site»**.
> La API del túnel admite **60 peticiones por minuto por visitante** (respuesta 429).

## 🧭 Cómo funciona

```mermaid
flowchart LR
    USGS[("USGS<br/>feed all_day.geojson")] -- "GET cada 60 s" --> P
    NE[("Natural Earth<br/>países")] --> C

    subgraph PC ["Equipo local · Docker Compose"]
        direction LR
        P["producer<br/>Python"] -- "earthquakes.live" --> K{{"Kafka"}}
        K --> C["consumer<br/>validación · cuarentena<br/>punto en polígono"]
        C -- "transacción y luego offset" --> DB[("PostgreSQL<br/>core · replay")]
        DB -- "rol de solo lectura" --> A["API FastAPI<br/>127.0.0.1:8000"]
    end

    A -- "HTTPS" --> N["ngrok<br/>modular-guidance-daybreak<br/>.ngrok-free.dev"]
    N --> W["Panel Angular + Leaflet<br/>Netlify"]
```

| Paso | Qué ocurre |
|---|---|
| 1 | El **productor** consulta USGS cada 60 s y publica en Kafka solo las versiones nuevas de cada evento. |
| 2 | El **consumidor** valida, aparta lo inválido en cuarentena (con el motivo) y asigna el país con punto en polígono. |
| 3 | **PostgreSQL** guarda el estado actual, el historial de versiones y la cuarentena; una versión antigua nunca pisa a una más reciente. |
| 4 | La **API** (solo lectura) sirve eventos, estadísticas y estado; el **túnel ngrok** la expone por HTTPS. |
| 5 | El **panel** de Netlify consulta la API cada 60 s y muestra mapa, filtros, gráficos y tabla. |

## 🚀 Arranque rápido

Requisitos: Docker con Compose v2 y Git (detalle en el [apartado 3](#3-requisitos-y-versiones)).

```bash
git clone https://github.com/escastel/seismic_observatory.git && cd seismic_observatory
cp .env.example .env          # sustituye cada CHANGE_ME_LOCALLY por una contraseña local
docker compose up --build -d  # productor, consumidor, Kafka, PostgreSQL y API
curl -s http://127.0.0.1:8000/api/salud
```

| Quiero… | Hago… |
|---|---|
| Ver la documentación de la API en local | Abrir <http://127.0.0.1:8000/docs> |
| Publicar la API con ngrok | `docker compose --profile tunnel up -d` ([apartado 5](#5-túnel-para-el-panel-publicado)) |
| Cargar el histórico de 2025 | [Cargar el histórico](#cargar-el-histórico) |
| Ver la reproducción acelerada | [Demostración con reproducción acelerada](#demostración-con-reproducción-acelerada) |
| Publicar el panel en Netlify | [Apartado 10](#10-panel-angular-y-publicación-en-netlify) |

## 🖼️ Capturas

| Panel · claro | Panel · oscuro |
|---|---|
| <img src="docs/img/panel-light.png" alt="Panel en tema claro" width="420"> | <img src="docs/img/panel-dark.png" alt="Panel en tema oscuro" width="420"> |

| Documentación interactiva de la API (`/docs`) |
|---|
| <img src="docs/img/api-docs.png" alt="Swagger UI con los tres endpoints de la API" width="620"> |

## 🗂️ Qué hay en el repositorio

| Qué | Dónde |
|---|---|
| Memoria: decisiones, fuentes, calidad, modelo de datos, análisis, rendimiento y costes | [docs/report.md](docs/report.md) |
| Modelo [conceptual](docs/report.md#modelo-conceptual), [lógico](docs/report.md#modelo-lógico) y [físico](docs/report.md#modelo-físico), [diccionario de datos](docs/report.md#diccionario-de-datos) e [índices](docs/report.md#índices) | [docs/report.md](docs/report.md) |
| Calidad de los datos | [docs/calidad.md](docs/calidad.md) |
| Evaluación financiera | [docs/evaluacion-financiera.md](docs/evaluacion-financiera.md) |
| Evidencias de las pruebas (esperado y observado) | [docs/evidence/](docs/evidence/) |
| SQL de creación, índices y consultas | [db/sql/](db/sql/) y [db/queries/](db/queries/) |
| Código | [producer/](producer/) · [consumer/](consumer/) · [api/](api/) · [frontend/](frontend/) · [common/](common/) |
| Pruebas | [tests/](tests/) |
| Política de tráfico del túnel (60 por minuto) | [tunnel/traffic-policy.yml](tunnel/traffic-policy.yml) |

---

## 1. Qué demuestra el proyecto

Un pipeline de datos con semántica **al menos una vez**, idempotente y versionado, con calidad auditable e
integración espacial:

- Los eventos originales se publican en Kafka antes de procesarse.
- El consumidor nunca descarta en silencio un evento inválido: lo guarda en cuarentena con el
  mensaje original y todos los motivos.
- Los eventos válidos se cruzan con los polígonos de Natural Earth (punto en polígono).
- La transacción de PostgreSQL se confirma antes que el offset de Kafka.
- Una versión antigua de un evento nunca sustituye a una más reciente, y cada versión queda en
  el historial.
- La reproducción acelerada del histórico escribe en un esquema propio, separado de los datos
  reales.

## 2. Arquitectura

`docker compose up --build -d` levanta exactamente cinco servicios:

| Servicio | Responsabilidad | Tecnología |
|---|---|---|
| `producer` | Consulta USGS cada 60 s y publica las versiones nuevas | Python, `requests`, `aiokafka`, `asyncpg` |
| `consumer` | Validación, cuarentena, cruce espacial y persistencia | Python, GeoPandas, Shapely, `aiokafka`, `asyncpg` |
| `api` | Consultas filtrables, estadísticas y GeoJSON | FastAPI, Pydantic, `asyncpg` |
| `kafka` | Topics `earthquakes.live`, `earthquakes.catalog` y `earthquakes.replay` | Kafka 3.7 en modo KRaft |
| `postgres` | Modelo de datos (esquemas `core` y `replay`) | PostgreSQL 16 |

El túnel ngrok es un sexto servicio opcional, `tunnel`, que solo arranca con
`--profile tunnel` (apartado 5). El panel Angular no es un contenedor: se publica en Netlify
desde `frontend/`. Tiene tema claro u oscuro según el dispositivo, mapa con fondos Simple y Satélite,
capas opcionales (calor, agrupación y límites de placas), barra de estado, avisos por gravedad,
gráficos con tabla equivalente y ficha de evento. El detalle está en [docs/report.md](docs/report.md).

El modelo de datos, sus decisiones y el diccionario de datos están en [docs/report.md](docs/report.md#modelo-conceptual);
el SQL que lo crea, en [db/sql/](db/sql/).

### Red y superficie expuesta

Solo la API publica un puerto, y únicamente en el propio equipo (`127.0.0.1:8000`). Kafka tiene
un único listener interno (`kafka:9092`), sin acceso desde el equipo anfitrión, y PostgreSQL no
publica ninguno: nada fuera de la red de Compose puede escribir en el broker ni en la base. Es una
decisión deliberada: la API es la única pieza que llega a Internet, a través del túnel, y se
conecta con un rol de solo lectura (`observatory_reader`). No hay rutas de administración ni de
métricas. Las herramientas que necesitan Kafka o PostgreSQL se ejecutan dentro de la red con
`docker compose exec` o con el servicio de pruebas de `compose.dev.yaml`.

### Entrega y versiones

El consumidor desactiva la confirmación automática de offsets. Por cada mensaje abre una
transacción, aplica la versión con `apply_event_version` (o la guarda en cuarentena), anota el
mensaje en `message_log`, confirma la transacción y solo entonces confirma el offset. Si algo
falla, reintenta el mismo mensaje con espera creciente y no confirma ningún offset posterior. Un
grupo de consumo nuevo empieza por el principio del topic.

La función `apply_event_version` devuelve `new`, `revised`, `stale` o `duplicate`: el estado
actual solo cambia con un `updated` posterior al guardado, y reprocesar un mensaje no cambia
nada.

### Eventos sin país

Si el punto no cae dentro de ningún polígono del catálogo, el evento se guarda con país nulo y
el panel muestra «Sin país asignado»; nunca se imputa el país más cercano.

## 3. Requisitos y versiones

- Docker Engine 26 o posterior con Docker Compose v2 (en Windows y macOS, Docker Desktop).
- Unos 3 GB libres para las imágenes y 8 GB de RAM.
- Git. En Windows, las órdenes de este documento se escriben para Git Bash.
- Para el panel en desarrollo: Node 22.12 o 24.

Imágenes fijadas: `postgres:16.4`, `confluentinc/cp-kafka:7.7.1`,
`python:3.11.10-slim-bookworm` (base de productor, consumidor y API) y
`ngrok/ngrok:3.39.13-alpine` (túnel). Las dependencias de Python están fijadas con todas sus
transitivas en el `requirements.txt` de cada servicio.

## 4. Puesta en marcha

### Crear `.env`

```bash
cp .env.example .env
```

Editar `.env` y sustituir cada `CHANGE_ME_LOCALLY` por una contraseña local: `POSTGRES_PASSWORD`
(propietario de la base), `DB_WRITER_PASSWORD` (productor y consumidor) y `DB_READER_PASSWORD`
(API). Poner en `CORS_ORIGINS` el origen exacto del sitio de Netlify. `.env` está en
`.gitignore`: no se versiona nunca. Todas las variables están comentadas en `.env.example`.

### Arrancar

```bash
docker compose up --build -d
```

La primera vez la base se crea sola desde `db/sql/` (esquemas, roles, dimensiones con los 177
países y los días de 1900 a 2035, tablas de eventos y privilegios). No hay pasos manuales.

### Comprobar el estado y los logs

```bash
docker compose ps
curl -s http://127.0.0.1:8000/api/salud
docker compose logs -f producer consumer
```

Los cinco servicios deben aparecer como `healthy` en menos de tres minutos con las imágenes ya
construidas. La salud del productor y del consumidor se basa en un latido; la de la API, en
`GET /api/salud`, que responde `degraded` si la base no está disponible. El productor actualiza
el latido tras cada consulta a USGS que queda registrada, **también si USGS falla**: un fallo de
la fuente no es un fallo del servicio y se ve en la antigüedad de la última ingesta. El productor
deja de estar sano si no puede registrar las consultas (base caída) o Kafka rechaza los
mensajes durante más de tres intervalos. Si una dependencia cae, los servicios reintentan con
espera exponencial de 1 s a 30 s y se recuperan sin reiniciarlos.

Cada consulta al feed queda en `core.extraction`. Para ver la última ingesta correcta, abrir
`psql` como se indica a continuación y ejecutar:

```sql
SELECT max(requested_at) FROM core.extraction
WHERE source = 'usgs_feed' AND outcome IN ('ok', 'not_modified');
```

Para consultar la base:

```bash
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

### Parar

```bash
docker compose down
```

Se conservan los volúmenes `postgres_data` (eventos, versiones, cuarentena y estado de
publicación) y `kafka_data` (mensajes durante 7 días y offsets confirmados). Al volver a
arrancar, el productor no republica versiones ya publicadas y el consumidor sigue donde lo dejó.

### Recrear la base desde cero

Los ficheros de inicialización solo se ejecutan con el volumen vacío. Para aplicar un cambio
del modelo, o si el volumen viene de una versión anterior, hay que borrar los volúmenes.
**Esto elimina todos los datos locales**:

```bash
docker compose down -v
docker compose up -d
```

### Base de datos remota (opcional)

Por omisión la base de datos vive en este equipo y no publica ningún puerto: es el modo
**local**, y es el que describe todo lo anterior. Hay además un modo **remoto** opcional en el que
PostgreSQL se ejecuta en una máquina aparte que hace de bastión (un solo puerto abierto, SSH solo
con clave, huella del servidor fijada y verificada, y una cuenta sin intérprete de órdenes que
únicamente puede reenviar el puerto de la base). El resto del stack la alcanza por un contenedor
de túnel SSH, `db-tunnel`, que vive en la red de Compose y **no publica ningún puerto** en el
equipo.

```bash
# Modo remoto: el mismo stack, con un fichero de override más.
docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d
```

Hace falta `secrets/db_tunnel_key` (la clave del túnel), `secrets/db_tunnel_known_hosts` (la
huella de la máquina, fijada a mano tras verificarla) y las variables `DB_TUNNEL_*` de
`.env.example` en el `.env` local. Nada de eso se versiona. El modo local no necesita ninguna de
esas variables y sigue funcionando exactamente igual sin ellas.

Las dos bases **no** son la misma: cada modo lee y escribe en la suya. El procedimiento completo
de puesta en marcha, incluido el traslado de los datos de una a otra con `pg_dump` y `pg_restore`,
está en `specs/016-remote-db-notebook/quickstart.md`.

### Cuaderno de análisis (opcional)

Un contenedor con JupyterLab consulta la base con el rol de **solo lectura** y funciona igual en
los dos modos. No arranca con el stack: hay que pedirlo por su perfil, y necesita `JUPYTER_TOKEN`
en `.env`.

```bash
docker compose --profile notebook up --build -d jupyter
# después, abrir http://127.0.0.1:8888/lab?token=$JUPYTER_TOKEN
```

Se publica solo en `127.0.0.1`, nunca en la red, y la imagen se niega a arrancar si el token está
vacío. El cuaderno del cuadro de mando (`notebooks/dashboard.ipynb`, spec 020) lee los terremotos de la base
con el rol de solo lectura, los revisa, los limpia y construye un cuadro de mando de divulgación con
filtros. Tiene dos modos: **contra la base** (el modo principal) y **con la instantánea pública**
(sin base ni credenciales, para Colab). El cuaderno está versionado **ejecutado contra la base en uso**,
y sus HTML en [`notebook-html/`](notebook-html/): [`dashboard.html`](notebook-html/dashboard.html) (el
cuaderno completo) y [`dashboard-cuadro.html`](notebook-html/dashboard-cuadro.html) (el cuadro de mando a
pantalla completa, con filtros); se descargan y se abren en el navegador sin conexión. Para renovarlos, se
exporta a `data/exports/` (sin versionar) y se publica la última copia:

```bash
bash deploy/export-delivery.sh --remote    # o sin --remote, para la base local
py deploy/publish_delivery.py              # python3 en Linux; ver notebooks/README.md
```

Insignia de Colab (la etiqueta `dashboard-colab-3` la crea la autora al publicar; hasta entonces el
enlace no abre el cuaderno):

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-3/notebooks/dashboard.ipynb)

Qué contiene, cómo se ejecuta y el comprobador: [notebooks/README.md](notebooks/README.md). El panel de Streamlit tiene tres páginas («Fenómeno», «Calidad del dato» y «Tubería») con los mismos filtros
del cuaderno (periodo, magnitud de 4,0 a 9,0 y país o «En el mar (sin país)»). Es de solo lectura sobre la
instantánea pública v2: ni credenciales ni conexión a la base. Ver [docs/snapshot.md](docs/snapshot.md).

El panel está alojado en Streamlit Community Cloud, que duerme la aplicación tras unas 12 horas sin tráfico.
Al despertarla tarda unos minutos: abre el enlace unos minutos antes de enseñarlo.
«Fenómeno» y «Tubería» caben sin desplazarse en ventanas de 1920×950 o mayores; en portátiles (1536×730,
1366×768) «Fenómeno» necesita desplazarse unos 330 px, y en tableta y móvil las páginas se leen apiladas
(medidas en [docs/evidence/022/measures.md](docs/evidence/022/measures.md)).

Kafka y PostgreSQL no se publican nunca por el túnel de ngrok.

## 5. Túnel para el panel publicado

El panel de Netlify consulta la API a través de un túnel de ngrok. Se necesita una cuenta de ngrok y un
dominio reservado. Con `NGROK_AUTHTOKEN` y `NGROK_DOMAIN` en `.env`:

```bash
docker compose --profile tunnel up -d
docker compose --profile tunnel logs tunnel
curl -s "https://TU-DOMINIO.ngrok-free.app/api/salud" -H "ngrok-skip-browser-warning: 1"
```

El túnel apunta a `http://api:8000` dentro de la red de Compose. Para retirarlo:

```bash
docker compose --profile tunnel stop tunnel
```

Sin `--profile tunnel` el servicio no arranca, y los cinco obligatorios funcionan igual.

**Alternativa: ngrok como agente en el equipo.** Publica el puerto de la API (`127.0.0.1:8000`) y ejecuta
`ngrok http 8000 --domain=TU-DOMINIO.ngrok-free.app`. El authtoken **nunca** va en Git ni en el
frontend: se guarda en la configuración local de ngrok o en `.env`.

La instancia de demostración usa el dominio `modular-guidance-daybreak.ngrok-free.dev` y el panel
`seismicobservatoryecr.netlify.app`, que debe figurar en `CORS_ORIGINS`.

### Documentación interactiva de la API

La API sirve una documentación interactiva (Swagger UI) en `/docs`, con «Probar» para los tres
endpoints de datos, y la raíz `/` redirige a ella:

- En local: <http://127.0.0.1:8000/docs>.
- Por el túnel: `https://TU-DOMINIO.ngrok-free.app/docs` (la primera vez, ngrok muestra su página
  intermedia: pulsa «Visit Site»; «Probar» ya envía `ngrok-skip-browser-warning`).

La página carga Swagger UI desde `cdn.jsdelivr.net` (versión exacta con integridad), que ve la
dirección IP y el `Referer` del navegador. `/redoc` está desactivada. El túnel aplica un límite de
**60 peticiones por minuto por visitante** (respuesta 429) definido en
[tunnel/traffic-policy.yml](tunnel/traffic-policy.yml) y montado en el servicio `tunnel`.

## 6. Consultar la API

La referencia completa e interactiva está en **`/docs`** (Swagger UI, con «Probar»): en local
<http://127.0.0.1:8000/docs> y por el túnel <https://modular-guidance-daybreak.ngrok-free.dev/docs>.
Más contexto en el apartado «API de consulta» de [docs/report.md](docs/report.md#api-de-consulta).

Base: `http://127.0.0.1:8000/api` (o la URL del túnel del apartado 5, añadiendo la cabecera
`-H "ngrok-skip-browser-warning: 1"`). Solo acepta `GET` y `OPTIONS`; cualquier otro método
devuelve 405. Los tiempos son milisegundos Unix en UTC; las fechas de entrada van en ISO 8601 con
zona horaria (`2025-01-01T00:00:00Z`) y, sin zona, devuelven 422.

| Endpoint | Qué devuelve | Ejemplo |
|---|---|---|
| `GET /api/eventos` | Eventos como GeoJSON, paginados (`limit` hasta 1.000 y `offset`), con un bloque `metadata`. Sin parámetros: últimas 24 horas. `start` es inclusivo y `end` exclusivo. | `curl "http://127.0.0.1:8000/api/eventos?start=2025-01-01T00:00:00Z&end=2025-02-01T00:00:00Z&min_mag=4&country_id=ESP"` |
| `GET /api/estadisticas` | Agregaciones sobre todo el conjunto filtrado: por hora UTC, por país, distribuciones de magnitud y profundidad y comparación con 2025. | `curl "http://127.0.0.1:8000/api/estadisticas?min_mag=4"` |
| `GET /api/salud` | Estado del servicio y de las dos bases de datos (`ok` o `degraded`); responde siempre 200. | `curl "http://127.0.0.1:8000/api/salud"` |

Filtros comunes: `mode` (`live` o `replay`), `start`, `end`, `min_mag`, `country_id` y
`exclude_synthetic`. Para recorrer todas las páginas de `/api/eventos` se repite la petición con
`metadata.next_offset` como `offset` hasta que sea `null`.

**Modo reproducción.** Con `mode=replay` se consulta el esquema de reproducción en lugar de los datos
reales, sin la ventana de 24 horas por defecto; `metadata.label` es `"REPRODUCCIÓN"` y ninguna
respuesta mezcla los dos esquemas. `exclude_synthetic=true` quita los casos sintéticos.

```bash
curl "http://127.0.0.1:8000/api/eventos?mode=replay&exclude_synthetic=true&limit=5"
```

**Errores.** Siempre JSON, nunca `features: []` con 200 por un fallo:

| Código | Cuándo | Cuerpo |
|---|---|---|
| 422 | Parámetro inválido | `{"error": "invalid_parameters", "detail": [{"param": "...", "message": "..."}]}` |
| 503 | Base de datos no disponible; se recupera sola al volver la base | `{"error": "database_unavailable", "detail": "..."}` |
| 500 | Error inesperado | `{"error": "internal_error", "detail": "..."}` |
| 429 | Más de 60 peticiones por minuto por visitante (solo por el túnel) | `{"error": "too_many_requests", "message": "..."}` |

`metadata.last_ingestion` es la última consulta correcta a USGS y mide la frescura de los datos.

## 7. Datos

- `data/`: ubicación de los conjuntos descargados. Está fuera de Git; la carga del catálogo
  escribe en `data/usgs/catalog/` y el productor y el consumidor lo montan en solo lectura en
  `/data`. La base guarda la huella y la ruta de cada fichero (`core.raw_payload`).
- `db/seeds/`: lotes pequeños versionados para la reproducción, montados en `/seeds`. Ver
  [db/seeds/README.md](db/seeds/README.md).
- `frontend/public/datos/paises.geojson`: catálogo Natural Earth de 177 países, del que salen
  `core.dim_country` y el cruce espacial del consumidor.

Ninguna imagen contiene conjuntos de datos: se montan al ejecutar. Las fuentes y su procedencia están
descritas en [docs/report.md](docs/report.md#fuentes-y-extracción).

### Cargar el histórico

El histórico (2025, mundial, magnitud ≥ 4, tipo terremoto) se carga a mano, una vez, con el sistema
arrancado:

```bash
docker compose run --rm catalog-loader
```

Tarda alrededor de un minuto con una conexión doméstica y deja unos 18.300 terremotos en el
esquema `core`. La orden divide el año en meses, pide primero a USGS cuántos eventos tiene cada
uno, divide el intervalo si supera el máximo de 20.000 y comprueba que cada descarga trae
exactamente lo declarado; nunca acepta una respuesta truncada. Al terminar muestra un resumen:

```text
Eventos distintos:      18302
Declarados por USGS:    18302   (recuento del periodo completo al terminar)
Diferencia:             0
```

| Código de salida | Significado |
|---|---|
| 0 | Carga completa, diferencia cero |
| 1 | Error (USGS no responde, Kafka o la base no están disponibles). Lo hecho se conserva: repetir la misma orden continúa |
| 2 | Argumentos no válidos; no se consulta USGS |
| 3 | Terminada, pero con diferencia frente al total de USGS; el resumen la detalla |

Repetir la orden no descarga de nuevo los meses ya completos ni publica nada dos veces. Para
actualizar la instantánea con las revisiones posteriores de USGS, añadir `--refresh`.

Otras opciones (todas con `docker compose run --rm catalog-loader --help`):

```bash
# Ampliación con 2026 hasta una fecha, con el mismo filtro
docker compose run --rm catalog-loader --start 2026-01-01 --end 2026-11-15

# 2024 completo, para comparar cualquier periodo de 2025 con el mismo del año anterior (spec 019)
docker compose run --rm catalog-loader --start 2024-01-01 --end 2025-01-01

# Desde la última carga correcta (menos 3 días de solape) hasta hoy a las 00:00 UTC (spec 019)
docker compose run --rm catalog-loader --since-last

# Ver qué se descargaría, sin descargar ni publicar
docker compose run --rm catalog-loader --dry-run
```

Las respuestas se guardan sin modificar en `data/usgs/catalog/`, una por intervalo, con la huella
en el nombre (`2025-01-01T000000Z_2025-02-01T000000Z_m4_earthquake_<huella>.geojson`), y un
resumen `summary-*.json` por carga. Para comprobar que un fichero no ha cambiado:

```bash
(cd data && sha256sum usgs/catalog/*.geojson)
```

y comparar con `SELECT file_path, content_sha256 FROM core.raw_payload WHERE encoding = 'file'`.
Para regenerarlos desde cero basta con borrar `data/usgs/catalog/` y repetir la carga: un
intervalo cuyo fichero falta o no coincide con su huella se vuelve a descargar.

**En Linux**, la carga escribe en `./data` con el usuario indicado en `LOADER_UID` y
`LOADER_GID` (por defecto, `root`). Para que los ficheros sean tuyos:

```bash
LOADER_UID=$(id -u) LOADER_GID=$(id -g) docker compose run --rm catalog-loader
```

o escribir esos dos valores en `.env`. En Windows y macOS con Docker Desktop no hace falta.

### Paradas de más de 24 horas

El feed solo cubre las últimas 24 horas. Si el sistema ha estado parado más tiempo, al arrancar
el productor escribe en su log un aviso con el periodo perdido y la orden exacta para
recuperarlo, y sigue con el feed:

```bash
docker compose logs producer | grep "Ingestion gap detected"
docker compose run --rm catalog-loader --gaps      # huecos pendientes y recuperados
docker compose run --rm catalog-loader --purpose gap_recovery --start <inicio> --end <fin>
```

La recuperación trae todas las magnitudes del periodo, como el feed, y no duplica nada.

### Actualización diaria automática (spec 019)

Una tarea del Programador de tareas de Windows mantiene los datos al día sin intervención. Cada
mañana, con el equipo encendido y el stack arrancado (en modo local o remoto; lo detecta sola):

1. Comprueba que Docker y los servicios están sanos. Si no lo están, termina con un mensaje que
   dice qué falta y cómo arrancarlo, y no publica nada.
2. Completa el catálogo de magnitud ≥ 4 con `catalog-loader --since-last`. Si USGS no responde,
   lo deja para el día siguiente.
3. Espera a que el consumidor termine y genera y verifica la instantánea pública (versión 2, con
   latitud, longitud y lugar).
4. La publica en el release `snapshot-v2` con GitHub CLI, cuyo token vive en el Administrador de
   credenciales de Windows, y retira las copias con fecha de más de 14 días.

Cada ejecución deja un registro sin secretos en `data/logs/daily-refresh/`. Instalación, ejecución
a mano, desinstalación y códigos de salida: [deploy/daily/README.md](deploy/daily/README.md).

### Marcas de calidad de filas antiguas

Las marcas se calculan al procesar cada mensaje. Las filas escritas antes de que existiera una
regla la reciben con `quality-reflag`, que aplica las reglas vigentes al original guardado de la
versión actual y solo **añade** marcas, sin cambiar valores ni recuentos:

```bash
docker compose run --rm consumer python -m app.reflag            # simulación
docker compose run --rm consumer python -m app.reflag --apply    # escribe
```

### Originales del feed

Cada respuesta distinta del feed se guarda comprimida en `core.raw_payload` y se borra cuando
lleva más de `RAW_PAYLOAD_RETENTION_DAYS` días (7) sin observarse. El productor purga al
arrancar y cada 24 horas; las consultas registradas no se borran nunca.

### Reproducción acelerada

```bash
docker compose run --rm replay start --start 2025-01-01 --end 2025-04-01 --min-mag 4.0 --rate 200
```

Los mensajes van a `earthquakes.replay` y el consumidor los escribe en el esquema `replay`, que
no puede modificar los datos reales de `core`. La selección sale de lo ya descargado en
`data/usgs/catalog/`; no se consulta a USGS. El procedimiento completo (pausar, reanudar,
detener, repetir y comprobar el aislamiento) está en
[Demostración con reproducción acelerada](#demostración-con-reproducción-acelerada).

### Demostración con reproducción acelerada

Sirve para ver el sistema con actividad aunque no ocurra ningún terremoto en ese momento: se
reproduce a velocidad acelerada una selección del histórico ya descargado, por el mismo camino que los
datos reales (Kafka → consumidor → PostgreSQL), pero en el esquema `replay`, sin tocar `core`. No
consulta a USGS. Los datos reproducidos se reconocen por estar en el esquema `replay` y tener
`replayed_at`; la API y el panel los etiquetan como «REPRODUCCIÓN».

**Requisitos**: el stack levantado y sano (`docker compose up --build -d`) y el catálogo de 2025 con
magnitud ≥ 4 descargado y registrado (`docker compose run --rm catalog-loader`, apartado
[Cargar el histórico](#cargar-el-histórico)). En Linux, antes de empezar:
`export LOADER_UID=$(id -u) LOADER_GID=$(id -g)` (la orden escribe sus ficheros de control en
`./data/replay/`). Todas las órdenes se lanzan desde la raíz del repositorio y no necesitan
`MSYS_NO_PATHCONV` en Git Bash.

En el texto, «terminal 1» y «terminal 2» son dos terminales abiertas en la raíz del repositorio.

**1. Ver la selección sin publicar** (terminal 1). Con enero a abril de 2025 y magnitud ≥ 4 salen
5.301 eventos:

```bash
docker compose run --rm replay select --start 2025-01-01 --end 2025-05-01 --min-mag 4.0
```

Anota el `extraction_id`: la selección queda registrada en `core.extraction` con propósito
`replay_selection`. Se rechaza, con código de salida 2, un periodo no descargado, una magnitud mínima
inferior a la del catálogo o un fichero alterado. Para limitar a una zona, `--bbox=` con
`min_lon,min_lat,max_lon,max_lat` (con el signo menos pegado: `--bbox=-125,32,-114,42`).

**2. Preparar la comprobación de aislamiento** (opcional, recomendada). El feed real escribe en `core`
por su cuenta, así que se para el productor mientras dura la comprobación y se toma una instantánea
(recuento y suma de comprobación de cada tabla de `core`):

```bash
docker compose stop producer
docker compose run --rm replay reset
docker compose run --rm replay snapshot
```

**3. Reproducir** (terminal 1). `--rate` son eventos por segundo; `--speedup 3600` añadiría un factor
sobre el tiempo original (con ambos, la cadencia nunca supera `--rate`). A 200 eventos/s, 5.301
eventos tardan unos 27 s; a 20 se alarga lo bastante para enseñar el control:

```bash
docker compose run --rm replay start --start 2025-01-01 --end 2025-05-01 --min-mag 4.0 --rate 20
```

**4. Controlarla** (terminal 2, mientras corre la 1). Solo puede haber una reproducción activa:

```bash
docker compose run --rm replay status    # estado, enviados, restantes
docker compose run --rm replay pause     # deja de publicar; el contador no avanza
docker compose run --rm replay resume    # sigue por el siguiente evento, sin saltos
docker compose run --rm replay stop      # termina; lo ya publicado se conserva
```

**5. Ver lo reproducido en la base** (cuando el consumidor esté al día):

```bash
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*), min(replayed_at), max(replayed_at) FROM replay.event_current"'
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < docs/evidence/005/sql/v2-replayed-data.sql
```

La segunda consulta muestra que todo lo reproducido está en `replay`, que cada evento conserva su
tiempo de ocurrencia original (`event_time` sigue siendo de 2025; solo `replayed_at` es de hoy) y que
`core` no recibió nada del topic de reproducción.

**6. Comprobar que `core` no cambió** (con el productor parado, paso 2):

```bash
docker compose run --rm replay compare   # "core idéntico a la instantánea", código de salida 0
```

**7. Repetir desde cero**: `reset` vacía solo las tablas de `replay` (no existe operación equivalente
en `core`), y se vuelve a lanzar el paso 3. El resultado es idéntico al de la primera vez.

```bash
docker compose run --rm replay reset
```

**8. Casos sintéticos** (primera versión, repetición exacta, revisión, versión antigua tardía y un
mensaje a cuarentena; 7 mensajes con resultado conocido):

```bash
docker compose run --rm replay reset
docker compose run --rm replay start --synthetic-only
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < docs/evidence/005/sql/v6-synthetic-cases.sql
```

Esperado: `new` 3, `duplicate` 1, `revised` 1, `stale` 1 y `quarantined` 1. Con `--synthetic` en lugar de
`--synthetic-only`, los siete mensajes se añaden al final de una selección real.

**9. Al terminar**: `docker compose start producer` para reanudar la ingesta real.

Notas:

- El consumidor puede reiniciarse a mitad de la reproducción (`docker compose restart consumer`): al
  terminar, el resultado es el mismo que sin reinicio.
- Si se crea un consumidor con un grupo nuevo, empieza por el principio del topic de reproducción
  (retención de 168 h) y repuebla `replay` con reproducciones anteriores; no afecta a `core`.
- La evidencia de cada escenario está en [docs/evidence/005/](docs/evidence/005/README.md); la
  explicación y los resultados medidos, en [docs/report.md](docs/report.md#reproducción-histórica).

## 8. Pruebas

Las pruebas se ejecutan en un contenedor dentro de la red de Compose, contra una base temporal
`observatory_test` que se crea con los mismos ficheros de `db/sql/` y se elimina al terminar:

```bash
docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db -v
docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/unit tests/contract -v
docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/query_api -v
docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/unit/test_replay_*.py -v
```

Las suites `tests/db` y `tests/query_api` comparten la base `observatory_test`: no se ejecutan a la vez.
`tests/db` cubre la secuencia de duplicados y revisiones, nulos y rangos, idempotencia con 1.000 pasadas,
privilegios, aislamiento de la reproducción y procedencia; `tests/query_api` comprueba el contrato de la
API (códigos, cabeceras, CORS y documentación). El panel tiene sus propias pruebas (`npm test` en
`frontend/`, apartado 10). Los resultados esperados y observados de las pruebas con el sistema real están
en [docs/evidence/](docs/evidence/).

## 9. Límites tecnológicos

El proyecto usa únicamente el stack aprobado: Python, Kafka, PostgreSQL, FastAPI, Docker
Compose, Angular y Leaflet. No usa PostGIS, Spark, Flink ni Kubernetes: el cruce espacial se
hace en Python con GeoPandas.

Tampoco usa servidores en la nube, con **una sola excepción opcional**: el modo de base de datos
remota puede alojar PostgreSQL en una máquina virtual que hace de bastión. Productor, Kafka,
consumidor, API y panel siguen ejecutándose en el equipo local, y el modo local sigue siendo el
predeterminado y reproducible con `docker compose up --build -d`.

## 10. Panel Angular y publicación en Netlify

El panel (`frontend/`) lee solo la API y se publica en Netlify; el backend se queda en un equipo local
y se expone con un túnel. Su configuración está en `frontend/public/config.json`. El panel muestra solo
datos de la API, en modo real o de reproducción, y la reproducción lleva la etiqueta «REPRODUCCIÓN» en
todas las vistas.

### Procedimiento

1. **Levantar el stack.**

   ```bash
   docker compose up --build -d
   curl -s http://127.0.0.1:8000/api/salud
   ```

2. **Levantar el túnel.** Con `NGROK_AUTHTOKEN` y `NGROK_DOMAIN` en `.env`, el servicio opcional de
   Compose sirve (ver [apartado 5](#5-túnel-para-el-panel-publicado)):

   ```bash
   docker compose --profile tunnel up -d
   ```

   Alternativa: ngrok como agente en el equipo, apuntando a la API:

   ```bash
   ngrok http 8000 --domain=TU-DOMINIO.ngrok-free.app
   ```

   Comprobar el túnel desde fuera:

   ```bash
   curl -s "https://TU-DOMINIO.ngrok-free.app/api/salud" -H "ngrok-skip-browser-warning: 1"
   ```

3. **Fijar la URL en `frontend/public/config.json` antes de compilar.** Copiar la URL HTTPS del túnel
   en `apiUrl`, sin `/api` al final (el panel añade las rutas). Campos:

   | Campo | Valor de ejemplo | Uso |
   |---|---|---|
   | `mode` | `live` o `replay` | Modo inicial; se puede cambiar en el panel |
   | `apiUrl` | `https://TU-DOMINIO.ngrok-free.app` | Base de la API, sin `/api` |
   | `refreshMs` | `60000` | Intervalo de refresco; el mínimo admitido es 5000 ms |
   | `requestTimeoutMs` | `15000` | Tiempo máximo de cada petición |
   | `staleAfterMs` | `900000` | A partir de esta antigüedad la lectura se marca como desactualizada |
   | `skipNgrokWarning` | `true` | Envía `ngrok-skip-browser-warning` para saltar la página intermedia de ngrok |

4. **Autorizar el origen de Netlify en CORS.** En `.env`, `CORS_ORIGINS` debe contener el origen
   exacto del sitio (esquema y host, sin barra final) más el de desarrollo, sin comodines:

   ```
   CORS_ORIGINS=https://TU-SITIO.netlify.app,http://localhost:4200
   ```

   Después, recrear la API para que lea el cambio: `docker compose up -d api`. `docker compose restart`
   no vuelve a leer `.env`. CORS no es autenticación: la API es de solo lectura y no expone nada
   que no sea público.

5. **Instalar, probar y arrancar en local.** Node 22.12 o 24 (ver `engines` en `package.json`):

   ```bash
   cd frontend
   npm ci
   npm test
   npm start
   ```

   `npm ci` instala las versiones fijadas en `package-lock.json`. El panel queda en
   `http://localhost:4200`.

6. **Compilar y publicar en Netlify.** `netlify.toml` ya define la base `frontend`, el comando
   `npm run build` y la publicación de `dist/observatorio/browser`. Netlify compila desde el
   repositorio, así que la URL de `config.json` debe estar en la rama que se despliega (la URL no es
   secreta; el authtoken sí, y no debe estar nunca).

7. **Comprobar desde otro dispositivo.** Abrir la URL de Netlify en un móvil con datos, fuera de la
   red del equipo. Debe cargar el mapa y la tabla, y mostrar el estado de frescura con la hora de la
   última ingesta.

8. **Si cambia la URL del túnel.** La URL queda compilada en el panel: no basta con reiniciar. Actualizar
   `apiUrl` en `config.json`, repetir `npm run build` y publicar de nuevo en Netlify. Si cambia el
   origen de Netlify, actualizar `CORS_ORIGINS` y recrear la API (paso 4).

Con el túnel cerrado, el panel muestra un aviso de backend inaccesible con la última lectura y su hora,
sin perder los eventos ya cargados; al reabrirlo, vuelve a «Datos al día» en el siguiente refresco, sin
recargar la página.
