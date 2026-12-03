# Implementation Plan: Cuadro de mando publicable: cuaderno ejecutable en Colab y panel interactivo sobre una instantánea de datos

**Branch**: `018-colab-streamlit-dashboard` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/018-colab-streamlit-dashboard/spec.md`

## Summary

Una **instantánea** pequeña (0,84 MB comprimida, medida) de lo que leen las consultas de `db/queries/dashboard.sql`, de solo datos reales y con su hora de referencia, se publica en un release del repositorio. Sobre ella:

1. **El cuaderno `02-dashboard.ipynb` se ejecuta en Colab** sin credenciales, con un origen de datos nuevo (instantánea) junto al de siempre (la base). Las celdas de las vistas no cambian.
2. **Un panel Streamlit** muestra las mismas tres vistas con filtros acotados, **desglose por clic** y **control temporal**, y solo resultados.

Las dos superficies evalúan **las mismas consultas, sin cambiar el SQL**, en un **PostgreSQL real embebido** (`pgserver`) con `now()` fijado a la hora de referencia: 19 de 19 consultas idénticas a las de la base, medido ([research R1, R2](research.md)). Los filtros son **parámetros opcionales** de las propias consultas (variables de sesión `dash.*`): sin parámetros dan los resultados de la 017, y con ellos coinciden con recuentos independientes en 13 combinaciones ([R3](research.md)). El código común vive en un paquete `dashboard/`, y el panel y el cuaderno lo usan.

**Alojar el panel fuera del equipo exige enmendar la constitución a 2.3.0** y no se despliega nada antes de que la responsable la apruebe (R12, SC-010).

### Cambios a la spec descubiertos al planificar

Los experimentos corrigieron dos errores de diseño de la spec, ya aplicados en `spec.md` y anotados en su lista de calidad:

1. La comparación con 2025 **no** pasa a «no disponible» con magnitud mínima menor de 4: conserva su umbral propio de M ≥ 4 (como la 017) y solo es ND cuando la selección no deja eventos de referencia.
2. Cada reparto **no aplica el filtro de su propia dimensión** (filtrado cruzado), porque tras un clic el gráfico se quedaría con una sola barra y no se podría cambiar de selección.

Y un hallazgo de datos que condiciona el control temporal ([R4](research.md)): desde que existe el feed, **solo 7 de 18 días tienen cobertura completa** de magnitudes menores de 4. Por eso el control marca los días sin cobertura en vez de limitarse.

## Technical Context

**Language/Version**: Python 3.11.10 (imágenes `jupyter` y `tests`); Python 3.10-3.12 en Colab (`pgserver` no tiene rueda para 3.13); Python 3.12 en el alojamiento del panel. SQL de PostgreSQL 16.

**Primary Dependencies**: nuevas y fijadas: `pgserver==0.1.4` (PostgreSQL 16.2 embebido), `streamlit==1.68.0`. Ya fijadas por la 017 y reutilizadas: `psycopg[binary]==3.2.3`, `pandas==3.1.1`, `plotly==7.1.0`. Compatibilidad comprobada con `pip install --dry-run`.

**Storage**: ninguna tabla nueva en la base. La instantánea es un `.tar.gz` en un release de GitHub (`snapshot-latest`) y, localmente, en `data/snapshots/` (ignorado por Git).

**Testing**: `pytest` en el contenedor `tests` (con `pgserver`, `streamlit` y `plotly` añadidos a su imagen, fijados); `streamlit.testing.v1.AppTest` para el panel; `tests/notebook/check_dashboard.py` ampliado con el modo instantánea; un contenedor Linux limpio como entorno de Colab.

**Target Platform**: Docker Compose en Windows 11 y Linux (generación y pruebas); Google Colab (cuaderno); Streamlit Community Cloud (panel).

**Project Type**: pipeline de datos con cuaderno de análisis y un panel web de solo lectura; sin servicios nuevos en Compose.

**Performance Goals**: cuaderno en Colab de principio a fin en < 10 min incluyendo la instalación (SC-001); cada clic o movimiento del panel < 3 s (SC-012); paso de reproducción automática < 1 s (si no, no se ofrece); arranque en frío del panel < 20 s, con el motor en ≈ 5 s (medido 3,9-5,0 s) (SC-008); instantánea < 10 MB (medida 0,84 MB).

**Constraints**: el SQL no se duplica ni se traduce; sin entrada libre en el panel; nada sensible en la instantánea, el cuaderno ni el panel; el Jupyter propio no se expone; dependencias fijadas; nada se despliega antes de la enmienda aprobada.

**Scale/Scope**: 35.294 eventos reales, 22 consultas con nombre, 3 vistas, 1 cuaderno, 1 panel, 5 tablas en la instantánea.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Antes del diseño

| Principio / límite | Cómo lo cumple la 018 | Estado |
|--------------------|-----------------------|--------|
| I. Arquitectura local reproducible y superficie mínima | No añade servicios a Compose; `jupyter` solo gana un volumen de solo lectura (`./dashboard`). Modo local y remoto sin cambios. Nada se publica por el túnel público: ni la base, ni el broker, ni el Jupyter propio. Dependencias fijadas | ✅ |
| II. Al menos una vez, idempotente | No toca productor, consumidor ni escritura | ✅ n/a |
| III. Calidad con reglas explícitas | Los nulos no se rellenan con cero: un evento sin magnitud no pasa ningún filtro de magnitud y se cuenta aparte (`magnitude_null`) | ✅ |
| IV. Integración espacial | «Sin país asignado» es una categoría seleccionable, no un defecto ni un error | ✅ |
| V. Original y procedencia | La instantánea no se versiona en Git: vive en un release, con el procedimiento para regenerarla; no incluye `payload` ni peticiones | ✅ |
| VI. Aislamiento estricto de la reproducción | La instantánea no contiene sintéticos ni reproducción; el panel y el cuaderno no muestran datos de reproducción | ✅ |
| VII. Analítica del estado actual y comparación equivalente | Todo se calcula con SQL desde el estado actual; ventanas fijas de una hora UTC (días como suma exacta de 24 ventanas), fin excluido; mismos filtros en los dos periodos; días vacíos en el denominador; ND si la media es cero; cada vista declara periodo, filtros, unidad y registros sin valor, y la hora de referencia | ✅ |
| VIII. El contrato de la API | La API no cambia | ✅ n/a |
| IX. Evidencia ejecutada y costes sin beneficios inventados | Evidencia en `docs/evidence/018/`, pruebas de comportamiento; lo que solo se puede probar en Colab y en el alojamiento (S9, S17, S19) lo ejecuta la autora y no se da por superado por estar programado | ✅ |
| **Stack: componentes permitidos** | **Streamlit y Colab no están en la lista** | **⚠️ requiere enmienda 2.3.0** |
| **Stack: servidores cloud permanentes** | **Alojar el panel fuera del equipo contradice «única excepción: la VM de la base»** | **⚠️ requiere enmienda 2.3.0** |
| Stack: cuadernos | El cuaderno de Colab no lleva credenciales ni salidas guardadas; el Jupyter propio sigue en `127.0.0.1` con token | ✅ |
| Stack: biblioteca nueva | `pgserver` y `streamlit` resuelven requisitos de la spec (origen sin base y panel interactivo) y quedan fijadas | ✅ |
| Idioma y repositorio público | Código en inglés, textos y documentación en español; la instantánea solo lleva datos públicos (USGS y Natural Earth, ambos de dominio público); ninguna credencial | ✅ |

**Dos puertas abiertas, justificadas** en *Complexity Tracking*. Ninguna se salta: el borrador de la enmienda está en [research R12](research.md), la aplica una tarea propia, y **ningún despliegue público ocurre sin la aprobación expresa de la responsable** (FR-027, SC-010). Hasta entonces todo se construye y se prueba en local.

### Después del diseño

Revisado contra [research.md](research.md), [data-model.md](data-model.md) y los tres contratos:

- **VII**: el filtrado cruzado y el umbral fijo M ≥ 4 de la comparación mantienen la equivalencia entre periodos. Los experimentos lo muestran con 13 combinaciones. La falta de cobertura se declara (R4), no se oculta. ✅
- **III**: una selección por intervalo de magnitud deja fuera los eventos sin magnitud y los cuenta aparte. ✅
- **V y VI**: la instantánea se genera con una lista cerrada de columnas y falla si aparece un sintético o una columna fuera de la lista. ✅
- **I**: el volumen nuevo es del servicio opcional `jupyter`; S14 lo comprueba. El panel desplegado no es un servicio de la red de Compose. ✅
- **Riesgo declarado**: `pgserver` no se mantiene desde 2024-06 (R1). Se fija la versión, el arranque queda aislado en una función y el plan B (PostgreSQL del sistema) es un cambio local, que se activa solo si el *spike* S17 falla. ✅
- **Las dos puertas de Stack siguen abiertas** hasta la enmienda aprobada: es la condición de la tarea de despliegue, no una excepción silenciosa. ⚠️ (justificada)

## Project Structure

### Documentation (this feature)

```text
specs/018-colab-streamlit-dashboard/
├── spec.md
├── plan.md                         # este fichero
├── research.md                     # R1–R14
├── data-model.md                   # instantánea, manifiesto, filtros, cobertura, estado
├── quickstart.md                   # escenarios S1–S20
├── contracts/
│   ├── dashboard-parameters.md     # variables dash.* y semántica de filtrado cruzado
│   ├── snapshot-format.md          # archivo, verificación, publicación, refresco
│   └── panel-and-notebook.md       # panel Streamlit y cuaderno con dos orígenes
├── checklists/requirements.md
└── tasks.md                        # /speckit-tasks
```

### Source Code (repository root)

```text
dashboard/                              # NUEVO: paquete compartido, sin servicio de Compose
├── __init__.py
├── __main__.py                         # python -m dashboard snapshot generate|verify
├── engine.py                           # arranque del motor embebido, now() de referencia, rol, autocomprobación
├── queries.py                          # carga db/queries/dashboard.sql y ejecuta con parámetros
├── schema.py                           # constantes compartidas: tablas, columnas, entradas del archivo, versión (añadido al implementar)
├── params.py                           # filtros acotados, transiciones del clic (funciones puras)
├── snapshot.py                         # generar, verificar, descargar, manifiesto
├── figures.py                          # plantilla visual, kpi(), bullet(), formato español (de la 017)
└── requirements-colab.txt              # dependencias fijadas del modo instantánea

