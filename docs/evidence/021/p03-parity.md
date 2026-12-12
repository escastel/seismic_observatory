# P3 · «Fenómeno» da las mismas cifras que el cuaderno (FR-009, FR-032, SC-001)

## Razonamiento

El cuadro de mando del cuaderno `notebooks/dashboard.ipynb` calcula sus cifras de dos formas que la spec 020 ya demostró
iguales: pandas en el cuaderno y `dashboard/assets/delivery_aggregate.js` en la página HTML (comprobador
`tests/notebook/check_delivery.py`, punto 8, evidencia de la 020). El panel usa la misma consulta (`delivery-events`), la misma
preparación (`delivery.pack()`) y `dashboard/aggregate.py`, traducción literal de ese JS. Si Python = JS, panel = cuaderno,
sin tocar el cuaderno entregado.

## Orden

```bash
bash tests/dashboard/run_app_tests.sh test_aggregate.py -v
```

La imagen del panel lleva `nodejs` (Debian); la prueba ejecuta `node tests/notebook/aggregate_cli.js` con el mismo payload y
compara su salida compacta campo a campo con la de Python (decimales con tolerancia 1e-9, textos idénticos). Falla, no se salta,
si falta `node`. `run_app_tests.sh` pasa la instantánea local más reciente en `PANEL_REAL_SNAPSHOT`.

## Combinaciones (9, sobre la instantánea sintética y sobre la real `20261212-0020`)

| Nombre | Filtros |
|---|---|
| default | último mes completo (noviembre de 2026), magnitud 4,0–9,0, todo el mundo |
| year 2025 | 2025 completo |
| year 2026 | 2026 hasta el último día completo |
| february | febrero de 2025 (su referencia, febrero de 2024, tiene 29 días) |
| magnitude 6.0-9.0 | periodo por defecto, M ≥ 6 |
| magnitude 4.5-5.0 | 2025, 4,5 ≤ M < 5,0 |
| top country | 2025, el país con más eventos |
| sea | 2025, «En el mar (sin país)» |
| no events | periodo por defecto, un país sin eventos en ese periodo |

## Observado

```text
test_aggregate.py::test_synthetic_payload_matches_javascript PASSED
test_aggregate.py::test_formats_match_javascript_rules PASSED
test_aggregate.py::test_unknown_period_raises PASSED
test_aggregate.py::test_real_snapshot_matches_javascript PASSED
4 passed in 9.21s
```

0 discrepancias en las 9 combinaciones, en KPI (valor, referencia, variación y su texto), serie diaria, países, mar,
histograma, bandas de profundidad, sin valor y límites de los periodos.

**Detalles de JS que se reproducen**: `toFixed` redondea el valor binario exacto hacia arriba en los empates (en Python,
`Decimal(x).quantize(..., ROUND_HALF_UP)`); `Math.round` para el número de días; 29-feb → 28-feb al restar un año.

**Resultado**: superado.
