# Contrato: servicio de cuadernos y cuaderno de ejemplo

**Feature**: `016-remote-db-notebook` | **Fecha**: 2026-11-28

Define el servicio `jupyter` y qué tiene que hacer el cuaderno de ejemplo. Se comprueba en los
escenarios Y11 a Y13 del quickstart.

## Servicio `jupyter`

| Aspecto | Valor |
|---|---|
| Perfil | `notebook` (no arranca con `docker compose up`) |
| Imagen | propia, construida de `jupyter/Dockerfile` sobre `python:3.11.10-slim-bookworm` |
| Dependencias | `jupyterlab`, `psycopg[binary]==3.2.3`, `pandas`, `matplotlib`, fijadas en `jupyter/requirements.txt` con `pip-compile` |
| Puerto publicado | `127.0.0.1:8888:8888` — **solo** el bucle local del equipo |
| Autenticación | token desde `JUPYTER_TOKEN`; sin token utilizable, el servicio no sirve nada |
| Usuario | `observatory`, uid 10001, sin privilegios |
| Rol de base de datos | `observatory_reader` (**solo lectura**) |
| Variables | `DB_HOST` (del modo: `postgres` o `db-tunnel`), `DB_PORT`, `POSTGRES_DB`, `DB_READER_PASSWORD`, `JUPYTER_TOKEN` |
| Montajes | `./notebooks` en lectura y escritura (los cuadernos se editan) |
| Salud | conexión al 8888 dentro del contenedor (principio I: todo servicio declara comprobación de salud), 15 s de intervalo, 3 reintentos, `start_period` 20 s |
| Red | `observatorio` |
| Dependencias de arranque | modo local: `postgres` sano; modo remoto: `db-tunnel` sano |

### Órdenes

| Qué | Orden |
|---|---|
| Cuaderno en modo local | `docker compose --profile notebook up --build -d jupyter` |
| Cuaderno en modo remoto | `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter` |
| Dirección | `http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>` |

### Lo que el servicio NO hace

- No se publica en `0.0.0.0` del equipo ni se expone por ngrok.
- No se conecta con el rol de escritura ni con el propietario de la base.
- No escribe en la base de datos: cualquier intento lo rechaza PostgreSQL por privilegios.
- No arranca con la orden normal de arranque del stack.

**Matiz documentado**: dentro del contenedor el servidor escucha en `0.0.0.0` porque el reenvío de
Docker no llega por el bucle local del contenedor (research R9). La garantía de que el equipo no lo
ofrece a la red la da la publicación `127.0.0.1:8888:8888`, y eso es lo que mide el escenario Y12.

## Cuaderno de ejemplo: `notebooks/01-current-state.ipynb`

Texto y títulos en **español**; identificadores y nombres de fichero en inglés.

### Celdas, en orden

1. **Presentación** (Markdown): qué es el cuaderno, que los datos son de USGS procesados por el
   proyecto, que son descriptivos y **no** una predicción ni una evaluación de riesgo, y que la
   conexión es de solo lectura.
2. **Conexión** (código): lee `DB_HOST`, `DB_PORT`, `POSTGRES_DB` y `DB_READER_PASSWORD` del
   entorno con `os.environ`, se conecta con `psycopg` y muestra **a qué servidor** se ha conectado
   y en qué modo (local o a través del túnel), sin imprimir la contraseña. Si falta una variable o
   la base no responde, el mensaje de error dice qué pasa; **nunca** se presenta una tabla vacía
   como resultado válido.
3. **Estado actual** (código): consulta `core.event_current` —la tabla de estado actual, principio
   VII— y muestra el total de eventos, cuántos tienen magnitud o profundidad sin valor y la última
   ocurrencia e ingesta. Los nulos se cuentan aparte, nunca se rellenan con cero.
4. **Tabla** (código): eventos por país de los datos reales, con los sin país asignado como
   categoría propia («Sin país asignado», principio IV), con el periodo y los filtros escritos en
   la salida.
5. **Gráfico** (código): un gráfico sencillo con `matplotlib` —distribución de magnitudes o
   eventos por día— con título, unidades y el número de registros sin valor indicados.
6. **Comprobación de solo lectura** (código): intenta una escritura y **espera** el rechazo por
   privilegios, mostrándolo como resultado correcto de la comprobación, no como un fallo.
7. **Reproducción** (código y Markdown): si se consulta el esquema `replay`, la salida va
   encabezada por **«REPRODUCCIÓN»** y una nota de que esos datos no se mezclan con los reales
   (principio VI). Si no hay datos de reproducción, lo dice.

### Reglas del cuaderno

- **Sin contraseñas, tokens, direcciones ni identidades reales** en el código ni en la salida
  guardada (FR-021).
- Toda consulta declara periodo, filtros, unidad y registros sin valor (principio VII).
- Los recuentos se calculan con SQL desde el estado actual, no con contadores propios.
- Se guarda con la salida limpia de cualquier dato de configuración.
