# Implementation Plan: Pulido del panel de Streamlit

**Branch**: `022-panel-polish` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/022-panel-polish/spec.md`

## Summary

Quince mejoras (M1 a M15) del panel de Streamlit de la spec 021, sin cambiar la base ni el formato de la instantánea.
La única que toca código compartido con el cuaderno de entrega es M2: un periodo nuevo «últimos 30 días completos»
(`last-30d`) en `dashboard/delivery.periods()`, que pasa a ser el de apertura en el panel y en el cuaderno (decisión de
la aclaración). Cada periodo lleva `kind` y `ref_label` explícitos, `panel_data.period_info` usa `kind`, y
`delivery.js` usa `ref_label`. El resto son cambios de presentación en `streamlit_app/` (CSS sobre los `data-testid` de
Streamlit 1.68, mapa con proporción fija y zoom, minigráficas con margen y regla de 5 puntos, rótulos aclarados,
cabecera plegable en móvil, filtros que no aplican ocultos con una sola nota, retoques de gráficas), documentación
(README, nota para la entrega, comprobación de noviembre) y evidencia ampliada (siete tamaños de pantalla, prueba del
botón del lateral, capturas antes y después). Detalle de decisiones en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (panel y `dashboard/`); JavaScript ES5 del cuaderno (`dashboard/assets/delivery*.js`);
CSS; Node.js solo para capturas (`playwright-core`) y para la paridad Python–JavaScript en las pruebas.

**Primary Dependencies**: Streamlit 1.68.0 y Plotly 7.1.0 (fijados en `streamlit_app/requirements.txt`; sin cambios);
`playwright-core` con el Chrome instalado para las capturas.

**Storage**: instantánea pública v2 (solo lectura, motor embebido). Sin cambios de formato.

**Testing**: pytest en el contenedor `tests` (`tests/unit/test_delivery_page.py`) y en la imagen propia del panel
(`bash tests/dashboard/run_app_tests.sh`: `test_app.py`, `test_aggregate.py`, `test_panel_data.py`,
`test_panel_queries.py`); `docs/evidence/022/capture.mjs` para medidas y capturas.

**Target Platform**: navegador (escritorio, portátil, tableta y móvil) sobre Streamlit Community Cloud; desarrollo en
Windows 11 con Docker Desktop y Git Bash.

**Project Type**: aplicación web de solo lectura (panel) + componente HTML del cuaderno.

**Performance Goals**: sin cambios respecto a la 021 (carga inicial dominada por la descarga de la instantánea).

**Constraints**: letra mínima de 14 px; sin desplazamiento horizontal; sin peticiones externas nuevas (el mapa sigue con
el contorno local); textos visibles en español; nada contra la base en uso; formato de la instantánea intacto.

**Scale/Scope**: 3 páginas, 7 tamaños de ventana (21 combinaciones medidas), ~10 ficheros de código y 3 de documentación.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio / norma | Cómo se cumple | Estado |
|---|---|---|
| I. Arquitectura local y superficie mínima; 2.3.0 (panel fuera, sin credenciales) | Sin servicios nuevos, sin CDN para el mapa, sin conexión a la base; el panel sigue leyendo solo la instantánea pública. | Cumple |
| VII. Analítica y comparación equivalente | `last-30d` son días UTC completos hasta el último completo; la referencia aplica los mismos filtros (misma `period_bounds`); ND con referencia 0 (sin cambios en `_change` / `_kpi`, con pruebas nuevas); la declaración sigue diciendo periodo, filtros, unidad y registros sin valor, y avisa de periodo incompleto. Los rótulos aclarados (M6) refuerzan «todo resultado indica periodo y ámbito». | Cumple |
| IX. Evidencia ejecutada | Medidas, capturas y salidas de pruebas en `docs/evidence/022/`; la documentación solo afirma «una sola pantalla» donde la medida lo confirma (M10). | Cumple |
| Idioma y repositorio público | Código en inglés, textos en español; ninguna IP, token, nombre de cuenta ni ruta propia en ficheros versionados; las órdenes para Azure se escriben sin datos de conexión. | Cumple |
| Enmienda 2.5.0 (cuaderno versionado ejecutado) | El cambio de periodos llega al cuaderno por decisión de la autora. Su salida versionada queda desfasada hasta que ella lo vuelva a ejecutar contra la base en uso; se anota en `notebooks/README.md` y en el informe final como tarea de la autora. No es una desviación: el código del cuaderno no cambia, solo `dashboard/`. | Cumple, con tarea pendiente de la autora |
| Paridad panel–cuaderno (spec 021) | `aggregate.py` y `delivery_aggregate.js` no cambian de lógica; `test_aggregate.py` añade el periodo `last-30d` a la paridad. | Cumple |

Sin desviaciones: la tabla de complejidad queda vacía.

**Re-evaluación tras la fase 1**: el diseño (data-model, contratos, quickstart) no añade dependencias ni servicios y
mantiene el formato de la instantánea. Sigue cumpliendo.

## Project Structure

### Documentation (this feature)

```text
specs/022-panel-polish/
├── plan.md              # este fichero
├── research.md          # fase 0
├── data-model.md        # fase 1: periodo, serie de minigráfica, medida de pantalla
├── quickstart.md        # fase 1: escenarios V1–V14
├── contracts/
│   ├── periods.md       # contrato de delivery.periods() / default_filters() / period_info()
│   └── panel-ui.md      # cambios de interfaz del panel respecto al contrato de la 021
└── tasks.md             # fase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
dashboard/
├── delivery.py              # M2: periodo last-30d, kind, ref_label, apertura
├── panel_data.py            # M2: period_info usa kind; periodo anterior de 30 días
└── assets/delivery.js       # M2: usa period.ref_label (con respaldo a refLabel)

