# N16 · Cumplimiento de la rúbrica RA2 (criterios 1–7)

Cuaderno `notebooks/03-entrega.ipynb` y su cuadro de mando autónomo. Evidencia de la base local y de la instantánea
(2026-12-12); la copia de entrega contra la base en uso la genera la autora (N13) y la prueba en Colab también (N15).

| # | Criterio (puntos) | Nivel buscado | Cómo se cumple | Evidencia |
|---|---|---|---|---|
| 1 | Extracción de datos desde la base (1,5) | Excelente | SQLAlchemy 2.1 + psycopg; credenciales solo de variables de entorno, nunca impresas. Consulta con nombre de `db/queries/delivery.sql`: columnas explícitas (sin `SELECT *`), `LEFT JOIN core.dim_country` (se conservan los 27 083 terremotos sin país de la base local), **latitud y longitud extraídas del JSON** `payload -> 'geometry' -> 'coordinates'` en la propia consulta, con una consulta de control (0 discrepancias con las columnas). Rol de solo lectura y transacciones de solo lectura; una escritura de prueba se rechaza. `engine.dispose()` al terminar | [n01-sql-validation.txt](n01-sql-validation.txt), [n01-delivery-queries.txt](n01-delivery-queries.txt), [n08-extraction.txt](n08-extraction.txt), [n09-read-only.txt](n09-read-only.txt) |
| 2 | Limpieza y preparación (2) | Excelente | Perfil de calidad **antes** de limpiar: tipos, ausentes con su porcentaje, rangos, duplicados, anomalías con denominador y versiones. Decisiones justificadas en una tabla: «En el mar (sin país)» (nunca se borra ni se asigna al país más cercano), profundidad negativa y de 10 km conservadas y marcadas, ausentes como ND. Fechas a `datetime` UTC; variables derivadas día, mes, rango de magnitud de 0,5 y banda de profundidad (< 70, 70–300, > 300 km). `aggregate()` devuelve **un DataFrame por KPI y gráfica**; cuadra con el SQL | [n03-no-outputs.txt](n03-no-outputs.txt) (etiquetas `profile`, `clean-notes`, `clean`, `aggregate`), [n07-local-mode.txt](n07-local-mode.txt) (punto 7), [n05-equivalence.txt](n05-equivalence.txt) |
| 3 | Objetivo, audiencia y KPI con contexto (1,5) | Excelente | Fase 0: objetivo escrito, audiencia **divulgación**, preguntas que responde y por qué esos KPI. **4 KPI** (terremotos, fuertes M ≥ 6, magnitud máxima, % en el mar), todos comparados con el **mismo periodo del año anterior con los mismos filtros** (variación, o ND si la referencia es 0) y con **minigráfica** | [n11-one-screen.png](n11-one-screen.png), [n11-one-screen.txt](n11-one-screen.txt), [n12-filters-area-chile.png](n12-filters-area-chile.png) (ND) |
| 4 | Elección de visualizaciones (1,5) | Excelente | Mapa de puntos (hay ubicaciones), línea diaria frente al año anterior (evolución), barras horizontales **ordenadas por valor** (países), histograma de magnitud en tramos de 0,5 (distribución), barras por bandas de profundidad. Sin sectores ni 3D; los 3 gráficos de barras empiezan en 0 (comprobado en la página renderizada); tabla «por qué cada gráfico» en la fase 3 | [n06-chart-rules.txt](n06-chart-rules.txt) |
| 5 | Diseño visual y jerarquía (1,5) | Excelente | Lectura en Z: título con declaración, KPI arriba, mapa y línea en el centro, detalle abajo; filtros en el lateral izquierdo. **5 gráficos + 4 minigráficas** de KPI. Paleta de 4 colores con significado (azul periodo, gris año anterior, naranja M ≥ 6, gris oscuro texto). Etiquetas directas sobre barras y máximo de la línea; letra de 13 px o más en los gráficos; sin fondos, bordes ni adornos. **Todo en una pantalla 1920×1080** (scrollHeight = 1080) y adaptado a tableta y móvil | [n11-one-screen.png](n11-one-screen.png), [n12-responsive-768.png](n12-responsive-768.png), [n12-responsive-390.png](n12-responsive-390.png), [n12-filters.txt](n12-filters.txt) |
| 6 | Interactividad (1) | Excelente | Filtros de **periodo** (mes completo o año), **rango de magnitud** y **país o «En el mar»**, más «Quitar filtros». Actualizan título, declaración, KPI y los 5 gráficos (127–230 ms) **también en el HTML exportado**, sin servidor ni red. Tooltip del mapa con lugar, fecha y hora UTC, magnitud y profundidad. El título y la declaración siempre dicen qué se está viendo | [n12-filters.txt](n12-filters.txt), [n12-filters-*.png](.), [n12-browser-report.json](n12-browser-report.json), [n05-equivalence.txt](n05-equivalence.txt) (JS = pandas en 8 combinaciones) |
| 7 | Documentación, conclusiones y reproducibilidad (1) | Excelente | Se ejecuta de principio a fin sin errores en los dos modos (base local 7 s, instantánea sin red 15 s). Markdown en cada fase con las decisiones de extracción, limpieza y diseño. **5 conclusiones** calculadas a partir de los mismos agregados del cuadro de mando (no escritas a mano), para divulgación, con una advertencia final. Versionado sin salidas; copia ejecutada sin secretos en `data/exports/` | [n07-local-mode.txt](n07-local-mode.txt), [n04-snapshot-mode.txt](n04-snapshot-mode.txt), [n03-no-outputs.txt](n03-no-outputs.txt), [n10-export-local.txt](n10-export-local.txt), [n14-single-notebook.txt](n14-single-notebook.txt) |

## Feedback del profesor

| Nota de clase | Cumplimiento |
|---|---|
| Todo en una pantalla, sin scroll ni acciones | scrollHeight = 1080 a 1920×1080 (N11) |
| Letras más grandes | Textos de 14–16 px, KPI de 32–44 px, etiquetas de gráficos ≥ 13 px |
| KPI arriba, lectura en Z | Sí (N11) |
| Filtros en el lateral izquierdo | Sí; en pantallas estrechas pasan arriba |
| KPI con minigráfica | Las 4 (por día, acumulado, máximo por día, % por día) |
| Estadísticas de calidad del dato | Fase 2: tipos, ausentes, rangos, duplicados, anomalías y versiones |
| Página web responsiva | 1366, 768 y 390 px sin desbordar (n12-filters.txt) |
| Datos actualizados y comparación con el año anterior | Último mes completo por defecto; todo se compara con el mismo periodo del año anterior |

## Pruebas de la autora

- **N13**: copia de entrega contra la base en uso, superada (51 950 filas = SQL, KPI = SQL), publicada como
  `notebooks/dashboard.ipynb` y `notebook-html/`. Falta repetir la comprobación de palabras prohibidas con los valores reales.
- **N15**: Colab desde la etiqueta `dashboard-colab-3`, superada (unos 2 minutos, sin errores, todos los filtros).
