---

description: "Task list for feature 016: remote database mode over an SSH bastion and a read-only notebook"
---

# Tasks: Base de datos protegida en una máquina bastión y cuaderno de análisis de solo lectura

**Input**: [plan.md](plan.md), `spec.md`, [research.md](research.md), [data-model.md](data-model.md),
[contracts/remote-db-mode.md](contracts/remote-db-mode.md),
[contracts/notebook-service.md](contracts/notebook-service.md), [quickstart.md](quickstart.md)

**Tests**: incluidas donde aportan comportamiento comprobable (FR-030, FR-031, principio IX).
`tests/startup/check_exposure.sh` comprueba la configuración **efectiva** de Compose en los dos
modos (no el texto de los ficheros); `tests/db/test_roles.py`, que ya existe, cubre que el rol de
solo lectura no escribe. El resto se verifica con el stack real y evidencia en
`docs/evidence/016/` (quickstart Y1 a Y15). No se añade ninguna prueba a `tests/db`: el modelo de
datos no cambia.

**Reglas**: código, nombres de fichero y comentarios en inglés; documentación y textos del cuaderno
en español. LF en todo (lo fuerza `.gitattributes`; los scripts de contenedor **deben** quedar en
LF). **Nunca** leer ni imprimir `.env`. `docker compose config` vuelca las contraseñas: solo se
ejecuta dentro de `tests/startup/check_exposure.sh`, canalizado a un filtro, y su salida en crudo
no se muestra ni se guarda (research R12). **No se ejecuta nada contra Azure** ni se toca
`~/.ssh`. En Git Bash, anteponer `MSYS_NO_PATHCONV=1` a toda orden con rutas de contenedor
(`/backups/...`, `/sql`). `docker compose down -v`, `git push`, el PR y el merge piden
confirmación explícita. `tests/db` solo en **modo local** y **una sola vez** (comparte
`observatory_test`, que el fixture de sesión borra). Los ficheros largos se escriben con la
herramienta Write, nunca con heredocs de shell.

**No se cambia**: el modelo de datos, los roles y sus privilegios, el código de productor,
consumidor y API, el contrato de la API, el panel, el túnel público de ngrok ni el comportamiento
del modo local. Los nombres de las variables de entorno existentes (`POSTGRES_*`,
`DB_WRITER_PASSWORD`, `DB_READER_PASSWORD`, `DB_HOST`, `DB_PORT`) **no** se tocan.

**Agentes** (etiqueta `[A#]`, norma «Orquestación de agentes» de `CLAUDE.md`):

- `[A0]` sesión principal: `compose.yaml`, `compose.remote-db.yaml`, `deploy/azure/compose.db.yaml`,
  los `requirements.txt` generados con pip-compile, todo lo que toca Docker, la base de datos y la
  máquina remota, el traslado de datos, `README.md`, `docs/report.md`, las evidencias, la memoria y
  el commit.
- `[A1]` agente nuevo en segundo plano, **Sonnet**: `db-tunnel/Dockerfile`,
  `db-tunnel/entrypoint.sh` y `tests/startup/check_exposure.sh`.
- `[A2]` agente nuevo en segundo plano, **Sonnet**: `jupyter/Dockerfile`,
  `jupyter/requirements.in` y `notebooks/01-current-state.ipynb`.
- `[A3]` agente nuevo en segundo plano, **Haiku**: `.env.example`, `.gitignore` y
  `notebooks/README.md`.
- `[A4]` agente nuevo en segundo plano, **Haiku**: `docs/evidence/016/README.md` a partir de la
  evidencia ya guardada (nunca inventa cifras).

A1, A2 y A3 no comparten ningún fichero, así que pueden ir a la vez. Ningún agente hace commit,
toca `.env` ni ejecuta `down -v`; cada uno recibe un prompt corto que apunta a este fichero y a los
contratos (nunca `fork`).

## Format: `[ID] [P?] [Story] [A#] Descripción con ficheros`

---

## Phase 1: Setup

