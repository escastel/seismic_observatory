---

description: "Task list for feature 019: 2024 catalog, snapshot v2 with coordinates and place, daily Windows task and negative-depth flags"
---

# Tasks: Datos actualizados y comparables

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/daily-refresh.md](contracts/daily-refresh.md), [contracts/snapshot-v2.md](contracts/snapshot-v2.md), [contracts/cli-additions.md](contracts/cli-additions.md), [quickstart.md](quickstart.md)

**Tests**: pedidas por la spec (FR-023, principio IX). Comprueban comportamiento con datos conocidos, no la presencia de texto.

**Reglas**: código, identificadores, ficheros y comentarios en inglés; documentación y mensajes visibles en español. LF en todo, también en `.ps1`; desde Python en Windows, `newline="\n"`. **Nunca** leer ni imprimir `.env` ni ejecutar `docker compose config`. `MSYS_NO_PATHCONV=1` delante de las órdenes con rutas de contenedor. Los ficheros largos se escriben con la herramienta Write.

**Azure**: la sesión y los agentes trabajan **solo en modo local** (sin `-f compose.remote-db.yaml`). Lo que va contra la base en uso lo ejecuta la autora (etiqueta `[AUT]`).

**Confirmación expresa cada vez**: commit, push, PR, merge, crear el release `snapshot-v2`, cualquier subida o borrado en un release, y `docker compose down -v`.

**Concurrencia**: nunca dos ejecuciones de `tests/db` a la vez (comparten `observatory_test`). Cada agente ejecuta solo sus ficheros; la suite completa la ejecuta la sesión principal una vez (T028).

**Agentes** (norma de `CLAUDE.md`: nuevos, en segundo plano, prompt corto que apunta a este fichero y al contrato; sin commit; informe de menos de 200 palabras):

- `[A0]` sesión principal: Docker, base local, evidencia, documentación, memoria, suite completa e integración.
- `[S1]` Sonnet: `producer/app/catalog_load.py`, `tests/unit/test_catalog_since_last.py`.
- `[S2]` Sonnet: `consumer/app/reflag.py`, `tests/unit/test_reflag.py`, `tests/db/test_reflag_db.py`.
- `[S3]` Sonnet: `dashboard/schema.py`, `dashboard/snapshot.py`, `tests/dashboard/test_snapshot_v2.py` y los ajustes de las pruebas existentes de `tests/dashboard/` que fijan la versión 1.
- `[S4]` Sonnet: `deploy/daily/*`, `tests/daily/run_refresh_checks.sh`.
- `[H1]` Haiku: `db/queries/quality.sql`, `tests/db/test_2024_does_not_change_2025_queries.py`.

S1, S2, S3 y H1 no comparten ficheros y pueden ir a la vez. S2 y H1 tocan `tests/db`: solo uno ejecuta sus pruebas de base cada vez (S2 primero; H1 espera su informe). S4 empieza cuando S1 y S3 hayan informado.

## Phase 1: Setup

- [X] T001 [A0] Comprobar el stack local (`docker compose up --build -d`, todos sanos) y que el volumen local tiene el catálogo de 2025; anotar recuentos de partida en `docs/evidence/019/README.md`
- [X] T002 [A0] Añadir a `.gitignore` la regla explícita `data/logs/` (aunque `data/` ya está ignorado, deja constancia) y crear `docs/evidence/019/` con su `README.md` (tabla V1–V14 vacía)

## Phase 2: Foundational

- [X] T003 [H1] Añadir a `db/queries/quality.sql` las consultas con nombre `negative-depth-diagnosis` (eventos reales de `core.event_current` con `depth_km < 0`, agrupados por `source`, «con marca `negative_depth`» y «ingerido antes o después de `2026-11-16 08:18:00+00`», data-model §6) y `catalog-coverage-by-day` (para un intervalo `[start, end)` dado por variables de sesión `dash.coverage_start` y `dash.coverage_end`, los días UTC sin una consulta `source = 'usgs_catalog'`, `outcome = 'ok'` cuyo `[window_start, window_end)` los cubra), con el formato de cabecera `-- name:` del fichero
- [X] T004 [A0] Ejecutar `negative-depth-diagnosis` en la base local y el script de R1 sobre `data/snapshots/20261202-2235/`; guardar en `docs/evidence/019/v1-negative-depth.md` (V1)

