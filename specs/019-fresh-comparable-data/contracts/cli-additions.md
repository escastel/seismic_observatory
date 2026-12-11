# Contrato: órdenes nuevas

## `catalog-loader --since-last`

```text
docker compose run --rm catalog-loader --since-last [--overlap-days 3] [--dry-run]
```

- **Inicio**: el mayor `window_end` de `core.extraction` con `source = 'usgs_catalog'`, `outcome = 'ok'`, la misma magnitud mínima (4) y el mismo tipo (`earthquake`), **menos** `--overlap-days` días (3 por omisión), redondeado al minuto.
- **Fin**: hoy a las 00:00 UTC.
- Si no hay ninguna carga previa con esos filtros: error claro (`No hay ninguna carga previa del catálogo con M ≥ 4; carga primero el histórico con --start y --end`), código 2.
- Si el inicio no es anterior al fin: no descarga nada, informa `Catálogo al día` y sale con 0.
- Incompatible con `--start`, `--end`, `--gaps` y `--purpose` distinto de `historical_load` (error de uso).
- El resumen JSON es el de siempre, con la ventana calculada.

## `quality-reflag`

```text
docker compose run --rm consumer python -m app.reflag            # simulación (por omisión)
docker compose run --rm consumer python -m app.reflag --apply    # escribe
```

- Recorre `core.event_current` (solo `core`, nunca `replay`) con su versión vigente y aplica el validador actual del consumidor al `payload`, con `received_at = first_ingested_at`.
- Para cada evento: `nuevas = marcas_calculadas − quality_flags`. Si hay alguna, en `--apply` hace `quality_flags = quality_flags ∪ nuevas`. Nunca quita una marca ni cambia otra columna.
- Excluye la marca `future_time`, que depende del momento de la ingesta original y no se puede recalcular con fidelidad.
- Salida (en español): total de eventos revisados, eventos sin versión vigente, y por código de marca los eventos que la ganarían o la han ganado; lista de hasta 20 identificadores por marca.
- Una sola transacción con el rol escritor; idempotente: la segunda ejecución con `--apply` informa 0 cambios.
- Códigos de salida: 0 correcto; 1 error de base (mensaje claro, sin cambios).

## `python -m dashboard quality <nombre>` (añadida al preparar T030)

```text
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T -w /opt/observatory \
    jupyter python -m dashboard quality negative-depth-diagnosis
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T -w /opt/observatory \
    jupyter python -m dashboard quality catalog-coverage-by-day --start 2024-01-01T00:00:00Z --end 2025-01-01T00:00:00Z
```

- Ejecuta una consulta con nombre de `db/queries/quality.sql` con el rol de solo lectura y en una transacción de solo lectura; imprime una fila por línea y el número de filas.
- `--start` y `--end` fijan `dash.coverage_start` y `dash.coverage_end` (los necesita `catalog-coverage-by-day`).
- Nombre desconocido o fallo de base: mensaje claro y código 1, sin trazas ni datos de conexión.