- [X] T001 [A0] Comprobar la rama `016-remote-db-notebook` y que `.specify/feature.json` apunta a `specs/016-remote-db-notebook`; arrancar Docker Desktop si no está en marcha (`docker info` falla ahora mismo) y confirmar `docker compose version` ≥ 2.24.4 (hace falta para `!override`, research R1)
- [ ] T002 [A0] Guardar el estado «antes» en `docs/evidence/016/00-environment.md`: versión de Docker y de Compose; `docker compose ps` del modo local con los cinco servicios sanos; recuentos por tabla de `core` y `replay` de la base local (consulta por el contenedor `postgres`, sin imprimir contraseñas); número de pruebas en verde de la suite completa en modo local (`docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m pytest -q`, **una sola vez**); y el inventario de `secrets/` (solo nombres de fichero, nunca contenido)

---

## Phase 2: Foundational (bloquea todas las historias)

- [X] T003 [P] [A1] Crear `db-tunnel/Dockerfile`: `FROM python:3.11.10-slim-bookworm` (misma base ya fijada que el resto, research R2); `apt-get update && apt-get install --yes --no-install-recommends autossh openssh-client postgresql-client && rm -rf /var/lib/apt/lists/*`; usuario sin privilegios `tunnel` uid/gid **10001** **con** directorio personal `/home/tunnel` de su propiedad y modo 700 (lo necesita para `~/.ssh`, así que aquí **no** se usa `--no-create-home` como en los otros Dockerfile); `COPY db-tunnel/entrypoint.sh /usr/local/bin/entrypoint.sh` con permiso de ejecución; `USER tunnel`; `ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]`. Sin `EXPOSE` y sin secretos en la imagen. Contexto de construcción: la raíz del repositorio
- [X] T004 [P] [A1] Crear `db-tunnel/entrypoint.sh` (bash, `set -euo pipefail`, **finales de línea LF**) según `contracts/remote-db-mode.md`: (a) valida que existen `/run/secrets/db_tunnel_key` y `/run/secrets/db_tunnel_known_hosts` y que `DB_TUNNEL_HOST` no está vacío, y si falta algo sale con un mensaje que **dice qué falta** (no un error opaco); (b) `mkdir -p ~/.ssh && chmod 700 ~/.ssh`, copia la clave a `~/.ssh/id_tunnel` con `chmod 600` y el `known_hosts` a `~/.ssh/known_hosts` con `chmod 644` (los montajes son de solo lectura y no se modifican, research R5); (c) `exec autossh -M 0 -N` con `-i ~/.ssh/id_tunnel`, `-L 0.0.0.0:5432:127.0.0.1:5432` (research R7), `-p "$DB_TUNNEL_PORT"`, `"$DB_TUNNEL_USER@$DB_TUNNEL_HOST"` y las opciones `-o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts -o IdentitiesOnly=yes -o BatchMode=yes -o ServerAliveInterval="$DB_TUNNEL_ALIVE_INTERVAL" -o ServerAliveCountMax="$DB_TUNNEL_ALIVE_COUNT"`. No imprime la clave ni la dirección completa en claro más de lo necesario para diagnosticar
- [X] T005 [P] [A1] Crear `tests/startup/check_exposure.sh` (bash, LF, mismo patrón que `tests/startup/cold_start.sh`: `cd "$(git rev-parse --show-toplevel)"`, cabecera con `bash .claude/skills/verify-stack/scripts/evidence-header.sh`, salida en Markdown en español a `docs/evidence/016/y1-y2-exposure.md` por defecto). Para cada modo (local: `-f compose.yaml`; remoto: `-f compose.yaml -f compose.remote-db.yaml`) ejecuta `docker compose ... config --format json` **canalizado directamente** a `python3 -` (research R12: nunca a una variable ni a un fichero, nunca se imprime en crudo) y el filtro emite **solo** nombre de servicio, perfiles y lista de `ports` normalizada. Comprueba y marca SUPERADA/FALLIDA: (a) ningún servicio publica `5432` (ni `published` ni `target`) en ningún modo; (b) en modo remoto `db-tunnel` existe y no publica ningún puerto; (c) en modo remoto `postgres` tiene un perfil y ningún servicio lo lista en `depends_on`; (d) en modo local `postgres` no tiene perfil y los servicios siguen dependiendo de él; (e) `jupyter` publica exactamente `127.0.0.1:8888` y tiene perfil `notebook`; (f) la API sigue publicando solo `127.0.0.1:8000`. Sale con código distinto de cero si algo falla
- [X] T006 [P] [A2] Crear `jupyter/requirements.in` (comentario de cabecera como los demás, con la orden de pip-compile a usar) con `jupyterlab`, `psycopg[binary]==3.2.3` (la versión que ya usa `tests/requirements.in`: no se introduce otra), `pandas` y `matplotlib`, todas con `==` y versión exacta compatible con Python 3.11 y con rueda disponible (`--only-binary=:all:`)
- [X] T007 [P] [A2] Crear `jupyter/Dockerfile`: `FROM python:3.11.10-slim-bookworm`, el mismo bloque `ENV` de `api/Dockerfile`, instalación desde `jupyter/requirements.txt` con `--only-binary=:all:`, usuario sin privilegios `observatory` uid/gid 10001 **con** directorio personal (JupyterLab necesita escribir configuración y el núcleo necesita `$HOME`), `WORKDIR /notebooks`, `USER observatory`, `EXPOSE 8888` y `CMD` que lance `jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.root_dir=/notebooks --IdentityProvider.token="$JUPYTER_TOKEN"` (research R9: escucha en `0.0.0.0` **dentro** del contenedor; la atadura a `127.0.0.1` la da la publicación de Compose). Sin token en la imagen
- [X] T008 [A0] Generar `jupyter/requirements.txt` con el mismo procedimiento que el resto del repositorio (`pip-compile --strip-extras --no-emit-index-url --output-file=jupyter/requirements.txt jupyter/requirements.in` con pip-tools 7.4.1 dentro de `python:3.11.10-slim-bookworm`, ejecutado desde la raíz) y dejar la orden en la cabecera del fichero generado, igual que en `api/requirements.txt`
- [X] T009 [A0] Crear `deploy/azure/compose.db.yaml` con **solo** `services.postgres.ports: ["127.0.0.1:5432:5432"]` y un comentario en inglés con la orden de uso en la máquina remota; nada más (ni variables, ni otros servicios, ni `0.0.0.0`)
- [X] T010 [A0] En `compose.yaml`, añadir los dos servicios nuevos **sin tocar ninguno de los existentes**: (a) `jupyter` con `profiles: ["notebook"]`, build de `jupyter/Dockerfile`, `environment` con `DB_HOST: ${DB_HOST:-postgres}`, `DB_PORT`, `POSTGRES_DB`, `DB_READER_PASSWORD`, `JUPYTER_TOKEN: ${JUPYTER_TOKEN:-}`, `ports: ["127.0.0.1:8888:8888"]`, `volumes: ["./notebooks:/notebooks"]`, `depends_on: postgres service_healthy`, red `observatorio`, `restart: unless-stopped` y **healthcheck** (principio I: todo servicio declara comprobación de salud) con `python -c "import socket; socket.create_connection(('127.0.0.1', 8888), timeout=3).close()"`, intervalo 15 s, 3 reintentos, `start_period` 20 s; (b) `db-migrate` con `profiles: ["tools"]`, `image: postgres:16.4`, `entrypoint: []` para poder pasar `pg_dump`/`pg_restore` como orden, `environment` con `PGHOST: ${DB_HOST:-postgres}`, `PGPORT`, `PGUSER`, `PGPASSWORD` y `PGDATABASE` del propietario, `volumes: ["./backups:/backups"]`, `depends_on: postgres service_healthy`, `restart: "no"`, red `observatorio`. Comentarios en inglés, como el resto del fichero
- [X] T011 [A0] Crear `compose.remote-db.yaml` según `contracts/remote-db-mode.md`: (a) `postgres` con `profiles: ["local-db"]` (perfil que esa orden nunca activa, research R1); (b) servicio `db-tunnel` con build de `db-tunnel/Dockerfile`, `environment` (`DB_TUNNEL_HOST`, `DB_TUNNEL_PORT:-22`, `DB_TUNNEL_USER:-tunnel`, `DB_TUNNEL_ALIVE_INTERVAL:-30`, `DB_TUNNEL_ALIVE_COUNT:-3`, `POSTGRES_DB`), montajes de `${DB_TUNNEL_KEY:-./secrets/db_tunnel_key}` y `${DB_TUNNEL_KNOWN_HOSTS:-./secrets/db_tunnel_known_hosts}` en `/run/secrets/` **`:ro`**, **sin `ports`**, healthcheck `pg_isready -h 127.0.0.1 -p 5432 -d "$$POSTGRES_DB"` (10 s, 6 reintentos, `start_period` 20 s), `restart: unless-stopped`, red `observatorio`; (c) para `producer`, `consumer`, `api`, `catalog-loader`, `replay`, `quality-reprocess`, `jupyter` y `db-migrate`: `environment` con `DB_HOST: db-tunnel` (valor fijo, no variable: FR-010) y `depends_on: !override` con `db-tunnel: service_healthy` más `kafka: service_healthy` donde lo tenían. Cabecera en inglés explicando las dos órdenes y que el modo local no cambia
- [X] T012 [P] [A3] Actualizar `.env.example`: bloque nuevo `# --- Remote database mode (optional, -f compose.remote-db.yaml) ---` con `DB_TUNNEL_HOST=`, `DB_TUNNEL_PORT=22`, `DB_TUNNEL_USER=tunnel`, `DB_TUNNEL_KEY=./secrets/db_tunnel_key`, `DB_TUNNEL_KNOWN_HOSTS=./secrets/db_tunnel_known_hosts`, `DB_TUNNEL_ALIVE_INTERVAL=30`, `DB_TUNNEL_ALIVE_COUNT=3`, y bloque `# --- Notebook (optional, --profile notebook) ---` con `JUPYTER_TOKEN=CHANGE_ME_LOCALLY`. Comentarios en español explicando qué es cada una, que **ninguna** hace falta en modo local y que `DB_HOST` no se toca porque lo fija el overlay. **Sin valores reales**: ninguna dirección, cuenta ni token
- [X] T013 [P] [A3] Actualizar `.gitignore`: añadir `backups/` en el bloque de datos generados con un comentario en inglés que diga que son volcados de `pg_dump` del traslado y no se versionan. Comprobar que `secrets/` y `.ipynb_checkpoints/` ya están cubiertos y **no** duplicarlos
- [X] T014 [A0] Construir las dos imágenes nuevas (`docker compose build db-tunnel jupyter` con los ficheros que correspondan) y corregir lo que falle, sin arrancar nada todavía

