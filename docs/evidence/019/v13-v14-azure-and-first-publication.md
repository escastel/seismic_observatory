# V13 y V14 · Base en uso (Azure) y primera publicación de `snapshot-v2`

Ejecutado por la autora en su equipo (2026-12-11 y 2026-12-12, hora UTC en el registro). La
comprobación posterior se hizo sobre la instantánea **pública** publicada, sin conectarse a la
base remota.

## V13 · 2024 y marcas en la base en uso

Esperado: 2024 completo con M ≥ 4; toda profundidad negativa con la marca `negative_depth`; ninguna
fila sin coordenadas.

Pasos de la autora: carga `catalog-loader --start 2024-01-01 --end 2025-01-01` en modo remoto;
espera a que el consumidor vaciara `earthquakes.catalog` (lag 0, offset 49867); `python -m
app.reflag` en simulación y con `--apply`.

Observado sobre `dashboard-snapshot-20261211.tar.gz` (copia de la base en uso, sha256
`419cb0dc…23ee`):

| Comprobación | Resultado |
|---|---|
| Eventos por año en `event_current` | 2024: 14 175 · 2025: 18 302 · 2026: 19 440 |
| Meses de 2024 con datos | 12 (mínimo 1 041 eventos, máximo 1 548) |
| Magnitud mínima en 2024 | 4,0 |
| Profundidades negativas / con marca `negative_depth` | 61 / 61 |
| Filas sin latitud o longitud | 0 |

Resultado: **superado**.

Nota: la primera ejecución real de la tarea (registro `20261211-232805`) se detuvo en
`wait_consumer` con código 30 porque el consumidor aún estaba guardando la carga de 2024 (lag 5 797,
unos 2 mensajes/s por el túnel). No generó ni publicó nada, que es el comportamiento exigido
(un paso fallido detiene los siguientes; [data-model.md](../../../specs/019-fresh-comparable-data/data-model.md), transiciones de la ejecución).

## V14 · Tarea real y `snapshot-v2`

Esperado: la tarea programada en modo remoto termina con código 0 y publica en `snapshot-v2` la
copia con fecha, el archivo y el manifiesto (en ese orden), sin secretos en el registro.

Lanzada con `Start-ScheduledTask -TaskName ObservatorioSismico-ActualizacionDiaria`. Resumen del
registro `data/logs/daily-refresh/20261212-002026.log` (carpeta ignorada):

```text
preflight: ok
catalog: ok          (2026-12-08 → 2026-12-11: declarados 56, recibidos 56, diferencia 0)
wait_consumer: ok    (lag 0 tras 0 s)
generate: ok
verify: ok           (versión 2)
publish: ok          (dashboard-snapshot-20261211.tar.gz)
prune: ok
snapshot: 20261212-0020, 2279322 bytes, sha256 419cb0dcd1b7aa6ad1fc2f3537d31ad2eebf812c954edc6468fd29d36d3e23ee
modo de base: remote
exit_code: 0
```

Release `snapshot-v2` (prerelease) tras la ejecución:

| Fichero | Bytes | Subido (UTC) |
|---|---|---|
| `dashboard-snapshot-20261211.tar.gz` | 2 279 322 | 23:20:53 |
| `dashboard-snapshot.tar.gz` | 2 279 322 | 23:20:55 |
| `dashboard-snapshot.manifest.json` | 1 417 | 23:20:56 |

Manifiesto público: `schema_version` 2, 22 consultas, `contains.synthetic=false`,
`contains.replay=false`; `event_current` con 51 917 filas y columnas `latitude`, `longitude` y
`place`. El sha256 del archivo descargado coincide con el del registro y el del manifiesto. Tamaño
2,28 MB, por debajo del límite de 10 MB.

La copia con fecha `dashboard-snapshot-20261211.tar.gz` queda en
`deploy/daily/keep-snapshots.txt` para que la poda diaria no la borre.

Resultado: **superado**.
