- Observado (UTC): 2026-12-01T10:43:43Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q3 y Q7 (primera mitad) · Las 19 consultas en la base de la nube (T007)

- **Orden**: script desechable que parte `/queries/dashboard.sql` por `-- name:` y ejecuta cada consulta como `observatory_reader` dentro de **una** transacción `READ ONLY` (`now()` constante para todas), desde el contenedor `jupyter` en modo remoto: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T -w /tmp jupyter python -I - < run_queries.py`. No imprime credenciales.
- **Esperado**: las 19 responden sin error de permisos; las de una fila devuelven una; `phenomenon-hourly` y `pipeline-cycles-hourly` dan 24 filas; los repartos de la vista 1 suman el total y coinciden con un `count(*)` directo del mismo instante; los ciclos por hora suman los ciclos de la ventana.
- **Observado**: todas responden. Tiempos con el túnel incluido (no comparables con el banco local).

| Consulta | Filas | ms | Primera fila (recortada) |
|----------|-------|----|--------------------------|
| `phenomenon-summary` | 1 | 363 | {'period_start': '2026-11-30 10:00:00+00:00', 'period_end': '2026-12-01 10:00:00+00:00', 'events': '267', 'events_m4': '43', 'magnitude_null': '0', 'depth_null': '0', 'no_country': '94', 'no_country_pct': '35.21', 'max_magnitude': '6.8'} |
| `phenomenon-vs-2025` | 1 | 267 | {'recent_start': '2026-11-30 10:00:00+00:00', 'recent_end': '2026-12-01 10:00:00+00:00', 'recent_m4': '43', 'baseline_year': '2025', 'baseline_events': '18302', 'baseline_days': '365', 'daily_mean': '50.14', 'ratio': '0.86', 'ratio_display': '0,86'} |
| `phenomenon-hourly` | 24 | 1043 | {'window_start': '2026-11-30 10:00:00+00:00', 'window_end': '2026-11-30 11:00:00+00:00', 'events': '20'} |
| `phenomenon-by-country` | 12 | 167 | {'sort_order': '1', 'country': 'Estados Unidos', 'events': '160', 'is_no_country': 'False', 'is_other': 'False'} |
| `phenomenon-magnitude-bins` | 12 | 167 | {'bin_from': '0.0', 'bin_to': '0.5', 'bin_display': '0,0–0,5', 'events': '10'} |
| `pipeline-freshness` | 1 | 133 | {'last_ok_at': '2026-12-01 10:43:13.049520+00:00', 'age_seconds': '2', 'target_seconds': '180', 'meets': 'True', 'target_source': 'Edad máxima de la comprobación d'} |
| `pipeline-cycles` | 1 | 147 | {'window_start': '2026-11-30 11:00:00+00:00', 'window_end': '2026-12-01 10:43:15.127098+00:00', 'registered': '93', 'expected': '1423.25', 'pct': '6.53', 'interval_seconds': '60', 'target_pct': '95', 'meets': 'False', 'target_source': 'Intervalo del productor (PRODUCE'} |
| `pipeline-cycles-hourly` | 24 | 147 | {'window_start': '2026-11-30 11:00:00+00:00', 'window_end': '2026-11-30 12:00:00+00:00', 'registered': '0', 'expected': '60.00', 'is_partial': 'False'} |
| `pipeline-failures` | 1 | 234 | {'definitive_failures': '0', 'by_outcome_display': 'ninguno', 'target': '0', 'meets': 'True', 'target_source': 'Cada consulta registrada ya agot'} |
| `pipeline-ingestion-delay` | 1 | 309 | {'events': '16', 'runs': '1', 'median_minutes': '2.88', 'target_minutes': '5', 'meets': 'True', 'target_source': 'Línea base medida el 2026-12-01:'} |
| `pipeline-request-duration` | 1 | 256 | {'requests': '93', 'p50_ms': '727', 'p95_ms': '1114', 'target_ms': '30000', 'meets': 'True', 'target_source': 'Tiempo máximo de espera de la co'} |
| `pipeline-retries` | 1 | 295 | {'cycles': '93', 'mean_attempts': '1.00', 'target': '1.1', 'meets': 'True', 'target_source': 'Línea base medida: entre 1,00 y '} |
| `pipeline-new-quarantine` | 1 | 264 | {'rows': '0', 'target': '0', 'meets': 'True', 'target_source': 'Línea base: 2 filas reales en to'} |
| `source-depth-10km` | 1 | 282 | {'recent_start': '2026-11-24 00:00:00+00:00', 'recent_end': '2026-12-01 00:00:00+00:00', 'recent_events': '62', 'recent_10km': '19', 'recent_pct': '30.65', 'baseline_year': '2025', 'baseline_events': '18302', 'baseline_10km': '8258', 'baseline_pct': '45.12'} |
| `source-missing-magnitude` | 1 | 168 | {'recent_events': '509', 'recent_null': '0', 'recent_pct': '0.00', 'baseline_events': '1861', 'baseline_null': '0', 'baseline_pct': '0.00', 'diff_pp': '0.00', 'filters_display': 'Solo el feed en los dos periodos'} |
| `source-revised` | 1 | 149 | {'recent_events': '509', 'recent_revised': '29', 'recent_pct': '5.70', 'baseline_events': '1861', 'baseline_revised': '313', 'baseline_pct': '16.82', 'diff_pp': '-11.12'} |
| `source-negative-depth` | 1 | 149 | {'recent_events': '509', 'recent_flagged': '1', 'recent_pct': '0.20', 'baseline_events': '1861', 'baseline_flagged': '20', 'baseline_pct': '1.07', 'diff_pp': '-0.87'} |
| `source-mag-types` | 6 | 170 | {'mag_type': 'ml', 'recent_events': '327', 'recent_pct': '64.24', 'baseline_events': '1030', 'baseline_pct': '55.35'} |
| `source-depth-10km-by-magnitude` | 3 | 161 | {'sort_order': '1', 'band': 'M < 2,5', 'events': '1950', 'pct_10km': '0.00'} |

## Invariantes contra recuentos independientes

```text
summary events / m4 / no_country / magnitude_null: 267 43 94 0
direct  events / m4 / no_country / magnitude_null: 267 43 94 0
sum hourly: 267 rows 24
sum by-country: 267
sum bins + null: 267
vs-2025 recent_m4: 43
cycles registered vs hourly sum: 93 93 rows 24
cycles expected vs hourly sum: 1423.25 1423.25
```

Todos coinciden: **superada**.

## Valores de ese instante (contexto para las vistas)

```text
by-country rows: [(1, 'Estados Unidos', 160), (2, 'Sin país asignado', 94), (3, 'Argentina', 2), (4, 'Chile', 2), (5, 'México', 2), (6, 'Afganistán', 1), (7, 'Canadá', 1), (8, 'Guatemala', 1), (9, 'Irán', 1), (10, 'República Dominicana', 1), (11, 'Turkmenistán', 1), (12, 'Otros países', 1)]
pipeline-freshness {'age_seconds': 2, 'target_seconds': 180, 'meets': True}
pipeline-cycles {'registered': 93, 'expected': Decimal('1423.25'), 'pct': Decimal('6.53'), 'interval_seconds': 60, 'target_pct': 95, 'meets': False}
pipeline-failures {'definitive_failures': 0, 'by_outcome_display': 'ninguno', 'target': 0, 'meets': True}
pipeline-ingestion-delay {'events': 16, 'runs': 1, 'median_minutes': Decimal('2.88'), 'target_minutes': 5, 'meets': True}
pipeline-request-duration {'requests': 93, 'p50_ms': Decimal('727'), 'p95_ms': Decimal('1114'), 'target_ms': 30000, 'meets': True}
pipeline-retries {'cycles': 93, 'mean_attempts': Decimal('1.00'), 'target': Decimal('1.1'), 'meets': True}
pipeline-new-quarantine {'rows': 0, 'target': 0, 'meets': True}
source-depth-10km {'recent_events': 62, 'recent_10km': 19, 'recent_pct': Decimal('30.65'), 'baseline_year': 2025, 'baseline_events': 18302, 'baseline_10km': 8258, 'baseline_pct': Decimal('45.12'), 'diff_pp': Decimal('-14.47'), 'depth_null': 0}
source-missing-magnitude {'recent_events': 509, 'recent_null': 0, 'recent_pct': Decimal('0.00'), 'baseline_events': 1861, 'baseline_null': 0, 'baseline_pct': Decimal('0.00'), 'diff_pp': Decimal('0.00')}
source-revised {'recent_events': 509, 'recent_revised': 29, 'recent_pct': Decimal('5.70'), 'baseline_events': 1861, 'baseline_revised': 313, 'baseline_pct': Decimal('16.82'), 'diff_pp': Decimal('-11.12')}
source-negative-depth {'recent_events': 509, 'recent_flagged': 1, 'recent_pct': Decimal('0.20'), 'baseline_events': 1861, 'baseline_flagged': 20, 'baseline_pct': Decimal('1.07'), 'diff_pp': Decimal('-0.87')}
mag-types: [('ml', Decimal('64.24'), Decimal('55.35')), ('md', Decimal('25.74'), Decimal('34.82')), ('mb', Decimal('6.68'), Decimal('7.90')), ('mw', Decimal('1.57'), Decimal('0.16')), ('mww', Decimal('1.57'), Decimal('1.24')), ('otros', Decimal('0.20'), Decimal('0.54'))]
depth-by-mag: [('M < 2,5', 1950, Decimal('0.00')), ('2,5 ≤ M < 4', 283, Decimal('3.18')), ('M ≥ 4', 32765, Decimal('45.11'))]
vs-2025: {'recent_start': datetime.datetime(2026, 11, 30, 10, 0, tzinfo=zoneinfo.ZoneInfo(key='Etc/UTC')), 'recent_end': datetime.datetime(2026, 12, 1, 10, 0, tzinfo=zoneinfo.ZoneInfo(key='Etc/UTC')), 'recent_m4': 43, 'baseline_year': 2025, 'baseline_events': 18302, 'baseline_days': 365, 'daily_mean': Decimal('50.14'), 'ratio': Decimal('0.86'), 'ratio_display': '0,86'}
```

Lecturas:

- `pipeline-cycles`: 93 consultas de 1.423 esperadas (6,53 %), así que **no cumple**, y es lo correcto: el productor lleva en marcha poco más de hora y media (spec, supuesto sobre los ciclos).
- `source-depth-10km-by-magnitude` confirma research R7 con todo el histórico real: el 0 % de los eventos con M < 2,5 tiene profundidad 10 km, el 3,18 % con 2,5 ≤ M < 4 y el 45,11 % con M ≥ 4. Una línea base sin el mismo filtro de magnitud no sería equivalente.
- `pipeline-ingestion-delay`: 16 eventos en 1 ejecución continua, con una mediana de 2,88 min (objetivo < 5).
