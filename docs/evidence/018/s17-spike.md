- Observado (UTC): 2026-12-02T23:47:54Z (primer intento)
- Rama y commit desplegados: 018-colab-streamlit-dashboard @ 397e28c, fichero principal `streamlit_app/spike.py`

# S17 · Spike del motor embebido en Streamlit Community Cloud (T029)

## Intento 1: Python por omisión del alojamiento (sin elegir versión)

- **Resultado**: **no arrancó**. El instalador devolvió un código distinto de cero antes de ejecutar nada de la aplicación.
- **Causa** (log del alojamiento): el entorno era **Python 3.14.10** y `pgserver==0.1.4` «no tiene ruedas con una etiqueta ABI que coincida (`cp314`)»; solo publica `cp39`, `cp310`, `cp311` y `cp312`. Con `pip` pasó lo mismo («Could not find a version that satisfies the requirement pgserver==0.1.4»).
- **No es un fallo del `requirements.txt`**: con Python 3.12 resuelve, y con 3.13 falla igual que en el alojamiento (comprobado en local con `pip install --dry-run` en `python:3.12-slim` y `python:3.13-slim`).
- **Consecuencia**: el alojamiento debe crearse eligiendo **Python 3.12** en *Advanced settings* (la versión solo se elige al crear la app). Si no se ofrece 3.12 (ni 3.11), se activa el plan B de R1: PostgreSQL del sistema con `packages.txt`.
- No se pidió ningún secreto: la aplicación no lee `st.secrets`.

## Intento 2: Python 3.12 elegido en *Advanced settings*

Leído desde la URL pública con un navegador automatizado (2026-12-03), con la aplicación ya despierta:

| Dato | Valor |
|------|-------|
| Resultado | **El motor arrancó y las 22 consultas dieron el resultado esperado** (`selfcheck`) |
| Python | 3.12.16 |
| Usuario del alojamiento | `appuser`, uid 2000 (sin privilegios) |
| Sistema | Linux 6.12 x86_64, glibc 2.41 |
| Límite de memoria (cgroup) | 3.221.225.472 B (3 GiB) |
| Servidor | PostgreSQL 16.2 (el de `pgserver`), `now()` = la hora de referencia de la instantánea de ejemplo |
| Tiempos | construir la instantánea de ejemplo y arrancar el servidor 2,5 s; abrirla 1,9 s; `selfcheck` 0,02 s; total 4,7 s |
| Pico de memoria | 183 MiB (proceso de Streamlit, sin contar el servidor PostgreSQL hijo) |
| Secretos | ninguno: la aplicación no lee `st.secrets` |

**Conclusión**: el plan B de R1 (PostgreSQL del sistema con `packages.txt`) **no hace falta**. Requisito de despliegue: elegir **Python 3.12** al crear la app (con la versión por omisión del alojamiento, 3.14, no instala). No se midió el arranque en frío tras dormirse la aplicación (se ve en T032). No se guarda captura de pantalla porque el pie de Streamlit muestra el usuario y la foto de la cuenta que despliega.

**Retirada**: el spike (`streamlit_app/spike.py`) se quitó del repositorio el 2026-12-03, una vez cerrada la prueba. Sigue en las etiquetas y commits anteriores (`dashboard-colab-1` lo incluye).
