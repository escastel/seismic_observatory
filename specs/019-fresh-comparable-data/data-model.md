# Data Model: Datos actualizados y comparables

**Feature**: `019-fresh-comparable-data` · **Fecha**: 2026-12-11

Esta feature **no cambia el esquema de la base**. Cambia el contenido de la base (2024 y marcas que faltaban) y el formato de la instantánea, y define tres entidades de operación que viven fuera de la base.

## 1. Base: qué cambia en los datos

| Cambio | Tabla | Regla |
|--------|-------|-------|
| Eventos de 2024 con M ≥ 4 | `core.event_current`, `core.event_version` | Por el camino de siempre: Kafka (`earthquakes.catalog`), validador y upsert por `updated` (principio II). País por punto en polígono (principio IV) |
| Consultas de la carga | `core.extraction` | Una fila por intervalo: `source = 'usgs_catalog'`, `purpose = 'historical_load'`, parámetros, resultado y recuentos (principio V) |
| Marcas recalculadas | `core.event_current.quality_flags` | `quality-reflag --apply` **solo añade** marcas: `nuevas = reglas_actuales(payload_vigente) − actuales`. Nunca quita una marca ni cambia valores, `updated_at`, versiones ni recuentos |

**Versión vigente** de un evento: la fila de `core.event_version` con el mismo `event_id` y `updated_at` que `core.event_current`. Su `payload` es el Feature original de USGS que valida `quality-reflag`. Si no existe (no debería), el evento se cuenta como «sin versión vigente» y no se toca.

## 2. Instantánea versión 2

Igual que la versión 1 ([contrato de la 018](../018-colab-streamlit-dashboard/contracts/snapshot-format.md) y su [data-model](../018-colab-streamlit-dashboard/data-model.md)) con estos cambios:

| Tabla | Columna nueva | Tipo | Nulos | Regla |
|-------|---------------|------|-------|-------|
| `core.event_current` | `latitude` | `double precision` | no | Tal cual en la base; en [−90, 90] |
| | `longitude` | `double precision` | no | Tal cual en la base; en [−180, 180] |
| | `place` | `text` | sí | Tal cual en la base, UTF-8; vacío si no hay. Solo se muestra: nunca asigna país |

- Las columnas nuevas van **al final** de `event_current.csv`, en este orden.
- `manifest.json`: `schema_version: 2`; el resto de campos, igual.
- Contenido: **todos** los eventos reales de la base, 2024 incluido.
- Tamaño: < 10 MB comprimida; si se supera, `generate` falla y no escribe el archivo.

## 3. Ejecución de la tarea (`daily-refresh`)

| Campo | Valores |
|-------|---------|
| `run_id` | `AAAAMMDD-HHMMSS` (hora local de inicio) |
| `db_mode` | `local` o `remote` (detectado por el servicio `db-tunnel` en marcha) |
| `steps` | `preflight`, `catalog`, `wait_consumer`, `generate`, `verify`, `publish`, `prune`, cada uno con `ok`, `failed` o `skipped` |
| `catalog_window` | inicio y fin de la ventana deslizante (UTC) e intervalos descargados o reutilizados |
| `snapshot` | hora de referencia, tamaño, huella, nombre de la copia con fecha |
| `pruned` | copias con fecha borradas y las conservadas por `keep-snapshots.txt` |
| `exit_code` | ver [contrato](contracts/daily-refresh.md) |

**Transiciones**: `preflight` → `catalog` → `wait_consumer` → `generate` → `verify` → `publish` → `prune`. Un fallo en `preflight` termina todo. Un fallo en `catalog` (USGS) se registra y se sigue hasta `generate`, porque los huecos quedan para mañana (FR-013). Un fallo en `wait_consumer`, `generate` o `verify` termina **sin publicar**. Un fallo en `publish` termina sin podar. `prune` solo corre si `publish` fue bien.

## 4. Registro de ejecución

Fichero `data/logs/daily-refresh/<run_id>.log` (ignorado por Git), en texto UTF-8 con LF:

- Una línea por evento con instante UTC, paso y mensaje.
- Las salidas de las órdenes se incluyen **filtradas**: se sustituye por `***` cualquier valor de variable de `.env` y cualquier cadena con forma de token de GitHub (`gh[pousr]_…`, `github_pat_…`).
- Termina con un **resumen** de una línea por paso y el código de salida.
- Retención: el script borra sus propios registros de más de 30 días. Es lo único que borra en `data/` y solo dentro de `data/logs/daily-refresh/`. Por eso esa carpeta va aparte de los datos (FR-016).

## 5. Copias con fecha y lista de conservación

- Nombre: `dashboard-snapshot-AAAAMMDD.tar.gz` (fecha UTC de la hora de referencia). Si ya existe ese día, se sustituye.
- `deploy/daily/keep-snapshots.txt` (versionado): un nombre por línea; `#` para comentarios. Las copias listadas no se borran nunca.
- Poda: se borran las copias con fecha de más de 14 días que no estén en la lista. Nunca se borran el archivo actual ni el manifiesto, y nunca se toca `snapshot-latest`.

## 6. Diagnóstico de profundidad negativa

Consulta `negative-depth-diagnosis` de `db/queries/quality.sql`: eventos reales de `core.event_current` con `depth_km < 0`, agrupados por `source`, por si tienen la marca y por si se ingirieron antes o después del 2026-11-16 08:18 UTC (entrada de la regla). Antes de la corrección, en la instantánea del 2026-12-02: `usgs_feed` marcados 31; sin marcar 5, todos ingeridos antes de esa hora. Después: sin marcar 0.
