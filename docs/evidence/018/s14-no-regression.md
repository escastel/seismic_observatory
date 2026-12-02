- Observado (UTC): 2026-12-02T22:45:44Z
- Rama y commit: 018-colab-streamlit-dashboard @ 30ccf8a (más cambios sin commit)

# S14 · Lo que ya funcionaba sigue funcionando (T034)

| Comprobación | Antes (T005) | Después | Resultado |
|--------------|--------------|---------|-----------|
| Cuaderno 02 contra la nube, `check_dashboard.py` (modo remoto) | código 0; 4/4/4 KPI; 3/2/2 gráficos | código **0**; mismos KPI y gráficos (8,7 s) | sin regresión |
| Estructura de las figuras del modo base | [antes](s14-figure-structure-before.txt) | [después](s14-figure-structure-after-base.txt): `diff` vacío | idéntica |
| `check_exposure.sh` en los dos modos | código 0 ([antes](s14-exposure-before.md)) | código **0** ([después](s14-exposure-after.md)) | el informe es **idéntico** salvo la cabecera: ningún 5432 publicado, `db-tunnel` sin puertos, `jupyter` y API solo en 127.0.0.1 |
| `git diff main --stat` de `compose.yaml`, `compose.remote-db.yaml` y `compose.dev.yaml` | — | **solo** `compose.yaml`, 3 líneas: el volumen `./dashboard:/opt/observatory/dashboard:ro` de `jupyter` | es el único cambio previsto |
| Modelo de datos, roles, productor, consumidor, API y panel Angular | — | ninguno de sus ficheros aparece en el diff | sin cambios |

Limitación: la comprobación de `CHECK_FORBIDDEN_WORDS` (nombre de la cuenta de administración) no se pasó, igual que en T005; se repite en T041.
La suite completa se ejecuta una sola vez en T040.
