# P4 y P5 · «Fenómeno»: KPI con contexto y visualizaciones (T013)

**Montaje**: panel en local con la instantánea `20261212-0020` (referencia 2026-12-11 23:20 UTC), periodo por defecto
(noviembre de 2026), magnitud 4,0–9,0, todo el mundo. Captura: [fenomeno-1920x950.png](screens/fenomeno-1920x950.png).

## P4 · KPI (FR-010, FR-011)

| KPI | Valor | Contexto mostrado (mismo periodo de 2025, mismos filtros) | Minigráfica |
|---|---|---|---|
| Terremotos | 1.118 | ▼ −15,4 % · 1.321 en noviembre de 2025 | diaria, con 2025 en gris |
| Fuertes (M ≥ 6), cifra en naranja | 14 | ▲ +5 · 9 en noviembre de 2025 | acumulada del mes, con 2025 en gris |
| Magnitud máxima | 7,4 | ▲ +0,6 · 6,8 en noviembre de 2025 | máximo por día |
| En el mar (sin país) | 74,6 % | ▼ −4,4 pp · 79,0 % en noviembre de 2025 | diaria |

Las variaciones son relativas para terremotos, absolutas para M ≥ 6 y magnitud máxima y en puntos porcentuales para el mar,
como en el cuaderno. Las cifras salen de `aggregate()`, igual que el JS del cuaderno (P3). **ND**: con referencia 0 la
variación sale «ND», nunca infinito ni 0 %. `tests/dashboard/test_app.py` lo comprueba en 3 combinaciones sin eventos y
compara los 4 KPI con un recuento independiente sobre `event_current.csv` en el periodo por defecto y en 4 combinaciones (P1).

Declaración bajo el título: «1–30 nov 2026 (UTC) · 1.118 eventos · comparados con 1–30 nov 2025 · todo el mundo · magnitud
≥ 4,0 · sin profundidad: 0. El periodo reciente puede estar incompleto; no es una predicción ni una evaluación de riesgo.»
Objetivo y audiencia en la línea siguiente (FR-005).

## P5 · Visualizaciones (FR-013 a FR-016)

| # | Visualización | Tipo | Comprobación |
|---|---|---|---|
| 1 | Dónde: un punto por terremoto | puntos (`Scattergl`) sobre el contorno de `world_outline.json`, sin teselas | tooltip: lugar, fecha y hora UTC, magnitud, profundidad (ND si falta); M ≥ 6 en naranja; nota «En el mar (sin país): 834 eventos, 74,6 % del total» |
| 2 | Cuándo: terremotos por día | línea, 2026 frente a 2025 alineados por día | etiqueta directa del máximo («30 nov: 113»); los días sin eventos cuentan 0 |
| 3 | Países con más terremotos | barras horizontales ordenadas por valor, 2025 al lado | los 8 primeros; «Además, 834 en el mar (noviembre de 2025: 1.044)» aparte |
| 4 | Magnitud (histograma) | barras en tramos de 0,5 con escalera gris de 2025 | etiquetas directas; desde cero |
| 5 | Profundidad | barras por banda (< 70, 70–300, > 300 km) con 2025 | etiquetas directas; desde cero |

Cinco visualizaciones más las cuatro minigráficas. `grep` sobre `streamlit_app/`: 0 `Pie`, 0 trazas 3D; las barras parten de
cero (plotly incluye el cero en las trazas de barras; las de Calidad y Tubería fijan además `rangemode="tozero"`).

**Resultado**: superado.
