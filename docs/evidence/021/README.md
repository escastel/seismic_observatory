# Evidencia de la spec 021: panel de Streamlit en tres páginas

Escenarios de [quickstart.md](../../../specs/021-streamlit-pages/quickstart.md). Todo en local, con la instantánea v2 de
`data/snapshots/` (ignorada por Git) o la sintética de las pruebas; nada contra la base en uso.

| Id | Escenario | Esperado | Observado | Evidencia |
|---|---|---|---|---|
| P1 | Pruebas del panel | 0 fallos, paridad con node incluida | 54 pruebas del panel superadas (paridad con node incluida); suite general 617 + 542 sin fallos | [p01-tests.md](p01-tests.md) |
| P2 | Tres páginas y navegación | Fenómeno por defecto; las 3 abren sin errores | Fenómeno en `/`; Calidad y Tubería abren por menú y por URL, 0 excepciones | [p02-p15-pages-secrets.md](p02-p15-pages-secrets.md) |
| P3 | Mismas cifras que el cuaderno | 0 discrepancias en ≥ 7 combinaciones sobre la instantánea real | 0 discrepancias en 9 combinaciones sobre la instantánea real | [p03-parity.md](p03-parity.md) |
| P4 | KPI de Fenómeno | 4 KPI con referencia, variación o ND y minigráfica | 4 KPI con año anterior, variación o ND y minigráfica | [p04-p05-phenomenon.md](p04-p05-phenomenon.md) |
| P5 | Visualizaciones de Fenómeno | 5 visualizaciones; barras desde cero; 0 sectores ni 3D | 5 visualizaciones; barras desde cero; 0 sectores ni 3D | [p04-p05-phenomenon.md](p04-p05-phenomenon.md) |
| P6 | Filtros | Actualizan toda la página en < 3 s; «Quitar filtros»; sin eventos = 0/ND | Periodo 1,8 s, mar 1,4 s, magnitud 0,5 s, quitar 0,5 s; 0 excepciones | [p06-p07-filters.md](p06-p07-filters.md) |
| P7 | Filtros entre páginas | Se conservan; «No aplica en esta página» | Filtros conservados entre páginas; «No aplica en esta página» visible | [p06-p07-filters.md](p06-p07-filters.md) |
| P8 | Una pantalla a 1920×1080 | `scrollHeight ≤ innerHeight` en Fenómeno | Fenómeno 1080/1080 y 950/950 (ventana real de un monitor 1920×1080) | [p08-p09-layout.md](p08-p09-layout.md) |
| P9 | Tableta y móvil | `scrollWidth ≤ innerWidth` en las 3 páginas | Sin desplazamiento lateral a 1024 y 390 px en las 3 páginas | [p08-p09-layout.md](p08-p09-layout.md) |
| P10 | Calidad: KPI y gráficos | 4 KPI con referencia escrita; 3 visualizaciones | 4 KPI con referencia escrita; 3 visualizaciones | [p10-quality.md](p10-quality.md) |
| P11 | Calidad: perfil y recuentos | Recuentos = recuento independiente | Recuentos del panel = recuento independiente (51.917 eventos, 61 negativas, 20.280 a 10 km…) | [p11-quality-counts.md](p11-quality-counts.md) |
| P12 | Tubería | Cifras = recuento independiente; Kafka y consumidor «no disponible» | Cifras = recuento independiente (9.507 consultas); Kafka y consumidor «no disponible» | [p12-pipeline.md](p12-pipeline.md) |
| P13 | Instantánea antigua y errores | Aviso > 7 días; mensaje claro si no descarga | Aviso > 7 días; mensaje claro sin descarga, 0 excepciones | [p13-p14-errors-palette.md](p13-p14-errors-palette.md) |
| P14 | Paleta y textos | 4 colores con significado; español; sin `event_id` | 4 colores con significado; textos en español; sin `event_id` | [p13-p14-errors-palette.md](p13-p14-errors-palette.md) |
| P15 | Sin secretos | 0 IP, claves o tokens; mockups y rúbrica sin versionar | 0 coincidencias; mockups, rúbrica y guía ignorados. Palabras prohibidas (valores reales, lanzada por la autora): OK | [p02-p15-pages-secrets.md](p02-p15-pages-secrets.md) |
| P16 | Rúbrica y despliegue | Tabla de 7 criterios; URL desplegada por la autora | Tabla de 7 criterios; desplegado en https://seismicobservatory-dashboard.streamlit.app, 3 páginas sin excepciones | [p16-rubric.md](p16-rubric.md) |
