# Research: modo de base de datos remota y cuaderno de análisis

**Feature**: `016-remote-db-notebook` | **Fecha**: 2026-11-28

Decisiones tomadas antes del diseño. Cada una registra qué se elige, por qué y qué se descarta.

## R1 · Cómo se desactiva la base de datos local en modo remoto

**Decisión**: en `compose.remote-db.yaml`, dar a `postgres` un perfil propio
(`profiles: ["local-db"]`, que nunca se activa en esa orden) y sustituir el `depends_on` de cada
servicio con la etiqueta **`!override`**, no con un merge normal:

```yaml
  producer:
    depends_on: !override
      kafka:
        condition: service_healthy
      db-tunnel:
        condition: service_healthy
```

**Razón**: `depends_on` es una secuencia con clave y Compose la **fusiona por clave**, así que un
override normal dejaría la dependencia de `postgres` en su sitio y Compose lo arrancaría de todas
formas. `!override` reemplaza el atributo completo y salta las reglas de fusión. Con la dependencia
fuera, el perfil basta para que `postgres` quede definido pero sin arrancar, y su volumen local no
se toca. Compose de la autora es la v2.40.3, muy por encima de la v2.24.4 que introdujo
`!override` y `!reset`.

**Alternativas descartadas**:

- `depends_on: !reset null` y volver a declararlo: no se puede anular y redefinir la misma clave en
  el mismo fichero.
- `deploy: {replicas: 0}` en `postgres`: funciona, pero expresa «cero copias de un servicio
  activo» en vez de «este servicio no participa en este modo», y no evita que un `depends_on`
  heredado lo levante.
- Un `compose.remote.yaml` completo e independiente: duplicaría los siete servicios y sus
  variables, y cualquier cambio futuro habría que hacerlo dos veces.
- Quitar el `depends_on` de `postgres` del `compose.yaml` base: rompería el modo local, que es el
  predeterminado y no debe cambiar.

**Pendiente de verificar con el sistema real**: `docker compose config` de las dos órdenes, que es
además la evidencia Y1 e Y2 del quickstart.

## R2 · Imagen base del contenedor del túnel

**Decisión**: `python:3.11.10-slim-bookworm`, la misma imagen base ya fijada que usan el productor,
el consumidor, la API y las pruebas, con `apt-get install --no-install-recommends autossh
openssh-client postgresql-client`.

**Razón**: es la opción con menos coste real en disco y en descargas. Esa capa base ya está en el
equipo y la comparten cinco imágenes, así que lo único que añade el túnel son sus propios paquetes
(unos 40 MB); una imagen de Alpine «más pequeña» obligaría a descargar y mantener una **segunda**
familia de imágenes base. Además mantiene una sola versión de base fijada en todo el repositorio.
Las versiones de los paquetes de sistema se dejan sin fijar, siguiendo la práctica que ya tiene
`tests/Dockerfile` con `postgresql-client`: fijar `+deb12uN` se rompe con cada actualización de
seguridad de Debian, y lo que la constitución exige fijar a versión exacta son las dependencias de
Python y Node y las etiquetas de las imágenes.

**Alternativas descartadas**:

- `alpine:3.21` con `apk add autossh=1.4g-rN`: segunda familia de imágenes base, y el sufijo `-rN`
  de Alpine cambia con cada reconstrucción del paquete, así que el pin se rompe más a menudo que
  el de Debian.
- Una imagen de terceros de autossh (por ejemplo `jnovack/autossh`): no está auditada, no la
  controla el proyecto y añade una dependencia externa para algo que son cuatro líneas de
  Dockerfile.

## R3 · autossh en lugar de ssh suelto

**Decisión**: `autossh -M 0 -N` con `-o ServerAliveInterval=... -o ServerAliveCountMax=...`,
`-o ExitOnForwardFailure=yes` y `-o StrictHostKeyChecking=yes`, más `restart: unless-stopped` en
el servicio.

