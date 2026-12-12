# P16 · Criterios de la rúbrica RA2 que cubre el panel (T025)

El cuadro de mando que se califica es el del cuaderno `notebooks/dashboard.ipynb` (spec 020, tabla en
[../020/n16-rubric.md](../020/n16-rubric.md)). El panel de Streamlit es su complemento web: la misma lectura del fenómeno con
las mismas cifras, más la calidad del dato y la tubería como cuadro de mando. Esta tabla dice qué nivel alcanza el panel en
cada criterio y con qué evidencia, sin dar por hecho que cuente para la nota.

| Criterio | Puntos | Nivel del panel | Por qué | Evidencia |
|---|---|---|---|---|
| 1. Extracción desde la base | 1,5 | **No aplica** | Por diseño el panel no se conecta a ninguna base (constitución 2.3.0, segunda excepción): lee la instantánea pública verificada. La extracción con SQLAlchemy, LEFT JOIN y coordenadas del JSON está en el cuaderno. «Tubería» explica de dónde salen los datos. | [p12-pipeline.md](p12-pipeline.md); cuaderno: [../020/n16-rubric.md](../020/n16-rubric.md) |
| 2. Limpieza y preparación | 2 | Excelente (en lo que puede mostrar) | «Calidad del dato» enseña el perfil antes de limpiar (tipos, ausentes, rangos, duplicados, versiones) y las anomalías con denominador (61 profundidades negativas, todas marcadas; 20.280 de 10 km; 37.410 sin país), cada una con la decisión justificada («En el mar (sin país)», se conservan y se marcan, última versión). Las variables derivadas (día, rango de magnitud, banda de profundidad) son las de los gráficos. | [p10-quality.md](p10-quality.md), [p11-quality-counts.md](p11-quality-counts.md) |
| 3. Objetivo, audiencia y KPI con contexto | 1,5 | Excelente | Objetivo y audiencia (divulgación) escritos bajo el título; 4 KPI relevantes (terremotos, M ≥ 6, magnitud máxima, % en el mar), todos con el mismo periodo del año anterior y los mismos filtros, variación (ND con referencia 0) y minigráfica; «Calidad» y «Tubería» también con 4 KPI con referencia. | [p04-p05-phenomenon.md](p04-p05-phenomenon.md), [p10-quality.md](p10-quality.md) |
| 4. Elección de visualizaciones | 1,5 | Excelente | Mapa de puntos para las ubicaciones, línea para la evolución diaria, barras ordenadas por valor para los países, histograma para la magnitud, barras por banda para la profundidad; 0 sectores, 0 3D, barras desde cero. | [p04-p05-phenomenon.md](p04-p05-phenomenon.md), [p13-p14-errors-palette.md](p13-p14-errors-palette.md) |
| 5. Diseño visual y jerarquía | 1,5 | Excelente | KPI arriba, mapa y línea en el centro, detalle abajo (lectura en Z, como el mockup); 5 visualizaciones; 4 colores con significado; etiquetas directas; títulos que dicen qué se ve; sin bordes ni fondos; letra grande (ejes ≥ 14 px). Feedback del profesor: todo en una pantalla (cabe en 1920×950, la ventana real de un monitor 1920×1080), filtros en el lateral izquierdo, KPI con minigráfica, web responsiva (tableta y móvil sin desplazamiento lateral). | [p08-p09-layout.md](p08-p09-layout.md), [screens/](screens/) |
| 6. Interactividad | 1 | Excelente | Filtros útiles para la audiencia en el lateral (periodo, rango de magnitud, país o «En el mar (sin país)») que actualizan toda la página en < 2 s y se conservan entre páginas; tooltips del mapa con lugar, fecha y hora UTC, magnitud y profundidad; el título y la declaración mantienen el contexto; «Quitar filtros». | [p06-p07-filters.md](p06-p07-filters.md) |
| 7. Documentación, conclusiones y reproducibilidad | 1 | Bueno (como complemento) | Se ejecuta sin errores (54 pruebas del panel, suite general sin fallos); cada página explica lo que muestra y sus decisiones (declaración, aviso de periodo incompleto y de que no es predicción, «Tubería» explica el recorrido); reproducible con la instantánea pública. Las 3 conclusiones escritas están en el cuaderno, no en el panel. | [p01-tests.md](p01-tests.md), [p12-pipeline.md](p12-pipeline.md) |

**Despliegue** (FR-041): guía local `docs/evidence/021/author-steps.md` (no versionada). La autora lo desplegó desde
`main` en **https://seismicobservatory-dashboard.streamlit.app** (T026).

**Comprobación del despliegue** (2026-12-12, Chrome con playwright-core, 1920×950): «Fenómeno», «Calidad del dato» y
«Tubería» abren con 0 excepciones y el pie «Datos: instantánea del 2026-12-11 23:20 UTC»; el lateral de filtros se pliega
y se vuelve a abrir con el botón «»» (corrección del PR #31).

**Resultado**: superado.
