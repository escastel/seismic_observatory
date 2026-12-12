# Implementation Plan: Panel de Streamlit en tres páginas

**Branch**: `021-streamlit-pages` | **Date**: 2026-12-12 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/021-streamlit-pages/spec.md`

## Summary

El panel de `streamlit_app/` pasa de tres pestañas con ventanas cortas (spec 018) a **tres páginas con navegación y filtros
en el lateral izquierdo**: «Fenómeno», «Calidad del dato» y «Tubería», con el diseño de los mockups, para divulgación. Sigue
leyendo solo la instantánea v2 con el motor embebido de la 018 (carga, verificación, autocomprobación y recarga sin reinicio
se conservan).

1. **«Fenómeno» con las mismas cifras que el cuaderno**: el panel extrae con la misma consulta (`delivery-events` de
   `db/queries/delivery.sql`), prepara con la misma función (`delivery.pack()`) y agrega con un **módulo Python nuevo,
   `dashboard/aggregate.py`, traducción literal de `dashboard/assets/delivery_aggregate.js`** con la misma salida. Una prueba
   compara Python y JS (con `node` y `tests/notebook/aggregate_cli.js`) en el periodo por defecto y en ≥ 6 combinaciones,
   sobre una instantánea sintética y sobre la real de `data/snapshots/`. Como el cuaderno ya demuestra que su pandas = JS
   (comprobador de la 020, punto 8), panel = JS = cuaderno ([R2](research.md)). El cuaderno entregado **no se toca**.
2. **«Calidad del dato» y «Tubería»** salen de un fichero nuevo de consultas con nombre, **`db/queries/panel.sql`**, sin
   parámetros y con granularidad diaria; el panel suma los días del periodo elegido. `dashboard.sql` no se toca (la
   instantánea publicada guarda su huella y sus resultados para la autocomprobación) y `delivery.sql` tampoco (es el contrato
   del cuaderno entregado) ([R4](research.md)). Se reutiliza `source-depth-10km-by-magnitude` de `dashboard.sql`, que ya es
   de todo el histórico.
3. **Diseño**: CSS propio inyectado (márgenes compactos, letra grande, rejilla que se reparte en 2 columnas en tableta y en 1
   en móvil), alturas de gráfico fijadas para que «Fenómeno» quepa a 1920×1080, la paleta del cuaderno (4 colores) y el mapa
   sobre `dashboard/assets/world_outline.json`, sin teselas ([R7, R8](research.md)).
4. **Se retira** el diseño de la 018 (ventanas, clics, deslizador) y sus pruebas; `dashboard.sql`, `params.py` y
   `test_filters.py` se quedan porque los usan la autocomprobación de la instantánea y las pruebas de la base.
5. **Pruebas** en el contenedor del panel (`tests/dashboard/run_app_tests.sh`, al que se añade `nodejs` de Debian para la
   paridad); **capturas** con `playwright-core` desde el scratchpad y el Chrome instalado contra el panel servido por un
   contenedor de un solo uso; evidencia P1–P16 en `docs/evidence/021/`; guía local de despliegue (ignorada).

Sin enmienda constitucional: el panel sigue dentro de la segunda excepción (2.3.0) y no cambia el formato de la instantánea.

## Technical Context

**Language/Version**: Python 3.12 (imagen del panel y Streamlit Community Cloud); SQL de PostgreSQL 16 (motor embebido
`pgserver` 0.1.4); JavaScript ES2017 solo como referencia en la prueba de paridad (Node de Debian en la imagen de pruebas).

**Primary Dependencies**: las fijadas en `streamlit_app/requirements.txt`: Streamlit 1.68.0 (`st.navigation`/`st.Page`,
`st.session_state`), plotly 7.1.0, pandas 3.1.1, psycopg 3.2.3, pgserver 0.1.4. **Ninguna biblioteca nueva** en el panel.
Herramientas fuera del repositorio: `nodejs` (paquete de Debian, solo en la imagen de pruebas del panel) y `playwright-core`
(npm, en el scratchpad) con el Chrome instalado del equipo.

**Storage**: ninguna tabla, columna ni cambio de formato de la instantánea. Ficheros nuevos versionados:
`db/queries/panel.sql`, `dashboard/aggregate.py`, `dashboard/panel_data.py`, `streamlit_app/` reescrito (`app.py`,
`layout.py`, `phenomenon.py`, `quality.py`, `pipeline.py`, `style.css`), pruebas en `tests/dashboard/`, evidencia en
`docs/evidence/021/`. Sin versionar: guía `docs/evidence/021/author-steps.md` (ya ignorada por el patrón de `.gitignore`),
mockups y rúbrica.

**Testing**: pytest + `streamlit.testing.v1.AppTest` en la imagen del panel (sin red); paridad Python/JS con `node`;
recuentos independientes con `csv`/pandas sobre la instantánea; capturas con `playwright-core` (1920×1080, 1024×768,
390×844) midiendo `scrollHeight`/`scrollWidth`. La suite general (`tests` y `tests/db`) la ejecuta la sesión principal una
vez al final.

**Target Platform**: Streamlit Community Cloud (Linux, Python 3.12) y la imagen local del panel; navegadores de escritorio,
tableta y móvil.

**Project Type**: aplicación web de solo lectura (Streamlit) sobre un paquete Python compartido con el cuaderno.

**Performance Goals**: arranque en frío < 20 s (el de la 018); tras la primera carga, cambiar un filtro redibuja la página
en < 3 s (SC-005); la agregación de un filtro sobre ~45 000 eventos M ≥ 4 en < 0,5 s.

**Constraints**: sin credenciales, base, broker ni API; sin entrada libre; sin servicios externos de mapas; nada contra
Azure; LF; nombres en inglés y textos en español; «Fenómeno» en una pantalla 1920×1080; sin cambiar el formato v2.

**Scale/Scope**: instantánea v2 de 51 917 eventos (47 585 del catálogo, 4 332 del feed), 54 709 versiones, 9 523 consultas a
USGS (desde el 2026-11-15) y 2 en cuarentena; 3 páginas; 4 + 4 + 4 KPI; 5 + 3 + 1 visualizaciones más el diagrama y la
tabla del perfil; 7 consultas nuevas.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio / límite | Cómo se cumple | Estado |
|---|---|---|
| I. Arquitectura local y superficie mínima | El panel no abre puertos propios ni toca el stack; se aloja fuera solo por la segunda excepción. | Cumple |
| II. Escritura idempotente y versionada | No escribe nada. | No aplica |
| III. Calidad con reglas explícitas | «Calidad» muestra las reglas existentes (marcas, cuarentena) y las decisiones del cuaderno; no crea reglas nuevas ni cambia datos. | Cumple |
| IV. Integración espacial verificable | País de `country_id` (Natural Earth) y «En el mar (sin país)»; `place` solo se muestra en el tooltip. | Cumple |
| V. Original y procedencia | «Tubería» muestra el registro de consultas a USGS de la instantánea. | Cumple |
| VI. Aislamiento de la reproducción | La instantánea no lleva eventos de reproducción; las consultas de selección para la reproducción (`purpose = 'replay_selection'`) se excluyen de «Tubería» y se dice. | Cumple |
| VII. Analítica del estado actual y comparación equivalente | Todo sale de consultas sobre el estado actual; serie diaria = 24 ventanas horarias; mismos filtros en ambos periodos; ND con referencia 0; declaración de periodo, filtros, unidad y sin valor; aviso de periodo incompleto y de que no es predicción. En «Calidad» los filtros que no aplican se declaran. | Cumple |
| VIII. Contrato de la API | El panel no usa la API. | No aplica |
| IX. Evidencia ejecutada | P1–P16 con salida o captura en `docs/evidence/021/`; tabla de la rúbrica. | Cumple |
| Segunda excepción (2.3.0) | Solo lectura, sin credenciales ni conexión, solo la instantánea pública, sin entrada libre, sin sintéticos ni reproducción. | Cumple |
| Biblioteca nueva | Ninguna en el panel; `nodejs` solo en la imagen de pruebas (como en la 020). | Cumple |
| Idioma y repositorio público | Código en inglés, textos en español; sin secretos ni IP; mockups y rúbrica fuera de Git. | Cumple |

**Resultado**: pasa sin desviaciones. Ninguna enmienda necesaria (vamos por la 2.5.0).

**Re-check tras el diseño (fase 1)**: el diseño no añade dependencias, conexiones ni datos; `panel.sql` sigue las reglas de
evento real de `delivery.sql`; pasa.

## Project Structure

### Documentation (this feature)

```text
specs/021-streamlit-pages/
├── plan.md              # este fichero
├── research.md          # R1–R12
├── data-model.md        # estado de filtros, resúmenes por página, perfil
├── quickstart.md        # escenarios P1–P16
├── contracts/
│   ├── panel-queries.md # consultas con nombre de db/queries/panel.sql
│   ├── aggregate.md     # dashboard/aggregate.py ≡ delivery_aggregate.js
│   └── panel-ui.md      # páginas, filtros, textos fijos y composición
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
db/queries/
├── dashboard.sql        # sin cambios (autocomprobación de la instantánea)
├── delivery.sql         # sin cambios (cuaderno entregado)
└── panel.sql            # NUEVO: consultas de Calidad y Tubería
dashboard/
├── aggregate.py         # NUEVO: traducción de assets/delivery_aggregate.js
├── panel_data.py        # NUEVO: carga de eventos, consultas de panel.sql y sumas por periodo
├── delivery.py          # sin cambios (periods, default_filters, pack)
└── assets/              # sin cambios (world_outline.json se reutiliza)
streamlit_app/
├── app.py               # REESCRITO: carga de la instantánea (de la 018), lateral, navegación
├── layout.py            # NUEVO: CSS, paleta, KPI con minigráfica, declaración, pie del lateral
├── phenomenon.py        # NUEVO: página «Fenómeno»
├── quality.py           # NUEVO: página «Calidad del dato»
├── pipeline.py          # NUEVO: página «Tubería»
├── style.css            # NUEVO: rejilla, letra, responsivo
└── views.py             # BORRADO (diseño de la 018)
tests/dashboard/
├── run_app_tests.sh     # + nodejs en la imagen; monta data/snapshots en solo lectura si existe
├── support.py           # instantánea sintética: añade lat/lon/place y versiones (v2)
├── test_app.py          # REESCRITO para las tres páginas
├── test_aggregate.py    # NUEVO: paridad Python/JS y casos límite
├── test_panel_queries.py # NUEVO: panel.sql frente a recuentos independientes
├── test_panel_data.py   # NUEVO: sumas por periodo y referencias de panel_data
└── test_engine.py, test_filters.py, test_snapshot*.py  # sin cambios
docs/evidence/021/       # P1–P16, capturas, tabla de la rúbrica
```

**Structure Decision**: se mantiene el paquete compartido `dashboard/` (lógica sin Streamlit, probable con pytest) y
`streamlit_app/` solo con presentación, como en la 018. Una página por módulo, registradas con `st.navigation`.

## Orquestación (CLAUDE.md)

- Sesión principal: plan, tareas, modelo de datos, `panel.sql` revisado contra la instantánea real, imagen de pruebas,
  capturas, evidencia, memoria e integración.
- Haiku: `db/queries/panel.sql` y su contrato de pruebas de recuento (SQL mecánico), borrado del diseño antiguo.
- Sonnet: `dashboard/aggregate.py` + paridad; `dashboard/panel_data.py`; cada página; `test_app.py`.
- Dos agentes a la vez solo con ficheros disjuntos (ver `tasks.md`). Nadie ejecuta `tests/db` salvo la sesión principal.

## Complexity Tracking

Sin desviaciones constitucionales que justificar.
