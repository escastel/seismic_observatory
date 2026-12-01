- Observado (UTC): 2026-12-01T10:52:57Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q7 y Q8 · Vista 1 frente a recuentos independientes y comparación con 2025 (T010)

Datos de la ejecución de T007 ([q3-queries-cloud.md](q3-queries-cloud.md)): todas las consultas y los recuentos independientes en **una** transacción `READ ONLY` de la base de la nube, así que comparten el mismo `now()`. El cuaderno muestra esas mismas columnas sin calcular nada (`notebooks/02-dashboard.ipynb`, celda `view-1`; Q5 confirma 4 KPI y 3 gráficos).

## Q7 · Cifras de la vista 1

Periodo: 2026-11-30 10:00 UTC a 2026-12-01 10:00 UTC (fin excluido).

| Cifra | Consulta del cuadro de mando | `count(*)` directo | ¿Coincide? |
|-------|------------------------------|--------------------|------------|
| Eventos del periodo | 267 | 267 | sí |
| Eventos M ≥ 4 | 43 | 43 | sí |
| Sin país asignado | 94 (35,21 %) | 94 | sí |
| Sin magnitud | 0 | 0 | sí |
| Suma de las 24 ventanas horarias | 267 (24 filas) | — | = total |
| Suma por país (10 + «Otros países» + «Sin país asignado») | 267 | — | = total |
| Suma de intervalos de magnitud + sin magnitud | 267 | — | = total |

«Sin país asignado» aparece como una barra más, con su tono propio y sin marca de defecto. **Superada.**

## Q8 · Comparación con 2025

- **Esperado**: magnitud ≥ 4 en los dos periodos, 365 días en el denominador, `ratio_display` numérico o `ND`.
- **Observado**: `recent_m4 = 43`, `baseline_events = 18.302` (2025, M ≥ 4), `baseline_days = 365`, `daily_mean = 50,14`, `ratio = 0,86`, `ratio_display = '0,86'`, `filters_display = 'Magnitud ≥ 4 en los dos periodos; solo terremotos; sin sintéticos; todo el mundo'`. El caso ND (media cero) lo prueba `tests/db/test_dashboard_queries.py` con datos conocidos (Q2). **Superada.**
