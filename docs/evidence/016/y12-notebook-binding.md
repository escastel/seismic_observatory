# El cuaderno solo escucha en el bucle local y no abre sin token (Y12, spec 016)

- Observado (UTC): 2026-12-01, ~09:13Z
- Rama: `016-remote-db-notebook`
- Modo: remoto (`-f compose.yaml -f compose.remote-db.yaml --profile notebook`)

## Esperado

El servicio de cuadernos se publica **solo** en la interfaz de bucle local del equipo, no responde
desde ninguna otra dirección, y sin token no da acceso (FR-018, SC-007).

## Observado

| Comprobación | Resultado | Estado |
|---|---|---|
| Puerto publicado por Compose | `127.0.0.1:8888->8888/tcp` | superado |
| Qué escucha **Windows** en el 8888 | `127.0.0.1:8888`, y **nada** en `0.0.0.0` | superado |
| Control: qué escucha Windows en el 8000 (la API) y en el 5432 | `127.0.0.1:8000`; el 5432 no escucha en el equipo | superado |
| `GET /lab` sin token | `HTTP 302` (redirige al formulario de acceso) | superado |
| `GET /api/status` sin token | `HTTP 403` | superado |
| `GET /api/status` con el token de `.env` | `HTTP 200` con el cuerpo real (`{"connections": 0, "kernels": 0, …}`) | superado |
| Con `JUPYTER_TOKEN` **vacío** | El contenedor se niega a arrancar: `jupyter: refusing to start without JUPYTER_TOKEN; set it in .env`, y queda `unhealthy` en lugar de servir sin autenticación | superado |

La última fila se observó sin provocarla: el `.env` tenía la variable `JUPYTER_TOKEN=` **sin
valor**, y el servicio se negó a arrancar hasta que se le puso uno. Es el caso que hacía falta
cubrir, porque `compose.yaml` da a esa variable un valor por omisión vacío para que el modo local
funcione sin ella (FR-009), y un token vacío habría dejado JupyterLab sin ninguna autenticación.

## Un segundo error de método, del mismo tipo que el del escenario Y9

El primer intento de comprobar «no responde desde otra dirección del equipo» se hizo desde un
contenedor, conectando a la dirección de la pasarela del anfitrión (`host.docker.internal`). Dio
que el 8888 **sí** aceptaba conexión. Era un falso positivo: el **control** lo delató, porque el
8000 de la API —publicado en `127.0.0.1` desde la spec 006 y nunca considerado expuesto— «aceptaba»
igual. Lo que mide esa prueba es la red interna de Docker Desktop, no otra dirección del equipo.

La comprobación válida es preguntar al sistema operativo del equipo qué direcciones tiene a la
escucha (`Get-NetTCPConnection -State Listen`), y la respuesta es `127.0.0.1` en los dos puertos y
nada en `0.0.0.0`.

**Lección, por segunda vez en esta feature**: una prueba de exposición hecha desde dentro de Docker
no mide la exposición real del equipo. Toda afirmación de este tipo necesita un control que se sepa
negativo; aquí lo fue el puerto de la API, y en Y9 lo fueron las direcciones reservadas de la
RFC 5737.

## No comprobado

- Desde **otro dispositivo de la red local**. Lo comprobado es lo que el sistema operativo declara
  a la escucha, que es la causa de que no sea alcanzable, no la consecuencia observada desde fuera.
