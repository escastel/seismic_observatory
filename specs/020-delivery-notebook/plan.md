# Implementation Plan: Cuaderno de entrega

**Branch**: `020-delivery-notebook` | **Date**: 2026-12-12 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/020-delivery-notebook/spec.md`

## Summary

Un único cuaderno, `notebooks/03-entrega.ipynb`, con cinco fases (objetivo, extracción, calidad y limpieza, cuadro de mando,
conclusiones) pensado para el nivel Excelente de los 7 criterios de la rúbrica RA2 y para un público de divulgación.

1. **Extracción** con SQLAlchemy + psycopg y credenciales del entorno, desde un fichero nuevo de consultas con nombre,
   `db/queries/delivery.sql`: solo las columnas necesarias, LEFT JOIN con `core.dim_country` y, en modo base, **coordenadas
   extraídas del JSON original** en la propia consulta, con comprobación de que coinciden con las columnas ([R3, R4](research.md)).
2. **Calidad y limpieza** visibles en el cuaderno: perfil antes de limpiar, decisiones justificadas («En el mar (sin país)»,
   profundidades negativas conservadas y señaladas, nulos como ND), variables derivadas y un DataFrame agregado por visualización.
3. **Cuadro de mando** como **componente HTML autónomo** (plotly.js incrustado, datos de M ≥ 4 desde 2024 en JSON y un JS pequeño
   que filtra y agrega): los filtros de periodo, magnitud y país o mar actualizan todo **también en el HTML exportado y en Colab**.
   Se muestra en el cuaderno y se guarda como HTML a pantalla completa con el diseño del mockup ([R1, R2, R6](research.md)).
4. **Conclusiones** generadas con las cifras del cuadro de mando.
5. **Dos modos** con el mismo código: base (lo que se entrega) e instantánea v2 para Colab; etiqueta nueva `dashboard-colab-3`
   (con permiso). Se borran los cuadernos 01 y 02 y se actualiza lo que los menciona.

**Propuesta para tu decisión (criterio 6)**: opción A de [R1](research.md): el componente autónomo dentro del cuaderno y como HTML.
Es la única que cumple a la vez «los filtros actualizan todo» y «funciona en el HTML exportado» sin servidor ni bibliotecas nuevas.
El panel de Streamlit (spec C) queda como complemento: no damos por hecho que cuente para la rúbrica.

## Technical Context

**Language/Version**: Python 3.11 (contenedor `jupyter` y `tests`), 3.12 (prueba del modo instantánea) y la de Colab (3.12 o 3.13,
motor auxiliar ya resuelto en la 018); SQL de PostgreSQL 16; JavaScript ES2017 sin dependencias (navegador y Node).

**Primary Dependencies**: pandas 3.1.1 y plotly 7.1.0 (ya fijadas); **nueva: SQLAlchemy 2.1.10** (requisito literal de la rúbrica),
fijada en `jupyter/requirements.in`/`.txt` y `dashboard/requirements-colab.txt`. plotly.js sale del propio paquete `plotly`. Node
solo en la imagen de prueba (paquete `nodejs` de Debian), no en el repositorio.

**Storage**: ninguna tabla ni columna nueva. Ficheros nuevos versionados: `db/queries/delivery.sql`, `dashboard/delivery.py`,
`dashboard/assets/*`, `dashboard/build_world_outline.py`, `deploy/export-delivery.sh`, `tests/notebook/check_delivery.py`, pruebas.
Sin versionar: `data/exports/` (ya ignorado) y la guía local `docs/evidence/020/author-steps.md` (se añade un patrón a `.gitignore`).

**Testing**: pytest en el contenedor `tests` (`tests/unit`, `tests/db` contra la base de pruebas local); comprobador del cuaderno en
el contenedor `jupyter` (modo base local) y en un contenedor limpio sin red (modo instantánea, con Node); captura con Chromium sin
interfaz.

**Target Platform**: Jupyter en Docker (Windows 11 y Linux), Google Colab y cualquier navegador moderno para el HTML.

**Project Type**: cuaderno de análisis más un componente de cuadro de mando reutilizable dentro del paquete `dashboard/`.

**Performance Goals**: cuaderno completo < 3 min en modo base local y < 5 min en modo instantánea; redibujado tras un filtro < 0,5 s
con la vista anual (≈ 15 000 puntos); HTML autónomo < 12 MB.

**Constraints**: nada contra Azure desde la sesión; sin secretos ni IP en salidas; sin recursos externos en el HTML; una pantalla
1920×1080; LF; nombres en inglés y textos en español.

**Scale/Scope**: unos 55 000 eventos reales desde 2024 (≈ 45 000 con M ≥ 4); 6 consultas nuevas; 1 cuaderno; 5 visualizaciones y
4 KPI.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Antes del diseño

| Principio / límite | Cómo lo cumple la 020 | Estado |
|---|---|---|
| I. Local reproducible | Ningún servicio nuevo ni cambio de Compose; el contenedor `jupyter` sigue con el rol de lectura, en `127.0.0.1` y con token | ✅ |
| II. Idempotencia | Solo lectura | ✅ n/a |
| III. Calidad con reglas | Nulos como ND y contados aparte; negativas conservadas y señaladas; 10 km señalado sin cambiarlo; nada se borra | ✅ |
| IV. Integración espacial | El país viene del punto en polígono ya hecho; «En el mar (sin país)» con su explicación; `place` solo se muestra | ✅ |
| V. Original y procedencia | Las coordenadas se leen del JSON original conservado; la copia ejecutada va a `data/exports/` (no se versiona) | ✅ |
| VI. Reproducción aislada | Las consultas nunca leen `replay`; sin sintéticos. La celda de reproducción de 01 no pasa (no es divulgación) | ✅ |
| VII. Analítica y comparación | Serie diaria = suma de 24 ventanas UTC; mismo periodo del año anterior con los mismos filtros; días sin eventos = 0; ND con referencia 0; mapa, gráficos y KPI con los mismos filtros; declaración con periodo, filtros, unidad y sin valor; aviso de periodo incompleto y de que no es predicción | ✅ |
| VIII. Contrato de la API | No se toca | ✅ n/a |
| IX. Evidencia ejecutada | Escenarios N1–N16 con evidencia en `docs/evidence/020/`; pruebas de comportamiento (resultados, no texto del código) | ✅ |
| Stack: biblioteca nueva | SQLAlchemy resuelve un requisito literal de la rúbrica (fuente normativa) y queda fijada | ✅ |
| Stack: cuadernos | Sin salidas en Git; copia ejecutada en `data/exports/` sin secretos. **Enmienda 2.5.0 (tras el merge)**: el cuaderno se versiona ejecutado contra la base en uso y sus HTML en `notebook-html/`, publicados con `deploy/publish_delivery.py` (fase 11 de tasks.md) | ✅ |
| Stack: instantánea y Colab | Sin cambios en la instantánea; Colab como superficie de solo lectura | ✅ |
| Repositorio público | La rúbrica y el mockup siguen fuera de Git; la guía de la autora no se versiona | ✅ |
| Idioma | Código y nombres en inglés; Markdown y textos visibles en español | ✅ |

### Después del diseño

Sin desviaciones. Puntos vigilados:

- **Agregación en dos lenguajes** (pandas y JS): no contradice ningún principio, pero es un riesgo de divergencia. Se controla con la
  prueba de equivalencia N5 y con el contraste SQL de N1/N7 (`delivery-default-summary`).
- **`delivery.sql` frente a `dashboard.sql`**: el principio VII no exige un único fichero; ambos siguen las mismas reglas (evento real,
  UTC, ND). Se separa porque la instantánea guarda el resultado de cada consulta de `dashboard.sql` ([R4](research.md)).
- **Pruebas en local sin cambiar de modo**: el modo base local se prueba con contenedores de un solo uso apuntando explícitamente a la
  base local (`docker compose --profile notebook run --rm -e DB_HOST=postgres -e DB_PORT=5432 jupyter …` y `tests` con
  `-e PGHOST=postgres`), sin `compose.remote-db.yaml`, así que el stack sigue en remoto y nada llega a Azure. Si prefieres que pase el
  stack a modo local, te pediré permiso antes.

No hace falta enmienda constitucional.

## Project Structure

### Documentation (this feature)

```text
specs/020-delivery-notebook/
├── plan.md              # este fichero
├── research.md          # R1–R9
├── data-model.md        # conjuntos del cuaderno, filtros, agregados, carga JSON, copia de entrega
├── quickstart.md        # escenarios N1–N16
├── contracts/
│   ├── delivery-queries.md   # db/queries/delivery.sql
│   ├── delivery-page.md      # componente HTML y reglas de agregación
│   └── delivery-notebook.md  # celdas, comprobador y exportación
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
notebooks/
├── 03-entrega.ipynb            # NUEVO, sin salidas (01 y 02 se borran)
└── README.md                   # reescrito para 03
db/queries/
├── delivery.sql                # NUEVO (R4)
└── dashboard.sql               # solo el comentario de cabecera
dashboard/
├── delivery.py                 # NUEVO: pack, periods, render, make_engine
├── build_world_outline.py      # NUEVO: genera assets/world_outline.json
├── assets/                     # NUEVO: delivery.css, delivery.js, delivery_aggregate.js, world_outline.json
├── requirements-colab.txt      # + SQLAlchemy
└── figures.py                  # solo el comentario
streamlit_app/app.py, views.py  # solo comentarios
jupyter/requirements.in, .txt   # + SQLAlchemy
deploy/export-delivery.sh       # NUEVO (R9)
tests/
├── notebook/check_delivery.py  # NUEVO (sustituye a check_dashboard.py, que se borra)
├── notebook/run_snapshot_mode.sh  # 03 + Node + SQLAlchemy
├── db/test_delivery_queries.py # NUEVO
└── unit/test_delivery_page.py, test_world_outline.py  # NUEVOS
README.md, docs/report.md       # enlaces y sección del cuaderno de entrega
.gitignore                      # docs/evidence/*/author-steps.md
specs/019-fresh-comparable-data/tasks.md  # marcar T032
```

**Structure Decision**: el análisis (perfil, limpieza, variables derivadas, `aggregate()`) vive **en las celdas del cuaderno**, a la
vista del evaluador. En `dashboard/` va solo lo reutilizable y que no es análisis: la conexión, el empaquetado de datos y el componente
HTML, que la spec C podrá reutilizar.

## Orquestación (CLAUDE.md)

| Trabajo | Quién |
|---|---|
| Plan, tareas, modelo de datos, `delivery.sql` (lo valida la sesión contra la base local), cuaderno (texto y celdas), ejecuciones con Docker, evidencias, memoria, integración | Sesión principal |
| `dashboard/delivery.py`, assets JS/CSS, `check_delivery.py`, `export-delivery.sh`, pruebas unitarias | Agentes Sonnet en segundo plano, ficheros sin solapar |
| `build_world_outline.py`, `tests/db/test_delivery_queries.py`, cambios de documentación y comentarios, requisitos | Agentes Haiku |

## Complexity Tracking

Sin violaciones de la constitución que justificar.