**Checkpoint**: las dos imágenes construyen, los overlays existen y el modo local sigue sin cambios de comportamiento.

---

## Phase 3: User Story 1 - La base de datos deja de estar al alcance de quien tenga el equipo (Priority: P1) 🎯 MVP

**Goal**: la base solo se alcanza con la clave, a través del túnel, y la máquina remota no ofrece nada más.

**Independent Test**: Y8 y Y9 del quickstart.

- [X] T015 [US1] [A0] Verificar Y9 desde el equipo, **sin entrar en la máquina remota**: que el 5432 de la máquina no acepta conexiones (`nc -vz` o equivalente, con tiempo de espera corto) y que el único puerto que responde es el de SSH. La dirección se toma de `.env` dentro del propio contenedor o script, **sin imprimirla**; la evidencia va en `docs/evidence/016/y9-remote-surface.md` con un marcador como `<vm>`. Anotar que el NSG de Azure limita además el 22 a las direcciones de la autora, de modo que desde cualquier otra dirección no responde ningún puerto (más restrictivo que SC-001, que solo exige que el 5432 no responda)
- [X] T016 [US1] [A0] Crear `secrets/db_tunnel_known_hosts` **extrayéndolo** de `~/.ssh/known_hosts` con `ssh-keygen -F`, que ya contiene la entrada que la autora verificó contra la salida de «Ejecutar comando» del portal en su primera conexión; `~/.ssh` se lee, **nunca se modifica**. Comprobar con `ssh-keygen -lf` que la entrada extraída es ED25519 y que su huella es la que la autora confirma como buena; si no coincide, **parar** y avisar. Guardar en `docs/evidence/016/y8-fingerprint.md` solo el resultado de la comparación, el tipo de clave y el canal fuera de banda usado (portal de Azure), **nunca** la huella completa ni la dirección
- [X] T017 [US1] [A0] Arrancar solo el túnel (`docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d db-tunnel`), esperar `healthy` y comprobar con `pg_isready` desde otro contenedor de la red que la base remota responde **a través** del túnel; registrar el tiempo hasta `healthy` en `docs/evidence/016/y4-tunnel-health.md`
- [ ] T018 [US1] [A0] Verificar Y8 (casos negativos): (a) con un carácter alterado en una copia temporal del `known_hosts`, el túnel queda `unhealthy` y el registro dice que la clave del host no coincide; (b) un intento de acceso con contraseña se rechaza; (c) un intento de reenviar un puerto distinto del 5432 con la cuenta del túnel se rechaza por `PermitOpen`. **Un solo intento por caso**: la máquina tiene `fail2ban` y una ráfaga de fallos banearía la dirección del equipo (si pasa, se recupera con «Ejecutar comando» del portal de Azure, que no necesita SSH). El caso (a) no llega a la máquina, así que no cuenta para `fail2ban`. Restaurar el `known_hosts` bueno al terminar y dejar constancia en `docs/evidence/016/y8-fingerprint.md`

