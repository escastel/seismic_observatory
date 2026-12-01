# Guía de puesta en marcha y validación (quickstart)

**Feature**: `016-remote-db-notebook`

Primera parte: los pasos en el equipo para dejar el modo remoto funcionando. Segunda parte: los
escenarios que prueban la feature de principio a fin, con esperado y observado en
`docs/evidence/016/` (skill `verify-stack`). Una prueba no está superada hasta que hay evidencia.

Las órdenes están escritas para **Git Bash en Windows 11**. Donde un argumento es una ruta **de
dentro del contenedor** (empieza por `/`), hay que anteponer `MSYS_NO_PATHCONV=1` o Git Bash la
convierte a una ruta de Windows y la orden falla. Está marcado en cada caso.

> **Nunca** leer ni imprimir `.env`. `docker compose config` vuelca las contraseñas: no se ejecuta
> a mano, solo a través de `tests/startup/check_exposure.sh`, que filtra la salida y nunca la
> muestra en crudo (research R12).

## Parte 1 · Puesta en marcha

### Paso 0 · Requisitos

- La máquina remota ya existe (Ubuntu 24.04, 1 GiB de RAM), con PostgreSQL arrancado por
  `docker compose -f compose.yaml -f deploy/azure/compose.db.yaml up -d postgres` y su `.env`
  propio con las contraseñas.
- La configuración de sshd de la máquina cumple `contracts/remote-db-mode.md` (cuenta `tunnel` sin
  shell, `PermitOpen 127.0.0.1:5432`, sin contraseñas, cortafuegos con solo el 22 abierto). Las
  órdenes están en el paso 0 bis.
- En el equipo: Docker Desktop en marcha y Git Bash.

### Paso 0 bis · Estado exigido a la máquina remota (una sola vez)

Esto se ejecuta **en la máquina remota**, con la cuenta de administración, y lo hace la autora: el
asistente no ejecuta nada contra la máquina ni contra Azure. Queda escrito para que el
procedimiento sea reproducible en otra máquina. **En la instalación actual ya está hecho**; esta
sección documenta lo aplicado.

Huella del servidor por un canal que no es SSH, antes de la primera conexión: en el portal de
Azure, **Operaciones → Ejecutar comando → RunShellScript**, con `ssh-keygen -lf
/etc/ssh/ssh_host_ed25519_key.pub`. Esa es la huella buena, y es con la que se compara la que
muestre el cliente en la primera conexión; solo se acepta si coincide.

Cuenta del túnel, sin intérprete de órdenes ni contraseña:

```bash
sudo adduser --disabled-password --gecos "" --shell /usr/sbin/nologin tunnel
sudo install -d -m 700 -o tunnel -g tunnel /home/tunnel/.ssh
echo "<contenido de secrets/db_tunnel_key.pub>" | sudo tee /home/tunnel/.ssh/authorized_keys
sudo chown tunnel:tunnel /home/tunnel/.ssh/authorized_keys
sudo chmod 600 /home/tunnel/.ssh/authorized_keys
```

Restricción en sshd, en un fichero propio con número menor que 50 para que gane a los de
cloud-init, `/etc/ssh/sshd_config.d/10-observatorio.conf`:

```text
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers <cuenta-de-administración> tunnel
X11Forwarding no

Match User tunnel
    AllowTcpForwarding local
    PermitOpen 127.0.0.1:5432
    PermitTTY no
    AllowAgentForwarding no
```

```bash
sudo sshd -t && sudo systemctl restart ssh   # sin cerrar la sesión actual hasta probar otra
```

`AllowTcpForwarding local` ya impide los reenvíos remotos, así que `GatewayPorts` y `PermitTunnel`
son redundantes aquí; y con el intérprete de la cuenta en `/usr/sbin/nologin`, cualquier orden que
alguien intentara ejecutar con `tunnel` falla igual que con un `ForceCommand`. `AllowUsers` es más
restrictivo que lo que exige el contrato: solo esas dos cuentas pueden entrar.

Cortafuegos: lo aplica el **grupo de seguridad de red (NSG)** de Azure, limitado al puerto 22 y a
las direcciones de la autora, más `fail2ban` en la máquina para banear intentos repetidos. El
5432 nunca se abre.

Comprobar que PostgreSQL solo escucha en el bucle local de la máquina:

```bash
sudo ss -tlnp | grep 5432   # debe mostrar 127.0.0.1:5432, nunca 0.0.0.0:5432
```

