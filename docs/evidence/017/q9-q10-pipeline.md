- Observado (UTC): 2026-12-01T10:58:38Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q9 y Q10 · Estados de la tubería y cambio de estado de la frescura (T012)

- **Procedimiento**: script desechable `freshness_state.py`, que ejecuta `02-dashboard.ipynb` en memoria dentro del contenedor `jupyter` (modo remoto) y lee de la figura de la vista 2 el valor, el color y `meta.meets` de cada indicador. No imprime credenciales. El color del número es el del estado en los KPI; en los bullet graph el texto va en tinta neutra y el estado se ve en la barra (Q5 comprueba que el color de alerta solo aparece con `meets = false`).
- Colores: alerta `#c8321f`, «cumple» `#4b6b5f` (tono discreto), tinta neutra `#1f2937`.

## Q9 · Con el stack sano (10:51:45 UTC)

| Métrica | Valor | Estado | ¿Coincide con sus datos? |
|---------|-------|--------|--------------------------|
| Frescura | 40 s | cumple (< 180 s), tono discreto | sí |
| Ciclos | 7,05 % (101 de 1.432) | **NO CUMPLE**, alerta | sí: el productor lleva en marcha menos de 2 h de la ventana de ~24 h |
| Fallos definitivos | 0 | cumple | sí |
| Cuarentena nueva | 0 | cumple | sí |
| Mediana del retardo | 2,77 min | cumple (< 5) | sí |
| p95 de la duración | 1.092 ms | cumple (< 30.000) | sí |
| Reintentos medios | 1,00 | cumple (≤ 1,1) | sí |

**Superada**: cada estado es el que se deduce de su valor y su objetivo, y el color de alerta solo está en la métrica que no cumple.

## Q10 · La frescura cambia de estado

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml stop producer` (10:52:08 UTC); esperar 200 s; volver a leer la vista 2; `... start producer` (10:56:18 UTC); a los 90 s, leer otra vez.
- **Esperado**: con el productor parado más de 3 min, la frescura «no cumple» en el color de alerta; tras arrancarlo vuelve a cumplir en menos de 3 min. Las demás métricas no cambian de estado.
- **Observado**:

| Instante (UTC) | Frescura | Estado | Color |
|----------------|----------|--------|-------|
| 10:51:45 (antes) | 40 s | cumple | `#4b6b5f` |
| 10:55:37 (parado) | **272 s** | **NO CUMPLE** | **`#c8321f`** |
| 10:58:01 (arrancado a las 10:56:18) | 48 s | cumple | `#4b6b5f` |

Con el productor parado, fallos, cuarentena, retardo, duración y reintentos siguieron cumpliendo, y los ciclos siguieron sin cumplir (7,03 %). Tras arrancarlo, la frescura volvió a cumplir antes de 2 min: la primera consulta correcta llegó unos 55 s después del arranque. **Superada.**