streamlit_app/
├── app.py                   # M5 spinner; M12 filtros ocultos con nota única
├── layout.py                # M3/M8 minigráfica y regla de 5 puntos; M11 cabecera plegable
├── phenomenon.py            # M2 ref_label; M4 mapa; M7 barras; M10 alturas; M13; M14
├── quality.py               # M6 rótulos de ámbito; M8
├── pipeline.py              # M6 rótulo y frase; M8; M9; M15
└── style.css                # M1 botón del lateral; M3; M11; M12; M15

tests/
├── unit/test_delivery_page.py      # periodo last-30d y apertura
└── dashboard/
    ├── test_panel_data.py          # periodo anterior de 30 días, ND con referencia 0
    ├── test_aggregate.py           # paridad con last-30d
    └── test_app.py                 # apertura, regla de 5 puntos, rótulos, nota de filtros

docs/evidence/022/                  # capture.mjs, screens/, measures.json, sidebar/, november-coverage.md, salidas
README.md                           # M5 despertar; M10 en qué ventanas cabe «Fenómeno»
notebooks/README.md                 # nota para la entrega (M5) y cambio de periodo del cuaderno (M2)
```

**Structure Decision**: sin carpetas nuevas de código; los cambios viven en los módulos existentes del panel y en
`dashboard/`. La evidencia y su script de captura van en `docs/evidence/022/`.

## Reparto de agentes (CLAUDE.md, orquestación)

- **Sesión principal**: plan, tareas, modelo de datos, M2 en `dashboard/` (toca paridad y cuaderno), arranque del panel
  local, capturas y medidas, comprobación de noviembre en local, suite completa una vez, evidencia e integración.
- **Sonnet** (código y pruebas, ficheros sin solapar): (a) `layout.py` + `style.css` (M1, M3, M8, M11, M12-CSS);
  (b) `phenomenon.py` (M4, M7, M13, M14); (c) `quality.py` + `pipeline.py` (M6, M9, M15); (d) pruebas de `tests/dashboard/`.
- **Haiku**: `docs/evidence/022/capture.mjs` (ampliar tamaños y modo `sidebar`) y textos de README / `notebooks/README.md`.
- Nunca dos ejecuciones de `run_app_tests.sh` a la vez; los agentes ejecutan solo su fichero de pruebas.

## Complexity Tracking

Sin desviaciones constitucionales.
