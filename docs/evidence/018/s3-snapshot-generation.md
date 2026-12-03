- Observado (UTC): 2026-12-02T22:02:33Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (cambios sin commit)
- Equipo: MINGW64_NT-10.0-26300 3.5.4-cbe555e0.x86_64 · Docker 29.1.3

# S3 · Generación de la instantánea con datos reales (T012)

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T -w /opt/observatory jupyter python -m dashboard snapshot generate` (rol `observatory_reader`, una transacción `REPEATABLE READ` de solo lectura); copia con `docker cp` a `data/snapshots/20261202-2201/` (ignorada por Git).
- **Tiempos** (SC-003): generar y verificar **6,9 s**; `snapshot verify` aparte **1,3 s**.
- **Tamaño**: `dashboard-snapshot.tar.gz` **849.134 B (0,85 MB)**, por debajo de 10 MB. Manifiesto público: 1.370 B.
- **Hora de referencia**: 2026-12-02T22:01:58Z · servidor de origen PostgreSQL 16.4.
- **Filas**: event_current 35.300 · event_version 36.111 · extraction 2.864 · quarantine 2 · dim_country 177.
- **Entradas**: exactamente las 7 del contrato (`manifest.json`, `expected.json` y los 5 CSV).
- **`verify` (pasos 1 a 6)**: «Instantánea correcta (versión 1)».

## Escaneo de contenido (archivo y manifiesto, dentro del contenedor, sin imprimir valores)

| Búsqueda | Resultado |
|----------|-----------|
| `DB_READER_PASSWORD`, `JUPYTER_TOKEN`, `DB_HOST` (valores reales del entorno) | 0 coincidencias |
| Direcciones IPv4 | 0 |
| `payload`, `raw_text`, `request_url`, `request_params`, `error_detail`, `password`, `token` | ninguna |
| Nombre de la cuenta de administración | **no comprobado aquí**: no se escribe en ningún fichero; se repite con `CHECK_FORBIDDEN_WORDS` en T026 |

## Regeneración (2026-12-02 22:35)

Tras corregir `phenomenon-coverage` (el tramo posterior a la última consulta ya no cuenta siempre como hueco; ver [s10-s11](s10-s11-panel-local.md)) el `expected.json` anterior quedó obsoleto y se regeneró: `data/snapshots/20261202-2235/`, 850.023 B, hora de referencia 2026-12-02T22:35Z, `verify` correcto y **22 de 22** en el motor. Las cifras de arriba son las de la primera generación (22:01), igual de válidas para tamaño, tiempos y escaneo, que se repite en T026.
