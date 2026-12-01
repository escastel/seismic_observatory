# 016 · Base de datos remota y cuaderno de análisis: resumen de validación

Resultado de los escenarios Y1 a Y15 de la [guía de validación](../../../specs/016-remote-db-notebook/quickstart.md). Ejecución: 2026-11-28 y 2026-11-29 (UTC). Antes de la feature, PostgreSQL era un servicio de Compose sin puertos publicados en el equipo de la autora y no existían ni el túnel ni el cuaderno; el modo local sigue siendo el predeterminado y no cambia.

| Escenario | Esperado | Observado | Estado | Evidencia |
|---|---|---|---|---|
| Y1 · El 5432 no se publica en modo remoto | Ningún servicio con el 5432 publicado en ninguna interfaz; `db-tunnel` sin puertos; `postgres` no arranca | 9 comprobaciones superadas sobre la configuración **efectiva** de Compose; en modo remoto `postgres` ni aparece en la configuración (más fuerte que «tiene perfil») | superado | [y1-y2-exposure.md](y1-y2-exposure.md) |
| Y2 · El modo local no cambia | Cero diferencias en servicios, puertos y perfiles salvo los dos nuevos, ambos con perfil | El modo local arranca exactamente los cinco servicios obligatorios; la API sigue publicando solo `127.0.0.1:8000`; `jupyter` y `db-migrate` solo bajo su perfil | superado | [y1-y2-exposure.md](y1-y2-exposure.md) |
| Y3 · Arranque local sin las variables nuevas | No falla por variables ausentes | Con un `.env` sin ninguna `DB_TUNNEL_*` ni `JUPYTER_TOKEN`, la configuración del modo local resuelve, también con los tres perfiles activos. El modo remoto sin `DB_TUNNEL_HOST` falla con el mensaje `required variable DB_TUNNEL_HOST is missing a value: set DB_TUNNEL_HOST in .env` | superado | esta tabla |
| Y4 · Arranque en modo remoto | `db-tunnel` sano y después los demás; `postgres` local parado | Túnel `healthy` en ~10 s; los cinco servicios del modo remoto sanos en ~10 s; `postgres` local en `Exited (0)` y su volumen intacto | superado | [y4-tunnel-health.md](y4-tunnel-health.md), [y5-y7-remote-stack.md](y5-y7-remote-stack.md) |
| Y5 · La API responde igual en los dos modos | Mismo contrato y mismos campos | `status: ok`; `FeatureCollection` con `metadata` (`mode`, `count`, `total`, `truncated`, `limit`, `offset`, `period`, `null_magnitude`) y las nueve propiedades de siempre por evento; `/api/estadisticas` con sus 13 claves | superado | [y5-y7-remote-stack.md](y5-y7-remote-stack.md) |
| Y6 · Ingesta contra la base remota | Filas nuevas en la máquina remota | `core.extraction` pasó de 2.582 a 2.583 en ~20 s; el consumidor procesó los offsets 3968–3970 | superado | [y5-y7-remote-stack.md](y5-y7-remote-stack.md) |
| Y7b · Máquina remota apagada y reinicio del equipo | El stack vuelve solo; el túnel no se declara sano; la API da error explícito | Observado sin provocarlo el 2026-12-01: los seis contenedores arrancaron solos, el túnel nunca pasó a `healthy` (4 reinicios, con el motivo en el registro), la API respondió `degraded`/`unavailable` y el consumidor quedó `unhealthy` sin confirmar offsets | superado | [y5-y7-remote-stack.md](y5-y7-remote-stack.md) |
| Y7 · Caída y recuperación del túnel | Error explícito mientras está caído; recuperación sola en menos de 2 min | 503 con `{"error":"database_unavailable"}` a los 15 s, nunca «0 eventos»; túnel `unhealthy` a los 48 s; recuperación en **2 s** (red restablecida) y en **6 s** (proceso reiniciado) | superado con limitaciones | [y5-y7-remote-stack.md](y5-y7-remote-stack.md) |
| Y8 · Huella y acceso | Huella verificada fuera de banda y fijada; accesos indebidos rechazados | La huella se extrajo de la entrada que la autora ya había verificado contra «Ejecutar comando» del portal; el túnel conecta con `StrictHostKeyChecking=yes`, lo que la valida de hecho | superado con limitaciones | [y4-tunnel-health.md](y4-tunnel-health.md) |
| Y9 · Superficie de la máquina remota | El 5432 no responde desde fuera; solo el 22 | 5432, 5433 y 81 sin respuesta; 22 responde. El 80 y el 443 «aceptan» conexión también en direcciones inexistentes de la RFC 5737: **falso positivo** de la red desde la que se mide | superado con limitaciones | [y9-remote-surface.md](y9-remote-surface.md) |
| Y10 · Traslado completo | Recuentos coincidentes al 100 %; procedimiento repetible | Los **16 recuentos coinciden** tabla por tabla (35.719 eventos en `core.event_current`); repetir la restauración no duplica filas | superado | [y10-migration.md](y10-migration.md) |
| Y11 · El cuaderno en los dos modos | Tabla, gráfico, etiqueta «REPRODUCCIÓN» y escritura rechazada | Las 7 celdas sin error en local y en remoto, **sin tocar el cuaderno**; 35.719 eventos; nulos contados aparte; figura PNG; `InsufficientPrivilege`; «REPRODUCCIÓN» con 3 eventos | superado | [y11-notebook.md](y11-notebook.md) |
| Y12 · El cuaderno solo escucha en el bucle local | Publicado en `127.0.0.1:8888`; sin token no abre | Windows escucha `127.0.0.1:8888` y **nada** en `0.0.0.0`; sin token `/lab` da 302 y `/api/status` 403; con token 200; con `JUPYTER_TOKEN` vacío el contenedor se niega a arrancar | superado | [y12-notebook-binding.md](y12-notebook-binding.md) |
| Y13 · El rol de solo lectura no escribe | Privilegios insuficientes en toda escritura | `tests/db/test_roles.py` en verde y, desde el propio cuaderno y contra las dos bases, `InsufficientPrivilege` | superado | [y14-tests.md](y14-tests.md), [y11-notebook.md](y11-notebook.md) |
| Y14 · No se rompe nada | Pruebas existentes en verde | 907 pasadas y 3 fallos **anteriores** a esta feature (prueba de contrato obsoleta desde la spec 011), corregidos en esta rama: 65 en verde en `tests/contract` | superado | [y14-tests.md](y14-tests.md) |
| Y15 · Nada sensible en Git | Cero claves, contraseñas, tokens, direcciones o identidades en ficheros versionados | Ver el apartado siguiente | superado | esta tabla |
| — · Permisos de la clave en Windows | El montaje llega con permisos que OpenSSH rechaza y el entrypoint los corrige | Montaje `-rwxrwxrwx root root`; tras la copia `-rw------- tunnel tunnel`; `ssh` supera el control de permisos | superado | [y4-key-permissions.md](y4-key-permissions.md) |

