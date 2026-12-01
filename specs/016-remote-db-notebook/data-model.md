# Modelo de datos: sin cambios de esquema

**Feature**: `016-remote-db-notebook` | **Fecha**: 2026-11-28

Esta feature **no modifica el modelo de datos**: ni tablas, ni columnas, ni índices, ni funciones,
ni roles. Los esquemas `core` y `replay`, los roles `observatory_writer` y `observatory_reader` y
todo lo que describen `specs/002-platform-data-model` y el diccionario de datos de
`docs/report.md` siguen igual. Lo único que cambia es **dónde vive el servidor** y **quién se
conecta a él y con qué identidad**.

Lo que esta feature sí modela es la configuración: identidades, secretos y variables.

## Quién se conecta, con qué rol y desde dónde

| Quien se conecta | Rol de base de datos | Privilegios | Modo local | Modo remoto |
|---|---|---|---|---|
| `producer` | `observatory_writer` | lectura y escritura de filas, sin DDL | `postgres:5432` | `db-tunnel:5432` |
| `consumer` | `observatory_writer` | ídem | `postgres:5432` | `db-tunnel:5432` |
| `catalog-loader`, `replay`, `quality-reprocess` | `observatory_writer` | ídem | `postgres:5432` | `db-tunnel:5432` |
| `api` | `observatory_reader` | **solo lectura** | `postgres:5432` | `db-tunnel:5432` |
| `jupyter` | `observatory_reader` | **solo lectura** | `postgres:5432` | `db-tunnel:5432` |
| `db-migrate` | propietario (`POSTGRES_USER`) | volcado y restauración | `postgres:5432` | `db-tunnel:5432` |
| `tests` | propietario | crea y borra `observatory_test` | `postgres:5432` | **no se usa** (research R10) |

No se crea ningún rol nuevo. El cuaderno usa el mismo rol de solo lectura que la API, así que la
garantía de que no puede escribir es la que ya comprueba `tests/db/test_roles.py`.

## Identidades del sistema operativo

| Identidad | Dónde | Para qué | Límites |
|---|---|---|---|
| Cuenta de administración | máquina remota | montar y mantener la máquina | **no aparece en el repositorio**; la usa la autora a mano |
| `tunnel` | máquina remota | único acceso del stack | sin intérprete de órdenes; solo puede reenviar `127.0.0.1:5432`; sin sesión interactiva ni ejecución de órdenes |
| `tunnel` (uid 10001) | contenedor `db-tunnel` | ejecutar autossh | usuario sin privilegios; no es root |
| `observatory` (uid 10001) | contenedor `jupyter` | ejecutar JupyterLab | usuario sin privilegios |

## Variables de entorno

Nuevas. Ninguna variable existente cambia de nombre (FR-015).

| Variable | Valor por defecto | Obligatoria en modo local | Qué es |
|---|---|---|---|
| `DB_TUNNEL_HOST` | — | no | Dirección o nombre DNS de la máquina remota. Sin valor real en `.env.example`. |
| `DB_TUNNEL_PORT` | `22` | no | Puerto SSH de la máquina remota. |
| `DB_TUNNEL_USER` | `tunnel` | no | Cuenta sin shell del túnel. |
| `DB_TUNNEL_KEY` | `./secrets/db_tunnel_key` | no | Ruta de la clave privada en el equipo, para no depender de una ubicación fija. |
| `DB_TUNNEL_KNOWN_HOSTS` | `./secrets/db_tunnel_known_hosts` | no | Ruta del `known_hosts` fijado. |
| `DB_TUNNEL_ALIVE_INTERVAL` | `30` | no | Segundos entre mensajes de mantenimiento de SSH. |
| `DB_TUNNEL_ALIVE_COUNT` | `3` | no | Mensajes sin respuesta antes de dar la conexión por perdida. |
| `JUPYTER_TOKEN` | — | no | Token del cuaderno. Sin él, el servicio no arranca de forma utilizable. |

En modo remoto, `DB_HOST` **no se toma de `.env`**: lo fija el propio overlay con el valor
`db-tunnel`. Así cambiar de modo no obliga a editar `.env` (FR-010) y es imposible arrancar en modo
remoto apuntando por descuido a la base local.

Variables existentes que se reutilizan sin cambios: `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `DB_WRITER_PASSWORD`, `DB_READER_PASSWORD`, `DB_HOST`, `DB_PORT`.

## Secretos y ficheros no versionados

| Fichero | Contenido | Estado en Git |
|---|---|---|
| `.env` | contraseñas, token del cuaderno, dirección y cuenta de la máquina remota | ignorado |
| `secrets/db_tunnel_key` | clave privada del túnel | ignorado (`secrets/`) |
| `secrets/db_tunnel_key.pub` | clave pública, autorizada en la máquina remota | ignorado |
| `secrets/db_tunnel_known_hosts` | huella fijada de la máquina remota | ignorado |
| `backups/` | volcados de `pg_dump` del traslado | **se añade** a `.gitignore` |
| `notebooks/.ipynb_checkpoints/` | copias automáticas del cuaderno | ya ignorado |

El cuaderno se guarda **sin salida** de las celdas que muestren configuración, y en ningún caso con
contraseñas, tokens ni direcciones reales (FR-021).

## Estados del túnel

El servicio `db-tunnel` tiene tres estados observables, y de ellos depende el arranque del resto:

| Estado | Cuándo | Qué hacen los demás servicios |
|---|---|---|
| `starting` | copiando secretos y estableciendo la sesión | esperan (`depends_on: service_healthy`) |
| `healthy` | `pg_isready` responde **a través** del túnel | arrancan |
| `unhealthy` | reenvío imposible, huella que no coincide, clave rechazada o máquina inalcanzable | no arrancan; si ya estaban en marcha, se comportan como ante una base caída (reintentos, offset sin avanzar, error explícito de la API) |
