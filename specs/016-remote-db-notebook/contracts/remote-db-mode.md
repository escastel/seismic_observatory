# Contrato: modo de base de datos remota

**Feature**: `016-remote-db-notebook` | **Fecha**: 2026-11-28

Define qué garantiza el modo remoto, qué órdenes lo activan y qué estado se exige a la máquina
remota. Es el documento contra el que se comprueban los escenarios Y1 a Y10 del quickstart.

## Órdenes

| Qué | Orden |
|---|---|
| Modo local (predeterminado) | `docker compose up --build -d` |
| Modo remoto | `docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d` |
| Modo remoto con cuaderno | la anterior más `--profile notebook` |
| En la máquina remota | `docker compose -f compose.yaml -f deploy/azure/compose.db.yaml up -d postgres` |
| Pruebas (solo modo local) | `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests pytest tests/db -v` |

Las dos órdenes de modo se excluyen: solo un modo está activo por arranque.

## Garantías del modo remoto

1. **Ningún servicio publica el 5432** en ninguna interfaz del equipo. Comprobable con
   `docker compose -f compose.yaml -f compose.remote-db.yaml config --format json`: ningún
   elemento de `ports` de ningún servicio tiene `published: "5432"` ni `target: 5432`.
2. **`db-tunnel` no publica ningún puerto**: su lista `ports` está vacía o no existe.
3. **`postgres` no arranca**: queda definido pero con un perfil que esa orden no activa, y ningún
   servicio lo tiene en `depends_on`. `docker compose ps` no lo lista.
4. **El volumen local no se toca**: `postgres_data` sigue existiendo con su contenido anterior.
5. **`DB_HOST` vale `db-tunnel`** en `producer`, `consumer`, `api`, `catalog-loader`, `replay`,
   `quality-reprocess`, `jupyter` y `db-migrate`, fijado por el overlay y no por `.env`.
6. **Todos esos servicios dependen de `db-tunnel` sano**, y ninguno depende ya de `postgres`.
7. **El modo local no cambia**: `docker compose config` del modo local es idéntico al de
   `origin/main` salvo los dos servicios nuevos con perfil (`jupyter`, `db-migrate`).

## Servicio `db-tunnel`

| Aspecto | Valor |
|---|---|
| Imagen | propia, construida de `db-tunnel/Dockerfile` sobre `python:3.11.10-slim-bookworm` |
| Orden | `autossh -M 0 -N` con `-L 0.0.0.0:5432:127.0.0.1:5432` |
| Opciones de SSH | `ExitOnForwardFailure=yes`, `StrictHostKeyChecking=yes`, `UserKnownHostsFile` al `known_hosts` fijado, `ServerAliveInterval=${DB_TUNNEL_ALIVE_INTERVAL}`, `ServerAliveCountMax=${DB_TUNNEL_ALIVE_COUNT}`, `BatchMode=yes`, `IdentitiesOnly=yes` |
| Puertos publicados | **ninguno** |
| Red | `observatorio` |
| Usuario | `tunnel`, uid 10001, sin privilegios |
| Montajes | `${DB_TUNNEL_KEY}` y `${DB_TUNNEL_KNOWN_HOSTS}` en `/run/secrets/`, **solo lectura** |
| Salud | `pg_isready -h 127.0.0.1 -p 5432 -d "$POSTGRES_DB"`, intervalo 10 s, 6 reintentos, `start_period` 20 s |
| Reinicio | `unless-stopped` |

### Entrypoint

En este orden:

1. Comprueba que existen `/run/secrets/db_tunnel_key` y `/run/secrets/db_tunnel_known_hosts` y que
   `DB_TUNNEL_HOST` tiene valor. Si falta algo, **falla con un mensaje que dice qué falta** (no un
   error opaco) y el contenedor no queda a medias.
2. Copia los dos ficheros a `~/.ssh/` del usuario del contenedor con `chmod 600` la clave y `644`
   el `known_hosts`. Los originales se montan en solo lectura y no se modifican.
3. Lanza `autossh` en primer plano (`exec`), para que Docker vea el proceso y lo supervise.

