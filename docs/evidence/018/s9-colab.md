- Observado (UTC): 2026-12-03
- Rama y commit: 018-colab-streamlit-dashboard (corrección posterior a ca3e1bf); etiqueta del primer intento `dashboard-colab-1`

# S9 · El cuaderno en Google Colab (T031)

## Intento 1 (la autora, en una sesión nueva de Colab): no arrancó

- **Observado**: la celda de origen se detuvo con «Este cuaderno necesita Python 3.10 a 3.12 y se está ejecutando con 3.13».
- **Causa**: **Colab ejecuta Python 3.13** y `pgserver==0.1.4` no publica ruedas para 3.13 (el riesgo anotado en el plan, R1). El motor sí se había probado en el alojamiento del panel (Python 3.12 elegido a mano, ver [s17](s17-spike.md)), pero en Colab la versión no se puede elegir.
- **Lección**: la prueba de S8 se hizo en una imagen `python:3.12-slim` y no reproducía Colab. Ahora el script `tests/notebook/run_snapshot_mode.sh` admite `NOTEBOOK_PYTHON=3.13`.

## Corrección

- **Motor** (`dashboard/engine.py`): con Python 3.13 o superior, el servidor embebido corre en un **intérprete CPython 3.12 auxiliar** creado con `uv` (que se instala con `pip` si falta) con `pgserver` y sus dependencias fijadas; el cuaderno se conecta por el socket local y, al terminar, cerrar la tubería del auxiliar detiene el servidor. Es el mismo PostgreSQL 16.2, así que los resultados son los mismos. Sigue siendo la única función que sabe cómo se arranca el servidor.
- **Dependencias**: `dashboard/requirements-colab.txt` instala `pgserver` solo con `python_version < "3.13"` (marcador de entorno).
- **Cuaderno**: la celda de origen ya no exige 3.12 como máximo (solo 3.10 o superior). La etiqueta fija pasa a `dashboard-colab-2` (una etiqueta publicada no se mueve).

## Reproducción de Colab en local (Docker, Python 3.13, con red)

| Comprobación | Resultado |
|--------------|-----------|
| Prototipo: `python:3.13-slim`, intérprete 3.12 con `uv`, `pgserver` dentro, conexión desde 3.13 | preparado en 6,9 s, servidor listo a los 10,9 s, «PostgreSQL 16.2», cierre limpio (código 0) |
| `NOTEBOOK_PYTHON=3.13 bash tests/notebook/run_snapshot_mode.sh` (cuaderno completo sobre la instantánea) | **superado** en 26 s: 4, 7 y 4 KPI iguales a `expected.json`; 3, 2 y 2 gráficos |
| Mismo script con Python 3.12 (sin red) | **superado**, sin regresión |
| `tests/dashboard` | 89 pasan, 1 se salta (`test_app.py`, en su imagen); 21 de `test_engine.py` |

## Pendiente de la autora

Repetir en Colab con la etiqueta `dashboard-colab-2` publicada: tiempo total, versión de Python (3.13), si se ven las figuras y si pide alguna credencial. Lo esperable es un minuto más que con 3.12 por la descarga del intérprete auxiliar.
