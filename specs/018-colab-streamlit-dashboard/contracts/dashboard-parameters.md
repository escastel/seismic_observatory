# Contrato: parámetros opcionales de `db/queries/dashboard.sql`

Extiende el contrato de la 017 ([specs/017-notebook-dashboard/contracts/dashboard-queries.md](../../017-notebook-dashboard/contracts/dashboard-queries.md)). **Regla de oro: sin ningún parámetro, las consultas dan exactamente los resultados de la 017.** Un consumidor que no fije variables (el cuaderno contra la base, `psql -f`, una herramienta de explotación) no nota ningún cambio. Verificado con un prototipo: 19 de 19 consultas idénticas sin parámetros, y 0 discrepancias en 13 combinaciones con filtros frente a recuentos independientes ([experimento D](../../../docs/evidence/018/plan-experiments/README.md)).

## Variables de sesión

Se leen con `nullif(current_setting('dash.<nombre>', true), '')`: `true` evita el error si no están definidas, y el texto vacío cuenta como «sin filtro». Se fijan con `set_config('dash.<nombre>', <valor>, true)` (alcance local de la transacción) y **siempre como valor enlazado**.

| Variable | Tipo tras el cast | Sin definir | Significado |
|----------|-------------------|-------------|-------------|
| `dash.window_hours` | `integer` | 24 | Longitud de la ventana del periodo reciente: 24, 168 o 720 |
| `dash.window_end` | `timestamptz` | ver abajo | Final de la ventana (excluido). Alineado a una hora (24 h) o a una medianoche UTC (7 y 30 días) |
| `dash.min_mag` | `double precision` | sin filtro | Magnitud mínima (incluida) |
| `dash.country` | `text` | todos | `country_id`, o `__none__` para «Sin país asignado» |
| `dash.sel_start`, `dash.sel_end` | `timestamptz` | sin selección | Una ventana de una hora o de un día elegida por clic: `[sel_start, sel_end)` |
| `dash.mag_lo`, `dash.mag_hi` | `double precision` | sin selección | Intervalo de magnitud elegido por clic: `[mag_lo, mag_hi)` |

**Final por omisión** (sin `dash.window_end`): con `window_hours = 24`, el inicio de la hora en curso (como la 017); con 168 o 720, el inicio del día UTC en curso, de modo que las ventanas largas son de días enteros.

`dashboard.queries.run(conn, queries, name, settings)` acepta las claves con o sin el prefijo `dash.` (`dashboard.params.to_settings` las devuelve con él), solo las ocho de la tabla, y las deja vacías al terminar la consulta para no filtrarlas a la siguiente cuando el llamante mantiene una transacción abierta.

Un valor que no se pueda convertir al tipo (`'abc'::double precision`) hace fallar la consulta con un error: es el comportamiento deseado, no hay valor por omisión silencioso.

## Patrón común de lectura (normativo)

Cada consulta parametrizada empieza con estos dos bloques; cambia solo lo que cada consulta filtra.

```sql
WITH p AS (
    SELECT coalesce(nullif(current_setting('dash.window_hours', true), '')::integer, 24) AS hours,
           nullif(current_setting('dash.window_end', true), '')::timestamptz AS end_set,
           nullif(current_setting('dash.min_mag', true), '')::double precision AS min_mag,
           nullif(current_setting('dash.country', true), '') AS country,
           nullif(current_setting('dash.sel_start', true), '')::timestamptz AS sel_start,
           nullif(current_setting('dash.sel_end', true), '')::timestamptz AS sel_end,
           nullif(current_setting('dash.mag_lo', true), '')::double precision AS mag_lo,
           nullif(current_setting('dash.mag_hi', true), '')::double precision AS mag_hi
),
w AS (
    SELECT x.period_end - make_interval(hours => x.hours) AS period_start, x.period_end, x.hours
    FROM (SELECT p.hours,
                 coalesce(p.end_set, CASE WHEN p.hours = 24
                                          THEN date_trunc('hour', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                                          ELSE date_trunc('day',  now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' END) AS period_end
          FROM p) x
)
```

Predicados reutilizados (con `ev` como alias de `core.event_current`):

| Nombre | Condición |
|--------|-----------|
| Evento real | `NOT starts_with(ev.event_id, 'synthetic-') AND NOT ('synthetic' = ANY (ev.quality_flags))` |
| País | `(p.country IS NULL OR (p.country = '__none__' AND ev.country_id IS NULL) OR ev.country_id = p.country)` |
| Selección de ventana | `(p.sel_start IS NULL OR (ev.event_time >= p.sel_start AND ev.event_time < p.sel_end))` |
| Magnitud mínima | `(p.min_mag IS NULL OR ev.magnitude >= p.min_mag)` |
| Intervalo | `((p.mag_lo IS NULL OR ev.magnitude >= p.mag_lo) AND (p.mag_hi IS NULL OR ev.magnitude < p.mag_hi))` |

