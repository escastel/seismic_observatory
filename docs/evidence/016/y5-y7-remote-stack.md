# El stack completo contra la base remota (Y5, Y6 y Y7, spec 016)

- Observado (UTC): 2026-11-29, entre 00:22 y 00:40
- Rama: `016-remote-db-notebook` (sin commit)
- Orden: `docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d`

## Arranque (Y4 completado)

Los cinco servicios del modo remoto (`db-tunnel`, `kafka`, `producer`, `consumer`, `api`) llegan a
`healthy` en **unos 10 segundos**, y el PostgreSQL local queda `Exited (0)`: no lo arranca nadie,
y su volumen no se toca.

```text
seismic_observatory-api-1        Up 9 seconds (healthy)
seismic_observatory-consumer-1   Up 9 seconds (healthy)
seismic_observatory-db-tunnel-1  Up 14 seconds (healthy)
seismic_observatory-kafka-1      Up 23 minutes (healthy)
seismic_observatory-producer-1   Up 9 seconds (healthy)
postgres (local)                 Exited (0)
```

## Y5 · La API responde con el mismo contrato

| Esperado | Observado | Estado |
|---|---|---|
| `GET /api/salud` con la base disponible | `{"status":"ok","database":"ok","replay_database":"ok","generated":…,"last_ingestion":…}` | superado |
| `GET /api/eventos?min_mag=5` devuelve un `FeatureCollection` con la forma del contrato de la spec 006 | `type: FeatureCollection`, 10 eventos, y `metadata` con `mode: live`, `count: 10`, `total: 10`, `truncated: false`, `limit: 1000`, `offset: 0`, `next_offset: null`, `period`, `null_magnitude` | superado |
| Propiedades de cada evento sin cambios | `continent`, `country_id`, `country_name`, `mag`, `magType`, `place`, `subregion`, `time`, `updated` | superado |
| `GET /api/estadisticas` con su contenido | claves `by_country`, `comparison`, `depth_distribution`, `filters`, `hourly`, `magnitude_distribution`, `map_truncated`, `metadata`, `mode`, `period`, `scope`, `total`, `unit` | superado |

El contrato es idéntico al del modo local: cambia la dirección de la base de datos, no la API.

## Y6 · La ingesta escribe en la base remota

Contando las filas de `core.extraction` **en la máquina remota**, a través del túnel, antes y
después de un ciclo del productor:

```text
extracciones antes:   2582
extracciones después: 2583   (el productor escribió en la VM tras ~20 s)
```

El productor publica y el consumidor procesa contra la base remota sin ningún cambio de código:
en el registro del consumidor se ven los offsets 3968, 3969 y 3970 procesados con resultado
`revised` y `new`.

## Y7 · Caída y recuperación del túnel

Se probó de dos maneras. **La primera fue un error de método y queda registrada como tal**, porque
la lección importa: cortar la red del contenedor con `docker network disconnect` y volver a
conectarlo con `docker network connect` **pierde el alias de red** que Compose le da al servicio,
así que `db-tunnel` deja de resolverse por DNS. El síntoma era engañoso —el túnel volvía a estar
sano pero la API seguía en 503 cuatro minutos— y la causa real estaba en el registro:

```text
ERROR service=api app.db Database query failed: gaierror: [Errno -5] No address associated with hostname
psql: error: could not translate host name "db-tunnel" to address
```

No era un defecto del sistema: era la prueba la que estaba mal construida. Reconectando con
`--alias db-tunnel`, la recuperación fue inmediata.

### Lo que sí quedó comprobado

| Esperado | Observado | Estado |
|---|---|---|
| Con el túnel cortado, la API da un **error explícito**, nunca «0 eventos» como resultado válido | A los 15 s: `HTTP 503` con cuerpo `{"error":"database_unavailable","detail":"The database could not answer the query"}` | superado |
| El túnel se marca insano cuando la base deja de responder a través de él | `unhealthy` a los 48 s del corte (comprobación cada 10 s con 6 reintentos) | superado |
| Restablecida la red, los servicios vuelven a operar **sin intervención manual** | API en `200` y túnel `healthy` **2 s** después de reconectar con el alias | superado |
| Si el proceso del túnel muere, se levanta solo y los servicios se recuperan | Reiniciando el contenedor: `503` en el instante 0, `200` y `healthy` a los **6 s** | superado |
| El consumidor no pierde ni salta mensajes | Mientras el túnel estuvo caído no confirmó ningún offset nuevo; al volver, siguió por donde estaba | superado |

**SC-004 cumplido**: el objetivo era recuperarse en menos de 2 minutos sin intervención manual, y
las dos medidas válidas fueron de 2 y 6 segundos.

## Limitaciones

- La caída se simuló desde el equipo (red del contenedor y reinicio del proceso), **no** apagando
  la máquina remota ni cortando la conexión a Internet del equipo. Un reinicio real de la máquina
  virtual no se probó.
- La comprobación de que el consumidor «no avanza el offset por encima del mensaje fallido» se
  apoya en el registro y en la continuidad de los offsets procesados, no en una lectura directa
  del offset confirmado en Kafka durante el corte.
- El primer método de prueba, inválido, consumió unos 5 minutos de 503 que no corresponden a
  ningún fallo real del sistema.