**Checkpoint**: causa del hallazgo documentada con datos.

## Phase 3: User Story 1 - Comparar 2025 con el mismo periodo de 2024 (P1) 🎯 MVP

**Goal**: 2024 con M ≥ 4 en la base, con cobertura diaria demostrable y sin alterar las referencias de 2025.

**Independent Test**: V4–V7 de [quickstart.md](quickstart.md).

- [X] T005 [P] [US1] [H1] Escribir `tests/db/test_2024_does_not_change_2025_queries.py`: en `observatory_test`, evaluar `phenomenon-vs-2025` y `source-depth-10km` con eventos conocidos de 2025, insertar eventos de 2024 por el camino del upsert (`core.apply_event_version`) y comprobar que el resultado no cambia (FR-003)
- [X] T006 [US1] [A0] Cargar marzo de 2024 en local (`docker compose run --rm catalog-loader --start 2024-03-01 --end 2024-04-01`), repetirla y comparar recuentos con un recuento independiente sobre los ficheros de `data/usgs/catalog/`; `catalog-coverage-by-day` del mes = 0 días sin cubrir; evidencia V4, V5, V7 en `docs/evidence/019/`
- [X] T007 [US1] [A0] Ejecutar T005 (solo ese fichero) y guardar la salida como V6

**Checkpoint**: la orden de la carga de 2024 queda probada para que la autora la lance contra Azure (T030).

## Phase 4: User Story 2 - Mapa con lugar desde la instantánea (P1)

**Goal**: instantánea versión 2 con `latitude`, `longitude` y `place`, verificada y con tope de tamaño.

**Independent Test**: V9–V10.

- [X] T008 [P] [US2] [S3] En `dashboard/schema.py`: `SCHEMA_VERSION = 2`; añadir al final de `core.event_current` las columnas `latitude` (`double precision`, «no» nulos, «en [−90, 90]»), `longitude` (`double precision`, «no» nulos, «en [−180, 180]») y `place` (`text`, nulos permitidos, «tal cual en la base, UTF-8; vacío si no hay») (data-model §2)
- [X] T009 [US2] [S3] En `dashboard/snapshot.py`: proyectar las tres columnas en `generate`; en `verify` añadir 4b (latitud y longitud no nulas y en rango, mensaje `La tabla core.event_current tiene coordenadas fuera de rango`) y 4c (archivo < 10 MB, mensaje `La instantánea supera 10 MB`); `generate` falla sin escribir si supera el tope; `RELEASE_BASE_URL` → `.../releases/download/snapshot-v2/` (contracts/snapshot-v2.md)
- [X] T010 [US2] [S3] Escribir `tests/dashboard/test_snapshot_v2.py`: columnas y orden, rangos (fila fuera de rango → error 4b), tope (archivo artificial > 10 MB → error 4c), rechazo de una instantánea con `schema_version` 1 con el mensaje exacto, `place` con tildes y vacío conservados; ajustar las pruebas de `tests/dashboard/` que fijaban la versión 1
- [X] T011 [US2] [A0] Ampliar la prueba de paridad existente (`tests/db/test_dashboard_snapshot_parity.py`) para comparar `latitude`, `longitude` y `place` evento a evento con la base
- [X] T012 [US2] [A0] Generar y verificar una instantánea v2 en local (`docker compose --profile notebook run --rm` de `jupyter`); medir tamaño; cargar la del 2026-12-02 con el código nuevo y anotar el mensaje; evidencia V9, V10

**Checkpoint**: la instantánea v2 existe en `data/snapshots/` y pasa `verify`.

## Phase 5: User Story 3 - Datos al día sin intervención (P2)

**Goal**: tarea diaria instalable, con comprobación previa, ventana deslizante del catálogo, espera al consumidor, publicación y poda, y registro sin secretos.

**Independent Test**: V8, V11, V12.

