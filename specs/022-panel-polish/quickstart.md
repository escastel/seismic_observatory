# Quickstart (validación): pulido del panel

Todo en local, Windows 11 + Docker Desktop + Git Bash. Nada contra la base en uso ni con `compose.remote-db.yaml`.
Evidencia en `docs/evidence/022/`. Contratos: [periods.md](contracts/periods.md) y [panel-ui.md](contracts/panel-ui.md).

## Requisitos previos

- Una instantánea local en `data/snapshots/<AAAAMMDD-HHMM>/` (ignorada por Git), la más reciente.
- `playwright-core` en una carpeta local (`PLAYWRIGHT_CORE`) y Chrome instalado (`CHROME`), como en la spec 021.
- Imagen de pruebas del panel (`bash tests/dashboard/run_app_tests.sh` la construye si falta).

## Arrancar el panel en local

Como en la spec 021: `streamlit run streamlit_app/app.py` con `DASHBOARD_SNAPSHOT_BASE_URL=file://<carpeta de la
instantánea>` en el contenedor de pruebas del panel con el puerto 8501 publicado (orden exacta en
`docs/evidence/021/`). Antes de cambiar nada: capturas «antes» con `docs/evidence/022/capture.mjs ... before`.

## Escenarios

| Id | Escenario | Orden / acción | Esperado |
|---|---|---|---|
| V1 | Periodo nuevo y apertura (M2) | `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/unit/test_delivery_page.py -v` | Verde; `last-30d` primero, fechas `[hoy−30, hoy)`, `default_filters` → `last-30d`; periodos de siempre intactos. |
| V2 | Botón del lateral (M1) | `node docs/evidence/022/capture.mjs http://localhost:8501 docs/evidence/022/sidebar sidebar` | En 1920×950 no hay botón de plegar; en 390×844 el botón no se superpone a texto en ninguna fase, abre el lateral y funciona tras recargar plegado; plegado a 390 px y ensanchado a 1920×950, el botón de abrir sigue visible y funciona. `sidebar.json` + capturas. |
| V3 | Minigráficas (M3, M8) | capturas de las tres páginas en 1920×950 | La línea no cruza el texto; KPI con < 5 puntos sin minigráfica y fila alineada. |
| V4 | Mapa (M4) | «Fenómeno» con un periodo con eventos al sur de −60°; zoom, arrastre, restablecer | Proporción 1:1, todos los puntos visibles, vuelta a la vista inicial, leyenda de tamaño y naranja. |
| V5 | Arranque en frío (M5) | reiniciar el panel con la caché vacía; captura a los 2 s y al cargar | Mensaje de carga en español; nunca error ni traza. |
| V6 | Rótulos (M6) | «Tubería» y «Calidad del dato» | Textos del contrato panel-ui; frase de diferencia con «Fenómeno». |
| V7 | Barras (M7) | capturas de «Fenómeno» en los siete tamaños | Sin cifras superpuestas; letra de 14 px. |
| V8 | Consultas (M9, M15) | captura de «Tubería» | Eje sin solaparse, leyenda Correctas → Fallidas, espacio antes del bloque siguiente. |
| V9 | Medidas (M10) | `node docs/evidence/022/capture.mjs http://localhost:8501 docs/evidence/022/screens` | `measures.json` con 21 filas; 0 desplazamiento horizontal y 0 excepciones; tabla de en qué ventanas cabe «Fenómeno». |
| V10 | Móvil (M11) | captura 390×844 de las tres páginas | Declaración completa y objetivo plegados; visible la línea corta con periodo, filtros y aviso de periodo incompleto; primer KPI en la primera pantalla. |
| V11 | Filtros (M12) | elegir magnitud y país en «Fenómeno», ir a «Calidad del dato» y volver | Una sola nota en el lateral; valores conservados al volver. |
| V12 | Diaria e histograma (M13, M14) | capturas antes y después | «0» y la primera fecha separados; sin «0» sobre barras vacías; la línea gris no tapa las barras. |
| V13 | Noviembre de 2026 (FR-032/033) | recuento local por día con la instantánea; `docs/evidence/022/november-coverage.md` | Lista de días de noviembre sin eventos del catálogo en local; órdenes exactas para la autora con el resultado esperado. |
| V14 | Suites (FR-036) | `bash tests/dashboard/run_app_tests.sh` y la V1, **una sola vez** al final | Todo verde, pruebas nuevas incluidas; salidas en `docs/evidence/022/`. |

## Comprobación en el sitio en vivo (la autora, tras el merge)

1. Abrir el enlace del panel unos minutos antes; si sale la pantalla de «app dormida», despertarla y esperar.
2. Escritorio: el lateral no se puede plegar; el periodo inicial es «Últimos 30 días (hasta el …)».
3. Mapa: proporción correcta, zoom, arrastre y restablecer.
4. Móvil: botón de filtros visible sin tapar el título; declaración plegada; primer KPI arriba.
5. Volver a ejecutar `notebooks/dashboard.ipynb` contra la base en uso para que su salida versionada abra en el periodo
   nuevo (enmienda 2.5.0, `deploy/publish_delivery.py`).
