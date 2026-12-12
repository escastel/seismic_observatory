# P8 y P9 · Una pantalla en escritorio y lectura apilada en tableta y móvil (T018–T020)

**Montaje**: el mismo que P6 (panel en un contenedor de un solo uso con la instantánea `20261212-0020`). Capturas y medidas
con [capture.mjs](capture.mjs) (`playwright-core` + Chrome instalado):

```bash
PLAYWRIGHT_CORE=<scratchpad>/pw/node_modules/playwright-core node docs/evidence/021/capture.mjs http://localhost:8501 docs/evidence/021/screens
```

Streamlit desplaza el contenido dentro de su propio contenedor (`stMain`), no del documento: «cabe» significa
`stMain.scrollHeight ≤ stMain.clientHeight`. Además de 1920×1080 se mide **1920×950**, la ventana que deja el navegador
(pestañas, barra de direcciones y barra de tareas) en un monitor de 1920×1080: es el caso real del feedback del profesor
(«todo en una pantalla, sin scroll»). Medidas en bruto: [screens/measures.json](screens/measures.json).

## Esperado

- P8: «Fenómeno» sin desplazamiento vertical en 1920×1080 (FR-017, SC-003); «Calidad» cabe o deja solo la tabla del perfil
  bajo el pliegue (FR-035).
- P9: ninguna página con desplazamiento horizontal en 1024×768 ni 390×844; orden de lectura; filtros accesibles
  (FR-036, SC-004).

## Observado

| Página | Ventana | Alto contenido / visible | Ancho contenido / visible | Gráficos | Excepciones | Captura |
|---|---|---|---|---|---|---|
| Fenómeno | 1920×1080 | 1080 / 1080 | 1920 / 1920 | 9 | 0 | [fenomeno-1920x1080.png](screens/fenomeno-1920x1080.png) |
| Fenómeno | 1920×950 | 950 / 950 | 1920 / 1920 | 9 | 0 | [fenomeno-1920x950.png](screens/fenomeno-1920x950.png) |
| Fenómeno | 1024×768 | 1619 / 768 | 1024 / 1024 | 9 | 0 | [fenomeno-1024x768.png](screens/fenomeno-1024x768.png) |
| Fenómeno | 390×844 | 2353 / 844 | 390 / 390 | 9 | 0 | [fenomeno-390x844.png](screens/fenomeno-390x844.png) |
| Calidad | 1920×1080 | 1091 / 1080 | 1920 / 1920 | 7 | 0 | [calidad-1920x1080.png](screens/calidad-1920x1080.png) |
| Calidad | 1920×950 | 1091 / 950 | 1920 / 1920 | 7 | 0 | [calidad-1920x950.png](screens/calidad-1920x950.png) |
| Calidad | 1024×768 | 1973 / 768 | 1024 / 1024 | 7 | 0 | [calidad-1024x768.png](screens/calidad-1024x768.png) |
| Calidad | 390×844 | 2727 / 844 | 390 / 390 | 7 | 0 | [calidad-390x844.png](screens/calidad-390x844.png) |
| Tubería | 1920×1080 | 1080 / 1080 | 1920 / 1920 | 5 | 0 | [tuberia-1920x1080.png](screens/tuberia-1920x1080.png) |
| Tubería | 1920×950 | 950 / 950 | 1920 / 1920 | 5 | 0 | [tuberia-1920x950.png](screens/tuberia-1920x950.png) |
| Tubería | 1024×768 | 1418 / 768 | 1024 / 1024 | 5 | 0 | [tuberia-1024x768.png](screens/tuberia-1024x768.png) |
| Tubería | 390×844 | 2288 / 844 | 390 / 390 | 5 | 0 | [tuberia-390x844.png](screens/tuberia-390x844.png) |

(«Gráficos» cuenta las figuras de plotly, minigráficas incluidas.)

- **Escritorio**: «Fenómeno» y «Tubería» caben enteras en 1920×1080 y en 1920×950. En «Calidad» solo quedan bajo el pliegue
  las últimas filas de la tabla del perfil (longitude, country_id) y la línea de hallazgo, lo que admite FR-035.
- **Tableta** (1024×768): KPI en 2 × 2; mapa y línea diaria, y después países, magnitud y profundidad, en orden de lectura;
  sin desplazamiento horizontal.
- **Móvil** (390×844): una columna en orden de lectura, lateral plegado (botón para abrirlo); la tabla del perfil se desplaza
  dentro de su propio recuadro, sin desbordar la página.
- **Letra**: ejes, leyendas y anotaciones de 16 px, etiquetas de barras de 14 px; cifras de KPI y títulos mucho mayores.

**Historia de la corrección**: la primera medida dio desbordamiento horizontal en «Calidad» a 390 px (contenido de 473 px,
por la tabla) y desplazamiento de 106 px en «Fenómeno» a 1920×970. Se corrigieron la tabla (desplazamiento propio), las
alturas de los gráficos y los márgenes, sin bajar la letra de 14 px.

**Pendiente menor**: en «Países con más terremotos» las etiquetas de las barras del año anterior rozan las del periodo
actual cuando las barras son finas; se leen, pero no quedan holgadas.

**Resultado**: superado.

## Corrección tras el despliegue: lateral plegado sin forma de volver (2026-12-12)

**Fallo** (visto por la autora en Streamlit Community Cloud): al plegar el lateral de filtros no había botón para
desplegarlo, ni siquiera al recargar. `style.css` ocultaba la cabecera de Streamlit entera, y el botón «»» que reabre el
lateral (`stExpandSidebarButton`) vive dentro de ella, en `stToolbar`.

**Corrección**: la cabecera queda transparente y no recoge clics; solo se ocultan el menú, el botón «Deploy» y la franja
decorativa.

**Observado** (Chrome con playwright-core, panel en local): a 1920×950, 1920×1080 y 390×844, al plegar aparece el botón,
al pulsarlo el lateral vuelve, y tras recargar con el lateral plegado el botón sigue visible; 0 excepciones. «Fenómeno»
sigue cabiendo en una pantalla (950/950 y 1080/1080). Pruebas del panel: 54 superadas.

**Resultado**: superado.
