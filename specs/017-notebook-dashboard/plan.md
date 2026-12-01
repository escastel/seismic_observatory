# Implementation Plan: Cuadro de mando del observatorio en el cuaderno de análisis

**Branch**: `017-notebook-dashboard` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/017-notebook-dashboard/spec.md`

## Summary

Un cuaderno nuevo, `notebooks/02-dashboard.ipynb`, con tres vistas estáticas (fenómeno, tubería, fuente), cada una con una línea de declaración, hasta 4 KPI y hasta 3 gráficos de barras o bullet graph en una figura de Plotly. Todas las cifras salen de consultas con nombre y denominador en `db/queries/dashboard.sql`, el mismo fichero que heredará Metabase en la 018; el cuaderno solo les da forma. Las consultas se prueban con datos conocidos en `tests/db/test_dashboard_queries.py`, el cuaderno ejecutado se comprueba con `tests/notebook/check_dashboard.py`, y el coste de cada consulta se mide en tres tamaños con `tests/benchmark/dashboard_benchmark.py`; un índice solo se añade si la medición lo justifica. Ataca la base de la nube por el túnel de la 016.

Tres definiciones del diseño acordado se han precisado con mediciones del 2026-12-01 (research R6, R7, R8), sin cambiar ningún umbral:

1. **Retardo**: medido sobre todos los eventos del feed, la mediana es de 438 min, porque el equipo no está siempre encendido y al arrancar recupera 24 horas. Solo sobre lo ocurrido con el productor en marcha, es de **3,3 min**, lo que justifica el objetivo de < 5 min.
2. **Profundidad de 10 km**: el 41 % de la memoria de diseño es una mezcla dominada por el catálogo M ≥ 4 (45 % en 2025); el feed con todas las magnitudes da un 4 %. La línea base se compara con **el mismo filtro M ≥ 4 en los dos periodos**, y la ventana reciente de la vista 3 es de 7 días.
3. **Ciclos**: el productor estuvo en marcha 42 horas en 15 días. El KPI de ciclos no cumplirá casi nunca, y es correcto que lo diga.

## Technical Context

**Language/Version**: Python 3.11.10 (imagen `jupyter` de la 016); SQL de PostgreSQL 16.4.

**Primary Dependencies**: Plotly **7.1.0** (nueva, fijada; research R1); ya fijadas: jupyterlab 4.6.6, psycopg 3.2.3, pandas 3.1.1, nbconvert 7.17.2 y nbclient (transitivas de jupyterlab).

**Storage**: PostgreSQL existente, solo lectura con `observatory_reader`; sin tablas, vistas ni funciones nuevas. Un índice opcional en `db/sql/062_dashboard_indexes.sql`, solo si US6 lo justifica.

**Testing**: pytest en el contenedor `tests` (modo local, `observatory_test`); `tests/notebook/check_dashboard.py` en el contenedor `jupyter` (modo remoto); banco en el esquema desechable `bench` de la base local.

**Target Platform**: Docker Compose en Windows 11 (Git Bash) y Linux; navegador de escritorio para el cuaderno y la exportación HTML.

**Project Type**: pipeline de datos con cuaderno de análisis (sin cambios en servicios ni API).

**Performance Goals**: el cuaderno completo se ejecuta contra la nube en menos de 60 s; criterio de índice de research R10 (candidata: `Seq Scan` sobre más de 100.000 filas y más de 50 ms con 1M; se conserva si acelera ≥ 2×).

**Constraints**: estático y exportable a un HTML autocontenido, sin núcleo y sin conexión; sin `ipywidgets`; ≤ 4 KPI + ≤ 3 gráficos por vista; solo barras y bullet graph; consultas sin parámetros; cero secretos en lo versionado y en las salidas; el banco nunca en la nube (1 GiB de RAM).

**Scale/Scope**: hoy 36.007 eventos (1.013 sintéticos), 2.667 extracciones y 18 filas de cuarentena en la nube; `extraction` crece 1.440 filas al día con el productor en marcha. 19 consultas, 3 vistas, 1 cuaderno.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Antes del diseño

| Principio / límite | Cómo lo cumple la 017 | Estado |
|--------------------|-----------------------|--------|
| I. Arquitectura local reproducible | No añade servicios; `jupyter` sigue con su perfil y solo gana un volumen de solo lectura. Plotly fijado a versión exacta. Modo local y remoto sin cambios en servicios, puertos ni variables | ✅ |
| II. Al menos una vez, idempotente | No toca productor, consumidor ni escritura | ✅ n/a |
| III. Calidad con reglas explícitas | Los nulos se cuentan aparte y nunca como cero; ND cuando no hay denominador; lo sintético fuera | ✅ |
| IV. Integración espacial | «Sin país asignado» es una categoría del fenómeno, no un defecto ni un error | ✅ |
| V. Original y procedencia | Solo lee `core.extraction`; no la modifica | ✅ n/a |
| VI. Aislamiento de la reproducción | No lee `replay`; el cuadro de mando no muestra reproducción | ✅ |
| VII. Analítica del estado actual y comparación equivalente | Todo desde `event_current` y registros de procedencia, sin contadores; ventanas fijas de 1 h UTC con fin excluido; comparación con 2025 con los mismos filtros, días vacíos en el denominador y ND; cada vista declara periodo, filtros, unidad y sin valor; aviso de periodo incompleto y de no predicción | ✅ |
| VIII. Contrato de la API | La API no cambia; error de conexión como error, nunca vista vacía | ✅ |
| IX. Evidencia y costes | Evidencia en `docs/evidence/017/`; pruebas de comportamiento; mediciones en tres tamaños con equipo y procedimiento | ✅ |
| Stack: cuadernos | Rol de solo lectura, `127.0.0.1`, token de `.env`, sin secretos en código ni en salidas | ✅ |
| Stack: biblioteca nueva | Plotly resuelve el requisito de gráficos y métricas del enunciado (§8) con bullet graph e indicadores; queda fijada | ✅ |
| Idioma y repositorio público | Código e identificadores en inglés; textos del cuaderno y documentación en español; apuntes del curso fuera del repositorio; exportaciones en `data/` | ✅ |

**No hace falta enmendar la constitución** (la 018, Metabase, sí). Sin desviaciones abiertas.

### Después del diseño

Revisado contra [research.md](research.md), [data-model.md](data-model.md) y los dos contratos:

- **VII**: las tres precisiones de las mediciones refuerzan el principio en vez de rebajarlo: la línea base de la vista 3 pasa a usar el mismo filtro que el periodo reciente (R7), y el retardo excluye lo que no es de la tubería (R6). La vista 2 usa una ventana que incluye la hora en curso porque es operativa, no analítica; no es una ventana de recuento de eventos y no está sujeta a la regla de ventanas sobre el tiempo de ocurrencia. ✅
- **I**: el volumen nuevo es del servicio opcional `jupyter`; Q14 lo comprueba. ✅
- **IX**: tres tamaños sintéticos más el real; equipo y procedimiento en la cabecera del informe del banco; el criterio de índice se fija antes de medir. ✅
- **Repositorio público**: el cuaderno se versiona sin salidas y la exportación no se versiona, así que ningún dato vivo ni secreto puede quedar en el historial por una salida guardada. ✅
- **Cambio de modelo físico**: si se conserva un índice, es un cambio revisable con su medición y se aplica a la base de la nube solo con confirmación expresa. ✅

## Project Structure

### Documentation (this feature)

```text
specs/017-notebook-dashboard/
├── spec.md
├── plan.md                      # este fichero
├── research.md                  # R1–R13
├── data-model.md                # conjuntos, ventanas, objetivos, datos del banco
├── quickstart.md                # escenarios Q1–Q19
├── contracts/
│   ├── dashboard-queries.md     # contrato de db/queries/dashboard.sql (lo hereda la 018)
│   └── dashboard-notebook.md    # contrato del cuaderno y de su comprobación
├── checklists/requirements.md
└── tasks.md                     # /speckit-tasks
```

### Source Code (repository root)

```text
db/
├── queries/
│   └── dashboard.sql                  # NUEVO: las 19 consultas con nombre y denominador
└── sql/
    └── 062_dashboard_indexes.sql      # SOLO si US6 lo justifica

