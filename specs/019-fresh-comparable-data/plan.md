# Implementation Plan: Datos actualizados y comparables

**Branch**: `019-fresh-comparable-data` | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/019-fresh-comparable-data/spec.md`

## Summary

Cuatro piezas que dejan los datos listos para el cuaderno de entrega (spec B) y el panel (spec C), sin cambiar ninguna vista:

1. **2024 con M ≥ 4** con el cargador del catálogo **tal como está** (sin código nuevo) y una consulta de cobertura por día para demostrar que no falta ninguno ([R2](research.md)).
2. **Instantánea versión 2**: añade latitud, longitud y lugar a `core.event_current`, comprueba rangos y un tope de 10 MB, y se publica en un release nuevo **`snapshot-v2`**. `snapshot-latest` se congela para no romper el panel y el Colab ya publicados ([R5](research.md)).
3. **Tarea diaria** del Programador de tareas de Windows: un script de Bash (`deploy/daily/refresh.sh`) que comprueba el stack, mantiene continuo el catálogo de M ≥ 4 con una ventana deslizante (`catalog-loader --since-last`), espera a que el consumidor termine, genera, verifica y publica con `gh` (token en el Administrador de credenciales) y poda las copias con fecha de más de 14 días ([R3, R4, R6, R7](research.md)).
4. **Profundidades negativas**: la causa está medida. Los 5 eventos sin marca se escribieron antes de que existiera la regla (2026-11-16 08:18 UTC) y no han vuelto a cambiar. Se corrige con un comando `quality-reflag` que reaplica las reglas actuales y solo añade marcas ([R1](research.md)).

Todo lo que toca la base de Azure (carga de 2024, `quality-reflag --apply`, instalar la tarea, la primera publicación en `snapshot-v2`) lo ejecuta la autora. La sesión de desarrollo lo prueba en modo local.

## Technical Context

**Language/Version**: Python 3.11 (imágenes del productor, del consumidor, de `jupyter` y de `tests`); Bash de Git para Windows y de Linux; PowerShell 5.1 solo para registrar la tarea; SQL de PostgreSQL 16.

**Primary Dependencies**: ninguna biblioteca nueva en el repositorio. Herramienta nueva en el equipo de la autora: **GitHub CLI** (`gh`), instalada con `winget` y fuera del repositorio. Se reutilizan el cargador del catálogo, el validador del consumidor y el paquete `dashboard/`.

**Storage**: ninguna tabla ni columna nueva en la base. Ficheros nuevos, todos ignorados por Git: `data/usgs/catalog/` (2024 y la ventana diaria), `data/snapshots/`, `data/logs/daily-refresh/`. Versionado: `deploy/daily/keep-snapshots.txt`.

**Testing**: `pytest` en el contenedor `tests` (unidad y `tests/db`); `tests/daily/run_refresh_checks.sh` contra el stack local con la publicación simulada (`DAILY_REFRESH_DRY_PUBLISH=1`).

**Target Platform**: Windows 11 con Docker Desktop y Git Bash (tarea real); Linux con cron (el mismo script, sin instalador).

**Project Type**: pipeline de datos (productor, consumidor y base) con un paquete de cuadro de mando y scripts de operación.

**Performance Goals**: tarea completa en < 20 min (SC-007); espera al consumidor ≤ 15 min; instantánea < 10 MB comprimida (estimada entre 1,5 y 2,5 MB).

**Constraints**: nada contra Azure desde la sesión; sin secretos en el repositorio ni en los registros; la tarea no arranca el stack, no borra datos de la base ni de `data/` y no ejecuta `down -v`; Compose no cambia; LF en todos los ficheros nuevos, también `.ps1`.

**Scale/Scope**: unos 35.300 eventos reales hoy más unos 15.000-20.000 de 2024; 22 consultas del cuadro de mando sin cambios; 1 tarea diaria.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Antes del diseño

| Principio / límite | Cómo lo cumple la 019 | Estado |
|--------------------|-----------------------|--------|
| I. Local reproducible, superficie mínima | Ningún servicio nuevo ni cambio en Compose; la generación usa `run --rm` con un volumen indicado en la orden. Los dos modos de base se detectan sin editar ficheros | ✅ |
| II. Al menos una vez, idempotente | 2024 y la ventana diaria pasan por Kafka y el upsert por `updated`; repetir no cambia recuentos. `quality-reflag` no toca `updated_at` ni versiones | ✅ |
| III. Calidad con reglas explícitas | `quality-reflag` reaplica las reglas escritas, solo añade marcas y registra cuántas filas cambia por código de motivo; nada se borra ni se rellena | ✅ |
| IV. Integración espacial | 2024 pasa por el mismo punto en polígono; `place` solo se muestra (FR-010) | ✅ |
| V. Original y procedencia | Cada consulta al catálogo se registra; ficheros con huella en `data/`; la ventana diaria reutiliza los ficheros idénticos | ✅ |
| VI. Aislamiento de la reproducción | La instantánea sigue sin sintéticos ni reproducción; `quality-reflag` solo trata `core` | ✅ |
| VII. Analítica y comparación equivalente | Las consultas con referencia 2025 están acotadas por fecha (FR-003, prueba); 2024 habilita el mismo periodo del año anterior para B y C | ✅ |
| VIII. Contrato de la API | No se toca la API | ✅ n/a |
| IX. Evidencia ejecutada | Evidencia en `docs/evidence/019/`; lo que va contra Azure lo ejecuta y anota la autora, y no se da por superado antes | ✅ |
| Stack 2.4.0: instantánea | Latitud, longitud y lugar sí; `payload`, sintéticos, reproducción y secretos no | ✅ |
| Stack 2.4.0: tarea programada | Publica solo si `verify` pasa; token en el Administrador de credenciales vía `gh`; registro en `data/logs/` (ignorado); error claro con el stack parado; sin `down -v`; el único borrado son copias con fecha caducadas del release (FR-013a) | ✅ |
| Repositorio público | Sin credenciales en ficheros nuevos; el registro filtra los valores de `.env`; `resources/rubrica.md` sigue fuera de Git | ✅ |
| Idioma | Código y nombres en inglés; documentación y mensajes visibles en español | ✅ |

### Después del diseño

Sin cambios respecto a la tabla anterior. Dos puntos vigilados:

- **Borrado en el release**: la poda de copias con fecha es una acción hacia fuera e irreversible. Está acotada a `snapshot-v2`, respeta `keep-snapshots.txt` y queda registrada. La autora la aprobó en las aclaraciones (Q2).
- **Orden de merge**: el panel de Streamlit Cloud se despliega desde `main` y, tras esta rama, espera la versión 2. `snapshot-v2` MUST publicarse antes del merge. Es la tarea T031 (de la autora) y bloquea el PR (T032).

No hay desviaciones abiertas.

## Project Structure

### Documentation (this feature)

```text
specs/019-fresh-comparable-data/
├── plan.md              # este fichero
├── research.md          # R1–R8
├── data-model.md        # instantánea v2, ejecución de la tarea, registro, reflag
├── quickstart.md        # escenarios V1–V14
├── contracts/
│   ├── daily-refresh.md     # pasos, salidas, códigos de salida y registro de la tarea
│   ├── snapshot-v2.md       # cambios del formato respecto al contrato de la 018
│   └── cli-additions.md     # catalog-loader --since-last y quality-reflag
└── checklists/requirements.md
```

### Source Code (repository root)

```text
producer/app/catalog_load.py      # + --since-last (ventana deslizante con solape de 3 días)
consumer/app/reflag.py            # nuevo: quality-reflag (simulación por omisión, --apply)
compose.yaml                      # sin cambios (reflag usa `run --rm consumer python -m ...`)
dashboard/schema.py               # SCHEMA_VERSION 2; latitude, longitude, place
dashboard/snapshot.py             # columnas nuevas, rangos, tope de 10 MB, URL snapshot-v2
db/queries/quality.sql            # + catalog-coverage-by-day, negative-depth-diagnosis
deploy/daily/refresh.sh           # nuevo: la tarea (Git Bash y Linux)
deploy/daily/install-task.ps1     # nuevo: registra o elimina la tarea de Windows
deploy/daily/keep-snapshots.txt   # nuevo: copias con fecha citadas por evidencias
deploy/daily/README.md            # nuevo: instalar, ejecutar a mano, desinstalar, leer el registro
tests/unit/test_catalog_since_last.py
tests/unit/test_reflag.py
tests/dashboard/test_snapshot_v2.py
tests/db/test_reflag_db.py
tests/db/test_2024_does_not_change_2025_queries.py
tests/daily/run_refresh_checks.sh
.gitignore                        # + data/logs/ si hace falta (data/ ya está ignorado)
README.md, notebooks/README.md, docs/report.md   # documentación (FR-025)
docs/evidence/019/                # evidencia V1–V14
```

**Structure Decision**: no hay servicios ni paquetes nuevos. Lo nuevo se reparte en el productor (una opción), el consumidor (un comando) y `dashboard/` (formato), más una carpeta `deploy/daily/` con la operación de la tarea, junto a `deploy/azure/`.

## Orden y reparto (para tasks)

1. **Fase 1** (sesión principal, local): diagnóstico con `negative-depth-diagnosis` sobre la base local y la instantánea; consulta de cobertura.
2. **Fase 2** (agentes en paralelo, sin ficheros solapados): Sonnet A: `--since-last` y su prueba. Sonnet B: `quality-reflag` y sus pruebas. Sonnet C: instantánea v2 y sus pruebas. Haiku: consultas SQL de `quality.sql`.
3. **Fase 3** (Sonnet D): `refresh.sh`, `install-task.ps1`, `run_refresh_checks.sh`, `deploy/daily/README.md`.
4. **Fase 4** (sesión principal): stack local, carga de un mes de 2024 en local, suite completa de `tests/db` una sola vez, evidencia V1–V12 y documentación.
5. **Fase 5** (autora, contra Azure): carga de 2024, `quality-reflag --apply`, instalar `gh` y la tarea, crear el release `snapshot-v2` y primera ejecución real (V13, V14). Después, commit, push y PR, cada uno con su permiso.

## Complexity Tracking

Sin violaciones que justificar.