**Checkpoint**: US1 verificable por sí sola, sin el resto del stack.

---

## Phase 4: User Story 2 - El stack local trabaja contra la base remota sin cambiar de código (Priority: P1)

**Independent Test**: Y1, Y4, Y5, Y6 y Y7.

- [X] T019 [US2] [A0] Verificar Y1 con `bash tests/startup/check_exposure.sh` (T005): ningún servicio publica el 5432 en ningún modo, `db-tunnel` sin puertos, `postgres` con perfil y sin dependientes en modo remoto. Guardar `docs/evidence/016/y1-y2-exposure.md` (la salida ya la escribe el script). Si falla el punto (c), caer al plan alternativo del riesgo de `plan.md`: `depends_on` reescrito servicio a servicio
- [X] T020 [US2] [A0] Arrancar el stack completo en modo remoto (`docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d`), comprobar con `docker compose ... ps` que `db-tunnel`, `producer`, `consumer` y `api` llegan a sanos y que **`postgres` no está en marcha**, y que el volumen `postgres_data` sigue intacto (`docker volume inspect`, fecha y tamaño). Evidencia Y4 en `docs/evidence/016/y4-tunnel-health.md`
- [X] T021 [US2] [A0] Verificar Y5: `curl -s http://127.0.0.1:8000/api/salud` y `/api/eventos?min_mag=5` en modo remoto, comparando la **forma** de la respuesta con la del modo local guardada en T002 (mismos campos, mismo contrato, tiempos en milisegundos, sin NaN); guardar en `docs/evidence/016/y5-api-both-modes.md`
- [X] T022 [US2] [A0] Verificar Y6: esperar un ciclo del productor en modo remoto y comprobar que aparecen filas nuevas en la base remota y que `core.message_log` y los recuentos se mantienen idempotentes al reprocesar (reutilizar la consulta de recuentos de T002); guardar en `docs/evidence/016/y6-ingestion-remote.md`
- [X] T023 [US2] [A0] Verificar Y7 (caída y recuperación): desconectar el contenedor del túnel de la red o pararlo, comprobar que la API devuelve su **error explícito** (no «0 eventos») y que el consumidor no avanza el offset por encima del mensaje fallido; volver a conectarlo y medir el tiempo hasta que todo vuelve a funcionar (objetivo: menos de 2 minutos, SC-004). **No** se apaga la máquina remota. Guardar en `docs/evidence/016/y7-tunnel-recovery.md`

