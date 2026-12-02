# Contrato: la instantánea (archivo, publicación y verificación)

Qué se genera, dónde se publica y cómo lo comprueba quien lo usa. Las tablas y columnas están en el [data-model](../data-model.md); aquí, el formato y los pasos.

## Archivo

`dashboard-snapshot.tar.gz`, comprimido con gzip, con exactamente estas entradas en la raíz (ninguna otra):

| Entrada | Contenido |
|---------|-----------|
| `manifest.json` | Manifiesto sin la huella del archivo (data-model, sección 2) |
| `expected.json` | Resultados esperados de las 22 consultas (data-model, sección 3) |
| `event_current.csv`, `event_version.csv`, `extraction.csv`, `quarantine.csv`, `dim_country.csv` | Una tabla cada uno |

**CSV**: UTF-8, separador coma, **fila de cabecera** con los nombres de columna del data-model y en ese orden, comillas dobles solo cuando haga falta, `NULL` como campo vacío sin comillas, arreglos (`quality_flags`) en el formato de texto de PostgreSQL (`{}` o `{negative_depth}`), instantes como los escribe PostgreSQL (`2026-11-15 08:44:13+00`). Es el formato de `COPY ... CSV HEADER`, que el motor carga sin conversión.

## Generación

```text
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -w /opt/observatory jupyter python -m dashboard snapshot generate
```

(en modo local, sin `-f compose.remote-db.yaml`). Pasos, **todos con el rol `observatory_reader`**:

1. Abre **una** transacción `REPEATABLE READ` de solo lectura; su `now()` es la hora de referencia.
2. Copia las 5 proyecciones con `COPY (SELECT ...) TO STDOUT` (data-model, sección 1: solo eventos reales y solo las columnas listadas).
3. Evalúa las 22 consultas de `/queries/dashboard.sql` con los parámetros por omisión y guarda los resultados en `expected.json`.
4. Escribe el archivo y su manifiesto público en `/tmp/snapshots/AAAAMMDD-HHMM/` **dentro del contenedor** (que no monta `./data`; así Compose no cambia), y **comprueba el resultado** con `verify` antes de dar la generación por buena. Después se copian a `data/snapshots/` (ignorado por Git) con `docker cp seismic_observatory-jupyter-1:/tmp/snapshots/AAAAMMDD-HHMM/. data/snapshots/AAAAMMDD-HHMM/`.

No escribe nada en la base. Si una proyección devuelve una columna que no está en la lista, o aparece un evento sintético, **falla** en lugar de generar el archivo.

## Verificación (`snapshot verify <archivo> [<manifiesto>]` y paso de carga)

En este orden; el primero que falle detiene todo con su mensaje:

| # | Comprobación | Mensaje si falla |
|---|--------------|------------------|
| 1 | La huella SHA-256 del archivo coincide con la del manifiesto público (si lo hay) | `La instantánea está corrupta o incompleta (la huella no coincide)` |
| 2 | Solo están las 7 entradas esperadas y ninguna ruta sale de la raíz | `El archivo contiene entradas inesperadas` |
| 3 | `schema_version` es el que espera el código | `Esta instantánea es de la versión N y este cuaderno espera la M` |
| 4 | Las columnas de cada CSV son exactamente las del data-model, en orden | `La tabla T no tiene las columnas esperadas` |
| 5 | Ningún evento es sintético por ninguna de las dos marcas y `quarantine.is_synthetic` es siempre falso | `La instantánea contiene datos sintéticos` |
| 6 | Integridad: cada `event_version.event_id` y cada `country_id` no nulo existen | `Referencia rota en T` |
| 7 | (solo al cargar en el motor) las 22 consultas a la hora de referencia coinciden con `expected.json` | `La consulta Q no da el resultado esperado: <fila y columna>` |

`verify` hace de 1 a 6 sin motor; la carga añade la 7. **Nada se muestra si alguna falla.**

## Publicación

Es una acción **hacia el exterior** (lo publicado puede quedar cacheado aunque se borre): la hace la autora, o se hace con su confirmación expresa cada vez.

- **Dónde**: un release del repositorio público, con la etiqueta fija `snapshot-latest`.
- **Recursos**: `dashboard-snapshot.tar.gz` y `dashboard-snapshot.manifest.json` (nombre fijo), más una copia con fecha `dashboard-snapshot-AAAAMMDD.tar.gz` que se conserva para reproducir evidencias.
- **Orden**: `gh release upload snapshot-latest dashboard-snapshot.tar.gz dashboard-snapshot.manifest.json --clobber` (y la copia con fecha). La primera vez se crea el release con `gh release create snapshot-latest` marcado como **pre-release** para que no sea «el último release» del proyecto.
- **URL de descarga** (sin credenciales): `https://github.com/escastel/seismic_observatory/releases/download/snapshot-latest/<recurso>`. Está en una constante de `dashboard/snapshot.py` y se puede sustituir con la variable de entorno `DASHBOARD_SNAPSHOT_BASE_URL`, que admite también `file://`, para probar sin red.

## Refresco

1. Ejecutar la generación (arriba) en el equipo con acceso a la base.
2. `snapshot verify` sobre el archivo generado.
3. Publicar (arriba).
4. El cuaderno de Colab lo usa en su siguiente ejecución. El panel lo detecta en como máximo 15 minutos (comprueba el manifiesto) y recarga.

El refresco es **manual**: no se automatiza (spec, supuestos).

## Antigüedad

La hora de referencia y la antigüedad se muestran siempre. Con más de **7 días** se muestra un aviso destacado de que los datos no son recientes. El umbral es un supuesto ajustable, no una regla de calidad.

## Lo que la huella protege y lo que no

Protege de una descarga corrupta o a medias. **No** protege de que alguien con permiso de escritura en el release sustituya a la vez el archivo y el manifiesto: es la misma confianza que en el propio repositorio.
