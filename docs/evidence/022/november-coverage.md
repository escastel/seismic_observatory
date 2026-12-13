# V13 · Noviembre de 2026: ¿faltan días del catálogo? (T037, T038)

En noviembre de 2026 el panel publicado muestra **−15,4 %** frente a noviembre de 2025 y un **pico de 113 terremotos el día 30**. Hay que saber si esas dos cifras son del fenómeno o un hueco de carga, es decir, días del catálogo de USGS no cargados del todo entre el 15 y el 29 de noviembre.

## 1. Comprobación en local (hecha por el agente, sin la base en uso)

Instantánea local `data/snapshots/20261213-0630/` (hora de referencia 2026-12-13 05:30 UTC), motor embebido en solo lectura, `core.event_current` sin sintéticos, por día UTC del tiempo de ocurrencia:

| Día | Catálogo (`usgs_catalog`) | Feed (`usgs_feed`, todas las magnitudes) | M ≥ 4 (lo que cuenta el panel) |
|---|---:|---:|---:|
| 1–13 nov | 24 a 56 por día (media ≈ 40) | 0 | igual que catálogo |
| 14 nov | 58 | 148 | 35 |
| 15 nov | 34 | 172 | 34 |
| 16 nov | 34 | 188 | 34 |
| 17 nov | 43 | 214 | 43 |
| 18 nov | 48 | 117 | 49 |
| 19 nov | 31 | 66 | 31 |
| 20 nov | 19 | 271 | 28 |
| 21 nov | 26 | 213 | 33 |
| 22 nov | 23 | 194 | 26 |
| 23 nov | 24 | 120 | 27 |
| 24 nov | 28 | 0 | 28 |
| 25 nov | 19 | 0 | 19 |
| 26 nov | 24 | 0 | 24 |
| 27 nov | 10 | 11 | 11 |
| 28 nov | 19 | 286 | 35 |
| 29 nov | 24 | 5 | 24 |
| 30 nov | 93 | 181 | 113 |

Lectura:

- **Ningún día de noviembre se queda con 0 eventos del catálogo** en la instantánea local.
- Del 19 al 29 el catálogo baja a 10–31 eventos por día (media ≈ 22), frente a unos 40 del 1 al 18. El día 27 solo tiene 10.
- El feed no tiene datos los días 24 a 26 y solo 11 y 5 eventos los días 27 y 29: hubo huecos en la ingesta del feed esos días.
- El día 30 junta 93 eventos del catálogo y 113 de M ≥ 4, más del doble que cualquier otro día del mes.

Interpretación provisional (sin la base no se puede confirmar):

- Que la bajada coincida con los días de feed vacío o casi vacío apunta a un **hueco de carga**, no a un mes más tranquilo. Probablemente son ventanas de catálogo incompletas que la tarea diaria de relleno no ha cubierto todavía.
- El pico del 30 puede ser real, por ejemplo una secuencia de réplicas, o una ventana que sí se cargó completa en un mes con otras incompletas. La comprobación del apartado 2 lo distingue.
- La instantánea local es una copia de la base en uso del 2026-12-13. La base en uso puede tener ya más datos si la tarea diaria ha rellenado huecos después.

Orden usada (script temporal en el scratchpad, no versionado): una consulta de solo lectura sobre la instantánea en la imagen `observatory-panel-tests:clean`, con `--network none`.

## 2. Órdenes para la autora (contra la base en uso; no las lanza ningún agente)

Desde la raíz del repositorio, en Git Bash, con el stack arrancado en modo remoto, igual que en [docs/evidence/019/author-steps.md](../019/author-steps.md):

```bash
DC="docker compose -f compose.yaml -f compose.remote-db.yaml"
$DC ps     # postgres, db-tunnel y jupyter: (healthy)
```

**a) Días de noviembre que las consultas correctas del catálogo no cubren enteros:**

```bash
MSYS_NO_PATHCONV=1 $DC --profile notebook exec -T -w /opt/observatory jupyter \
  python -m dashboard quality catalog-coverage-by-day --start 2026-11-01T00:00:00Z --end 2026-12-01T00:00:00Z
```

Resultado esperado si la cobertura está completa: `(0 filas)`. Cada fila (`day_start | day_end`) es un día UTC que la unión de las ventanas de las consultas correctas a `usgs_catalog` (M ≥ 4, `earthquake`) no cubre de principio a fin. Por la tabla local, espero filas entre el **19 y el 29 de noviembre**, con más probabilidad del 24 al 27.

**b) Recuentos generales (contexto, ausentes por campo):**

```bash
MSYS_NO_PATHCONV=1 $DC --profile notebook exec -T -w /opt/observatory jupyter python -m dashboard quality completeness
```

Esperado: una fila con `current_earthquakes` y los no nulos por campo. Sirve para ver si la base en uso tiene más eventos que la instantánea local del 2026-12-13.

## 3. Qué hacer con el resultado

| Resultado de a) | Significa | Siguiente paso |
|---|---|---|
| `(0 filas)` | El catálogo de noviembre está cubierto entero. El −15,4 % y el pico del 30 son del fenómeno, o de revisiones de USGS. | Nada. El panel ya avisa de que el periodo reciente puede estar incompleto. |
| Filas entre el 15 y el 29 | Hueco de carga. El −15,4 % lo exagera la falta de datos. | Rellenar esos días: la tarea diaria lo hace sola (constitución 2.4.0). Para hacerlo ya: `$DC --profile tools run --rm catalog-loader --start 2026-11-15 --end 2026-12-01`, después volver a lanzar a) (esperado `(0 filas)`) y publicar la instantánea. |
| Fila el 30 | El pico del 30 también puede ser una ventana mal cubierta. | Igual que la fila anterior, incluyendo el 30. |

Hasta ver el resultado de a), no conviene presentar el −15,4 % de noviembre como un hecho del fenómeno.