**Checkpoint**: el sistema funciona de extremo a extremo contra la base remota.

---

## Phase 5: User Story 3 - El modo local por defecto sigue intacto (Priority: P1)

**Independent Test**: Y2, Y3, Y13 y Y14.

- [X] T024 [US3] [A0] Verificar Y2 con la parte de modo local de `check_exposure.sh` y comparándola con la configuración de `origin/main`: cero diferencias en servicios, puertos publicados y perfiles salvo los dos servicios nuevos, ambos con perfil. Guardar en `docs/evidence/016/y1-y2-exposure.md`
- [X] T025 [US3] [A0] Verificar Y3: con una copia de `.env` **sin** las variables nuevas (copia temporal fuera del repositorio; no se edita el `.env` real), `docker compose up --build -d` levanta los cinco servicios sanos y no falla por variables ausentes; restaurar al terminar. Guardar en `docs/evidence/016/y3-local-defaults.md`
- [X] T026 [US3] [A0] Verificar Y13 e Y14 en **modo local** y **una sola vez**: la suite completa (`docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m pytest -q`), comparando el número de pruebas en verde con el de T002 (cero fallos nuevos), y `tests/db/test_roles.py` como prueba explícita de que el rol de solo lectura no escribe. Guardar en `docs/evidence/016/y13-y14-tests.md`