El fichero tiene finales de línea **LF** (lo fuerza `.gitattributes`) porque se ejecuta en un
contenedor Linux.

## Estado exigido a la máquina remota

Esto lo configura la autora en la máquina; el repositorio no lo ejecuta. Son requisitos
**verificables**, y el escenario Y8 del quickstart los comprueba desde fuera.

| Requisito | Cómo se verifica |
|---|---|
| PostgreSQL publicado solo en `127.0.0.1:5432` de la máquina | `deploy/azure/compose.db.yaml` no añade ninguna otra publicación; `ss -ltnp` en la máquina muestra `127.0.0.1:5432` |
| El 5432 no está abierto en el cortafuegos | Desde fuera, una conexión al 5432 de la máquina no se establece |
| Único puerto accesible: SSH | Un barrido desde fuera solo encuentra el de SSH. En la instalación actual el NSG de Azure lo limita **además** a las direcciones de la autora, así que desde cualquier otra dirección no responde ni el 22: es más restrictivo que lo que exige este contrato |
| SSH sin contraseñas | `PasswordAuthentication no` y `KbdInteractiveAuthentication no`; un intento con contraseña se rechaza |
| Solo las cuentas previstas pueden entrar | `AllowUsers <cuenta-de-administración> tunnel`, con el nombre real solo en la máquina |
| Cuenta `tunnel` sin shell | Intérprete `/usr/sbin/nologin`, creada con `--disabled-password`; `ssh tunnel@host` no da sesión |
| `tunnel` solo puede reenviar `127.0.0.1:5432` | Bloque `Match User tunnel` en la configuración de sshd, con `PermitOpen 127.0.0.1:5432`, `AllowTcpForwarding local`, `PermitTTY no` y `AllowAgentForwarding no`. Un intento de reenviar otro puerto se rechaza. `GatewayPorts` y `PermitTunnel` no hacen falta: `AllowTcpForwarding local` ya descarta los reenvíos remotos, y el intérprete `nologin` hace innecesario un `ForceCommand` |
| Clave pública autorizada | `~tunnel/.ssh/authorized_keys` con la pública del equipo, y nada más |
| Intentos repetidos baneados | `fail2ban` instalado, con la cárcel de SSH por omisión de Ubuntu |

La parte de esa configuración que se ejecuta en la máquina queda **documentada en el quickstart**
en forma de órdenes copiables, para que sea reproducible en otra máquina.

## Fichero de la máquina remota

`deploy/azure/compose.db.yaml` añade **solo** la publicación en el bucle local y nada más:

```yaml
services:
  postgres:
    ports:
      - "127.0.0.1:5432:5432"
```

Se usa junto al `compose.yaml` del proyecto, levantando únicamente `postgres`. No publica en
`0.0.0.0`, no añade variables y no toca ningún otro servicio.

## Traslado de datos

| Paso | Modo | Orden |
|---|---|---|
| Volcar | local | `db-migrate` ejecuta `pg_dump -Fd -f /backups/<nombre>` |
| Restaurar | remoto | `db-migrate` ejecuta `pg_restore --clean --if-exists -d "$PGDATABASE" /backups/<nombre>` |

El nombre de la base y las credenciales los da el entorno del servicio (`PGDATABASE`, `PGUSER`,
`PGPASSWORD`), no la línea de órdenes: `$POSTGRES_DB` no está exportada en el intérprete del
equipo y quedaría vacía. Por eso la orden de restauración va dentro de `sh -c '...'` con comillas
simples.
| Comprobar | ambos | recuento por tabla en origen y destino, que debe coincidir |

El servicio `db-migrate` usa la imagen `postgres:16.4` ya fijada (misma versión que el servidor),
tiene perfil `tools`, monta `./backups` y en modo remoto depende de `db-tunnel` sano. Los volcados
no se versionan.

## Qué no cambia

- El contrato de la API (`resources/observatorio-sismico/CONTRATO-API.md`) y sus tres endpoints.
- El modelo de datos, los roles y sus privilegios.
- El código del productor, el consumidor y la API.
- El túnel público de ngrok, que sigue publicando solo la API. **Kafka y PostgreSQL no salen por
  ahí en ningún caso.**
