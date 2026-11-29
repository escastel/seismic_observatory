# Implementation Plan: Base de datos protegida en una máquina bastión y cuaderno de análisis de solo lectura

**Branch**: `016-remote-db-notebook` | **Date**: 2026-11-28 | **Spec**: `spec.md`

**Input**: Feature specification from `/specs/016-remote-db-notebook/spec.md`

## Summary

PostgreSQL puede ejecutarse en una máquina virtual que hace de **bastión** (un solo puerto abierto,
SSH con clave, huella verificada, cuenta sin shell limitada a reenviar un puerto), y el stack del
equipo lo alcanza por un contenedor de **túnel SSH** (`db-tunnel`, autossh) que vive en la red de
Compose y no publica nada. El modo se elige al arrancar añadiendo `compose.remote-db.yaml`; sin él,
el **modo local no cambia en absoluto**. Se añade además un servicio `jupyter` con perfil
`notebook` que consulta la base con el rol de solo lectura y funciona igual en los dos modos, con
un cuaderno de ejemplo que consulta `core` y dibuja un gráfico. Nada depende de rutas, direcciones
o identidades de este equipo: todo va por variables de `.env` y ficheros de `secrets/`.

Esta feature **no ejecuta nada contra Azure**: la máquina ya existe con PostgreSQL arrancado y el
modelo vacío. Se entrega el override que se usa allí (`deploy/azure/compose.db.yaml`, para que
conste en el repositorio), todo lo del equipo local, y la documentación y evidencia.

## Technical Context

**Language/Version**: YAML de Docker Compose (ficheros de override), Bash (entrypoint del túnel y
script de verificación), Python 3.11 en el cuaderno. Sin cambios en el código de los servicios.

**Primary Dependencies**: ninguna nueva en productor, consumidor ni API. Dos imágenes propias sobre
la base ya fijada `python:3.11.10-slim-bookworm`: `db-tunnel` (paquetes de sistema `autossh`,
`openssh-client`, `postgresql-client`) y `jupyter` (`jupyterlab`, `psycopg[binary]==3.2.3`,
`pandas`, `matplotlib`, fijados con `pip-compile` como el resto del repositorio). El traslado de
datos reutiliza la imagen ya fijada `postgres:16.4`. Ver research R2, R8 y R11.

**Storage**: PostgreSQL 16.4, el mismo modelo y los mismos roles (`observatory_writer`,
`observatory_reader`); **sin cambios de esquema**. En modo local, el volumen `postgres_data` de
siempre; en modo remoto, el volumen de la máquina bastión.

**Testing**: `tests/db` y el resto de la suite **solo en modo local** (research R10: su fixture
borra `observatory_test`). Nuevo `tests/startup/check_exposure.sh`, del lado del equipo, que
interroga `docker compose config --format json` de las dos órdenes y comprueba que ningún servicio
publica el 5432 y que `db-tunnel` no publica nada. Esa orden **vuelca las contraseñas**, y las
normas del repositorio prohíben ejecutarla por eso: el script la canaliza a un filtro que solo deja
pasar servicios, puertos y perfiles, y la salida en crudo no se muestra ni se guarda nunca
(research R12). El rol de solo lectura ya está cubierto por
`tests/db/test_roles.py`. Verificación con el sistema real y evidencia en `docs/evidence/016/`.

**Target Platform**: equipo de la autora, Windows 11 con Docker Desktop y Git Bash; máquina remota
Ubuntu 24.04 con 1 GiB de RAM. Todo debe seguir funcionando en Linux.

**Project Type**: infraestructura y despliegue (ficheros de Compose, dos imágenes nuevas, un
cuaderno). No cambia ningún contrato ni ninguna regla de datos.

**Performance Goals**: el modo local no se degrada (cero diferencias de configuración). En modo
remoto, el túnel añade la latencia de la red a cada consulta; el objetivo es funcional, no de
rendimiento, y las mediciones de la 008 **no se rehacen** ni se reinterpretan.

**Constraints**: la máquina remota tiene **1 GiB de RAM**, así que no es sitio para cargas masivas
ni pruebas de escala. La clave privada montada desde Windows llega con permisos que OpenSSH
rechaza, de modo que el entrypoint tiene que copiarla con `chmod 600` (research R5). Sin secretos
en Git; sin direcciones ni identidades reales en ficheros versionados; LF en todo el repositorio;
documentación en español y ficheros en inglés.

