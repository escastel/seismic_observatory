- Observado (UTC): 2026-12-03T00:03:14Z
- Rama y commit: 018-colab-streamlit-dashboard @ 1963acd; etiqueta `dashboard-colab-1` en 1963acd

# S18 · Publicación del release `snapshot-latest` (T030)

Pasos hacia el exterior, cada uno con la confirmación expresa de la autora: `git push` de la rama, etiqueta `dashboard-colab-1` (anotada, subida a `origin`) y release creado por la autora en la web de GitHub (`gh` no está instalado).

| Comprobación | Esperado | Observado |
|--------------|----------|-----------|
| Release (API pública de GitHub) | etiqueta `snapshot-latest`, **pre-release**, no borrador, con los recursos | etiqueta `snapshot-latest`, `prerelease: true`, `draft: false`, publicado 2026-12-03T00:01:43Z; recursos `dashboard-snapshot.tar.gz` (850.023 B), `dashboard-snapshot.manifest.json` (1.370 B) y la copia con fecha `dashboard-snapshot-20261202.tar.gz` |
| Descarga **sin credenciales** desde un contenedor limpio (imagen `python:3.12-slim` con `dashboard/requirements-colab.txt`, sin variables de base, `dashboard.snapshot.download()` con la URL por omisión del código) | los dos recursos se descargan | los tres recursos responden HTTP 200; descarga en 1,1 s |
| Huella del archivo descargado | igual a la del generado | **igual** al `dashboard-snapshot.tar.gz` local |
| `verify` (pasos 1 a 6) y `selfcheck` (paso 7) sobre lo descargado | correctos | verificado (versión 1, referencia 2026-12-02T22:35:58Z) y **22 de 22** |
| Clon de la etiqueta como lo hace el cuaderno en Colab (`git clone --depth 1 --branch dashboard-colab-1`) | contiene `dashboard/`, `requirements-colab.txt` y `dashboard.sql` | sí |

La etiqueta `dashboard-colab-1` **no se mueve** una vez publicada: un arreglo posterior crea `dashboard-colab-2` y cambia `REPO_REF`. Incluye `streamlit_app/spike.py` (desechable, se quita de la rama antes del merge).