**Razón**: `-M 0` desactiva el puerto de vigilancia propio de autossh (que necesitaría dos puertos
más y un eco de ida y vuelta) y delega la detección de caídas en los mensajes de mantenimiento de
SSH, que es lo recomendado cuando el proceso ya vive en un supervisor —aquí, Docker—. autossh
reintenta la reconexión con espera creciente sin que el contenedor tenga que morir, y
`restart: unless-stopped` cubre el caso en que muera de verdad. `ExitOnForwardFailure=yes` es
imprescindible: sin él, SSH levantaría la sesión aunque el reenvío no se pueda establecer, y el
túnel aceptaría conexiones que no llevan a ninguna base de datos.

**Alternativas descartadas**: `ssh -N` con `restart: unless-stopped` a secas (cada corte de red
cuesta un reinicio completo del contenedor y pierde el control del ritmo de reintentos);
`sshuttle` o una VPN (mucho más superficie para reenviar un solo puerto).

## R4 · Cómo se comprueba la salud del túnel

**Decisión**: `pg_isready -h 127.0.0.1 -p 5432 -d "$POSTGRES_DB"` **dentro del contenedor del
túnel**.

**Razón**: tiene que fallar cuando la base no esté alcanzable, no cuando falte el proceso. El
cliente de SSH abre el oyente local en cuanto arranca, así que comprobar que el puerto 5432 del
contenedor está escuchando (`nc -z`) daría «sano» incluso con el otro extremo caído.
`pg_isready` abre una conexión de verdad que recorre el túnel hasta PostgreSQL, así que solo
responde cuando la base contesta al otro lado. No necesita contraseña: distingue «acepta
conexiones» de «no hay nadie» por el código de salida.

**Alternativas descartadas**: `nc -z 127.0.0.1 5432` (sano en falso, explicado arriba); `psql -c
'SELECT 1'` (necesitaría meter una contraseña en la comprobación de salud y sale en los logs del
contenedor).

## R5 · Permisos de la clave privada en montajes de Windows

**Decisión**: la clave y el `known_hosts` se montan en solo lectura en `/run/secrets/` y el
`entrypoint` los **copia** a `~/.ssh/` del usuario sin privilegios del contenedor con `chmod 600`
(clave) y `644` (`known_hosts`) antes de arrancar autossh. El contenedor corre como ese usuario,
así que la copia nace con la propiedad correcta y no hace falta `chown` ni privilegios de root.

**Razón**: los bind mounts de Docker Desktop en Windows llegan al contenedor con permisos abiertos
(0777) y un propietario que no es el usuario del contenedor. OpenSSH rechaza por diseño una clave
privada accesible a otros usuarios (`UNPROTECTED PRIVATE KEY FILE`), así que montarla y usarla en
su sitio falla en el equipo de la autora. Los montajes se dejan en solo lectura para que el
contenedor no pueda alterar los ficheros originales.

**Alternativas descartadas**: `chmod` sobre el propio montaje (no se puede: es de solo lectura, y
en Windows el cambio no se propaga); secretos de Compose (`secrets:`) en lugar de montajes (dan el
fichero con un propietario fijo y el mismo problema de permisos, y siguen necesitando la copia);
pasar la clave por una variable de entorno (queda en `docker inspect` y en los logs).

## R6 · Verificación de la identidad de la máquina remota

**Decisión**: `StrictHostKeyChecking=yes` con `UserKnownHostsFile` apuntando a un `known_hosts`
**fijado a mano** por la autora, colocado en `secrets/db_tunnel_known_hosts` (carpeta ya ignorada
por Git). La huella SHA256 se obtiene **en la propia máquina remota** (`ssh-keygen -lf
/etc/ssh/ssh_host_ed25519_key.pub`) y se compara con la del fichero antes de usarlo.

**Razón**: `accept-new` protege de un cambio posterior de clave, pero acepta a ciegas la primera
conexión, que es justo el momento del ataque. Fijar el fichero y verificar la huella fuera de banda
cierra esa ventana. Si la máquina se recrea y cambia de clave, el túnel queda insano con un
mensaje explícito, que es el comportamiento que pide el caso límite de la especificación.

**Nota de formato**: si el puerto SSH no es el 22, la entrada de `known_hosts` debe escribirse con
la forma `[host]:puerto`. El quickstart lo dice.

**Alternativas descartadas**: `StrictHostKeyChecking=accept-new` (ventana en la primera conexión);
`no` (desactiva la comprobación, inaceptable); descubrir la huella con `ssh-keyscan` (pregunta por
la clave a quien quiera que esté al otro lado: no verifica nada).

