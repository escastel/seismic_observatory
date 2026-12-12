# P1 · Pruebas (T029, T031)

## Pruebas del panel (imagen propia, sin red, con node)

```bash
bash tests/dashboard/run_app_tests.sh -q
```

```text
54 passed in 64.03s
```

| Fichero | Pruebas | Qué comprueba |
|---|---|---|
| `test_app.py` | 22 | arranque sin variables de base desde otro directorio; 3 páginas, «Fenómeno» por defecto; 4 KPI = `aggregate()` = recuento independiente sobre `event_current.csv` (por defecto y 4 combinaciones); un punto del mapa por evento; la referencia cambia con el periodo; magnitud y área en ambos periodos; 3 combinaciones sin eventos (0, ND, «Sin eventos con estos filtros»); «Quitar filtros» (también el deslizador); filtros conservados al cambiar de página; «No aplica en esta página»; Kafka y consumidor «no disponible»; aviso de > 7 días en las 3 páginas; instantánea corrupta o inaccesible con mensaje en español; ningún `event_id` |
| `test_aggregate.py` | 4 | paridad Python/JS con `node` en 9 combinaciones, sintética y real (P3); formato numérico; periodo desconocido |
| `test_panel_queries.py` | 17 | 8 consultas de `panel.sql` = recuento independiente con `csv`, sintética y real (P11) |
| `test_panel_data.py` | 11 | sumas por periodo y referencia, ND con referencia 0, duración media exacta, consultas sin duración, periodo sin registros, frescura |

`run_app_tests.sh` pasa `PANEL_REAL_SNAPSHOT` con la instantánea local más reciente (`20261212-0020`), así que las pruebas
sobre la real se ejecutan, no se saltan.

**Fallo real encontrado por las pruebas**: el deslizador de magnitud (un `select_slider` de rango sin `value=`) descartaba en
Streamlit 1.68 el rango que manda el navegador; se confirmó en Chrome (el título no cambiaba) y se corrigió en
`streamlit_app/app.py` (`value=` explícito, clave propia y callback; la clave cambia con «Quitar filtros» para que el
navegador dibuje el deslizador de nuevo). Comprobado en Chrome con [filters.mjs](filters.mjs) (P6).

## Suite general del proyecto (una sola ejecución, base local)

Contenedor `tests` de un solo uso (`compose.dev.yaml`, `run --rm --no-deps`, `-e PGHOST=postgres -e PGPORT=5432`), sin cambiar
el stack de modo; nada contra la base en uso.

| Parte | Resultado | Salida |
|---|---|---|
| `tests/unit` y `tests/dashboard` | 617 superadas, 13 saltadas, 0 fallos | [p01-unit-dashboard.txt](p01-unit-dashboard.txt) |
| `tests/db` | 542 superadas, 0 fallos (5 min 6 s) | [p01-db-suite.txt](p01-db-suite.txt) |

Saltadas, todas esperadas: `test_app.py` (va en la imagen del panel), 2 de SQLAlchemy (no está en la imagen `tests`, igual
que en la 020), la paridad con `node` y las pruebas sobre la instantánea real (no montada en la imagen `tests`; se ejecutan en
la del panel). Frente a la 020 (595 + 542) no empeora: 617 + 542.

**Resultado**: superado.