> **Dos consecuencias del NSG y de fail2ban que afectan a la validación.** (1) Si la dirección de
> la autora cambia (IP doméstica dinámica), el túnel deja de conectar hasta actualizar la regla del
> NSG: es un fallo de red, no de la clave ni de la huella. (2) Los intentos de acceso fallidos a
> propósito del escenario Y8 pueden hacer que `fail2ban` banee la dirección del equipo: se limitan
> a **un intento por caso**, bien por debajo del umbral por omisión, y si ocurre se recupera desde
> **Ejecutar comando** del portal, que no necesita SSH.

### Paso 0 ter · Las identidades de las dos bases tienen que ser idénticas

**Este paso se descubrió al ejecutar y es imprescindible.** No basta con igualar las contraseñas de
los roles de aplicación: el `.env` de la máquina remota tiene que tener **exactamente los mismos
valores** que el del equipo en estas cinco variables, porque los nombres quedan grabados en el
volumen de PostgreSQL cuando se inicializa:

```text
POSTGRES_DB
POSTGRES_USER
POSTGRES_PASSWORD
DB_WRITER_PASSWORD
DB_READER_PASSWORD
```

El motivo: `POSTGRES_DB` y `POSTGRES_USER` son **la misma variable para los dos modos**, y las usan
el productor, el consumidor, la API, el cuaderno y el servicio de traslado. Si la máquina remota se
montó copiando `.env.example` y cambiando solo las contraseñas, su propietario y su base se llaman
como el ejemplo (`observatory`), que no tiene por qué ser lo que hay en el equipo. El síntoma es
`FATAL: password authentication failed` **con el túnel sano**: el servidor responde y es él quien
rechaza la identidad.

Cambiar el `.env` de la máquina remota no renombra el rol ni la base ya creados, así que hay que
**reinicializar su volumen**. Mientras solo contenga el modelo vacío y el catálogo de países no se
pierde nada, porque el traslado lo repone todo. En la máquina remota:

```bash
cd seismic_observatory
nano .env    # igualar las cinco variables a las del .env del equipo
# DESTRUCTIVO: borra el volumen de PostgreSQL de la máquina remota.
docker compose -f compose.yaml -f deploy/azure/compose.db.yaml down -v
docker compose -f compose.yaml -f deploy/azure/compose.db.yaml up -d postgres
docker compose ps                       # postgres debe salir (healthy)
sudo ss -tlnp | grep 5432               # 127.0.0.1:5432, nunca 0.0.0.0
```

> **Editar el `.env` no basta, y es el error fácil de cometer.** PostgreSQL solo usa
> `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` **al inicializar el volumen**: en un volumen
> que ya existe, cambiar esas variables no renombra la base ni el rol ni cambia la contraseña, y el
> síntoma sigue siendo el mismo `password authentication failed`. Por eso hace falta el `down -v`.

Comprobación desde el equipo, con el túnel levantado, que no imprime ninguna credencial porque es
Docker quien lee el `.env`:

```bash
docker run --rm --network seismic_observatory_observatorio --env-file .env postgres:16.4 \
  sh -c 'PGPASSWORD="$DB_READER_PASSWORD" psql -h db-tunnel -U observatory_reader \
         -d "$POSTGRES_DB" -Atc "select current_user, current_database()"'
```

Tiene que responder con el rol y la base; si dice `password authentication failed`, las identidades
siguen sin coincidir.

### Paso 1 · Clave del túnel

La clave ya existe en `secrets/db_tunnel_key`. Para generarla desde cero en otro equipo:

```bash
ssh-keygen -t ed25519 -f secrets/db_tunnel_key -N '' -C 'observatory-db-tunnel'
```

La parte pública (`secrets/db_tunnel_key.pub`) va a `~tunnel/.ssh/authorized_keys` de la máquina
remota, y nada más en ese fichero. `secrets/` está ignorado por Git: la clave privada no sale de
aquí.

### Paso 2 · Fijar la huella tras verificarla