## R7 · A qué interfaz se ata el reenvío dentro del contenedor

**Decisión**: `-L 0.0.0.0:5432:127.0.0.1:5432`.

**Razón**: los demás contenedores llegan al túnel por la red interna de Compose, así que el oyente
tiene que estar en todas las interfaces **del contenedor**; con el valor por defecto quedaría solo
en el bucle local del propio contenedor y nadie lo alcanzaría. Indicar la dirección de forma
explícita en `-L` es suficiente: no hace falta `GatewayPorts`. Esto no publica nada en el equipo:
el contenedor no declara `ports`, así que ese 5432 solo existe dentro de la red de Compose. El
destino es `127.0.0.1:5432` **en la máquina remota**, que es donde escucha su PostgreSQL.

## R8 · Dependencias del cuaderno

**Decisión**: imagen propia sobre `python:3.11.10-slim-bookworm` con
`jupyterlab`, `psycopg[binary]`, `pandas` y `matplotlib`, declaradas en `jupyter/requirements.in` y
fijadas en `jupyter/requirements.txt` con el mismo `pip-compile --strip-extras
--no-emit-index-url` que el resto del repositorio, instaladas con `--only-binary=:all:`.
`psycopg[binary]==3.2.3` es la versión que ya usan las pruebas, así que no se añade una versión
nueva del mismo paquete al proyecto.

**Razón**: mantiene el patrón de dependencias del repositorio y la regla de versiones exactas.
`psycopg` en binario evita compilar nada en la imagen. JupyterLab, en lugar de la interfaz clásica,
porque es la que se mantiene y la que trae el visor de cuadernos actual.

**Alternativas descartadas**: las imágenes `jupyter/scipy-notebook` de Jupyter Docker Stacks (traen
cientos de paquetes que el proyecto no usa, se publican con etiquetas por fecha y añaden una
familia de imágenes base nueva); `asyncpg`, que ya usa el proyecto, en lugar de `psycopg` (en un
cuaderno interesa la interfaz síncrona y la integración directa con pandas).

**Nota**: `matplotlib` necesita un backend sin pantalla; en el cuaderno se usa el backend en línea
de Jupyter, así que no hace falta configurar nada.

## R9 · Dónde escucha el cuaderno

**Decisión**: el servidor escucha en `0.0.0.0` **dentro del contenedor** y Compose publica el
puerto como `127.0.0.1:8888:8888`. El token se toma de `JUPYTER_TOKEN`.

**Razón**: un proceso que escuchara solo en el bucle local del contenedor no sería alcanzable a
través del puerto publicado, porque el reenvío de Docker llega desde la pasarela de la red del
contenedor, no desde su bucle local. Lo que exige la constitución es que **el equipo** no lo ofrezca
a la red, y eso lo garantiza el `127.0.0.1:` de la publicación. El matiz queda escrito en la
evidencia para que no parezca una contradicción: la comprobación mira el puerto publicado en el
equipo, no la atadura interna.

## R10 · Qué pruebas se ejecutan y contra qué base

**Decisión**: `tests/db` se ejecuta **solo en modo local**. En modo remoto no se ejecuta ninguna
prueba contra la base.

**Razón**: el fixture de sesión de `tests/db` crea y **borra** la base `observatory_test` en el
servidor al que apunta. Ejecutarlo contra el bastión significaría dar permiso de creación y borrado
de bases a una suite automática sobre la base de datos que esta feature pretende proteger, y la
constitución ya prohíbe dos ejecuciones simultáneas porque comparten esa base. El modo remoto se
verifica con el stack real y evidencia (puertos publicados, servicios sanos, respuestas de la API),
no con la suite de base de datos.

**Consecuencia**: las comprobaciones de exposición de puertos no pueden vivir en `tests/db`, porque
el contenedor de pruebas no tiene cliente de Docker. Van en un script del equipo,
`tests/startup/check_exposure.sh`, junto al `cold_start.sh` que ya sigue ese patrón: consulta
`docker compose config --format json` de las dos órdenes y escribe su propia evidencia en español.
Comprueba el comportamiento del motor de Compose, no el texto de los ficheros.

