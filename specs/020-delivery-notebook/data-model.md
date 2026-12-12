# Data Model: Cuaderno de entrega (spec 020)

Ninguna tabla ni columna nueva en la base. Este documento describe los conjuntos que construye el cuaderno y la carga de datos del
cuadro de mando. Nombres de columnas y variables en inglés; etiquetas visibles en español.

## 1. Evento extraído (`events_raw`)

Resultado de `delivery-events-json` (base) o `delivery-events` (instantánea). Una fila por evento real con ocurrencia desde
2024-01-01 00:00 UTC (todas las magnitudes, también sin magnitud). Ni sintéticos ni reproducción.

| Columna | Tipo SQL | Origen | Nulos |
|---|---|---|---|
| `event_id` | text | `core.event_current` | no |
| `event_time` | timestamptz | idem | no |
| `magnitude` | double precision | idem | sí (ND) |
| `mag_type` | text | idem | sí |
| `depth_km` | double precision | idem (puede ser negativa) | sí (ND) |
| `latitude` | double precision | base: `payload->'geometry'->'coordinates'->>1`; instantánea: columna | no |
| `longitude` | double precision | base: `…->>0`; instantánea: columna | no |
| `place` | text | idem | sí |
| `country_id` | text | idem (`ADM0_A3`, no es ISO) | sí = sin polígono |
| `country_name` | text | `core.dim_country.name_es` por LEFT JOIN | sí = sin país |
| `quality_flags` | text[] | idem | no (lista vacía) |

Regla: `count(events_raw) = delivery-count` (FR-008).

## 2. Perfil de calidad (`quality_profile`)

Tabla larga con `check`, `count`, `denominator`, `pct` y `note`. Se calcula **antes** de cualquier transformación.

- Tipos: `events_raw.dtypes`.
- Nulos por columna.
- Rangos: mínimo y máximo de `magnitude`, `depth_km`, `latitude`, `longitude`, `event_time`.
- Duplicados de `event_id` (se espera 0: la base tiene una fila por evento).
- Versiones por evento: `delivery-versions` (1, 2, 3+ versiones).
- Anomalías: magnitud < 0; profundidad < 0; profundidad = 10 km exactos; sin país; fuera del ámbito (M < 4 o sin magnitud).
- Denominador: todos los eventos extraídos, salvo en las anomalías de magnitud y profundidad, cuyo denominador son los eventos con ese
  valor presente (se indica en `note`).

## 3. Evento preparado (`events`)

`events_raw` más:

| Variable | Regla |
|---|---|
| `event_time` | `datetime64[ns, UTC]` (FR-015) |
| `day` | fecha UTC del evento (`event_time.dt.floor("D")`) = ventana diaria = suma de 24 ventanas horarias |
| `month` | periodo mensual UTC (`2026-11`) |
| `country_label` | `country_name` o «En el mar (sin país)» (FR-012) |
| `is_sea` | `country_id` nulo |
| `mag_bin` | `floor(magnitude × 2) / 2` (rango de 0,5; nulo si no hay magnitud); etiqueta «4,0–4,5» |
| `depth_band` | «< 70 km» (incluye negativas), «70–300 km», «> 300 km»; nulo si no hay profundidad |
| `flag_negative_depth` | `depth_km < 0` |
| `flag_depth_10km` | `depth_km == 10` |
| `in_scope` | `magnitude >= 4` (ámbito del cuadro de mando) |

Regla: `len(events) == len(events_raw)` (SC-004). La tabla «antes y después» muestra los recuentos con denominador.

## 4. Estado de filtros

| Campo | Valores | Por defecto |
|---|---|---|
| `period` | `YYYY-MM` (meses completos desde `2025-01`), `2025`, `2026-ytd` | último mes completo |
| `mag_lo` | 4,0 … 8,5 en pasos de 0,5 | 4,0 |
| `mag_hi` | 4,5 … 9,0 en pasos de 0,5, `> mag_lo` | 9,0 (incluye ≥ 9) |
| `area` | `all`, `sea` o un `country_id` | `all` |

Intervalo del periodo: `[start, end)` en UTC. Referencia: `[start − 1 año, end − 1 año)`. `2026-ytd` termina en el último día UTC
completo respecto a la hora de referencia (ahora en modo base; la de la instantánea en ese modo).

## 5. Conjuntos agregados (uno por visualización o KPI)

Función `aggregate(events, filters) -> dict[str, DataFrame]`, visible en el cuaderno. Aplica `in_scope`, el rango de magnitud y el
área a los **dos** periodos.

| Nombre | Columnas | Para |
|---|---|---|
| `kpis` | `kpi`, `current`, `previous`, `change`, `change_kind` (`pct`/`abs`/`pp`), `change_display` | 4 KPI |
| `daily` | `position`, `day_current`, `events_current`, `max_mag_current`, `strong_cum_current`, `sea_pct_current` y lo mismo `_previous` | línea diaria y minigráficas |
| `map_points` | `event_id`, `longitude`, `latitude`, `magnitude`, `depth_km`, `place`, `event_time`, `is_strong` | mapa |
| `countries` | `country_label`, `events_current`, `events_previous`, `rank` | barras por país (sin el mar); y `sea_current`, `sea_previous` aparte |
| `magnitude_hist` | `mag_bin`, `label`, `events_current`, `events_previous` | histograma |
| `depth_bands` | `depth_band`, `events_current`, `events_previous` | profundidad |
| `missing` | `no_depth_current`, `no_depth_previous`, `out_of_scope` | línea «sin valor» |

KPI: `events` (recuento), `strong` (M ≥ 6), `max_magnitude` (ND si no hay eventos), `sea_pct` (eventos en el mar / eventos, ND si 0).

## 6. Carga del cuadro de mando (JSON incrustado)

Generada por `dashboard.delivery.pack(events, reference_time)`; solo eventos `in_scope`. Formato columnar para ocupar poco:

```json
{
  "schema": 1,
  "reference_time": "2026-12-12T09:00:00+00:00",
  "origin": "base | snapshot",
  "default": {"period": "2026-11", "mag_lo": 4.0, "mag_hi": 9.0, "area": "all"},
  "periods": [{"id": "2026-11", "label": "noviembre de 2026", "start": "…", "end": "…"}],
  "countries": [["JPN", "Japón"], ["…", "…"]],
  "events": {
    "t": [1730419200, …],        // segundos Unix UTC
    "m": [4.6, …],               // magnitud, 1 decimal
    "d": [10.0, null, …],        // profundidad km, 1 decimal, null = ND
    "lat": [35.12, …], "lon": [139.4, …],  // 2 decimales (solo para dibujar)
    "c": [12, -1, …],            // índice en countries, -1 = en el mar
    "p": ["12 km SSW of …", …]   // lugar, "" si falta
  }
}
```

El redondeo de coordenadas es solo de presentación; los agregados no dependen de ellas. El JSON no lleva `event_id` ni ningún dato
fuera de lo que ya publica la instantánea (constitución, segunda excepción).

## 7. Copia de entrega

En `data/exports/` (ignorado por Git), con la misma marca de tiempo UTC `AAAAMMDD-HHMM`:

- `03-entrega-<ts>.ipynb`: el cuaderno ejecutado con salidas.
- `03-entrega-<ts>.html`: su HTML (nbconvert, sin MathJax ni require.js externos).
- `03-entrega-cuadro-<ts>.html`: el cuadro de mando autónomo a pantalla completa.