streamlit_app/                          # NUEVO: el panel (se despliega desde el repositorio)
├── app.py                              # pestañas, controles, estado
├── views.py                            # figuras de las tres vistas con clic y resalte
├── requirements.txt                    # compilado con pip-compile, Python 3.12
└── .streamlit/config.toml              # sin detalle de errores en el cliente, sin telemetría

.streamlit/config.toml                  # copia del anterior en la raíz: Streamlit solo lee la configuración del directorio de trabajo, que en el alojamiento es la raíz

db/
├── queries/dashboard.sql               # CAMBIA: 5 consultas parametrizadas + 3 nuevas (22)
└── sql/                                # sin cambios

notebooks/
├── 02-dashboard.ipynb                  # CAMBIA: celda de origen; las vistas no cambian
└── README.md                           # + cómo ejecutarlo en Colab y cómo refrescar la instantánea

compose.yaml                            # jupyter: + ./dashboard:/opt/observatory/dashboard:ro
.gitignore                              # + data/snapshots/

tests/
├── dashboard/                          # NUEVO
│   ├── __init__.py
│   ├── test_snapshot.py                # contenido, ausencia de sintéticos y de columnas prohibidas, verify
│   ├── test_engine.py                  # arranque real como root y sin privilegios, autocomprobación
│   ├── test_filters.py                 # listas cerradas, transiciones del clic y posiciones del control (funciones puras)
│   ├── test_app.py                     # AppTest: cambios de lista y deslizador, sin código ni trazas (imagen propia: Streamlit no cabe en la imagen `tests`)
│   ├── run_app_tests.sh                # construye esa imagen (python:3.12-slim + streamlit_app/requirements.txt + pytest) y ejecuta test_app.py
│   └── support.py                      # constructor de instantáneas pequeñas de prueba
├── db/
│   ├── test_dashboard_queries.py       # CAMBIA: 22 nombres; parámetros, filtros y cobertura frente a recuentos independientes
│   └── test_dashboard_snapshot_parity.py   # NUEVO: paridad con hora de referencia anterior a la real
├── notebook/
│   ├── check_dashboard.py              # CAMBIA: modo CHECK_ORIGIN=snapshot
│   └── run_snapshot_mode.sh            # NUEVO: contenedor Linux limpio sin variables de la base
├── benchmark/dashboard_benchmark.py    # CAMBIA: las tres consultas nuevas y una combinación de parámetros
├── __init__.py                         # NUEVO: hace que pytest use la raíz como base de importación y `tests/dashboard` no tape al paquete `dashboard`
├── requirements.in / requirements.txt  # CAMBIA: + pgserver, plotly (fijados). Streamlit NO: choca con el starlette de la API; va en streamlit_app/requirements.txt
└── Dockerfile                          # sin cambios previstos

