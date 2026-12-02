- Observado (UTC): 2026-12-01T10:52:59Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q11 · Vista 3 con filtros equivalentes (T014)

Datos de la ejecución de T007 ([q3-queries-cloud.md](q3-queries-cloud.md)), base de la nube. Periodo reciente: 2026-11-24 00:00 UTC a 2026-12-01 00:00 UTC (fin excluido).

| Métrica | Reciente | Línea base | Diferencia | Filtro en los dos periodos |
|---------|----------|------------|------------|----------------------------|
| Profundidad = 10 km | 30,65 % (19 de 62) | 45,12 % (8.258 de 18.302, 2025) | −14,47 pp | M ≥ 4, sin sintéticos |
| Sin magnitud | 0,00 % (0 de 509) | 0,00 % (0 de 1.861) | 0,00 pp | solo el feed |
| Revisados | 5,70 % (29 de 509) | 16,82 % (313 de 1.861) | −11,12 pp | solo el feed |
| Profundidad negativa | 0,20 % (1 de 509) | 1,07 % (20 de 1.861) | −0,87 pp | solo el feed |

Profundidad = 10 km por banda de magnitud, sobre todo el histórico real (`source-depth-10km-by-magnitude`):

| Banda | Eventos | % a 10 km |
|-------|---------|-----------|
| M < 2,5 | 1.950 | 0,00 % |
| 2,5 ≤ M < 4 | 283 | 3,18 % |
| M ≥ 4 | 32.765 | 45,11 % |

- **Esperado**: M ≥ 4 en los dos periodos para la profundidad; la banda < 2,5 con una proporción de 10 km muy inferior a la de ≥ 4; ningún color de estado.
- **Observado**: se cumple todo. Q5 confirma que en la vista 3 no hay color de alerta. La tabla por bandas es la prueba con datos de research R7: sin el mismo filtro de magnitud, la «línea base» del 41-45 % frente a un feed dominado por M < 2,5 fabricaría una caída de unos 40 puntos. **Superada.**
- **Lectura prudente**: −14,47 pp sobre 62 eventos no es un cambio de USGS demostrado. La vista declara que la muestra es pequeña y que el feed solo cubre los días con el equipo encendido. La caída de los revisados (5,7 % frente a 16,8 %) es esperable, porque USGS revisa durante días y los eventos recientes aún no han tenido tiempo; la vista no lo presenta como defecto.
