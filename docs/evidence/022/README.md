# Evidencia de la spec 022 · Pulido del panel de Streamlit

Todo se ha comprobado en local, el 2026-12-13 y el 2026-12-14, con Windows 11, Docker Desktop y Git Bash. El panel se sirvió desde contenedores de un solo uso de la imagen `observatory-panel-tests:clean` (Streamlit 1.68.0), con la instantánea `data/snapshots/20261213-0630/` montada por `file://`. El «antes» es `main` (una copia de trabajo aparte en el puerto 8502) y el «después» es la rama `022-panel-polish` (puerto 8501). Las capturas se hicieron con el Chrome del equipo y `playwright-core`. Nada se ha ejecutado contra la base en uso.

## Mejoras M1–M15

| Mejora | Estado | Evidencia |
|---|---|---|
| M1 · Botón de filtros flotando | Hecho | [sidebar/sidebar.json](sidebar/sidebar.json): 0 textos bajo el botón en las 11 fases (antes, el título quedaba tapado en 9 de 11: [sidebar-before/sidebar.json](sidebar-before/sidebar.json)). En 1920×950 no se ofrece plegar el lateral; en 390×844 el botón abre el lateral, sigue funcionando tras recargar plegado y tras ensanchar a 1920×950. En móvil la cabecera es una franja blanca opaca. Capturas `sidebar*/` |
| M2 · Periodo por defecto reciente | Hecho | El panel y el cuaderno abren en «Últimos 30 días»: 13 nov – 12 dic 2026 frente a 13 nov – 12 dic 2025 ([screens/fenomeno-after-1920x950.png](screens/fenomeno-after-1920x950.png)). Pruebas en `tests/unit/test_delivery_page.py` (fechas, medianoche, 29 de febrero, periodos de siempre intactos) y en `tests/dashboard/` (paridad Python–JS con `last-30d`, ND con referencia 0) |
| M3 · Minigráfica sobre el texto | Hecho | Minigráfica de 46 px con margen y etiqueta en su propia línea: `screens/*-after-1920x950.png` de las tres páginas, frente a `screens-before/` |
| M4 · Mapa deformado y sin zoom | Hecho | Proporción 1:1 en grados con el contorno local, sin CDN. Los 967 puntos están en la vista inicial, incluido el de −64,8° que antes se cortaba. Zoom con la rueda, arrastre y «Reset axes» comprobados en [map-zoom.json](map-zoom.json) ([map-zoom.mjs](map-zoom.mjs), [map-zoomed.png](map-zoomed.png)). Leyenda de tamaño y «naranja = M ≥ 6» |
| M5 · Pantalla de despertar | Hecho | [cold-start/cold-start.json](cold-start/cold-start.json): a los 2 s aparece «Preparando el panel: descargando y comprobando la instantánea…», a los 17 s las cifras, 0 excepciones. Recomendación de abrir el enlace antes en `README.md` y en la nota para la entrega de `notebooks/README.md` |
| M6 · Cifras que parecen contradecirse | Hecho | Tubería: «N eventos cargados en la base en <periodo>, incluida la carga histórica» y una frase sobre la diferencia con «Fenómeno». Calidad: «Profundidad negativa (feed, periodo)» frente a «(toda la instantánea)» en la tabla. Pruebas en `test_app.py` |
| M7 · Barras de países que se pisan | Hecho | Una cifra por país, «N (referencia)», de 14 px, fuera de la barra; pie «Entre paréntesis: mismas fechas de 2025». Profundidad con sus dos cifras. [screens/fenomeno-after-1920x950.png](screens/fenomeno-after-1920x950.png) |
| M8 · Minigráficas con pocos puntos | Hecho | Sin minigráfica por debajo de 5 puntos con valor; en su lugar, un hueco de la misma altura. Las series con huecos dibujan los puntos sueltos. Pruebas de 4 y 5 puntos en `test_app.py`. Ejemplo: «Duración media» en [screens/tuberia-after-1920x950.png](screens/tuberia-after-1920x950.png) |
| M9 · Gráfica de consultas | Hecho | Sin título de eje; leyenda Correctas → Fallidas; espacio antes del bloque siguiente ([screens/tuberia-after-1920x1080.png](screens/tuberia-after-1920x1080.png)) |
| M10 · Alturas en portátiles | Parcial | [measures.md](measures.md): «Fenómeno» cabe en 1920×1080 y 1920×950. En 1536×730 y 1366×768 sobran unos 330 px y no cabe sin aplastar el mapa ni bajar la letra. El README dice en qué ventanas cabe; no se afirma «una sola pantalla» |
| M11 · Cabecera larga en móvil | Hecho | Título en dos líneas, línea corta visible (periodo, filtros, aviso de periodo incompleto) y declaración plegada en «Qué muestra y cómo se calcula». El primer KPI sale en la primera pantalla: `screens/*-after-390x844.png` |
| M12 · Filtros desactivados | Hecho | Una sola nota: «Magnitud y país solo se aplican en «Fenómeno»; se conservan al volver.». Los valores se conservan (prueba en `test_app.py`). [screens/calidad-after-1920x950.png](screens/calidad-after-1920x950.png) |
| M13 · «0» y «1 nov» se tocan | Hecho | La gráfica diaria ya no tiene marca 0 (marcas redondas desde el primer escalón) |
| M14 · Histograma | Hecho | Sin «0» sobre las barras vacías; la línea gris se dibuja debajo de las barras |
| M15 · Párrafo pegado en Tubería | Hecho | Un solo párrafo con 1 rem de espacio antes de la gráfica |

