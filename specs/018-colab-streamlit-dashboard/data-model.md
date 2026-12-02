# Data Model: Cuadro de mando publicable sobre una instantánea

**Feature**: `018-colab-streamlit-dashboard` · **Fecha**: 2026-12-02

Esta feature **no cambia el modelo de la base** ni crea tablas en ella. Define (1) la **instantánea**, el único dato que sale de la base; (2) los **filtros** acotados del panel y su traducción a variables de sesión; (3) la **cobertura**; y (4) el **estado de selección** del panel. Las consultas y su semántica están en [contracts/dashboard-parameters.md](contracts/dashboard-parameters.md); el archivo, en [contracts/snapshot-format.md](contracts/snapshot-format.md).

## 1. Instantánea

Es una proyección de **solo lo que leen las consultas de `db/queries/dashboard.sql`**, de **solo datos reales**, tomada en una sola transacción `REPEATABLE READ READ ONLY`. Dentro del motor embebido las tablas viven en el esquema `core` y con los mismos nombres que en la base, para que el SQL se ejecute sin cambios.

### Tablas y columnas (tipos y restricciones literales)

| Tabla | Columna | Tipo | Nulos | Origen y regla |
|-------|---------|------|-------|----------------|
| `core.event_current` | `event_id` | `text` | no | Evento real: `NOT starts_with(event_id, 'synthetic-') AND NOT ('synthetic' = ANY (quality_flags))` |
| | `source` | `text` | no | `'usgs_feed'` o `'usgs_catalog'` |
| | `event_time` | `timestamptz` | no | Tiempo de ocurrencia |
| | `magnitude` | `double precision` | **sí** | `NULL` se conserva; nunca se rellena con 0 |
| | `mag_type` | `text` | sí | |
| | `depth_km` | `double precision` | sí | |
| | `country_id` | `text` | sí | `NULL` = «Sin país asignado» |
| | `quality_flags` | `text[]` | no | Marcas de calidad (`negative_depth`...) |
| | `first_ingested_at` | `timestamptz` | no | |
| `core.event_version` | `event_id` | `text` | no | Solo versiones de eventos reales; **solo** el identificador |
| `core.extraction` | `extraction_id` | `bigint` | no | |
| | `source`, `purpose`, `outcome` | `text` | no | Sin `request_url`, `request_params` ni `error_detail` |
| | `requested_at` | `timestamptz` | no | |
| | `duration_ms` | `integer` | sí | |
| | `attempt_count` | `smallint` | no | |
| | `window_start`, `window_end` | `timestamptz` | sí | Solo para saber hasta cuándo llegó la carga del catálogo (R4) |
| `core.quarantine` | `is_synthetic` | `boolean` | no | Solo filas con `NOT is_synthetic`: siempre `false` |
| | `quarantined_at` | `timestamptz` | no | **Sin** `payload`, `raw_text` ni motivos |
| `core.dim_country` | `country_id` | `text` | no | |
| | `name_es` | `text` | no | Nombre en español de Natural Earth |

**Nunca entran**: `payload`, `raw_text`, `request_url`, `request_params`, `error_detail`, geometrías, tablas de reproducción (`replay.*`), `message_log`, `raw_payload`, `publish_state`, contraseñas, direcciones ni nombres de cuenta.

**Volumen medido** (2026-12-02): 35.294 eventos, 36.100 versiones, 2.813 extracciones, 2 filas de cuarentena, 177 países: 4,0 MB en CSV y 0,84 MB comprimido.

### Relaciones

Son las del modelo real: `event_current.country_id` → `dim_country.country_id`; `event_version.event_id` → `event_current.event_id`. En la instantánea **no se declaran claves ni restricciones** (no hacen falta para leer y acelerarían nada); la integridad la comprueba `snapshot verify`: cada `event_version.event_id` existe en `event_current`, y cada `country_id` no nulo existe en `dim_country`.

## 2. Manifiesto

Un JSON con estos campos. Es la versión pública (con la huella del archivo) y la que va dentro del archivo (sin esa huella, porque no puede contenerse a sí misma).

| Campo | Tipo | Regla |
|-------|------|-------|
| `schema_version` | entero | `1`. Cambia cuando cambia alguna tabla o columna de arriba. Quien lo lee **para** si no es la que espera |
| `reference_time` | texto ISO 8601 UTC | El `now()` de la transacción que generó la instantánea: la hora de referencia de todas las vistas |
| `generated_at` | texto ISO 8601 UTC | Cuándo se escribió el archivo |
| `source_server_version` | texto | Versión de PostgreSQL de la base de origen |
| `tables` | objeto | Por tabla: `rows` (entero), `columns` (lista de nombres, en orden), `csv_bytes` |
| `query_count` | entero | Número de consultas evaluadas para `expected.json` (22) |
| `queries_file_sha256` | texto | Huella de `db/queries/dashboard.sql` al generar. Solo trazabilidad: no se exige que coincida |
| `contains` | objeto | `{"synthetic": false, "replay": false}`: lo que la instantánea declara no incluir |
| `archive` | objeto | **Solo en el público**: `name`, `bytes`, `sha256` del `.tar.gz` |

## 3. Resultados esperados

`expected.json`: un objeto cuyas claves son los nombres de las consultas y cuyos valores son la lista de filas (cada fila, un objeto columna → valor). Se evalúan **sobre la base completa** con los parámetros por omisión, a la hora de referencia, en la misma transacción. Números como números, instantes como texto ISO 8601 UTC, `NULL` como `null`. Al cargar, el motor ejecuta las mismas consultas sobre la instantánea y compara; la diferencia relativa admitida en un número es de 1e-6.

