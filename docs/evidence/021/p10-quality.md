# P10 · «Calidad del dato»: KPI y gráficos (T015)

**Montaje**: panel en local con la instantánea `20261212-0020`, periodo noviembre de 2026. Captura:
[calidad-1920x1080.png](screens/calidad-1920x1080.png). Los recuentos están en [p11-quality-counts.md](p11-quality-counts.md).

## Esperado (FR-020, FR-020a, FR-021, FR-022)

4 KPI con referencia escrita (año anterior para el catálogo, periodo anterior para el feed y la cuarentena), variación o ND y
minigráfica; línea semanal del 10 km frente al año anterior; tipos de magnitud ordenados por valor; 10 km según la magnitud;
solo aplica el periodo; declaración con filtro, unidades, sin valor y aviso de periodo incompleto.

## Observado

Declaración: «51.917 eventos y 54.709 versiones en la instantánea · se analiza antes de limpiar: tipos, ausentes, rangos y
duplicados · filtro: periodo (noviembre de 2026) · unidades: eventos y % · sin magnitud: 0, sin profundidad: 0. El periodo
reciente puede estar incompleto».

| KPI | Valor | Referencia mostrada |
|---|---|---|
| Profundidad = 10 km (M ≥ 4) | 44,8 % | ▲ 5,4 pp · 39,4 % en el año anterior |
| Eventos revisados (feed) | 14,5 % | ND · sin datos en el periodo anterior (el feed empieza el 14-15 nov 2026) |
| Profundidad negativa (feed) | 26 | ND · sin datos en el periodo anterior |
| En cuarentena | 2 | ND · sin datos en el periodo anterior |

| Visualización | Contenido |
|---|---|
| Profundidad de 10 km por semana (M ≥ 4) | línea 2026 frente a 2025, etiqueta de la última semana (37,4 %) |
| Tipos de magnitud (M ≥ 4, %) | barras agrupadas noviembre 2026 / noviembre 2025, ordenadas por valor (mb 83,4 / 88,2 · mww 9,8 / 9,3 · ml 4,0 / 0,5 …) |
| 10 km según la magnitud (toda la instantánea) | M < 2,5: 0,1 % · 2,5 ≤ M < 4: 4,0 % · M ≥ 4: 42,4 % |
| Perfil de calidad antes de limpiar (tabla) | ver P11 |

En el lateral, magnitud y país están deshabilitados con «No aplica en esta página» (P7). Barras y ejes desde cero.

**Resultado**: superado.
