- Observado (UTC): 2026-12-02T22:47:49Z
- Rama y commit: 018-colab-streamlit-dashboard @ 30ccf8a (más cambios sin commit)

# S2 (parte de Python) y S4 · Filtros puros y verificaciones negativas (T008, T011)

Sin base ni red: funciones puras y archivos construidos en memoria con `tests/dashboard/support.py`.

| Escenario | Orden | Esperado | Observado |
|-----------|-------|----------|-----------|
| S2 · transiciones de filtros, rechazos de valores fuera de las listas, posiciones del control temporal y mapeo a `dash.*` | `pytest tests/dashboard/test_filters.py` (imagen `tests`) | verde | 41 passed in 0.29s |
| S4 · cada fallo de la tabla de verificación detiene con su mensaje literal y sin cifras (huella, entradas inesperadas, ruta fuera de la raíz, versión de esquema, columnas, sintéticos por prefijo y por marca, `event_version` huérfano), `download` con `file://` y recurso ausente, `generate` sobre un servidor de origen privado con filas sintéticas y columnas prohibidas | `pytest tests/dashboard/test_snapshot.py` (imagen `tests`) | verde | 27 passed in 18.14s |
