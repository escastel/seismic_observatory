- Observado (UTC): 2026-12-02T22:44:34Z
- Rama y commit: 018-colab-streamlit-dashboard @ 30ccf8a (cambios sin commit)
- Equipo: MINGW64_NT-10.0-26300 3.5.4-cbe555e0.x86_64 · Docker 29.1.3 · navegador automatizado puppeteer-core 
sobre Chrome (guion desechable fuera del repositorio)

# S10 y S11 · El panel en local con la instantánea real (T020 a T022)

Panel `streamlit run streamlit_app/app.py` en un contenedor Linux (imagen `python:3.12-slim` + `streamlit_app/requirements.txt`, usuario sin privilegios, **puerto publicado solo en 127.0.0.1**), con la instantánea real `20261202-2235` leída por `file://` y **sin ninguna variable de la base**.

| Comprobación | Esperado | Observado |
|--------------|----------|-----------|
| Pruebas de la aplicación (`bash tests/dashboard/run_app_tests.sh`, `AppTest`, sin red) | en verde | **35 pasan** |
| Tres pestañas (Fenómeno, Tubería, Fuente) con las mismas métricas que el cuaderno | sí | sí: [fenómeno](screens/panel-default.png), [tubería](screens/panel-tab2.png), [fuente](screens/panel-tab3.png) |
| Sin código, SQL, rutas ni trazas en pantalla | ninguno | **0** elementos `pre`/`code`, sin «SELECT» ni «Traceback» (comprobado sobre el texto de la página tras todas las interacciones) |
| Aviso fijo del principio VII en el fenómeno | presente | presente, con el texto del cuaderno |
| Las pestañas Tubería y Fuente declaran que no las afectan los filtros y su hora de evaluación | sí | sí («Estado de la tubería el 2026-12-02 22:35 UTC, no ahora…») |
| Filtros: ventana, magnitud mínima, país, «Quitar filtros»; declaración con periodo, filtros, unidad y sin valor | sí | sí ([7 días](screens/panel-7d.png), [30 días con M ≥ 4](screens/panel-30d-m4.png)) |

## Revisión visual (Chrome, 1300 px) y defectos encontrados y corregidos

1. **Tubería, bullet «Reintentos medios»**: el «1» de «1,00 intentos» quedaba tapado por la barra. Corregido (sin sufijo en el número, columna más ancha).
2. **Fenómeno, bullet de M ≥ 4**: el eje no mostraba números y, tras un primer arreglo, **desapareció su título**. Corregido (figura de 300 px con margen superior de 105).
3. **Fuente**: las líneas «Unidad / Sin valor / Público» salían sangradas dentro de la última viñeta. Corregido.
4. **Cobertura (fondo)**: con la ventana por omisión las 24 barras salían rayadas y el aviso decía «2 de 2 días sin cobertura», porque `phenomenon-coverage` contaba el tramo posterior a la última consulta como hueco siempre (la referencia + 24 h supera 24 h por construcción) y el día en curso salía sin cobertura aunque el feed llevase horas vivo. Corregido en el SQL (solo cuenta si la última consulta correcta tiene más de 24 h); dos pruebas nuevas; `data-model.md` §5 actualizado. Con la regla corregida la instantánea real tiene **8 días** con cobertura completa de todas las magnitudes (15, 16, 17, 20, 21, 22 y 28 de noviembre y el 2 de diciembre), en lugar de 7.
5. **Texto en inglés**: el desplegable de país mostraba «Choose an option» tras «Quitar filtros». Corregido («Todos»).
6. Pendiente de mirar con ojo humano en el alojamiento: ver T032.