## Escenarios del quickstart V1–V14

| Id | Esperado | Observado | Evidencia |
|---|---|---|---|
| V1 | `last-30d` primero y de apertura; periodos de siempre intactos | Sí | [v14-unit.txt](v14-unit.txt) |
| V2 | Botón sin tapar texto; plegar, recargar y ensanchar | Sí, 0 solapes | [sidebar/sidebar.json](sidebar/sidebar.json) |
| V3 | Minigráficas sin cruzar el texto; < 5 puntos sin figura | Sí | `screens/`, `test_app.py` |
| V4 | Mapa 1:1, todos los puntos, zoom, arrastre y restablecer | Sí | [map-zoom.json](map-zoom.json) |
| V5 | Mensaje de carga, sin errores | Sí, 17 s | [cold-start/](cold-start/) |
| V6 | Rótulos aclarados | Sí | `screens/tuberia-*`, `screens/calidad-*` |
| V7 | Barras sin cifras superpuestas | Sí | `screens/fenomeno-after-*` |
| V8 | Consultas: eje, leyenda y espacio | Sí | `screens/tuberia-after-*` |
| V9 | 21 medidas, 0 desplazamiento horizontal, 0 excepciones | Sí; «Fenómeno» no cabe en portátiles | [measures.md](measures.md) |
| V10 | Móvil: primer KPI en la primera pantalla | Sí | `screens/*-after-390x844.png` |
| V11 | Nota única y valores conservados | Sí | `test_app.py` |
| V12 | Diaria e histograma limpios | Sí | `screens/fenomeno-after-1920x950.png` |
| V13 | Días de noviembre sin catálogo (local) y órdenes para la autora | Ningún día con 0; caída del 19 al 29 y feed vacío del 24 al 26 | [november-coverage.md](november-coverage.md) |
| V14 | Suites en verde, una sola vez | Panel: 71/71. `tests/unit`: 495 en verde y 2 omitidas por falta de SQLAlchemy en la imagen | [v14-panel.txt](v14-panel.txt), [v14-unit.txt](v14-unit.txt) |

## Cambio intencionado del cuaderno

`dashboard/delivery.py` añade el periodo `last-30d` (primero de la lista, con `kind` y `ref_label`) y lo hace el periodo de apertura, así que el cuaderno de entrega también abre en «Últimos 30 días». `delivery.js` usa `ref_label` para el rótulo de la referencia y mantiene el respaldo para los HTML ya exportados. La salida versionada de `notebooks/dashboard.ipynb` y `notebook-html/` sigue siendo la de antes hasta que la autora vuelva a ejecutar el cuaderno contra la base en uso.

## Pendiente de la autora

1. Lanzar las órdenes de [november-coverage.md](november-coverage.md) contra la base en uso y, si salen días sin cubrir, rellenarlos.
2. Tras el merge y el redespliegue en Streamlit Community Cloud, comprobar en vivo:
   - En escritorio, el lateral no se puede plegar y el periodo inicial es «Últimos 30 días (hasta el …)».
   - El mapa mantiene la proporción y hacen efecto el zoom, el arrastre y «Reset axes».
   - En el móvil, el botón de filtros se ve sin tapar el título, la declaración sale plegada y el primer KPI arriba.
   - Al abrir en frío sale el mensaje de carga.
3. Volver a ejecutar `notebooks/dashboard.ipynb` contra la base en uso (`deploy/publish_delivery.py`) para que su salida versionada abra en el periodo nuevo.