## 4. Filtros del panel (listas cerradas)

| Filtro | Valores | Variable de sesión | Por omisión |
|--------|---------|--------------------|-------------|
| Ventana del periodo reciente | 24 horas, 7 días, 30 días | `dash.window_hours` = 24, 168, 720 | 24 horas |
| Final de la ventana (control temporal) | la hora de referencia (solo con 24 horas) y cada medianoche UTC desde `2025-01-01 + ventana` hasta la referencia | `dash.window_end` | el final por omisión de la 017: hora de referencia (24 h) o último día UTC completo (7 y 30 días) |
| Magnitud mínima | todas, ≥ 2,5, ≥ 4 | `dash.min_mag` = vacío, 2.5, 4 | todas |
| País | todos, «Sin país asignado», o uno de `filter-countries` | `dash.country` = vacío, `__none__`, un `country_id` | todos |
| Selección de una ventana (clic) | una hora (con 24 h) o un día (con 7 y 30 días) de la ventana | `dash.sel_start`, `dash.sel_end` | ninguna |
| Selección de un intervalo de magnitud (clic) | un intervalo de 0,5 de `phenomenon-magnitude-bins` | `dash.mag_lo`, `dash.mag_hi` | ninguno |

Todo lo que el panel pasa al motor sale de estas listas o de una barra que el motor mismo devolvió: **no hay texto libre**. Un valor vacío o ausente es «sin filtro»; las variables se fijan con `set_config(nombre, valor, true)` y parámetros enlazados.

## 5. Cobertura

Resultado de `phenomenon-coverage`: una fila por día UTC desde el primer día con eventos hasta el día de la referencia.

| Campo | Significado |
|-------|-------------|
| `day` | Día UTC |
| `m4_covered` | `true` si los eventos de M ≥ 4 de ese día están completos. Antes del fin de la carga del catálogo, `true` por construcción; después, depende de la regla del feed |
| `all_covered` | `true` si los eventos de **todas las magnitudes** están completos: solo desde que existe el feed y con la regla del feed |

**Regla del feed** (experimento E): un suceso a la hora `t` lo captura el feed (que mira 24 horas atrás) solo si hay una consulta correcta en `[t, t + 24 h]`. Un día D **no** tiene cobertura si hay un hueco `(a, b)` entre consultas correctas consecutivas del feed en vivo de más de 24 h con `a < D + 24 h` y `b − 24 h > D`, contando también el tramo anterior a la primera consulta y el posterior a la última, **este último solo si la última consulta correcta tiene más de 24 h respecto a la referencia** (si es reciente, lo que falta es el retardo normal de ingesta, ya declarado por el aviso fijo; corregido en la implementación: con la regla original el día en curso salía siempre sin cobertura).

El panel usa `m4_covered` o `all_covered` según la magnitud mínima activa (mayor o igual a 4, o menor), y marca los días sin cobertura (R4).

## 6. Estado de selección del panel

El estado de una sesión del panel es un registro inmutable, y cada cambio produce uno nuevo:

```text
state = {
  window_hours, window_end,           # ventana y control temporal
  min_mag, country,                   # filtros de lista
  sel,        # None | (kind: "hour" | "day", start, end)  ← clic en una barra de ventana
  interval,   # None | (lo, hi)                              ← clic en un intervalo de magnitud
}
```

| Evento | Efecto |
|--------|--------|
| Cambiar la ventana | Fija `window_hours`, **vuelve `window_end` a su valor por omisión** y borra `sel` (ya no pertenece a la ventana) |
| Mover el control temporal | Fija `window_end` y borra `sel` |
| Cambiar la magnitud mínima o el país de las listas | Los fija; no toca `sel` ni `interval` |
| Clic en una barra de país `c` | Si `country == c`, lo quita; si no, lo fija. «Otros países» no cambia nada y avisa |
| Clic en una barra de ventana `w` | Si `sel` es esa ventana, la quita; si no, la fija |
| Clic en un intervalo `i` | Si `interval == i`, lo quita; si no, lo fija |
| «Quitar filtros» | `country = None`, `sel = None`, `interval = None`; **no** toca la ventana, el final ni la magnitud mínima |

Todas son funciones puras en `dashboard/params.py`, probadas con datos conocidos (R13). Los filtros activos se muestran siempre, con un modo de quitarlos uno a uno o todos.

## 7. Entidades (resumen)

| Entidad | Qué es |
|---------|--------|
| Instantánea | Las 5 tablas proyectadas, con `manifest.json` y `expected.json`, en un `.tar.gz` |
| Manifiesto | Metadatos de la instantánea, con su versión de esquema y la huella pública |
| Hora de referencia | El instante al que se evalúa todo; viene del manifiesto |
| Resultados esperados | Las 22 consultas evaluadas en la base completa: la «verdad» de la paridad |
| Filtros y selección | Lo que el usuario del panel elige, de listas cerradas y de barras |
| Cobertura | Por día, si los eventos de M ≥ 4 y de todas las magnitudes están completos |
| Motor embebido | El PostgreSQL que evalúa las consultas sobre la instantánea, con `now()` fijado |
| Paquete `dashboard` | El código compartido por el cuaderno, el panel y los comandos de la instantánea |
