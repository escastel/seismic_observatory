- Observado (UTC): 2026-12-02T22:15:39Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (cambios sin commit)

# S8 · El cuaderno en modo instantánea y en modo base (T016 a T019)

| Comprobación | Esperado | Observado |
|--------------|----------|-----------|
| Modo instantánea en imagen limpia `python:3.12-slim` + `dashboard/requirements-colab.txt`, **sin variables de base y con `--network none`** (`tests/notebook/run_snapshot_mode.sh`) | código 0; solo `bar` e `indicator`; ≤ 4 KPI y ≤ 3 gráficos por vista; sin secretos ni IPv4; los KPI de las tres vistas igual a `expected.json` | **superado** en ≈ 11 s: 4, 7 y 4 KPI iguales a `expected.json`; 3, 2 y 2 gráficos; HTML exportado de 5,3 MB sin scripts externos |
| Modo base contra la nube (`check_dashboard.py`, como en T005) | sin regresión | **superado** (8,7 s), mismas cifras de estructura que en T005 |
| Estructura de las figuras del modo base, antes y después del refactor de `figures.py` | idéntica | **idéntica** (`diff` de [antes](s14-figure-structure-before.txt) y [después](s14-figure-structure-after-base.txt) vacío) |
| `dashboard/figures.py` frente a las celdas originales con entradas fijas (A4, script desechable fuera del repositorio) | mismo JSON de figuras | **idéntico**; `show()` igual salvo los identificadores aleatorios de los div |
| El cuaderno se versiona sin salidas | 0 celdas con salidas | **0** (pasó de 5 MB a 34 KB; la 017 lo había versionado con salidas) |
| FR-006: el cuaderno y `dashboard/` no recalculan ninguna cifra | sin cálculos de métricas | las celdas de las vistas solo cambian por `+ ORIGIN_NOTE`; el SQL sigue siendo la única definición |

## Revisión visual (Chrome sin interfaz, 1300 px)

Capturas: [modo instantánea, completa](screens/notebook-snapshot-full.png) y [modo base, hasta la vista 2](screens/notebook-base.png). **Vistas 1, 2 y 3 sin solapes ni textos cortados**; la línea de declaración de cada vista muestra «instantánea del 2026-12-02 22:01 UTC, hace 0 días; no son los datos de la base en vivo»; la insignia «Open in Colab» y la sección «Cómo ejecutarlo» se ven bien. El modo base no lleva esa nota.

**Defecto encontrado y corregido**: en el modo instantánea la celda de origen mostraba un bloque rojo con un aviso de `platformdirs` (`XDG_RUNTIME_DIR` sin definir) al arrancar `pgserver`; ruido para quien lee. Se filtra en `dashboard/engine.py` y desaparece del HTML (0 apariciones).

## Sin ejercitar todavía

El aviso de antigüedad (más de 7 días), la parada por versión de Python y `git clone` de la etiqueta `dashboard-colab-1` (la etiqueta aún no existe: T030/T031 en Colab, a cargo de la usuaria).