jupyter/
├── requirements.in                    # + plotly==7.1.0
└── requirements.txt                   # recompilado con pip-compile

compose.yaml                           # jupyter: + ./db/queries:/queries:ro

notebooks/
├── 01-current-state.ipynb             # sin cambios
├── 02-dashboard.ipynb                 # NUEVO, versionado sin salidas
└── README.md                          # + cómo abrir, ejecutar y exportar el cuadro de mando

tests/
├── db/
│   └── test_dashboard_queries.py      # NUEVO: invariantes con datos conocidos
├── notebook/
│   ├── __init__.py
│   └── check_dashboard.py             # NUEVO: comprobación del cuaderno ejecutado (contenedor jupyter)
└── benchmark/
    └── dashboard_benchmark.py         # NUEVO: coste en 10k/100k/1M

docs/
├── report.md                          # + apartado «Cuadro de mando (spec 017)» e índices
└── evidence/017/                      # evidencia Q1–Q19
```

**Structure Decision**: no hay código nuevo de servicio. El SQL va junto a `quality.sql`, las pruebas junto a las de calidad, el banco junto al de la 008 y el cuaderno junto al de la 016. `tests/notebook/` es una carpeta nueva porque su script se ejecuta en otro contenedor que el resto de `tests/` y no es una prueba de pytest (no empieza por `test_`).

## Reparto para la implementación (CLAUDE.md)

- **Sesión principal**: modelo de consultas (`dashboard.sql`, porque es el contrato con la 018), fijar Plotly y reconstruir la imagen, todo lo que toca el sistema real (nube, base local, banco, Q3–Q19), la suite completa una sola vez, la memoria, la evidencia y la integración.
- **Sonnet**: `test_dashboard_queries.py`, `check_dashboard.py`, `dashboard_benchmark.py` y el cuaderno, cada uno con su lista de ficheros sin solapes.
- **Haiku**: tareas mecánicas (README de cuadernos, `.gitignore` si hiciera falta, tablas de la evidencia).
- Nunca dos ejecuciones de `tests/db` a la vez; los agentes ejecutan solo su fichero.

## Complexity Tracking

Sin violaciones de la constitución que justificar.