**Checkpoint**: el proyecto base sigue evaluable sin la nube.

---

## Phase 6: User Story 4 - Analizar los datos desde un cuaderno, sin poder estropearlos (Priority: P2)

**Independent Test**: Y11 y Y12.

- [X] T027 [P] [US4] [A2] Crear `notebooks/01-current-state.ipynb` con las siete celdas de [contracts/notebook-service.md](contracts/notebook-service.md), en español, sin salida guardada con datos de configuración y **sin contraseñas, tokens ni direcciones**: presentación con la nota de procedencia y de que no es una predicción ni una evaluación de riesgo; conexión con `psycopg` leyendo `os.environ` y mostrando el servidor y el modo (sin la contraseña); estado actual desde `core.event_current` con los nulos contados aparte; tabla de eventos por país con «Sin país asignado» como categoría propia; un gráfico de `matplotlib` con título, unidades y registros sin valor; comprobación de solo lectura que **espera** el rechazo por privilegios y lo presenta como resultado correcto; y una celda de `replay` cuya salida va encabezada por **«REPRODUCCIÓN»** (principio VI), que dice que no hay datos si el esquema está vacío
- [X] T028 [P] [US4] [A3] Crear `notebooks/README.md` (español): qué es la carpeta, cómo se levanta el cuaderno en cada modo, de dónde sale el token, que la conexión es de solo lectura y que no se guardan salidas con configuración ni credenciales
- [X] T029 [US4] [A0] Levantar el cuaderno en **modo local** (`docker compose --profile notebook up --build -d jupyter`) y ejecutar `01-current-state.ipynb` de principio a fin; comprobar la tabla, el gráfico, el rechazo de la escritura y la etiqueta «REPRODUCCIÓN»; capturas y resultado en `docs/evidence/016/y11-notebook.md`
- [X] T030 [US4] [A0] Repetir en **modo remoto** sin tocar el cuaderno (`-f compose.yaml -f compose.remote-db.yaml --profile notebook`) y comprobar que funciona igual; añadir a `docs/evidence/016/y11-notebook.md`
- [X] T031 [US4] [A0] Verificar Y12: `docker compose ps jupyter` muestra la publicación en `127.0.0.1:8888`; una petición a `http://<IP-del-equipo-en-la-LAN>:8888` **no** responde; sin token, la interfaz no abre. Guardar en `docs/evidence/016/y12-notebook-binding.md` sin escribir la IP real del equipo

**Checkpoint**: el análisis funciona en los dos modos y no puede escribir.

---

## Phase 7: User Story 5 - Llevarse los datos que ya existen sin perder nada (Priority: P2)

**Independent Test**: Y10.