La huella buena se obtiene **fuera de SSH**: en el portal de Azure, Operaciones → Ejecutar comando
→ RunShellScript, con `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. En la primera conexión
con `ssh`, solo se acepta si el `SHA256:...` que muestra el cliente coincide con esa salida. Hecho
eso, la entrada verificada queda en `~/.ssh/known_hosts` del equipo.

El fichero que usa el contenedor se **extrae** de ahí, sin volver a preguntar la clave a la red:

```bash
# <host> es el valor de DB_TUNNEL_HOST (no se imprime en la documentación).
ssh-keygen -F '<host>' -f ~/.ssh/known_hosts | grep -v '^#' > secrets/db_tunnel_known_hosts
ssh-keygen -lf secrets/db_tunnel_known_hosts
```

La segunda orden imprime la huella de lo extraído: tiene que ser la misma que dio el portal. **Si
no coincide, parar**, borrar el fichero y no continuar. `~/.ssh` solo se lee; nunca se modifica.

No sirve `ssh-keyscan` para esto: le pregunta la clave a quien esté al otro lado, así que por sí
solo no verifica nada. Lo que verifica es la comparación con la huella obtenida por el portal.

Si el puerto SSH no es el 22, la entrada de `known_hosts` tiene la forma `[host]:puerto` y hay que
buscarla así con `ssh-keygen -F '[<host>]:<puerto>'`.

> **Si paras y vuelves a arrancar la máquina virtual, comprueba su dirección.** Con una IP
> pública **dinámica**, Azure le asigna otra distinta en cada arranque, y entonces hay que
> actualizar **dos** cosas: `DB_TUNNEL_HOST` en `.env` y el fichero
> `secrets/db_tunnel_known_hosts`, porque sus entradas van indexadas por dirección (la clave del
> servidor es la misma, pero la línea no casa con la dirección nueva). Se rehace con
> `bash db-tunnel/extract-known-hosts.sh` después de conectar una vez por `ssh` y aceptar la clave
> comparándola con la del portal. El síntoma es `ssh: connect to host <vm> port 22: Connection
> refused` o un tiempo de espera agotado, con el túnel reiniciándose sin parar.
>
> Para evitarlo del todo, en el portal se puede reservar una **IP pública estática** para la
> máquina; también hace estables las reglas de entrada del NSG limitadas por dirección.

### Paso 3 · Variables de `.env`

Añadir al `.env` del equipo, con los valores reales (ver `.env.example` para la plantilla):

```text
DB_TUNNEL_HOST=...
DB_TUNNEL_PORT=22
DB_TUNNEL_USER=tunnel
JUPYTER_TOKEN=...
```

`DB_HOST` **no se toca**: el overlay de modo remoto lo fija a `db-tunnel`.

Para el token del cuaderno sirve `openssl rand -hex 32`.

> **Requisito fácil de olvidar**: `POSTGRES_PASSWORD`, `DB_WRITER_PASSWORD` y `DB_READER_PASSWORD`
> del `.env` del equipo tienen que ser **las mismas** que las del `.env` de la máquina remota. Los
> roles se crearon allí con esas contraseñas al inicializar su volumen, así que si difieren, en
> modo remoto el túnel se pondrá sano pero el productor, el consumidor y la API fallarán al
> autenticarse contra PostgreSQL. Es la causa más probable de un fallo en el paso 6.

### Paso 4 · Volcar los datos de la base local (modo local)

Con el stack local en marcha, o al menos `postgres`:

```bash
mkdir -p backups
docker compose up -d postgres
# Parar lo que escribe, para que los recuentos del volcado y los de la comprobación coincidan.
docker compose stop producer consumer
MSYS_NO_PATHCONV=1 docker compose --profile tools run --rm db-migrate \
  pg_dump -Fd -j 4 -f /backups/observatory
```

Si se vuelca con el productor en marcha, la base local sigue creciendo y la comparación de
recuentos del paso 6 falla por unos pocos eventos, sin que nada esté mal.

`MSYS_NO_PATHCONV=1` es necesario por `/backups/observatory`. Antes de parar, guardar los
recuentos por tabla para compararlos después (escenario Y10).

### Paso 5 · Restaurar en la máquina remota (modo remoto)

Parar el modo local y levantar **solo el túnel**:

```bash
docker compose down
docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d db-tunnel
docker compose -f compose.yaml -f compose.remote-db.yaml ps db-tunnel
```

Esperar a que `db-tunnel` esté `healthy`. Entonces restaurar:

```bash
MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile tools \
  run --rm db-migrate sh -c 'pg_restore --clean --if-exists -d "$PGDATABASE" /backups/observatory'
```

El nombre de la base va **entre comillas simples**, dentro del contenedor: `$POSTGRES_DB` está en
`.env`, no exportada en Git Bash, así que escribirla sin comillas la dejaría vacía y la orden
fallaría. `$PGDATABASE` lo pone el propio servicio `db-migrate`.

Es repetible: `--clean --if-exists` deja la base de destino en el mismo estado si se vuelve a
ejecutar. Los volcados de `backups/` no se versionan.

> **Aviso**: la máquina remota tiene 1 GiB de RAM. No lanzar allí cargas masivas, pruebas de escala
> ni `tests/db`. Las mediciones de rendimiento de la spec 008 **no se rehacen** contra ella.

### Paso 6 · Arrancar en modo remoto

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d
docker compose -f compose.yaml -f compose.remote-db.yaml ps
curl -s http://127.0.0.1:8000/api/salud
```