**Scale/Scope**: una máquina remota, un túnel, un cuaderno, una persona usándolo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Contra la constitución **v2.2.0**, enmendada para esta feature (modo de base de datos remota
opcional, contenedores opcionales de túnel y cuadernos, etiqueta «REPRODUCCIÓN» en cuadernos).

| Principio / límite | Estado | Cómo se cumple |
|---|---|---|
| I. Modo local predeterminado y reproducible con `docker compose up --build -d` | Cumple | El `compose.yaml` base no cambia de comportamiento: el servicio `jupyter` nace con perfil `notebook`, así que no arranca. Las variables nuevas tienen valor por defecto y no son obligatorias en modo local (Y2 y Y3 lo miden). |
| I. Modo remoto: puerto solo en bucle local, nunca en el cortafuegos | Cumple | `deploy/azure/compose.db.yaml` publica `127.0.0.1:5432:5432` y nada más; el cortafuegos de la máquina es responsabilidad documentada de la autora y queda como requisito verificable en `contracts/remote-db-mode.md`. |
| I. Acceso por SSH con clave, huella fijada y cuenta sin shell limitada a un puerto | Cumple | `StrictHostKeyChecking=yes` contra `secrets/db_tunnel_known_hosts` verificado a mano (R6); la restricción de la cuenta `tunnel` es un requisito del contrato, comprobado en el escenario Y8. |
| I. El contenedor del túnel no publica puertos y declara salud | Cumple | `db-tunnel` sin `ports`; salud con `pg_isready` a través del túnel (R4). |
| I. Cambiar de modo sin editar código ni ficheros versionados | Cumple | Solo se añade `-f compose.remote-db.yaml`; `DB_HOST` lo fija el override, no `.env`. |
| I. Solo la API se expone fuera; Kafka y PostgreSQL nunca por el túnel público | Cumple | El cuaderno se publica en `127.0.0.1:8888` y no pasa por ngrok; el 5432 no se publica en ninguna interfaz (Y1). |
| II. Al menos una vez con escritura idempotente | Cumple | No se toca el código del productor ni del consumidor. Un túnel caído se comporta como una base caída: reintentos y el offset sin avanzar (Y7). |
| VI. Aislamiento de la reproducción y etiqueta «REPRODUCCIÓN» | Cumple | El cuaderno consulta `core` para el estado actual y, donde toca `replay`, etiqueta el resultado como «REPRODUCCIÓN» en una celda aparte (FR-022, escenario Y11). |
| VII. Analítica desde la tabla de estado actual | Cumple | El cuaderno consulta `core.event_current`, no contadores propios, y declara periodo, filtros y registros sin valor. |
| VIII. Contrato de la API como fuente de verdad | Cumple | La API no cambia: misma imagen, mismas rutas, solo otra dirección de base de datos (Y5 compara la respuesta en los dos modos). |
| IX. Evidencia ejecutada; costes con medido y supuesto separados | Cumple | `docs/evidence/016/` con esperado/observado por escenario; coste en `docs/report.md` con el catálogo marcado como supuesto (R13). |
| Stack: una biblioteca nueva solo si resuelve un requisito y queda fijada | Cumple | `jupyterlab`, `pandas` y `matplotlib` son el requisito del cuaderno; `psycopg[binary]` reutiliza la versión que ya está en el repositorio. Fijadas con `pip-compile`. |
| Stack: excepción única de servidor cloud (solo PostgreSQL y bastión) | Cumple | En la nube solo vive PostgreSQL; ingesta, broker, procesamiento, consulta y panel siguen en el equipo. |
| Secretos fuera de Git | Cumple | Clave, `known_hosts`, token y direcciones en `secrets/` y `.env`, ya ignorados; `.env.example` sin valores reales; `backups/` se añade a `.gitignore`. |
| Idioma y repositorio público | Cumple | Ficheros y carpetas nuevos en inglés (`db-tunnel/`, `jupyter/`, `notebooks/`, `deploy/azure/`, `backups/`); documentación y textos del cuaderno en español. |

**Post-diseño**: sin desviaciones. La tabla de Complejidad queda vacía a propósito: lo que antes
habría sido una violación del principio I es ahora un modo que la propia constitución permite, con
sus condiciones, tras la enmienda 2.2.0. La única decisión que conviene vigilar es R10 (no ejecutar
`tests/db` contra la base remota), que se registra como límite del alcance de las pruebas, no como
excepción constitucional.