**Magnitud ausente**: un evento sin magnitud (`NULL`) **no** pasa ningún filtro de magnitud (no se sabe si cumple). Se cuenta aparte en `magnitude_null`, que **no** aplica filtros de magnitud, y nunca se rellena con 0 (principio III).

## Qué filtros aplica cada consulta (filtrado cruzado)

Cada reparto **no aplica el filtro de su propia dimensión** (FR-018): así, tras elegir un país, el gráfico por país sigue mostrando todos los países y se puede cambiar de selección.

| Consulta | País | Magnitud mínima | Intervalo | Selección de ventana | Ventana y final |
|----------|:----:|:---------------:|:---------:|:--------------------:|:---------------:|
| `phenomenon-summary` | sí | sí | sí | sí | sí |
| `phenomenon-vs-2025` | sí (en los dos periodos) | **no**: umbral fijo M ≥ 4 en los dos periodos; si `min_mag` > 4 se aplica | sí (en los dos periodos) | **no disponible** si hay selección | sí |
| `phenomenon-hourly` | sí | sí | sí | **no** (su dimensión) | sí |
| `phenomenon-daily` | sí | sí | sí | **no** (su dimensión) | sí |
| `phenomenon-by-country` | **no** (su dimensión) | sí | sí | sí | sí |
| `phenomenon-magnitude-bins` | sí | sí | **no** (su dimensión) | sí | sí |
| `phenomenon-coverage` | no | no | no | no | no (es de todo el histórico) |
| `filter-countries` | no | no | no | no | no |
| Resto (tubería y fuente) | no | no | no | no | no: conservan sus ventanas fijas de la 017 |

**Invariantes** (se prueban con datos conocidos y recuentos independientes):

1. Sin parámetros, las 19 consultas de la 017 dan los mismos resultados.
2. `phenomenon-summary.events` = recuento independiente con todos los filtros.
3. La suma de `phenomenon-hourly.events` (y de `phenomenon-daily.events`) = recuento con todos los filtros **excepto la selección de ventana**; sus filas son `window_hours` y `window_hours / 24`.
4. La suma de `phenomenon-by-country.events` = recuento con todos los filtros **excepto el país**.
5. La suma de `phenomenon-magnitude-bins.events` = recuento con todos los filtros **excepto el intervalo y con magnitud conocida**; esta suma más `magnitude_null` (sin filtros de magnitud) no es el total en cuanto hay un filtro de magnitud: es lo esperado.
6. Con un país seleccionado, `phenomenon-summary.events` = la barra de ese país de `phenomenon-by-country` (con los demás filtros).

## Consultas nuevas

| Nombre | Filas | Columnas | Denominador |
|--------|-------|----------|-------------|
| `phenomenon-daily` | `window_hours / 24` | `day_start`, `day_end`, **`events`** | Eventos reales de la ventana por día UTC, fin excluido; los días vacíos dan 0. Solo con ventanas de días enteros |
| `phenomenon-coverage` | un día UTC desde el primer día con eventos hasta el de la referencia | `day`, `m4_covered`, `all_covered` | Consultas correctas del feed en vivo y fin de la carga del catálogo; regla del feed del [data-model](../data-model.md), sección 5 |
| `filter-countries` | países con al menos un evento | `country_id`, `name_es`, `events` | Eventos reales de todo el histórico por país, ordenados por `events` descendente; sin «Sin país asignado» (se ofrece aparte) |

## Cambios en las consultas ya existentes

Solo las cinco del fenómeno se parametrizan; **mantienen nombre, columnas y orden**:

- `phenomenon-vs-2025`: `ratio` = (`recent_m4` / (`window_hours / 24`)) / `daily_mean`. Si hay selección de ventana, `ratio` es `NULL` y `ratio_display` es `no disponible`. Si el histórico de referencia da 0 eventos con esos filtros, `ratio` es `NULL` y `ratio_display` es `ND`. `filters_display` añade el país (`todo el mundo`, `sin país asignado` o `país <id>`).
- `phenomenon-by-country`: ya devuelve «Sin país asignado» siempre; con el filtro de magnitud o de selección puede valer 0.
- `phenomenon-magnitude-bins`: con `min_mag`, los intervalos por debajo no aparecen.

## Compatibilidad

- Las pruebas de la 017 (`tests/db/test_dashboard_queries.py`) deben seguir en verde con los mismos datos: la lista de nombres pasa de 19 a 22 y se añaden pruebas de parámetros.
- El banco `tests/benchmark/dashboard_benchmark.py` mide las consultas sin parámetros; se amplía con las tres nuevas y con una combinación de parámetros.
- Una herramienta que no fije variables (Metabase en una spec futura) usa el fichero tal cual: los valores por omisión son los de la 017.
- Seguridad: los valores llegan como parámetros enlazados de `set_config`; las consultas no concatenan texto del usuario.
