- Observado (UTC): 2026-12-02T22:44:34Z
- Rama y commit: 018-colab-streamlit-dashboard @ 30ccf8a (cambios sin commit)
- Equipo: MINGW64_NT-10.0-26300 3.5.4-cbe555e0.x86_64 · Docker 29.1.3 · navegador automatizado puppeteer-core 
sobre Chrome (guion desechable fuera del repositorio)

# S12 (parte automática) y S13 · Clic, control temporal y tiempos en local (T023 a T025)

Panel local con la instantánea real; cada interacción la ejecuta el navegador automatizado y se mide desde la acción hasta que desaparece el indicador «running» de Streamlit. **El clic no se puede simular con `AppTest`**: aquí se ejercita en un navegador real (evento `plotly_selected`/`plotly_click` y estado de la página); **la comprobación definitiva en el alojamiento es la de la usuaria (T032)**.

| Interacción | Tiempo | Criterio |
|-------------|-------:|----------|
| Arranque en frío del panel (carga y primera pantalla, motor ya sin arrancar / recién arrancado) | **3,1 s / 7,6 s** | < 20 s (SC-008). *No incluye la descarga desde GitHub (aquí `file://`)* |
| Cambio de ventana (24 h, 7 d, 30 d) | 0,71 a 0,87 s | < 3 s (SC-012) |
| Magnitud mínima | 0,72 a 0,80 s | < 3 s |
| Control temporal (una posición) | 0,74 a 0,77 s | < 3 s; < 1 s por paso si se ofrece reproducción |
| Quitar filtros | 0,75 a 0,86 s | < 3 s |
| Clic en una barra de país / intervalo de magnitud / hora | 0,81 a 0,98 s | < 3 s |
| Clic repetido en la misma barra (quita el filtro) | 0,98 s | — |

**Comportamiento observado** ([clic en país](screens/panel-click-country.png), [clic en intervalo](screens/panel-click-interval.png), [clic en hora](screens/panel-click-hour.png), [control temporal](screens/panel-slider-back.png)): la barra elegida se resalta y las demás se atenúan; aparece la etiqueta del filtro («País: Sin país asignado», «Hora 03:00»); los KPI y los gráficos se recalculan y el gráfico de la propia dimensión sigue mostrando todas las barras (filtrado cruzado); un segundo clic quita el filtro; con una selección de ventana la comparación con 2025 dice «no disponible» y lo explica; las horas y días sin cobertura de la magnitud activa salen **rayados** y la nota cuenta «N de M días… sus recuentos subestiman lo ocurrido».

**Reproducción automática**: queda con `ENABLE_PLAY = False`. Cada paso del control mide 0,74 a 0,77 s en local (< 1 s), pero el alojamiento será más lento y no está medido; se decide tras T032.