- [X] T013 [P] [US3] [S1] En `producer/app/catalog_load.py`, añadir `--since-last` y `--overlap-days` (3 por omisión) según [contracts/cli-additions.md](contracts/cli-additions.md): inicio = mayor `window_end` de cargas correctas del catálogo con M ≥ 4 y `earthquake` menos el solape, al minuto; fin = hoy 00:00 UTC; sin carga previa → error claro y código 2; ventana vacía → `Catálogo al día` y 0; incompatible con `--start`, `--end`, `--gaps` y `--purpose` distinto de `historical_load`
- [X] T014 [US3] [S1] Escribir `tests/unit/test_catalog_since_last.py`: cálculo de la ventana con extracciones simuladas (con y sin carga previa, filtros distintos que no cuentan, ventana vacía, incompatibilidades)
- [X] T015 [US3] [S4] Escribir `deploy/daily/refresh.sh` según [contracts/daily-refresh.md](contracts/daily-refresh.md): cerrojo `mkdir`, `preflight` (Docker, salud de servicios, modo por `db-tunnel`, `gh auth status`), `catalog` (`--since-last`), `wait_consumer` (lag 0 en `earthquakes.catalog`, cada 10 s, máximo 15 min, grupo leído del entorno del contenedor del consumidor), `generate` (`docker compose --profile notebook run --rm -v "$PWD/data/snapshots:/tmp/snapshots" jupyter ...`: `generate` ya escribe en `/tmp/snapshots/AAAAMMDD-HHMM/` dentro del contenedor, así que el volumen indicado en la orden lo deja en `data/snapshots/` sin cambiar Compose ni usar `docker cp`), `verify`, `publish` (copia con fecha, archivo y manifiesto al final), `prune` (14 días, `keep-snapshots.txt`; registros > 30 días); `DAILY_REFRESH_DRY_PUBLISH=1` sustituye `gh` por líneas en el registro; filtro de secretos (valores de `.env` leídos sin imprimirlos y tokens `gh[pousr]_…`, `github_pat_…`); códigos de salida 0, 2, 10, 11, 12, 30, 40, 41, 50
- [X] T016 [P] [US3] [S4] Escribir `deploy/daily/install-task.ps1`: registra o elimina (`-Uninstall`) la tarea `ObservatorioSismico-ActualizacionDiaria`, diaria a `-At` (06:30 por omisión), `StartWhenAvailable`, `MultipleInstances IgnoreNew`, límite 1 h, sesión iniciada, acción `bash.exe` de Git con `deploy/daily/refresh.sh` y el directorio de trabajo en la raíz; sin guardar contraseñas; mensajes en español
- [X] T017 [P] [US3] [S4] Crear `deploy/daily/keep-snapshots.txt` (cabecera de comentarios, vacía de nombres) y `deploy/daily/README.md` (requisitos: `gh` con `winget`, `gh auth login`, crear `snapshot-v2`; instalar, ejecutar a mano desde el Programador de tareas, desinstalar; leer el registro; códigos de salida)
- [X] T018 [US3] [S4] Escribir `tests/daily/run_refresh_checks.sh`: con el stack local arrancado y `DAILY_REFRESH_DRY_PUBLISH=1` → 0 y pasos `ok`; con `consumer` parado (`docker compose stop consumer`, y `start` al final) → 11 y 0 publicaciones; con una instantánea corrupta simulada → 41 y 0 publicaciones; el registro no contiene ningún valor de `.env` (comprobado sin imprimirlos); dos ejecuciones a la vez → la segunda sale con 10; USGS inalcanzable (`USGS_CATALOG_URL` apuntando a una dirección no válida, pasada con `-e` en la orden `run` del cargador mediante una variable `DAILY_REFRESH_CATALOG_URL` solo para pruebas) → el paso `catalog` falla, se publica igualmente en simulación y la salida es 2
- [X] T019 [US3] [A0] Ejecutar `--since-last` en local con `--dry-run` y sin él, y dos veces; evidencia V8
- [X] T020 [US3] [A0] Ejecutar `refresh.sh` en simulación y `tests/daily/run_refresh_checks.sh`; revisar el registro a ojo; evidencia V11, V12 (con duración < 20 min)

**Checkpoint**: la tarea funciona en local de principio a fin, con la publicación simulada.

## Phase 6: User Story 4 - Profundidades negativas explicadas (P2)

**Goal**: comando `quality-reflag` que añade las marcas que faltan, sin cambiar valores.

**Independent Test**: V2, V3.

