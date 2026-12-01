- Observado (UTC): 2026-12-01T10:57:33Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q12, Q14 y Q15 · No se rompe nada (T017)

Comparación con el estado «antes» de [q12-q14-baseline.md](q12-q14-baseline.md), tomado antes de cambiar ningún fichero.

## Q12 · El cuaderno de la 016

- **Orden**: la misma de T002 (`nbconvert --to notebook --execute --stdout 01-current-state.ipynb`, modo remoto).
- **Esperado**: código de salida 0, sin celdas con error y el fichero sin cambios.
- **Observado**: código de salida **0**; **0** salidas de error; 10 s; `git status` no muestra cambios en `notebooks/01-current-state.ipynb`. **Superada.**

## Q14 · Configuración efectiva y exposición

- **Orden**: `bash tests/startup/check_exposure.sh docs/evidence/017/q14-exposure-after.md`, y `git diff --stat` de los tres ficheros de Compose.
- **Esperado**: la misma salida que antes; el único cambio, el volumen de solo lectura de `jupyter`.
- **Observado**: código de salida **0**. Quitando las líneas de fecha y commit, [q14-exposure-after.md](q14-exposure-after.md) es **idéntico** a [q14-exposure-before.md](q14-exposure-before.md) (`diff` vacío): mismos servicios, perfiles y puertos publicados en los dos modos. `git diff --stat`: `compose.yaml | 3 +++` (el volumen `./db/queries:/queries:ro` y dos líneas de comentario); `compose.remote-db.yaml` y `compose.dev.yaml` sin cambios. No se añade ni se cambia ninguna variable. **Superada.**

## Q15 · El cuadro de mando no escribe

- **Esperado**: todas las consultas se ejecutan en una transacción `READ ONLY` con `observatory_reader`; el cuaderno usa ese rol y no crea objetos.
- **Observado**:
  - `test_every_query_runs_read_only_as_reader` (Q2) ejecuta las 19 en `READ ONLY` con `transaction_read_only = on`, en verde.
  - T007 y Q17 ejecutaron las 19 en la nube en modo solo lectura sin error.
  - El cuaderno conecta como `observatory_reader`, que no puede escribir: Q12 vuelve a rechazar la escritura con `InsufficientPrivilege`.
  - El montaje `/queries` es de solo lectura (Q1).
  - **Superada.**
