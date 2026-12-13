# V9 · Medidas de pantalla (M10, FR-028, FR-029, SC-006, SC-007)

Panel local con la instantánea `data/snapshots/20261213-0630/`, Chrome sin cabeza con `playwright-core`, escala 1. Órdenes:

```bash
PLAYWRIGHT_CORE=<scratchpad>/pw/node_modules/playwright-core node docs/evidence/022/capture.mjs http://127.0.0.1:8502 docs/evidence/022/screens-before before   # main
PLAYWRIGHT_CORE=<scratchpad>/pw/node_modules/playwright-core node docs/evidence/022/capture.mjs http://127.0.0.1:8501 docs/evidence/022/screens after          # rama 022
```

«Cabe» significa `stMain.scrollHeight ≤ stMain.clientHeight` (Streamlit desplaza su propio contenedor). «Antes» es `main` (abre en noviembre de 2026); «después», la rama 022 (abre en «Últimos 30 días»). Medidas en bruto: [screens/measures.json](screens/measures.json) y [screens-before/measures.json](screens-before/measures.json).

| Página | Ventana | Alto antes | Alto después / visible | ¿Cabe? | Ancho contenido / ventana | Gráficos | Excepciones | Errores JS | Captura |
|---|---|---:|---:|---|---|---:|---:|---:|---|
| Fenómeno | 1920×1080 | 1080 | 1080 / 1080 | sí | 1920 / 1920 | 9 | 0 | 0 | [png](screens/fenomeno-after-1920x1080.png) |
| Fenómeno | 1920×950 | 950 | 950 / 950 | sí | 1920 / 1920 | 9 | 0 | 0 | [png](screens/fenomeno-after-1920x950.png) |
| Fenómeno | 1536×730 | 995 | 1059 / 730 | no | 1536 / 1536 | 9 | 0 | 0 | [png](screens/fenomeno-after-1536x730.png) |
| Fenómeno | 1366×768 | 1028 | 1093 / 768 | no | 1366 / 1366 | 9 | 0 | 0 | [png](screens/fenomeno-after-1366x768.png) |
| Fenómeno | 1024×768 | 1619 | 1721 / 768 | no | 1024 / 1024 | 9 | 0 | 0 | [png](screens/fenomeno-after-1024x768.png) |
| Fenómeno | 768×1024 | 1826 | 1982 / 1024 | no | 768 / 768 | 9 | 0 | 0 | [png](screens/fenomeno-after-768x1024.png) |
| Fenómeno | 390×844 | 2353 | 2385 / 844 | no | 390 / 390 | 9 | 0 | 0 | [png](screens/fenomeno-after-390x844.png) |
| Calidad del dato | 1920×1080 | 1091 | 1116 / 1080 | no | 1920 / 1920 | 7 | 0 | 0 | [png](screens/calidad-after-1920x1080.png) |
| Calidad del dato | 1920×950 | 1091 | 1116 / 950 | no | 1920 / 1920 | 7 | 0 | 0 | [png](screens/calidad-after-1920x950.png) |
| Calidad del dato | 1536×730 | 1244 | 1297 / 730 | no | 1536 / 1536 | 7 | 0 | 0 | [png](screens/calidad-after-1536x730.png) |
| Calidad del dato | 1366×768 | 1661 | 1748 / 768 | no | 1366 / 1366 | 7 | 0 | 0 | [png](screens/calidad-after-1366x768.png) |
| Calidad del dato | 1024×768 | 1973 | 2017 / 768 | no | 1024 / 1024 | 7 | 0 | 0 | [png](screens/calidad-after-1024x768.png) |
| Calidad del dato | 768×1024 | 2252 | 2407 / 1024 | no | 768 / 768 | 7 | 0 | 0 | [png](screens/calidad-after-768x1024.png) |
| Calidad del dato | 390×844 | 2727 | 2748 / 844 | no | 390 / 390 | 7 | 0 | 0 | [png](screens/calidad-after-390x844.png) |
| Tubería | 1920×1080 | 1080 | 1080 / 1080 | sí | 1920 / 1920 | 5 | 0 | 0 | [png](screens/tuberia-after-1920x1080.png) |
| Tubería | 1920×950 | 950 | 950 / 950 | sí | 1920 / 1920 | 5 | 0 | 0 | [png](screens/tuberia-after-1920x950.png) |
| Tubería | 1536×730 | 947 | 1131 / 730 | no | 1536 / 1536 | 5 | 0 | 0 | [png](screens/tuberia-after-1536x730.png) |
| Tubería | 1366×768 | 1064 | 1249 / 768 | no | 1366 / 1366 | 5 | 0 | 0 | [png](screens/tuberia-after-1366x768.png) |
| Tubería | 1024×768 | 1418 | 1640 / 768 | no | 1024 / 1024 | 5 | 0 | 0 | [png](screens/tuberia-after-1024x768.png) |
| Tubería | 768×1024 | 1646 | 2029 / 1024 | no | 768 / 768 | 5 | 0 | 0 | [png](screens/tuberia-after-768x1024.png) |
| Tubería | 390×844 | 2288 | 2453 / 844 | no | 390 / 390 | 5 | 0 | 0 | [png](screens/tuberia-after-390x844.png) |

## Conclusión

- Sin desplazamiento horizontal ni excepciones en las 21 combinaciones (SC-006): sí.
- Caben sin desplazarse: Fenómeno 1920×1080, Fenómeno 1920×950, Tubería 1920×1080, Tubería 1920×950.
- «Fenómeno» vuelve a caber en 1920×950, igual que en `main`, aunque el mapa es más alto (proporción 1:1) y las minigráficas tienen margen. En portátiles (1536×730 y 1366×768) no cabe: sobran unos 330 px, unos 60 px más que en `main`. Bajar más alturas obligaría a aplastar el mapa o a bajar la letra de 14 px, así que se documenta en el README en lugar de afirmar «una sola pantalla» (FR-029, SC-007).
- «Calidad del dato» no cabía antes y sigue sin caber (la tabla del perfil queda bajo el pliegue, como en la spec 021); crece unos 25 px por las fechas del periodo anterior en la declaración (FR-010).
- En móvil, el primer KPI aparece en la primera pantalla en las tres páginas (SC-005): ver capturas `*-after-390x844.png`.