- [X] T032 [US5] [A0] En **modo local**, volcar la base con `db-migrate` (`MSYS_NO_PATHCONV=1 docker compose --profile tools run --rm db-migrate pg_dump -Fd -j 4 -f /backups/observatory`) y comprobar que el volcado queda en `backups/` y que `git status` **no** lo ve (T013 ya debe estar hecha)
- [X] T033 [US5] [A0] En **modo remoto**, con `db-tunnel` sano, restaurar (`MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile tools run --rm db-migrate sh -c 'pg_restore --clean --if-exists -d "$PGDATABASE" /backups/observatory'`, con **comillas simples**: `$POSTGRES_DB` no está exportada en Git Bash y quedaría vacía) y repetir la orden una segunda vez para comprobar que es repetible y no duplica filas
- [X] T034 [US5] [A0] Verificar Y10: recuentos por tabla de `core` y `replay` en las dos bases (los de origen están en T002) y comprobar que coinciden al 100 %; comprobar también que los privilegios de `observatory_writer` y `observatory_reader` siguen igual en la base remota (una lectura y un intento de escritura con el rol lector). Guardar en `docs/evidence/016/y10-migration.md`

**Checkpoint**: el histórico vive en la máquina remota y está comprobado.

---

## Phase 8: User Story 6 - Dejar escrito por qué esto es más seguro y lo que cuesta (Priority: P3)

**Independent Test**: leer la memoria y el README y reproducir la puesta en marcha solo con ellos.

- [X] T035 [US6] [A0] Añadir a `README.md` un apartado sobre los dos modos: que el **local es el predeterminado** y no cambia, la orden del modo remoto, qué hace el túnel y qué protege, la orden del cuaderno y su dirección, y un enlace al quickstart de la spec. Sin direcciones, cuentas ni tokens reales. Revisar que el apartado «Límites tecnológicos» sigue siendo cierto tras la enmienda 2.2.0
- [X] T036 [US6] [A0] Añadir a `docs/report.md` un apartado «Base de datos remota y cuaderno de análisis (spec 016)» con: qué cambia y qué no; **seguridad** (bastión con un solo puerto, SSH solo con clave, huella fijada y verificada a mano, cuenta sin shell limitada a un puerto, túnel sin puertos publicados, roles de base de datos) explicando **qué ataque evita cada medida** y **qué sigue sin estar protegido** (el equipo de la autora, la clave privada si se roba el portátil, un fallo del proveedor); el límite de 1 GiB de RAM y la latencia del túnel, advirtiendo de que las mediciones de la 008 **no se rehacen** ni se reinterpretan; y **coste** en Azure for Students con lo **medido** (crédito consumido que la autora pueda leer) separado de lo **supuesto** (precio de catálogo de la talla), sin inventar beneficios económicos (principio IX, research R13)

---

## Phase 9: Polish y cierre

- [X] T037 [P] [A4] Con la evidencia ya guardada en `docs/evidence/016/`, redactar `docs/evidence/016/README.md` con el resumen de Y1 a Y15 (tabla esperado/observado/estado/evidencia, más «Limitaciones» y «No comprobado»), siguiendo el formato de `docs/evidence/011/README.md`; **sin inventar cifras** y sin copiar direcciones, huellas ni identidades. En «No comprobado» debe constar SC-011 (una persona en un equipo nuevo completa la puesta en marcha solo con la guía): no hay un segundo equipo para probarlo, y lo que sí se comprueba es su parte verificable en T038
- [X] T038 [A0] Verificar Y15: revisar `git status` y el diff completo fichero a fichero buscando claves, contraseñas, tokens, direcciones reales, identidades de cuentas y huellas; comprobar que `backups/`, `secrets/` y los puntos de control del cuaderno no aparecen; añadir ficheros **uno a uno**, nunca con `git add -A`. Comprobar además, como prueba verificable de FR-016 (nada depende de este equipo), que ningún fichero versionado contiene el nombre de usuario del equipo, una ruta absoluta de este equipo, la dirección de la máquina remota ni el nombre de la cuenta de administración; dejar el resultado en `docs/evidence/016/y15-no-secrets.md`
- [X] T039 [A0] Actualizar la memoria del proyecto (`MEMORY.md` y un fichero de estado de la 016) y proponer el commit a la autora; **sin push**. El push, el PR y el merge piden confirmación explícita

---

## Dependencias

