# El cuaderno consulta y no puede escribir (Y11, spec 016) — modo local

- Observado (UTC): 2026-11-28, ~23:50Z
- Rama: `016-remote-db-notebook` (sin commit)
- Modo: **local** (el modo remoto queda pendiente de que coincidan las identidades, ver
  [y10-migration.md](y10-migration.md))
- Cómo: ejecución completa y sin servidor, para no depender del token:
  `docker compose --profile notebook run --rm jupyter sh -c 'jupyter nbconvert --to notebook
  --execute --output /tmp/executed.ipynb /notebooks/01-current-state.ipynb'`

## Esperado

El cuaderno se ejecuta de principio a fin, se conecta leyendo el entorno con el rol de solo
lectura, muestra el estado actual del esquema de datos reales, dibuja un gráfico, **falla al
escribir** y etiqueta como «REPRODUCCIÓN» lo que venga del esquema de reproducción. Sin
contraseñas, tokens ni direcciones en el código ni en la salida.

## Observado

Las siete celdas se ejecutaron sin un solo error. Salidas, resumidas:

| Celda | Salida |
|---|---|
| 2 · Conexión | `Servidor (servicio): postgres` · `Modo: local` · `Rol: observatory_reader (solo lectura)`. La contraseña no aparece |
| 3 · Estado actual | 35.714 eventos en `core.event_current`; **2 sin magnitud** y **1 sin profundidad**, contados aparte y con la nota «no se cuentan como 0»; periodo, filtros y unidad declarados |
| 4 · Tabla por país | 135 países y categorías, 35.714 eventos sumados, con «Sin país asignado» como categoría propia; tabla HTML |
| 5 · Gráfico | figura `image/png` de distribución de magnitudes; «Eventos representados: 35.712; sin magnitud y no representados: 2» |
| 6 · Solo lectura | `Comprobación SUPERADA: la base rechazó la escritura por falta de privilegios (InsufficientPrivilege)` |
| 7 · Reproducción | encabezada por **REPRODUCCIÓN**, 3 eventos de `replay.event_current`, con su periodo y sin mezclarse con los datos reales |

Revisión del fichero del cuaderno: 7 celdas, `nbformat` 4.5, todas las celdas de código con
`outputs: []` y `execution_count: null` (no se guarda salida), finales de línea LF, y **cero**
coincidencias al buscar direcciones IP, la cuenta de administración de la máquina remota o
contraseñas de plantilla.

## Resultado

**SUPERADA en modo local**, que es la mitad de Y11. Cubre además Y13 por el lado del cuaderno: el
rol `observatory_reader` no puede escribir, y aquí se demuestra desde el propio cuaderno, no solo
en `tests/db/test_roles.py`.

## En modo remoto, sin tocar el cuaderno — SUPERADO

Repetida la misma ejecución con el overlay de modo remoto (`-f compose.yaml -f
compose.remote-db.yaml`), el 2026-11-29 a las ~00:35 UTC. El cuaderno **no se modificó**: la
dirección de la base es configuración, no código.

```text
Conexión establecida.
  Servidor (servicio): db-tunnel
  Modo: remoto, a través del túnel
  Base de datos: observatorio
  Rol: observatory_reader (solo lectura)
```

Las siete celdas se ejecutaron sin error, con los datos ya trasladados a la máquina remota:
**35.719 eventos** (los mismos que el recuento del traslado), 2 sin magnitud y 1 sin profundidad
contados aparte, 135 países y categorías, figura PNG del gráfico, la escritura rechazada otra vez
con `InsufficientPrivilege`, y la celda de reproducción encabezada por «REPRODUCCIÓN» con sus 3
eventos.

Con esto queda cerrado **FR-020**: el cuaderno funciona igual en los dos modos, y la única
diferencia visible es la línea que declara a qué servidor se ha conectado.

## Pendiente
- Y12 (que el servidor solo escuche en `127.0.0.1:8888` y no abra sin token) necesita
  `JUPYTER_TOKEN` en `.env`, que la autora añadirá más tarde. La parte de la configuración ya está
  comprobada en [y1-y2-exposure.md](y1-y2-exposure.md), comprobación (e): `jupyter` publica
  exactamente `127.0.0.1:8888` y solo bajo su perfil. Y la imagen ya rechaza arrancar con el token
  vacío, comprobado en [y4-key-permissions.md](y4-key-permissions.md).
