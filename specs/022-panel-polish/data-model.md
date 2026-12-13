# Modelo de datos (fase 1): pulido del panel

No hay tablas, consultas ni campos nuevos en la instantánea. Las entidades son estructuras en memoria que el panel y
el cuaderno calculan al cargar la instantánea.

## 1. Periodo (`dashboard.delivery.periods()`)

Un elemento de la lista `payload["periods"]`. Intervalos `[start, end)` en UTC, siempre a medianoche.

| Campo | Tipo | Regla |
|---|---|---|
| `id` | str | `last-30d`, `AAAA-MM`, `AAAA` o `AAAA-ytd`. Únicos. Los tres últimos no cambian. |
| `kind` | str | **Nuevo.** `recent`, `month`, `year` o `ytd`. |
| `label` | str | `recent`: «Últimos 30 días (hasta el <d> <mes>)»; el resto, como hoy. |
| `ref_label` | str | **Nuevo.** `recent`: «mismas fechas de <año de start − 1>»; el resto: `label` con su primer año restado en 1 (lo que hoy hacen `_ref_label` y `refLabel`). |
| `start` | ISO str | `recent`: `hoy − 30 días`, siendo `hoy` la medianoche UTC del día de `reference_time`. |
| `end` | ISO str | `recent`: `hoy` (excluido). Último día incluido: `hoy − 1 día`. |

Orden: `last-30d` primero; después meses, años y año en curso, como hoy.

Validación:
- `last-30d` existe siempre que haya hora de referencia (30 días completos antes de ella).
- `reference_time` a las 00:00:00 UTC exactas: `hoy` es ese mismo día, así que el periodo termina el día anterior.
- Referencia del año anterior: `period_bounds` desplaza `start` y `end` un año; un 29 de febrero pasa a 28.

`default_filters(reference_time)` → `{"period": "last-30d", "mag_lo": 4.0, "mag_hi": 9.0, "area": "all"}`.

## 2. Información de periodo (`dashboard.panel_data.period_info`)

| Campo | Regla |
|---|---|
| `year_ago` | `(start − 1 año, end − 1 año)`, como hoy. |
| `previous` | `month`: el mes anterior; `year`/`ytd`: el año anterior completo (como hoy); **`recent`: `(start − 30 días, start)`**. |
| `weekly` | `(end − start) > 62 días`; `recent` es diario. |

Se elige por `kind`, ya no por `len(period_id)`.

## 3. Serie de minigráfica

Lista de valores por día o por semana (`spark_current` / `spark_reference` o las series de `aggregate`).

| Regla | Valor |
|---|---|
| Punto con valor | no `None` y no NaN |
| Dibujable | al menos `MIN_SPARK_POINTS = 5` puntos con valor en la serie actual |
| No dibujable | hueco vacío de la misma altura que la minigráfica (46 px) y la misma etiqueta de paso, para alinear la fila |

La serie de referencia se dibuja solo si la actual es dibujable y ella misma tiene al menos 5 puntos con valor.

## 4. Medida de pantalla (`docs/evidence/022/screens/measures.json`)

Una fila por página y tamaño:
`page`, `width`, `height`, `file`, `loadMs`, `mainScrollHeight`, `mainClientHeight`, `fitsHeight`
(`mainScrollHeight ≤ mainClientHeight`), `docScrollWidth`, `innerWidth`, `fitsWidth`, `charts`, `exceptions`,
`pageErrors`.

## 5. Prueba del botón del lateral (`docs/evidence/022/sidebar/sidebar.json`)

Una fila por tamaño (1920×950, 390×844) y fase (`inicial`, `tras-scroll`, `tras-abrir`, `tras-recargar-plegado`):
`collapseButtonVisible`, `expandButtonVisible`, `expandButtonBox`, `overlapsText` (lista de elementos de texto bajo el
botón), `sidebarOpenAfterClick`, captura.
