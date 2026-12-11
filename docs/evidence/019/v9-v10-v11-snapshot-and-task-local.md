# V9, V10 y V11 · Instantánea v2 y tarea diaria en modo local (2026-12-11)

## V11 · `DAILY_REFRESH_DRY_PUBLISH=1 bash deploy/daily/refresh.sh`

Código de salida 0 en 16 s (objetivo < 20 min). Registro `20261211-222328.log`:

```text
2026-12-11T21:23:28Z [preflight] Inicio de la ejecución 20261211-222328
2026-12-11T21:23:29Z [preflight] Modo de base: local
2026-12-11T21:23:31Z [preflight] Comprobaciones previas correctas.
2026-12-11T21:23:31Z [catalog] Descargando el hueco del catálogo (M >= 4, terremotos) con --since-last.
2026-12-11T21:23:33Z [catalog]   time="2026-12-11T22:23:32+01:00" level=warning msg="Found orphan containers ([seismic_observatory-db-***-1]) for this project. If you removed or renamed this service in your compose file, you can run this command with the --remove-orphans flag to clean it up."
2026-12-11T21:23:33Z [catalog]   2026-12-08T00:00:00Z → 2026-12-11T00:00:00Z: declared 56, received 56, published 0 (reutilizado)
2026-12-11T21:23:33Z [catalog]   Periodo 2026-12-08T00:00:00Z → 2026-12-11T00:00:00Z · magnitud ≥ 4 · tipo earthquake
2026-12-11T21:23:33Z [catalog]   Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2026-12-11T21:23:33Z [catalog]   2026-12-08 00:00:00 → 2026-12-11 00:00:00             56         56         56         0          0  reutilizado
2026-12-11T21:23:33Z [catalog]   Repetidos entre intervalos: 0
2026-12-11T21:23:33Z [catalog]   Eventos distintos:      56
2026-12-11T21:23:33Z [catalog]   Declarados por USGS:    56   (recuento del periodo completo al terminar)
2026-12-11T21:23:33Z [catalog]   Diferencia:             0
2026-12-11T21:23:33Z [catalog] Catálogo al día.
2026-12-11T21:23:34Z [wait_consumer] Esperando a que el consumidor vacíe *** (máximo 900s).
2026-12-11T21:23:36Z [wait_consumer] Lag 0 tras 0s.
2026-12-11T21:23:36Z [generate] Generando la instantánea en data/snapshots/20261211-2223.
2026-12-11T21:23:40Z [generate]   time="2026-12-11T22:23:36+01:00" level=warning msg="Found orphan containers ([seismic_observatory-db-***-1]) for this project. If you removed or renamed this service in your compose file, you can run this command with the --remove-orphans flag to clean it up."
2026-12-11T21:23:40Z [generate]   Instantánea generada y verificada: /tmp/snapshots/20261211-2223/dashboard-snapshot.tar.gz
2026-12-11T21:23:40Z [generate]   Manifiesto público: /tmp/snapshots/20261211-2223/dashboard-snapshot.manifest.json
2026-12-11T21:23:42Z [verify]   time="2026-12-11T22:23:40+01:00" level=warning msg="Found orphan containers ([seismic_observatory-db-***-1]) for this project. If you removed or renamed this service in your compose file, you can run this command with the --remove-orphans flag to clean it up."
2026-12-11T21:23:42Z [verify]   Instantánea correcta (versión 2, hora de referencia 2026-12-11T21:23:37.837139+00:00).
2026-12-11T21:23:42Z [verify] Instantánea correcta: 20261211-2223, 1537631 bytes, sha256 0606a808fc6a57e072756fe323046b570b3b59a291a477eec035e507a800378b
2026-12-11T21:23:43Z [publish] Subiendo a snapshot-v2: copia con fecha, archivo y, al final, el manifiesto.
2026-12-11T21:23:43Z [publish] (simulación) gh release upload snapshot-v2 data/snapshots/20261211-2223/dashboard-snapshot-20261211.tar.gz --clobber
2026-12-11T21:23:43Z [publish] (simulación) gh release upload snapshot-v2 data/snapshots/20261211-2223/dashboard-snapshot.tar.gz --clobber
2026-12-11T21:23:43Z [publish] (simulación) gh release upload snapshot-v2 data/snapshots/20261211-2223/dashboard-snapshot.manifest.json --clobber
2026-12-11T21:23:43Z [publish] Publicado (dashboard-snapshot-20261211.tar.gz).
2026-12-11T21:23:43Z [prune] (simulación) se listarían los activos de snapshot-v2 y se borrarían las copias con fecha anteriores a 20261127 que no estén en deploy/daily/keep-snapshots.txt.
2026-12-11T21:23:44Z [prune] Ejecución terminada correctamente.
--- Resumen (20261211-222328) ---
preflight: ok
catalog: ok
wait_consumer: ok
generate: ok
verify: ok
publish: ok
prune: ok
snapshot: 20261211-2223, 1537631 bytes, sha256 0606a808fc6a57e072756fe323046b570b3b59a291a477eec035e507a800378b
modo de base: local
exit_code: 0
```

El nombre del grupo de Kafka aparece como `***` porque es un valor de `.env`: el filtro de secretos es deliberadamente conservador.

## V9 · Contenido de la instantánea generada (`data/snapshots/20261211-2223/`)

- `schema_version` 2; últimas columnas de `event_current.csv`: `latitude`, `longitude`, `place`.
- 36.730 eventos reales (marzo de 2024 incluido); 0 coordenadas fuera de rango; 1 sin lugar.
- Huella MD5 de `event_id|latitude|longitude|place` ordenado: instantánea `bc4ac6df084cdf7c3b433627e49c3bb9`, base local (eventos reales) `bc4ac6df084cdf7c3b433627e49c3bb9`: **idénticas**.
- Tamaño 1.537.631 bytes comprimida (tope 10 MB).
- `snapshot verify`: `Instantánea correcta (versión 2, ...)`; carga en el motor embebido con `selfcheck`: 22 de 22 consultas idénticas a `expected.json`.

## V10 · Rechazo de la versión 1

```text
python -m dashboard snapshot verify /snaps/20261202-2235/dashboard-snapshot.tar.gz /snaps/20261202-2235/dashboard-snapshot.manifest.json
Esta instantánea es de la versión 1 y este cuaderno espera la 2
(código de salida 1)
```

**Superados V9, V10 y V11.**
