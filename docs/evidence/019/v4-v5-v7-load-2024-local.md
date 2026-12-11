# V4, V5 y V7 · Carga de marzo de 2024 en modo local (2026-12-11)

Stack en modo local (consumer, producer, api y jupyter con DB_HOST=postgres; db-tunnel parado). Antes de la carga: 0 eventos de marzo de 2024.

## V4 · Primera carga

```text
docker compose --profile tools run --rm --no-deps catalog-loader --start 2024-03-01 --end 2024-04-01
2024-03-01T00:00:00Z → 2024-04-01T00:00:00Z: declared 1122, received 1122, published 1122 (descargado)
Periodo 2024-03-01T00:00:00Z → 2024-04-01T00:00:00Z · magnitud ≥ 4 · tipo earthquake
Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2024-03-01 00:00:00 → 2024-04-01 00:00:00           1122       1122       1122         0       1122  descargado
Repetidos entre intervalos: 0
Eventos distintos:      1122
Declarados por USGS:    1122   (recuento del periodo completo al terminar)
Diferencia:             0
```

Base tras la carga: 1122 eventos del catálogo en marzo de 2024. Recuento independiente (identificadores de terremotos del fichero descargado `2024-03-01T000000Z_2024-04-01T000000Z_m4_earthquake_950ccedf9f03.geojson`): 1122. **Superado.**

## V5 · Repetir la carga

```text
2024-03-01T00:00:00Z → 2024-04-01T00:00:00Z: declared 1122, received 1122, published 0 (reutilizado)
Periodo 2024-03-01T00:00:00Z → 2024-04-01T00:00:00Z · magnitud ≥ 4 · tipo earthquake
Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2024-03-01 00:00:00 → 2024-04-01 00:00:00           1122       1122       1122         0          0  reutilizado
Repetidos entre intervalos: 0
Eventos distintos:      1122
Declarados por USGS:    1122   (recuento del periodo completo al terminar)
Diferencia:             0
```

El fichero se reutiliza (misma huella) y la base sigue con 1122 filas y 1122 identificadores distintos. **Superado.**

## V7 · Cobertura por día (`catalog-coverage-by-day`)

- Marzo de 2024 (`2024-03-01` a `2024-04-01`): **0 días sin cubrir**.
- Control negativo, `2024-02-25` a `2024-03-03`: salen sin cubrir los 5 días de febrero (25 a 29, no cargados) y ninguno de marzo. **Superado.**