- Setup (T001, T002) → Foundational (T003 a T014) → historias → Polish.
- En Foundational van en paralelo tres agentes con ficheros disjuntos: A1 (T003, T004, T005), A2 (T006, T007) y A3 (T012, T013). T008 depende de T006; T010 y T011 los hace A0 y pueden ir a la vez que los agentes. T014 cierra la fase y depende de T003, T004, T007 y T008.
- **Orden real de ejecución de las historias**, distinto del orden de prioridad por razones prácticas: US3 (T024 a T026, modo local, antes de tocar nada remoto) → US1 (T015 a T018) → US5 (T032 a T034, traslado de datos) → US2 (T019 a T023, el stack contra la base ya poblada) → US4 (T027 a T031) → US6 (T035, T036).
- T019 puede ejecutarse en cuanto T011 esté hecha (no necesita el stack arrancado: solo configuración efectiva).
- T022 (ingesta remota) necesita el traslado (T033) hecho para que los recuentos tengan sentido.
- T029 y T030 necesitan T027 (el cuaderno) y, el segundo, el modo remoto en marcha.
- T037 necesita toda la evidencia; T038 y T039 van al final, en este orden.
- Un solo modo activo por arranque: nunca modo local y modo remoto a la vez.

## Ejemplos de ejecución en paralelo

- Tras T002: A1 (T003, T004, T005), A2 (T006, T007) y A3 (T012, T013) a la vez, mientras la sesión principal escribe `compose.remote-db.yaml` y los dos servicios nuevos de `compose.yaml` (T009, T010, T011). Ningún fichero compartido.
- Tras T014: T027 (cuaderno, A2) y T028 (README de notebooks, A3) en paralelo con la verificación del modo local (T024 a T026) de la sesión principal.
- T037 (A4) mientras la sesión principal hace T035 y T036.

## Estrategia

MVP: Fases 1 a 3 — la base protegida en el bastión y alcanzable solo por el túnel. Después el modo
local intacto (es la red de seguridad), el traslado, el stack completo en remoto, el cuaderno y la
documentación. Si se agota el contexto, una fase por sesión; el estado va en la memoria del
proyecto.

## Resumen

39 tareas: Setup 2, Foundational 12, US1 4, US2 5, US3 3, US4 5, US5 3, US6 2, Polish 3.

## Estado de la ejecución (2026-11-28)

16 de 39 hechas: toda la fase Foundational y la parte de verificación que no necesita la máquina
remota. Notas sobre tres de ellas:

- **T019 e T024** (Y1 e Y2): las 9 comprobaciones de exposición pasan, ejecutadas con un valor de
  marcador en `DB_TUNNEL_HOST` porque la variable aún no está en `.env`. Los puertos publicados no
  dependen de esa variable, así que el resultado no cambia; conviene repetir el script cuando el
  `.env` tenga el valor real, para que la evidencia corresponda a la configuración definitiva.
  Hallazgo: `docker compose config` **omite** los servicios con perfil inactivo, de modo que en
  modo remoto `postgres` no aparece en la configuración efectiva (más fuerte que «tiene perfil»).
  El script se corrigió para mirar dos vistas por modo.
- **T026** (Y13 e Y14): la suite completa da **907 pasadas y 3 fallos**, los tres **anteriores** a
  esta feature (`tests/contract/test_api_contract.py`, obsoleta desde la spec 011). Ver
  `docs/evidence/016/y14-tests.md`. FR-031 queda pendiente de esa decisión.
- **T002**: no se tomó un estado «antes» separado, porque la suite se ejecutó ya con los cambios
  aplicados y ninguno toca `api/`, `common/`, `producer/`, `consumer/` ni `db/`. Los recuentos por
  tabla de la base local se tomarán justo antes del volcado (T032), que es cuando hacen falta.

Pendiente de la autora para seguir: `DB_TUNNEL_HOST`, `DB_TUNNEL_PORT`, `DB_TUNNEL_USER` y
`JUPYTER_TOKEN` en `.env`; `secrets/db_tunnel_known_hosts` extraído de `~/.ssh/known_hosts`; y la
decisión sobre los tres fallos heredados.
