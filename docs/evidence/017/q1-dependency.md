- Observado (UTC): 2026-12-01T10:40:09Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q1 · Dependencia nueva fijada y exportación estática (T003–T005)

## Fijado

- **Orden**: `pip-compile --strip-extras --no-emit-index-url --output-file=jupyter/requirements.txt jupyter/requirements.in` con pip-tools 7.4.1 dentro de `python:3.11.10-slim-bookworm`, desde la raíz (la de la cabecera del fichero).
- **Esperado**: solo se añaden `plotly==7.1.0` y sus dependencias nuevas; ninguna versión ya fijada cambia.
- **Observado**: `git diff --stat jupyter/` → 2 líneas en `requirements.in` y 5 en `requirements.txt`: `plotly==7.1.0`, `narwhals==2.30.0` (vía plotly) y `plotly` añadido a los consumidores de `packaging`. Ninguna otra línea cambia. pip-tools reescribió la línea de la orden en la cabecera con sus opciones internas (`--cert=None ...`); se restauró la línea original a mano para que la cabecera siga diciendo cómo se regenera.

## Imagen y montaje

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter`, y dentro del contenedor `import plotly, narwhals, pandas`, `ls /queries`, `touch /queries/x`.
- **Esperado**: `jupyter` sano; versiones 7.1.0 / 2.30.0 / 3.1.1; `/queries` legible y de solo lectura.
- **Observado**: `jupyter=healthy`; `7.1.0 2.30.0 3.1.1`; `ls /queries` → `quality.sql`; `touch: cannot touch '/queries/x': Read-only file system`. **Superada.**

## Exportación estática (research R2)

Cuaderno desechable creado y ejecutado en `/tmp` del contenedor con `nbclient`, exportado con `nbconvert.HTMLExporter`; nada se guardó en el repositorio.

| Variante | Scripts externos en el HTML | Resultado |
|----------|-----------------------------|-----------|
| Renderizador `"notebook"` + exportador por omisión | `require.js` 2.1.10, MathJax 2.7.7 y MathJax 3.2.2 de cdnjs | **No válida**: Plotly 7.1.0 fija `include_mathjax="cdn"` en `NotebookRenderer.to_mimebundle` y no se puede desactivar |
| Renderizador `"notebook"` + `mathjax_url=""`, `require_js_url=""` | queda MathJax 3.2.2 (lo añade Plotly) | **No válida** |
| `show(fig)` con `fig.to_html(full_html=False, include_plotlyjs=<solo la primera>, include_mathjax=False)` + `mathjax_url=""`, `require_js_url=""` | **ninguno** (`<script src="">` vacíos) | **Válida**: 5.111.634 bytes, 1 copia de plotly.js, 2 llamadas `Plotly.newPlot`, ambas sobre el objeto global, sin `require` |

Decisión registrada en research R2 y en `contracts/dashboard-notebook.md`. Que el HTML final se vea con la red desactivada se comprueba en Q6 con el cuaderno real.