## Project Structure

### Documentation (this feature)

```text
specs/016-remote-db-notebook/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── remote-db-mode.md     # el override, las variables y el estado exigido a la máquina remota
│   └── notebook-service.md   # el servicio de cuadernos y el cuaderno de ejemplo
├── checklists/
│   └── requirements.md
└── tasks.md                  # /speckit-tasks
```

### Source Code (repository root)

```text
compose.yaml                      # + servicio jupyter (perfil notebook) y db-migrate (perfil tools)
compose.remote-db.yaml            # NUEVO: overlay de modo remoto (db-tunnel y depends_on !override)
deploy/azure/
└── compose.db.yaml               # NUEVO: override de la máquina remota (solo 127.0.0.1:5432:5432)
db-tunnel/
├── Dockerfile                    # NUEVO: autossh + openssh-client + postgresql-client
└── entrypoint.sh                 # NUEVO: copia clave y known_hosts con chmod 600, lanza autossh
jupyter/
├── Dockerfile                    # NUEVO: JupyterLab, usuario sin privilegios
├── requirements.in               # NUEVO
└── requirements.txt              # NUEVO (pip-compile)
notebooks/
├── 01-current-state.ipynb        # NUEVO: cuaderno de ejemplo (español)
└── README.md                     # NUEVO: cómo se abre y qué hace
tests/startup/
└── check_exposure.sh             # NUEVO: evidencia de puertos publicados en los dos modos
.env.example                      # + DB_TUNNEL_*, JUPYTER_TOKEN
.gitignore                        # + backups/, secrets nuevos (checkpoints ya estaban)
README.md                         # + apartado de los dos modos y del cuaderno
docs/report.md                    # + apartado de seguridad y coste
docs/evidence/016/                # evidencia Y1–Y13
```

**Structure Decision**: cada imagen nueva vive en su carpeta junto a su Dockerfile, como
`producer/`, `consumer/` y `api/`. El overlay de modo remoto va en la raíz, junto a `compose.yaml`
y `compose.dev.yaml`, porque es un modo del proyecto y no un despliegue. Lo que se ejecuta **en la
máquina remota** se separa en `deploy/azure/` para que quede claro qué fichero se copia allí. El
script de verificación va en `tests/startup/`, donde ya vive el otro script del lado del equipo.

## Qué se toca de lo que ya funciona

Tres cambios en ficheros existentes, todos aditivos:

1. `compose.yaml`: dos servicios nuevos con perfil (`jupyter` con `notebook`, `db-migrate` con
   `tools`). Ningún servicio existente cambia. Verificado comparando `docker compose config` con
   el de `origin/main` (escenario Y2).
2. `.env.example`: cinco variables nuevas comentadas y sin valores reales. Ninguna existente
   cambia de nombre (FR-015).
3. `.gitignore`: `backups/`. Los puntos de control del cuaderno (`.ipynb_checkpoints/`) ya estaban.

## Riesgos y cómo se cierran

| Riesgo | Cierre |
|---|---|
| `!override` no se comporta como se espera y el `postgres` local arranca en modo remoto | Escenario Y1: `docker compose config` y `docker compose ps` del modo remoto; si falla, se cae a perfiles con `depends_on` reescrito servicio a servicio |
| La clave montada sigue siendo rechazada por permisos | El entrypoint la copia y la verifica con `ssh -o BatchMode=yes` antes de lanzar autossh; el log del contenedor lo deja visible |
| El `known_hosts` con puerto no estándar no coincide | El quickstart fija el formato `[host]:puerto` y el escenario Y8 prueba a propósito una huella equivocada |
| 1 GiB de RAM en la máquina remota | El quickstart avisa de no lanzar allí cargas masivas ni pruebas de escala; la memoria lo recoge como límite |
| El traslado deja la base remota a medias | El escenario Y10 compara recuentos por tabla y la orden es repetible (`--clean --if-exists`) |
| Una copia de seguridad acaba en Git | `backups/` en `.gitignore` en el mismo cambio y revisión de `git status` antes del commit |

## Complexity Tracking

Sin violaciones que registrar: la constitución v2.2.0 permite este modo y estos dos contenedores
opcionales, con las condiciones que la tabla de cumplimiento recorre una por una.
