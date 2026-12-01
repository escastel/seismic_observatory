# El túnel conecta con la base de datos de la máquina bastión (Y4, spec 016)

- Observado (UTC): 2026-11-28, ~23:45Z
- Rama: `016-remote-db-notebook` (sin commit)
- Equipo: Windows 11, Git Bash, Docker Desktop 29.1.3, Compose 2.40.3
- Orden: `docker compose -f compose.yaml -f compose.remote-db.yaml up -d db-tunnel`

## Esperado

El contenedor `db-tunnel` llega a `healthy` **solo** si PostgreSQL responde a través del túnel
(`pg_isready` contra `127.0.0.1:5432` dentro del contenedor, research R4), y para eso tienen que
cumplirse a la vez cuatro cosas: la clave privada montada es aceptada por OpenSSH, la huella fijada
coincide con la de la máquina, la cuenta `tunnel` puede reenviar `127.0.0.1:5432`, y el servidor
está escuchando al otro lado.

## Observado

```text
  1: Up Less than a second (health: starting)
  2: Up 5 seconds (healthy)
SANO tras ~10s
```

## Resultado

**SUPERADA.** Diez segundos desde el arranque hasta `healthy`. Como la comprobación de salud abre
una conexión real que recorre el túnel, ese único hecho acredita de una vez:

| Lo que queda probado | Por qué |
|---|---|
| La clave con permisos corregidos funciona en el equipo real | Sin la copia con `chmod 600` del entrypoint, OpenSSH la habría rechazado y no habría sesión (ver [y4-key-permissions.md](y4-key-permissions.md)) |
| La huella extraída es la de la máquina | `StrictHostKeyChecking=yes` contra `secrets/db_tunnel_known_hosts`: si no coincidiera, la conexión se rechazaría en lugar de establecerse |
| El reenvío permitido es el correcto | La cuenta del túnel solo tiene `PermitOpen 127.0.0.1:5432`; cualquier otro destino sería rechazado |
| El reenvío llega de verdad a PostgreSQL | `pg_isready` recibe respuesta del servidor remoto; un oyente local sin salida habría dado «sano» en falso con `nc -z`, y por eso no se usa |
| `ExitOnForwardFailure=yes` no se dispara | El reenvío se estableció; de lo contrario el contenedor habría terminado en vez de aceptar conexiones hacia ninguna parte |

El `known_hosts` se construyó con `bash db-tunnel/extract-known-hosts.sh`, que copia la entrada que
el cliente de la autora ya había verificado contra la salida de «Ejecutar comando» del portal de
Azure en su primera conexión: 3 entradas (`ssh-ed25519`, `ecdsa-sha2-nistp256`, `ssh-rsa`), las tres
de esa misma conexión verificada. No se usó `ssh-keyscan`, que le preguntaría la clave a quien
estuviera al otro lado.

## Lo que este escenario NO prueba todavía

Que los servicios puedan **autenticarse** en la base remota. El túnel transporta la conexión, pero
los roles y contraseñas de la máquina remota no coinciden con los del equipo: ver
[y10-migration.md](y10-migration.md).