## Y15 · Revisión antes de commitear

- `.env` y `secrets/` no aparecen en `git status`; `backups/` está ignorado (`git check-ignore` lo confirma: `.gitignore:87`).
- `.env.example` quedó con `DB_TUNNEL_HOST` vacío y `JUPYTER_TOKEN=CHANGE_ME_LOCALLY`; su diff no contiene ninguna dirección IP ni ninguna cadena larga de tipo token (búsqueda con expresión regular).
- El cuaderno `notebooks/01-current-state.ipynb` se guarda **sin salidas** (`outputs: []`, `execution_count: null`) y no contiene direcciones, la cuenta de administración de la máquina remota ni contraseñas de plantilla.
- La dirección de la máquina y el nombre de la cuenta de administración no aparecen en ningún fichero del repositorio: van por `DB_TUNNEL_HOST` y `DB_TUNNEL_USER` en `.env`. En las evidencias la máquina se nombra `<vm>`.
- Los ficheros nuevos tienen finales de línea LF.

## Limitaciones

- **Y7**: la caída se simuló desde el equipo (red del contenedor y reinicio del proceso), no apagando la máquina remota ni cortando Internet. Un reinicio real de la máquina virtual no se probó. El primer método de prueba fue **inválido** y queda registrado: reconectar con `docker network connect` pierde el alias de red del servicio y rompe el DNS, lo que simulaba un fallo inexistente.
- **Y8**: los casos negativos (huella alterada, acceso con contraseña, reenvío de otro puerto) **no se ejecutan, por decisión expresa de la autora** (2026-12-01): la máquina tiene `fail2ban` y provocar fallos de autenticación a propósito arriesgaba banear la dirección del equipo, que es además la única autorizada en las reglas de entrada del NSG. Queda como limitación consciente, no como olvido. La verificación de la huella es indirecta pero sólida: con `StrictHostKeyChecking=yes` contra el `known_hosts` fijado, el túnel no habría conectado con una huella que no fuera la de la máquina, y conectó.
- **Y9**: desde la red de la autora **no se puede medir** el 80 ni el 443 de ninguna máquina, porque algo los intercepta para cualquier destino. Habría que repetirlo desde otra red o leer las reglas de entrada en el portal.
- **Y12**: queda comprobado con el servidor en marcha, pero «no responde desde otra dirección» se acredita por lo que el sistema operativo declara a la escucha, no desde otro dispositivo de la red local. El primer intento, hecho desde un contenedor, fue un **falso positivo** del mismo tipo que el de Y9 y está explicado en su evidencia.
- **Rendimiento**: no se midió la latencia añadida por el túnel ni se rehicieron las mediciones de la spec 008, que se hicieron en local y no son comparables (la máquina remota tiene 1 GiB de RAM).
- **Linux**: fuera de alcance por decisión de la autora, como en las specs anteriores.

## Decisiones de alcance de la validación

- **Estado «antes» (T002)**: no se tomó una línea base por separado, y se marca **no aplicable**. La suite se ejecutó ya con los cambios aplicados y ninguno toca `api/`, `common/`, `producer/`, `consumer/` ni `db/`, así que no hay nada que comparar; fabricar una medición a posteriori sería lo contrario de lo que pide el principio IX. Los recuentos de la base local se tomaron cuando hacían falta de verdad, justo antes del volcado.
- **Casos negativos de Y8**: cerrados como limitación documentada, por la razón explicada arriba.

## No comprobado

- **SC-011** (una persona en un equipo nuevo completa la puesta en marcha solo con la guía): no hay un segundo equipo para probarlo. Lo que sí se comprobó es su parte verificable: que ningún fichero versionado dependa de rutas, direcciones o identidades de este equipo.
- El traslado en sentido contrario (de la máquina remota a la base local).
- La reconexión tras un cambio de la dirección pública del equipo.
- La lectura directa del offset confirmado en Kafka durante el corte del túnel (se usó la continuidad de los offsets procesados en el registro).