`postgres` no debe aparecer en la lista de servicios en marcha.

### Paso 7 · Abrir el cuaderno

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter
```

Abrir `http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>` y ejecutar
`notebooks/01-current-state.ipynb` de principio a fin. En modo local es lo mismo sin el segundo
`-f`.

### Volver al modo local

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml down
docker compose up --build -d
```

No hace falta deshacer nada: el volumen local sigue donde estaba y con lo que tenía.

## Parte 2 · Escenarios de validación

| Id | Escenario | Cómo | Esperado |
|---|---|---|---|
| Y1 | El 5432 no se publica en modo remoto | `bash tests/startup/check_exposure.sh` | ningún servicio con `published: 5432` en ninguna interfaz; `db-tunnel` sin puertos publicados; `postgres` definido pero con perfil inactivo |
| Y2 | El modo local no cambia | el mismo script, parte de modo local, comparada con `origin/main` | cero diferencias en servicios, puertos y perfiles salvo `jupyter` y `db-migrate`, los dos con perfil |
| Y3 | Arranque local sin variables nuevas y sin `secrets/` | `.env` sin `DB_TUNNEL_*` ni `JUPYTER_TOKEN`; `docker compose up --build -d` | los cinco servicios sanos; no falla por variables ausentes |
| Y4 | Arranque en modo remoto | `docker compose -f compose.yaml -f compose.remote-db.yaml up --build -d`; `ps` | `db-tunnel` sano y después productor, consumidor y API sanos; `postgres` no está en marcha |
| Y5 | La API responde igual en los dos modos | `curl /api/salud` y `/api/eventos?min_mag=5` en cada modo | mismo contrato y mismos campos; los datos son los de la base de cada modo |
| Y6 | Ingesta de extremo a extremo contra la base remota | esperar un ciclo del productor en modo remoto y consultar recuentos | filas nuevas en la base remota; recuentos idempotentes al reprocesar |
| Y7 | Caída y recuperación del túnel | parar la red de `db-tunnel` o reiniciar la máquina remota y esperar | el túnel se restablece solo en menos de 2 minutos; mientras está caído la API da su error explícito (no «0 eventos») y el consumidor no avanza el offset |
| Y8 | Huella y acceso | (a) alterar un carácter de `secrets/db_tunnel_known_hosts`; (b) intentar `ssh` con contraseña; (c) intentar reenviar otro puerto con la cuenta del túnel | (a) `db-tunnel` queda insano con mensaje de huella; (b) rechazado; (c) rechazado por `PermitOpen` |
| Y9 | Superficie de la máquina remota | barrido de puertos desde fuera y conexión al 5432 | solo el puerto SSH responde; la conexión al 5432 no se establece |
| Y10 | Traslado completo | recuentos por tabla de `core` y `replay` en la base local y en la remota | coinciden al 100 %; el panel y la API muestran lo mismo que antes |
| Y11 | El cuaderno funciona en los dos modos | ejecutarlo de principio a fin en local y en remoto | tabla del estado actual y gráfico; lo de `replay` etiquetado «REPRODUCCIÓN»; sin contraseñas ni direcciones en la salida |
| Y12 | El cuaderno solo escucha en el bucle local | `docker compose ps jupyter` y una petición desde otra dirección del equipo | publicado en `127.0.0.1:8888`; desde otra dirección no responde; sin token no abre |
| Y13 | El rol de solo lectura no escribe | `pytest tests/db/test_roles.py` (modo local, una sola vez) y la celda de comprobación del cuaderno | privilegios insuficientes en todos los intentos de escritura; las lecturas funcionan |
| Y14 | No se rompe nada | `pytest` completo en modo local, una sola vez | las pruebas existentes en verde, sin fallos nuevos |
| Y15 | Nada sensible en Git | `git status` y revisión del diff antes del commit | cero claves, contraseñas, tokens, direcciones reales o identidades; `backups/` ignorado |

### Requisitos de la validación

- Modo local y modo remoto se prueban por separado; nunca los dos a la vez.
- `tests/db` se ejecuta **solo en modo local** y **una sola vez** (comparte `observatory_test`).
- Y9 se ejecuta desde fuera de la máquina remota; no requiere entrar en ella.
- Y7 no requiere apagar la máquina remota: basta `docker network disconnect` del contenedor del
  túnel o parar el contenedor y volver a arrancarlo.
