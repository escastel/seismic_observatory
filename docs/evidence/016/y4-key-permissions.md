# Permisos de la clave privada en un montaje de Windows (research R5)

Comprobación del punto más frágil del contenedor del túnel en el equipo de la autora: los bind
mounts de Docker Desktop en Windows llegan al contenedor con permisos abiertos y un propietario
que no es el usuario del contenedor, y OpenSSH **rechaza por diseño** una clave privada accesible
a otros usuarios. Por eso el entrypoint la copia a `~/.ssh` con `chmod 600` antes de usarla.

- Observado (UTC): 2026-11-28, ~23:23Z
- Rama: `016-remote-db-notebook` (sin commit)
- Equipo: Windows 11, Git Bash (MINGW64), Docker Desktop 29.1.3
- Imagen: `seismic_observatory-db-tunnel`, construida de `db-tunnel/Dockerfile`

## Esperado

1. El montaje de solo lectura llega con permisos abiertos (el problema).
2. Tras la copia del entrypoint, la clave queda en modo 600 y propiedad del usuario del contenedor.
3. `ssh` **supera** el control de permisos y solo falla por lo que debe fallar en esta prueba: la
   resolución del nombre, porque se usa un host inexistente a propósito.

## Observado

Orden: `docker run --rm --entrypoint sh` sobre la imagen del túnel, montando la clave real de
`secrets/db_tunnel_key` en solo lectura y un `known_hosts` de prueba, con
`DB_TUNNEL_HOST=example.invalid`.

```text
-- permisos del montaje (problema de Windows) --
-rwxrwxrwx 1 root root 411 Nov 28 12:45 /run/secrets/db_tunnel_key
-- tras la copia del entrypoint --
-rw------- 1 tunnel tunnel 411 Nov 28 23:23 /home/tunnel/.ssh/id_tunnel
-- ssh con esa clave (esperado: fallo de DNS, no de permisos) --
ssh: Could not resolve hostname example.invalid: Temporary failure in name resolution
```

## Resultado

**SUPERADA.** El montaje llega como `-rwxrwxrwx root root`, que es exactamente la condición que
OpenSSH rechaza; tras la copia queda `-rw------- tunnel tunnel`; y `ssh` pasa el control de
permisos sin emitir `UNPROTECTED PRIVATE KEY FILE`, fallando solo por el nombre inexistente usado
en la prueba. No se usó la máquina remota real ni su dirección.

## Comprobaciones adicionales de los dos contenedores nuevos

| Esperado | Observado | Estado |
|---|---|---|
| Sin clave, sin `known_hosts` y sin `DB_TUNNEL_HOST`, el túnel falla diciendo **qué** falta, no con un error opaco | Tres líneas, una por cada cosa que falta, nombrando además la variable que la configura; código de salida 1 | superado |
| El cuaderno no queda accesible sin credencial | Con `JUPYTER_TOKEN` vacío, la imagen se niega a arrancar (`refusing to start without JUPYTER_TOKEN`), código de salida 1, en lugar de servir sin autenticación | superado |

La segunda importa porque `JUPYTER_TOKEN` tiene valor por omisión **vacío** en `compose.yaml`
(hace falta para que el modo local funcione sin las variables nuevas, FR-009), y un token vacío
habría dejado JupyterLab sin ninguna autenticación.
