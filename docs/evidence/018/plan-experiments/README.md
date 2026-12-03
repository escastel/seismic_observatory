# Experimentos del plan de la spec 018 (2026-12-02)

Experimentos desechables que decidieron el motor SQL, la hora de referencia y la parametrización de los filtros (research R1–R5). Son de calidad de prototipo: sirven para repetir las mediciones, no se importan desde ningún sitio.

## Cómo repetirlos

1. **Datos reales de la base de la nube, solo lectura** (una transacción `REPEATABLE READ READ ONLY`): `export_snapshot.py` escribe en `/tmp/snap` del contenedor `jupyter` la hora de referencia, las 5 proyecciones y los resultados de las 19 consultas con el `now()` real (la «verdad»):
   `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T -w /tmp jupyter python -I - < export_snapshot.py` y después `docker cp seismic_observatory-jupyter-1:/tmp/snap/. <carpeta>`.
2. **Imagen Linux limpia** (como Colab y Streamlit Cloud): `docker build -t obs018-exp .` con el `Dockerfile` de esta carpeta.
3. **Cada experimento**: `docker run --rm -v <esta carpeta>:/exp:ro -v <carpeta de datos>:/snap:ro -v <repo>/db/queries:/queries:ro -w /exp obs018-exp python <script>.py`.

Los datos de `/snap` no se versionan (`data/` y la propia carpeta de datos quedan fuera de Git).

## Datos de partida

Referencia: `2026-12-02T21:11:00.37Z` (el `now()` de la transacción). Proyecciones de lo que leen las 19 consultas, solo eventos reales:

| Tabla | Filas | Columnas | CSV | CSV comprimido (gzip -9) |
|-------|------:|----------|----:|------------------------:|
| `event_current` | 35.294 | 9 | 3.445.730 B | 709.436 B |
| `event_version` | 36.100 | 1 (`event_id`) | 400.394 B | 93.889 B |
| `extraction` | 2.813 | 7 | 165.033 B | 34.051 B |
| `quarantine` | 2 | 2 | 92 B | 111 B |
| `dim_country` | 177 | 2 | 2.541 B | 1.585 B |
| **Total** | | | **≈ 4,0 MB** | **≈ 0,84 MB** |

## Resultados

| Experimento | Script | Resultado |
|-------------|--------|-----------|
| A · DuckDB 2.0.1 con el `dashboard.sql` de la 017 (`now()` sustituido por una macro) | `duck_exp.py` | **16 de 19 idénticas.** Fallan 3 por `to_char`, que DuckDB no tiene. La macro `now()` sí funciona |
| B · PostgreSQL embebido (`pgserver` 0.1.4, PostgreSQL 16.2) con el `dashboard.sql` **sin tocar**; hora de referencia con una función `now()` en un esquema delante de `pg_catalog` | `pg_exp.py` | **19 de 19 idénticas.** Como root: servidor en 3,9 s, carga 0,30 s, las 19 consultas 0,15 s, total 4,3 s |
| B′ · lo mismo como usuario sin privilegios, 32 MB de memoria compartida y 512 MiB de RAM | `pg_exp.py` | **19 de 19 idénticas**, total 5,5 s |
| D · consultas del fenómeno parametrizadas con variables de sesión `dash.*`, sin ningún parámetro | `param_exp.py` (parte 1) | **19 de 19 idénticas** a las de la 017 |
| D′ · las mismas con 13 combinaciones de filtros frente a recuentos independientes (pandas) sobre los mismos CSV | `param_exp.py` (parte 2) | **0 discrepancias** en 13 combinaciones (ventanas de 24 h, 7 y 30 días, magnitud mínima, país y «sin país», intervalo de magnitud, selección de una hora, final de ventana en otra fecha y combinaciones) |
| E · cobertura de magnitudes menores de 4 por día UTC con una regla exacta sobre `extraction` | `coverage_exp.py` | Desde el 2026-11-14, **solo 7 de los 18 días** tienen cobertura completa (15, 16, 17, 20, 21, 22 y 28 de noviembre). Los días 24, 25 y 26 (equipo apagado) tienen **0 eventos** y salen sin cobertura, igual que el 29 (5 eventos). Antes del 14 de noviembre no hay ningún evento de M < 4 |

La regla de E: un suceso a la hora `t` solo lo captura el feed (que mira 24 horas atrás) si hay una consulta correcta en `[t, t + 24 h]`. Un día D no tiene cobertura si hay un hueco `(a, b)` entre consultas correctas consecutivas de más de 24 h con `a < D + 24 h` y `b − 24 h > D` (también antes de la primera consulta y después de la última). Con eso, el 30 de noviembre y el 1 de diciembre salen **parciales** (161 y 133 eventos frente a unos 200 por día): el equipo estuvo apagado hasta las 09:10 del 1 de diciembre y esos días solo se recuperaron desde las 09:10 del 30 en adelante. **Los días 24-26 tampoco tienen eventos de M ≥ 4** (0, frente a 15-30 de un día normal): la recuperación de huecos del catálogo solo se ejecutó el 2026-11-15, así que la cobertura de M ≥ 4 tampoco es completa tras esa fecha.

Datos del entorno:

- `pgserver` 0.1.4: rueda de 11,3 MB (34 MB instalado), con wheels para Python 3.10, 3.11 y 3.12 y **ninguna para 3.13**; última publicación el **2024-06-08**.
- DuckDB: 3 MB instalado.
- Streamlit 1.68.0 (requiere Python ≥ 3.11): `st.plotly_chart` tiene `on_select` (`"ignore"`, `"rerun"` o función) y `selection_mode` (`points`, `box`, `lasso`); trae `streamlit.testing.v1.AppTest`.
- Resolución de versiones (`pip install --dry-run`): `streamlit==1.68.0`, `plotly==7.1.0`, `pandas==3.1.1`, `psycopg[binary]==3.2.3` y `pgserver==0.1.4` son compatibles entre sí (las tres últimas son las que ya fija la 017).

## Límites de lo medido

- El motor se probó en Docker (Linux), no en Colab ni en Streamlit Cloud: ahí hay que repetirlo (quickstart, S9 y S17).
- La base de la nube es PostgreSQL 16.4 y el motor embebido es 16.2: las funciones que usa el fichero son las mismas, y las 19 salidas coinciden.
- El experimento D es un prototipo de las 5 consultas del fenómeno más `phenomenon-daily`; la implementación real parametriza el fichero `db/queries/dashboard.sql`.