docs/
├── report.md                           # + apartado «Cuadro de mando publicable (spec 018)»
└── evidence/018/                       # evidencia S1–S20; ya existe plan-experiments/

.specify/memory/constitution.md         # CAMBIA a 2.3.0 (tarea propia, con aprobación)
```

**Structure Decision**: el paquete `dashboard/` concentra lo que comparten el cuaderno, el panel y los comandos de la instantánea, de modo que el motor, los parámetros y la plantilla visual existen una sola vez. El panel vive en su propia carpeta porque el alojamiento lo despliega desde el repositorio. No hay servicios nuevos: la generación se ejecuta en el contenedor `jupyter`, que ya tiene el rol de solo lectura. Las importaciones del motor son perezosas, para que la imagen `jupyter` no necesite `pgserver`.

## Reparto para la implementación (CLAUDE.md)

- **Sesión principal `[A0]`**: la enmienda de la constitución y `CLAUDE.md`; `db/queries/dashboard.sql` (es el contrato que lo comparte todo) y su paridad con la 017; `dashboard/engine.py` y el *spike*; la generación sobre la base real; la publicación (con confirmación); todo lo que toca Docker, la base y el alojamiento; la suite completa una sola vez; la memoria, la evidencia y la integración.
- **Sonnet**: `dashboard/params.py` y `tests/dashboard/test_filters.py`; `dashboard/snapshot.py` y `test_snapshot.py`; el panel (`streamlit_app/`); el cuaderno; `tests/dashboard/test_app.py` y `test_engine.py`. Cada tarea con su lista de ficheros sin solapes.
- **Haiku**: READMEs, tablas de evidencia y tareas mecánicas.
- Nunca dos ejecuciones de `tests/db` a la vez; los agentes ejecutan solo sus ficheros.
- Lo que solo puede hacer la autora (Colab, el panel desplegado, las cuentas) se marca en `tasks.md` y **no se cierra por inferencia**.

## Riesgos principales

| Riesgo | Efecto | Mitigación |
|--------|--------|------------|
| `pgserver` sin mantenimiento desde 2024-06 y sin Python 3.13 | Colab o el alojamiento con Python 3.13 no pueden instalarlo | Versión fijada, comprobación de la versión de Python con mensaje claro, arranque aislado y plan B (PostgreSQL del sistema) |
| El motor embebido no arranca en Streamlit Cloud | No se puede alojar el panel | *Spike* S17 antes de construir el panel; plan B de R1; decisión con la autora |
| `display(HTML(...))` con plotly.js no se ve en Colab | El cuaderno no muestra figuras | La autora lo comprueba en S9 pronto; alternativa: el renderizador de Colab de Plotly |
| La selección por clic no llega en el despliegue | Sin desglose | Plan B de R10: listas cerradas equivalentes |
| Parametrizar el fichero altera la 017 | Cifras distintas contra la base | Invariante 1 de los parámetros y las pruebas de la 017 en cada cambio |
| Cobertura de datos escasa | El control temporal «enseña un hueco» | Se declara y se marca (R4); es una limitación de los datos, anotada en la memoria |
| Publicar algo sensible o alterado | No se puede deshacer del todo | Lista cerrada de columnas, `verify`, revisión S15 y confirmación expresa de la autora antes de cada publicación |

## Complexity Tracking

| Violación | Por qué hace falta | Alternativa más simple descartada |
|-----------|--------------------|-----------------------------------|
| Streamlit y Colab no están en los componentes permitidos (enmienda 2.3.0) | Es lo que pide la spec: panel con filtros y cuaderno ejecutable por terceros | Dejar el cuadro de mando solo local: no cumple el objetivo de acceso externo |
| Segunda excepción al límite de servicios cloud permanentes (alojar el panel) | El panel debe estar disponible sin el equipo de la autora encendido | Exponerlo por ngrok desde el equipo: contradice el principio I y solo funciona con el equipo encendido; exponer el Jupyter propio: ejecución arbitraria con la contraseña de lectura y ruta al túnel, descartado |
| Un motor SQL embebido (`pgserver`) en vez de reescribir las métricas | Mantiene **una** definición de las métricas: el SQL de la 017 sin cambios | pandas reescribiendo: dos definiciones que divergen; DuckDB: una capa de compatibilidad que mantener (16 de 19 sin cambios, R1) |
| Un paquete `dashboard/` y una carpeta `streamlit_app/` nuevos | El motor, los parámetros y la plantilla se comparten entre el cuaderno y el panel | Duplicarlos en el cuaderno y en el panel: se desincronizan |