## R11 · Cómo se trasladan los datos entre las dos bases

**Decisión**: un servicio `db-migrate` con perfil `tools` y la imagen `postgres:16.4` ya fijada,
que monta `./backups` y se ejecuta **en los dos modos** con la misma orden:

- en modo local, `pg_dump -Fd` escribe el volcado en `./backups`;
- en modo remoto, `pg_restore --clean --if-exists` lo restaura **a través del túnel**.

**Razón**: el volcado y la restauración necesitan un cliente de la misma versión del servidor
(16.4) y acceso a la red de Compose; un servicio del propio Compose lo da sin `docker run` a mano y
sin pelearse con la conversión de rutas de Git Bash en la orden. Como solo un modo está activo a la
vez, hacerlo en dos pasos (volcar en local, parar, restaurar en remoto) respeta esa regla. El
formato de directorio (`-Fd`) permite restaurar en paralelo y reanudar, y `--clean --if-exists`
hace la restauración repetible sobre una base que ya tiene el modelo, que es justo el estado de la
máquina remota.

**Qué no incluye**: `pg_dump` de una base no lleva los roles. No hace falta: la máquina remota ya
creó `observatory_writer` y `observatory_reader` al inicializar su volumen, y al existir con los
mismos nombres la restauración reaplica sobre ellos los privilegios del volcado.

**Alternativas descartadas**: `pg_dumpall` (arrastra los roles del cluster y sus contraseñas a un
fichero en claro); replicación lógica (desproporcionado para un traslado único); copiar el
directorio de datos (requiere parar el servidor y la misma versión exacta de binarios, y no cabe en
el disco de la máquina remota).

## R12 · Cómo se comprueba la exposición sin volcar las contraseñas

**Decisión**: `docker compose config --format json` se ejecuta **siempre canalizado** a un filtro
que extrae únicamente el nombre de cada servicio, su lista de `ports` y sus perfiles, y solo eso se
imprime y se guarda como evidencia. La salida en crudo no se muestra, no se guarda y no se pega en
ningún sitio. El script `tests/startup/check_exposure.sh` es el único lugar donde se invoca.

**Razón**: hay una tensión real entre dos reglas del proyecto. La verificación que pide la
especificación (FR-013, SC-002) necesita la configuración **efectiva** del motor de Compose, no el
texto de los ficheros; pero `docker compose config` resuelve todas las variables y por tanto
**vuelca las contraseñas** de `.env`, y las normas del repositorio prohíben ejecutarlo por eso
mismo (el quickstart de la 011 lo dice literalmente). Canalizar la salida a un filtro que solo deja
pasar servicios, puertos y perfiles conserva el valor de la comprobación y elimina el motivo de la
prohibición: ningún valor de `environment` llega a la pantalla, al fichero de evidencia ni al
historial.

**Cómo se hace cumplir**: el script nunca escribe la salida en un fichero temporal ni la asigna a
una variable; la canaliza directamente a `python3 -` y el filtro lee de la entrada estándar. La
evidencia guardada es la tabla de servicios y puertos más el veredicto.

**Alternativas descartadas**: leer los ficheros YAML y comprobarlos con un analizador propio (sería
comprobar texto, no comportamiento, que es lo que prohíbe el principio IX, y no vería el resultado
de la fusión de overrides ni de `!override`); `docker compose config` a secas y recortar después (la
salida completa ya habría pasado por la pantalla); `docker inspect` de los contenedores en marcha
(solo ve el modo arrancado, no permite comparar los dos modos, y no detecta un `postgres` definido
que no debería arrancar).

## R13 · Coste del alojamiento

**Decisión**: documentar el coste en la memoria con el precio de catálogo de la talla de máquina
usada y marcarlo como **supuesto** mientras no haya una factura; registrar como **medido** solo el
crédito consumido que la autora pueda leer en el portal.

**Razón**: el principio IX exige distinguir medido de supuesto y prohíbe inventar beneficios. La
cuenta es de un programa para estudiantes con crédito, así que el desembolso real puede ser cero y
el coste de catálogo seguir siendo el dato relevante para la reflexión de escalado: las dos cosas
se escriben, separadas y etiquetadas.