- [X] T021 [P] [US4] [S2] Escribir `consumer/app/reflag.py` según [contracts/cli-additions.md](contracts/cli-additions.md): solo `core`; validador actual aplicado al `payload` de la versión vigente con `received_at = first_ingested_at`; `nuevas = calculadas − actuales` sin `future_time`; simulación por omisión, `--apply` en una transacción con el rol escritor; salida en español por marca (hasta 20 identificadores); idempotente; códigos 0 y 1
- [X] T022 [US4] [S2] Escribir `tests/unit/test_reflag.py` (cálculo de marcas nuevas: añade, no quita, ignora `future_time`) y `tests/db/test_reflag_db.py` (fila con profundidad negativa sin marca gana `negative_depth`; ninguna otra columna cambia; la segunda ejecución da 0; `replay` no se toca)
- [X] T023 [US4] [A0] En local, crear una fila sin marca como las del hallazgo (o usar las reales si están), ejecutar `reflag` en simulación y con `--apply` dos veces, y volver a ejecutar `negative-depth-diagnosis`; evidencia V2, V3

**Checkpoint**: la corrección está probada para que la autora la aplique en Azure (T030).

## Phase 7: Polish & Cross-Cutting

- [X] T024 [P] [A0] `README.md`: carga de 2024, tarea diaria (enlace a `deploy/daily/README.md`), `quality-reflag`, instantánea v2 y `snapshot-v2`
- [X] T025 [P] [A0] `notebooks/README.md`: el modo instantánea del código nuevo lee `snapshot-v2`; `snapshot-latest` congelado para la etiqueta `dashboard-colab-2`; refresco diario
- [X] T026 [P] [A0] `docs/report.md`: apartado de calidad con el hallazgo de profundidades (antes y después, denominador) y la cobertura de 2024
- [X] T027 [A0] Buscar secretos en todos los ficheros nuevos y modificados (valores de `.env`, IP, nombres de cuenta) sin imprimirlos; `git status` revisado a mano
- [X] T028 [A0] Suite completa de pruebas una sola vez (`tests` en su contenedor, más `bash tests/dashboard/run_app_tests.sh`); 0 fallos nuevos
- [X] T029 [A0] Actualizar la memoria del proyecto y la tabla de `docs/evidence/019/README.md`; pedir permiso para el commit
- [X] T033 [A0] Orden de solo lectura `python -m dashboard quality <nombre>` en `dashboard/__main__.py` y su prueba `tests/db/test_quality_cli.py`, para que la autora ejecute las consultas de T030 sin escribir SQL ([contracts/cli-additions.md](contracts/cli-additions.md))
- [X] T030 [AUT] Contra Azure: `catalog-loader --start 2024-01-01 --end 2025-01-01`, `catalog-coverage-by-day` para 2024 (366 días cubiertos), `quality-reflag` y `--apply`, `negative-depth-diagnosis` (0 sin marca); pegar las salidas en `docs/evidence/019/v13-azure.md` (V13)
- [X] T031 [AUT] Instalar `gh` y `gh auth login`; `gh release create snapshot-v2 --prerelease`; `install-task.ps1`; ejecutar la tarea a mano; comprobar `snapshot-v2` y que `snapshot-latest` no cambió; al día siguiente, revisar la ejecución programada; añadir a `deploy/daily/keep-snapshots.txt` el nombre de cada copia con fecha que cite una evidencia; evidencia V14 (`docs/evidence/019/v14-daily-task.md`)
- [X] T032 [A0] Con T031 hecha: push, PR y merge, cada uno con permiso (el panel de `main` necesita `snapshot-v2` publicado)

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1, US2, US3, US4.
- US1 (T005–T007) y US2 (T008–T012) son independientes entre sí.
- US3 necesita `--since-last` (T013) y la instantánea v2 (T008–T009) para T015 y T020.
- US4 (T021–T023) es independiente de las demás.
- Polish tras todas las historias; T030 y T031 tras T028; T032 tras T031.

## Parallel Example

```text
A la vez (ficheros sin solape): S1 (T013, T014) · S2 (T021, T022) · S3 (T008–T010) · H1 (T003, T005)
Tests de base: S2 ejecuta tests/db/test_reflag_db.py; cuando informe, H1 ejecuta el suyo.
Después: S4 (T015–T018) con S1 y S3 terminados.
```

## Implementation Strategy

1. **MVP**: Phase 1–2 y US1 (la orden de 2024 probada en local), que la autora puede lanzar en Azure en cuanto quiera: desbloquea la comparación con el año anterior de las specs B y C.
2. US2 en paralelo: la instantánea v2 es la entrada de Colab y del panel.
3. US4 y US3 después; la tarea real (T031) cierra la feature.
