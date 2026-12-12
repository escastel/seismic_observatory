# Contrato: `dashboard/aggregate.py` ≡ `dashboard/assets/delivery_aggregate.js`

## Interfaz

```text
aggregate(payload: dict, filters: dict) -> dict
period_bounds(payload: dict, period_id: str) -> dict   # start, end, rstart, rend en segundos UTC
```

- `payload`: el que produce `delivery.pack()` (schema 1). No se modifica.
- `filters`: `{"period": id, "mag_lo": float, "mag_hi": float, "area": "all" | "sea" | country_id}`, exactamente el formato
  que usa la página HTML del cuaderno.
- Salida: el mismo diccionario que `aggregate()` en JS, con las mismas claves, el mismo orden de listas y los mismos valores:
  `kpis`, `daily`, `map_points`, `countries`, `sea`, `magnitude_hist`, `depth_bands`, `missing`, `meta`. `None` donde JS da
  `null`.

## Reglas que MUST reproducirse tal cual

1. Periodo `[start, end)` desde `payload["periods"]`; referencia = cada extremo un año antes, con 29-feb → 28-feb.
2. Ámbito M ≥ 4; `m < mag_lo` fuera; si `mag_hi < 9`, `m >= mag_hi` fuera (9,0 incluye 9 y más); área: `all` todo, `sea` índice
   −1, país por índice, país desconocido no casa con nada.
3. Serie diaria: `n = round((end − start) / 86400)` días; cada día es la suma de sus ventanas horarias; días sin eventos = 0;
   la serie más corta se rellena con `None` al alinear por posición.
4. KPI y variaciones: `events` relativa en %, `strong` y `max_mag` absolutas, `sea_pct` en puntos porcentuales; ND (`None` en
   `change` y el texto «ND» en `change_display`) cuando la referencia es 0 o no existe; mismos redondeos y formato español
   (`fmt`, `signed`) que JS.
5. Países: sin mar, `current > 0`, por `current` descendente y `country_id` ASCII ascendente, los 8 primeros, con su valor del
   año anterior (0 si no hay).
6. Histograma: tramos `mag_lo, mag_lo + 0,5, …` mientras `b < mag_hi` y `b <= 8,0`; por encima de 8,5 cae en el tramo 8,0.
7. Bandas: `< 70` (incluidas las negativas), `70–300`, `> 300` km; sin profundidad no cuenta y va a `missing`.

## Prueba de equivalencia (`tests/dashboard/test_aggregate.py`)

- Para cada combinación, `node tests/notebook/aggregate_cli.js` recibe `{"payload", "filters": [...]}` y su salida compacta se
  compara con la compactación equivalente de la salida de Python (misma función `compact` reescrita en la prueba), campo a
  campo; decimales con tolerancia absoluta 1e-9; textos idénticos.
- Combinaciones mínimas: por defecto; año 2025; año 2026; un mes de febrero; magnitud 6,0–9,0; magnitud 4,5–5,0; el país con
  más eventos; `sea`; una combinación sin eventos (país sin eventos en el periodo).
- Sobre la instantánea sintética de `support.py` siempre; sobre la real de `data/snapshots/` cuando está montada (si no, la
  prueba se salta con el motivo; la evidencia P3 se toma con ella montada).
- En la imagen del panel (`PANEL_TEST_IMAGE=1`), si falta `node` la prueba falla (no se salta); en otras imágenes, como la general `tests`, se salta indicando que va en la del panel.
