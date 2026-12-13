# Contrato: periodos del panel y del cuaderno

Funciones de `dashboard/delivery.py` y `dashboard/panel_data.py` que comparten el panel (spec 021) y el cuaderno de
entrega (spec 020). Este contrato amplía, sin romperlo, el de la spec 020 (`specs/020-delivery-notebook/`).

## `delivery.periods(reference_time) -> list[dict]`

- Primer elemento: `{"id": "last-30d", "kind": "recent", "label": "Últimos 30 días (hasta el D mes)",
  "ref_label": "mismas fechas de AAAA", "start": ISO, "end": ISO}` con `end` = medianoche UTC del día de
  `reference_time` y `start` = `end − 30 días`.
- Después, en el orden de siempre, meses (`kind = "month"`), años (`"year"`) y año en curso (`"ytd"`), con sus `id`,
  `label`, `start` y `end` **sin cambios**; cada uno gana `kind` y `ref_label` (su `label` con el primer año − 1).
- Ejemplo con `reference_time = 2026-12-13T06:30Z`: `last-30d` = `[2026-11-13, 2026-12-13)`, etiqueta «Últimos 30 días
  (hasta el 12 dic)», referencia `[2025-11-13, 2025-12-13)` con rótulo «mismas fechas de 2025».

## `delivery.default_filters(reference_time) -> dict`

`{"period": "last-30d", "mag_lo": 4.0, "mag_hi": 9.0, "area": "all"}`. **Cambia** respecto a la spec 020 (antes, el
último mes completo). Cambio intencionado, decidido en la aclaración del 2026-12-13.

## `aggregate.period_bounds` / `periodBounds` (JS)

Sin cambios: leen `start` y `end` del periodo elegido y desplazan un año. `last-30d` funciona sin código nuevo.

## `delivery.js`

El rótulo de la referencia es `period.ref_label` si existe; si no (HTML exportados antes de esta spec), `refLabel(label)`
como hasta ahora.

## `panel_data.period_info(reference_time, period_id) -> dict`

Elige por `kind`. `previous` para `recent` = `(start − 30 días, start)`; para el resto, sin cambios. Un `period_id`
desconocido sigue lanzando `ValueError("Periodo desconocido: …")`.

## Compatibilidad

- El panel valida el periodo guardado contra la lista; uno que ya no existe vuelve a `default_filters`.
- Las pruebas de paridad Python–JavaScript (`tests/dashboard/test_aggregate.py`) cubren `last-30d`.
