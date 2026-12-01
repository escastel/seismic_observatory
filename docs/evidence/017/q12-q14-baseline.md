- Observado (UTC): 2026-12-01T10:32:25Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (árbol limpio)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q12 y Q14 · Estado «antes» de la 017 (T002)

Tomado antes de cambiar ningún fichero de código, configuración o cuaderno (solo existían los documentos de `specs/017-notebook-dashboard/`).

## Q12 · El cuaderno de la 016 contra la base de la nube

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T jupyter jupyter nbconvert --to notebook --execute --stdout 01-current-state.ipynb > /tmp/nb01.ipynb`
- **Esperado**: código de salida 0 y ninguna celda con error.
- **Observado**: código de salida **0**; **0** salidas de tipo `error`; 12 s. Modo «remoto, a través del túnel», rol `observatory_reader`. Cifras de ese instante (cambian con el feed): 36.010 eventos en `core.event_current`, 2 sin magnitud, 1 sin profundidad, 135 países y categorías; la escritura se rechazó con `InsufficientPrivilege`; 3 eventos en `replay.event_current`, etiquetados como REPRODUCCIÓN.

## Q14 · Exposición y configuración efectiva

- **Orden**: `bash tests/startup/check_exposure.sh docs/evidence/017/q14-exposure-before.md`
- **Esperado**: código de salida 0 (ningún 5432 publicado; `db-tunnel` sin puertos; `jupyter` solo en `127.0.0.1:8888`; API solo en `127.0.0.1:8000`).
- **Observado**: código de salida **0**; detalle en [q14-exposure-before.md](q14-exposure-before.md).

## Suite de pruebas

No se ejecuta aquí: según `CLAUDE.md` la suite completa la ejecuta la sesión principal una sola vez (T026). La referencia de `main` (`5bf1b1a`) es la evidencia Y14 de la spec 016, con la suite en verde al mergear el PR #18. Si T026 da algún fallo, se comprueba si también falla en `main` ejecutando solo esa prueba.
