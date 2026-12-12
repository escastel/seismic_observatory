# P11 · Recuentos de calidad sobre la instantánea real (T008)

**Instantánea**: `data/snapshots/20261212-0020/dashboard-snapshot.tar.gz` (v2, referencia 2026-12-11 23:20:39 UTC; la misma
que se publicó en `snapshot-v2` ese día). Ignorada por Git.

**Orden** (imagen del panel, sin red, repositorio en solo lectura): un script de un solo uso abre la instantánea con
`dashboard.engine.open_snapshot` y ejecuta las consultas de `db/queries/panel.sql`.

## Esperado

Coherente con el manifiesto: 51 917 eventos en `event_current`, 54 709 filas en `event_version`, 9 523 consultas en
`extraction` (de ellas 16 `replay_selection`, que se excluyen), 2 entradas de cuarentena reales.

## Observado

| Consulta | Resultado |
|---|---|
| `panel-profile-totals` | 51 917 eventos · 54 709 versiones · 0 duplicados · 1 439 revisados · 61 profundidades negativas, 61 con `negative_depth` · 20 280 de 10 km · 37 410 sin país · 0 sin magnitud · 24 magnitudes negativas · 9 escalas |
| `panel-pipeline-totals` | 9 507 consultas (9 523 − 16 de selección para la reproducción) · primera 2026-11-15 11:31 UTC · última 2026-12-11 23:20 UTC · 51 917 eventos · 54 709 versiones · 2 en cuarentena |
| `panel-profile` | 8 filas (event_id, event_time, magnitude, mag_type, depth_km, latitude, longitude, country_id); magnitud −1,26 a 8,8; profundidad −3,17 a 683,578 km; latitud y longitud dentro de rango; 110 países distintos |
| `panel-quality-daily` | 1 076 días (2024-01-01 a 2026-12-11) |
| `panel-extractions-daily` | 21 filas desde 2026-11-15 |
| `panel-quarantine-daily` | 1 día (2026-11-15, 2 entradas) |

Las pruebas `tests/dashboard/test_panel_queries.py` comparan cada consulta con un recuento independiente hecho con `csv`
sobre esta misma instantánea: 0 diferencias (8 de 8; ver P1).

**Diferencia con el mockup**: el mockup se hizo con una instantánea anterior (35 312 eventos; 36 negativas, 31 marcadas). En
la actual las 61 negativas están marcadas (la spec 019 corrigió las 5 sin marca con `quality-reflag`), así que la línea de
hallazgo no debe repetir «negativas sin marcar» si no las hay: sale de las cifras.

**Resultado**: superado.
