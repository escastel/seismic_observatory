# Contrato: instantánea versión 2

Sustituye, para la versión 2, a [snapshot-format.md de la 018](../../018-colab-streamlit-dashboard/contracts/snapshot-format.md). Todo lo que no se dice aquí sigue igual.

| Aspecto | Versión 1 (018) | Versión 2 (019) |
|---------|-----------------|-----------------|
| `schema_version` | 1 | **2** |
| `event_current.csv` | 9 columnas | + `latitude`, `longitude`, `place` al final |
| Eventos | reales | reales, 2024 incluido |
| Verificación | comprobaciones 1–7 | + 4b: latitud y longitud no nulas y en rango; + 4c: archivo < 10 MB |
| Release | `snapshot-latest` | **`snapshot-v2`** (pre-release); `snapshot-latest` queda congelado |
| URL por omisión | `.../releases/download/snapshot-latest/` | `.../releases/download/snapshot-v2/` (sigue `DASHBOARD_SNAPSHOT_BASE_URL`) |
| Refresco | manual | diario con la tarea ([daily-refresh.md](daily-refresh.md)), o manual con el mismo script |
| Copias con fecha | una por publicación, sin poda | últimos 14 días más las de `deploy/daily/keep-snapshots.txt` |

Mensaje si el código espera la versión 2 y recibe la 1: `Esta instantánea es de la versión 1 y este cuaderno espera la 2` (el de la 018, con los números).

**Creación del release** (una vez, la autora): `gh release create snapshot-v2 --prerelease --title "Instantánea del cuadro de mando (versión 2)" --notes "..."`, y después la primera ejecución de la tarea.
