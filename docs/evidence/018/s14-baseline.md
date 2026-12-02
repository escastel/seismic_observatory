- Observado (UTC): 2026-12-02T21:49:43Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (con cambios de T002 a T004 sin commit; **ninguno toca código ni el cuaderno**)
- Equipo: MINGW64_NT-10.0-26300 3.5.4-cbe555e0.x86_64 · Docker 29.1.3 · Compose 2.40.3-desktop.1

# S14 · Estado «antes» de la 018 (T005)

- **Cuaderno 02 contra la nube** (`check_dashboard.py`, modo remoto): código de salida **0**, 8,7 s. Vista 1: 4 KPI y 3 gráficos; vista 2: 4 KPI y 2 gráficos; vista 3: 4 KPI y 2 gráficos; solo trazas `bar` e `indicator`; exportación de 5,3 MB sin scripts externos.
- **Exposición** (`check_exposure.sh`, dos modos): código de salida **0**, 4,3 s. Detalle en [s14-exposure-before.md](s14-exposure-before.md).
- **Estructura de las figuras** (sin valores): [s14-figure-structure-before.txt](s14-figure-structure-before.txt), generada con [figure_structure.py](figure_structure.py). Se compara en T019.
- **Limitación**: `CHECK_FORBIDDEN_WORDS` no se pasó (el nombre de la cuenta de administración no se escribe en ningún fichero); esa comprobación la repite la usuaria o se da el valor en la orden al ejecutarla en T019/T034.
- **Suite completa**: no se ejecuta aquí; la referencia de `main` es la evidencia de la 017 (suite en verde al mergear el PR #20).
