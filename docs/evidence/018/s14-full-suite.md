- Observado (UTC): 2026-12-02T23:38:06Z
- Rama y commit: 018-colab-streamlit-dashboard @ 30ccf8a (más cambios sin commit)
- Motor: Docker 29.1.3, Compose 2.40.3-desktop.1

# S14 · Suite completa (T040)

- **Orden** (una sola vez, modo local): `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest -q -p no:cacheprovider -rfE`
- **Esperado**: cero fallos nuevos respecto a `main`, con las pruebas de `tests/dashboard` incluidas.
- **Observado**: **1.229 pasan, 1 se salta, 0 fallan ni dan error**, en 6 min 12 s.
- **El salto** es `tests/dashboard/test_app.py`: Streamlit no cabe en la imagen `tests` (choca con el `starlette` que fija la API) y esa prueba se ejecuta en su propia imagen con `bash tests/dashboard/run_app_tests.sh` (**35 pasan**, [s10-s11](s10-s11-panel-local.md)).
- `tests/__init__.py` (nuevo) cambia cómo pytest nombra los módulos de `tests/db` y de las demás carpetas: **ninguna prueba previa falla por ello**.
- Una primera ejecución terminó con código 0 pero su resumen quedó tapado por el ruido de `pgserver` al salir (un manejador `atexit` que escribe en un flujo ya cerrado); se silenció en `tests/dashboard/conftest.py` y se repitió la suite para guardar el resumen.
