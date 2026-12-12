# P12 · «Tubería» (T022)

**Montaje**: panel en local con la instantánea `20261212-0020`, periodo noviembre de 2026. Captura:
[tuberia-1920x1080.png](screens/tuberia-1920x1080.png).

## Esperado (FR-027 a FR-031)

Diagrama USGS → Kafka → consumidor → PostgreSQL → instantánea → panel con cifras donde la instantánea las tiene y «no
disponible sin conexión a la base» en Kafka y el consumidor; frescura; KPI y consultas por día iguales a un recuento
independiente; sin `replay_selection`; solo aplica el periodo.

## Observado

Declaración: «Cómo llegan los datos al panel · datos de la instantánea del 2026-12-11 23:20 UTC · filtro: periodo ·
unidades: consultas, % y ms · sin duración: 0. El periodo reciente puede estar incompleto.»

| KPI (noviembre de 2026) | Valor | Referencia |
|---|---|---|
| Consultas a USGS | 2.587 | ND · 0 en el periodo anterior (el registro empieza el 15 nov 2026) |
| Correctas (%) | 99,1 % | ND |
| Duración media (ms) | 244 | ND |
| Con reintento | 16 | ND |

Diagrama: USGS «2.587 consultas en noviembre de 2026» → Kafka «no disponible sin conexión a la base» → Consumidor «no
disponible sin conexión a la base» → PostgreSQL «34.709 eventos nuevos en noviembre de 2026 · 54.709 versiones en total (sin
fecha propia) · 2 en cuarentena» → Instantánea «Referencia 2026-12-11 23:20 UTC · generada 2026-12-11 23:20 UTC» → Panel.

Consultas a USGS por día: barras correctas (azul) y fallidas (naranja) desde cero. Frescura: referencia, generación,
antigüedad 0 días, «se publica una vez al día».

**Recuentos**: `tests/dashboard/test_panel_queries.py` compara `panel-extractions-daily`, `panel-ingestion-daily` y
`panel-pipeline-totals` con un recuento independiente sobre los CSV de la instantánea real (0 diferencias; 9.507 consultas =
9.523 − 16 de selección para la reproducción, ver P11) y `tests/dashboard/test_panel_data.py` comprueba las sumas por
periodo, la duración media exacta (suma de duraciones entre consultas con duración) y el periodo sin registros.

**Periodo sin registros**: con octubre de 2026 o 2025 la página muestra «El registro de consultas empieza el 15 nov 2026;
este periodo no tiene consultas registradas» en lugar de ceros (prueba de `test_panel_data.py` y de `test_app.py`).

**Corrección durante la implementación**: la primera versión daba una «duración típica» como mediana ponderada de medianas
diarias, aproximada. Se cambió a la media exacta y se añadió `no_duration` a `panel-extractions-daily`.

**Resultado**: superado.
