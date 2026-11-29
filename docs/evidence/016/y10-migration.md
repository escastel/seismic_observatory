# Traslado de los datos a la máquina remota (Y10, spec 016) — SUPERADO

- Observado (UTC): 2026-11-28, ~23:46Z
- Rama: `016-remote-db-notebook` (sin commit)
- Estado: **completado** el 2026-11-29 a las ~00:25 UTC, tras resolver una divergencia de
  identidades entre los dos equipos que bloqueó el primer intento (queda documentada abajo porque
  es el fallo más probable al repetir este procedimiento en otra máquina).

## Paso 1 · Recuentos de referencia de la base local

Consulta exacta (no estimada) por tabla de los dos esquemas, con el stack en modo local:

| Tabla | Filas |
|---|---:|
| `core.dim_country` | 177 |
| `core.dim_date` | 49.673 |
| `core.event_current` | 35.713 |
| `core.event_version` | 36.454 |
| `core.excluded_event` | 23 |
| `core.extraction` | 2.545 |
| `core.message_log` | 36.490 |
| `core.publish_state` | 34.700 |
| `core.quarantine` | 18 |
| `core.raw_payload` | 334 |
| `replay.event_current` | 3 |
| `replay.event_version` | 5 |
| `replay.excluded_event` | 0 |
| `replay.message_log` | 7 |
| `replay.publish_state` | 0 |
| `replay.quarantine` | 1 |

## Paso 2 · Volcado (modo local) — SUPERADO

```text
MSYS_NO_PATHCONV=1 docker compose --profile tools run --rm db-migrate \
  pg_dump -Fd -j 4 -f /backups/observatory
```

Resultado: código de salida 0; `backups/observatory/` con 17 ficheros y 14 MB. `git status` no lo
ve (`backups/` está en `.gitignore`).

**Corrección para el traslado definitivo**: el volcado se hizo con el productor y el consumidor en
marcha, así que la base local siguió creciendo (minutos después ya tenía 35.714 eventos frente a
los 35.713 del recuento de referencia). Para que la comparación de Y10 sea exacta hay que **parar
antes los servicios que escriben** (`docker compose stop producer consumer`), tomar los recuentos,
volcar y solo entonces restaurar. El quickstart se corrige en ese sentido.

## Paso 3 · Restauración (modo remoto) — BLOQUEADA

```text
pg_restore: error: connection to server at "db-tunnel" (172.19.0.2), port 5432 failed:
FATAL:  password authentication failed for user "observatorio"
```

Diagnóstico, hecho con `--env-file .env` para que Docker lea las credenciales sin que ningún valor
se imprima:

| Identidad probada a través del túnel | Resultado |
|---|---|
| `observatory_reader` con `DB_READER_PASSWORD` del equipo | `password authentication failed` |
| Propietario (`POSTGRES_USER`) con `POSTGRES_PASSWORD` del equipo | `password authentication failed` |

El túnel está `healthy` y transporta la conexión hasta PostgreSQL (el servidor **responde**, y es
él quien rechaza la autenticación). Lo que no coincide son las identidades:

1. El propietario del equipo se llama `observatorio`; la máquina remota se inicializó con el valor
   de `.env.example`, `observatory`, según la propia guía de montaje de la autora
   (`cp .env.example .env` y cambiar solo las contraseñas). Lo mismo le ocurre al **nombre de la
   base de datos**.
2. Las contraseñas de los roles tampoco coinciden, tampoco la del lector.

Esto no se arregla desde el equipo: las credenciales y los nombres quedaron grabados en el volumen
de la máquina remota al inicializarlo, así que cambiar su `.env` no renombra el rol ni la base.

## Qué hace falta para desbloquearlo

En la máquina remota, igualar `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`,
`DB_WRITER_PASSWORD` y `DB_READER_PASSWORD` a los del `.env` del equipo y **reinicializar su
volumen**, que hoy solo contiene el modelo vacío y el catálogo de países (el traslado lo repone
todo). Es una orden destructiva (`down -v`) y la ejecuta la autora en su máquina; está escrita en
el quickstart de la spec.

No basta con igualar solo las contraseñas: el **nombre de la base** y los **nombres de los roles**
tienen que coincidir también, porque `POSTGRES_DB` es la misma variable para los dos modos y la
usan el productor, el consumidor, la API y el cuaderno.

### Cómo se resolvió, y dos trampas que conviene conocer

1. **Editar el `.env` de la máquina remota no cambia nada por sí solo.** PostgreSQL usa
   `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` **únicamente al inicializar el volumen**:
   en un volumen que ya existe, cambiar esas variables no renombra la base ni el rol ni cambia la
   contraseña, y el síntoma sigue siendo el mismo `password authentication failed`. Hizo falta
   `down -v` y volver a arrancar.
2. **Comparar contraseñas sin verlas.** Para localizar cuál de las cinco variables no coincidía se
   usó una huella con sal de cada valor (`sha256` de `obs016:<valor>`, 12 caracteres) en los dos
   equipos, más la longitud y la huella del valor normalizado (sin comillas ni espacios). Eso
   distinguió «valor realmente distinto» de «mismo valor con comillas o un espacio de más», sin
   que ninguna contraseña apareciera en pantalla. Resultado: coincidían `POSTGRES_USER`,
   `POSTGRES_DB` y `POSTGRES_PASSWORD`, y diferían `DB_WRITER_PASSWORD` y `DB_READER_PASSWORD`.
   Una huella idéntica a la de la medición anterior sirvió además para detectar que una edición no
   se había guardado.

## Paso 3 (repetido) · Restauración — SUPERADO

Con las cinco variables iguales y el volumen de la máquina remota reinicializado, los tres roles
entran a través del túnel:

```text
observatory_reader   observatory_reader
observatory_writer   observatory_writer
propietario          observatorio
```

Volcado nuevo con el productor y el consumidor **parados**, para que los recuentos sean
comparables (17 ficheros, 15 MB), y restauración a través del túnel **sin un solo mensaje de
error**.

## Paso 4 · Comprobación del traslado — SUPERADO

Recuentos exactos por tabla en origen (base local) y destino (máquina remota), comparados con
`diff`:

```text
COINCIDEN los 16 recuentos, tabla por tabla
```

| Tabla | Origen y destino |
|---|---:|
| `core.dim_country` | 177 |
| `core.dim_date` | 49.673 |
| `core.event_current` | 35.719 |
| `core.event_version` | 36.483 |
| `core.excluded_event` | 23 |
| `core.extraction` | 2.581 |
| `core.message_log` | 36.519 |
| `core.publish_state` | 34.706 |
| `core.quarantine` | 18 |
| `core.raw_payload` | 345 |
| `replay.event_current` | 3 |
| `replay.event_version` | 5 |
| `replay.excluded_event` | 0 |
| `replay.message_log` | 7 |
| `replay.publish_state` | 0 |
| `replay.quarantine` | 1 |

**Repetibilidad**: ejecutada la restauración una segunda vez sobre la base ya poblada, terminó sin
errores y los 16 recuentos quedaron idénticos. `--clean --if-exists` no duplica filas.

**Privilegios preservados**: después del traslado, `observatory_reader` lee y no puede escribir
(comprobado desde el cuaderno contra la base remota, ver [y11-notebook.md](y11-notebook.md)), y
`observatory_writer` sigue escribiendo, porque el productor y el consumidor siguen ingiriendo
contra la máquina remota (ver [y5-y7-remote-stack.md](y5-y7-remote-stack.md)).
